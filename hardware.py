"""표준 라이브러리와 Linux SPI/GPIO API로 ST7789를 직접 제어한다."""

from contextlib import suppress
import os
import struct
import sys
from time import sleep


WIDTH = HEIGHT = 240
FRAME_BYTES = WIDTH * HEIGHT * 2
PINS = (8, 25, 24, 26)
BUTTONS = {"up": 17, "down": 22, "left": 27, "right": 23, "center": 4, "a": 5, "b": 6}
CS, DC, RESET, BACKLIGHT = range(4)

GPIO_CHIP_INFO = 0x8044B401
GPIO_LINE_INFO = 0xC100B405
GPIO_REQUEST_LINES = 0xC250B407
GPIO_SET_VALUES = 0xC010B40F
GPIO_GET_VALUES = 0xC010B40E
SPI_MODE_0 = 0x00
SPI_SETTINGS = (
    (0x80046B05, 0x40046B05, "=I", SPI_MODE_0),
    (0x80016B02, 0x40016B02, "=B", 0),
    (0x80016B03, 0x40016B03, "=B", 8),
)
SPI_READ_SPEED, SPI_WRITE_SPEED = 0x80046B04, 0x40046B04


def _ioctl(fd, request, data):
    import fcntl
    try:
        return fcntl.ioctl(fd, request, data)
    except OSError as error:
        detail = error.strerror or str(error)
        raise OSError(error.errno, f"ioctl 0x{request:08X}: {detail}") from error


def _text(data):
    return data.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _check_gpio(fd, pins=PINS):
    info = bytearray(68)
    _ioctl(fd, GPIO_CHIP_INFO, info)
    _, label, lines = struct.unpack("=32s32sI", info)
    label = _text(label)
    if "rp1" not in label.lower() or lines <= max(pins):
        raise RuntimeError(f"Expected Raspberry Pi 5 RP1 GPIO chip, got {label!r} ({lines} lines).")

    for pin in pins:
        line = bytearray(256)
        struct.pack_into("=I", line, 64, pin)
        _ioctl(fd, GPIO_LINE_INFO, line)
        pin_name = _text(line[:32])
        consumer = _text(line[32:64])
        flags = struct.unpack_from("=Q", line, 72)[0]
        if pin_name != f"GPIO{pin}":
            raise RuntimeError(f"GPIO mapping mismatch: offset {pin} is {pin_name!r}.")
        if flags & 1:
            raise RuntimeError(f"GPIO{pin} is already used by {consumer or 'another process'}. Stop that program first.")


class Hardware:
    def __init__(self, spi_device="/dev/spidev0.0", gpio_device="/dev/gpiochip0",
                 speed=24_000_000, rotation=180, bgr=False, buttons=False):
        if sys.platform != "linux" or struct.calcsize("P") != 8:
            raise RuntimeError("TFT control requires 64-bit Linux. Run this in the Pi SSH terminal.")
        if rotation not in (0, 180):
            raise ValueError("This first driver supports rotation 0 or 180.")
        if type(speed) is not int or not 1 <= speed <= 24_000_000:
            raise ValueError("SPI speed must be between 1 and 24000000 Hz.")

        self._chip_fd = self._lines_fd = self._spi_fd = self._buttons_fd = None
        self._saved_spi = []
        self.rotation = rotation
        self.bgr = bgr
        try:
            self._chip_fd = os.open(gpio_device, os.O_RDONLY)
            pins = (*PINS, *BUTTONS.values()) if buttons else PINS
            _check_gpio(self._chip_fd, pins)
            self._request_outputs()
            if buttons:
                self._request_buttons()
            self._spi_fd = os.open(spi_device, os.O_RDWR)
            self._configure_spi(speed)
            self._initialize_display()
        except BaseException:
            self.close()
            raise

    # GPIO 출력을 한 번에 확보하고 기본 출력값을 지정한다.
    def _request_outputs(self):
        request = bytearray(592)
        struct.pack_into("=4I", request, 0, *PINS)
        request[256:288] = b"last-power-station".ljust(32, b"\0")
        struct.pack_into("=QI", request, 288, 1 << 3, 1)
        initial = (1 << CS) | (1 << RESET)
        struct.pack_into("=IIQQ", request, 320, 2, 0, initial, 0b1111)
        struct.pack_into("=I", request, 560, len(PINS))
        _ioctl(self._chip_fd, GPIO_REQUEST_LINES, request)
        self._lines_fd = struct.unpack_from("=i", request, 588)[0]
        if self._lines_fd < 0:
            self._lines_fd = None
            raise OSError("Kernel did not return a GPIO line handle.")

    def _set(self, index, value):
        data = bytearray(struct.pack("=QQ", int(bool(value)) << index, 1 << index))
        _ioctl(self._lines_fd, GPIO_SET_VALUES, data)

    # 버튼은 입력·풀업·낮은 전압에서 눌림으로 설정하고 한 번에 읽는다.
    def _request_buttons(self):
        request = bytearray(592)
        struct.pack_into("=7I", request, 0, *BUTTONS.values())
        request[256:288] = b"last-power-buttons".ljust(32, b"\0")
        struct.pack_into("=Q", request, 288, (1 << 2) | (1 << 8) | (1 << 1))
        struct.pack_into("=I", request, 560, len(BUTTONS))
        _ioctl(self._chip_fd, GPIO_REQUEST_LINES, request)
        self._buttons_fd = struct.unpack_from("=i", request, 588)[0]
        if self._buttons_fd < 0:
            self._buttons_fd = None
            raise OSError("Kernel did not return a button line handle.")

    def read_buttons(self):
        if self._buttons_fd is None:
            raise RuntimeError("Button input is not enabled or the display is closed.")
        data = bytearray(struct.pack("=QQ", 0, (1 << len(BUTTONS)) - 1))
        _ioctl(self._buttons_fd, GPIO_GET_VALUES, data)
        bits = struct.unpack_from("=Q", data)[0]
        return {name for index, name in enumerate(BUTTONS) if bits & (1 << index)}

    def _configure_spi(self, speed):
        settings = (*SPI_SETTINGS, (SPI_READ_SPEED, SPI_WRITE_SPEED, "=I", speed))
        for read_request, write_request, fmt, value in settings:
            old_value = bytearray(struct.calcsize(fmt))
            _ioctl(self._spi_fd, read_request, old_value)
            self._saved_spi.append((write_request, bytes(old_value)))
            _ioctl(self._spi_fd, write_request, struct.pack(fmt, value))

    # 수동 CS를 유지하며 SPI 버퍼 제한에 맞춰 전송한다.
    def _write(self, data):
        data = memoryview(data).cast("B")
        position = 0
        while position < len(data):
            written = os.write(self._spi_fd, data[position:position + 4096])
            if written <= 0:
                raise OSError("SPI write made no progress.")
            position += written

    def _command(self, command, data=b""):
        self._set(CS, 0)
        try:
            self._set(DC, 0)
            self._write(bytes([command]))
            if data:
                self._set(DC, 1)
                self._write(data)
        finally:
            self._set(CS, 1)

    def _initialize_display(self):
        self._set(RESET, 1)
        sleep(0.02)
        self._set(RESET, 0)
        sleep(0.02)
        self._set(RESET, 1)
        sleep(0.15)

        self._command(0x01)
        sleep(0.15)
        self._command(0x11)
        sleep(0.12)
        self._command(0x3A, b"\x55")
        # Bonnet의 행 오프셋 80은 MY/MX 반전과 함께 사용한다.
        self._command(0x36, bytes([0xC0 | (0x08 if self.bgr else 0x00)]))
        self._command(0x21)
        self._command(0x13)
        sleep(0.01)
        self.fill(0x0000)
        self._command(0x29)
        sleep(0.10)
        self._set(BACKLIGHT, 1)

    def show(self, frame):
        if self._spi_fd is None or self._lines_fd is None:
            raise RuntimeError("The display is closed.")
        frame = bytes(frame)
        if len(frame) != FRAME_BYTES:
            raise ValueError(f"Expected {FRAME_BYTES} RGB565 bytes, got {len(frame)}.")
        if self.rotation == 180:
            rotated = bytearray(FRAME_BYTES)
            rotated[0::2] = frame[0::2][::-1]
            rotated[1::2] = frame[1::2][::-1]
            frame = rotated

        self._command(0x2A, struct.pack(">HH", 0, WIDTH - 1))
        self._command(0x2B, struct.pack(">HH", 80, 80 + HEIGHT - 1))
        self._command(0x2C, frame)

    def fill(self, color):
        self.show(color.to_bytes(2, "big") * (WIDTH * HEIGHT))

    # 종료 시 백라이트를 끄고 SPI 설정과 장치 핸들을 정리한다.
    def close(self):
        if self._lines_fd is not None:
            for index, value in ((CS, 1), (BACKLIGHT, 0)):
                with suppress(OSError):
                    self._set(index, value)
        if self._spi_fd is not None:
            for request, value in reversed(self._saved_spi):
                with suppress(OSError):
                    _ioctl(self._spi_fd, request, value)
        for attribute in ("_spi_fd", "_buttons_fd", "_lines_fd", "_chip_fd"):
            fd = getattr(self, attribute)
            setattr(self, attribute, None)
            if fd is not None:
                with suppress(OSError):
                    os.close(fd)
        self._saved_spi.clear()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

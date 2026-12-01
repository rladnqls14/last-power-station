"""실물 대신 커널 응답을 모사하여 전송·자원 정리와 실패 경로를 검증한다."""

import errno
import struct
import sys
import unittest
from unittest.mock import Mock, patch

import hardware as hw
from test_display import make_pattern


class FakeKernel:
    def __init__(self):
        self.label = b"pinctrl-rp1"
        self.busy_pin = None
        self.values = 0
        self.transfers = []
        self.requests = []
        self.spi_writes = []

    def open(self, path, flags):
        return 10 if "gpiochip" in path else 30

    def ioctl(self, fd, request, data):
        if request == hw.GPIO_CHIP_INFO:
            data[:] = struct.pack("=32s32sI", b"gpiochip0", self.label, 54)
        elif request == hw.GPIO_LINE_INFO:
            pin = struct.unpack_from("=I", data, 64)[0]
            name = f"GPIO{pin}".encode()
            data[:32] = name.ljust(32, b"\0")
            struct.pack_into("=Q", data, 72, int(pin == self.busy_pin))
        elif request == hw.GPIO_REQUEST_LINES:
            self.requests.append(bytes(data))
            self.values = struct.unpack_from("=Q", data, 328)[0]
            struct.pack_into("=i", data, 588, 20)
        elif request == hw.GPIO_SET_VALUES:
            bits, mask = struct.unpack("=QQ", data)
            self.values = (self.values & ~mask) | (bits & mask)
        elif request in (0x80046B05, 0x80016B02, 0x80016B03, hw.SPI_READ_SPEED):
            old = {0x80046B05: 0, 0x80016B02: 0, 0x80016B03: 8, hw.SPI_READ_SPEED: 500_000}[request]
            data[:] = old.to_bytes(len(data), "little")
        else:
            if request == 0x40046B05 and struct.unpack("=I", data)[0] & ~0x23:
                raise OSError(errno.EINVAL, "SPI mode flags are not supported")
            self.spi_writes.append((request, bytes(data)))
        return 0

    def write(self, fd, data):
        if self.values & (1 << hw.CS):
            raise AssertionError("SPI write while CS is high")
        self.transfers.append((bool(self.values & (1 << hw.DC)), bytes(data)))
        return len(data)


class HardwareTests(unittest.TestCase):
    def setUp(self):
        self.kernel = FakeKernel()
        self.patch(hw.sys, "platform", "linux")
        self.patch(hw, "_ioctl", side_effect=self.kernel.ioctl)
        self.patch(hw.os, "open", side_effect=self.kernel.open)
        self.closed = self.patch(hw.os, "close")
        self.write = self.patch(hw.os, "write", side_effect=self.kernel.write)
        self.patch(hw, "sleep")

    def patch(self, target, name, *args, **kwargs):
        patcher = patch.object(target, name, *args, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def open_display(self, **options):
        display = hw.Hardware(**options)
        self.addCleanup(display.close)
        return display

    def test_output_request_layout_and_initial_values(self):
        self.open_display()
        request = self.kernel.requests[0]
        self.assertEqual(len(request), 592)
        self.assertEqual(struct.unpack_from("=4I", request), hw.PINS)
        self.assertEqual(struct.unpack_from("=QI", request, 288), (8, 1))
        self.assertEqual(struct.unpack_from("=IIQQ", request, 320), (2, 0, 5, 15))
        self.assertEqual(struct.unpack_from("=I", request, 560)[0], 4)

    def test_initializes_when_controller_rejects_spi_no_cs(self):
        with self.assertRaises(OSError) as rejected:
            self.kernel.ioctl(30, 0x40046B05, struct.pack("=I", 0x40))
        self.assertEqual(rejected.exception.errno, errno.EINVAL)
        self.open_display()
        self.assertIn((0x40046B05, struct.pack("=I", 0)), self.kernel.spi_writes)

    def test_unknown_chip_stops_before_requesting_outputs(self):
        self.kernel.label = b"unrelated-controller"
        with self.assertRaisesRegex(RuntimeError, "RP1"):
            hw.Hardware()
        self.assertEqual(self.kernel.requests, [])
        self.closed.assert_called_once_with(10)

    def test_busy_pin_stops_without_claiming_pins(self):
        self.kernel.busy_pin = 8
        with self.assertRaisesRegex(RuntimeError, "GPIO8 is already used"):
            hw.Hardware()
        self.assertEqual(self.kernel.requests, [])

    def test_rotated_frame_keeps_pixel_byte_order_and_window(self):
        display = self.open_display()
        frame = bytearray(hw.FRAME_BYTES)
        frame[:4] = b"\xf8\x00\x07\xe0"
        frame[-2:] = b"\x00\x1f"
        self.kernel.transfers.clear()
        display.show(frame)
        records = self.kernel.transfers
        self.assertEqual(records[:5], [
            (False, b"\x2a"), (True, b"\x00\x00\x00\xef"),
            (False, b"\x2b"), (True, b"\x00\x50\x01\x3f"), (False, b"\x2c")])
        sent = b"".join(data for dc, data in records[5:])
        self.assertEqual((sent[:2], sent[-4:]), (b"\x00\x1f", b"\x07\xe0\xf8\x00"))
        self.assertEqual(len(sent), hw.FRAME_BYTES)
        self.assertTrue(all(len(data) <= 4096 for dc, data in records))

    def test_panel_address_mapping_covers_all_visible_rows(self):
        for rotation in (0, 180):
            for bgr in (False, True):
                with self.subTest(rotation=rotation, bgr=bgr):
                    self.kernel.transfers.clear()
                    with hw.Hardware(rotation=rotation, bgr=bgr) as display:
                        commands = []
                        for dc, data in self.kernel.transfers:
                            if not dc:
                                commands.append((data[0], bytearray()))
                            else:
                                commands[-1][1].extend(data)
                        registers = dict(commands)
                        mode = registers[0x36][0]
                        first, last = struct.unpack(">HH", registers[0x2B])
                        # Bonnet의 가시 영역은 320행 RAM의 물리 행 0~239다.
                        rows = {319 - y if mode & 0x80 else y
                                for y in range(first, last + 1)}
                        self.assertEqual(rows, set(range(240)))
                        self.assertEqual(mode & 0xE0, 0xC0)
                        self.assertEqual(bool(mode & 0x08), bgr)
                        self.assertEqual(len(registers[0x2C]), hw.FRAME_BYTES)
                        self.assertEqual(registers[0x2C], bytes(hw.FRAME_BYTES))

    def test_partial_writes_continue_and_zero_write_releases_cs(self):
        display = self.open_display(rotation=0)
        accepted = []

        def partial_write(fd, data):
            accepted.append(bytes(data[:2]))
            return min(2, len(data))

        self.write.side_effect = partial_write
        display._write(b"abcdef")
        self.assertEqual(b"".join(accepted), b"abcdef")
        self.write.side_effect = lambda fd, data: 0
        with self.assertRaises(OSError):
            display._command(0x29)
        self.assertTrue(self.kernel.values & (1 << hw.CS))

    def test_write_failure_and_close_release_resources_and_restore_spi(self):
        display = self.open_display()
        self.write.side_effect = OSError(errno.EIO, "simulated SPI failure")
        with self.assertRaises(OSError):
            display.show(bytes(hw.FRAME_BYTES))
        self.assertTrue(self.kernel.values & (1 << hw.CS))
        display.close()
        self.assertFalse(self.kernel.values & (1 << hw.BACKLIGHT))
        self.assertEqual([call.args[0] for call in self.closed.call_args_list], [30, 20, 10])
        self.assertEqual(self.kernel.spi_writes[-1], (0x40046B05, struct.pack("=I", 0)))
        with self.assertRaises(RuntimeError):
            display.show(bytes(hw.FRAME_BYTES))
        display.close()
        self.assertEqual(self.closed.call_count, 3)

    def test_initialization_failure_releases_output_request(self):
        self.write.side_effect = OSError(errno.EIO, "simulated init failure")
        with self.assertRaises(OSError):
            hw.Hardware()
        self.assertEqual([call.args[0] for call in self.closed.call_args_list], [30, 20, 10])
        self.assertFalse(self.kernel.values & (1 << hw.BACKLIGHT))

    def test_bad_frame_does_not_send_any_spi_data(self):
        display = self.open_display()
        self.kernel.transfers.clear()
        with self.assertRaises(ValueError):
            display.show(b"bad")
        self.assertEqual(self.kernel.transfers, [])


class IoctlTests(unittest.TestCase):
    def test_failed_ioctl_reports_request_and_preserves_errno(self):
        fake_fcntl = Mock()
        fake_fcntl.ioctl.side_effect = OSError(errno.EINVAL, "Invalid argument")
        with patch.dict(sys.modules, {"fcntl": fake_fcntl}):
            with self.assertRaises(OSError) as failed:
                hw._ioctl(30, 0x40046B05, b"\x40\0\0\0")
        self.assertEqual(failed.exception.errno, errno.EINVAL)
        self.assertIn("0x40046B05", str(failed.exception))


class PatternTests(unittest.TestCase):
    def test_pattern_size_marker_and_color_bars(self):
        frame = make_pattern()
        self.assertEqual(len(frame), hw.FRAME_BYTES)
        self.assertEqual(frame[:2], b"\xff\xff")
        row = frame[20 * 480:21 * 480]
        self.assertEqual(row, b"\xf8\x00" * 80 + b"\x07\xe0" * 80 + b"\x00\x1f" * 80)


if __name__ == "__main__":
    unittest.main()

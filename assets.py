"""PNG를 읽어 화면용 RGB565 또는 투명 스프라이트로 변환한다."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import struct
import zlib


ASSET_DIR = Path(__file__).resolve().parent / "asset"


@dataclass(frozen=True)
class Image:
    width: int
    height: int
    rgba: bytes


@lru_cache(maxsize=8)
def load_screen(name):
    path = ASSET_DIR / f"{name}.png"
    try:
        return decode_png(path.read_bytes())
    except (OSError, ValueError) as error:
        raise ValueError(f"Cannot load {path.name}: {error}") from error


@lru_cache(maxsize=8)
def load_sprite(name):
    path = ASSET_DIR / f"{name}.png"
    try:
        image = read_png(path.read_bytes())
        if image.width > 32 or image.height > 32:
            raise ValueError("Sprite PNG dimensions must not exceed 32x32 pixels.")
        return image
    except (OSError, ValueError) as error:
        raise ValueError(f"Cannot load {path.name}: {error}") from error


def decode_png(data, size=(240, 240)):
    image = read_png(data, size)
    frame = bytearray(image.width * image.height * 2)
    for index in range(image.width * image.height):
        red, green, blue, alpha = image.rgba[index * 4:index * 4 + 4]
        red, green, blue = (value * alpha // 255 for value in (red, green, blue))
        pixel = ((red & 0xF8) << 8) | ((green & 0xFC) << 3) | (blue >> 3)
        struct.pack_into(">H", frame, index * 2, pixel)
    return bytes(frame)


def read_png(data, size=None):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Not a PNG file.")
    offset = 8
    header = None
    compressed = bytearray()
    ended = False
    while offset + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + length
        if end + 4 > len(data):
            raise ValueError("Truncated PNG chunk.")
        payload = data[offset + 8:end]
        crc = struct.unpack_from(">I", data, end)[0]
        if zlib.crc32(kind + payload) != crc:
            raise ValueError("PNG checksum mismatch.")
        if header is None and kind != b"IHDR":
            raise ValueError("PNG header must come first.")
        if kind == b"IHDR":
            if header is not None or length != 13:
                raise ValueError("Invalid PNG header.")
            header = struct.unpack(">IIBBBBB", payload)
            width, height, depth, color, compression, filtering, interlace = header
            if not 1 <= width <= 2048 or not 1 <= height <= 2048:
                raise ValueError("PNG dimensions must be between 1 and 2048 pixels.")
            if size is not None and (width, height) != size:
                raise ValueError(f"Expected {size[0]}x{size[1]} pixels.")
            if depth != 8 or color not in (2, 6) or (compression, filtering, interlace) != (0, 0, 0):
                raise ValueError("Export as 8-bit RGB/RGBA PNG without interlacing.")
        elif kind == b"IDAT":
            compressed.extend(payload)
        elif kind == b"IEND":
            if length:
                raise ValueError("Invalid PNG end chunk.")
            ended = True
            offset = end + 4
            break
        elif kind in (b"tRNS", b"acTL"):
            raise ValueError("Use RGBA for transparency; animated PNG is not supported.")
        elif not kind[0] & 0x20 and kind != b"PLTE":
            raise ValueError("Unsupported critical PNG chunk.")
        offset = end + 4
    if not ended or not compressed or offset != len(data):
        raise ValueError("Incomplete PNG or trailing data.")

    channels = 3 if color == 2 else 4
    stride = width * channels
    expected = (stride + 1) * height
    try:
        inflater = zlib.decompressobj()
        raw = inflater.decompress(compressed, expected + 1)
    except zlib.error as error:
        raise ValueError("Invalid PNG compression.") from error
    if len(raw) != expected or not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
        raise ValueError("PNG pixel data has the wrong length.")

    # 다섯 가지 PNG 필터를 복원하고 알파 값을 보존한다.
    pixels = bytearray(width * height * 4)
    previous = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        mode = raw[start]
        if mode > 4:
            raise ValueError("Invalid PNG filter.")
        row = bytearray(raw[start + 1:start + 1 + stride])
        for x in range(stride):
            left = row[x - channels] if x >= channels else 0
            above = previous[x]
            corner = previous[x - channels] if x >= channels else 0
            if mode == 1:
                predictor = left
            elif mode == 2:
                predictor = above
            elif mode == 3:
                predictor = (left + above) // 2
            elif mode == 4:
                a, b, c = abs(above - corner), abs(left - corner), abs(left + above - 2 * corner)
                predictor = left if a <= b and a <= c else above if b <= c else corner
            else:
                predictor = 0
            row[x] = (row[x] + predictor) & 255
        target = y * width * 4
        if channels == 4:
            pixels[target:target + width * 4] = row
        else:
            for x in range(width):
                index = target + x * 4
                pixels[index:index + 3] = row[x * 3:x * 3 + 3]
                pixels[index + 3] = 255
        previous = row
    return Image(width, height, bytes(pixels))

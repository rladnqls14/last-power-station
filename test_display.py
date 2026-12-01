"""TFT 첫 출력: 빨강·초록·파랑을 표시하고 색상 막대를 유지한다."""

import argparse
import sys
from time import sleep

from hardware import FRAME_BYTES, HEIGHT, WIDTH, Hardware


def make_pattern():
    row = b"".join(color.to_bytes(2, "big") * 80 for color in (0xF800, 0x07E0, 0x001F))
    frame = bytearray(row * HEIGHT)
    marker = b"\xff\xff" * 16
    for y in range(16):
        start = (y * WIDTH) * 2
        frame[start:start + len(marker)] = marker
    return bytes(frame)


def main():
    parser = argparse.ArgumentParser(description="Standard-library-only TFT color test")
    parser.add_argument("--dry-run", action="store_true", help="Build the pattern without opening hardware")
    parser.add_argument("--spi", default="/dev/spidev0.0")
    parser.add_argument("--gpio", default="/dev/gpiochip0")
    parser.add_argument("--speed", type=int, default=24_000_000)
    parser.add_argument("--rotation", type=int, choices=(0, 180), default=180)
    parser.add_argument("--bgr", action="store_true", help="Swap red/blue panel order if needed")
    args = parser.parse_args()
    pattern = make_pattern()
    if args.dry_run:
        print(f"Pattern ready: {WIDTH}x{HEIGHT}, {len(pattern)}/{FRAME_BYTES} RGB565 bytes. No hardware opened.")
        return 0

    try:
        with Hardware(args.spi, args.gpio, args.speed, args.rotation, args.bgr) as display:
            print(f"GPIO: {display.gpio_info}", flush=True)
            for name, color in (("RED", 0xF800), ("GREEN", 0x07E0), ("BLUE", 0x001F)):
                print(f"Showing {name}", flush=True)
                display.fill(color)
                sleep(1)
            display.show(pattern)
            print("Color bars shown. Check the TFT, not the VNC desktop. Ctrl+C turns the backlight off.", flush=True)
            while True:
                sleep(0.5)
    except KeyboardInterrupt:
        print("\nDisplay test stopped.")
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Display test failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Generates a crisp 64x64 Valorant-styled 'V' icon (valpick.ico) using stdlib only."""

import struct
import zlib
from pathlib import Path


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    chunk = chunk_type + data
    return struct.pack(">I", len(data)) + chunk + struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF)


def make_png(width: int, height: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type 0
        row_start = y * width
        for x in range(width):
            r, g, b, a = pixels[row_start + x]
            raw.extend((r, g, b, a))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def build_valpick_ico(out_path: Path) -> None:
    size = 64
    bg = (15, 25, 35, 255)        # #0F1923
    border = (255, 70, 85, 255)   # #FF4655
    red = (255, 70, 85, 255)
    teal = (0, 229, 180, 255)
    clear = (0, 0, 0, 0)

    pixels = []
    radius = 12
    for y in range(size):
        for x in range(size):
            # Rounded square mask
            dx = max(radius - x, 0, x - (size - 1 - radius))
            dy = max(radius - y, 0, y - (size - 1 - radius))
            dist2 = dx * dx + dy * dy
            if dist2 > radius * radius:
                pixels.append(clear)
                continue

            # Subtle outer border
            if dist2 > (radius - 2.2) ** 2 or x < 2 or x >= size - 2 or y < 2 or y >= size - 2:
                pixels.append(border)
                continue

            # Bold geometric 'V'
            nx = (x - size / 2.0) / (size / 2.0)  # -1..1
            ny = (y - size / 2.0) / (size / 2.0)  # -1..1

            # Left arm: from (-0.56, -0.52) to (0.0, 0.56)
            # Right arm: from (0.56, -0.52) to (0.0, 0.56)
            in_v = False
            if -0.54 <= ny <= 0.56:
                t = (ny + 0.54) / 1.10  # 0 at top, 1 at bottom
                cx_left = -0.54 * (1.0 - t)
                cx_right = 0.54 * (1.0 - t)
                half_w = 0.145
                if abs(nx - cx_left) <= half_w or abs(nx - cx_right) <= half_w:
                    in_v = True

            if in_v:
                pixels.append(red)
            elif 0.68 <= ny <= 0.78 and abs(nx) <= 0.28:
                # Small teal HUD accent bar beneath the V
                pixels.append(teal)
            else:
                pixels.append(bg)

    png_bytes = make_png(size, size, pixels)
    # ICO header (6 bytes) + 1 directory entry (16 bytes) + PNG payload
    ico_header = struct.pack("<HHH", 0, 1, 1)
    ico_entry = struct.pack(
        "<BBBBHHII",
        size, size, 0, 0, 1, 32, len(png_bytes), 6 + 16
    )
    out_path.write_bytes(ico_header + ico_entry + png_bytes)


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "valpick.ico"
    build_valpick_ico(target)
    print(f"Created {target}")

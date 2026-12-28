"""Turn the source artwork into the icon files the app ships.

    python scripts/make_icons.py packaging/icon-source.png

Writes:
    packaging/icon.ico                      the Windows icon, seven sizes
    src/cursoriskey/assets/icon.png         what the app loads at run time
    src/cursoriskey/assets/icon-32.png      the header picture
    src/cursoriskey/assets/icon-64.png      the About screen picture

The artwork itself is never recoloured or redrawn here: it is only resized, so
the file the designer gave us stays the source of truth.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
ASSETS = ROOT / "src" / "cursoriskey" / "assets"


def drop_white_background(image: Image.Image, tolerance: int = 24) -> Image.Image:
    """Make the white paper around the artwork transparent.

    The supplied file is a JPEG with a white background. Left alone, the icon
    shows as a white square in the taskbar and in Explorer. Only the white that
    is connected to the border is cleared, so white inside the artwork stays.
    """
    from collections import deque

    image = image.convert("RGBA")
    width, height = image.size
    pixels = image.load()
    seen = set()
    queue = deque()
    for x in range(width):
        queue.append((x, 0))
        queue.append((x, height - 1))
    for y in range(height):
        queue.append((0, y))
        queue.append((width - 1, y))
    while queue:
        x, y = queue.popleft()
        if (x, y) in seen or not (0 <= x < width and 0 <= y < height):
            continue
        seen.add((x, y))
        r, g, b, a = pixels[x, y]
        if a == 0 or min(r, g, b) < 255 - tolerance:
            continue
        pixels[x, y] = (r, g, b, 0)
        queue.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return image


def square(image: Image.Image) -> Image.Image:
    """Trim to a square without distorting the artwork."""
    width, height = image.size
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return image.crop((left, top, left + side, top + side))


def for_size(image: Image.Image, size: int) -> Image.Image:
    """The artwork at one icon size, kept readable when the pixels run out.

    At 16 and 24 pixels the row of arrow keys turns to mush if the whole
    composition is squeezed in, so the outer margin is trimmed a little and the
    result is sharpened. Nothing is redrawn or recoloured.
    """
    frame = image
    if size <= 24:
        side = image.size[0]
        margin = int(side * 0.07)
        frame = image.crop((margin, margin, side - margin, side - margin))
    frame = frame.resize((size, size), Image.LANCZOS)
    if size <= 48:
        from PIL import ImageFilter

        frame = frame.filter(ImageFilter.UnsharpMask(radius=1.0, percent=120, threshold=2))
    return frame


def build(source: Path) -> dict:
    image = drop_white_background(square(Image.open(source).convert("RGBA")))
    written = {}

    ico = ROOT / "packaging" / "icon.ico"
    ico.parent.mkdir(parents=True, exist_ok=True)
    # Pillow writes every size asked for into the one .ico file.
    for_size(image, 256).save(
        ico, format="ICO", sizes=[(s, s) for s in ICO_SIZES],
        append_images=[for_size(image, s) for s in ICO_SIZES if s != 256],
    )
    written["ico"] = ico

    ASSETS.mkdir(parents=True, exist_ok=True)
    big = ASSETS / "icon.png"
    for_size(image, 256).save(big, format="PNG")
    written["png"] = big

    # The sizes the windows show: the header mark and the About screen's.
    for size, name, key in ((32, "icon-32.png", "small"), (64, "icon-64.png", "about")):
        path = ASSETS / name
        for_size(image, size).save(path, format="PNG")
        written[key] = path
    return written


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    source = Path(argv[0]) if argv else ROOT / "packaging" / "icon-source.png"
    if not source.exists():
        print("no such image: %s" % source, file=sys.stderr)
        return 2
    for name, path in build(source).items():
        print("wrote %s (%s)" % (path, name))
    return 0


if __name__ == "__main__":
    sys.exit(main())

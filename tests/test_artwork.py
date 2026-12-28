"""The app artwork: the source image, the sizes in the .ico, the shipped PNGs."""

from __future__ import annotations

import struct
from pathlib import Path

from cursoriskey import artwork

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "cursoriskey" / "assets"
ICO = ROOT / "packaging" / "icon.ico"
SOURCE = ROOT / "packaging" / "icon-source.jpg"
WANTED = [16, 24, 32, 48, 64, 128, 256]


def ico_sizes(path: Path) -> list:
    """Every size stored in a Windows .ico file, read from its own header."""
    data = path.read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data, 0)
    assert reserved == 0 and kind == 1, "not an .ico file"
    sizes = []
    for index in range(count):
        width, height = struct.unpack_from("<BB", data, 6 + index * 16)
        sizes.append((width or 256, height or 256))
    return sizes


def test_source_artwork_is_in_the_repo():
    assert SOURCE.exists(), "the artwork the icons were made from must stay in the repo"
    assert SOURCE.stat().st_size > 10_000


def test_ico_holds_every_size_windows_asks_for():
    assert ICO.exists()
    assert ico_sizes(ICO) == [(size, size) for size in WANTED]


def test_the_app_ships_the_images_its_windows_show():
    for name in ("icon.png", "icon-32.png", "icon-64.png"):
        path = ASSETS / name
        assert path.exists(), name
        assert path.stat().st_size > 200


def test_artwork_lookup_finds_the_files_and_misses_the_rest():
    assert artwork.asset_path("icon.png") == ASSETS / "icon.png"
    assert artwork.asset_path("icon-32.png") == ASSETS / "icon-32.png"
    assert artwork.asset_path("icon-64.png") == ASSETS / "icon-64.png"
    assert artwork.asset_path("not-there.png") is None

"""Minimal parser for the libgdx/Spine `.atlas` text format, plus region
extraction (un-rotating and un-trimming each packed region back to its
original, pre-pack canvas) -- just enough to support `spine_rig.py`.

Not a general-purpose atlas reader: assumes a single page, RGBA image, no
`index`/multi-frame regions (this pack has none).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image


class AtlasRegion:
    def __init__(self, name: str, rotate: bool, xy: tuple[int, int], size: tuple[int, int], orig: tuple[int, int], offset: tuple[int, int]):
        self.name = name
        self.rotate = rotate
        self.xy = xy
        self.size = size  # logical (unrotated) trimmed width/height
        self.orig = orig  # original untrimmed width/height
        self.offset = offset  # trimmed region's offset within `orig`, from the BOTTOM-left (Spine convention)


def parse_atlas(atlas_path: Path) -> dict[str, AtlasRegion]:
    lines = [line.rstrip("\n") for line in atlas_path.read_text(encoding="utf-8").splitlines()]
    regions: dict[str, AtlasRegion] = {}

    i = 0
    # Skip header block: leading blank line(s), the page image filename, then
    # the page's own (non-indented) attribute lines (size:/format:/etc.).
    while i < len(lines) and lines[i].strip() == "":
        i += 1
    i += 1  # page image filename line
    while i < len(lines) and not lines[i].startswith(" ") and ":" in lines[i]:
        i += 1

    while i < len(lines):
        name = lines[i].strip()
        if not name:
            i += 1
            continue
        i += 1
        attrs: dict[str, str] = {}
        while i < len(lines) and lines[i].startswith("  "):
            key, _, value = lines[i].strip().partition(":")
            attrs[key.strip()] = value.strip()
            i += 1

        rotate = attrs["rotate"].lower() == "true"
        xy = tuple(int(v) for v in attrs["xy"].split(","))
        size = tuple(int(v) for v in attrs["size"].split(","))
        orig = tuple(int(v) for v in attrs["orig"].split(","))
        offset = tuple(int(v) for v in attrs["offset"].split(","))
        regions[name] = AtlasRegion(name, rotate, xy, size, orig, offset)

    return regions


def extract_region_image(atlas_image: Image.Image, region: AtlasRegion) -> Image.Image:
    """Return the region as it looked before packing: full `orig` canvas
    (RGBA, transparent padding), un-rotated, un-trimmed."""
    logical_w, logical_h = region.size
    if region.rotate:
        packed_w, packed_h = logical_h, logical_w
    else:
        packed_w, packed_h = logical_w, logical_h

    x, y = region.xy
    packed = atlas_image.crop((x, y, x + packed_w, y + packed_h)).convert("RGBA")

    trimmed = packed.rotate(-90, expand=True) if region.rotate else packed
    assert trimmed.size == (logical_w, logical_h), (region.name, trimmed.size, region.size)

    orig_w, orig_h = region.orig
    offset_x, offset_y_from_bottom = region.offset
    # Spine's offset is measured from the bottom-left of `orig`; convert to
    # a top-left origin to paste into a normal (0,0)-top-left PIL canvas.
    offset_y_from_top = orig_h - offset_y_from_bottom - logical_h

    canvas = Image.new("RGBA", (orig_w, orig_h), (0, 0, 0, 0))
    canvas.paste(trimmed, (offset_x, offset_y_from_top))
    return canvas

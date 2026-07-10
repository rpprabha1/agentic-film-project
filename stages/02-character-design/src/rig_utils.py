"""Shared helpers for building/tinting minimal DragonBones-style rig assets.

This is a hand-built minimal subset of the real DragonBones skeleton +
texture-atlas JSON shape (armature/bone/slot/skin, SubTexture rects) --
enough to represent a static posed 2D puppet. Stage 05 (Animation), if/when
it loads these into an actual DragonBones runtime, may need to extend this
format; that's explicitly out of scope here (Rule 1 -- no building ahead).

Coordinate convention: all part images share one 2D coordinate space. A
part's slot "transform" x/y is the top-left offset of its cropped image
within that shared space, and each part image is anchored at its own
top-left (not center-pivoted).
"""
from __future__ import annotations

from PIL import Image

Part = tuple[str, Image.Image, tuple[int, int]]  # (name, cropped image, (x, y) offset)


def pack_atlas(parts: list[Part]) -> tuple[Image.Image, dict]:
    """Pack part images side by side into one atlas; return (atlas_image, texture_json)."""
    total_width = sum(img.width for _, img, _ in parts)
    max_height = max(img.height for _, img, _ in parts)
    atlas = Image.new("RGBA", (total_width, max_height), (0, 0, 0, 0))

    sub_textures = []
    cursor_x = 0
    for name, img, _offset in parts:
        atlas.paste(img, (cursor_x, 0), img)
        sub_textures.append({"name": name, "x": cursor_x, "y": 0, "width": img.width, "height": img.height})
        cursor_x += img.width

    texture_json = {"width": total_width, "height": max_height, "SubTexture": sub_textures}
    return atlas, texture_json


def build_skeleton_json(armature_name: str, parts: list[Part]) -> dict:
    """Build a minimal skeleton.json: one root bone + one bone/slot/display per part."""
    bones = [{"name": "root"}]
    slots = []
    displays = []

    for name, img, (x, y) in parts:
        bones.append({"name": name, "parent": "root", "transform": {"x": x, "y": y}})
        slots.append({"name": name, "parent": name})
        displays.append(
            {
                "name": name,
                "display": [{"name": name, "type": "image", "path": name, "transform": {"x": 0, "y": 0}}],
            }
        )

    return {
        "frameRate": 24,
        "name": "DragonBonesData",
        "version": "5.5-minimal-subset",
        "armature": [
            {
                "name": armature_name,
                "bone": bones,
                "slot": slots,
                "skin": [{"name": "", "slot": displays}],
            }
        ],
    }


def tint_image(image: Image.Image, hex_color: str) -> Image.Image:
    """Recolor pale/mid pixels toward hex_color while preserving alpha and dark linework."""
    hex_color = hex_color.lstrip("#")
    target = tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))

    img = image.convert("RGBA")
    pixels = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = pixels[x, y]
            if a == 0:
                continue
            brightness = (r + g + b) / 3
            if brightness < 60:
                continue  # preserve black outlines/linework
            # blend original brightness with the target hue, keep highlights readable
            blend = min(brightness / 255.0 + 0.15, 1.0)
            new_r = int(target[0] * blend)
            new_g = int(target[1] * blend)
            new_b = int(target[2] * blend)
            pixels[x, y] = (min(new_r, 255), min(new_g, 255), min(new_b, 255), a)
    return img


def compose_preview(parts: list[Part]) -> Image.Image:
    """Paste all parts at their shared-space offsets to reconstruct a full preview image."""
    max_x = max(x + img.width for _, img, (x, _y) in parts)
    max_y = max(y + img.height for _, img, (_x, y) in parts)
    canvas = Image.new("RGBA", (max_x, max_y), (0, 0, 0, 0))
    for _name, img, (x, y) in parts:
        canvas.paste(img, (x, y), img)
    return canvas

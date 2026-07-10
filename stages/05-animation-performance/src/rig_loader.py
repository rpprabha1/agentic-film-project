"""Loads a Stage 02-built rig (skeleton.json + texture.json + texture.png)
into individually addressable part images -- unlike Stage 02's own
compose_preview, parts are kept separate here so posing.py can transform
one part (e.g. rotate the wing) independently of the rest.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image


@dataclass
class RigPart:
    name: str
    image: Image.Image
    offset: tuple[float, float]  # (x, y) in the rig's own local coordinate space


@dataclass
class RigData:
    parts: list[RigPart]
    bbox: tuple[float, float, float, float]  # (min_x, min_y, max_x, max_y) across all parts

    @property
    def width(self) -> float:
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> float:
        return self.bbox[3] - self.bbox[1]


def load_rig(skeleton_path: str, texture_json_path: str, texture_png_path: str) -> RigData:
    skeleton = json.loads(Path(skeleton_path).read_text(encoding="utf-8"))
    texture_meta = json.loads(Path(texture_json_path).read_text(encoding="utf-8"))
    atlas = Image.open(texture_png_path).convert("RGBA")

    bone_offsets = {
        bone["name"]: (bone["transform"]["x"], bone["transform"]["y"])
        for bone in skeleton["armature"][0]["bone"]
        if "transform" in bone
    }
    sub_textures = {sub["name"]: sub for sub in texture_meta["SubTexture"]}

    parts = []
    for name, offset in bone_offsets.items():
        sub = sub_textures[name]
        rect = (sub["x"], sub["y"], sub["x"] + sub["width"], sub["y"] + sub["height"])
        part_image = atlas.crop(rect)
        parts.append(RigPart(name=name, image=part_image, offset=offset))

    min_x = min(p.offset[0] for p in parts)
    min_y = min(p.offset[1] for p in parts)
    max_x = max(p.offset[0] + p.image.width for p in parts)
    max_y = max(p.offset[1] + p.image.height for p in parts)

    return RigData(parts=parts, bbox=(min_x, min_y, max_x, max_y))

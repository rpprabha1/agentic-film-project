"""One-time preprocessing: auto-crop parts from the CC0 modular vector pack
(each part is a full-canvas transparent PNG sharing one coordinate space) and
build the humanoid rig template under assets/rig_templates/humanoid/.

    python src/build_humanoid_rig_template.py

v1 scope: body, head, eyes, mouth only (skip hair/hands/feet/horns/weapons --
see STAGE.md Known limitations).
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from rig_utils import build_skeleton_json, compose_preview, pack_atlas

SOURCE_DIR = Path(__file__).resolve().parent.parent / "assets" / "source" / "cc0_modular_pack"
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "rig_templates" / "humanoid"

# Back-to-front z-order.
PART_FILES = [
    ("body", SOURCE_DIR / "body1" / "idle_0.png"),
    ("head", SOURCE_DIR / "head1" / "idle_0.png"),
    ("eyes", SOURCE_DIR / "eyes1" / "idle_0.png"),
    ("mouth", SOURCE_DIR / "mouth1" / "idle_0.png"),
]


def build() -> None:
    raw_parts = []
    for name, path in PART_FILES:
        full = Image.open(path).convert("RGBA")
        bbox = full.getbbox()
        crop = full.crop(bbox)
        raw_parts.append((name, crop, (bbox[0], bbox[1])))

    # Parts share one coordinate space (the source pack's 2048x2048 canvas);
    # normalize offsets relative to the top-left-most part so the rig's own
    # local space starts near (0, 0) instead of carrying that canvas's margin.
    min_x = min(x for _, _, (x, _y) in raw_parts)
    min_y = min(y for _, _, (_x, y) in raw_parts)
    parts = [(name, img, (x - min_x, y - min_y)) for name, img, (x, y) in raw_parts]

    atlas, texture_json = pack_atlas(parts)
    skeleton = build_skeleton_json("humanoid", parts)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    atlas.save(OUT_DIR / "texture.png")
    (OUT_DIR / "texture.json").write_text(json.dumps(texture_json, indent=2), encoding="utf-8")
    (OUT_DIR / "skeleton.json").write_text(json.dumps(skeleton, indent=2), encoding="utf-8")
    compose_preview(parts).save(OUT_DIR / "preview.png")

    print(f"Built humanoid rig template in {OUT_DIR}")


if __name__ == "__main__":
    build()

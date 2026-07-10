"""One-time preprocessing: crop the CC0 Bevouliin bird frame into `body` and
`wing` parts and build the bird rig template under assets/rig_templates/bird/.

    python src/build_bird_rig_template.py

Bounding-box crop, not a pixel-precise cutout -- there is some overlap/bleed
at the wing/body seam. See STAGE.md Known limitations.

(Reverted here after an aborted attempt to use a DragonBones mecha demo
rig as a "more dynamic" bird stand-in -- its real hierarchical bone
transforms rendered incorrectly and reverse-engineering DragonBones' exact
skew/rotation semantics was an open-ended rabbit hole. See the
ARCHITECTURE.md entry. Bird archetype improvement is a separate, still-open
follow-up.)
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from rig_utils import build_skeleton_json, compose_preview, pack_atlas

SOURCE = Path(__file__).resolve().parent.parent / "assets" / "source" / "bevouliin_bird" / "frame-1.png"
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "rig_templates" / "bird"

# Approximate wing region within the 713x541 source image (bounding-box crop).
WING_BOX = (40, 15, 440, 310)


def build() -> None:
    source = Image.open(SOURCE).convert("RGBA")

    wing_crop = source.crop(WING_BOX)
    wing_offset = (WING_BOX[0], WING_BOX[1])

    body_full = source.copy()
    blank = Image.new("RGBA", (WING_BOX[2] - WING_BOX[0], WING_BOX[3] - WING_BOX[1]), (0, 0, 0, 0))
    body_full.paste(blank, (WING_BOX[0], WING_BOX[1]))
    body_bbox = body_full.getbbox()
    body_crop = body_full.crop(body_bbox)
    body_offset = (body_bbox[0], body_bbox[1])

    parts = [
        ("body", body_crop, body_offset),
        ("wing", wing_crop, wing_offset),
    ]

    atlas, texture_json = pack_atlas(parts)
    skeleton = build_skeleton_json("bird", parts)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    atlas.save(OUT_DIR / "texture.png")
    (OUT_DIR / "texture.json").write_text(json.dumps(texture_json, indent=2), encoding="utf-8")
    (OUT_DIR / "skeleton.json").write_text(json.dumps(skeleton, indent=2), encoding="utf-8")
    compose_preview(parts).save(OUT_DIR / "preview.png")

    print(f"Built bird rig template in {OUT_DIR}")


if __name__ == "__main__":
    build()

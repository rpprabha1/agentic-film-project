"""One-time preprocessing: stage the "Dark Assassin" pack's actual Spine
skeleton source (bones/meshes/animations -- not the pre-rendered frames
used by build_humanoid_rig_template.py) as a rig template, for Stage 05's
`spine_rig.py` renderer.

    python src/build_humanoid_spine_template.py

Unlike the frame-sequence template, nothing needs cropping or resampling
here -- `skeleton.json` and `atlas.txt` are copied verbatim (they're pure
data, not per-character), and only `texture.png` gets tinted per character
later, in `design_characters.py` (same as the bird archetype's atlas
texture).
"""
from __future__ import annotations

import shutil
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent.parent / "assets" / "source" / "dark_assassin_spine"
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "rig_templates" / "humanoid_spine"


def build() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(SOURCE_DIR / "DarkAssassin.json", OUT_DIR / "skeleton.json")
    shutil.copy(SOURCE_DIR / "DarkAssassin.atlas", OUT_DIR / "atlas.txt")
    shutil.copy(SOURCE_DIR / "DarkAssassin.png", OUT_DIR / "texture.png")
    print(f"Built humanoid Spine rig template in {OUT_DIR}")


if __name__ == "__main__":
    build()

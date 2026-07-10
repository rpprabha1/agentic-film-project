"""One-time preprocessing: build the humanoid rig template from the "Dark
Assassin" pre-rendered animation pack (paid asset, commercial-use license
-- see assets/CREDITS.md) instead of composing parts from the CC0 modular
vector pack (the earlier v1/v2 approach, kept on disk but superseded).

    python src/vendor_dark_assassin_frames.py   (run first, one-time)
    python src/build_humanoid_rig_template.py

Unlike every other rig template in this project, this one has no
skeleton/bones/parts at all -- Spine already rendered each animation frame
as a single flat image. 8 frames are vendored per animation (evenly
resampled from the pack's native frame counts, see
vendor_dark_assassin_frames.py). Each animation's 8 frames share one
coordinate canvas, so they're cropped to their *union* bounding box (not
each frame's own bbox) to avoid introducing frame-to-frame jitter from
independent crops -- this is done independently per animation (crop boxes
differ between e.g. "idle" and "jump", which is fine: compositing anchors
every frame's bottom-center to the ground mark regardless of crop size).
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

SOURCE_DIR = Path(__file__).resolve().parent.parent / "assets" / "source" / "dark_assassin"
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "rig_templates" / "humanoid"
NUM_FRAMES = 8

ANIMATIONS = [
    "idle",
    "walk",
    "walk_attack",
    "run",
    "run_attack",
    "attack",
    "jump",
    "jump_airborne",
    "jump_airborne_attack",
    "jump_land",
    "hurt",
    "die",
]


def build_animation(name: str) -> list[str]:
    source_dir = SOURCE_DIR / name
    frames = [Image.open(source_dir / f"frame_{i}.png").convert("RGBA") for i in range(NUM_FRAMES)]

    boxes = [f.getbbox() for f in frames]
    min_x = min(b[0] for b in boxes)
    min_y = min(b[1] for b in boxes)
    max_x = max(b[2] for b in boxes)
    max_y = max(b[3] for b in boxes)
    union_box = (min_x, min_y, max_x, max_y)

    cropped = [f.crop(union_box) for f in frames]

    out_dir = OUT_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    frame_paths = []
    for i, frame in enumerate(cropped):
        path = out_dir / f"frame_{i}.png"
        frame.save(path)
        frame_paths.append(str(path.relative_to(OUT_DIR).as_posix()))

    return frame_paths


def build() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    animations = {name: build_animation(name) for name in ANIMATIONS}

    preview = Image.open(OUT_DIR / "idle" / "frame_0.png")
    preview.save(OUT_DIR / "preview.png")

    (OUT_DIR / "manifest.json").write_text(
        json.dumps(
            {"animations": animations, "source": "Dark Assassin (paid, commercial-use license)"},
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"Built humanoid rig template ({len(ANIMATIONS)} animations, Dark Assassin frame sequences) in {OUT_DIR}")


if __name__ == "__main__":
    build()

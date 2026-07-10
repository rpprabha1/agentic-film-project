"""One-time preprocessing: extract 8 evenly-sampled frames per animation
from the "Dark Assassin" pack's `Frames/<animation>/` pre-rendered PNG
sequences (paid asset, commercial-use license -- see assets/CREDITS.md)
directly out of assets/DarkAssassinAnimations.zip, without permanently
vendoring the ~350 unused raw frames.

    python src/vendor_dark_assassin_frames.py

Writes assets/source/dark_assassin/<animation>/frame_0..7.png for every
animation in ANIMATIONS.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

ZIP_PATH = Path(__file__).resolve().parent.parent / "assets" / "DarkAssassinAnimations.zip"
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "source" / "dark_assassin"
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


def sample_indices(count: int, num_samples: int) -> list[int]:
    if count <= num_samples:
        return list(range(count))
    return [round(i * (count - 1) / (num_samples - 1)) for i in range(num_samples)]


def vendor() -> None:
    with zipfile.ZipFile(ZIP_PATH) as archive:
        for animation in ANIMATIONS:
            prefix = f"DarkAssassinAnimations/Frames/{animation}/"
            members = sorted(n for n in archive.namelist() if n.startswith(prefix) and n.lower().endswith(".png"))
            indices = sample_indices(len(members), NUM_FRAMES)

            out_dir = OUT_DIR / animation
            out_dir.mkdir(parents=True, exist_ok=True)
            for i, member_index in enumerate(indices):
                data = archive.read(members[member_index])
                (out_dir / f"frame_{i}.png").write_bytes(data)

            print(f"Vendored {len(indices)} frames for '{animation}' -> {out_dir}")


if __name__ == "__main__":
    vendor()

"""Per-frame pose math and scene-frame compositing.

Placeholder-quality approximations (documented in STAGE.md):
- "idle": the whole character bobs vertically (sine wave).
- "flap_wings": only the "wing" part rotates around its own image center
  (Stage 02 rigs don't carry a joint pivot, so this is not anatomically
  perfect -- acceptable for a v1 placeholder).
"""
from __future__ import annotations

import math

from PIL import Image

from rig_loader import RigData, RigPart

CHARACTER_TARGET_HEIGHT = 130
NUM_FRAMES = 8
IDLE_BOB_PX = 4
WING_FLAP_DEGREES = 20


def scale_rig(rig: RigData, target_height: float) -> RigData:
    scale = target_height / rig.height
    new_parts = []
    for part in rig.parts:
        new_size = (max(1, round(part.image.width * scale)), max(1, round(part.image.height * scale)))
        new_image = part.image.resize(new_size, Image.LANCZOS)
        new_offset = (part.offset[0] * scale, part.offset[1] * scale)
        new_parts.append(RigPart(name=part.name, image=new_image, offset=new_offset))

    min_x = min(p.offset[0] for p in new_parts)
    min_y = min(p.offset[1] for p in new_parts)
    max_x = max(p.offset[0] + p.image.width for p in new_parts)
    max_y = max(p.offset[1] + p.image.height for p in new_parts)
    return RigData(parts=new_parts, bbox=(min_x, min_y, max_x, max_y))


def paste_character(
    canvas: Image.Image,
    rig: RigData,
    mark: tuple[float, float],
    animation: str,
    frame_index: int,
    num_frames: int = NUM_FRAMES,
) -> None:
    mark_x, mark_y = mark
    anchor_x = mark_x - rig.width / 2 - rig.bbox[0]
    anchor_y = mark_y - rig.height - rig.bbox[1]

    bob = 0.0
    if animation == "idle":
        bob = IDLE_BOB_PX * math.sin(2 * math.pi * frame_index / num_frames)

    for part in rig.parts:
        image = part.image
        px = anchor_x + part.offset[0]
        py = anchor_y + part.offset[1] + bob

        if animation == "flap_wings" and part.name == "wing":
            angle = WING_FLAP_DEGREES * math.sin(2 * math.pi * frame_index / num_frames)
            rotated = image.rotate(angle, expand=True, resample=Image.BICUBIC)
            px -= (rotated.width - image.width) / 2
            py -= (rotated.height - image.height) / 2
            image = rotated

        canvas.paste(image, (round(px), round(py)), image)


def compose_scene_frame(
    background: Image.Image,
    characters: list[tuple[RigData, tuple[float, float], str]],
    frame_index: int,
    num_frames: int = NUM_FRAMES,
) -> Image.Image:
    canvas = background.copy().convert("RGBA")
    for rig, mark, animation in characters:
        paste_character(canvas, rig, mark, animation, frame_index, num_frames)
    return canvas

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


def paste_frame_character(
    canvas: Image.Image,
    frames: list[Image.Image],
    mark: tuple[float, float],
    frame_index: int,
    target_height: float = CHARACTER_TARGET_HEIGHT,
) -> None:
    """Paste a pre-rendered whole-character frame (e.g. Dark Assassin) --
    no parts/bones, just position+scale+paste. See ARCHITECTURE.md for why
    this exists alongside the parts-based renderer above (an earlier
    attempt to render a real hierarchical DragonBones skeleton was
    abandoned -- its transform math didn't render correctly and reverse-
    engineering DragonBones' exact semantics was an open-ended rabbit
    hole)."""
    frame = frames[frame_index % len(frames)]
    scale = target_height / frame.height
    new_size = (max(1, round(frame.width * scale)), max(1, round(frame.height * scale)))
    scaled = frame.resize(new_size, Image.LANCZOS)

    mark_x, mark_y = mark
    px = mark_x - scaled.width / 2
    py = mark_y - scaled.height  # feet at the mark, matching the flat-rig anchor convention

    canvas.paste(scaled, (round(px), round(py)), scaled)


def compose_scene_frame(
    background: Image.Image,
    paste_fns: list,
    frame_index: int,
    num_frames: int = NUM_FRAMES,
) -> Image.Image:
    """`paste_fns` is a list of callables built via `functools.partial` over
    `paste_character`/`paste_frame_character` (with everything except
    `canvas`/`frame_index` pre-bound as keywords) -- lets the caller mix
    flat-rig and pre-rendered-frame characters uniformly. `frame_index`
    MUST be passed as a keyword here: partial-bound keyword args and a
    positionally-supplied frame_index can land on different parameters
    depending on each function's signature (canvas is always positional-1,
    but frame_index isn't always positional-2) -- keyword dispatch avoids
    that entirely by matching on name instead of position."""
    canvas = background.copy().convert("RGBA")
    for fn in paste_fns:
        fn(canvas, frame_index=frame_index)
    return canvas

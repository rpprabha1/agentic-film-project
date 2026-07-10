"""Canvas/placeholder-blocking constants, kept identical to Stage 04's
camera.py (own copy, Rule 2/3) so characters land at the same ground
position here as they did when Stage 04 computed camera framing around
them -- otherwise a character would visually jump between stages.
"""
from __future__ import annotations

from schema import DialogueLine, Scene

CANVAS_SIZE = (960, 540)
HORIZON_Y = 380
MARK_Y = HORIZON_Y - 60


def placeholder_mark(index: int, total: int) -> tuple[float, float]:
    x = (index + 1) / (total + 1) * CANVAS_SIZE[0]
    return x, MARK_Y


def characters_in_scene(scene: Scene) -> list[str]:
    seen = []
    for beat in scene.beats:
        if isinstance(beat, DialogueLine) and beat.character_id not in seen:
            seen.append(beat.character_id)
    return seen

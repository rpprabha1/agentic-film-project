"""Camera-rect math and placeholder blocking marks, plus shot image rendering.

Canvas convention matches Stage 03's environment layers: 960x540, ground
plane starting at HORIZON_Y=380. Placeholder marks are NOT real staging --
see the Stage 03/04 scope-split note in ARCHITECTURE.md -- just evenly
spaced x-positions along the ground line, used only to compute where a
"medium"/"close_up" shot centers its camera_rect.
"""
from __future__ import annotations

from PIL import Image, ImageDraw

from schema import CameraRect

CANVAS_SIZE = (960, 540)
HORIZON_Y = 380
MARK_Y = HORIZON_Y - 60

SHOT_FRACTIONS = {
    "wide": (1.0, 1.0),
    "medium": (0.6, 0.7),
    "close_up": (0.35, 0.45),
}


def placeholder_mark(index: int, total: int) -> tuple[float, float]:
    x = (index + 1) / (total + 1) * CANVAS_SIZE[0]
    return x, MARK_Y


def compute_camera_rect(shot_type: str, focus_mark: tuple[float, float] | None) -> CameraRect:
    width_frac, height_frac = SHOT_FRACTIONS[shot_type]
    width = width_frac * CANVAS_SIZE[0]
    height = height_frac * CANVAS_SIZE[1]

    if focus_mark is None:
        cx, cy = CANVAS_SIZE[0] / 2, CANVAS_SIZE[1] / 2
    else:
        cx, cy = focus_mark

    x = max(0, min(cx - width / 2, CANVAS_SIZE[0] - width))
    y = max(0, min(cy - height / 2, CANVAS_SIZE[1] - height))

    return CameraRect(x=x, y=y, width=width, height=height)


def render_shot_images(background_path: str, camera_rect: CameraRect, preview_out: str, crop_out: str) -> None:
    background = Image.open(background_path).convert("RGBA")
    if background.size != CANVAS_SIZE:
        background = background.resize(CANVAS_SIZE)

    overlay = background.copy()
    draw = ImageDraw.Draw(overlay)
    rect = [camera_rect.x, camera_rect.y, camera_rect.x + camera_rect.width, camera_rect.y + camera_rect.height]
    draw.rectangle(rect, outline=(230, 30, 30, 255), width=4)
    overlay.save(preview_out)

    crop_box = (
        int(camera_rect.x),
        int(camera_rect.y),
        int(camera_rect.x + camera_rect.width),
        int(camera_rect.y + camera_rect.height),
    )
    cropped = background.crop(crop_box)
    target_width = 640
    scale = target_width / cropped.width
    target_height = int(cropped.height * scale)
    cropped.resize((target_width, target_height)).save(crop_out)

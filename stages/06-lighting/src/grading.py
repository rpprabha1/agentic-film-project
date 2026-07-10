"""Deterministic color-grade compositing: tint overlay + brightness/contrast
+ optional vignette. No physics sim, per README's tech table -- just image
post-processing on frames Stage 05 already composited.
"""
from __future__ import annotations

import math

from PIL import Image, ImageEnhance

LIGHTING_PRESETS = {
    "bright_day": {"tint": "#FFF4D6", "tint_opacity": 0.08, "brightness": 1.05, "contrast": 1.05, "vignette": False},
    "golden_hour": {"tint": "#FF9E4A", "tint_opacity": 0.22, "brightness": 1.08, "contrast": 1.05, "vignette": False},
    "overcast": {"tint": "#8FA3B0", "tint_opacity": 0.18, "brightness": 0.92, "contrast": 0.95, "vignette": False},
    "moody_dusk": {"tint": "#4A3B7C", "tint_opacity": 0.28, "brightness": 0.82, "contrast": 1.10, "vignette": True},
}


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def make_vignette_mask(size: tuple[int, int], strength: float = 0.4) -> Image.Image:
    """A small radial gradient (dark at edges) resized up -- cheap and smooth."""
    small_size = 100
    small = Image.new("L", (small_size, small_size), 0)
    center = small_size / 2
    max_dist = math.hypot(center, center)
    pixels = small.load()
    for y in range(small_size):
        for x in range(small_size):
            dist = math.hypot(x - center, y - center) / max_dist
            pixels[x, y] = int(255 * min(1.0, dist**2 * strength))
    return small.resize(size, Image.BILINEAR)


def apply_lighting(image: Image.Image, preset: dict) -> Image.Image:
    img = image.convert("RGB")
    img = ImageEnhance.Brightness(img).enhance(preset["brightness"])
    img = ImageEnhance.Contrast(img).enhance(preset["contrast"])

    tint_layer = Image.new("RGB", img.size, _hex_to_rgb(preset["tint"]))
    img = Image.blend(img, tint_layer, preset["tint_opacity"])

    if preset["vignette"]:
        vignette_mask = make_vignette_mask(img.size)
        black = Image.new("RGB", img.size, (0, 0, 0))
        img.paste(black, (0, 0), vignette_mask)

    return img

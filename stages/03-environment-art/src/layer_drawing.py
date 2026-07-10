"""Pillow helpers for drawing procedural multiplane depth layers.

Canvas convention: (960, 540). `horizon_y` is where the ground plane
begins; `far`/`mid` layer silhouettes sit just above it. All layers other
than `sky` and `ground` are transparent except for their drawn shapes, so
they can be stacked in z-order (sky -> far -> mid -> ground, plus optional
bunting on top of mid) to reconstruct a full scene.
"""
from __future__ import annotations

import random

from PIL import Image, ImageDraw

CANVAS_SIZE = (960, 540)
HORIZON_Y = 380


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def draw_sky_gradient(top_hex: str, horizon_hex: str) -> Image.Image:
    img = Image.new("RGB", CANVAS_SIZE)
    top = _hex_to_rgb(top_hex)
    horizon = _hex_to_rgb(horizon_hex)
    height = CANVAS_SIZE[1]
    for y in range(height):
        t = y / max(height - 1, 1)
        r = int(top[0] + (horizon[0] - top[0]) * t)
        g = int(top[1] + (horizon[1] - top[1]) * t)
        b = int(top[2] + (horizon[2] - top[2]) * t)
        ImageDraw.Draw(img).line([(0, y), (CANVAS_SIZE[0], y)], fill=(r, g, b))
    return img.convert("RGBA")


def draw_ground_plane(color_hex: str) -> Image.Image:
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, HORIZON_Y, CANVAS_SIZE[0], CANVAS_SIZE[1]], fill=_hex_to_rgb(color_hex) + (255,))
    return img


def draw_hill_silhouette(color_hex: str) -> Image.Image:
    """A gentle rolling-hill silhouette for the 'far' layer (village archetype)."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    width, _ = CANVAS_SIZE
    points = [(0, HORIZON_Y)]
    rng = random.Random(42)
    x = 0
    while x <= width:
        bump_height = rng.randint(20, 60)
        points.append((x, HORIZON_Y - bump_height))
        x += width // 6
    points.append((width, HORIZON_Y))
    points.append((width, CANVAS_SIZE[1]))
    points.append((0, CANVAS_SIZE[1]))
    draw.polygon(points, fill=_hex_to_rgb(color_hex) + (255,))
    return img


def draw_rooftop_row(color_hex: str, count: int = 6) -> Image.Image:
    """A row of simple triangle-roof building silhouettes for the 'mid' layer (village)."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    width, _ = CANVAS_SIZE
    rng = random.Random(7)
    slot_width = width / count
    rgb = _hex_to_rgb(color_hex) + (255,)
    for i in range(count):
        cx = slot_width * (i + 0.5)
        building_width = rng.randint(int(slot_width * 0.5), int(slot_width * 0.85))
        building_height = rng.randint(50, 110)
        left = cx - building_width / 2
        right = cx + building_width / 2
        top = HORIZON_Y - building_height
        draw.rectangle([left, top, right, HORIZON_Y], fill=rgb)
        roof_peak_height = rng.randint(20, 40)
        draw.polygon([(left, top), (right, top), (cx, top - roof_peak_height)], fill=rgb)
    return img


def draw_bunting(color_hex: str, y: int = 60) -> Image.Image:
    """A row of small hanging triangle flags across the top, for festive locations."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    width, _ = CANVAS_SIZE
    rgb = _hex_to_rgb(color_hex) + (255,)
    draw.line([(0, y), (width, y)], fill=(60, 60, 60, 255), width=3)
    flag_width = 30
    flag_height = 40
    x = 10
    while x < width:
        draw.polygon(
            [(x, y), (x + flag_width, y), (x + flag_width / 2, y + flag_height)],
            fill=rgb,
        )
        x += flag_width + 15
    return img


def draw_fence_silhouette(color_hex: str) -> Image.Image:
    """A distant fence/wall silhouette for the 'far' layer (junkyard archetype)."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    width, _ = CANVAS_SIZE
    rgb = _hex_to_rgb(color_hex) + (255,)
    post_top = HORIZON_Y - 70
    draw.rectangle([0, post_top + 20, width, post_top + 35], fill=rgb)  # top rail
    x = 0
    while x <= width:
        draw.rectangle([x, post_top, x + 8, HORIZON_Y], fill=rgb)
        x += 40
    return img


def draw_scrap_piles(color_hex: str, count: int = 4) -> Image.Image:
    """Stacked irregular scrap-pile silhouettes for the 'mid' layer (junkyard archetype)."""
    img = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    width, _ = CANVAS_SIZE
    rng = random.Random(13)
    slot_width = width / count
    rgb = _hex_to_rgb(color_hex) + (255,)
    for i in range(count):
        cx = slot_width * (i + 0.5)
        base_width = rng.randint(int(slot_width * 0.6), int(slot_width * 0.9))
        pile_height = rng.randint(60, 130)
        left = cx - base_width / 2
        right = cx + base_width / 2
        # a rough stack of 2-3 overlapping rectangles of decreasing width, for a "pile" silhouette
        layers = rng.randint(2, 3)
        for layer_index in range(layers):
            layer_top = HORIZON_Y - pile_height * (layer_index + 1) / layers
            shrink = (base_width * 0.15) * layer_index
            draw.rectangle([left + shrink, layer_top, right - shrink, HORIZON_Y], fill=rgb)
    return img


def compose_layers(layer_images: list[Image.Image]) -> Image.Image:
    """Flatten layers in back-to-front order into one preview image."""
    canvas = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    for layer in layer_images:
        canvas.paste(layer, (0, 0), layer)
    return canvas

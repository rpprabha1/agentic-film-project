"""Crude amplitude-driven lip sync: no phoneme analysis, just a dark
ellipse at the humanoid mouth's computed on-screen position, sized by the
dialogue audio's volume envelope. See the ARCHITECTURE.md entry for why
(neither rig supports real lip sync at this fidelity).

Only reads rig *metadata* (skeleton.json + texture.json), not the actual
texture image -- much lighter than redoing Stage 05's full compositing.
"""
from __future__ import annotations

import json
import math
import wave
from pathlib import Path

from PIL import Image, ImageDraw

CHARACTER_TARGET_HEIGHT = 130  # must match Stage 05's posing.py convention
MOUTH_BASE_WIDTH = 14
MOUTH_BASE_HEIGHT = 10


def load_rig_metadata(skeleton_path: str, texture_json_path: str) -> dict[str, dict]:
    skeleton = json.loads(Path(skeleton_path).read_text(encoding="utf-8"))
    texture_meta = json.loads(Path(texture_json_path).read_text(encoding="utf-8"))

    bone_offsets = {
        bone["name"]: (bone["transform"]["x"], bone["transform"]["y"])
        for bone in skeleton["armature"][0]["bone"]
        if "transform" in bone
    }
    sub_textures = {sub["name"]: sub for sub in texture_meta["SubTexture"]}

    parts = {}
    for name, offset in bone_offsets.items():
        sub = sub_textures[name]
        parts[name] = {"offset": offset, "size": (sub["width"], sub["height"])}
    return parts


def compute_natural_bbox(parts: dict[str, dict]) -> tuple[float, float, float, float]:
    min_x = min(p["offset"][0] for p in parts.values())
    min_y = min(p["offset"][1] for p in parts.values())
    max_x = max(p["offset"][0] + p["size"][0] for p in parts.values())
    max_y = max(p["offset"][1] + p["size"][1] for p in parts.values())
    return min_x, min_y, max_x, max_y


def compute_mouth_canvas_position(parts: dict[str, dict], mark: tuple[float, float]) -> tuple[float, float]:
    """Where the "mouth" part lands on the full 960x540 canvas, at the same
    scale/anchor convention Stage 05's posing.py uses for character placement."""
    if "mouth" not in parts:
        raise KeyError("This rig has no 'mouth' part (e.g. the bird archetype)")

    min_x, min_y, max_x, max_y = compute_natural_bbox(parts)
    natural_height = max_y - min_y
    scale = CHARACTER_TARGET_HEIGHT / natural_height

    mark_x, mark_y = mark
    anchor_x = mark_x - (max_x - min_x) * scale / 2 - min_x * scale
    anchor_y = mark_y - natural_height * scale - min_y * scale

    mouth = parts["mouth"]
    mouth_x = anchor_x + mouth["offset"][0] * scale + mouth["size"][0] * scale / 2
    mouth_y = anchor_y + mouth["offset"][1] * scale + mouth["size"][1] * scale / 2
    return mouth_x, mouth_y


def canvas_to_crop_position(
    canvas_pos: tuple[float, float], camera_rect, crop_target_width: int = 640
) -> tuple[float, float]:
    """Map a full-canvas position into a shot's cropped+scaled frame coordinates
    -- same scale factor Stages 04/05 use for crop.png / performance frames."""
    scale = crop_target_width / camera_rect.width
    local_x = (canvas_pos[0] - camera_rect.x) * scale
    local_y = (canvas_pos[1] - camera_rect.y) * scale
    return local_x, local_y


def extract_amplitude_envelope(wav_path: str, num_samples: int = 8) -> list[float]:
    """RMS amplitude per equal time-chunk, normalized so the loudest chunk = 1.0."""
    with wave.open(wav_path, "rb") as wav_file:
        n_frames = wav_file.getnframes()
        raw = wav_file.readframes(n_frames)
        sample_width = wav_file.getsampwidth()

    if sample_width != 2:
        raise ValueError(f"Expected 16-bit PCM audio, got sample width {sample_width}")

    total_samples = len(raw) // 2
    chunk_size = max(1, total_samples // num_samples)

    envelope = []
    for i in range(num_samples):
        start = i * chunk_size * 2
        end = start + chunk_size * 2 if i < num_samples - 1 else len(raw)
        chunk = raw[start:end]
        if not chunk:
            envelope.append(0.0)
            continue
        values = [
            int.from_bytes(chunk[j : j + 2], byteorder="little", signed=True) for j in range(0, len(chunk) - 1, 2)
        ]
        rms = math.sqrt(sum(v * v for v in values) / len(values)) if values else 0.0
        envelope.append(rms)

    max_rms = max(envelope) if any(envelope) else 1.0
    return [v / max_rms if max_rms > 0 else 0.0 for v in envelope]


def draw_mouth_overlay(image: Image.Image, position: tuple[float, float], amplitude: float) -> Image.Image:
    img = image.copy()
    draw = ImageDraw.Draw(img)
    x, y = position
    width = MOUTH_BASE_WIDTH
    height = MOUTH_BASE_HEIGHT * (0.3 + 0.7 * amplitude)
    draw.ellipse([x - width / 2, y - height / 2, x + width / 2, y + height / 2], fill=(40, 20, 20))
    return img

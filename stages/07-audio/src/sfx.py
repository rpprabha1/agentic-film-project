"""Procedural sound effects -- self-synthesized via `wave`/`math`, zero
external assets, zero licensing question (matches Stage 03's procedural
background-art precedent).
"""
from __future__ import annotations

import math
import random
import struct
import wave

SAMPLE_RATE = 22050


def synthesize_whoosh(output_path: str, duration: float = 0.6) -> float:
    """A downward frequency sweep + light noise, shaped by a rise-fall envelope."""
    num_samples = int(duration * SAMPLE_RATE)
    samples = []
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        progress = i / num_samples
        freq = 800 - 650 * progress
        envelope = math.sin(math.pi * progress)
        noise = random.uniform(-1, 1) * 0.3
        value = (math.sin(2 * math.pi * freq * t) * 0.7 + noise) * envelope
        samples.append(value)

    with wave.open(output_path, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(SAMPLE_RATE)
        frames = b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples)
        wav_file.writeframes(frames)

    return duration

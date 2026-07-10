import struct
import wave
from pathlib import Path

from PIL import Image

from lipsync import (
    canvas_to_crop_position,
    compute_mouth_canvas_position,
    compute_natural_bbox,
    draw_mouth_overlay,
    extract_amplitude_envelope,
    load_rig_metadata,
)
from schema import CameraRect

FIXTURES = Path(__file__).parent / "fixtures"


def make_test_wav(path, amplitudes, sample_rate=8000, chunk_duration=0.1):
    """A WAV whose RMS amplitude follows the given per-chunk pattern."""
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for amp in amplitudes:
            num_samples = int(sample_rate * chunk_duration)
            value = int(amp * 32767)
            frames.extend(struct.pack("<h", value) * num_samples)
        wav_file.writeframes(bytes(frames))


def test_load_rig_metadata_humanoid_has_mouth():
    parts = load_rig_metadata(
        str(FIXTURES / "humanoid_rig" / "skeleton.json"), str(FIXTURES / "humanoid_rig" / "texture.json")
    )
    assert "mouth" in parts
    assert parts["mouth"]["offset"] == (8, 16)
    assert parts["mouth"]["size"] == (6, 4)


def test_load_rig_metadata_bird_has_no_mouth():
    parts = load_rig_metadata(str(FIXTURES / "bird_rig" / "skeleton.json"), str(FIXTURES / "bird_rig" / "texture.json"))
    assert "mouth" not in parts


def test_compute_natural_bbox():
    parts = load_rig_metadata(
        str(FIXTURES / "humanoid_rig" / "skeleton.json"), str(FIXTURES / "humanoid_rig" / "texture.json")
    )
    min_x, min_y, max_x, max_y = compute_natural_bbox(parts)
    assert (min_x, min_y) == (0, 0)  # head at (0,0) is the topmost/leftmost
    assert max_y == 45  # body offset y=20 + height 25


def test_compute_mouth_canvas_position_is_near_mark():
    parts = load_rig_metadata(
        str(FIXTURES / "humanoid_rig" / "skeleton.json"), str(FIXTURES / "humanoid_rig" / "texture.json")
    )
    x, y = compute_mouth_canvas_position(parts, mark=(500, 300))
    # mouth should land reasonably close to the mark (within the scaled character's extent)
    assert 400 < x < 600
    assert 200 < y < 400


def test_canvas_to_crop_position_scales_correctly():
    rect = CameraRect(x=0, y=0, width=960, height=540)
    local = canvas_to_crop_position((480, 270), rect, crop_target_width=640)
    assert local == (480 * 640 / 960, 270 * 640 / 960)


def test_extract_amplitude_envelope_loud_then_quiet(tmp_path):
    wav_path = tmp_path / "test.wav"
    make_test_wav(wav_path, amplitudes=[1.0, 1.0, 0.1, 0.1])
    envelope = extract_amplitude_envelope(str(wav_path), num_samples=4)

    assert len(envelope) == 4
    assert envelope[0] > envelope[2]
    assert max(envelope) == 1.0  # normalized so loudest chunk hits 1.0


def test_draw_mouth_overlay_changes_pixels():
    img = Image.new("RGB", (100, 100), (200, 200, 200))
    overlaid = draw_mouth_overlay(img, position=(50, 50), amplitude=1.0)
    assert overlaid.getpixel((50, 50)) != (200, 200, 200)


def test_draw_mouth_overlay_does_not_mutate_original():
    img = Image.new("RGB", (100, 100), (200, 200, 200))
    draw_mouth_overlay(img, position=(50, 50), amplitude=1.0)
    assert img.getpixel((50, 50)) == (200, 200, 200)

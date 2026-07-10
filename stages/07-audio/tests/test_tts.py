"""Real pyttsx3/SAPI calls -- a local OS capability (like Pillow), not a
cross-stage dependency, so these run for real rather than being mocked
(only Ollama calls are mocked, per the established pattern)."""
import wave
from pathlib import Path

import pytest

from tts import TTSError, pitch_shift_up, synthesize


def test_synthesize_writes_a_wav_file(tmp_path):
    output_path = tmp_path / "line.wav"
    duration = synthesize("Hello there.", "david", "normal", str(output_path))
    assert output_path.exists()
    assert duration > 0


def test_synthesize_zira_voice_works(tmp_path):
    output_path = tmp_path / "line.wav"
    duration = synthesize("Oh, hi there!", "zira", "normal", str(output_path))
    assert output_path.exists()
    assert duration > 0


def test_synthesize_fast_rate_is_shorter_than_slow(tmp_path):
    slow_path = tmp_path / "slow.wav"
    fast_path = tmp_path / "fast.wav"
    slow_duration = synthesize("This is a somewhat longer test sentence for timing.", "david", "slow", str(slow_path))
    fast_duration = synthesize("This is a somewhat longer test sentence for timing.", "david", "fast", str(fast_path))
    assert fast_duration < slow_duration


def test_synthesize_unknown_voice_raises(tmp_path):
    with pytest.raises(TTSError):
        synthesize("Hello", "morgan_freeman", "normal", str(tmp_path / "x.wav"))


def test_synthesize_unknown_rate_raises(tmp_path):
    with pytest.raises(TTSError):
        synthesize("Hello", "david", "warp_speed", str(tmp_path / "x.wav"))


def test_pitch_shift_up_increases_framerate_and_shortens_duration(tmp_path):
    original_path = tmp_path / "line.wav"
    shifted_path = tmp_path / "line_shifted.wav"
    original_duration = synthesize("A test sentence for pitch shifting.", "david", "normal", str(original_path))

    with wave.open(str(original_path), "rb") as wav_file:
        original_framerate = wav_file.getframerate()
        original_frames = wav_file.getnframes()

    new_duration = pitch_shift_up(str(original_path), str(shifted_path), factor=1.3)

    with wave.open(str(shifted_path), "rb") as wav_file:
        assert wav_file.getframerate() == int(original_framerate * 1.3)
        assert wav_file.getnframes() == original_frames  # same samples, just replayed faster

    assert new_duration < original_duration


def test_pitch_shift_up_can_overwrite_input_path(tmp_path):
    path = tmp_path / "line.wav"
    synthesize("Overwrite test.", "zira", "normal", str(path))
    duration = pitch_shift_up(str(path), str(path), factor=1.3)
    assert path.exists()
    assert duration > 0

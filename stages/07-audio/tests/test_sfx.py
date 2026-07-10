import wave

from sfx import synthesize_whoosh


def test_synthesize_whoosh_writes_valid_wav(tmp_path):
    output_path = tmp_path / "whoosh.wav"
    duration = synthesize_whoosh(str(output_path), duration=0.5)

    assert output_path.exists()
    assert abs(duration - 0.5) < 0.01

    with wave.open(str(output_path), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getnframes() > 0


def test_synthesize_whoosh_default_duration(tmp_path):
    output_path = tmp_path / "whoosh.wav"
    duration = synthesize_whoosh(str(output_path))
    assert duration == 0.6

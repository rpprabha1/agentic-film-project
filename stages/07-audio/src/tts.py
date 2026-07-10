"""Thin wrapper over Windows SAPI voices via pyttsx3 -- offline, no model
download, no licensing question (see the ARCHITECTURE.md entry on why this
was chosen over README's originally-suggested ChatTTS).
"""
from __future__ import annotations

import wave

import pyttsx3

VOICE_NAME_HINTS = {"david": "david", "zira": "zira"}
RATE_DELTAS = {"slow": -50, "normal": 0, "fast": 50}
DEFAULT_RATE_WPM = 190


class TTSError(RuntimeError):
    pass


def _find_voice_id(engine, hint: str) -> str:
    for voice in engine.getProperty("voices"):
        if hint.lower() in voice.name.lower():
            return voice.id
    raise TTSError(f"No installed SAPI voice matching {hint!r}")


def synthesize(text: str, voice_id: str, rate: str, output_path: str) -> float:
    """Synthesize `text` to a WAV file at output_path; returns duration in seconds."""
    if voice_id not in VOICE_NAME_HINTS:
        raise TTSError(f"Unknown voice_id {voice_id!r}, expected one of {list(VOICE_NAME_HINTS)}")
    if rate not in RATE_DELTAS:
        raise TTSError(f"Unknown rate {rate!r}, expected one of {list(RATE_DELTAS)}")

    engine = pyttsx3.init()
    sapi_voice_id = _find_voice_id(engine, VOICE_NAME_HINTS[voice_id])
    engine.setProperty("voice", sapi_voice_id)
    engine.setProperty("rate", DEFAULT_RATE_WPM + RATE_DELTAS[rate])
    engine.save_to_file(text, output_path)
    engine.runAndWait()

    with wave.open(output_path, "rb") as wav_file:
        duration = wav_file.getnframes() / wav_file.getframerate()
    return duration


def pitch_shift_up(input_path: str, output_path: str, factor: float) -> float:
    """Naive 'chipmunk' pitch-up: replay the same samples at a higher
    framerate (faster + higher-pitched, no resampling of the waveform
    itself). Simple, no new dependencies -- see the ARCHITECTURE.md entry
    on styling bird-character voices. Returns the new duration in seconds.
    """
    with wave.open(input_path, "rb") as wav_in:
        params = wav_in.getparams()
        frames = wav_in.readframes(wav_in.getnframes())

    new_framerate = int(params.framerate * factor)
    with wave.open(output_path, "wb") as wav_out:
        wav_out.setnchannels(params.nchannels)
        wav_out.setsampwidth(params.sampwidth)
        wav_out.setframerate(new_framerate)
        wav_out.writeframes(frames)

    with wave.open(output_path, "rb") as wav_out:
        duration = wav_out.getnframes() / wav_out.getframerate()
    return duration

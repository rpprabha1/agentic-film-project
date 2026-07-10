"""Thin wrapper around the ffmpeg CLI -- chosen over Remotion for this
stage (see the ARCHITECTURE.md entry): this stage's job is stitching
existing frame-sequence GIFs + WAV audio into an MP4, which a single
lightweight binary handles without a Node/React/Chromium stack.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from schema import AudioCue, Shot

FFMPEG_BIN = os.environ.get("FFMPEG_BIN", "ffmpeg")
CANVAS_SIZE = (640, 480)
FPS = 10
AUDIO_SAMPLE_RATE = 22050


class FfmpegError(RuntimeError):
    pass


def run_ffmpeg(args: list[str]) -> None:
    result = subprocess.run(
        [FFMPEG_BIN, "-y", *args],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise FfmpegError(f"ffmpeg failed (args={args}): {result.stderr[-2000:]}")


def normalize_audio(input_path: str, output_path: str) -> None:
    run_ffmpeg(["-i", input_path, "-ar", str(AUDIO_SAMPLE_RATE), "-ac", "1", output_path])


def build_audio_track(cues: list[AudioCue], duration_hint: float, output_path: str, tmp_dir: Path) -> float:
    """Build one mixed/silent WAV representing a shot's full audio; returns its duration."""
    if not cues:
        run_ffmpeg(
            ["-f", "lavfi", "-i", f"anullsrc=r={AUDIO_SAMPLE_RATE}:cl=mono", "-t", str(duration_hint), output_path]
        )
        return duration_hint

    if len(cues) == 1:
        normalize_audio(cues[0].audio_path, output_path)
        return cues[0].duration_seconds

    normalized_paths = []
    for i, cue in enumerate(cues):
        normalized_path = tmp_dir / f"norm_{i}.wav"
        normalize_audio(cue.audio_path, str(normalized_path))
        normalized_paths.append(str(normalized_path))

    inputs: list[str] = []
    for path in normalized_paths:
        inputs += ["-i", path]
    filter_str = "".join(f"[{i}:a]" for i in range(len(normalized_paths))) + f"amix=inputs={len(normalized_paths)}:duration=longest[aout]"
    run_ffmpeg([*inputs, "-filter_complex", filter_str, "-map", "[aout]", output_path])
    return max(cue.duration_seconds for cue in cues)


def build_shot_clip(shot: Shot, audio_cues: list[AudioCue], output_path: str, tmp_dir: Path) -> float:
    """Loop the shot's lip-synced GIF, mux in its audio, letterbox to CANVAS_SIZE. Returns clip duration."""
    if not shot.lip_sync:
        raise FfmpegError(f"Shot {shot.id!r} has no lip_sync (Stage 07 must run first)")

    tmp_dir.mkdir(parents=True, exist_ok=True)
    audio_path = tmp_dir / "audio.wav"
    duration = build_audio_track(audio_cues, shot.duration_hint_seconds, str(audio_path), tmp_dir)

    width, height = CANVAS_SIZE
    video_filter = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(({width}-iw)/2):(({height}-ih)/2):color=black"
    )

    run_ffmpeg(
        [
            "-stream_loop", "-1", "-i", shot.lip_sync.gif_path,
            "-i", str(audio_path),
            "-vf", video_filter,
            "-r", str(FPS),
            "-shortest",
            "-pix_fmt", "yuv420p",
            "-c:v", "libx264",
            "-c:a", "aac",
            output_path,
        ]
    )
    return duration


def concat_clips(clip_paths: list[str], output_path: str, tmp_dir: Path) -> None:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    concat_list_path = tmp_dir / "concat_list.txt"
    lines = [f"file '{Path(p).resolve().as_posix()}'" for p in clip_paths]
    concat_list_path.write_text("\n".join(lines), encoding="utf-8")

    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(concat_list_path), "-c", "copy", output_path])

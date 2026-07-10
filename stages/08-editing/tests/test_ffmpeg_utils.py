"""Real ffmpeg calls on tiny fixtures -- ffmpeg is a local OS-level tool
(like Pillow/pyttsx3 in earlier stages), not a cross-stage dependency, so
these run for real rather than being mocked."""
import subprocess
from pathlib import Path

import pytest

from ffmpeg_utils import (
    CANVAS_SIZE,
    FfmpegError,
    build_audio_track,
    build_shot_clip,
    concat_clips,
    run_ffmpeg,
)
from schema import AudioCue, CameraRect, Shot, ShotLipSync

FIXTURES = Path(__file__).parent / "fixtures"


def probe(path: str) -> str:
    import os

    ffmpeg_path = Path(os.environ.get("FFMPEG_BIN", "ffmpeg"))
    # Only swap the filename ("ffmpeg.exe" -> "ffprobe.exe"), not the whole
    # path -- the containing directory name also contains "ffmpeg".
    ffprobe_bin = str(ffmpeg_path.with_name(ffmpeg_path.name.replace("ffmpeg", "ffprobe")))
    result = subprocess.run(
        [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def make_shot(**overrides) -> Shot:
    data = {
        "id": "scene_1_shot0",
        "scene_id": "scene_1",
        "order": 0,
        "shot_type": "wide",
        "focus_character_id": None,
        "beat_start": 0,
        "beat_end": 0,
        "duration_hint_seconds": 2.0,
        "camera_rect": {"x": 0, "y": 0, "width": 960, "height": 540},
        "preview_path": "x.png",
        "crop_path": "x.png",
        "lip_sync": {"frame_paths": [], "gif_path": str(FIXTURES / "tiny_animation.gif")},
    }
    data.update(overrides)
    return Shot.model_validate(data)


def make_dialogue_cue() -> AudioCue:
    return AudioCue(
        id="cue1",
        type="dialogue",
        scene_id="scene_1",
        shot_id="scene_1_shot0",
        beat_index=0,
        character_id="test_bird",
        audio_path=str(FIXTURES / "tiny_dialogue.wav"),
        duration_seconds=0.5,
    )


def make_sfx_cue() -> AudioCue:
    return AudioCue(
        id="cue2",
        type="sfx",
        scene_id="scene_1",
        shot_id="scene_1_shot0",
        name="whoosh",
        audio_path=str(FIXTURES / "tiny_sfx.wav"),
        duration_seconds=0.3,
    )


def test_run_ffmpeg_raises_on_bad_args():
    with pytest.raises(FfmpegError):
        run_ffmpeg(["-i", "nonexistent_file.mp4", "out.mp4"])


def test_build_audio_track_no_cues_produces_silence(tmp_path):
    output_path = tmp_path / "audio.wav"
    duration = build_audio_track([], duration_hint=1.0, output_path=str(output_path), tmp_dir=tmp_path)
    assert output_path.exists()
    assert duration == 1.0
    assert abs(float(probe(str(output_path))) - 1.0) < 0.05


def test_build_audio_track_single_cue_uses_it_directly(tmp_path):
    output_path = tmp_path / "audio.wav"
    cue = make_dialogue_cue()
    duration = build_audio_track([cue], duration_hint=2.0, output_path=str(output_path), tmp_dir=tmp_path)
    assert output_path.exists()
    assert duration == 0.5


def test_build_audio_track_multiple_cues_mixes_them(tmp_path):
    output_path = tmp_path / "audio.wav"
    duration = build_audio_track(
        [make_dialogue_cue(), make_sfx_cue()], duration_hint=2.0, output_path=str(output_path), tmp_dir=tmp_path
    )
    assert output_path.exists()
    assert duration == 0.5  # max of the two cue durations
    assert abs(float(probe(str(output_path))) - 0.5) < 0.05


def test_build_shot_clip_with_audio(tmp_path):
    shot = make_shot()
    clip_path = tmp_path / "clip.mp4"
    duration = build_shot_clip(shot, [make_dialogue_cue()], str(clip_path), tmp_path / "tmp")

    assert clip_path.exists()
    assert duration == 0.5
    assert abs(float(probe(str(clip_path))) - 0.5) < 0.1


def test_build_shot_clip_without_audio_uses_duration_hint(tmp_path):
    shot = make_shot(duration_hint_seconds=1.2)
    clip_path = tmp_path / "clip.mp4"
    duration = build_shot_clip(shot, [], str(clip_path), tmp_path / "tmp")

    assert clip_path.exists()
    assert duration == 1.2


def test_build_shot_clip_missing_lip_sync_raises(tmp_path):
    shot = make_shot(lip_sync=None)
    with pytest.raises(FfmpegError):
        build_shot_clip(shot, [], str(tmp_path / "clip.mp4"), tmp_path / "tmp")


def test_concat_clips_produces_combined_video(tmp_path):
    shot_a = make_shot(duration_hint_seconds=0.5)
    shot_b = make_shot(id="scene_1_shot1", duration_hint_seconds=0.7)
    clip_a = tmp_path / "a.mp4"
    clip_b = tmp_path / "b.mp4"
    build_shot_clip(shot_a, [], str(clip_a), tmp_path / "tmp_a")
    build_shot_clip(shot_b, [], str(clip_b), tmp_path / "tmp_b")

    final_path = tmp_path / "final.mp4"
    concat_clips([str(clip_a), str(clip_b)], str(final_path), tmp_path / "tmp_concat")

    assert final_path.exists()
    combined_duration = float(probe(str(final_path)))
    assert abs(combined_duration - 1.2) < 0.15

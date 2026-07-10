import json
import subprocess
from pathlib import Path

from build_final_cut import audio_cues_for_shot, render_editing_md, run
from schema import AudioCue, SceneState

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_PATH = FIXTURES / "scene_state.json"


def load_fixture_state() -> SceneState:
    return SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))


def test_audio_cues_for_shot_filters_correctly():
    state = load_fixture_state()
    shot0 = state.shots[0]
    shot1 = state.shots[1]

    cues0 = audio_cues_for_shot(shot0, state.audio)
    cues1 = audio_cues_for_shot(shot1, state.audio)

    assert len(cues0) == 2  # dialogue + sfx
    assert len(cues1) == 0


def test_render_editing_md_contains_key_content():
    state = load_fixture_state()
    md = render_editing_md(state)
    assert "scene_1" in md
    assert "scene_1_shot0" in md


def test_run_writes_expected_outputs(tmp_path):
    output_dir = tmp_path / "outputs"

    result = run(FIXTURE_PATH, output_dir, FIXTURES)

    assert (output_dir / "scene_state.json").exists()
    assert (output_dir / "editing.md").exists()
    assert (output_dir / "shots" / "scene_1_shot0" / "clip.mp4").exists()
    assert (output_dir / "shots" / "scene_1_shot1" / "clip.mp4").exists()
    assert (output_dir / "final_cut.mp4").exists()

    assert result.final_cut is not None
    assert result.final_cut.canvas_size == (640, 480)
    assert result.final_cut.duration_seconds > 0

    written = json.loads((output_dir / "scene_state.json").read_text(encoding="utf-8"))
    assert written["final_cut"]["video_path"] is not None

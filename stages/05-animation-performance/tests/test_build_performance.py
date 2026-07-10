import json
from pathlib import Path

import pytest
from PIL import Image

from build_performance import (
    DesignError,
    build_shot_performance,
    classify_character_animation,
    extract_json,
    parse_animation_choice,
    render_performance_md,
    render_scene_frames,
    run,
)
from ollama_client import OllamaError
from posing import NUM_FRAMES
from schema import Character, SceneState

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_PATH = FIXTURES / "scene_state.json"


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, prompt, system=None, format_json=False):
        self.calls.append(prompt)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def load_fixture_state() -> SceneState:
    return SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))


def test_extract_json_plain():
    assert json.loads(extract_json('{"animation": "idle"}'))["animation"] == "idle"


def test_extract_json_fenced():
    assert json.loads(extract_json('```json\n{"animation": "flap_wings"}\n```'))["animation"] == "flap_wings"


def test_extract_json_no_braces_raises():
    with pytest.raises(DesignError):
        extract_json("nothing here")


def test_parse_animation_choice_valid_bird():
    assert parse_animation_choice('{"animation": "flap_wings"}', "bird") == "flap_wings"


def test_parse_animation_choice_invalid_value_raises():
    with pytest.raises(DesignError):
        parse_animation_choice('{"animation": "wave"}', "bird")


def test_parse_animation_choice_flap_wings_on_humanoid_raises():
    with pytest.raises(DesignError):
        parse_animation_choice('{"animation": "flap_wings"}', "humanoid")


def test_parse_animation_choice_idle_on_humanoid_ok():
    assert parse_animation_choice('{"animation": "idle"}', "humanoid") == "idle"


def test_classify_character_animation_succeeds_first_try():
    state = load_fixture_state()
    character = state.characters[0]
    client = FakeClient(['{"animation": "flap_wings"}'])
    result = classify_character_animation(character, "a test scene", client, max_attempts=3)
    assert result == "flap_wings"


def test_classify_character_animation_retries_then_succeeds():
    state = load_fixture_state()
    character = state.characters[0]
    client = FakeClient(["not json", '{"animation": "idle"}'])
    result = classify_character_animation(character, "a test scene", client, max_attempts=3)
    assert result == "idle"
    assert "previous attempt failed" in client.calls[1]


def test_classify_character_animation_exhausts_attempts_raises():
    state = load_fixture_state()
    character = state.characters[0]
    client = FakeClient(["nope", "still nope", "nope again"])
    with pytest.raises(DesignError):
        classify_character_animation(character, "a test scene", client, max_attempts=3)


def test_classify_character_animation_handles_ollama_error():
    state = load_fixture_state()
    character = state.characters[0]
    client = FakeClient([OllamaError("connection refused"), '{"animation": "idle"}'])
    result = classify_character_animation(character, "a test scene", client, max_attempts=3)
    assert result == "idle"


def test_render_scene_frames_produces_correct_frame_count():
    state = load_fixture_state()
    characters_by_id = {c.id: c for c in state.characters}
    scene = state.scenes[0]
    background = Image.new("RGBA", (960, 540), (255, 255, 255, 255))
    client = FakeClient(['{"animation": "flap_wings"}', '{"animation": "idle"}'])

    frames, performances = render_scene_frames(scene, characters_by_id, background, client, FIXTURES)

    assert len(frames) == NUM_FRAMES
    assert all(f.size == (960, 540) for f in frames)
    assert len(performances) == 2
    assert performances[0].character_id == "test_bird"
    assert performances[0].animation == "flap_wings"
    assert performances[1].animation == "idle"


def test_build_shot_performance_writes_frames_and_gif(tmp_path):
    state = load_fixture_state()
    shot = state.shots[0]
    frames = [Image.new("RGBA", (960, 540), (i * 10, 0, 0, 255)) for i in range(NUM_FRAMES)]
    from schema import CharacterPerformance

    performances = [CharacterPerformance(character_id="test_bird", animation="idle")]

    result = build_shot_performance(shot, frames, performances, tmp_path)

    assert len(result.frame_paths) == NUM_FRAMES
    for path in result.frame_paths:
        assert Path(path).exists()
    assert Path(result.gif_path).exists()


def test_render_performance_md_contains_key_content(tmp_path):
    state = load_fixture_state()
    shot = state.shots[0]
    frames = [Image.new("RGBA", (960, 540), (255, 255, 255, 255)) for _ in range(NUM_FRAMES)]
    from schema import CharacterPerformance

    performances = [CharacterPerformance(character_id="test_bird", animation="flap_wings")]
    performance = build_shot_performance(shot, frames, performances, tmp_path)
    state = state.model_copy(update={"shots": [shot.model_copy(update={"performance": performance})]})

    md = render_performance_md(state)
    assert "scene_1" in md
    assert "test_bird" in md
    assert "flap_wings" in md


def test_run_writes_expected_outputs(tmp_path):
    client = FakeClient(['{"animation": "flap_wings"}', '{"animation": "idle"}'])
    output_dir = tmp_path / "outputs"

    result = run(FIXTURE_PATH, output_dir, FIXTURES, FIXTURES, client=client)

    assert (output_dir / "scene_state.json").exists()
    assert (output_dir / "performance.md").exists()
    shot = result.shots[0]
    assert shot.performance is not None
    assert len(shot.performance.frame_paths) == NUM_FRAMES
    assert Path(shot.performance.gif_path).exists()

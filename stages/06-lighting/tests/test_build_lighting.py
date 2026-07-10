import json
from pathlib import Path

import pytest

from build_lighting import (
    DesignError,
    build_shot_lighting,
    classify_scene_lighting,
    extract_json,
    parse_preset_choice,
    render_lighting_md,
    run,
)
from ollama_client import OllamaError
from schema import SceneState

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
    assert json.loads(extract_json('{"preset": "bright_day"}'))["preset"] == "bright_day"


def test_extract_json_fenced():
    assert json.loads(extract_json('```json\n{"preset": "golden_hour"}\n```'))["preset"] == "golden_hour"


def test_extract_json_no_braces_raises():
    with pytest.raises(DesignError):
        extract_json("nothing here")


def test_parse_preset_choice_valid():
    assert parse_preset_choice('{"preset": "moody_dusk"}') == "moody_dusk"


def test_parse_preset_choice_invalid_raises():
    with pytest.raises(DesignError):
        parse_preset_choice('{"preset": "rainy_night"}')


def test_classify_scene_lighting_succeeds_first_try():
    state = load_fixture_state()
    scene = state.scenes[0]
    location = state.locations[0]
    client = FakeClient(['{"preset": "golden_hour"}'])
    preset = classify_scene_lighting(scene, location, client, max_attempts=3)
    assert preset == "golden_hour"
    assert len(client.calls) == 1


def test_classify_scene_lighting_retries_then_succeeds():
    state = load_fixture_state()
    scene = state.scenes[0]
    location = state.locations[0]
    client = FakeClient(["not json", '{"preset": "bright_day"}'])
    preset = classify_scene_lighting(scene, location, client, max_attempts=3)
    assert preset == "bright_day"
    assert "previous attempt failed" in client.calls[1]


def test_classify_scene_lighting_exhausts_attempts_raises():
    state = load_fixture_state()
    scene = state.scenes[0]
    location = state.locations[0]
    client = FakeClient(["nope", "still nope", "nope again"])
    with pytest.raises(DesignError):
        classify_scene_lighting(scene, location, client, max_attempts=3)


def test_classify_scene_lighting_handles_ollama_error():
    state = load_fixture_state()
    scene = state.scenes[0]
    location = state.locations[0]
    client = FakeClient([OllamaError("connection refused"), '{"preset": "overcast"}'])
    preset = classify_scene_lighting(scene, location, client, max_attempts=3)
    assert preset == "overcast"


def test_build_shot_lighting_writes_frames_and_gif(tmp_path):
    state = load_fixture_state()
    shot = state.shots[0]

    result = build_shot_lighting(shot, "golden_hour", FIXTURES, tmp_path)

    assert result.preset == "golden_hour"
    assert len(result.frame_paths) == 8
    for path in result.frame_paths:
        assert Path(path).exists()
    assert Path(result.gif_path).exists()


def test_build_shot_lighting_without_performance_raises(tmp_path):
    state = load_fixture_state()
    shot = state.shots[0].model_copy(update={"performance": None})
    with pytest.raises(DesignError):
        build_shot_lighting(shot, "golden_hour", FIXTURES, tmp_path)


def test_render_lighting_md_contains_key_content(tmp_path):
    state = load_fixture_state()
    shot = state.shots[0]
    lighting = build_shot_lighting(shot, "moody_dusk", FIXTURES, tmp_path)
    state = state.model_copy(update={"shots": [shot.model_copy(update={"lighting": lighting})]})

    md = render_lighting_md(state)
    assert "scene_1" in md
    assert "moody_dusk" in md


def test_run_writes_expected_outputs(tmp_path):
    client = FakeClient(['{"preset": "golden_hour"}'])
    output_dir = tmp_path / "outputs"

    result = run(FIXTURE_PATH, output_dir, FIXTURES, client=client)

    assert (output_dir / "scene_state.json").exists()
    assert (output_dir / "lighting.md").exists()
    shot = result.shots[0]
    assert shot.lighting is not None
    assert shot.lighting.preset == "golden_hour"
    assert len(shot.lighting.frame_paths) == 8

import json
from pathlib import Path

import pytest

from build_shot_list import (
    DesignError,
    build_beats_description,
    build_shots_for_scene,
    characters_in_scene,
    classify_scene_shots,
    extract_json,
    parse_shot_breakdown,
    render_shot_list_md,
    run,
)
from ollama_client import OllamaError
from schema import SceneState

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "scene_state.json"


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


VALID_BREAKDOWN = json.dumps(
    {
        "shots": [
            {"shot_type": "wide", "focus_character_id": None, "beat_start": 0, "beat_end": 0},
            {"shot_type": "medium", "focus_character_id": "test_bird", "beat_start": 1, "beat_end": 1},
            {"shot_type": "medium", "focus_character_id": "test_person", "beat_start": 2, "beat_end": 3},
        ]
    }
)


def test_extract_json_plain():
    assert json.loads(extract_json(VALID_BREAKDOWN))["shots"]


def test_extract_json_fenced():
    text = f"```json\n{VALID_BREAKDOWN}\n```"
    assert json.loads(extract_json(text))["shots"]


def test_extract_json_no_braces_raises():
    with pytest.raises(DesignError):
        extract_json("nothing here")


def test_characters_in_scene():
    state = load_fixture_state()
    scene = state.scenes[0]
    assert characters_in_scene(scene) == ["test_bird", "test_person"]


def test_build_beats_description_includes_all_beats():
    state = load_fixture_state()
    scene = state.scenes[0]
    desc = build_beats_description(scene)
    assert desc.count("\n") == 3  # 4 beats -> 4 lines -> 3 newlines
    assert "0: [action]" in desc
    assert "1: [dialogue] test_bird:" in desc


def test_parse_shot_breakdown_valid():
    shots = parse_shot_breakdown(VALID_BREAKDOWN, num_beats=4, valid_character_ids=["test_bird", "test_person"])
    assert len(shots) == 3
    assert shots[-1]["beat_end"] == 3


def test_parse_shot_breakdown_gap_raises():
    bad = json.dumps({"shots": [{"shot_type": "wide", "focus_character_id": None, "beat_start": 0, "beat_end": 0},
                                 {"shot_type": "wide", "focus_character_id": None, "beat_start": 2, "beat_end": 3}]})
    with pytest.raises(DesignError):
        parse_shot_breakdown(bad, num_beats=4, valid_character_ids=[])


def test_parse_shot_breakdown_incomplete_coverage_raises():
    bad = json.dumps({"shots": [{"shot_type": "wide", "focus_character_id": None, "beat_start": 0, "beat_end": 1}]})
    with pytest.raises(DesignError):
        parse_shot_breakdown(bad, num_beats=4, valid_character_ids=[])


def test_parse_shot_breakdown_bad_shot_type_raises():
    bad = json.dumps({"shots": [{"shot_type": "fisheye", "focus_character_id": None, "beat_start": 0, "beat_end": 3}]})
    with pytest.raises(DesignError):
        parse_shot_breakdown(bad, num_beats=4, valid_character_ids=[])


def test_parse_shot_breakdown_medium_without_valid_focus_raises():
    bad = json.dumps({"shots": [{"shot_type": "medium", "focus_character_id": "nobody", "beat_start": 0, "beat_end": 3}]})
    with pytest.raises(DesignError):
        parse_shot_breakdown(bad, num_beats=4, valid_character_ids=["test_bird"])


def test_classify_scene_shots_succeeds_first_try():
    state = load_fixture_state()
    scene = state.scenes[0]
    client = FakeClient([VALID_BREAKDOWN])
    breakdown = classify_scene_shots(scene, ["test_bird", "test_person"], client, max_attempts=3)
    assert len(breakdown) == 3
    assert len(client.calls) == 1


def test_classify_scene_shots_retries_then_succeeds():
    state = load_fixture_state()
    scene = state.scenes[0]
    client = FakeClient(["not json", VALID_BREAKDOWN])
    breakdown = classify_scene_shots(scene, ["test_bird", "test_person"], client, max_attempts=3)
    assert len(breakdown) == 3
    assert "previous attempt failed" in client.calls[1]


def test_classify_scene_shots_exhausts_attempts_raises():
    state = load_fixture_state()
    scene = state.scenes[0]
    client = FakeClient(["nope", "still nope", "nope again"])
    with pytest.raises(DesignError):
        classify_scene_shots(scene, ["test_bird", "test_person"], client, max_attempts=3)


def test_classify_scene_shots_handles_ollama_error():
    state = load_fixture_state()
    scene = state.scenes[0]
    client = FakeClient([OllamaError("connection refused"), VALID_BREAKDOWN])
    breakdown = classify_scene_shots(scene, ["test_bird", "test_person"], client, max_attempts=3)
    assert len(breakdown) == 3


def test_build_shots_for_scene_writes_files(tmp_path):
    state = load_fixture_state()
    scene = state.scenes[0]
    location = state.locations[0]
    breakdown = json.loads(VALID_BREAKDOWN)["shots"]

    shots = build_shots_for_scene(scene, ["test_bird", "test_person"], breakdown, location, tmp_path, FIXTURE_PATH.parent)

    assert len(shots) == 3
    assert shots[0].shot_type == "wide"
    assert shots[1].focus_character_id == "test_bird"
    for shot in shots:
        assert Path(shot.preview_path).exists()
        assert Path(shot.crop_path).exists()


def test_render_shot_list_md_contains_key_content(tmp_path):
    state = load_fixture_state()
    location = state.locations[0]
    breakdown = json.loads(VALID_BREAKDOWN)["shots"]
    shots = build_shots_for_scene(state.scenes[0], ["test_bird", "test_person"], breakdown, location, tmp_path, FIXTURE_PATH.parent)
    state = state.model_copy(update={"shots": shots})
    md = render_shot_list_md(state)
    assert "scene_1" in md
    assert "wide" in md
    assert "test_bird" in md


def test_run_writes_expected_outputs(tmp_path):
    client = FakeClient([VALID_BREAKDOWN])
    output_dir = tmp_path / "outputs"

    result = run(FIXTURE_PATH, output_dir, client=client)

    assert (output_dir / "scene_state.json").exists()
    assert (output_dir / "shot_list.md").exists()
    assert len(result.shots) == 3
    for shot in result.shots:
        assert Path(shot.preview_path).exists()

import json

import pytest

from generate_story import (
    GenerationError,
    extract_json,
    generate_scene_state,
    parse_scene_state,
    render_script_md,
    run,
)
from ollama_client import OllamaError

VALID_STATE = {
    "project": {"title": "Borrowed Wings", "logline": "A flightless bird builds a glider."},
    "characters": [{"id": "pip", "name": "Pip", "description": "A flightless bird."}],
    "locations": [{"id": "workshop", "name": "Workshop", "description": "A cluttered shed."}],
    "scenes": [
        {
            "id": "scene_1",
            "location_id": "workshop",
            "summary": "Pip starts building.",
            "beats": [
                {"type": "action", "description": "Pip gathers scraps."},
                {"type": "dialogue", "character_id": "pip", "line": "This might just work."},
            ],
        }
    ],
}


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


def test_extract_json_plain():
    text = json.dumps(VALID_STATE)
    assert json.loads(extract_json(text)) == VALID_STATE


def test_extract_json_fenced():
    text = f"Sure, here you go:\n```json\n{json.dumps(VALID_STATE)}\n```"
    assert json.loads(extract_json(text)) == VALID_STATE


def test_extract_json_no_braces_raises():
    with pytest.raises(GenerationError):
        extract_json("no json here")


def test_parse_scene_state_valid():
    state = parse_scene_state(json.dumps(VALID_STATE))
    assert state.project.title == "Borrowed Wings"


def test_parse_scene_state_invalid_json_raises():
    with pytest.raises(GenerationError):
        parse_scene_state("{not valid json")


def test_parse_scene_state_schema_mismatch_raises():
    bad = json.loads(json.dumps(VALID_STATE))
    del bad["project"]["logline"]
    with pytest.raises(GenerationError):
        parse_scene_state(json.dumps(bad))


def test_generate_scene_state_succeeds_first_try():
    client = FakeClient([json.dumps(VALID_STATE)])
    state = generate_scene_state("a premise", client, max_attempts=3)
    assert state.project.title == "Borrowed Wings"
    assert len(client.calls) == 1


def test_generate_scene_state_retries_then_succeeds():
    client = FakeClient(["not json at all", json.dumps(VALID_STATE)])
    state = generate_scene_state("a premise", client, max_attempts=3)
    assert state.project.title == "Borrowed Wings"
    assert len(client.calls) == 2
    assert "previous attempt failed" in client.calls[1]


def test_generate_scene_state_exhausts_attempts_raises():
    client = FakeClient(["nope", "still nope", "nope again"])
    with pytest.raises(GenerationError):
        generate_scene_state("a premise", client, max_attempts=3)
    assert len(client.calls) == 3


def test_generate_scene_state_handles_ollama_error():
    client = FakeClient([OllamaError("connection refused"), json.dumps(VALID_STATE)])
    state = generate_scene_state("a premise", client, max_attempts=3)
    assert state.project.title == "Borrowed Wings"


def test_render_script_md_contains_key_content():
    from schema import SceneState

    state = SceneState.model_validate(VALID_STATE)
    md = render_script_md(state)
    assert "Borrowed Wings" in md
    assert "PIP" in md
    assert "This might just work." in md
    assert "Pip gathers scraps." in md


def test_run_writes_expected_files(tmp_path):
    client = FakeClient([json.dumps(VALID_STATE)])
    output_dir = tmp_path / "outputs"

    run("a premise", output_dir, client=client)

    scene_state_path = output_dir / "scene_state.json"
    script_path = output_dir / "script.md"
    assert scene_state_path.exists()
    assert script_path.exists()

    written = json.loads(scene_state_path.read_text(encoding="utf-8"))
    assert written["project"]["title"] == "Borrowed Wings"
    assert "Borrowed Wings" in script_path.read_text(encoding="utf-8")

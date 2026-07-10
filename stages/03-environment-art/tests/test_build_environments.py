import json
from pathlib import Path

import pytest

from build_environments import (
    DesignError,
    build_location_environment,
    classify_location,
    extract_json,
    parse_classification,
    render_environment_design_md,
    run,
)
from ollama_client import OllamaError
from prompts import PALETTES
from schema import Location, SceneState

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


def test_extract_json_plain():
    text = json.dumps({"archetype": "village", "is_festive": True, "palette_key": "sunny_day"})
    assert json.loads(extract_json(text))["archetype"] == "village"


def test_extract_json_fenced():
    text = '```json\n{"archetype": "junkyard", "is_festive": false, "palette_key": "dusty_rust"}\n```'
    assert json.loads(extract_json(text))["archetype"] == "junkyard"


def test_extract_json_no_braces_raises():
    with pytest.raises(DesignError):
        extract_json("nothing here")


def test_parse_classification_valid():
    archetype, is_festive, palette = parse_classification(
        '{"archetype": "village", "is_festive": true, "palette_key": "sunny_day"}'
    )
    assert archetype == "village"
    assert is_festive is True
    assert palette == PALETTES["sunny_day"]


def test_parse_classification_bad_archetype_raises():
    with pytest.raises(DesignError):
        parse_classification('{"archetype": "castle", "is_festive": true, "palette_key": "sunny_day"}')


def test_parse_classification_bad_festive_type_raises():
    with pytest.raises(DesignError):
        parse_classification('{"archetype": "village", "is_festive": "yes", "palette_key": "sunny_day"}')


def test_parse_classification_bad_palette_raises():
    with pytest.raises(DesignError):
        parse_classification('{"archetype": "village", "is_festive": true, "palette_key": "not_a_palette"}')


def test_classify_location_succeeds_first_try():
    location = Location(id="sq", name="Square", description="a village square")
    client = FakeClient(['{"archetype": "village", "is_festive": true, "palette_key": "sunny_day"}'])
    archetype, is_festive, palette = classify_location(location, client, max_attempts=3)
    assert archetype == "village"
    assert is_festive is True
    assert len(client.calls) == 1


def test_classify_location_retries_then_succeeds():
    location = Location(id="sq", name="Square", description="a village square")
    client = FakeClient(["not json", '{"archetype": "village", "is_festive": false, "palette_key": "overcast"}'])
    archetype, _festive, _palette = classify_location(location, client, max_attempts=3)
    assert archetype == "village"
    assert len(client.calls) == 2
    assert "previous attempt failed" in client.calls[1]


def test_classify_location_exhausts_attempts_raises():
    location = Location(id="sq", name="Square", description="a village square")
    client = FakeClient(["nope", "still nope", "nope again"])
    with pytest.raises(DesignError):
        classify_location(location, client, max_attempts=3)


def test_classify_location_handles_ollama_error():
    location = Location(id="sq", name="Square", description="a village square")
    client = FakeClient([OllamaError("connection refused"), '{"archetype": "village", "is_festive": false, "palette_key": "overcast"}'])
    archetype, _festive, _palette = classify_location(location, client, max_attempts=3)
    assert archetype == "village"


def test_build_location_environment_village_writes_files(tmp_path):
    location = Location(id="sq", name="Square", description="a village square")
    env = build_location_environment(location, "village", True, PALETTES["sunny_day"], tmp_path)

    assert env.archetype == "village"
    assert env.is_festive is True
    assert len(env.layers) == 4
    for layer in env.layers:
        assert Path(layer.path).exists()
    assert Path(env.preview_path).exists()


def test_build_location_environment_junkyard_writes_files(tmp_path):
    location = Location(id="dump", name="Dump", description="a junkyard")
    env = build_location_environment(location, "junkyard", False, PALETTES["dusty_rust"], tmp_path)

    assert env.archetype == "junkyard"
    assert env.is_festive is False
    layer_names = {layer.name for layer in env.layers}
    assert layer_names == {"sky", "far", "mid", "ground"}


def test_render_environment_design_md_contains_key_content():
    state = SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))
    from schema import LocationEnvironment, EnvironmentLayer

    env = LocationEnvironment(
        archetype="village",
        is_festive=True,
        palette=PALETTES["sunny_day"],
        layers=[EnvironmentLayer(name="sky", depth=0.0, path="x")],
        preview_path="outputs/environments/test_square/preview.png",
    )
    state = state.model_copy(
        update={"locations": [state.locations[0].model_copy(update={"environment": env}), state.locations[1]]}
    )
    md = render_environment_design_md(state)
    assert "Test Square" in md
    assert "village" in md


def test_run_writes_expected_outputs(tmp_path):
    client = FakeClient(
        [
            '{"archetype": "village", "is_festive": true, "palette_key": "sunny_day"}',
            '{"archetype": "junkyard", "is_festive": false, "palette_key": "dusty_rust"}',
        ]
    )
    output_dir = tmp_path / "outputs"

    result = run(FIXTURE_PATH, output_dir, client=client)

    assert (output_dir / "scene_state.json").exists()
    assert (output_dir / "environment_design.md").exists()
    assert (output_dir / "environments" / "test_square" / "preview.png").exists()
    assert (output_dir / "environments" / "test_dump" / "preview.png").exists()

    written = json.loads((output_dir / "scene_state.json").read_text(encoding="utf-8"))
    assert written["locations"][0]["environment"]["archetype"] == "village"
    assert written["locations"][1]["environment"]["archetype"] == "junkyard"
    assert result.locations[0].environment.archetype == "village"

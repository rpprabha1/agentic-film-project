import json
from pathlib import Path

import pytest

from design_characters import (
    DesignError,
    build_character_rig,
    classify_character,
    extract_json,
    parse_classification,
    render_character_design_md,
    run,
)
from ollama_client import OllamaError
from schema import Character, SceneState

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
    text = json.dumps({"archetype": "bird", "palette_key": "coral"})
    assert json.loads(extract_json(text))["archetype"] == "bird"


def test_extract_json_fenced():
    text = '```json\n{"archetype": "humanoid", "palette_key": "sky_blue"}\n```'
    assert json.loads(extract_json(text))["archetype"] == "humanoid"


def test_extract_json_no_braces_raises():
    with pytest.raises(DesignError):
        extract_json("nothing here")


def test_parse_classification_valid():
    archetype, hex_color = parse_classification('{"archetype": "bird", "palette_key": "coral"}')
    assert archetype == "bird"
    assert hex_color == "#E85D75"


def test_parse_classification_bad_archetype_raises():
    with pytest.raises(DesignError):
        parse_classification('{"archetype": "robot", "palette_key": "coral"}')


def test_parse_classification_bad_palette_raises():
    with pytest.raises(DesignError):
        parse_classification('{"archetype": "bird", "palette_key": "not_a_color"}')


def test_classify_character_succeeds_first_try():
    character = Character(id="hero", name="Hero", description="a bird hero")
    client = FakeClient(['{"archetype": "bird", "palette_key": "coral"}'])
    archetype, hex_color = classify_character(character, client, max_attempts=3)
    assert archetype == "bird"
    assert hex_color == "#E85D75"
    assert len(client.calls) == 1


def test_classify_character_retries_then_succeeds():
    character = Character(id="hero", name="Hero", description="a bird hero")
    client = FakeClient(["not json", '{"archetype": "bird", "palette_key": "coral"}'])
    archetype, _hex = classify_character(character, client, max_attempts=3)
    assert archetype == "bird"
    assert len(client.calls) == 2
    assert "previous attempt failed" in client.calls[1]


def test_classify_character_exhausts_attempts_raises():
    character = Character(id="hero", name="Hero", description="a bird hero")
    client = FakeClient(["nope", "still nope", "nope again"])
    with pytest.raises(DesignError):
        classify_character(character, client, max_attempts=3)


def test_classify_character_handles_ollama_error():
    character = Character(id="hero", name="Hero", description="a bird hero")
    client = FakeClient([OllamaError("connection refused"), '{"archetype": "bird", "palette_key": "coral"}'])
    archetype, _hex = classify_character(character, client, max_attempts=3)
    assert archetype == "bird"


def test_build_character_rig_writes_files(tmp_path):
    character = Character(id="hero", name="Hero", description="a bird hero")
    rig = build_character_rig(character, "bird", "#4A90D9", tmp_path)

    assert Path(rig.skeleton_path).exists()
    assert Path(rig.texture_json_path).exists()
    assert Path(rig.texture_png_path).exists()
    assert Path(rig.preview_path).exists()
    assert rig.archetype == "bird"
    assert rig.palette == "#4A90D9"


def test_build_character_rig_writes_frame_sets_for_humanoid(tmp_path):
    character = Character(id="hero", name="Hero", description="a humanoid hero")
    rig = build_character_rig(character, "humanoid", "#E85D75", tmp_path)

    assert rig.archetype == "humanoid"
    assert rig.skeleton_path is None
    assert rig.frame_sets is not None
    assert "idle" in rig.frame_sets
    assert "walk" in rig.frame_sets
    assert "attack" in rig.frame_sets
    for animation, paths in rig.frame_sets.items():
        assert len(paths) == 8, animation
        for path in paths:
            assert Path(path).exists(), path
    assert Path(rig.preview_path).exists()


def test_render_character_design_md_contains_key_content():
    from schema import CharacterRig

    state = SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))
    rig = CharacterRig(
        archetype="bird",
        palette="#E85D75",
        skeleton_path="x",
        texture_json_path="x",
        texture_png_path="x",
        preview_path="outputs/rigs/test_bird/preview.png",
    )
    state = state.model_copy(
        update={"characters": [state.characters[0].model_copy(update={"rig": rig}), state.characters[1]]}
    )
    md = render_character_design_md(state)
    assert "Testy" in md
    assert "bird" in md
    assert "#E85D75" in md


def test_run_writes_expected_outputs(tmp_path):
    client = FakeClient(
        [
            '{"archetype": "bird", "palette_key": "coral"}',
            '{"archetype": "humanoid", "palette_key": "sky_blue"}',
        ]
    )
    output_dir = tmp_path / "outputs"

    result = run(FIXTURE_PATH, output_dir, client=client)

    assert (output_dir / "scene_state.json").exists()
    assert (output_dir / "character_design.md").exists()
    assert (output_dir / "rigs" / "test_bird" / "preview.png").exists()
    assert (output_dir / "rigs" / "test_person" / "preview.png").exists()

    written = json.loads((output_dir / "scene_state.json").read_text(encoding="utf-8"))
    assert written["characters"][0]["rig"]["archetype"] == "bird"
    assert written["characters"][1]["rig"]["archetype"] == "humanoid"
    assert result.characters[0].rig.archetype == "bird"

import pytest
from pydantic import ValidationError

from schema import Character, CharacterRig, SceneState


def minimal_character_dict():
    return {"id": "hero", "name": "Hero", "description": "The protagonist."}


def test_character_without_rig_is_valid():
    char = Character.model_validate(minimal_character_dict())
    assert char.rig is None


def test_character_with_rig_is_valid():
    data = minimal_character_dict()
    data["rig"] = {
        "archetype": "bird",
        "palette": "#4A90D9",
        "skeleton_path": "outputs/rigs/hero/skeleton.json",
        "texture_json_path": "outputs/rigs/hero/texture.json",
        "texture_png_path": "outputs/rigs/hero/texture.png",
        "preview_path": "outputs/rigs/hero/preview.png",
    }
    char = Character.model_validate(data)
    assert char.rig.archetype == "bird"
    assert char.rig.palette == "#4A90D9"


def test_invalid_archetype_raises():
    with pytest.raises(ValidationError):
        CharacterRig.model_validate(
            {
                "archetype": "robot",
                "palette": "#000000",
                "skeleton_path": "x",
                "texture_json_path": "x",
                "texture_png_path": "x",
                "preview_path": "x",
            }
        )


def test_scene_state_with_rig_field_round_trips():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [minimal_character_dict()],
        "locations": [],
        "scenes": [],
    }
    state = SceneState.model_validate(data)
    assert state.characters[0].rig is None
    assert state.version == "0.2.0"

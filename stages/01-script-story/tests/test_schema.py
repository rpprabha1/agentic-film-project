import pytest
from pydantic import ValidationError

from schema import ActionBeat, DialogueLine, SceneState, SCHEMA_VERSION


def minimal_scene_state_dict():
    return {
        "project": {"title": "Test Film", "logline": "A test happens."},
        "characters": [{"id": "hero", "name": "Hero", "description": "The protagonist."}],
        "locations": [{"id": "room", "name": "A Room", "description": "An empty room."}],
        "scenes": [
            {
                "id": "scene_1",
                "location_id": "room",
                "summary": "Hero enters the room.",
                "beats": [
                    {"type": "action", "description": "Hero walks in."},
                    {"type": "dialogue", "character_id": "hero", "line": "Hello?"},
                ],
            }
        ],
    }


def test_valid_scene_state_parses():
    state = SceneState.model_validate(minimal_scene_state_dict())
    assert state.version == SCHEMA_VERSION
    assert state.shots == []
    assert state.audio == []
    assert isinstance(state.scenes[0].beats[0], ActionBeat)
    assert isinstance(state.scenes[0].beats[1], DialogueLine)


def test_missing_required_field_raises():
    data = minimal_scene_state_dict()
    del data["project"]["logline"]
    with pytest.raises(ValidationError):
        SceneState.model_validate(data)


def test_bad_beat_type_raises():
    data = minimal_scene_state_dict()
    data["scenes"][0]["beats"].append({"type": "song", "description": "nope"})
    with pytest.raises(ValidationError):
        SceneState.model_validate(data)


def test_shots_and_audio_default_empty():
    data = minimal_scene_state_dict()
    state = SceneState.model_validate(data)
    assert state.shots == []
    assert state.audio == []

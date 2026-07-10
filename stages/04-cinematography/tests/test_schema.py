import pytest
from pydantic import ValidationError

from schema import CameraRect, SceneState, Shot


def make_shot(**overrides):
    data = {
        "id": "scene_1_shot0",
        "scene_id": "scene_1",
        "order": 0,
        "shot_type": "wide",
        "focus_character_id": None,
        "beat_start": 0,
        "beat_end": 1,
        "duration_hint_seconds": 3.0,
        "camera_rect": {"x": 0, "y": 0, "width": 960, "height": 540},
        "preview_path": "outputs/shots/scene_1_shot0/preview.png",
        "crop_path": "outputs/shots/scene_1_shot0/crop.png",
    }
    data.update(overrides)
    return data


def test_shot_valid():
    shot = Shot.model_validate(make_shot())
    assert shot.shot_type == "wide"
    assert shot.focus_character_id is None
    assert isinstance(shot.camera_rect, CameraRect)


def test_shot_invalid_type_raises():
    with pytest.raises(ValidationError):
        Shot.model_validate(make_shot(shot_type="fisheye"))


def test_scene_state_shots_default_empty_and_version():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [],
        "scenes": [],
    }
    state = SceneState.model_validate(data)
    assert state.shots == []
    assert state.version == "0.4.0"


def test_scene_state_with_populated_shots():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [],
        "scenes": [],
        "shots": [make_shot()],
    }
    state = SceneState.model_validate(data)
    assert len(state.shots) == 1
    assert state.shots[0].id == "scene_1_shot0"

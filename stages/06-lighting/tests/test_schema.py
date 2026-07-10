import pytest
from pydantic import ValidationError

from schema import SceneState, Shot, ShotLighting


def make_shot(**overrides):
    data = {
        "id": "scene_1_shot0",
        "scene_id": "scene_1",
        "order": 0,
        "shot_type": "wide",
        "focus_character_id": None,
        "beat_start": 0,
        "beat_end": 0,
        "duration_hint_seconds": 2.0,
        "camera_rect": {"x": 0, "y": 0, "width": 960, "height": 540},
        "preview_path": "x.png",
        "crop_path": "x.png",
    }
    data.update(overrides)
    return data


def test_shot_without_lighting_is_valid():
    shot = Shot.model_validate(make_shot())
    assert shot.lighting is None


def test_shot_with_lighting_is_valid():
    data = make_shot(
        lighting={"preset": "golden_hour", "frame_paths": ["a.png", "b.png"], "gif_path": "light.gif"}
    )
    shot = Shot.model_validate(data)
    assert shot.lighting.preset == "golden_hour"


def test_invalid_preset_raises():
    with pytest.raises(ValidationError):
        ShotLighting.model_validate({"preset": "rainy_night", "frame_paths": [], "gif_path": "x.gif"})


def test_scene_state_version_is_060():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [],
        "scenes": [],
    }
    state = SceneState.model_validate(data)
    assert state.version == "0.6.0"

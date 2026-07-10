import pytest
from pydantic import ValidationError

from schema import Shot, ShotPerformance, SceneState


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
        "preview_path": "x.png",
        "crop_path": "x.png",
    }
    data.update(overrides)
    return data


def test_shot_without_performance_is_valid():
    shot = Shot.model_validate(make_shot())
    assert shot.performance is None


def test_shot_with_performance_is_valid():
    data = make_shot(
        performance={
            "characters": [{"character_id": "test_bird", "animation": "flap_wings"}],
            "frame_paths": ["a.png", "b.png"],
            "gif_path": "perf.gif",
        }
    )
    shot = Shot.model_validate(data)
    assert shot.performance.characters[0].animation == "flap_wings"


def test_invalid_animation_raises():
    with pytest.raises(ValidationError):
        ShotPerformance.model_validate(
            {
                "characters": [{"character_id": "x", "animation": "wave"}],
                "frame_paths": [],
                "gif_path": "x.gif",
            }
        )


def test_scene_state_version_is_050():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [],
        "scenes": [],
    }
    state = SceneState.model_validate(data)
    assert state.version == "0.5.0"

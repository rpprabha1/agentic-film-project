import pytest
from pydantic import ValidationError

from schema import Location, LocationEnvironment, SceneState


def minimal_location_dict():
    return {"id": "square", "name": "Square", "description": "A village square."}


def test_location_without_environment_is_valid():
    loc = Location.model_validate(minimal_location_dict())
    assert loc.environment is None


def test_location_with_environment_is_valid():
    data = minimal_location_dict()
    data["environment"] = {
        "archetype": "village",
        "is_festive": True,
        "palette": {"sky_top": "#4FA8E0", "sky_horizon": "#FFD59E", "ground": "#7CB35A", "accent": "#B5473A"},
        "layers": [{"name": "sky", "depth": 0.0, "path": "outputs/environments/square/sky.png"}],
        "preview_path": "outputs/environments/square/preview.png",
    }
    loc = Location.model_validate(data)
    assert loc.environment.archetype == "village"
    assert loc.environment.is_festive is True


def test_invalid_archetype_raises():
    with pytest.raises(ValidationError):
        LocationEnvironment.model_validate(
            {
                "archetype": "spaceship",
                "is_festive": False,
                "palette": {},
                "layers": [],
                "preview_path": "x",
            }
        )


def test_scene_state_version_is_030():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [minimal_location_dict()],
        "scenes": [],
    }
    state = SceneState.model_validate(data)
    assert state.version == "0.3.0"

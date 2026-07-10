import json
from pathlib import Path

from schema import SceneState

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "scene_state.json"


def test_fixture_scene_state_parses():
    state = SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))
    assert state.project.title == "Fixture Film"
    assert state.characters[0].rig.archetype == "bird"
    assert state.shots[0].lighting.preset == "golden_hour"
    assert state.final_cut.duration_seconds == 12.5

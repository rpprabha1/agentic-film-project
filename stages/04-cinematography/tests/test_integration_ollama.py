"""The only test in this suite that talks to a real, running Ollama server.

Skipped unless RUN_OLLAMA_INTEGRATION=1 is set, so the default `pytest` run
for this stage has zero external dependencies (Rule 3 in CLAUDE.md).
"""
import json
import os
from pathlib import Path

import pytest

from build_shot_list import classify_scene_shots
from ollama_client import OllamaClient
from schema import SceneState

pytestmark = pytest.mark.integration

RUN_INTEGRATION = os.environ.get("RUN_OLLAMA_INTEGRATION") == "1"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "scene_state.json"


@pytest.mark.skipif(not RUN_INTEGRATION, reason="set RUN_OLLAMA_INTEGRATION=1 to run against a live Ollama server")
def test_classify_scene_shots_against_live_ollama():
    state = SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))
    scene = state.scenes[0]
    client = OllamaClient()
    breakdown = classify_scene_shots(scene, ["test_bird", "test_person"], client)
    assert len(breakdown) >= 1
    assert breakdown[0]["beat_start"] == 0
    assert breakdown[-1]["beat_end"] == len(scene.beats) - 1

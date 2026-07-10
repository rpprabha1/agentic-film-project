"""The only test in this suite that talks to a real, running Ollama server.

Skipped unless RUN_OLLAMA_INTEGRATION=1 is set, so the default `pytest` run
for this stage has zero external dependencies (Rule 3 in CLAUDE.md).
"""
import json
import os
from pathlib import Path

import pytest

from build_lighting import classify_scene_lighting
from ollama_client import OllamaClient
from schema import SceneState

pytestmark = pytest.mark.integration

RUN_INTEGRATION = os.environ.get("RUN_OLLAMA_INTEGRATION") == "1"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "scene_state.json"


@pytest.mark.skipif(not RUN_INTEGRATION, reason="set RUN_OLLAMA_INTEGRATION=1 to run against a live Ollama server")
def test_classify_scene_lighting_against_live_ollama():
    state = SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))
    client = OllamaClient()
    preset = classify_scene_lighting(state.scenes[0], state.locations[0], client)
    assert preset in {"bright_day", "golden_hour", "overcast", "moody_dusk"}

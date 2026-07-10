"""The only test in this suite that talks to a real, running Ollama server.

Skipped unless RUN_OLLAMA_INTEGRATION=1 is set, so the default `pytest` run
for this stage has zero external dependencies (Rule 3 in CLAUDE.md).
"""
import json
import os
from pathlib import Path

import pytest

from ollama_client import OllamaClient
from run_pipeline import generate_director_summary
from schema import SceneState

pytestmark = pytest.mark.integration

RUN_INTEGRATION = os.environ.get("RUN_OLLAMA_INTEGRATION") == "1"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "scene_state.json"


@pytest.mark.skipif(not RUN_INTEGRATION, reason="set RUN_OLLAMA_INTEGRATION=1 to run against a live Ollama server")
def test_generate_director_summary_against_live_ollama():
    state = SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))
    client = OllamaClient()
    summary = generate_director_summary(state, client)
    assert len(summary) > 0

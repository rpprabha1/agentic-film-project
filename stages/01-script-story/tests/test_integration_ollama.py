"""The only test in this suite that talks to a real, running Ollama server.

Skipped unless RUN_OLLAMA_INTEGRATION=1 is set, so the default `pytest` run
for this stage has zero external dependencies (Rule 3 in CLAUDE.md).
"""
import os

import pytest

from generate_story import generate_scene_state
from ollama_client import OllamaClient

pytestmark = pytest.mark.integration

RUN_INTEGRATION = os.environ.get("RUN_OLLAMA_INTEGRATION") == "1"


@pytest.mark.skipif(not RUN_INTEGRATION, reason="set RUN_OLLAMA_INTEGRATION=1 to run against a live Ollama server")
def test_generate_scene_state_against_live_ollama():
    client = OllamaClient()
    state = generate_scene_state(
        "A small robot delivery courier shelters from rain under a stranger's umbrella.",
        client,
    )
    assert state.project.title
    assert len(state.characters) >= 1
    assert len(state.scenes) >= 1

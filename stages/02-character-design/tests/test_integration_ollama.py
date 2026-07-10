"""The only test in this suite that talks to a real, running Ollama server.

Skipped unless RUN_OLLAMA_INTEGRATION=1 is set, so the default `pytest` run
for this stage has zero external dependencies (Rule 3 in CLAUDE.md).
"""
import os

import pytest

from design_characters import classify_character
from ollama_client import OllamaClient
from schema import Character

pytestmark = pytest.mark.integration

RUN_INTEGRATION = os.environ.get("RUN_OLLAMA_INTEGRATION") == "1"


@pytest.mark.skipif(not RUN_INTEGRATION, reason="set RUN_OLLAMA_INTEGRATION=1 to run against a live Ollama server")
def test_classify_character_against_live_ollama():
    client = OllamaClient()
    character = Character(id="bernie", name="Bernie", description="a young, determined flightless bird")
    archetype, hex_color = classify_character(character, client)
    assert archetype in {"bird", "humanoid"}
    assert hex_color.startswith("#")

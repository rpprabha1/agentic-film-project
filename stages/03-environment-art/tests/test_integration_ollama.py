"""The only test in this suite that talks to a real, running Ollama server.

Skipped unless RUN_OLLAMA_INTEGRATION=1 is set, so the default `pytest` run
for this stage has zero external dependencies (Rule 3 in CLAUDE.md).
"""
import os

import pytest

from build_environments import classify_location
from ollama_client import OllamaClient
from schema import Location

pytestmark = pytest.mark.integration

RUN_INTEGRATION = os.environ.get("RUN_OLLAMA_INTEGRATION") == "1"


@pytest.mark.skipif(not RUN_INTEGRATION, reason="set RUN_OLLAMA_INTEGRATION=1 to run against a live Ollama server")
def test_classify_location_against_live_ollama():
    client = OllamaClient()
    location = Location(id="junkyard", name="Junkyard", description="a scrap heap on the outskirts of the village")
    archetype, is_festive, palette = classify_location(location, client)
    assert archetype in {"village", "junkyard"}
    assert isinstance(is_festive, bool)
    assert "sky_top" in palette

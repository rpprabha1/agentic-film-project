import json
from pathlib import Path

import pytest

from build_audio import (
    DesignError,
    build_shot_lip_sync_and_sfx,
    classify_character_voice,
    extract_json,
    parse_voice_choice,
    render_audio_md,
    run,
    synthesize_scene_dialogue,
)
from ollama_client import OllamaError
from schema import Character, CharacterVoice, SceneState

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_PATH = FIXTURES / "scene_state.json"


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, prompt, system=None, format_json=False):
        self.calls.append(prompt)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def load_fixture_state() -> SceneState:
    return SceneState.model_validate(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))


def test_extract_json_plain():
    assert json.loads(extract_json('{"voice_id": "david", "rate": "normal"}'))["voice_id"] == "david"


def test_extract_json_fenced():
    text = '```json\n{"voice_id": "zira", "rate": "fast"}\n```'
    assert json.loads(extract_json(text))["voice_id"] == "zira"


def test_extract_json_no_braces_raises():
    with pytest.raises(DesignError):
        extract_json("nothing here")


def test_parse_voice_choice_valid():
    assert parse_voice_choice('{"voice_id": "david", "rate": "slow"}') == ("david", "slow")


def test_parse_voice_choice_bad_voice_raises():
    with pytest.raises(DesignError):
        parse_voice_choice('{"voice_id": "morgan_freeman", "rate": "normal"}')


def test_parse_voice_choice_bad_rate_raises():
    with pytest.raises(DesignError):
        parse_voice_choice('{"voice_id": "david", "rate": "warp_speed"}')


def test_classify_character_voice_succeeds_first_try():
    character = Character(id="hero", name="Hero", description="a bold hero")
    client = FakeClient(['{"voice_id": "david", "rate": "fast"}'])
    result = classify_character_voice(character, client, max_attempts=3)
    assert result == ("david", "fast")


def test_classify_character_voice_retries_then_succeeds():
    character = Character(id="hero", name="Hero", description="a bold hero")
    client = FakeClient(["not json", '{"voice_id": "zira", "rate": "normal"}'])
    result = classify_character_voice(character, client, max_attempts=3)
    assert result == ("zira", "normal")
    assert "previous attempt failed" in client.calls[1]


def test_classify_character_voice_exhausts_attempts_raises():
    character = Character(id="hero", name="Hero", description="a bold hero")
    client = FakeClient(["nope", "still nope", "nope again"])
    with pytest.raises(DesignError):
        classify_character_voice(character, client, max_attempts=3)


def test_classify_character_voice_handles_ollama_error():
    character = Character(id="hero", name="Hero", description="a bold hero")
    client = FakeClient([OllamaError("connection refused"), '{"voice_id": "david", "rate": "normal"}'])
    result = classify_character_voice(character, client, max_attempts=3)
    assert result == ("david", "normal")


def test_synthesize_scene_dialogue_produces_two_cues(tmp_path):
    state = load_fixture_state()
    characters_by_id = {c.id: c.model_copy(update={"voice": CharacterVoice(voice_id="david", rate="normal")}) for c in state.characters}
    scene = state.scenes[0]

    cues = synthesize_scene_dialogue(scene, characters_by_id, tmp_path)

    assert set(cues.keys()) == {0, 1}
    assert cues[0].character_id == "test_bird"
    assert cues[1].character_id == "test_person"
    for cue in cues.values():
        assert Path(cue.audio_path).exists()
        assert cue.duration_seconds > 0


def test_synthesize_scene_dialogue_pitch_shifts_bird_but_not_humanoid(tmp_path):
    import wave

    state = load_fixture_state()
    # same voice/rate for both so the only difference in framerate comes from the bird pitch-shift
    characters_by_id = {c.id: c.model_copy(update={"voice": CharacterVoice(voice_id="david", rate="normal")}) for c in state.characters}
    scene = state.scenes[0]

    cues = synthesize_scene_dialogue(scene, characters_by_id, tmp_path)

    with wave.open(cues[0].audio_path, "rb") as bird_wav, wave.open(cues[1].audio_path, "rb") as human_wav:
        assert bird_wav.getframerate() > human_wav.getframerate()


def test_build_shot_lip_sync_bird_shot_has_no_mouth_overlay_but_has_sfx(tmp_path):
    state = load_fixture_state()
    characters_by_id = {c.id: c.model_copy(update={"voice": CharacterVoice(voice_id="david", rate="normal")}) for c in state.characters}
    scene = state.scenes[0]
    shot = state.shots[0]  # bird shot, flap_wings

    dialogue_cues = synthesize_scene_dialogue(scene, characters_by_id, tmp_path)
    lip_sync, sfx_cues = build_shot_lip_sync_and_sfx(shot, scene, dialogue_cues, characters_by_id, FIXTURES, FIXTURES, tmp_path)

    assert len(lip_sync.frame_paths) == 8
    assert len(sfx_cues) == 1
    assert sfx_cues[0].name == "whoosh"
    assert Path(sfx_cues[0].audio_path).exists()


def test_build_shot_lip_sync_humanoid_shot_has_no_sfx(tmp_path):
    state = load_fixture_state()
    characters_by_id = {c.id: c.model_copy(update={"voice": CharacterVoice(voice_id="zira", rate="normal")}) for c in state.characters}
    scene = state.scenes[0]
    shot = state.shots[1]  # humanoid shot, idle

    dialogue_cues = synthesize_scene_dialogue(scene, characters_by_id, tmp_path)
    lip_sync, sfx_cues = build_shot_lip_sync_and_sfx(shot, scene, dialogue_cues, characters_by_id, FIXTURES, FIXTURES, tmp_path)

    assert len(lip_sync.frame_paths) == 8
    assert sfx_cues == []


def test_render_audio_md_contains_key_content():
    state = load_fixture_state()
    state = state.model_copy(
        update={
            "characters": [c.model_copy(update={"voice": CharacterVoice(voice_id="david", rate="normal")}) for c in state.characters]
        }
    )
    md = render_audio_md(state)
    assert "Testy" in md
    assert "david" in md


def test_run_writes_expected_outputs(tmp_path):
    client = FakeClient(
        [
            '{"voice_id": "david", "rate": "normal"}',
            '{"voice_id": "zira", "rate": "normal"}',
        ]
    )
    output_dir = tmp_path / "outputs"

    result = run(FIXTURE_PATH, output_dir, FIXTURES, FIXTURES, client=client)

    assert (output_dir / "scene_state.json").exists()
    assert (output_dir / "audio.md").exists()
    assert len(result.audio) >= 3  # 2 dialogue cues + 1 sfx cue
    dialogue_cues = [c for c in result.audio if c.type == "dialogue"]
    sfx_cues = [c for c in result.audio if c.type == "sfx"]
    assert len(dialogue_cues) == 2
    assert len(sfx_cues) == 1
    assert all(c.shot_id is not None for c in dialogue_cues)
    for shot in result.shots:
        assert shot.lip_sync is not None

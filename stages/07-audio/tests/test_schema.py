import pytest
from pydantic import ValidationError

from schema import AudioCue, Character, CharacterVoice, SceneState


def test_character_without_voice_is_valid():
    char = Character.model_validate({"id": "hero", "name": "Hero", "description": "The protagonist."})
    assert char.voice is None


def test_character_with_voice_is_valid():
    char = Character.model_validate(
        {"id": "hero", "name": "Hero", "description": "x", "voice": {"voice_id": "david", "rate": "normal"}}
    )
    assert char.voice.voice_id == "david"


def test_invalid_voice_id_raises():
    with pytest.raises(ValidationError):
        CharacterVoice.model_validate({"voice_id": "morgan_freeman", "rate": "normal"})


def test_audio_cue_dialogue_valid():
    cue = AudioCue.model_validate(
        {
            "id": "scene_1_beat0_dialogue",
            "type": "dialogue",
            "scene_id": "scene_1",
            "beat_index": 0,
            "character_id": "hero",
            "audio_path": "x.wav",
            "duration_seconds": 1.5,
        }
    )
    assert cue.type == "dialogue"
    assert cue.shot_id is None


def test_audio_cue_sfx_valid():
    cue = AudioCue.model_validate(
        {
            "id": "shot0_sfx_whoosh",
            "type": "sfx",
            "scene_id": "scene_1",
            "shot_id": "scene_1_shot0",
            "name": "whoosh",
            "audio_path": "x.wav",
            "duration_seconds": 0.6,
        }
    )
    assert cue.type == "sfx"
    assert cue.character_id is None


def test_scene_state_version_is_070_and_audio_typed():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [],
        "scenes": [],
    }
    state = SceneState.model_validate(data)
    assert state.version == "0.7.0"
    assert state.audio == []

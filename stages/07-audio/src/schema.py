"""This stage's own copy of the scene-state contract (Rule 2/3 in
CLAUDE.md: stages never import each other's code). Matches the shape
documented in shared/scene_state_schema/README.md, plus the `voice` field
on Character, the top-level `audio` list (reserved since Stage 01), and
`Shot.lip_sync` this stage introduces (Rule 5 schema amendment).
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field

SCHEMA_VERSION = "0.7.0"

VoiceId = Literal["david", "zira"]
VoiceRate = Literal["slow", "normal", "fast"]
LightingPreset = Literal["bright_day", "golden_hour", "overcast", "moody_dusk"]
AnimationType = Literal[
    "idle", "flap_wings", "walk", "run", "attack", "walk_attack", "run_attack",
    "jump", "jump_airborne", "jump_airborne_attack", "jump_land", "hurt", "die",
]


class CharacterVoice(BaseModel):
    voice_id: VoiceId
    rate: VoiceRate


class AudioCue(BaseModel):
    """One entry in the top-level `audio` list (reserved for this stage
    since Stage 01 -- see shared/scene_state_schema/README.md)."""

    id: str
    type: Literal["dialogue", "sfx"]
    scene_id: str
    shot_id: Optional[str] = None
    beat_index: Optional[int] = None
    character_id: Optional[str] = None
    name: Optional[str] = None  # sfx name, e.g. "whoosh"
    audio_path: str
    duration_seconds: float


class ShotLipSync(BaseModel):
    """Per-shot visual layer: Stage 06's frames with a crude amplitude-driven
    mouth indicator overlay for humanoid dialogue (see STAGE.md)."""

    frame_paths: list[str]
    gif_path: str


class ShotLighting(BaseModel):
    preset: LightingPreset
    frame_paths: list[str]
    gif_path: str


class CharacterPerformance(BaseModel):
    character_id: str
    animation: AnimationType


class ShotPerformance(BaseModel):
    characters: list[CharacterPerformance]
    frame_paths: list[str]
    gif_path: str


class CameraRect(BaseModel):
    x: float
    y: float
    width: float
    height: float


class Shot(BaseModel):
    id: str
    scene_id: str
    order: int
    shot_type: Literal["wide", "medium", "close_up"]
    focus_character_id: Optional[str] = None
    beat_start: int
    beat_end: int
    duration_hint_seconds: float
    camera_rect: CameraRect
    preview_path: str
    crop_path: str
    performance: Optional[ShotPerformance] = None
    lighting: Optional[ShotLighting] = None
    lip_sync: Optional[ShotLipSync] = None


class EnvironmentLayer(BaseModel):
    name: str
    depth: float
    path: str


class LocationEnvironment(BaseModel):
    archetype: Literal["village", "junkyard"]
    is_festive: bool
    palette: dict[str, str]
    layers: list[EnvironmentLayer]
    preview_path: str


class Project(BaseModel):
    title: str
    logline: str


class CharacterRig(BaseModel):
    archetype: Literal["bird", "humanoid"]
    palette: str
    skeleton_path: Optional[str] = None
    texture_json_path: Optional[str] = None
    texture_png_path: Optional[str] = None
    preview_path: str
    frame_sets: Optional[dict[str, list[str]]] = None  # animation name -> frame paths, for pre-rendered frame-sequence rigs (e.g. Dark Assassin), instead of skeleton/texture
    spine_skeleton_path: Optional[str] = None  # a real Spine skeleton.json -- live bone-posed rigs only (see Stage 05's spine_rig.py)
    spine_atlas_path: Optional[str] = None  # the matching Spine .atlas
    spine_texture_path: Optional[str] = None  # the matching (tinted) Spine atlas texture PNG


class Character(BaseModel):
    id: str
    name: str
    description: str
    rig: Optional[CharacterRig] = None
    voice: Optional[CharacterVoice] = None


class Location(BaseModel):
    id: str
    name: str
    description: str
    environment: Optional[LocationEnvironment] = None


class DialogueLine(BaseModel):
    type: Literal["dialogue"] = "dialogue"
    character_id: str
    line: str


class ActionBeat(BaseModel):
    type: Literal["action"] = "action"
    description: str


Beat = Annotated[Union[DialogueLine, ActionBeat], Field(discriminator="type")]


class Scene(BaseModel):
    id: str
    location_id: str
    summary: str
    beats: list[Beat] = Field(default_factory=list)


class SceneState(BaseModel):
    project: Project
    characters: list[Character] = Field(default_factory=list)
    locations: list[Location] = Field(default_factory=list)
    scenes: list[Scene] = Field(default_factory=list)
    shots: list[Shot] = Field(default_factory=list)
    audio: list[AudioCue] = Field(default_factory=list)
    version: str = SCHEMA_VERSION

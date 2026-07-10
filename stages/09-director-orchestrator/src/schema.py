"""Read-only slice of the scene-state contract for the director's-summary
step. Stage 09 introduces no new fields (see ARCHITECTURE.md) -- this
mirrors Stage 08's final shape so the summary step can read it safely,
per Rule 2/3 (own copy, no cross-stage import).
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field

SCHEMA_VERSION = "0.8.0"


class FinalCut(BaseModel):
    video_path: str
    duration_seconds: float
    fps: int
    canvas_size: tuple[int, int]


class CharacterVoice(BaseModel):
    voice_id: str
    rate: str


class AudioCue(BaseModel):
    id: str
    type: Literal["dialogue", "sfx"]
    scene_id: str
    shot_id: Optional[str] = None
    beat_index: Optional[int] = None
    character_id: Optional[str] = None
    name: Optional[str] = None
    audio_path: str
    duration_seconds: float


class ShotLipSync(BaseModel):
    frame_paths: list[str]
    gif_path: str


class ShotLighting(BaseModel):
    preset: str
    frame_paths: list[str]
    gif_path: str


class CharacterPerformance(BaseModel):
    character_id: str
    animation: str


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
    final_cut: Optional[FinalCut] = None
    version: str = SCHEMA_VERSION

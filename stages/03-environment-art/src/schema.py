"""This stage's own copy of the scene-state contract (Rule 2/3 in
CLAUDE.md: stages never import each other's code). Matches the shape
documented in shared/scene_state_schema/README.md, plus the `environment`
field this stage introduces on Location (Rule 5 schema amendment).
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field

SCHEMA_VERSION = "0.3.0"

EnvironmentArchetype = Literal["village", "junkyard"]


class EnvironmentLayer(BaseModel):
    name: str  # "sky" | "far" | "mid" | "ground"
    depth: float  # 0.0 (slowest parallax, farthest) .. 1.0 (fastest, nearest)
    path: str


class LocationEnvironment(BaseModel):
    archetype: EnvironmentArchetype
    is_festive: bool
    palette: dict[str, str]  # e.g. {"sky_top": "#...", "sky_horizon": "#...", "ground": "#...", "accent": "#..."}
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
    shots: list = Field(default_factory=list)
    audio: list = Field(default_factory=list)
    version: str = SCHEMA_VERSION

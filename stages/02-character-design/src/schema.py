"""This stage's own copy of the scene-state contract (see Rule 2/3 in
CLAUDE.md: stages never import each other's code). Matches the shape
documented in shared/scene_state_schema/README.md, plus the `rig` field
this stage introduces on Character (Rule 5 schema amendment).
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field

SCHEMA_VERSION = "0.2.0"

Archetype = Literal["bird", "humanoid"]


class CharacterRig(BaseModel):
    archetype: Archetype
    palette: str  # hex color, e.g. "#4A90D9"
    skeleton_path: str
    texture_json_path: str
    texture_png_path: str
    preview_path: str


class Project(BaseModel):
    title: str
    logline: str


class Character(BaseModel):
    id: str
    name: str
    description: str
    rig: Optional[CharacterRig] = None


class Location(BaseModel):
    id: str
    name: str
    description: str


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

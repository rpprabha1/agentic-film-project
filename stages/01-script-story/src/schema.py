"""The scene_state data contract (v0.1.0), owned by Stage 01.

Mirrors shared/scene_state_schema/README.md. Stage 01 populates project,
characters, locations, and scenes; it leaves shots and audio as empty lists
for later stages to fill.
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field

SCHEMA_VERSION = "0.1.0"


class Project(BaseModel):
    title: str
    logline: str


class Character(BaseModel):
    id: str
    name: str
    description: str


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

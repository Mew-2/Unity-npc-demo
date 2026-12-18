from typing import Any, Literal

from pydantic import BaseModel, Field


class AnchorInfo(BaseModel):
    id: str
    desc: str = ""


class EntityInfo(BaseModel):
    id: str
    kind: str
    at: str


class WorldSnapshot(BaseModel):
    anchors: list[AnchorInfo] = Field(default_factory=list)
    entities: list[EntityInfo] = Field(default_factory=list)
    light: Literal["on", "off"]
    curtain: Literal["open", "closed"]
    time: Literal["night", "morning"]


class DirectRequest(BaseModel):
    player_text: str
    character_id: str = "whale"
    world: WorldSnapshot


class DirectResponse(BaseModel):
    say: str = ""
    commands: list[dict[str, Any]] = Field(default_factory=list)

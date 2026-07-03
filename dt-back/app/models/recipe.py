"""レシピJSONスキーマ（docs/RECIPE_JSON.md 準拠）に対応するPydanticモデル。

実処理（timeline_builder等）は別セッションで実装するが、サービス間の
データ契約であるこのスキーマ定義は骨格構築の一部として先に用意する。
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ObjectType(str, Enum):
    ROBOT = "robot"
    HAND = "hand"
    WORKPIECE = "workpiece"
    STAGE = "stage"
    TRANSPORT = "transport"
    FIXTURE = "fixture"


class ActionType(str, Enum):
    MOVE_JOINT = "move_joint"
    GRASP = "grasp"
    RELEASE = "release"
    TOOL_CHANGE = "tool_change"
    TRANSPORT = "transport"
    WAIT = "wait"


class ErrorCode(str, Enum):
    GRASP_ON_EMPTY = "GRASP_ON_EMPTY"
    PLACE_ON_OCCUPIED = "PLACE_ON_OCCUPIED"


class Pose(BaseModel):
    position: list[float] = Field(..., min_length=3, max_length=3)
    rotation: list[float] = Field(..., min_length=4, max_length=4)


class ObjectDef(BaseModel):
    object_id: str
    type: ObjectType
    initial_parent: str | None = None
    initial_pose: Pose


class TimelineEvent(BaseModel):
    event_id: str
    depends_on: list[str] = Field(default_factory=list)
    time_offset: float | None = None
    duration_sec: float
    actor: str
    action: ActionType
    target: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class ErrorInfo(BaseModel):
    """将来拡張用に予約（現時点では生成しない）。"""

    code: ErrorCode
    event_id: str
    message: str


class Recipe(BaseModel):
    recipe_id: str
    generated_at: str
    total_duration_sec: float
    objects: list[ObjectDef] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    error: ErrorInfo | None = None

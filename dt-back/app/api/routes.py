"""外部API・サービス間接続用のルーティング。

`/generate-recipe` は timeline_builder → dependency_resolver を経て
確定レシピJSONを返す（dt-back/README.md 3.7節）。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.logic.dependency_resolver import CyclicDependencyError, resolve
from app.logic.state_flags import check_timeline
from app.logic.timeline_builder import (
    build_unit123_transfer_objects,
    build_unit123_transfer_process,
)
from app.models.recipe import ObjectDef, Recipe, TimelineEvent

router = APIRouter()

_PROCESS_BUILDERS: dict[
    str, tuple[Callable[[dict[str, Any]], list[TimelineEvent]], Callable[[], list[ObjectDef]]]
] = {
    "unit123_transfer": (build_unit123_transfer_process, build_unit123_transfer_objects),
}


class GenerateRecipeRequest(BaseModel):
    process: str
    params: dict[str, Any] = Field(default_factory=dict)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/generate-recipe", response_model=Recipe)
def generate_recipe(request: GenerateRecipeRequest) -> Recipe:
    builder_entry = _PROCESS_BUILDERS.get(request.process)
    if builder_entry is None:
        raise HTTPException(status_code=400, detail=f"unknown process: {request.process}")
    build_timeline, build_objects = builder_entry

    timeline = build_timeline(request.params)

    # 空振り検知・衝突検知（state_flags、現時点では常にNone）
    error = check_timeline(timeline)
    if error is not None:
        return Recipe(
            recipe_id=f"rcp_{request.process}_error",
            generated_at=datetime.now(timezone.utc).isoformat(),
            total_duration_sec=0.0,
            objects=[],
            timeline=[],
            error=error,
        )

    try:
        resolved_timeline = resolve(timeline)
    except CyclicDependencyError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    total_duration_sec = max(
        (event.time_offset + event.duration_sec for event in resolved_timeline),
        default=0.0,
    )

    generated_at = datetime.now(timezone.utc)
    return Recipe(
        recipe_id=f"rcp_{request.process}_{int(generated_at.timestamp())}",
        generated_at=generated_at.isoformat(),
        total_duration_sec=total_duration_sec,
        objects=build_objects(),
        timeline=resolved_timeline,
        error=None,
    )

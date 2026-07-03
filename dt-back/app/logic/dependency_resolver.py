"""depends_on グラフを解決し、各イベントの絶対 time_offset を確定する。

dt-back/README.md 3.3節・docs/RECIPE_JSON.md 3節の運用方針に基づく：

- depends_on が空配列なら、同一actorの直前のイベント（時系列上手前にある
  最も近いイベント）の完了時刻を起点とする。前イベントがなければ
  レシピ開始時刻（0）を起点とする
- depends_on が指定されている場合、そこに列挙された全イベントの
  (time_offset + duration_sec) の最大値を起点とする
- 循環依存を検出した場合は CyclicDependencyError を送出する
"""

from __future__ import annotations

from collections import deque

from app.models.recipe import TimelineEvent


class CyclicDependencyError(Exception):
    """timelineのdepends_onに循環依存が検出された場合に送出される。"""


def _effective_depends_on(events: list[TimelineEvent]) -> dict[str, list[str]]:
    """各イベントの実効depends_onを求める（同一actorの暗黙チェーンを解決）。"""
    effective: dict[str, list[str]] = {}
    last_event_id_by_actor: dict[str, str] = {}

    for event in events:
        if event.depends_on:
            effective[event.event_id] = list(event.depends_on)
        else:
            prev_event_id = last_event_id_by_actor.get(event.actor)
            effective[event.event_id] = [prev_event_id] if prev_event_id is not None else []
        last_event_id_by_actor[event.actor] = event.event_id

    return effective


def resolve(events: list[TimelineEvent]) -> list[TimelineEvent]:
    """time_offset=Noneのイベントリストを受け取り、全イベントのtime_offsetを確定する。"""
    by_id = {event.event_id: event for event in events}
    if len(by_id) != len(events):
        raise ValueError("event_id が重複しています")

    effective_depends_on = _effective_depends_on(events)

    for event_id, deps in effective_depends_on.items():
        for dep_id in deps:
            if dep_id not in by_id:
                raise ValueError(f"未知のevent_idへの依存です: {event_id} -> {dep_id}")

    # Kahnのアルゴリズムによるトポロジカルソート（循環依存の検出込み）
    in_degree = {event_id: 0 for event_id in by_id}
    dependents: dict[str, list[str]] = {event_id: [] for event_id in by_id}

    for event_id, deps in effective_depends_on.items():
        for dep_id in deps:
            dependents[dep_id].append(event_id)
            in_degree[event_id] += 1

    queue: deque[str] = deque(
        event_id for event_id, degree in in_degree.items() if degree == 0
    )
    order: list[str] = []

    while queue:
        current = queue.popleft()
        order.append(current)
        for next_id in dependents[current]:
            in_degree[next_id] -= 1
            if in_degree[next_id] == 0:
                queue.append(next_id)

    if len(order) != len(events):
        raise CyclicDependencyError("timelineのdepends_onに循環依存が検出されました")

    time_offsets: dict[str, float] = {}
    for event_id in order:
        deps = effective_depends_on[event_id]
        if not deps:
            time_offsets[event_id] = 0.0
        else:
            time_offsets[event_id] = max(
                time_offsets[dep_id] + by_id[dep_id].duration_sec for dep_id in deps
            )

    return [
        event.model_copy(update={"time_offset": time_offsets[event.event_id]})
        for event in events
    ]

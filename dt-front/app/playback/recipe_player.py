"""レシピJSONの`timeline`を`time_offset`順に再生する再生エンジン（dt-front/README.md 3.3節）。

- `depends_on`は読み込むが、再生の判断には一切使用しない（`time_offset`の
  絶対値のみを信頼する）
- viserには依存しない。ビューア（`viewer.py`）が毎フレーム
  `RecipePlayer.advance()`を呼び、`world_position()`/`snapshot()`で得た
  状態を実際のシーンオブジェクトへ反映する
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# --- ハンドの色管理（dt-front/README.md 3.4節） ---------------------------
HAND_COLORS: dict[str, tuple[int, int, int]] = {
    "handA": (60, 60, 60),    # グレー／黒（標準工程用）
    "handB": (30, 90, 220),   # ブルー（特殊工程用。黄色系にしたい場合は差し替え可）
}
DEFAULT_HAND_TYPE = "handA"

_ACTIONS = {"move_joint", "grasp", "release", "tool_change", "transport", "wait"}


def _lerp(a: float, b: float, progress: float) -> float:
    return a + (b - a) * progress


def _lerp_vec(a: list[float], b: list[float], progress: float) -> list[float]:
    return [_lerp(av, bv, progress) for av, bv in zip(a, b)]


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class ObjectDef:
    object_id: str
    type: str
    initial_parent: str | None
    initial_position: list[float]
    initial_rotation: list[float]


@dataclass
class TimelineEvent:
    event_id: str
    depends_on: list[str]
    time_offset: float
    duration_sec: float
    actor: str
    action: str
    target: str | None
    params: dict[str, Any]


@dataclass
class ObjectState:
    type: str
    parent: str | None
    position: list[float]
    rotation: list[float]
    joints: list[float] | None = None
    hand_type: str | None = None


def _parse_objects(raw_objects: list[dict[str, Any]]) -> dict[str, ObjectDef]:
    objects: dict[str, ObjectDef] = {}
    for raw in raw_objects:
        pose = raw["initial_pose"]
        objects[raw["object_id"]] = ObjectDef(
            object_id=raw["object_id"],
            type=raw["type"],
            initial_parent=raw.get("initial_parent"),
            initial_position=list(pose["position"]),
            initial_rotation=list(pose["rotation"]),
        )
    return objects


def _parse_timeline(raw_timeline: list[dict[str, Any]]) -> list[TimelineEvent]:
    events: list[TimelineEvent] = []
    for raw in raw_timeline:
        if raw["time_offset"] is None:
            raise ValueError(
                f"event {raw['event_id']!r} has unresolved time_offset; "
                "dt-front only plays recipes with depends_on already resolved "
                "by dt-back (dependency_resolver)"
            )
        if raw["action"] not in _ACTIONS:
            raise ValueError(f"unknown action: {raw['action']!r}")
        events.append(
            TimelineEvent(
                event_id=raw["event_id"],
                depends_on=list(raw.get("depends_on", [])),
                time_offset=float(raw["time_offset"]),
                duration_sec=float(raw["duration_sec"]),
                actor=raw["actor"],
                action=raw["action"],
                target=raw.get("target"),
                params=dict(raw.get("params", {})),
            )
        )
    # 安定ソート: 同一time_offsetの並列イベントは元の順序を保つ
    events.sort(key=lambda e: e.time_offset)
    return events


class RecipePlayer:
    """レシピJSONを受け取り、`time_offset`順にシーン状態を更新する再生エンジン。"""

    def __init__(
        self,
        recipe: dict[str, Any],
        static_positions: dict[str, tuple[float, float, float]] | None = None,
    ) -> None:
        self.recipe_id: str = recipe.get("recipe_id", "")
        self.error: dict[str, Any] | None = recipe.get("error")
        self.static_positions = static_positions or {}

        self.objects: dict[str, ObjectDef] = _parse_objects(recipe.get("objects", []))
        # エラーレシピはtimelineが空である前提（dt-front/README.md 末尾）
        self.timeline: list[TimelineEvent] = (
            [] if self.error is not None else _parse_timeline(recipe.get("timeline", []))
        )

        self.total_duration_sec: float = float(
            recipe.get("total_duration_sec")
            or (
                max((e.time_offset + e.duration_sec for e in self.timeline), default=0.0)
            )
        )

        self._move_joint_starts = self._precompute_move_joint_starts()

        self.t: float = 0.0
        self.speed: float = 1.0
        self.paused: bool = False

        self.state: dict[str, ObjectState] = {}
        self._recompute()

    # --- 時間進行の制御 --------------------------------------------------

    def set_speed(self, speed: float) -> None:
        if speed <= 0:
            raise ValueError("speed must be positive")
        self.speed = speed

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def toggle_pause(self) -> bool:
        self.paused = not self.paused
        return self.paused

    def advance(self, dt_wall_sec: float) -> float:
        """壁時計時間`dt_wall_sec`の経過分、再生時刻を進める（一時停止中は進めない）。"""
        if dt_wall_sec < 0:
            raise ValueError("dt_wall_sec must be non-negative")
        if not self.paused:
            self.t += dt_wall_sec * self.speed
            if self.t > self.total_duration_sec:
                self.t = self.total_duration_sec
        self._recompute()
        return self.t

    def seek(self, t: float) -> None:
        if self.total_duration_sec > 0:
            self.t = max(0.0, min(t, self.total_duration_sec))
        else:
            self.t = max(0.0, t)
        self._recompute()

    @property
    def is_finished(self) -> bool:
        return self.t >= self.total_duration_sec

    # --- 状態の読み出し ----------------------------------------------------

    def snapshot(self) -> dict[str, ObjectState]:
        return self.state

    def get_state(self, object_id: str) -> ObjectState:
        return self.state[object_id]

    def get_hand_color(self, object_id: str) -> tuple[int, int, int]:
        hand_type = self.state[object_id].hand_type or DEFAULT_HAND_TYPE
        return HAND_COLORS[hand_type]

    def world_position(self, object_id: str) -> tuple[float, float, float]:
        return self._resolve_world_position(object_id, set())

    # --- 内部処理 ----------------------------------------------------------

    def _precompute_move_joint_starts(self) -> dict[str, list[float]]:
        starts: dict[str, list[float]] = {}
        last_joints: dict[str, list[float]] = {}
        for event in self.timeline:
            if event.action != "move_joint":
                continue
            target = list(event.params["robot_joints"])
            start = last_joints.get(event.actor, [0.0] * len(target))
            starts[event.event_id] = start
            last_joints[event.actor] = target
        return starts

    def _resolve_world_position(
        self, object_id: str, visited: set[str]
    ) -> tuple[float, float, float]:
        if object_id in visited:
            raise ValueError(f"cyclic parent chain detected at {object_id!r}")
        visited.add(object_id)

        st = self.state.get(object_id)
        if st is None:
            return self.static_positions.get(object_id, (0.0, 0.0, 0.0))

        if st.parent is None:
            base = (0.0, 0.0, 0.0)
        elif st.parent in self.static_positions:
            base = self.static_positions[st.parent]
        elif st.parent in self.state:
            base = self._resolve_world_position(st.parent, visited)
        else:
            base = (0.0, 0.0, 0.0)

        return tuple(b + p for b, p in zip(base, st.position))

    def _recompute(self) -> None:
        state: dict[str, ObjectState] = {}
        for object_id, obj in self.objects.items():
            state[object_id] = ObjectState(
                type=obj.type,
                parent=obj.initial_parent,
                position=list(obj.initial_position),
                rotation=list(obj.initial_rotation),
                joints=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0] if obj.type == "robot" else None,
                hand_type=DEFAULT_HAND_TYPE if obj.type in ("robot", "hand") else None,
            )

        t = self.t
        for event in self.timeline:
            if event.time_offset > t:
                break
            self._apply_event(state, event, t)

        self.state = state

    def _apply_event(self, state: dict[str, ObjectState], event: TimelineEvent, t: float) -> None:
        progress = (
            1.0
            if event.duration_sec <= 0
            else _clamp01((t - event.time_offset) / event.duration_sec)
        )

        if event.action == "move_joint":
            actor_state = state[event.actor]
            start = self._move_joint_starts[event.event_id]
            target = list(event.params["robot_joints"])
            actor_state.joints = _lerp_vec(start, target, progress)

        elif event.action == "grasp":
            if t >= event.time_offset and event.target is not None:
                target_state = state[event.target]
                target_state.parent = event.actor
                target_state.position = [0.0, 0.0, 0.0]
                hand_type = event.params.get("hand_type")
                if hand_type is not None:
                    state[event.actor].hand_type = hand_type

        elif event.action == "release":
            if t >= event.time_offset and event.target is not None:
                target_state = state[event.target]
                target_state.parent = event.params.get("parent_to")
                target_state.position = [0.0, 0.0, 0.0]

        elif event.action == "tool_change":
            pause_sec = float(event.params.get("pause_sec", 0.0))
            if t >= event.time_offset + pause_sec:
                hand_type = event.params.get("hand_type", DEFAULT_HAND_TYPE)
                state[event.actor].hand_type = hand_type

        elif event.action == "transport":
            from_pos = self.static_positions.get(event.params["from"], (0.0, 0.0, 0.0))
            to_pos = self.static_positions.get(event.params["to"], (0.0, 0.0, 0.0))
            actor_state = state[event.actor]
            actor_state.parent = None
            actor_state.position = list(_lerp_vec(list(from_pos), list(to_pos), progress))

        elif event.action == "wait":
            # シーン更新なし。時間だけが経過する（他actorの並行イベントは通常通り処理される）
            pass

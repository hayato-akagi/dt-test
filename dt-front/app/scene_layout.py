"""Unit1〜3・搬送ラインの静的空間レイアウト定義（dt-front/README.md 3.2節）。

レシピJSONの`objects`が持つ`initial_parent`（例: "unit1"）や、`transport`
アクションの`params.from`/`params.to`（例: "unit1" -> "unit2"）は、ここで
定義する座標系を基準とする。`recipe_player`はビューア（viser）に依存しない
ため、この座標定数（`STATIC_POSITIONS`等）だけを参照する。

レイアウト（docs/OVERVIEW.md 7節、プロジェクトルートREADME 6節）:

    [Unit1]        [Unit3]
       |搬送↓         |搬送↑
       +----→ [Unit2] ←----+

- Unit1（左上）・Unit3（右上）が隣接し、Unit2（下側）が両者と搬送ラインで接続
- 各Unit中央にロボット1台ずつ（robot1 / robot2 / robot3）
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import viser

Position = tuple[float, float, float]

# --- Unit中央座標（=各Unitのロボットベース座標） -----------------------
UNIT1: Position = (-2.5, 2.5, 0.0)
UNIT2: Position = (0.0, 0.0, 0.0)
UNIT3: Position = (2.5, 2.5, 0.0)

ROBOT_BASES: dict[str, Position] = {
    "robot1": UNIT1,
    "robot2": UNIT2,
    "robot3": UNIT3,
}

# --- 棚・台・ツールスタンド初期位置 -------------------------------------
SHELF1: Position = (UNIT1[0] - 1.0, UNIT1[1], 0.0)
SHELF2: Position = (UNIT2[0] - 1.0, UNIT2[1] + 0.5, 0.0)

# ツールチェンジ（robot2、Unit2内）用のツールスタンド
TOOL_STAND: Position = (UNIT2[0] + 1.0, UNIT2[1] + 0.5, 0.0)

# --- 搬送ライン -----------------------------------------------------
# 搬送ライン↓（Unit1 -> Unit2）
RAIL_DOWN: tuple[Position, Position] = ((-2.5, 1.5, 0.0), (-1.2, 0.3, 0.0))
# 搬送ライン↑（Unit2 -> Unit3）
RAIL_UP: tuple[Position, Position] = ((1.2, 0.3, 0.0), (2.5, 1.5, 0.0))

# 台の初期位置（搬送ライン起点）
STAGE1_HOME: Position = RAIL_DOWN[0]
STAGE2_HOME: Position = RAIL_UP[0]

# recipe_player / viewer から参照する静的座標系の一覧。
# レシピの `initial_parent` / `transport.params.from,to` はこのキーで解決する。
STATIC_POSITIONS: dict[str, Position] = {
    "unit1": UNIT1,
    "unit2": UNIT2,
    "unit3": UNIT3,
    "robot1": ROBOT_BASES["robot1"],
    "robot2": ROBOT_BASES["robot2"],
    "robot3": ROBOT_BASES["robot3"],
    "shelf1": SHELF1,
    "shelf2": SHELF2,
    "tool_stand": TOOL_STAND,
    "stage1_home": STAGE1_HOME,
    "stage2_home": STAGE2_HOME,
}


def build_static_scene(server: "viser.ViserServer") -> None:
    """Unit筐体・棚・ツールスタンド・搬送ラインの静的オブジェクトをシーンに配置する。

    見た目はプレースホルダの単純形状（板・箱）で構成する。ブラウザ描画自体は
    自動テスト対象外のため（dt-front/README.md 6節）、ここは import 時に
    副作用を起こさないよう関数化してある。
    """
    unit_color = (90, 90, 100)
    for name, pos in (("unit1", UNIT1), ("unit2", UNIT2), ("unit3", UNIT3)):
        server.scene.add_box(
            f"/layout/{name}/floor",
            dimensions=(1.6, 1.6, 0.05),
            position=pos,
            color=unit_color,
        )

    server.scene.add_box(
        "/layout/shelf1",
        dimensions=(0.4, 0.4, 0.8),
        position=SHELF1,
        color=(140, 100, 60),
    )
    server.scene.add_box(
        "/layout/shelf2",
        dimensions=(0.4, 0.4, 0.8),
        position=SHELF2,
        color=(140, 100, 60),
    )
    server.scene.add_box(
        "/layout/tool_stand",
        dimensions=(0.3, 0.3, 0.6),
        position=TOOL_STAND,
        color=(60, 60, 60),
    )

    for name, (start, end) in (("rail_down", RAIL_DOWN), ("rail_up", RAIL_UP)):
        mid = tuple((s + e) / 2.0 for s, e in zip(start, end))
        length = sum((e - s) ** 2 for s, e in zip(start, end)) ** 0.5
        server.scene.add_box(
            f"/layout/{name}",
            dimensions=(max(length, 0.1), 0.3, 0.05),
            position=mid,
            color=(120, 120, 130),
        )

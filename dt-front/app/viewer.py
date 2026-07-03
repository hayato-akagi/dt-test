"""Viserサーバーの起動とシーン初期化のエントリポイント（dt-front/README.md 3.1節）。

- Viserサーバーを起動し、ブラウザ接続を待受
- `scene_layout.py`で静的オブジェクト（Unit筐体、搬送ライン、棚、ツールスタンド等）を配置
- `dt-back`の`/generate-recipe`からレシピJSONを受信し、`recipe_player.RecipePlayer`へ処理を委譲
- 再生速度・一時停止のGUIコントロールを提供する

ロボット（UR5e）は`assets/ur5e.urdf`を`viser.extras.ViserUrdf`で読み込み、`move_joint`の
関節角をそのまま流し込んで描画する。ハンド（Robotiq 2F-85、`assets/robotiq_2f85.obj`）は
可動部を持たない一体型メッシュとして扱い、`yourdfpy`のフォワードキネマティクスで求めた
`tool0`リンクの姿勢に追従させる（OVERVIEW.md 4.2節）。ロジック層（時間進行・状態更新）は
`recipe_player.py`に隔離してあり、そちらはブラウザなしでユニットテスト可能。
"""

from __future__ import annotations

import os
import sys
import time
import types
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import trimesh
import viser
import yourdfpy
from scipy.spatial.transform import Rotation

# viser.extras.__init__ は Record3D 用ヘルパーを無条件でimportし、無関係な
# オプション依存（liblzfse、動画コーデック用でURDF表示には不要）が無いと
# sys.exit(1)する。ViserUrdfしか使わないため、事前にダミーモジュールを
# sys.modulesへ登録して回避する。
if "liblzfse" not in sys.modules:
    sys.modules["liblzfse"] = types.ModuleType("liblzfse")

from viser.extras import ViserUrdf  # noqa: E402

from app import scene_layout  # noqa: E402
from app.playback.recipe_player import HAND_COLORS, RecipePlayer  # noqa: E402

DT_BACK_URL = os.environ.get("DT_BACK_URL", "http://dt-back:8000")
ASSETS_DIR = Path(__file__).parent / "assets"
UR5E_URDF_PATH = ASSETS_DIR / "ur5e.urdf"
ROBOTIQ_OBJ_PATH = ASSETS_DIR / "robotiq_2f85.obj"

SPEED_PRESETS = ("1x", "2x", "10x")
_SPEED_VALUES = {"1x": 1.0, "2x": 2.0, "10x": 10.0}

_TICK_SEC = 1.0 / 30.0


def fetch_recipe(process: str = "unit123_transfer") -> dict[str, Any]:
    """dt-back の /generate-recipe を呼び出し、レシピJSONを取得する。"""
    response = httpx.post(
        f"{DT_BACK_URL}/generate-recipe",
        json={"process": process},
        timeout=10.0,
    )
    response.raise_for_status()
    return response.json()


def _load_hand_mesh() -> tuple[np.ndarray, np.ndarray]:
    mesh = trimesh.load(ROBOTIQ_OBJ_PATH, force="mesh")
    return np.asarray(mesh.vertices), np.asarray(mesh.faces)


def _matrix_to_wxyz(matrix: np.ndarray) -> tuple[float, float, float, float]:
    x, y, z, w = Rotation.from_matrix(matrix[:3, :3]).as_quat()
    return (w, x, y, z)


class SceneObjects:
    """レシピの`objects`に対応するviserシーンノードを保持し、毎フレーム同期する。"""

    def __init__(self, server: viser.ViserServer, player: RecipePlayer) -> None:
        self._server = server
        self._player = player
        self._handles: dict[str, Any] = {}
        self._viser_urdfs: dict[str, ViserUrdf] = {}
        # ハンドのFK計算専用（メッシュ読み込みなし・軽量）のyourdfpyインスタンス
        self._fk_urdfs: dict[str, yourdfpy.URDF] = {}
        self._hand_handles: dict[str, Any] = {}
        self._hand_types: dict[str, str] = {}
        self._hand_vertices, self._hand_faces = _load_hand_mesh()
        self._build()

    def _build(self) -> None:
        for object_id, obj in self._player.objects.items():
            if obj.type == "robot":
                self._build_robot(object_id)
            else:
                color = (200, 60, 60) if obj.type == "workpiece" else (120, 140, 160)
                self._handles[object_id] = self._server.scene.add_box(
                    f"/objects/{object_id}",
                    dimensions=(0.15, 0.15, 0.15),
                    position=self._player.world_position(object_id),
                    color=color,
                )

    def _build_robot(self, object_id: str) -> None:
        base_position = self._player.world_position(object_id)
        root_name = f"/objects/{object_id}"

        try:
            self._server.scene.add_frame(
                root_name, position=base_position, show_axes=False
            )
            self._viser_urdfs[object_id] = ViserUrdf(
                self._server, UR5E_URDF_PATH, root_node_name=root_name
            )
            self._fk_urdfs[object_id] = yourdfpy.URDF.load(
                UR5E_URDF_PATH, load_meshes=False
            )
        except Exception as exc:  # pragma: no cover - defensive fallback
            print(f"[viewer] failed to load UR5e URDF for {object_id}: {exc!r}")
            self._handles[object_id] = self._server.scene.add_box(
                root_name,
                dimensions=(0.2, 0.2, 0.9),
                position=base_position,
                color=(80, 80, 90),
            )

    def sync(self) -> None:
        for object_id, obj in self._player.objects.items():
            state = self._player.get_state(object_id)
            if obj.type == "robot":
                self._sync_robot(object_id, state)
            else:
                handle = self._handles.get(object_id)
                if handle is not None:
                    handle.position = self._player.world_position(object_id)

    def _sync_robot(self, object_id: str, state: Any) -> None:
        joints = state.joints
        if joints is None:
            return

        viser_urdf = self._viser_urdfs.get(object_id)
        if viser_urdf is not None:
            viser_urdf.update_cfg(np.asarray(joints))

        fk_urdf = self._fk_urdfs.get(object_id)
        if fk_urdf is None:
            return
        fk_urdf.update_cfg(np.asarray(joints))
        tool0_in_base = fk_urdf.get_transform("tool0", "base_link")

        base_position = self._player.world_position(object_id)
        hand_position = tuple(
            b + t for b, t in zip(base_position, tool0_in_base[:3, 3])
        )
        hand_wxyz = _matrix_to_wxyz(tool0_in_base)

        hand_type = state.hand_type or "handA"
        hand_handle = self._hand_handles.get(object_id)
        if hand_handle is None or self._hand_types.get(object_id) != hand_type:
            if hand_handle is not None:
                hand_handle.remove()
            hand_handle = self._server.scene.add_mesh_simple(
                f"/objects/{object_id}/hand",
                vertices=self._hand_vertices,
                faces=self._hand_faces,
                color=HAND_COLORS[hand_type],
                position=hand_position,
                wxyz=hand_wxyz,
            )
            self._hand_handles[object_id] = hand_handle
            self._hand_types[object_id] = hand_type
        else:
            hand_handle.position = hand_position
            hand_handle.wxyz = hand_wxyz


def build_speed_controls(server: viser.ViserServer, player_ref: dict[str, RecipePlayer | None]) -> None:
    with server.gui.add_folder("Playback"):
        speed_dropdown = server.gui.add_dropdown("Speed", options=SPEED_PRESETS, initial_value="1x")
        pause_button = server.gui.add_button("Pause / Resume")

        @speed_dropdown.on_update
        def _(_: Any) -> None:
            player = player_ref.get("player")
            if player is not None:
                player.set_speed(_SPEED_VALUES[speed_dropdown.value])

        @pause_button.on_click
        def _(_: Any) -> None:
            player = player_ref.get("player")
            if player is not None:
                player.toggle_pause()


def main() -> None:
    server = viser.ViserServer()

    scene_layout.build_static_scene(server)

    player_ref: dict[str, RecipePlayer | None] = {"player": None}
    scene_objects_ref: dict[str, SceneObjects | None] = {"scene_objects": None}

    build_speed_controls(server, player_ref)

    @server.gui.add_button("Generate Recipe").on_click
    def _(_: Any) -> None:
        recipe = fetch_recipe()
        print(f"received recipe: {recipe['recipe_id']}")
        player = RecipePlayer(recipe, static_positions=scene_layout.STATIC_POSITIONS)
        player_ref["player"] = player
        scene_objects_ref["scene_objects"] = SceneObjects(server, player)

    last_tick = time.monotonic()
    while True:
        now = time.monotonic()
        dt = now - last_tick
        last_tick = now

        player = player_ref.get("player")
        scene_objects = scene_objects_ref.get("scene_objects")
        if player is not None:
            player.advance(dt)
            if scene_objects is not None:
                scene_objects.sync()

        time.sleep(_TICK_SEC)


if __name__ == "__main__":
    main()

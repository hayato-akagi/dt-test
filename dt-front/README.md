# dt-front

Viserフロントエンド。`dt-back`が生成した確定済みレシピJSONをブラウザ上で3D描画・再生する「見た目」。外部向けAPIは持たない。

親仕様：[プロジェクトルートREADME](../README.md)

---

## 1. 責務

1. `dt-back`から送られる確定済みレシピJSONの受信
2. Unit1〜3・搬送ラインの静的空間レイアウトの構築
3. `timeline`を`time_offset`順に再生（等倍・倍速・一時停止対応）
4. ロボットの関節姿勢の反映、ハンドの追従、ツールチェンジの色変更表現
5. 部品等ワークオブジェクトの親子関係に基づく位置追従

**`depends_on`は一切解釈しない。** 受信済みJSONの`time_offset`（絶対値）のみを再生の基準とする。

---

## 2. ディレクトリ構成

```
dt-front/
├── Dockerfile
├── requirements.txt
└── app/
    ├── viewer.py
    ├── scene_layout.py
    ├── assets/
    │   ├── ur5e.urdf
    │   ├── ur5e_meshes/visual/*.dae   # ur5e.urdfが相対パスで参照するvisualメッシュ
    │   ├── robotiq_2f85.obj           # 複数リンクの実メッシュをデフォルト姿勢で1個に結合した静的メッシュ
    │   └── THIRD_PARTY_LICENSE_ur5e.txt
    └── playback/
        └── recipe_player.py
```

---

## 3. モジュール仕様

### 3.1 `viewer.py`

Viserサーバーの起動とシーン初期化のエントリポイント。

- Viserサーバーを起動し、ブラウザ接続を待受
- `scene_layout.py`で静的オブジェクト（Unit筐体、搬送ライン、棚、ステージ等）を配置
- レシピ受信後、`recipe_player.py`に処理を委譲
- 再生速度・一時停止のUIコントロール（スライダー、ボタン等）をViserのGUIパネルで提供

### 3.2 `scene_layout.py`

空間レイアウトの静的定義。

- Unit1（左上）・Unit3（右上）・Unit2（下側、両者と搬送ラインで接続）の座標系を定義
- 搬送ライン↓（Unit1→Unit2）、搬送ライン↑（Unit2→Unit3）のレール座標（始点・終点）を定義
- 各Unit中央のロボットベース座標（ロボット1・2・3）
- 棚1・棚2・台の初期位置、ツールスタンド位置を定義
- レシピの`objects`初期状態（`initial_parent`, `initial_pose`）はこのレイアウト座標系を基準とする

### 3.3 `playback/recipe_player.py`

レシピJSONを受け取り、`time_offset`順にシーンを更新する再生エンジン。

**再生ループの基本方針**

- 内部で経過時間`t`を保持し、`t`に速度倍率（1x, 2x, 10x等）を掛けて進める。一時停止は`t`の更新を止めるだけ
- 各フレームで、`time_offset <= t <= time_offset + duration_sec`を満たすイベントを全て抽出し、該当する`actor`のオブジェクトを更新する
- 複数イベントが同時に該当範囲にある場合（並列動作）、それぞれの`actor`ごとに独立して処理する（相互依存はない前提。依存解決済みのJSONのため）

**action種別ごとの処理**

| action | 処理内容 |
|---|---|
| `move_joint` | `params.robot_joints`を目標関節角として、開始時刻から`duration_sec`かけて線形（またはease）補間しロボットの姿勢を更新 |
| `grasp` | `duration_sec`経過後（またはイベント開始時）、`target`オブジェクトの親を`actor`（ハンド）に変更し、以後`actor`のリンク座標に追従させる |
| `release` | `target`の親を`params.parent_to`に変更し、以後そのオブジェクトのローカル座標に固定 |
| `tool_change` | イベント開始から`params.pause_sec`秒はハンドを静止（装着モーション風の間）させ、経過後にハンドメッシュのマテリアルカラーを`params.hand_type`に対応する色へ切替 |
| `transport` | `params.from`→`params.to`の座標間を、`duration_sec`かけて水平線形補間（レール上の単純スライド） |
| `wait` | シーン更新なし（対象オブジェクトはそのまま静止）。`duration_sec`の間、時間だけが経過する。他`actor`の並行イベントは通常通り処理される |

### 3.4 ハンドの色管理

- ハンドメッシュ（Robotiq 2F-85）は各ロボットにつき1個だけ常時表示
- `hand_type`と色のマッピングをコード内に定数として保持する

| hand_type | color |
|---|---|
| handA | グレー／黒 |
| handB | ブルー／黄色 |

- 形状の差し替えは行わない。`tool_change`イベント処理時にマテリアルの`color`プロパティのみを変更する

### 3.5 アセット

| ファイル | 内容 |
|---|---|
| `assets/ur5e.urdf` | UR5e、工具なしの空身URDFモデル（[Universal_Robots_ROS2_Description](https://github.com/UniversalRobots/Universal_Robots_ROS2_Description)由来、BSD-3-Clause。`ur5e_meshes/visual/*.dae`を相対パスで参照、collision要素は本プロジェクトでは不要なため削除済み） |
| `assets/ur5e_meshes/visual/*.dae` | 上記URDFが参照する実visualメッシュ一式 |
| `assets/robotiq_2f85.obj` | Robotiq 2F-85（[robotiq_arg85_description](https://github.com/a-price/robotiq_arg85_description)由来、BSD）。複数リンクの実メッシュをデフォルト（全関節角0）姿勢で1個のメッシュへ結合した、可動部制御を持たない静的メッシュ |
| `assets/THIRD_PARTY_LICENSE_ur5e.txt` | 上記ur5e.urdf/メッシュのライセンス全文 |
| `assets/THIRD_PARTY_LICENSE_robotiq.txt` | 上記robotiq_2f85.objの出典・ライセンス表記 |

`viewer.py`は`assets/ur5e.urdf`を`viser.extras.ViserUrdf`で読み込み、`move_joint`の`robot_joints`をそのまま関節姿勢として反映する。ハンド（`robotiq_2f85.obj`）は`yourdfpy`のフォワードキネマティクス（`tool0`リンク）で得た姿勢に追従させ、`tool_change`時は同一ジオメトリのまま`add_mesh_simple`を色違いで再生成する（viserの`MeshHandle`はcolorを実行時変更できないため）。

---

## 4. 再生速度・一時停止の制御

- Viser側のGUIパネルに速度スライダー（1x, 2x, 10x等）と一時停止ボタンを配置
- 速度変更・一時停止は`recipe_player.py`内部の時間進行ロジックのみで完結させ、レシピJSON自体の再計算・再取得は不要とする

---

## 6. テスト方針

- コンテナ上（`docker compose run dt-front ...`または起動中コンテナへの`exec`）で実行する
- `pytest`を使用し、`app/tests/`配下に配置する
- 最低限カバーすべき範囲：
  - `recipe_player.py`：サンプルレシピJSONを与えた際、各`action`種別のシーン更新処理（`move_joint`補間、`grasp`/`release`の親子関係切替、`tool_change`の色切替、`transport`の座標補間）が期待通り呼ばれること
  - 並列イベント（同時刻帯に複数`actor`のイベントが存在する場合）が両方正しく処理されること
  - 倍速・一時停止による時間進行ロジックの単体テスト（実ブラウザ描画は対象外、内部状態の検証に留める）
- ブラウザ描画そのものの自動テストは対象外とし、ロジック層（時間進行・状態更新）のみをテスト対象とする



- `dependency_resolver`が確定させた`time_offset`のみを信頼し、`depends_on`フィールドは無視（読み込むが再生ロジックには使わない）
- 物理演算ライブラリ（衝突・剛体力学等）は導入しない。全ての「接触」は親子関係の切替（`grasp`/`release`）で表現する
- 台の移動（`transport`）は単純な線形補間のみ。コンベア分割や加減速演出は不要
- エラー情報（`Recipe.error`）を受信した場合は、`timeline`が空である前提でエラーメッセージ表示のみ行う（現状は`dt-back`側で常に未使用のため、実装は後回しでよい）

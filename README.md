# dt-simulation

自動化実験プロセスの可視化・最適化シミュレーション環境。
このREADMEは実装を行うコーディングエージェント向けの仕様書である。

---

## 1. 目的

1. 実験工程のスケジューリング最適化（並列化の検証）
2. 外部サービス経由でのタスク指示とタイムライン計算
3. 実機データを反映した時間ベースのシミュレーション（加温モデル等）
4. Webブラウザ上での3Dアニメーション視覚化

---

## 2. アーキテクチャ

2コンテナ構成。物理エンジン（Mujoco等）は不採用。時間管理の正確性を最優先とし、軌道・衝突は簡易処理とする。

| コンテナ | サービス名 | 役割 |
|---|---|---|
| バックエンド | `dt-back` | FastAPI。ロジック・時間計算・レシピ生成・状態管理（Headless） |
| フロントエンド | `dt-front` | Viser。レシピ受信・3D描画・再生 |

### 連携フロー（時系列レシピ方式）

1. **レシピ生成**：`dt-back`が外部APIでタスク指示を受け、画面なしで時間を進め、時系列の描画レシピ（JSON）を生成する
2. **レシピ転送**：生成レシピを`dt-front`へ一括送信する
3. **描画・再生**：`dt-front`はレシピの`time_offset`に基づき再生する。読み進め速度の変更のみで等倍・倍速・一時停止を制御する（Viser側の時間管理のみで実現、バックエンドの再計算は不要）

---

## 3. dt-back（バックエンド）仕様

### 3.1 役割

- 外部APIでタスク要求・実機パラメータ更新を受付
- レシピ（timeline）の生成
- 状態・異常系判定（フラグ管理、詳細は3.3）
- 実機データのモデル化（所要時間モデル、加温・浸漬モデル）
- 高速スケジューリング探索（`dt-front`への送信をOFFにし、時間・状態計算のみを高速ループ）

### 3.2 依存関係解決とtime_offset確定

`timeline`の各イベントは`depends_on`（先行イベントIDの配列）を持つ。`dt-back`は以下を行う：

1. `depends_on`を解決し、各イベントの絶対`time_offset`を計算・確定する
2. `depends_on`が異なる複数イベントは並行実行可能（並列動作）
3. `wait`イベント（加温・浸漬等）の実行中に、別`actor`の他イベントを並行させられる。合流点となるイベントは`depends_on`に複数IDを指定し、全ての完了を待つ
4. 確定済みの`time_offset`のみを最終JSONに書き込み、`dt-front`へ渡す（`dt-front`は`depends_on`を解釈しない）

### 3.3 エラー判定（フラグ管理）

- **空振り検知**：対象物が存在しないのに「掴む」動作 → エラー
- **衝突・重複検知**：既にオブジェクトがある場所に「置く」動作 → エラー
- エラー時はレシピを生成せず、即座に外部APIへエラーを返す

### 3.4 実機データのモデル化

- **所要時間モデル**：開始位置・終了位置から移動時間を計算する予測関数
- **加温・浸漬モデル**：熱力学的な微分方程式による、時間経過に伴う液温変化の計算。`wait`イベントの`duration_sec`は、目標温度到達までの時間としてこのモデルから計算し、確定値として埋め込む

---

## 4. dt-front（フロントエンド）仕様

### 4.1 役割

- 外部向けAPIは持たない。`dt-back`から送られる描画レシピ（JSON）の受信に専念
- レシピの`timeline`を`time_offset`順に再生
- アームの手先座標（`tool0`リンク等）を毎フレーム取得し、装着中のハンドモデルを追従（位置・姿勢同期）させる

### 4.2 3Dアセット

| アセット | 詳細 |
|---|---|
| ロボットアーム | UR5（またはUR5e）URDFモデル、工具なしの空身 |
| ハンド | Robotiq 2F-85 一体型メッシュ（可動部制御不要、1つの塊として扱う） |

### 4.3 ツールチェンジの表現

- 形状の異なるモデルは用意しない
- 同一形状のハンドメッシュの**マテリアルカラーのみを切り替える**ことで仕様差を表現する
- `tool_change`イベント時、`params.pause_sec`の秒数だけツールスタンド位置で一時停止（装着モーション風）してから色を切り替える

例：
- ハンドA（標準工程用）：グレー／黒
- ハンドB（特殊工程用）：ブルー／黄色

### 4.4 移動・把持の表現

- 軌道・衝突は厳密演算せず、直線・スプライン補間等の簡易処理
- 把持：対象物が接近した際、対象オブジェクトをハンドリンクへ親子関係化（固定）する擬似処理。摩擦・接触力の計算は行わない
- 搬送ライン上の台の移動：レール上を水平線形補間で移動（コンベア分割等の演出は不要）

---

## 5. レシピ JSONスキーマ

### 5.1 全体構造

```json
{
  "recipe_id": "string",
  "generated_at": "ISO8601",
  "total_duration_sec": 0.0,
  "objects": [ /* オブジェクト初期定義 */ ],
  "timeline": [ /* イベント配列 */ ]
}
```

### 5.2 objects

```json
{
  "object_id": "part1",
  "type": "workpiece",
  "initial_parent": "shelf1",
  "initial_pose": { "position": [0,0,0], "rotation": [0,0,0,1] }
}
```

`type`: `robot` / `hand` / `workpiece` / `stage` / `transport` / `fixture`

### 5.3 timeline イベント

```json
{
  "event_id": "evt_005",
  "depends_on": ["evt_002", "evt_004"],
  "time_offset": null,
  "duration_sec": 1.5,
  "actor": "robot2",
  "action": "tool_change",
  "target": null,
  "params": { "hand_type": "handB", "pause_sec": 1.0 }
}
```

| フィールド | 型 | 説明 |
|---|---|---|
| event_id | string | イベント一意ID |
| depends_on | array | 先行event_idの配列。空配列なら同一actorの前イベント完了時刻（なければレシピ開始時刻）を起点とする |
| time_offset | number \| null | 確定後の絶対開始時刻（秒）。`dt-back`が`depends_on`解決後に書き込む |
| duration_sec | number | 所要時間（秒）。固定値、またはモデル計算結果 |
| actor | string | 動作主体のobject_id |
| action | string | 下表参照 |
| target | string \| null | 動作対象のobject_id |
| params | object | action別の付加パラメータ |

### 5.4 action種別

| action | 用途 | params |
|---|---|---|
| move_joint | ロボット関節を目標姿勢へ補間移動 | `robot_joints` |
| grasp | targetをactorへ親子関係化（把持） | `hand_type` |
| release | targetの親子関係を解除（設置） | `parent_to` |
| tool_change | ハンドの色（仕様）切替 | `hand_type`, `pause_sec` |
| transport | 台等をレール上で水平線形補間移動 | `from`, `to` |
| wait | 加温・浸漬等、時間経過のみの工程。並行して他actorのイベントを実行可能 | `model`, `model_params`（`duration_sec`はモデル計算結果） |

### 5.5 エラー情報（将来拡張、現時点未使用）

```json
{ "error": { "code": "GRASP_ON_EMPTY | PLACE_ON_OCCUPIED", "event_id": "evt_00X", "message": "string" } }
```

---

## 6. 対象プロセス例（①〜⑥工程）

初期実装対象として、以下のプロセスを想定する。

### 空間レイアウト

```
[Unit1]        [Unit3]
   |搬送↓         |搬送↑
   +----→ [Unit2] ←----+
```

- Unit1（左上）・Unit3（右上）が隣接、Unit2（下側）が両者と搬送ラインで接続
- 各Unit中央にロボット1台ずつ（ロボット1・2・3）、計3台のUR5/UR5e

### 工程

| 工程 | 場所 | 内容 |
|---|---|---|
| ① | Unit1 | ロボット1が部品1を棚1→台1へ移載 |
| ② | 搬送 | 台1がUnit1→Unit2へ搬送ライン↓を移動 |
| ③ | Unit2 | ロボット2がハンドA装着、部品1を台1→棚2へ移載 |
| ④ | Unit2 | ロボット2がハンドA→ハンドBへツールチェンジ |
| ⑤ | Unit2 | ロボット2がハンドBで部品1を棚2→台2へ移載 |
| ⑥ | 搬送 | 台2がUnit2→Unit3へ搬送ライン↑を移動 |

このプロセスにおいてはエラー判定は不要（将来拡張）。

---

## 7. 新しい「場所」・搬送工程の追加手順

「場所（棚・台等）の3D座標」は`dt-front`、「いつ・何を・どこからどこへ運ぶか」は`dt-back`が
それぞれ担当しており、両者は**同じ文字列の`object_id`／ロケーションID**（`"unit1"`, `"shelf1"`等）
だけで疎結合されている。自動検証は無いので、新しい場所を追加するときは**両方のリポジトリを同じ名前で揃えて編集**する。

例：Unit1に棚3（`shelf3`）を追加し、そこへ部品を運ぶ工程を足す場合

1. **`dt-front/app/scene_layout.py`**（3D座標の定義。詳細は`dt-front/README.md` 3.2節）
   - `SHELF3`座標定数を追加する
   - `STATIC_POSITIONS`辞書に`"shelf3": SHELF3`を追加する（`dt-back`側の`object_id`とここでの
     キーが一致していないと、`dt-front`は該当オブジェクトを原点(0,0,0)へ無警告でフォールバックする）
   - 見た目として表示したい場合は`build_static_scene()`にも箱等を追加する（任意。座標解決自体には不要）
2. **`dt-back/app/logic/timeline_builder.py`**（イベント・オブジェクト定義。詳細は`dt-back/README.md` 5節）
   - `build_<process>_objects()`に`ObjectDef(object_id="shelf3", type=ObjectType.FIXTURE, initial_parent="unit1", initial_pose=...)`を追加する
   - `build_<process>_process()`に`shelf3`を参照するイベントを追加する（例：`release`の`params={"parent_to": "shelf3"}`）
3. それぞれのテストを更新し、コンテナ内で実行する（`docker compose run --rm dt-back pytest` / `docker compose run --rm dt-front pytest`）
4. 名前の一致は自動検証されないため、追加後は`docker compose up`でブラウザ（`http://localhost:8080`）を開き、
   実際に意図した位置へ表示・移動されることを目視で確認する

---

## 8. ディレクトリ構成

```
dt-simulation/
├── README.md
├── docker-compose.yml
├── dt-back/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── models/
│       │   └── recipe.py            # 5節のJSONスキーマに対応するPydanticモデル
│       ├── logic/
│       │   ├── timeline_builder.py  # ①〜⑥工程等のイベント列を構築
│       │   ├── dependency_resolver.py  # depends_on → time_offset確定
│       │   ├── time_calc.py         # 所要時間モデル
│       │   ├── thermal_model.py     # 加温・浸漬モデル
│       │   └── state_flags.py       # エラー判定（将来）
│       └── api/
│           └── routes.py            # /generate-recipe 等
│
├── dt-front/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── viewer.py                # Viser起動・シーン構築
│       ├── scene_layout.py          # Unit1〜3・搬送ラインの静的配置
│       ├── assets/
│       │   ├── ur5e.urdf            # UR5e URDF（visualメッシュはur5e_meshes/を相対参照）
│       │   ├── ur5e_meshes/
│       │   └── robotiq_2f85.obj     # 実メッシュをデフォルト姿勢で結合した静的メッシュ
│       └── playback/
│           └── recipe_player.py     # JSON受信・time_offset順再生・倍速/一時停止制御
│
└── shared/
    └── recipe_schema.json           # dt-back/dt-front共通のJSON Schema定義
```

---

## 9. 実装時の注意点（エージェント向け）

- `dt-front`は`depends_on`を一切解釈しない。受け取った`time_offset`（確定済み絶対値）のみで再生ロジックを組むこと
- ツールチェンジは3Dモデルの差し替えではなく、色（マテリアル）変更のみで実装すること
- 物理エンジンは使用しない。衝突・軌道計算ライブラリの導入は不要
- `wait`イベントは他actorのイベントと並行実行される前提でスケジューラを設計すること（合流は`depends_on`の複数指定で表現）
- 今回のスコープ（①〜⑥工程）ではエラー判定（`state_flags.py`）は未実装でよいが、フィールド自体は`recipe.py`に予約しておくこと

---

## 10. テスト方針（全体）

- 各サービスのテストは、それぞれのコンテナ内で実行する（`docker compose run --rm dt-back pytest` / `docker compose run --rm dt-front pytest`）
- 詳細は各サービスのREADME（`dt-back/README.md` 6節、`dt-front/README.md` 6節）を参照
- 結合テスト（`dt-back`が生成したレシピJSONを`dt-front`が実際に読み込めるか）は、`docker-compose.yml`で両コンテナを起動した状態での手動確認を当面の基準とし、自動化は将来課題とする

## 11. 未確定事項

- `wait`アクションの`model_params`（加温モデルの微分方程式パラメータ）の詳細
- 高速スケジューリング探索モードの出力形式（複数レシピ候補比較用の差分表現）
- 所要時間モデルのパラメータ定義（実機データの取り込み方法）

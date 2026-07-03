# 時系列レシピ JSONスキーマ定義

親文書「システム全体仕様」で定義した時系列レシピ方式の、共通JSONフォーマットを定義する。

---

## 1. 全体構造

```json
{
  "recipe_id": "string",
  "generated_at": "ISO8601",
  "total_duration_sec": 0.0,
  "objects": [ /* オブジェクト初期定義 */ ],
  "timeline": [ /* イベント配列（時系列順） */ ]
}
```

| フィールド | 型 | 説明 |
|---|---|---|
| recipe_id | string | レシピ一意ID |
| generated_at | string | 生成日時 |
| total_duration_sec | number | レシピ全体の実機所要時間（秒） |
| objects | array | 登場オブジェクトの初期状態一覧 |
| timeline | array | イベントの時系列配列 |

---

## 2. objects（初期状態定義）

```json
{
  "object_id": "part1",
  "type": "workpiece",
  "initial_parent": "shelf1",
  "initial_pose": { "position": [0,0,0], "rotation": [0,0,0,1] }
}
```

| フィールド | 型 | 説明 |
|---|---|---|
| object_id | string | オブジェクト一意ID |
| type | string | `robot` / `hand` / `workpiece` / `stage` / `transport` / `fixture` |
| initial_parent | string \| null | 初期親オブジェクト（棚・台等）。独立配置ならnull |
| initial_pose | object | 位置・姿勢（親ローカル座標） |

---

## 3. timeline（イベント配列）

各イベントは1つの「動作」を表す。`time_offset`はレシピ開始からの経過秒。

```json
{
  "event_id": "evt_005",
  "depends_on": ["evt_002", "evt_004"],
  "time_offset": null,
  "duration_sec": 1.5,
  "actor": "robot2",
  "action": "tool_change",
  "target": null,
  "params": {
    "hand_type": "handB",
    "pause_sec": 1.0
  }
}
```

| フィールド | 型 | 説明 |
|---|---|---|
| event_id | string | イベント一意ID |
| depends_on | array | 先行して完了しているべきevent_idの配列。空配列なら、同一actorの前イベント完了時刻（前イベントがなければレシピ開始時刻）を起点とする |
| time_offset | number \| null | 開始時刻（秒、レシピ先頭起点）。バックエンドが`depends_on`から算出して確定させた絶対値をここに書き込む（フロントエンド側は絶対値のみを参照すればよい） |
| duration_sec | number | 所要時間（秒）。固定値、またはモデル計算結果（加温モデル等）を確定値として埋め込む |
| actor | string | 動作主体のobject_id（ロボット等） |
| action | string | アクション種別（下表） |
| target | string \| null | 動作対象のobject_id |
| params | object | アクション種別ごとの付加パラメータ |

**運用方針**：`depends_on`はレシピ生成（スケジューリング）時にバックエンドが解決し、最終的に`time_offset`へ絶対値を確定させてから出力する。フロントエンド（dt-front）は`depends_on`を解釈せず、確定済みの`time_offset`のみで再生する。これにより、並列探索でイベント順序や所要時間が変わっても、フロントエンド側の実装に影響しない。

### action 種別一覧

| action | 用途 | params例 |
|---|---|---|
| move_joint | ロボット関節を目標姿勢へ補間移動 | `robot_joints` |
| grasp | targetをactorへ親子関係化（把持） | `hand_type` |
| release | targetの親子関係を解除（設置） | `parent_to` |
| tool_change | ハンドの色（仕様）切替 | `hand_type`（例: `"handA"` / `"handB"`）, `pause_sec` |
| transport | 台等をレール上で水平線形補間移動 | `from`, `to` |
| wait | 加温・浸漬等、時間経過のみの工程 | `model`, `model_params`（`duration_sec`は加温モデル計算結果を確定値として使用） |

---

## 4. hand_type（ツール仕様切替）

親文書のツールチェンジ共通方針に基づく。

```json
{ "hand_type": "handA", "color": "#4d4d4d" }
```

| hand_type | 用途 | color |
|---|---|---|
| handA | 標準工程用 | グレー/黒 |
| handB | 特殊工程用（チップ交換等） | ブルー/黄色 |

`tool_change`イベントの`params.pause_sec`で、ツールスタンド位置での一時停止（装着モーション風）の秒数を指定する。

---

## 5. エラー情報（将来拡張／今回未使用）

親文書のエラー判定方針に基づき、フィールドのみ予約する。今回の①〜⑥工程では生成しない。

```json
{
  "error": {
    "code": "GRASP_ON_EMPTY | PLACE_ON_OCCUPIED",
    "event_id": "evt_00X",
    "message": "string"
  }
}
```

`error`が非nullの場合、`timeline`は生成せず、この情報のみを返す（バックエンド側仕様）。

---

## 6. ①〜⑥工程への適用例（抜粋）

```json
{
  "recipe_id": "rcp_20260702_001",
  "generated_at": "2026-07-02T10:00:00+09:00",
  "total_duration_sec": 42.5,
  "objects": [
    { "object_id": "robot1", "type": "robot", "initial_parent": "unit1", "initial_pose": {...} },
    { "object_id": "part1", "type": "workpiece", "initial_parent": "shelf1", "initial_pose": {...} },
    { "object_id": "stage1", "type": "transport", "initial_parent": "unit1", "initial_pose": {...} }
  ],
  "timeline": [
    { "event_id": "evt_001", "depends_on": [], "time_offset": 0.0, "duration_sec": 3.0, "actor": "robot1", "action": "move_joint", "target": null, "params": { "robot_joints": [...] } },
    { "event_id": "evt_002", "depends_on": ["evt_001"], "time_offset": 3.0, "duration_sec": 0.5, "actor": "robot1", "action": "grasp", "target": "part1", "params": {} },
    { "event_id": "evt_003", "depends_on": ["evt_002"], "time_offset": 3.5, "duration_sec": 2.0, "actor": "robot1", "action": "release", "target": "part1", "params": { "parent_to": "stage1" } },
    { "event_id": "evt_004", "depends_on": ["evt_003"], "time_offset": 5.5, "duration_sec": 6.0, "actor": "stage1", "action": "transport", "target": null, "params": { "from": "unit1", "to": "unit2" } },
    { "event_id": "evt_005", "depends_on": ["evt_004"], "time_offset": 11.5, "duration_sec": 1.5, "actor": "robot2", "action": "tool_change", "target": null, "params": { "hand_type": "handB", "pause_sec": 1.0 } }
  ]
}
```

---

## 7. 未確定事項

- `wait`アクションの`model_params`（加温・浸漬の微分方程式パラメータ）詳細
- 高速スケジューリング探索モード時のレシピ出力形式（複数候補比較用の差分表現）

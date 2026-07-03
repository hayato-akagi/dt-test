# dt-back

FastAPIバックエンド。実験プロセスの時間計算・レシピ生成・状態管理を担う「頭脳」。Headless運用（3D描画は行わない）。

親仕様：[プロジェクトルートREADME](../README.md)

---

## 1. 責務

1. 外部APIからのタスク指示受付
2. `timeline`イベント列の構築（プロセス定義に基づく）
3. `depends_on`の依存関係解決 → 絶対`time_offset`の確定
4. 実機データに基づく所要時間・加温/浸漬モデルの計算
5. 状態・異常系判定（エラーフラグ、現時点は未実装／予約のみ）
6. 高速スケジューリング探索（`dt-front`への送信なしでの並列最適化探索）

---

## 2. ディレクトリ構成

```
dt-back/
├── Dockerfile
├── requirements.txt
└── app/
    ├── main.py
    ├── models/
    │   └── recipe.py
    ├── logic/
    │   ├── timeline_builder.py
    │   ├── dependency_resolver.py
    │   ├── time_calc.py
    │   ├── thermal_model.py
    │   └── state_flags.py
    └── api/
        └── routes.py
```

---

## 3. モジュール仕様

### 3.1 `models/recipe.py`

レシピJSON（`recipe_id`, `generated_at`, `total_duration_sec`, `objects`, `timeline`）に対応するPydanticモデルを定義する。

- `ObjectDef`：`object_id`, `type`（`robot`/`hand`/`workpiece`/`stage`/`transport`/`fixture`）, `initial_parent`, `initial_pose`
- `TimelineEvent`：`event_id`, `depends_on`, `time_offset`（生成中は`None`、確定後に`float`）, `duration_sec`, `actor`, `action`, `target`, `params`
- `action`は文字列Enum：`move_joint` / `grasp` / `release` / `tool_change` / `transport` / `wait`
- `ErrorInfo`：`code`（`GRASP_ON_EMPTY` / `PLACE_ON_OCCUPIED`）, `event_id`, `message`（将来拡張用に予約、現時点で生成しない）
- `Recipe`：上記を統合。`error`フィールドを持ち、非nullの場合は`timeline`を空にして返す規約

### 3.2 `logic/timeline_builder.py`

特定プロセス（例：①〜⑥工程）ごとに、`TimelineEvent`のリストを組み立てる。

- プロセスごとに関数を分離する（例：`build_unit123_transfer_process(params) -> list[TimelineEvent]`）
- 各イベントの`time_offset`はこの時点では`None`のままでよい（`dependency_resolver`が後で確定させる）
- `duration_sec`は`time_calc`・`thermal_model`の計算結果を渡す
- `depends_on`は工程の論理的な前後関係に基づき設定する（同一actorの逐次工程は前イベントのIDを、複数actorの合流点は複数IDを指定）

### 3.3 `logic/dependency_resolver.py`

`depends_on`グラフを解決し、各イベントの絶対`time_offset`を確定する。

- 入力：`time_offset=None`の`TimelineEvent`リスト
- 処理：トポロジカルソートにより実行順を決定し、各イベントの`time_offset`を「`depends_on`が指す全イベントの`(time_offset + duration_sec)`の最大値」として計算する（`depends_on`が空なら0、または同一actorの前イベント完了時刻）
- 出力：全イベントの`time_offset`が確定した`TimelineEvent`リスト
- 循環依存を検出した場合は例外を送出する

### 3.4 `logic/time_calc.py`

ロボット動作（`move_joint`、`transport`等）の所要時間を、開始位置・終了位置から実機ベースで予測する。

- 入力：開始座標、終了座標、動作種別
- 出力：`duration_sec`（秒）
- 実機データに基づく予測関数（回帰式・ルックアップテーブル等、詳細は今後定義）

### 3.5 `logic/thermal_model.py`

`wait`アクション（加温・浸漬）の所要時間を、熱力学的な微分方程式に基づき計算する。

- 入力：初期温度、目標温度、加温装置のパラメータ
- 出力：目標温度到達までの`duration_sec`
- 数値積分（オイラー法等）または解析解のいずれかで実装（詳細は今後定義）

### 3.6 `logic/state_flags.py`（未実装・予約）

- 空振り検知：`grasp`時に`target`が`actor`の到達範囲内に存在しない場合
- 衝突・重複検知：`release`時に`parent_to`先に既に別オブジェクトが存在する場合
- 検知時は`ErrorInfo`を生成し、`Recipe.error`にセットして`timeline`は空で返す
- 現時点では呼び出し箇所のみ用意し、常に「エラーなし」を返す実装でよい

### 3.7 `api/routes.py`

| エンドポイント | メソッド | 説明 |
|---|---|---|
| `/generate-recipe` | POST | プロセス指定・パラメータを受け取り、`timeline_builder`→`dependency_resolver`を経て確定レシピJSONを返す |
| `/health` | GET | ヘルスチェック |

`/generate-recipe`のリクエストボディにはプロセス種別（例：`"process": "unit123_transfer"`）と、必要な実機パラメータ（初期温度、目標温度等）を含める想定。

---

## 4. 高速スケジューリング探索モード

- `dt-front`への送信を行わず、`timeline_builder`→`dependency_resolver`のみを繰り返し実行し、`total_duration_sec`を比較する
- 複数の`depends_on`パターン（並列化候補）を生成し、最短経路を選択する探索ロジックを想定
- 探索用エンドポイント・出力形式は未確定（プロジェクトルートREADME 11節参照）

---

## 5. イベントの追加方法・レシピ（プロセス）の作り方

レシピは「プロセス関数」単位で作る。1プロセス = `logic/timeline_builder.py`内の
`build_<process>_process()`（`TimelineEvent`のリストを返す）と
`build_<process>_objects()`（`ObjectDef`のリストを返す）のペアであり、
`api/routes.py`の`_PROCESS_BUILDERS`にキー登録することで
`POST /generate-recipe {"process": "<process>"}`から呼び出せるようになる。

### 5.1 既存プロセスにイベントを追加する

`build_unit123_transfer_process()`のように、`events.append(TimelineEvent(...))`を
時系列の追加したい位置に挿入する。各フィールドの決め方：

| フィールド | 決め方 |
|---|---|
| `event_id` | プロセス内で一意な文字列（例：`evt_017`）。既存IDと重複させない |
| `depends_on` | 通常は`[]`でよい（省略時は`dependency_resolver`が「同一`actor`の直前イベント完了時刻」を自動的に起点にする）。**複数`actor`の合流点**（例：搬送台の到着を待ってから掴む）だけ明示的に指定する（`evt_008`が`["evt_007", "evt_005"]`を待つ例を参照） |
| `time_offset` | 常に`None`。`dependency_resolver.resolve()`が確定させるため、ここでは書かない |
| `duration_sec` | ハードコードせず`time_calc.estimate_move_duration()`（`move_joint`/`transport`）や`thermal_model.estimate_wait_duration()`（`wait`）の返り値を使う。既存の`_GRASP_RELEASE_SEC`等の定数はプレースホルダなので、実機値が決まったら差し替える |
| `actor` | 動作主体の`object_id`。`build_<process>_objects()`に存在する`object_id`と一致させる |
| `action` | `ActionType`のいずれか（`move_joint`/`grasp`/`release`/`tool_change`/`transport`/`wait`）。新しい種別を増やす場合は`docs/RECIPE_JSON.md`を**先に**更新してから`models/recipe.py`の`ActionType`と`dt-front`側の`recipe_player.py`を対応させること（CLAUDE.md参照） |
| `target` | `grasp`/`release`で操作対象となる`object_id`。それ以外は`None` |
| `params` | action別のパラメータ（下表）。`docs/RECIPE_JSON.md` 3節が正 |

| action | 必須params | 備考 |
|---|---|---|
| `move_joint` | `robot_joints`（6要素の関節角配列） | `actor`はrobotの`object_id` |
| `grasp` | `hand_type` | `target`を`actor`へ親子関係化する |
| `release` | `parent_to` | `target`の新しい親object_id |
| `tool_change` | `hand_type`, `pause_sec` | `actor`はrobotの`object_id`（ハンド用の別objectは不要、`dt-front`は`actor`自身の色状態として扱う） |
| `transport` | `from`, `to` | `dt-front`の`scene_layout.STATIC_POSITIONS`（`unit1`/`unit2`/`unit3`等）で解決されるロケーションIDを使うこと |
| `wait` | `model`, `model_params` | `duration_sec`は`thermal_model.estimate_wait_duration()`の結果を確定値として埋め込む |

### 5.2 新しいプロセス（レシピ種別）を追加する

1. `logic/timeline_builder.py`に`build_<process>_process(params: dict) -> list[TimelineEvent]`と
   `build_<process>_objects() -> list[ObjectDef]`を追加する（5.1のルールでイベントを組み立てる）
2. `api/routes.py`の`_PROCESS_BUILDERS`に`"<process>": (build_<process>_process, build_<process>_objects)`を追加する
3. `objects`で使う`object_id`（`unit1`等の静的ロケーション含む）は、`dt-front`の`scene_layout.py`が
   前提とする座標系と名前が一致している必要がある（`dt-front`は別サービスなので、名前だけで疎結合している）
4. `POST /generate-recipe`に`{"process": "<process>", "params": {...}}`を送ると、
   `build_timeline` → `state_flags.check_timeline`（エラー判定）→ `dependency_resolver.resolve`
   （`time_offset`確定）を経た確定レシピJSONが返る
5. `app/tests/test_routes.py`・`timeline_builder`用のテストを追加し、コンテナ内で`pytest`を通してから完了とする

---

## 6. テスト方針

- コンテナ上（`docker compose run dt-back ...`または起動中コンテナへの`exec`）で実行する。ローカル環境への直接インストールは想定しない
- `pytest`を使用し、`app/tests/`配下に配置する
- 最低限カバーすべき範囲：
  - `dependency_resolver`：循環依存の検出、`depends_on`複数指定時の`time_offset`確定値の正しさ、並列イベントのtime_offset重複許容
  - `timeline_builder`：①〜⑥工程を指定した際に、期待通りのイベント数・action種別が生成されること
  - `time_calc` / `thermal_model`：既知の入力に対する計算結果の妥当性（境界値含む）
  - `api/routes.py`：`/generate-recipe`が正しいレシピJSON構造（`models/recipe.py`のスキーマ）を返すこと
- `docker-compose.yml`にテスト実行用のサービスまたはコマンド例を用意する（例：`docker compose run --rm dt-back pytest`）



- `time_offset`が`None`のままのレシピを外部に返さないこと（必ず`dependency_resolver`を通す）
- `thermal_model`の計算結果は、レシピ生成時点で確定した数値として`duration_sec`に埋め込む（`dt-front`側での再計算は行わない）
- `state_flags`は将来有効化される前提でインターフェースだけ先に用意しておくこと

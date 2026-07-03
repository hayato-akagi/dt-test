# CLAUDE.md

このファイルはClaude Codeがこのリポジトリで作業する際のガイドです。

## プロジェクト概要

自動化実験プロセスの可視化・最適化シミュレーション環境。詳細は以下を参照：

- `README.md` — 全体構成、ディレクトリ構成、テスト方針
- `docs/OVERVIEW.md` — アーキテクチャ、時系列レシピ方式、共通設計方針
- `docs/RECIPE_SCHEMA.md` — レシピJSONスキーマ（timeline / depends_on / action種別）
- `dt-back/README.md` — バックエンド詳細仕様
- `dt-front/README.md` — フロントエンド詳細仕様

作業前に、該当する範囲のドキュメントを必ず読むこと。

## アーキテクチャ概要

2コンテナ構成。物理エンジンは不採用、時間管理の正確性を最優先。

- `dt-back`（FastAPI, Headless）：レシピ生成・時間計算・状態管理
- `dt-front`（Viser）：レシピ受信・3D描画・再生

連携は「時系列レシピ方式」：`dt-back`が`depends_on`を解決して`time_offset`を確定させたJSONを生成し、`dt-front`へ渡す。`dt-front`は`depends_on`を解釈せず、確定済み`time_offset`のみで再生する。

## 作業範囲の分離

- ルート/インフラ（`docker-compose.yml`, 各`Dockerfile`, `shared/`）とサービス内部ロジックは別作業として扱う
- `dt-back`と`dt-front`の内部実装は互いに独立している。片方の作業でもう片方のロジックファイルに手を入れない
- 具体的な作業指示は `agent_prompts.md` のプロンプト例を参照

## コマンド

```bash
# ビルド・起動
docker compose build
docker compose up

# dt-back テスト
docker compose run --rm dt-back pytest

# dt-front テスト
docker compose run --rm dt-front pytest
```

## テスト方針

- 各サービスのテストは必ずコンテナ内で実行する（ホストへの直接インストールは行わない）
- `dt-back`：`dependency_resolver`（循環依存・並列time_offset確定）、`timeline_builder`（工程ごとのイベント生成）、`time_calc`/`thermal_model`、`/generate-recipe`のレスポンス構造を最低限カバー
- `dt-front`：`recipe_player`のaction種別ごとの処理、並列イベント処理、倍速・一時停止の時間進行ロジックを最低限カバー。ブラウザ描画そのものは対象外
- 変更を加えた場合は、関連するテストをコンテナ内で実行してから完了とすること

## 実装上の重要ルール

- ツールチェンジ（ハンド仕様の切替）はメッシュの差し替えではなく、マテリアルカラーの変更のみで表現する
- 物理エンジン・衝突判定ライブラリは導入しない。接触は親子関係の切替（`grasp`/`release`）で表現する
- `dt-back`が確定させた`time_offset`（絶対値）以外の時間情報を`dt-front`側の再生ロジックの根拠にしない
- `wait`（加温・浸漬等）イベントは、他`actor`のイベントと並行実行されうる前提で扱う
- レシピJSONのフィールド・アクション種別を追加/変更する場合は、必ず`docs/RECIPE_SCHEMA.md`を先に更新してから実装する

## ドキュメント更新ルール

- 仕様に影響する変更（新しいaction種別、スキーマ変更、レイアウト変更等）を行った場合、該当するREADME/docsを同一コミットで更新する
- ドキュメントとコードが矛盾する状態で作業を終えない

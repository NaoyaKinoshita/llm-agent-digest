# BigQuery × A2UI v1.0 最小 SSE サンプル（おかき味パラメータ分析）

Google ADK（`a2ui-adk`）＋ FastAPI SSE ＋ React（`@a2ui/react`）＋ BigQuery による、**最小構成の A2UI v1.0 ダッシュボード分析アプリ**です。
認証・Firestore・Cloud Tasks・Terraform などをすべて省き、A2UI の仕組みと SSE 配信だけをそのまま動かして確認できます。

## アーキテクチャ

```text
React (@a2ui/react + Recharts)
  │  POST /api/chat  (SSE: text/event-stream)
  ▼
FastAPI (InMemoryRunner)
  ├─ event: phase    ("reading" -> "fetching" -> "charting")
  ├─ event: a2ui     (createSurface / updateComponents の構造 JSON のみ)
  ├─ event: dataset  (result_id ごとの行データ本体)
  ├─ event: text     (A2UI が出なかった場合の説明文)
  └─ event: done     (session_id)
  │
  ▼
Google ADK (composer_agent)
  ├─ data_agent (tools: list_tables / get_table_info / execute_sql)
  │    └─ BigQuery の結果を tool_context.state["query_result:<id>"] に保存
  │       （LLM には result_id・列名・先頭 5 行プレビューだけ返す）
  └─ SendA2uiToClientToolset (ExpressFormatFactory)
       └─ Callout / KpiCard / RadarChart / BarChart / PieChart / DataTable
          （dataset は $/datasets/<result_id> の参照パスのみ出力）
```

## なぜ全行を A2UI に直接埋め込まないのか

LLM に BigQuery の全行をそのまま渡して A2UI JSON を生成させると、トークン消費が膨らむだけでなく**数値の書き間違い（ハルシネーション）**の原因になります。
このサンプルでは以下のように責務を分離しています。

1. **`data_agent` の `execute_sql()`** がクエリ結果を ADK の `tool_context.state["query_result:<result_id>"]` に退避し、LLM には `result_id`・列名・先頭 5 行だけ返します。
2. **`composer_agent`** は「UI 設計図（`createSurface` / `updateComponents`）」とデータ参照パス `$/datasets/<result_id>` だけを生成します。
3. **検証コールバック（`after_tool_callback`）** が `result_id` の実在・列名・`updateDataModel` 禁止をチェックし、不正なら `skip_summarization=False` へ戻して LLM に修正再試行させます。
4. **FastAPI SSE** が検証済みの `a2ui` イベントと `dataset` イベント（実データ）を別々に配信し、**React** が `@a2ui/react` の `updateDataModel` で `/datasets/<result_id>` へ注入して描画します。

## ディレクトリ構成

```text
samples/a2ui-okaki-analytics/
├── scripts/
│   └── seed_okaki_data.py        # BigQuery デモデータ投入（商品12件・レビュー600件）
├── backend/
│   ├── pyproject.toml
│   ├── .env.example
│   └── app/
│       ├── const.py              # A2UI / BigQuery 共通定数
│       ├── main.py               # FastAPI エンドポイント（POST /api/chat）
│       ├── models.py             # API リクエストモデル（ChatRequest）
│       ├── service.py            # InMemoryRunner と SSE ストリーミング処理
│       ├── a2ui/
│       │   ├── components.py     # カスタム6種（CUSTOM_COMPONENTS 単一定義元）
│       │   ├── catalog.py        # BasicCatalog.derive + Express few-shot 3例
│       │   └── validator.py      # 封筒検証・state 整合検証・参照抽出
│       └── agents/
│           ├── agent.py          # data_agent / composer_agent 定義
│           ├── models.py         # エージェント出力モデル（QueryResultSummary）
│           ├── prompts.py        # data_agent / composer_agent の指示文
│           └── tools/bigquery.py # dry-run 付き SELECT 専用 BigQuery ツール
└── frontend/
    └── src/
        ├── App.tsx               # 画面の組み立て
        ├── useChat.ts            # 会話の状態・送信・中断・リセット
        ├── sse.ts                # fetch + ReadableStream の SSE クライアント
        ├── types.ts              # SSE イベント・会話・データの型
        ├── a2ui/
        │   ├── const.ts          # backend/app/const.py と揃えるカタログ定数
        │   ├── catalog.tsx       # Zod スキーマ + React 実装の登録
        │   ├── A2uiMessageView.tsx
        │   └── styles.css        # Row 配下 KPI カードの横並び・横スクロール調整
        ├── components/
        │   ├── ExampleQuestions / MessageList / ChatForm       # チャット画面の部品
        │   └── CalloutCard / KpiCard / ChartCard / ChartView   # A2UI カタログの部品
        └── utils/number.ts       # 数値への変換
```

## セットアップと起動

### 前提
- Python 3.12+ / [uv](https://docs.astral.sh/uv/)
- Node.js 22+ / [pnpm](https://pnpm.io/)
- GCP プロジェクト（BigQuery 利用権限あり）と `gcloud auth application-default login`

### 1. BigQuery にデモデータを投入

```bash
cd backend
uv sync

# まずは書き込まずに内容を確認（任意）
uv run python ../scripts/seed_okaki_data.py --project-id <PROJECT_ID> --dry-run

# BigQuery へ投入（<PROJECT_ID>.okaki_demo に okaki_products / okaki_reviews を作成）
uv run python ../scripts/seed_okaki_data.py --project-id <PROJECT_ID>
```

### 2. 環境変数を設定（backend）

```bash
cd backend
cp .env.example .env
```

`.env` を編集します。

- **Google AI Studio を使う場合**: `GOOGLE_API_KEY` に API キーを設定
- **Vertex AI を使う場合**: `GOOGLE_GENAI_USE_VERTEXAI=true`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=global` のコメントアウトを外す
- どちらも `BQ_DATASET=<PROJECT_ID>.okaki_demo` と `GEMINI_MODEL=gemini-helium`（利用可能なモデル名）を設定

### 3. バックエンド起動（ポート 8000）

```bash
cd backend
uv run uvicorn app.main:app --reload --port 8000
```

### 4. フロントエンド起動（ポート 3000）

別ターミナルで実行します。

```bash
cd frontend
pnpm install
pnpm dev
```

ブラウザで `http://localhost:3000` を開き、画面上の質問例（例:「おかき別の月間販売袋数を KPI カードと棒グラフ・一覧表で見せて」）をクリックして送信してください。

## SSE イベント仕様（`POST /api/chat`）

リクエストボディ:
```json
{ "question": "定番ザクザクおかきの味をレーダーチャートで見せて", "session_id": null }
```

レスポンス（`text/event-stream`）:
| event | data 例 | 説明 |
|---|---|---|
| `phase` | `{"phase": "reading" \| "fetching" \| "charting"}` | 現在の処理段階 |
| `a2ui` | `{"messages": [...]}` | 検証済み A2UI v1.0 メッセージ配列（構造のみ） |
| `dataset` | `{"result_id": "a1b2c3d4", "columns": [...], "rows": [...], "truncated": false}` | `$/datasets/<result_id>` に注入する実データ |
| `text` | `{"text": "..."}` | A2UI が出力されなかった場合の通常テキスト応答 |
| `error` | `{"message": "..."}` | エラー発生時のメッセージ |
| `done` | `{"session_id": "..."}` | 1 往復の完了通知（次回以降の質問に引き継ぐ） |

## チェック

```bash
# backend
cd backend
uv run ruff format --check . && uv run ruff check .

# frontend
cd frontend
pnpm exec prettier --check src && pnpm exec tsc -b && pnpm exec vite build
```

## 注意事項
- このサンプルは**ブログ・ローカル学習向けの最小実装**です。本番運用時は認証・レート制限・データ永続化（Firestore 等）・IAM 最小権限・モデルガードレール（Model Armor 等）を追加してください。
- フロントエンドの `pnpm-workspace.yaml` には `@a2ui/web_core@0.19.1` が参照する `zod@3` に対する `GHSA-mrhx-c7xc-m3w5` の一時無視設定を含めています（上流が `zod v4` へ移行したら削除予定）。

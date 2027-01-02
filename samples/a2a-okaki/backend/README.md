# backend（FastAPI）

画面からの質問を orchestrator に A2A で送り、答えを SSE で返す API です。Cloud Run へのデプロイは [deployments/README.md](../deployments/README.md) を参照してください。

```mermaid
sequenceDiagram
    participant frontend
    participant backend
    participant orchestrator
    frontend->>backend: POST /api/v1/chat/messages
    backend-->>frontend: SSE（started）
    backend->>orchestrator: A2A SendMessage
    orchestrator-->>backend: タスク（artifact）
    backend-->>frontend: SSE（画面・文章）
```

## 動かし方

`backend/` で実行します。

1. `.env.example` をコピーして `.env.local` を作り、`ORCHESTRATOR_URL` などを入れる
2. 手元の orchestrator を使うなら、先に起動しておく（[agents/README.md](../agents/README.md)）。Agent Runtime のものを使うなら、`gcloud auth application-default login` を済ませておく
3. 起動する

```bash
uv sync
uv run uvicorn main:app --reload --port 8000
```

質問を送る例です。

```bash
curl -N -H 'content-type: application/json' \
  -d '{"text": "おかき別の月間販売袋数をグラフで見せて"}' \
  http://127.0.0.1:8000/api/v1/chat/messages
```

## API

`POST /api/v1/chat/messages`

| 項目 | 内容 |
|---|---|
| `text` | 質問（1〜4000文字） |
| `context_id` | 会話を続けるときに、前回の `started` で届いた値を送る。新しい会話では省く |

答えは次の SSE イベントで届きます。

| イベント | 中身 | いつ |
|---|---|---|
| `started` | `context_id` | 受け付けた直後 |
| `part` | `artifact_id` / `artifact_name` / `agent` / `media_type` / `data` | 画面などの成果物。0個以上 |
| `text` | `text` | 答えの文章。0個以上 |
| `done` | なし | 最後まで答えた |
| `error` | `message`（利用者に見せてよい文章） | 答えられなかった |

- 1つの画面は複数の `part` に分かれて届く。同じ `artifact_id` のものをまとめて描く
- `data` の中身は見ずに渡す。A2UI かどうかは `media_type` で見分ける
- A2A をストリーミングなしで呼ぶので、`part` と `text` は最後にまとめて届く。答えが出るまで2分ほどかかることがあり、その間は15秒ごとに ping（SSE のコメント行）が流れる

## ファイル

| ファイル | 役割 |
|---|---|
| `main.py` | 起動と、HTTP クライアントの用意 |
| `apps/v1/chat/router.py` | URL と SSE |
| `apps/v1/chat/service.py` | 質問を送り、タスクをイベントに変える |
| `apps/v1/chat/schema.py` | 画面とやりとりする形 |
| `infrastructure/orchestrator.py` | A2A クライアント |
| `infrastructure/runtime_auth.py` | Agent Runtime を呼ぶときの認証 |

## テスト

```bash
uv run pytest
```

orchestrator の HTTP の返事だけを差し替え、質問の受付から SSE までを通して確かめます。

## 制限

- ログイン機能が無い。`context_id` を知っていれば会話の続きを送れる。Cloud Run では IAP で開ける人を絞っている。不特定の人に公開するなら、会話の持ち主の確認が要る
- orchestrator の Agent Card は最初の質問で読み、使い回す。接続先が変わったら backend を再起動する
- 途中で画面を閉じても、orchestrator 側の処理は最後まで続く
- どのエージェントが動いたか（`agent`）が分かるのは、画面などの成果物だけ。文章には付かない

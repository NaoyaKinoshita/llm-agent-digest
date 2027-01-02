# frontend（React）

質問を送り、エージェントの答え（A2UI の画面と文章）を表示するチャット画面です。Cloud Run へのデプロイは [deployments/README.md](../deployments/README.md) を参照してください。

## 動かし方

先に [backend](../backend/README.md) を 8000 番で起動しておき、`frontend/` で実行します。

```bash
pnpm install
pnpm dev
```

http://127.0.0.1:5173 を開きます。`/api` への通信は Vite が backend に転送します。backend を別のポートで動かすときは、`API_PROXY_TARGET=http://127.0.0.1:8010 pnpm dev` のように渡します。

| コマンド      | 内容             |
| ------------- | ---------------- |
| `pnpm test`   | テスト           |
| `pnpm build`  | 型の確認とビルド |
| `pnpm format` | 整形             |

## 答えが画面に出るまで

1. `api.ts` が質問を送り、SSE のイベントを順に読む
2. `useChat.ts` が、届いたイベントを `turn.ts` で答えにまとめる。画面は複数の `part` に分かれて届くので、同じ `artifact_id` のものを1つにする
3. 最後まで届いたら `AnswerView.tsx` が描く
   - `media_type` が `application/a2ui+json` の成果物は `A2uiView.tsx` が画面にし、作ったエージェントの名前を上に出す
   - 文章は Markdown として出す

## A2UI の部品

画面の組み立てはエージェントが決め、部品の見た目はこちらが持ちます。部品の一覧は `src/features/chat/a2ui/catalog.tsx` です。

部品を増やすときは、エージェント側の `agents/okaki_analytics/a2ui/components.py` と、こちらの `catalog.tsx` の両方に、同じ名前と項目で足します。

## 制限

- 会話は保存していない。読み込み直すと消える
- 文章だけを書いたエージェント（postcard_writer など）の名前は出ない。orchestrator の答えに入っていないため
- ログイン機能が無いので、手元では自分の端末からだけ開ける設定にしている

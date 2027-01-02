# orchestrator

利用者の質問を受け、適したエージェントに A2A で頼むエージェントです。相手が誰で何ができるかは、コードにもプロンプトにも書いていません。

| ファイル | 役割 |
|---|---|
| `registry.py` | 頼める相手を Agent Registry から見つける |
| `remote_agents.py` | 見つけた相手を、LLM が呼べるツールにする。A2A で質問を送る |
| `part_relay.py` | 相手が作った画面などを、LLM を通さずに外へ渡す |
| `agent.py` / `prompts.py` | LLM の設定と指示 |
| `executor.py` | 外から届いた依頼を受け、答えと画面を返す |
| `card.py` / `skills.py` | Agent Card（A2A の自己紹介） |

## 処理の順番

「ボリボリおかきの懸賞に応募するハガキを作って」の場合:

1. `registry.py` が Registry の一覧を取り、`okaki_analytics` と `postcard_writer` を見つける
2. `remote_agents.py` が相手1つにつきツールを1つ作る。説明には相手の Agent Card（自己紹介と skill）を使う
3. LLM が説明を読み、`postcard_writer` に気持ちのメッセージを、`okaki_analytics` に味のグラフを、同時に頼む（A2A の SendMessage）
4. グラフは LLM を通さずに外へ渡し、メッセージと合わせて答える

どの順番で誰に頼むかは LLM が決めます。

## 相手の見つけ方

デプロイすると Agent Registry に自動で登録されます。一覧は質問のたびに確かめ、60秒だけ覚えておくので、エージェントを増やしても orchestrator の変更や再起動は要りません。

Registry には Google が用意したエージェント（Workspace Agent など）や、A2A でないエージェントも載っています。質問の中身と認証のトークンを送る相手なので、次をすべて満たすものだけを使います。

- 種類が A2A
- Google が付けた Agent Runtime の印（`RuntimeReference`）と、送信先の URL が一致する
- 自分自身ではない

Registry につながらないときは、前に取った一覧で続けます。一度も取れていなければ、頼める相手がいない状態で答えます。

## 相手の呼び方

ADK 標準の `RemoteA2aAgent`（A2A の通信）を `AgentTool` で包み、ツールとして使います。自分で書いているのは、質問ごとの一覧の作り直し、認証（`common/runtime_auth.py`）、画面の受け渡しだけです。

ADK は `AgentTool` より `sub_agents` の `mode="single_turn"` を勧めていますが、`RemoteA2aAgent` はそれに対応していません。また、`sub_agents` は起動時に固定されるため、後から増えた相手を使えません。

LLM には文章だけを渡します。

| 相手の返事 | LLM に渡る文章 |
|---|---|
| 文章 | そのまま |
| 画面がある | 「すでに利用者に表示されています」と書き足す |
| 失敗、中止、聞き返しなど、完了以外の状態 | 理由と「最後まで終わっていません」 |
| つながらない、時間切れ | 決まったエラー文。ADK のエラー文には相手の URL が入るので渡さず、ログにだけ残す |
| 安全性の検査で止まった | 相手が返したお断りの文章 |

画面などの文章以外のパートは LLM に見せません。`PartRelay` に預け、`executor.py` が種類の印（media type）を付けたまま artifact として返します。中身が A2UI かどうかは、orchestrator は知りません。

## 権限（Agent Runtime）

全エージェント共通のロール（[agents/README.md](../README.md#デプロイの前に用意するもの)）に加えて、orchestrator 専用の ID に次の2つを付けています。

| ロール | 付ける範囲 | 目的 |
|---|---|---|
| `roles/agentregistry.viewer` | プロジェクト | 頼める相手の一覧を見る |
| `a2aCaller`（独自ロール。`aiplatform.reasoningEngines.query` だけ） | 頼む相手の Runtime 1つずつ | 相手を呼び出す |

独自ロールは、先に作っておきます。

```bash
gcloud iam roles create a2aCaller --project <プロジェクト ID> \
  --title "A2A Caller" --permissions aiplatform.reasoningEngines.query
```

Runtime 1つずつに付けるには、REST の `reasoningEngines/<ID>:getIamPolicy` で今の内容を読み、付け足して `:setIamPolicy` で書きます。

- **エージェントを増やしたら、その Runtime に `a2aCaller` を付ける。** 付けるまでは、見つけられても呼び出しで断られる
- `roles/aiplatform.viewer` や `roles/aiplatform.user` は使わない。ほかのエージェントの会話履歴まで読めてしまい、orchestrator が乗っ取られたときの被害が広がる
- 付けてから効くまで数分かかることがある。Registry の閲覧が効いていない間は、ログに `registry_unavailable`（403）が出る

## 制限

- **相手が利用者に聞き返すことはできない。** `AgentTool` は途中で止まった相手を再開できず、エラーになる。発注前の承認などが要るエージェントを足すときは、呼び方から見直す
- 相手は前の依頼を覚えていない（会話の ID を毎回新しくする）。続きの依頼でも、必要なことは LLM が依頼文に全部書く
- Agent Runtime の A2A は約3分で打ち切られる。複数の相手に順番に頼むと時間が足される。データを調べてから商品の紹介文を書かせた例では、材料を広く頼むと208秒、3項目以内に絞るよう指示して68秒だった（2027-01-02、手元の orchestrator から）

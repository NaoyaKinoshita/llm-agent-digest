# agents

ADK のエージェントと、それを動かす・デプロイするためのスクリプトです。コマンドはすべて `agents/` で実行します。

```
agents/
├── okaki_analytics/   おかきデータの分析エージェント（中の仕組みは okaki_analytics/README.md）
├── orchestrator/      質問を受け、適したエージェントに頼む（中の仕組みは orchestrator/README.md）
├── postcard_writer/   応募ハガキのメッセージを書くエージェント（文章だけを返す。ツールは持たない）
├── common/            全エージェント共通（ログ、Model Armor の検査、会話の保存先、依頼の確認）
├── scripts/           手元で動かす・質問を送る
└── deployments/       Agent Runtime へのデプロイ
```

## 手元で動かす

### 準備（最初の1回）

```bash
gcloud auth application-default login
uv sync
cp .env.example .env.local   # your-project-id を自分のプロジェクト ID に書き換える
```

ファイル名は `.env` ではなく **`.env.local`** です。設定は起動時に1回だけ読むので、書き換えたらサーバーを再起動します。

### 起動して質問を送る

```bash
# ターミナル①
uv run python -m scripts.serve_local

# ターミナル②
uv run python -m scripts.ask "一番安いおかきはいくら？文章だけで答えて"   # 文章で返る
uv run python -m scripts.ask "商品別の月間販売袋数を棒グラフで見せて"     # 画面で返る
```

`postcard_writer` は別のサーバー（8002番）として動かします。`okaki_analytics` と同時に動かせます。

```bash
# ターミナル①
uv run python -m scripts.serve_local postcard_writer

# ターミナル②
uv run python -m scripts.ask "「ボリボリおかき」の懸賞ハガキに載せるメッセージを書いて" \
  --url http://127.0.0.1:8002/a2a
```

データは調べられないので、商品名は依頼に含めます。

`orchestrator` は8003番です。**頼む相手は手元ではなく、Agent Registry に登録された Agent Runtime のエージェント**なので、ほかのサーバーを起動しておく必要はありません。手元で直した `okaki_analytics` を試したいときは、直接質問します。

```bash
# ターミナル①
uv run python -m scripts.serve_local orchestrator

# ターミナル②
uv run python -m scripts.ask "ボリボリおかきの懸賞に応募するハガキを作って" --url http://127.0.0.1:8003/a2a
```


- `--context-id <前回表示された ID>`: 会話を続ける
- `--full`: A2UI の JSON を省略せずに表示する
- Agent Card: http://127.0.0.1:8001/a2a/card（postcard_writer は 8002、orchestrator は 8003）

`artifact: dashboard` があれば画面が返っています。ここで見られるのは JSON までで、絵にするのは frontend の役目です。

## テスト

```bash
uv run pytest
```

`orchestrator` の相手の選別・頼み方・画面の受け渡しと、認証のトークンの宛先を確かめます。相手の HTTP の返事と LLM は偽物なので、GCP にはつなぎません。

## ログの見方

`.env.local` で `LOG_LEVEL=DEBUG` にすると、データの中身がターミナル①に出ます。

| event | いつ出るか | 出している場所 |
|---|---|---|
| `a2a_request_received` | A2A の依頼が届いた | `common/log/request.py` |
| `agent_started` / `agent_finished` | エージェントの開始・終了（`INFO` でも出る） | `common/log/plugin.py` |
| `agent_request` | エージェントが受け取った質問 | 同上 |
| `llm_called` / `llm_responded` | LLM に渡した内容と返事（トークン数も） | 同上 |
| `tool_called` / `tool_returned` | ツールの引数と結果 | 同上 |
| `bigquery_result` | SQL と結果 | `okaki_analytics/tools/bigquery.py` |
| `event_converted` | ADK のイベントを A2A の形に変換した | `okaki_analytics` と `orchestrator` の `executor.py` |
| `registry_request_sent` / `registry_page_received` | Agent Registry に一覧を求めた / 1ページ分が届いた | `orchestrator/registry.py` |
| `registry_entry_checked` | 登録1件を使うかどうか決めた（使わない理由も） | 同上 |
| `registry_loaded` / `registry_cache_used` | 頼める相手が決まった / 覚えている一覧を使った | 同上 |
| `tools_offered` | 相手をツールにして LLM に渡した（LLM が読む説明文も） | `orchestrator/remote_agents.py` |
| `agent_asked` / `agent_answered` | ほかのエージェントに頼んだ内容と返事 | `orchestrator/remote_agents.py` |
| `parts_held` / `parts_taken` | 相手が作った画面などを預かった / 取り出して外へ送る | `orchestrator/part_relay.py` |
| `agent_failed` | 相手の処理が失敗した（`INFO` でも出る。つながらないときは ADK が `A2A request failed` を出す） | `orchestrator/remote_agents.py` |
| `dashboard_build_started` | 画面の組み立てを始めた | `okaki_analytics/executor.py` |
| `passed_to_server` / `not_sent` | 外に出す / 出さないと決めた（`okaki_analytics` と `orchestrator`） | `common/log/response.py` |

- `event` は `logger.debug("event_converted", ...)` の最初の引数。`where` に出した場所（ファイル:行）が付く
- `{` で始まらない行は、ADK などのライブラリのログ
- 長い引数や結果は `common/const.py` の `MAX_LOGGED_CHARS` 文字で切る

順番だけを見たいとき:

```bash
uv run python -m scripts.serve_local 2>&1 | grep --line-buffered -E '^  "(event|agent|tool)"'
```

デプロイ先では、質問やデータの中身を Cloud Logging に残さないように `INFO` にしています。`INFO` で出るのは、どのエージェントが動いたか（`agent_started` / `agent_finished`）と失敗、ライブラリのログです。画面の検査に落ちたときの `a2ui_validation_failed` には、表の列名が入ります。

デプロイ先のログは、ログエクスプローラで次のように絞り込みます（Cloud Run の画面には出ません）。

```
resource.type="aiplatform.googleapis.com/ReasoningEngine"
textPayload=~"agent_(started|finished|failed)"
```

3つのエージェントのログが時刻の順に並びます。頼まれた側の `agent_started` は、頼まれた側の Runtime にだけ出ます。相手につながらなかったときは出ないので、`orchestrator` の `A2A request failed` を見ます。

## デプロイ

### デプロイの前に用意するもの

このサンプルには、作る手順やコードは入っていません。公式ドキュメントを見ながら用意してください。

| 用意するもの | `.env.local` の項目 |
|---|---|
| コードを置く Cloud Storage のバケット | `STAGING_BUCKET` |
| 外への通信を通す [Agent Gateway](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview)（東京）。Gemini、BigQuery、Agent Registry、ほかのエージェントへの通信を許可しておく | `EGRESS_GATEWAY` |
| [Model Armor](https://docs.cloud.google.com/model-armor/overview) のテンプレート（`us-central1`） | `MODEL_ARMOR_TEMPLATE` |

エージェントは、デプロイしたときに付く専用の ID で動きます。次の権限を付けます。

| ロール | 付ける相手 | 付ける範囲 |
|---|---|---|
| `roles/aiplatform.agentDefaultAccess`、`roles/serviceusage.serviceUsageConsumer`、`roles/browser`、`roles/modelarmor.user`、`roles/logging.logWriter`、`roles/monitoring.metricWriter` | すべてのエージェント | プロジェクト |
| `roles/bigquery.jobUser` | `okaki_analytics` | プロジェクト |
| `roles/bigquery.dataViewer` | `okaki_analytics` | おかきのデータセット |
| `roles/agentregistry.viewer` と、独自ロール `a2aCaller` | `orchestrator` | [orchestrator の「権限」](orchestrator/README.md#権限agent-runtime)を参照 |

### デプロイする

`postcard_writer` と `okaki_analytics` を先に、`orchestrator` を最後にデプロイし、権限を付けてから質問します。

```bash
uv run python -m deployments.deploy okaki_analytics            # 内容を表示するだけ
uv run python -m deployments.deploy okaki_analytics --execute  # 実際にデプロイする
```

同じ名前のエージェントがあれば更新し、無ければ新しく作ります。設定は `deployments/const.py` にあります。

| 項目 | 設定 | 理由 |
|---|---|---|
| ID | エージェント専用の ID（AGENT_IDENTITY） | 権限をエージェント単位で扱うため |
| ゲートウェイ | 出口（`asia-northeast1`） | `.env.local` の `EGRESS_GATEWAY` で指定する。先に用意しておく |
| 台数 | 最小 0 / 最大 1 | 学習用で、同時に使う人がほぼいないため |
| ライブラリ | `uv.lock` の版で固定 | 手元で確かめた版と揃えるため |

デプロイ後に質問を送るには、最後に表示される URL を `--url` に渡します。`ask` は、この URL と同じホストにだけ自分の Google 認証を付けます。

### 手元との違い

| | 手元 | Agent Runtime |
|---|---|---|
| 会話の保存先 | メモリ（再起動で消える） | Sessions（Google Cloud に残る） |
| ログの時刻 | UTC | JST |

Agent Runtime は1台の中で4つのプロセスを動かし、メモリは共有されません。会話をメモリに置くと、続きの質問が別のプロセスに届いたときに分からなくなるため、外の Sessions に保存しています。質問、回答、SQL の結果も Sessions に残ります。

### Gemini の待ち時間

Gemini は、同じ依頼でも数秒で返るときと、数分返らないときがあります。Agent Runtime の A2A は約3分で呼び出し元に 400 を返すため（2027-01-02 に1回観察）、1回の呼び出しを約1分で打ち切り、1回だけやり直します（`common/llm.py`）。1つの質問で LLM を何度も呼ぶ `okaki_analytics` は、遅い回が重なると3分を超えることがあります。

### Model Armor の検査

検査はエージェントの中で行います（`common/model_armor.py`。ADK の `ModelArmorPlugin` を補ったもの）。依頼、ツールの結果、LLM が書いた文章を見て、違反を見つけたら止め、お断りの文章を返します。

入口のゲートウェイは使いません。ゲートウェイではツールの結果を見られず、A2A の呼び出しでは検査ログが出なかったためです（2027-01-01 に確認）。

- エージェントは東京、テンプレートは `us-central1` に置く。東京のテンプレートでは、悪意のある URL と多言語の検出が使えないため。**検査する文章は米国に送られる**
- 環境変数 `MODEL_ARMOR_TEMPLATE` にテンプレートの名前を入れると動く。空なら検査せず、起動時に `model_armor_disabled` を警告する。デプロイには必須
- 検査に失敗したとき（権限不足・障害）も止める
- 標準のプラグインが見ない所は自前で補う。止めた依頼は次の依頼の履歴から除き、文章以外（画像・データ・ファイルなど）の依頼は受け付けない。画像を受け付けるときは、許可する種類と、画像の検査を足す
- テンプレートを `INSPECT_ONLY` にすると、判定が空で返るため止まらなくなる
- テンプレートの設定（`logSanitizeOperations`）により、**検査した文章が Cloud Logging に残る**。`LOG_LEVEL=INFO` でも残る
- SQL の結果のうち、LLM に渡す先頭の数行だけを検査する。残りの行は検査を通らずに画面に載る

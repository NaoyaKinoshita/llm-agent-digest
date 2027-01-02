# okaki_analytics

おかきの商品とレビューのデータ（BigQuery）を調べ、A2UI の画面か文章で答えるエージェントです。

| ファイル | 役割 |
|---|---|
| `agent.py` | エージェントの定義（`okaki_analytics` と `data_agent`） |
| `prompts.py` | LLM への指示 |
| `tools/bigquery.py` | 表の一覧・列の確認・SQL の実行 |
| `a2ui/components.py` | 画面の部品（グラフ、表など）の定義 |
| `a2ui/validator.py` | 画面の検査と、表示用データの付与 |
| `executor.py` | A2A の依頼を受けてエージェントを動かし、結果を返す形に整える |
| `card.py` / `skills.py` | Agent Card（A2A の自己紹介）と、そこに載せるできることの一覧 |

## 処理の順番

「商品別の月間販売袋数を棒グラフで見せて」と聞いたときの例です。

```mermaid
sequenceDiagram
    participant caller as 呼び出し元
    participant executor
    participant agent as okaki_analytics
    participant data as data_agent
    participant tools as BigQuery のツール

    caller->>executor: 質問
    executor->>agent: 開始
    Note over agent: LLM① data_agent に頼む
    agent-->>executor: イベント
    Note over executor: 外に出さない
    agent->>data: ツールとして呼ぶ
    Note over data: LLM② 表の一覧が見たい
    data->>tools: list_tables
    tools-->>data: 表の一覧
    Note over data: LLM③ 列が知りたい
    data->>tools: get_table_info
    tools-->>data: 列の情報
    Note over data: LLM④ SQL を書く
    data->>tools: execute_sql
    tools-->>data: 結果
    Note over data: LLM⑤ 結果を要約する
    data-->>agent: result_id と要約
    agent-->>executor: イベント
    Note over executor: 外に出さない
    Note over agent: LLM⑥ 画面を書く<br/>（send_a2ui_json_to_client を呼ぶ）
    agent-->>executor: イベント
    Note over executor: 画面を artifact にする
    Note over agent: LLM⑦ 最後の文章を書く
    agent-->>executor: イベント
    Note over executor: 文章を出す
    executor-->>caller: 画面と文章をまとめて返す
```

- **順番を決めているのは LLM**。コードに固定していないので、質問によって変わる
- **ツールを使うたびに、結果を LLM に戻してもう一度呼ぶ**。LLM がツールを呼ばずに文章だけを返したら終わり。画面を作った後に文章が続くのもこのため
- LLM は前のやりとりを覚えていないので、毎回それまでの会話を全部渡している
- まれに LLM が同じ処理を繰り返して止まらなくなるため、エージェントの1回の実行につき10回を上限にし（`data_agent` は呼ばれるたびに数え直す）、超えたら失敗として返す（`common/const.py` の `MAX_LLM_CALLS`）
- `data_agent` の中の動きは、executor からは見えない。見えるのは呼び出しと結果だけ

## executor の役割

ADK のイベントを、A2A で相手に返す形に整えます。考えたり SQL を実行したりはしません。

1. **変換**（`A2uiEventConverter`）: ADK の形を A2A の形にする。画面には `application/a2ui+json` を付け、受け取る側が見分けられるようにする
2. **選別**（`_to_user_facing_events`）: 外に出すものだけを残す
3. **仕上げ**（`_build_dashboard_messages`）: 画面に表示用データを付け、artifact にする

選別は、ツールを使ったかどうかではなく、**イベントの中身**で決めます。

| イベントの中身 | 外に出すか |
|---|---|
| A2UI の画面 | 出す（artifact） |
| 文章（ツールの呼び出しと同じイベントに入っていても、文章だけを取り出す） | 出す |
| 失敗の通知 | そのまま出す |
| `data_agent` の呼び出しと結果、`send_a2ui_json_to_client` の呼び出し | 出さない |
| LLM の思考、空の文章 | 出さない |

### ストリーミングではない

executor はイベントを1つずつ処理しますが、呼び出し元に届くのは完了後の1回だけです。SendMessage で呼ばれているためで、それまでは A2A サーバーがためておきます。SendStreamingMessage ならイベント単位で順に届きます。

SendMessage にしているのは、エージェント同士の通信で Model Armor が検査するのが SendMessage だけで、ストリーミングは対象外だからです。

## セッション

エージェントごとに別のセッションを持ちます。

| エージェント | 作るタイミング | 会話を覚えているか |
|---|---|---|
| `okaki_analytics` | A2A の `context_id` ごとに1つ。`context_id` がそのままセッション ID になる | 覚えている |
| `data_agent` | 呼ばれるたびに新しく作り、終わったら捨てる（`AgentTool` の動き） | 覚えていない |

- `data_agent` は前の会話を知らないので、`okaki_analytics` の LLM が必要なことを全部書いて依頼する
- 会話は引き継がないが、`state` に書いた内容は親のセッションにコピーされる。SQL の結果は `query_result:<result_id>` としてここに入り、executor が画面に付ける
- `okaki_analytics` のセッションは、手元ではメモリ、Agent Runtime では Sessions に保存する（`common/session.py` の `build_session_service`）
- `context_id` を知っていて Agent Runtime を呼べる人は、その会話を続けられる。`context_id` は秘密として扱い、呼び出し元が利用者ごとに管理する

## 画面の作られ方

1. **LLM** が、部品の種類・配置・使う列名と `result_id` を書く。**数値は書かない**
2. **`send_a2ui_json_to_client`**（ライブラリのツール）が、A2UI の JSON に変換して検査する。名前は「送る」だが、送ってはいない
3. **`validate_a2ui_tool_callback`** が、`result_id` と列名が実際のデータにあるかを検査する
4. **executor** が、`result_id` に対応する実データを付けて artifact にする（`attach_datasets`）

- 2 か 3 で不合格になると、エラーが LLM に返り、LLM が直して呼び直す
- 数値を LLM に書かせず 4 で付けるのは、書き間違いを防ぐため
- LLM がツールを使わず、本文に直接 A2UI を書くこともある。その場合は 3 を通らないので executor が検査し、不合格なら捨てる

### 部品を増やすには

1. `a2ui/components.py` に部品のクラスを作り、`CUSTOM_COMPONENTS` に登録する
2. frontend に描画用の部品を作る

プロンプトの修正は要りません。クラスの説明文と `Field` の `description` が、LLM への指示に自動で入ります。画面の構成も決めておらず、LLM が質問に合わせて考えます。

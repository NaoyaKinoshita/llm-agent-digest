# A2A × ADK サンプル（おかきの懸賞ハガキ）

まとめ役の AI エージェントが、得意なことの違う2つのエージェントに **A2A（Agent2Agent）** で頼み、おかきの懸賞に応募するハガキを作るサンプルです。
1人が気持ちを書き、1人が味のグラフを描き、1人がまとめます。

グラフの部分は [A2UI のサンプル](../a2ui-okaki-analytics/) を A2A で呼べるようにしたものです。

## 登場するエージェント

| エージェント | 仕事 | 得意なこと | オマージュ元 |
|---|---|---|---|
| `orchestrator` | 話を聞き、合う相手に頼んで、1枚にまとめる | 友だちの「ほしい」に気づく | ハチワレ |
| `postcard_writer` | ハガキに載せる気持ちを、短い言葉で書く | 「好き」をまっすぐ書く | ちいかわ |
| `okaki_analytics` | 味や売上のデータを調べ、グラフの画面（A2UI）にする | 言葉よりグラフ。グラフの上の一言は鳴き声だけ（点数は別に文章でも返し、`orchestrator` が伝える） | うさぎ |

題材は、ちいかわ公式X の投稿の、[気持ちをハガキに書く回（2024年3月21日）](https://x.com/ngnchiikawa/status/1770794807587221861)と、[味のグラフを描き足す回（2024年3月24日）](https://x.com/ngnchiikawa/status/1771856374672064654)です。作中では別々のハガキですが、このサンプルでは1枚にまとめます。

> このサンプルは**非公式のファンコンテンツ**で、権利者・関係各社とは一切関係ありません。画像は使っていません。エージェントの話し方、鳴き声、ハガキの言葉はキャラクターの雰囲気をまねたもので、商品名「ボリボリおかき」は作品にちなんだものです。点数や売上などのデータはすべて架空で、作品の設定とは関係ありません。

## 全体の構成

```mermaid
flowchart TD
    user(["ユーザー"])
    subgraph web["Cloud Run（IAP で保護）か、手元"]
        frontend["frontend/（React）"]
        backend["backend/（FastAPI）"]
    end
    subgraph runtime["Agent Runtime"]
        orchestrator["orchestrator<br/>話を聞き、2人に頼んでまとめる"]
        writer["postcard_writer<br/>気持ちを短い言葉で書く"]
        okaki["okaki_analytics<br/>味のデータを調べ、グラフにする"]
    end
    user --> frontend
    frontend -->|"質問（答えは SSE で返る）"| backend
    backend -->|A2A| orchestrator
    orchestrator -->|A2A| writer
    orchestrator -->|A2A| okaki
```

- **相手の見つけ方**: デプロイすると Agent Registry に自動で登録される。`orchestrator` は質問のたびに Registry を見る（60秒キャッシュ）ので、エージェントを増やしても再起動は要らない。相手の名前や得意なことは、コードにもプロンプトにも書いていない
- **グラフの渡し方**: `orchestrator` は A2UI を知らない。文章以外の成果物は、種類の印（media type）を付けたまま画面へ渡す
- **A2A の呼び方**: SendMessage（ストリーミングなし）。成果物は artifact で返す
- **通信の保護**: 各エージェントの中で Model Armor の検査をする。外への通信は Agent Gateway を通す

## 動かし方

`orchestrator` は Agent Registry から相手を見つけるので、**3人そろって動かすには、`postcard_writer` と `okaki_analytics` を Agent Runtime にデプロイする必要があります**。`postcard_writer` と `okaki_analytics` は、デプロイせずに1人ずつ手元で動かせます（Gemini と BigQuery は使います）。

必要なもの: Python 3.12 以上、[uv](https://docs.astral.sh/uv/)、Node.js、[pnpm](https://pnpm.io/)、gcloud CLI、Google Cloud のプロジェクト

1. BigQuery におかきのデータを入れる（[A2UI のサンプルの手順](../a2ui-okaki-analytics/README.md#1-bigquery-にデモデータを投入)と同じ）
2. エージェントを手元で動かす、デプロイする → [agents/README.md](agents/README.md)
3. API を動かす → [backend/README.md](backend/README.md)
4. 画面を動かす → [frontend/README.md](frontend/README.md)

画面で「ボリボリおかきの懸賞に応募するハガキを作って」と頼むと、メッセージとグラフが返ります。

## ドキュメント

| ファイル | 内容 |
|---|---|
| [agents/README.md](agents/README.md) | 手元での動かし方、ログの見方、デプロイ |
| [agents/orchestrator/README.md](agents/orchestrator/README.md) | 相手の見つけ方、頼み方、画面の渡し方 |
| [agents/okaki_analytics/README.md](agents/okaki_analytics/README.md) | 処理の順番、executor の役割、セッション、画面の作られ方 |
| [backend/README.md](backend/README.md) | API の動かし方、SSE のイベント |
| [frontend/README.md](frontend/README.md) | 画面の動かし方、A2UI の描き方 |
| [deployments/README.md](deployments/README.md) | backend と frontend のデプロイ、IAP の許可 |

## 注意

A2A の仕組みを試すためのサンプルです。参考にするときは自己責任でお願いします。Gemini、BigQuery、Agent Runtime などの利用料がかかります。自分のサービスに取り入れるときは、利用者ごとの認可、会話の持ち主の確認、利用量の上限などを、要件に合わせて考えてください。

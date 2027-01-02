# backend と frontend のデプロイ（Cloud Run）

2つを、1つの Cloud Run サービス `a2a-okaki`（東京）の中の別々のコンテナとして動かします。

```mermaid
flowchart LR
    browser(["ブラウザ"]) --> iap["IAP"]
    iap --> frontend
    subgraph service["Cloud Run「a2a-okaki」"]
        frontend["frontend（nginx、8080番）<br/>画面を配る"]
        backend["backend（FastAPI、8081番）<br/>外からは直接届かない"]
        frontend -->|/api| backend
    end
    backend -->|A2A| orchestrator["orchestrator<br/>（Agent Runtime）"]
```

- **IAP で保護する**: 画面と API にログイン機能が無いので、許可したアカウントだけが開けるようにする。許可した人どうしでは会話の持ち主を確かめていない
- **1つのサービスにする理由**: 分けると、backend を外から守るためにロードバランサーか、認証の中継が要る

エージェントのデプロイは別です（[agents/README.md](../agents/README.md)）。

## デプロイ

```bash
PROJECT=<プロジェクト ID> PROJECT_NUMBER=<プロジェクト番号> ORCHESTRATOR_ID=<orchestrator の Runtime の ID> \
  ./deployments/deploy.sh
```

Cloud Build で2つのイメージを作り、Cloud Run を更新します。orchestrator を作り直して ID が変わったときは、渡す `ORCHESTRATOR_ID` を変え、下の準備の2をやり直します。

## 初回だけ要る準備

イメージを作るために、先に次の3つを用意します。

- サービスアカウント `image-builder`（Cloud Build の実行用）
- バケット `build-source-<プロジェクト ID>`（ソースの置き場所）
- Artifact Registry のリポジトリ `app`（東京）

1. サービスアカウントを作る

   ```bash
   gcloud iam service-accounts create a2a-okaki --project <プロジェクト ID>
   ```

2. orchestrator の Runtime に、1 のサービスアカウントへの独自ロール `a2aCaller`（`aiplatform.reasoningEngines.query` だけ）を付ける。会話の履歴は読めない。REST の `reasoningEngines/<ID>:getIamPolicy` で今の内容を読み、付け足して `:setIamPolicy` で書く
3. 1回デプロイしたあと、IAP がサービスを呼べるようにする

   ```bash
   gcloud run services add-iam-policy-binding a2a-okaki \
     --project <プロジェクト ID> --region asia-northeast1 \
     --member serviceAccount:service-<プロジェクト番号>@gcp-sa-iap.iam.gserviceaccount.com \
     --role roles/run.invoker
   ```

4. 開いてよい人を許可する（人を増やすときも同じ）

   ```bash
   gcloud iap web add-iam-policy-binding \
     --project <プロジェクト ID> --region asia-northeast1 \
     --resource-type cloud-run --service a2a-okaki \
     --member user:<メールアドレス> --role roles/iap.httpsResourceAccessor
   ```

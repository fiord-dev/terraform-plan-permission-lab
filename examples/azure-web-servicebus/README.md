# Azure Web サービス + Service Bus 検証サンプル

`app/` は `POST /orders` を受け、JSON の `orderId` を Service Bus queue に送る小さな HTTP API。`GET /health` は疎通確認用。`infra/` は Azure Container Apps Consumption、Service Bus Basic queue、`Send` だけの queue authorization rule、ACR Basic とイメージ取得専用 identity を作る。検証用 API キーを知らない `POST` は 401 を返す。注文の処理を行う worker やデータベースは含まない。`202 Accepted` は queue への投入成功までを表す。

## ローカル確認

```bash
cd examples/azure-web-servicebus/app
npm ci
npm test
docker build -t azure-servicebus-plan-demo:local .
```

## Azure へのデプロイ

Azure 実機では `app/` の注文 API イメージを ACR Basic に push し、Container App に配置した。`GET /health` は200、API キーなしの `POST /orders` は401、正しいキーを付けた `POST /orders` は202となり、queue のメッセージ数が増えた。権限比較の前半では公開 Microsoft サンプルイメージを一時的に使った。実測の詳細は `docs/azure-live-verification.md`。

`.github/workflows/azure-web-demo-image.yml` は PR でテスト・ビルドを行い、main push で GHCR に公開する別経路の例。今回の ACR デプロイと Azure `apply` は自動化しておらず、PR の GitHub Actions に Azure 資格情報を渡していない。

再現時は ACR と image pull identity を先に作り、イメージを push してから Web アプリを作る。以下はリポジトリのルートで実行する例。`az acr login` と `docker` を使うため Docker の動作環境が必要。

```bash
az login
az account set --subscription '<your-subscription-id>'
export TF_VAR_subscription_id="$(az account show --query id -o tsv)"
export TF_VAR_name_suffix='chooseunique123'
export TF_VAR_container_image="acr${TF_VAR_name_suffix}.azurecr.io/orders-demo:latest"
export TF_VAR_demo_api_key="$(openssl rand -hex 24)"
terraform -chdir=examples/azure-web-servicebus/infra init
terraform -chdir=examples/azure-web-servicebus/infra apply -target=azurerm_role_assignment.image_pull
az acr login --name "acr${TF_VAR_name_suffix}"
docker build -t "$TF_VAR_container_image" examples/azure-web-servicebus/app
docker push "$TF_VAR_container_image"
terraform -chdir=examples/azure-web-servicebus/infra plan
terraform -chdir=examples/azure-web-servicebus/infra apply
```

`name_suffix` は世界で一意になるよう変更する。初回の `-target` は、まだ ACR にイメージがない段階で Web アプリの作成を避けるための初期化手順であり、通常の変更には使わない。実運用では暗号化した remote state を使う。このサンプルの Terraform state には Service Bus SAS キーとデモ API キーが含まれる。state、plan ファイル、シェル履歴を公開しない。ACR Basic には固定費がある。見積は `docs/azure-web-servicebus-cost.md`。

```bash
WEB_URL="$(terraform -chdir=examples/azure-web-servicebus/infra output -raw web_url)"
curl -fsS "$WEB_URL/health"
curl -fsS -X POST "$WEB_URL/orders" -H "x-demo-key: $TF_VAR_demo_api_key" -H 'content-type: application/json' -d '{"orderId":"demo-001"}'
```

検証終了後は同じ環境変数を設定したまま `terraform -chdir=examples/azure-web-servicebus/infra destroy` でリソースを削除し、SAS キーとデモ API キーを破棄する。ACR を残すと Basic の固定費が続く。

## 記事で比較する権限

既存リソースの通常の `plan` では、AzureRM v5.16.0 の queue authorization rule `Read` が `ListKeys` を呼ぶ。また Container App の `Read` は `ListSecrets` を呼ぶ。前者を許すと `Send` SAS キーを取得でき、後者を許すとアプリ secret として保存した接続文字列を平文で取得できる。どちらも Azure Reader の `*/read` だけでは許可されない。実機では Reader の API が両方 403 となり、通常の `plan` はまず `ListKeys` で失敗した。`ListKeys` だけを追加すると、次は `ListSecrets` で失敗した。両 action を追加すると通常の `plan` は差分なしで成功した。詳細は `docs/azure-live-verification.md`。

この構成はリスクを見せる教材であり、実運用の推奨設計ではない。実サービスでは Microsoft Entra ID でアプリを認証し、可能なら Service Bus の SAS 認証を無効化する。Container Apps の secret には直接値ではなく Key Vault 参照を使うことも検討する。

`scripts/probe-azure-web-permissions.py` は Service Bus 規則と Container App の通常 GET、`ListKeys`、`ListSecrets` の HTTP status だけを表示する。応答本文、キー、secret、Azure access token は表示しない。必要な環境変数は `AZURE_TEST_SUBSCRIPTION_ID`、`AZURE_TEST_RESOURCE_GROUP`、`AZURE_TEST_SERVICEBUS_NAMESPACE`、`AZURE_TEST_SERVICEBUS_QUEUE`、`AZURE_TEST_SERVICEBUS_RULE`、`AZURE_TEST_CONTAINER_APP`。Azure CLI にログインした各主体で同じ設定を使って実行し、status を比較する。

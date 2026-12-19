# Azure Web サービス + Service Bus 検証サンプル

`app/` は `POST /orders` を受け、JSON の `orderId` を Service Bus queue に送る小さな HTTP API。`GET /health` は疎通確認用。`infra/` は Azure Container Apps Consumption、Service Bus Basic queue、`Send` だけの queue authorization rule を作る。検証用 API キーを知らない `POST` は 401 を返す。注文の処理を行う worker やデータベースは含まない。

## ローカル確認

```bash
cd examples/azure-web-servicebus/app
npm ci
npm test
docker build -t azure-servicebus-plan-demo:local .
```

## Azure へのデプロイ

Azure 実機検証では、権限差を先に測るため公開 Microsoft サンプルイメージ `mcr.microsoft.com/azuredocs/containerapps-helloworld:latest` で `apply` した。このイメージはポート80を使うため、`TF_VAR_container_port=80` を指定した。Service Bus の `ListKeys`、Container App の `ListSecrets`、通常の `terraform plan` の実測結果は `docs/azure-live-verification.md`。このイメージは `app/` の注文 API ではない。

注文 API 自体を Azure にデプロイするには、公開コンテナイメージを用意する。`.github/workflows/azure-web-demo-image.yml` は PR でテストとビルドだけを行い、`main` への push 後に GHCR にイメージを公開する。初回公開後、パッケージの visibility を **public** に設定する。`ghcr.io/fiord-dev/terraform-plan-permission-lab/azure-orders-demo:latest` を匿名で pull できることを確認してから `apply` する。

```bash
az login
export TF_VAR_subscription_id="$(az account show --query id -o tsv)"
export TF_VAR_name_suffix='chooseunique123'
export TF_VAR_container_image='ghcr.io/fiord-dev/terraform-plan-permission-lab/azure-orders-demo:latest'
read -rsp 'Temporary demo API key: ' TF_VAR_demo_api_key
export TF_VAR_demo_api_key
terraform -chdir=examples/azure-web-servicebus/infra init
terraform -chdir=examples/azure-web-servicebus/infra plan
terraform -chdir=examples/azure-web-servicebus/infra apply
```

`name_suffix` は世界で一意になるよう変更する。実運用では暗号化した remote state を使う。このサンプルの Terraform state には Service Bus SAS キーとデモ API キーが含まれる。state、plan ファイル、シェル履歴を公開しない。Docker イメージが存在しない時点では Container App の `apply` は成功しない。

```bash
WEB_URL="$(terraform -chdir=examples/azure-web-servicebus/infra output -raw web_url)"
curl -fsS "$WEB_URL/health"
curl -fsS -X POST "$WEB_URL/orders" -H "x-demo-key: $TF_VAR_demo_api_key" -H 'content-type: application/json' -d '{"orderId":"demo-001"}'
```

検証終了後は `terraform -chdir=examples/azure-web-servicebus/infra destroy` でリソースを削除し、SAS キーとデモ API キーを破棄する。料金の前提と見積は `docs/azure-web-servicebus-cost.md`。

## 記事で比較する権限

既存リソースの通常の `plan` では、AzureRM v5.16.0 の queue authorization rule `Read` が `ListKeys` を呼ぶ。また Container App の `Read` は `ListSecrets` を呼ぶ。前者を許すと `Send` SAS キーを取得でき、後者を許すとアプリ secret として保存した接続文字列を平文で取得できる。どちらも Azure Reader の `*/read` だけでは許可されない。実機では Reader の API が両方 403 となり、通常の `plan` はまず `ListKeys` で失敗した。`ListKeys` だけを追加すると、次は `ListSecrets` で失敗した。両 action を追加すると通常の `plan` は差分なしで成功した。詳細は `docs/azure-live-verification.md`。

この構成はリスクを見せる教材であり、実運用の推奨設計ではない。実サービスでは Microsoft Entra ID でアプリを認証し、可能なら Service Bus の SAS 認証を無効化する。Container Apps の secret には直接値ではなく Key Vault 参照を使うことも検討する。

`scripts/probe-azure-web-permissions.py` は Service Bus 規則と Container App の通常 GET、`ListKeys`、`ListSecrets` の HTTP status だけを表示する。応答本文、キー、secret、Azure access token は表示しない。必要な環境変数は `AZURE_TEST_SUBSCRIPTION_ID`、`AZURE_TEST_RESOURCE_GROUP`、`AZURE_TEST_SERVICEBUS_NAMESPACE`、`AZURE_TEST_SERVICEBUS_QUEUE`、`AZURE_TEST_SERVICEBUS_RULE`、`AZURE_TEST_CONTAINER_APP`。Azure CLI にログインした各主体で同じ設定を使って実行し、status を比較する。

# Azure 実機検証: `plan` が必要とする secret 取得権限

検証日: 2026-12-20。対象は専用のリソースグループ `rg-tf-plan-fiordplan261220` 内のみ。AzureRM provider は `5.16.0`。既存 Terraform state の通常の `terraform plan` を実行した。キー、接続文字列、Container App の secret 値、access token は出力していない。

構成は `examples/azure-web-servicebus/infra/main.tf`。Service Bus Basic の `orders` queue に `Send` だけを持つ `web-publisher` 認可規則を作成し、その接続文字列を Container App の secret に保存した。Container App は検証時点では公開の Microsoft サンプルイメージを使用する。リポジトリ内の注文 API のイメージ公開・デプロイは別工程であり、今回の HTTP 疎通はその API 自体の動作検証ではない。

| 検証主体 | 認可規則 GET | `ListKeys` | Container App GET | `ListSecrets` | `terraform plan` |
| --- | ---: | ---: | ---: | ---: | --- |
| サブスクリプション Owner | 200 | 200 | 200 | 200 | 初期 `apply` 成功 |
| 専用サービスプリンシパル: 対象 RG の Reader | 200 | 403 | 200 | 403 | 失敗: `Microsoft.ServiceBus/namespaces/queues/authorizationRules/listKeys/action` |
| 同主体: Reader + 対象 RG の `TfPlanLabQueueListKeys` | 200 | 200 | 200 | 403 | 失敗: `Microsoft.App/containerApps/listSecrets/action` |

`TfPlanLabQueueListKeys` は `Microsoft.ServiceBus/namespaces/queues/authorizationRules/listKeys/action` だけのカスタムロール。対象 RG に限定して割り当てた。Reader のままでは queue 認可規則の metadata GET は成功するが、AzureRM resource の refresh が `ListKeys` を要求して plan が止まった。`ListKeys` を追加するとこの箇所を通過し、Container App の refresh が `ListSecrets` を要求して止まった。どちらも **構成変更の実行ではなく、既存リソースを読む通常の plan** で起きた。

同じ主体で `ListKeys` から得た `Send` 用接続文字列を使い、検証用 queue に `orderId=dummy-001` のメッセージを1件送信した。SDK の `sendMessages` は成功した。これで Azure RBAC 上は直接の Service Bus データ書込み権限を付けていなくても、`ListKeys` が実際の送信能力を渡すことを確認した。接続文字列はプロセス内だけで扱い、標準出力には出していない。

`ListKeys` の応答は、規則の `Send` 権限に対応する SAS キーと接続文字列を含む。`ListSecrets` の応答は Container App に直接保存された secret の平文値を含む。よって、これらを CI の plan 主体に与えると、PR 作者が変更できる Terraform コードから本番メッセージ送信資格情報を取得できる。権限名は `write` ではなく `action` だが、実効的に書込み能力を渡す点が記事の論点になる。

Owner 主体で両 API の応答をプロセス内だけで比較し、Container App の `servicebus-connection` secret が queue 規則の `primaryConnectionString` と一致することも確認した。`demo-api-key` secret も存在した。値そのものは表示・記録していない。

`TfPlanLabContainerListSecrets`（`Microsoft.App/containerApps/listSecrets/action` のみ）も対象 RG に作成・割当済み。ただし割当直後の API は 403 のままで、Azure RBAC の反映待ちか他の条件かは未確定。最終段階の `plan` 成功は確認後に追記する。

同じ操作を再現する場合、`scripts/probe-azure-web-permissions.py` は API の HTTP status のみを表示する。必要な環境変数と実行方法は `examples/azure-web-servicebus/README.md` を参照。Terraform state は機密情報を含むため、公開リポジトリに保存しない。

なお Container Apps 環境には AzureRM の既定 `Consumption` workload profile を巡る構成差があり、途中の plan は `0 to add, 1 to change, 0 to destroy` も表示した。これは `apply` していない。権限エラーの判定とは独立している。

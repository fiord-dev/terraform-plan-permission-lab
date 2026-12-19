# Azure 実機検証: `plan` が必要とする secret 取得権限

検証日: 2026-12-20。対象は専用のリソースグループ `rg-tf-plan-fiordplan261220` 内のみ。AzureRM provider は `5.16.0`。既存 Terraform state の通常の `terraform plan` を実行した。キー、接続文字列、Container App の secret 値、access token は出力していない。

構成は `examples/azure-web-servicebus/infra/main.tf`。Service Bus Basic の `orders` queue に `Send` だけを持つ `web-publisher` 認可規則を作成し、その接続文字列を Container App の secret に保存した。Container App は検証時点では公開の Microsoft サンプルイメージを使用する。リポジトリ内の注文 API のイメージ公開・デプロイは別工程であり、今回の HTTP 疎通はその API 自体の動作検証ではない。

| 検証主体 | 認可規則 GET | `ListKeys` | Container App GET | `ListSecrets` | `terraform plan` |
| --- | ---: | ---: | ---: | ---: | --- |
| サブスクリプション Owner | 200 | 200 | 200 | 200 | 初期 `apply` 成功 |
| 専用サービスプリンシパル: 対象 RG の Reader | 200 | 403 | 200 | 403 | 失敗: `Microsoft.ServiceBus/namespaces/queues/authorizationRules/listKeys/action` |
| 同主体: Reader + 対象 RG の `TfPlanLabQueueListKeys` | 200 | 200 | 200 | 403 | 失敗: `Microsoft.App/containerApps/listSecrets/action` |
| 同主体: Reader + `TfPlanLabQueueListKeys` + `TfPlanLabContainerListSecrets` | 200 | 200 | 200 | 200 | 成功: exit 0、`No changes` |

`TfPlanLabQueueListKeys` は `Microsoft.ServiceBus/namespaces/queues/authorizationRules/listKeys/action` だけのカスタムロール。対象 RG に限定して割り当てた。Reader のままでは queue 認可規則の metadata GET は成功するが、AzureRM resource の refresh が `ListKeys` を要求して plan が止まった。`ListKeys` を追加するとこの箇所を通過し、Container App の refresh が `ListSecrets` を要求して止まった。どちらも **構成変更の実行ではなく、既存リソースを読む通常の plan** で起きた。

同じ主体で `ListKeys` から得た `Send` 用接続文字列を使い、検証用 queue に `orderId=dummy-001` のメッセージを1件送信した。SDK の `sendMessages` は成功した。これで Azure RBAC 上は直接の Service Bus データ書込み権限を付けていなくても、`ListKeys` が実際の送信能力を渡すことを確認した。接続文字列はプロセス内だけで扱い、標準出力には出していない。

`ListKeys` の応答は、規則の `Send` 権限に対応する SAS キーと接続文字列を含む。`ListSecrets` の応答は Container App に直接保存された secret の平文値を含む。よって、これらを CI の plan 主体に与えると、PR 作者が変更できる Terraform コードから本番メッセージ送信資格情報を取得できる。権限名は `write` ではなく `action` だが、実効的に書込み能力を渡す点が記事の論点になる。

Owner 主体と、Reader に2つの限定 action を加えた主体で両 API の応答をプロセス内だけで比較し、Container App の `servicebus-connection` secret が queue 規則の `primaryConnectionString` と一致することも確認した。`demo-api-key` secret も存在した。値そのものは表示・記録していない。

`TfPlanLabContainerListSecrets` は `Microsoft.App/containerApps/listSecrets/action` だけのカスタムロールで、対象 RG に限定して割り当てた。最初の再認証では Azure CLI が権限付与前の access token を再利用して 403 が続いた。新しい認証キャッシュで権限付与後の token を取得すると API は 200 となり、通常の `terraform plan` は差分なしで成功した。比較時には token の発行時刻を確認する必要がある。[Microsoft の Azure RBAC トラブルシューティング](https://learn.microsoft.com/en-us/azure/role-based-access-control/troubleshooting)も権限変更の反映待ちと token 更新に言及している。

同じ操作を再現する場合、`scripts/probe-azure-web-permissions.py` は API の HTTP status のみを表示する。必要な環境変数と実行方法は `examples/azure-web-servicebus/README.md` を参照。Terraform state は機密情報を含むため、公開リポジトリに保存しない。

最初の Container Apps 環境では、AzureRM の既定 `Consumption` workload profile が構成差として表示された。また公開 Microsoft サンプルイメージの待受ポートは80なのに、サンプル API 用の8080へ ingress を設定していた。構成に `Consumption` を明示し、`container_port` 変数を追加して実機を80へ修正した。修正後、検証用 Container App は HTTP 200 を返し、最終 `plan` は `No changes` になった。注文 API のイメージをデプロイする際の既定ポートは8080。

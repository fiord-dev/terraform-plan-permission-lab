# AzureRM の読取実装を対象とした走査

調査日: 2026-12-19。Terraform state は対象外。AzureRM provider の `internal/services` を source commit `0c50f4d4` で取得し、`scripts/audit_azurerm_reads.py` で **Read 宣言1,513件**を走査。`ListKeys` / `ListSecrets` の直接呼出しを **38箇所**（35関数、`ListKeys` 29、`ListSecrets` 9）確認した。対象一覧は `data/azurerm-read-secret-calls.csv`。走査は関数名と直接呼出しの静的抽出であり、全 call graph・実行条件を保証しない。

| resource/data source | 読取実装の挙動 | 記事への位置づけ |
| --- | --- | --- |
| `azurerm_storage_account` | 現行 resource Read は `ListKeys` の 401/403 を許容する経路あり。 | 通常の `plan` にキー取得が必須とは言わない。 |
| `azurerm_container_app_job` | [`Read`](https://github.com/hashicorp/terraform-provider-azurerm/blob/main/internal/services/containerapps/resources/container_app_job/r_read.go) は `ListSecrets` を呼び、エラーを返す経路がある。 | Reader だけで plan が止まる可能性。必要なのは秘密取得 action であり、管理対象の write と同一視しない。 |
| `azurerm_servicebus_topic_authorization_rule` | [Read 実装](https://github.com/hashicorp/terraform-provider-azurerm/tree/main/internal/services/servicebus/resources/servicebus_topic_authorization_rule) は `ListKeys` を呼び、失敗時にエラーを返す。 | キーの取得権限が必要。取得したキーでデータプレーン操作が可能なため実効権限に注意。RBAC 名称上の write 必須とは別。 |
| `azurerm_web_pubsub` | [Read 実装](https://github.com/hashicorp/terraform-provider-azurerm/tree/main/internal/services/signalr/resources/web_pubsub) は `ListKeys` を呼ぶ。 | 上と同様にキー取得権限の検討が必要。 |

Azure の `ListKeys/action` と `ListSecrets/action` は API 名・HTTP 動詞だけでは write 権限と判定できない。返却されるキー・秘密の**実効権限**、対象 resource の構成、provider の例外処理を分けて評価する。現時点で「現行 AzureRM の通常 plan に Azure RBAC の write action が不可避」とは確定していない。

AzAPI provider の [`azapi_resource_action` data source](https://github.com/Azure/terraform-provider-azapi/blob/main/internal/services/azapi_resource_action_data_source.go) は method の既定が POST で、plan 時に Action を呼べる。これは「plan に write が必要」という反例ではなく、PR の Terraform コードが plan 中に任意の許可済み API を呼べる危険を示す別のデモ候補。

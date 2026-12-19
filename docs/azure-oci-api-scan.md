# Azure / OCI: state を除く `plan` 権限調査

調査日: 2026-12-19。対象は管理対象リソース、provider 初期化、Azure / OCI の管理 API。Terraform backend の state とロックは対象外。ここでいう「必要」は構成、provider バージョン、認証方式に依存する。

## 確認できた重要例

| 操作 | `plan` との関係 | 要求される権限と影響 | 低権限化 |
| --- | --- | --- | --- |
| AzureRM `azurerm_storage_account` data source の読取 | データソースを使う構成では plan 中に評価する。provider はプロパティに `primary_access_key` 等を含み、`listKeys` を呼ぶ場合がある。[data source](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/data-sources/storage_account)、[実際の 403 報告 (v3.46)](https://github.com/hashicorp/terraform-provider-azurerm/issues/20902) | `Microsoft.Storage/storageAccounts/listKeys/action`。これは RBAC の `write` アクションではないが、キーを得るとアカウントのデータへ読み書き可能。[Microsoft の組み込みロール説明](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/storage#reader-and-data-access)。特に「Reader and Data Access」は名前に反し、データの書き込みにも使えるキーを得る。 | 必要属性が通常のメタデータのみなら、キー取得を伴わない `azapi` の GET 等へ分けることを検討。現行 provider での呼び出しはバージョン固定で実測する。キーを取得するなら PR には渡さず、参照する storage account を隔離。 |
| AzureRM の Storage Blob / Queue リソース | provider の `storage_use_azuread` は既定で false で、Shared Key を使うためキー取得を伴う可能性。[provider 設定](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs) | 同上。plan の refresh 対象に既存リソースがある場合にも注意。 | 対応するサービスは `storage_use_azuread = true` とデータプレーンの限定ロールでアクセス。Azure Files は provider 文書上 Entra 認証非対応で Shared Key が続く。 |
| AzureRM 4.x の Resource Provider 登録 | 4.x は plan/apply 前に登録を試みる。[4.x provider 文書](https://registry.terraform.io/providers/hashicorp/azurerm/4.24.0/docs) | `/register/action` は subscription を変更する権限。[Microsoft](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/resource-providers-and-types)。未登録の API を使う場合に実際の変更を伴う。 | 管理者が事前登録し `resource_provider_registrations = "none"`。**5.x の既定値は `none` に変更された**ため、旧レポートを一般化しない。[5.12 provider 文書](https://registry.terraform.io/providers/hashicorp/azurerm/5.12.0/docs) |
| OCI Resource Manager の PLAN job | OCI 管理サービス経由で plan job を作る場合、`CreateJob` を呼ぶ。[Plan job](https://docs.oracle.com/en-us/iaas/Content/ResourceManager/Tasks/create-job-plan.htm) | `ORM_JOB_MANAGE` と `ORM_STACK_USE` が必要。`manage orm-jobs` は job 更新・取消権限も持つ。ただし本番インフラ資源の `manage` を意味しない。[OCI 権限表](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/resourcemanagerpolicyreference.htm) | `target.job.operation = 'PLAN'` と `target.stack.id` の条件でジョブ種類・stack を制限する。同じ権限表に条件変数が記載される。Terraform CLI を自前 runner で実行する場合はこの権限は不要。 |

## 判定の注意

- Azure `listKeys/action` は名称上 `write` ではないが、取得したキーはデータ書き込み能力を与える。API メソッドが POST であり Azure ReadOnly lock 下で禁止されることも Microsoft が説明する。[Storage 認可文書](https://learn.microsoft.com/en-us/azure/storage/blobs/authorize-data-operations-portal)。そのため「write という名前の権限だけ調べる」方法では見落とす。
- `azurerm_storage_account` data source の現行 5.x が常に `listKeys` を必須とするとは断定しない。公式 schema と過去の 403 報告から実際の構成に依存するリスクを確認できるが、現行の挙動は provider バージョンを固定した実環境テストで確認する必要がある。
- OCI の一般的な `List*` / `Get*` API は `inspect` / `read` に属するよう設計される。[OCI permission 概要](https://docs.oracle.com/en-us/iaas/Content/Identity/policies/permissions.htm)。Resource Manager job の `manage` 要件は「plan 実行を依頼する API」の権限であり、管理対象サービスの GET 権限ではない。

## 記事に使う表現

「plan は常に read だけ」とは言えない。AzureRM の設定や Azure Storage リソースの読取では、キー取得権限が必要になり、得たキーが本番データの書き込みを許す場合がある。OCI 管理サービスを使う plan job の作成にも `manage orm-jobs` が必要。PR job の権限設計は操作名だけでなく、取得できる資格情報とその実効権限まで見る必要がある。

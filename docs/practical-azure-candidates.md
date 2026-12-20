# Azure / GCP / OCI: 記事で使える過大権限例の再評価

調査日: 2026-12-19。基準は「PR の `terraform plan` が本番対象の実効 write 権限なしでは成立せず、運用者がその権限を渡したくなるか」。state backend の権限を除外。

| 候補 | 現行挙動・回避策 | 記事の中心例か |
| --- | --- | --- |
| AzureRM `azurerm_storage_account` の `listKeys` | 現行 provider の [`resourceStorageAccountRead`](https://raw.githubusercontent.com/hashicorp/terraform-provider-azurerm/main/internal/services/storage/storage_account_resource.go) は `ListKeys` を呼ぶが、403/401 を許容して処理を続ける（2161–2168行）。[古い plan 403 報告](https://github.com/hashicorp/terraform-provider-azurerm/issues/20902)は 3.46.0 の data source で、現在は closed。アクセスキーを *実際に参照する* 構成なら強権限が要るが、それは機密値の取得が要件になっている。 | **見送り。** 通常の Storage Account refresh にキー取得権限が不可避とは言えない。旧版の障害を現行の一般則にしない。 |
| AzureRM Blob / Queue の Shared Key | [provider 文書](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)は既定で Shared Key を使い、`storage_use_azuread = true` で Azure AD 認証へ切替可能とする。Azure Files は例外。 | **条件付き。** Blob/Queue には公式の低権限化経路がある。Files を管理する具体的なモジュールで plan refresh が `listKeys` を必須とするか実測が必要。 |
| AzureRM 4.x の Resource Provider 登録 | 事前登録と `resource_provider_registrations = "none"` で回避でき、5.x の既定値も `none`。[provider 文書](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs) | **見送り。** 初期設定の問題であり、読取に対象資源の write が本質的に必要な例ではない。 |
| GCP の IAM policy / API 有効化 | `getIamPolicy` と `setIamPolicy` は権限分離。API 有効化は事前準備として分離可能。[Google の IAM 権限索引](https://docs.cloud.google.com/iam/docs/roles-permissions)、[provider FAQ](https://registry.terraform.io/providers/hashicorp/google/latest/docs/guides/common_issues) | **見送り。** 調査範囲では、read plan のために本番 write が必要な例なし。 |
| OCI Resource Manager PLAN job | `CreateJob` は job 作成権限を要するが、Terraform CLI の対象資源 refresh ではない。条件式で PLAN に限定可能。[OCI 権限表](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/resourcemanagerpolicyreference.htm) | **見送り。** 管理対象リソースの write 権限とは別。 |

## 結論

今回確認した Azure / GCP / OCI の候補には、記事の主張を覆すほどの「本番対象の write がないと通常の plan が成立しない」確定例はない。Azure `listKeys` は取得したキーの実効権限が強く重要だが、現行 AzureRM の Storage Account refresh は 403 を許容する。Blob / Queue では Azure AD 認証も選べる。記事では「plan に write が必要な例」として断定せず、資格情報を取得する data source / 属性を PR で使う危険の別論点として扱う。

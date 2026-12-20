# `plan` に本番 write が必要になる実務例の追加調査

調査日: 2026-12-19。Terraform state 保存先は除外。`plan` が実際に失敗するか、対象環境の変更権限を要求するかを優先して評価。

| 候補 | 観測された影響 | 判定 |
| --- | --- | --- |
| AzureRM `azurerm_pim_active_role_assignment` / `azurerm_pim_eligible_role_assignment` | [provider issue #25898](https://github.com/hashicorp/terraform-provider-azurerm/issues/25898)の投稿者は AzureRM 3.99 で `terraform import` が読取専用 SP では失敗し、`Microsoft.Authorization/roleAssignments/write` を付けると成功と報告。ただし投稿者自身は `plan` は動くと明記。**別の2人は、既存 PIM assignment が state にあると read-only SP の `plan` 自体が失敗すると報告**（[コメント1](https://github.com/hashicorp/terraform-provider-azurerm/issues/25898#issuecomment-2189104172)、[コメント2](https://github.com/hashicorp/terraform-provider-azurerm/issues/25898#issuecomment-2611442612)）。Azure の [roleAssignments/write](https://learn.microsoft.com/en-us/azure/role-based-access-control/conditions-authorization-actions-attributes) は role assignment 作成・変更を許す。 | **強い要検証候補。** 実際の CI ワークフロー停止が報告されたが、コメントに API trace と必要権限の厳密な比較がなく、現行 AzureRM 5.x でも再現するか不明。記事で確定例として断言する前に、3.99 と現行版で `plan` を実測する。 |
| AzureRM Storage `listKeys` | 旧版 data source で plan 403 の[報告](https://github.com/hashicorp/terraform-provider-azurerm/issues/20902)があるが、現行 resource Read は権限不足を許容する。 | 現行一般例にはしない。 |
| AWS/GCP の標準的な provider refresh | [HashiCorp の安全対策](https://www.hashicorp.com/en/blog/terraform-security-5-foundational-practices)は plan に read-only、apply に read/write の分離を推奨。[AWS Prescriptive Guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/terraform-aws-provider-best-practices/security.html)も分離を案内。 | 強い反例は未確認。今回の調査は全 API・全 resource の不存在証明ではない。 |

## 記事の主張に直接使える一次資料

[HashiCorp の HCP Terraform security model](https://docs.hashicorp.com/terraform/cloud-docs/architectural-details/security-model)は、plan と apply が任意のコードを実行でき、workspace の変数・state に同じ security context でアクセスするため、HCP Terraform の **plan 権限はセキュリティ上 write 権限と同等**と明記する。これはクラウド API の本番 write が `plan` に必要という話ではない。むしろ、PR 由来コードを実行する plan 環境にどの資格情報を置くかが記事の主要な論点であることを裏付ける。

## 結論

Azure PIM の issue は「通常の read-only plan が失敗して CI 運用を妨げる」点で従来候補より強い。ただし再現環境や現行 provider での確認がないため**未確定**。記事で確実に述べられるのは、一般的な plan/apply 分離を推奨する一次資料と、plan 実行環境に資格情報を置くこと自体の危険。実例の有無を断言するには、少なくとも対象 provider のバージョンを固定した API 実測が必要。

# `terraform plan` の読取経路と過大権限: 追加調査

調査日: 2026-12-19。対象は Terraform 本体と主要 provider の読取経路。state backend の権限は除外。区別するのは (a) plan の既存資源 refresh、(b) import、(c) apply、(d) data source が返す秘密である。

| 候補 | 証拠・範囲 | 判定 |
| --- | --- | --- |
| AzureRM PIM `azurerm_pim_active_role_assignment` / `eligible` | [provider issue #25898](https://github.com/hashicorp/terraform-provider-azurerm/issues/25898) の起票者は AzureRM 3.99 で **read-only SP の plan は成功、import は失敗**と記載。その後の2人のコメントは、既に state に資源がある構成では **Reader の plan が失敗**すると報告。エラーは Role Management Policy の GET に対する `InsufficientPermissions`。 | **未確定の有力候補。** 異なる再現条件の報告があり、plan 失敗と正確に必要な Azure 権限をまだ結びつけられない。`roleAssignments/write` が本当に plan に必要とは断定しない。現在の 5.x でも再現するか不明。実環境で provider version と API 監査ログを固定して確認する価値がある。 |
| AzureRM `azurerm_container_app_job` | [実運用の移行 issue](https://github.com/learntocloud/learn-to-cloud-app/issues/743) は、秘密を定義しない job の refresh でも `Microsoft.App/jobs/listSecrets/action` が呼ばれ、Reader の plan が失敗すると報告。 | **秘密取得権限の強制に関する有力候補**だが、対象資源を変更できる write 権限ではない。PR job の秘密漏洩リスクには直結。provider version、Azure の返却内容、代替設定を実測すべき。 |
| AzureRM Storage Account の `listKeys` | 過去の [data source 403 issue](https://github.com/hashicorp/terraform-provider-azurerm/issues/20902) は v3.46、現在 closed。現行 [resource Read 実装](https://github.com/hashicorp/terraform-provider-azurerm/blob/main/internal/services/storage/storage_account_resource.go) は 403/401 を許容する。 | 旧事象を一般化しない。キー属性を実際に使う構成は別。 |
| AWS Cloud Control `RoleArn` | [AWS 認可表](https://docs.aws.amazon.com/service-authorization/latest/reference/list_cloudcontrol.html)では `GetResource` / `ListResources` に RoleArn を付けると `iam:PassRole` が追加。 | `RoleArn` は任意。読取用 role に限定可能。対象資源の write 必須とは言えない。 |

HashiCorp の Terraform エンジニアは、通常の [plan は副作用を持つべきではない](https://discuss.hashicorp.com/t/terraform-plan-permissions/69064)と説明している一方、provider の認証確認などで見かけ上の高権限が必要に見える場合があるとも述べる。`plan` で本番 write が不可避だと主張するには、provider のバージョン、実際に発生した API、要求された Azure/AWS/GCP/OCI permission、および低権限の代替策がないことを同一構成で確認する必要がある。

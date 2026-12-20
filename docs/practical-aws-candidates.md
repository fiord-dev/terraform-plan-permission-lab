# AWS / GCP: 記事の中心例になるか

調査日: 2026-12-19。判定基準は「通常の PR `terraform plan` を成立させるため、対象環境への実質的な変更権限を渡す必要があり、簡単な分離・事前設定では避けにくい」こと。Terraform state の権限は除外。

| 候補 | 実際の要件 | 記事への採否 |
| --- | --- | --- |
| AWS Cloud Control の `GetResource` / `ListResources` に `RoleArn` を指定 | [認可表](https://docs.aws.amazon.com/service-authorization/latest/reference/list_cloudcontrol.html)では `iam:PassRole` が追加で必要。Terraform の [`aws_cloudcontrolapi_resource` data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/cloudcontrolapi_resource)の `role_arn` は optional。 | **中心例から除外。** `PassRole` は強いが、読み取り用 role のみを渡す構成にできるうえ、`RoleArn` 自体を省ける場合がある。対象リソースへの変更権限が不可避とは言えない。 |
| AWS KMS `Decrypt` | [AWS IAM の分類](https://docs.aws.amazon.com/service-authorization/latest/reference/list_kms.html)では Write。ただし操作は暗号文を復号し、鍵設定や管理対象リソースを変更しない。 | **除外。** 機密漏洩の重要なリスクだが、「plan に本番への書き込み権限が必要」の例ではない。 |
| AWS Secrets Manager `GetSecretValue`、GCP Secret Manager の secret access | 権限名は read 側でも秘密値を取得できる。 | **除外。** 読み取り権限自体の強さを説明する別の論点。 |
| AWS の標準的な provider refresh | AWS の [Terraform 運用ガイド](https://docs.aws.amazon.com/prescriptive-guidance/latest/terraform-aws-provider-best-practices/security.html)は `plan` 用 read-only role と `apply` 用変更可能 role の分離を推奨。 | **反証材料。** 少なくとも一般的な AWS 構成では分離が実用的。 |

この調査で、AWS / GCP から記事の結論を「PR plan に本番 write が必要な場合も普通にある」へ変えるほどの実例は確認できなかった。全 provider・全サービスの不存在を証明したわけではない。Cloud Control の `PassRole` は条件付きの注意点として残すにとどめ、主張の中心には使わない。

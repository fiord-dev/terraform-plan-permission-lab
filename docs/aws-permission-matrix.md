# AWS: `plan` の読み取りと強い IAM 権限の対応表

調査日: 2026-12-19。Terraform state backend は除外。AWS の [Service Authorization Reference](https://docs.aws.amazon.com/service-authorization/latest/reference/) の **API operation → IAM action → access level** 表を起点にした範囲限定の横断調査。対象は Terraform で頻出する EC2、S3、IAM、Lambda、RDS、Secrets Manager、KMS、Cloud Control API の **8 サービス**。全 AWS サービス・全 Terraform resource を走査した結果ではない。各サービスの `Get*`、`List*`、`Describe*` と、それらに付随する追加 IAM action を確認した。

| API / Terraform 構成 | API が要求する権限 | 判定 |
| --- | --- | --- |
| Cloud Control [`GetResource` / `ListResources`](https://docs.aws.amazon.com/service-authorization/latest/reference/list_cloudcontrol.html) に `RoleArn` を渡す。[`aws_cloudcontrolapi_resource` data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/cloudcontrolapi_resource) は `role_arn` を指定可能。 | `cloudformation:GetResource` / `ListResources` は Read、追加の `iam:PassRole` は Write。 | **条件付きで想定以上の権限。** `RoleArn` を使わなければ追加権限を避けられる場合がある。PassRole は対象リソースの直接変更権限と同じではない。 |
| KMS [`Decrypt`](https://docs.aws.amazon.com/service-authorization/latest/reference/list_kms.html) を [`aws_kms_secrets` data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/kms_secrets) が利用。 | `kms:Decrypt` は AWS の表で Write に分類。 | **権限分類上の Write。** 実際の操作は暗号文から平文を得るもので、鍵設定の変更ではない。機密を取得できる点が PR job の重要リスク。 |
| Secrets Manager の [`GetSecretValue` / `BatchGetSecretValue`](https://docs.aws.amazon.com/service-authorization/latest/reference/list_secretsmanager.html)。 | Read 分類。ただし秘密値を得られる。 | 権限名は Read でも実効権限は強い。plan の構成で秘密値を参照しないなら付与しない。 |
| [EC2](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ec2.html)、[S3](https://docs.aws.amazon.com/service-authorization/latest/reference/list_s3.html)、[IAM](https://docs.aws.amazon.com/service-authorization/latest/reference/list_iam.html)、[Lambda](https://docs.aws.amazon.com/service-authorization/latest/reference/list_lambda.html)、[RDS](https://docs.aws.amazon.com/service-authorization/latest/reference/list_rds.html) の通常の `Get*` / `Describe*` / `List*`。 | 調べた通常の照会操作は Read / List に分類。 | 対象リソースの変更権限を plan に必須とする例は、この調査範囲では確認できなかった。全 API に一般化しない。 |

### 調査の限界と次の検証

AWS の IAM access level は操作のリスクや副作用を完全には表さない。KMS の `Decrypt` は Write 分類だが設定変更ではなく、Secrets Manager の `GetSecretValue` は Read 分類でも秘密を取得できる。記事では「Write 分類」と「実際に変更できる能力」を分けるべき。

個別 Terraform 構成で必要権限を確定するには provider バージョンを固定し、CloudTrail で `plan` の API 呼び出しを採取して、この表の IAM action と照合する。静的資料からは、すべての provider resource がどの API を呼ぶかまで網羅できない。

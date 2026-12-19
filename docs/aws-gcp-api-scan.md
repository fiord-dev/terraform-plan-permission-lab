# AWS / GCP: 対象リソースの読み取りに write が必要か

調査日: 2026-12-19。Terraform state backend の権限は対象外。ここでは API の *HTTP メソッド名*、IAM の *権限名*、IAM の *アクセスレベル*、Terraform が `plan` で実際に呼ぶかを分ける。

## 結果

AWS と GCP の主要なリソース照会 API と Terraform provider の案内で、**管理対象リソースの照会だけを目的とする `plan` に、そのリソースの変更権限が不可避**という例は確認できなかった。全 API の完全走査や全 provider バージョンでの実行検証はしていないため、「存在しない」とは断定できない。

| 対象 | 確認できたこと | 記事への意味 |
| --- | --- | --- |
| AWS IAM | IAM のアクセスレベルは `List`、`Read`、`Write`、`Permissions management` 等に分類され、`Read` は内容や属性の取得、`Write` は作成・削除・変更を表す。[AWS IAM の定義](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_understand-policy-summary-access-level-summaries.html) | API 名が `Get` や `Describe` というだけで判断せず、サービス別の [Service Authorization Reference](https://docs.aws.amazon.com/service-authorization/latest/reference/) で必要な IAM action と access level を確認する。 |
| AWS Cloud Control API | 汎用 `GetResource` / `ListResources` 自体は `Read`。ただし、リクエストに **`RoleArn` を指定した場合**、サービス認可表は追加の `iam:PassRole` を `Write` として列挙する。[Cloud Control の権限表](https://docs.aws.amazon.com/service-authorization/latest/reference/list_cloudcontrol.html)、[GetResource API の RoleArn](https://docs.aws.amazon.com/cloudcontrolapi/latest/APIReference/API_GetResource.html)。Terraform の [`aws_cloudcontrolapi_resource` data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/cloudcontrolapi_resource) と [AWSCC provider](https://github.com/hashicorp/terraform-provider-awscc) は `role_arn` をサポートする。 | **条件付きの実例**。`plan` で照会 API に write 分類の権限が付随し得る。ただし `RoleArn` は任意であり、指定しない構成では回避できる可能性がある。`PassRole` は任意の対象リソース変更権限と同義ではないが、強い権限なので厳密に絞る。 |
| AWS Account Management | `GetRegionOptStatus` は `Read`、`ListRegions` は `List`、`EnableRegion` / `DisableRegion` は `Write`。[権限表](https://docs.aws.amazon.com/service-authorization/latest/reference/list_account.html) | 管理系 API でも照会だけなら write は不要な例。 |
| AWS Terraform 運用 | AWS 自身の Terraform best practices は、HCP Terraform で plan に read-only role、apply に変更可能な role を設定できると説明する。[AWS Prescriptive Guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/terraform-aws-provider-best-practices/security.html) | 少なくとも AWS の標準的な運用に、plan/apply 分離の公式な根拠がある。 |
| GCP IAM policy | IAM policy を見るための `*.getIamPolicy` は Security Reviewer ロールに含まれる。変更には `*.setIamPolicy` が必要。[Security Reviewer の案内](https://docs.cloud.google.com/iam/docs/viewing-grantable-roles)、[アクセス管理の権限表](https://docs.cloud.google.com/iam/docs/granting-changing-revoking-access) | IAM 設定の照会にも管理者 role が必須、という想定は正しくない。 |
| GCP provider 前提条件 | 必要な Google API が無効なら provider の呼び出しは 403 となる。API 有効化は別の `google_project_service` resource で扱える。[Google provider FAQ](https://registry.terraform.io/providers/hashicorp/google/latest/docs/guides/common_issues) | 事前に API を有効化する運用が必要。これ自体は「照会 API に write が必要」な例ではない。 |

## 調査上の注意

* GCP の OAuth scope `cloud-platform` は広い文字列だが、IAM の書き込み権限そのものではない。scope と IAM permission を混同しない。
* AWS で action 名が `Get*` でも、照会に応じた情報が機密である場合がある。機密閲覧と変更権限の分離は別問題。
* `terraform plan` は provider/resource/data source とバージョンによって呼ぶ API が変わる。具体的なモジュールを評価する際は `TF_LOG` や監査ログで呼び出しを列挙し、各 action の必要権限を上記の公式一覧で照合する。

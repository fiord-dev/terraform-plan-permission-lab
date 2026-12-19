# AWS 権限表と provider 読取の横断照合

調査日: 2026-12-19。Terraform state の権限は対象外。AWS の[機械可読 Service Reference](https://servicereference.us-east-1.amazonaws.com/v1/service-list.json)から **477サービス**を取得し、取得失敗は0。操作名が `Get` / `List` / `Describe` 等の **8,778操作**を抽出し、認可 action に Write 分類が含まれる **75候補**を `data/aws-service-reference-scan.json` に記録した。再現スクリプトは `scripts/audit_aws_service_reference.py`。

Terraform AWS provider `v6.75.0` の `internal/service` **9,226 Go ファイル**を機械照合し、75候補のうち同名 API 呼び出しが source にあるものを `data/aws-provider-v6.75.0-crossref.json` に記録。6操作が直接一致した。Cloud Control API の `GetResource` も別の service 分類の source で確認した。

| 操作 | Write 分類の追加 action | Terraform provider との関係 | 判断 |
| --- | --- | --- | --- |
| Glue `GetJob` | `iam:PassRole` | `aws_glue_job` の Read が `GetJob` を呼ぶ。[AWS 認可表](https://docs.aws.amazon.com/service-authorization/latest/reference/list_glue.html) | **実 API 比較が必要。** 権限表に併記されるが、GET 時に必ず PassRole が評価されるかは未証明。 |
| Cloud Control `GetResource` | `iam:PassRole` | `role_arn` を渡せる data source 等。 | `role_arn` は任意で、読み取り用 role に限定できる。一般例にはしない。 |
| DynamoDB `DescribeTable` | `dynamodb:ReplicateSettings` | provider に同名 API 呼び出しあり。 | 権限表上の依存が条件付きか要実測。 |
| Redshift `GetClusterCredentials` | `CreateClusterUser` / `JoinGroup` 等 | provider に同名 API 呼び出しあり。 | secret/一時資格情報を発行する操作で、通常の設定 refresh とは区別。 |

**75候補は write 必須の件数ではない。** AWS Service Reference の AuthorizedActions は追加 action や条件付き依存を含む。各候補で、対象 resource の属性、呼出し引数、read-only role と追加権限 role の実 API 結果を照合するまで記事の確定例としない。8,778は名称による抽出であり、全 API 操作の意味分類ではない。provider の helper 経由呼出しも静的同名照合では見落とす。

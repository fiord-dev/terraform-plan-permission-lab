# GCP・Azure・OCI 権限表の横断確認

調査日: 2026-12-19。Terraform state 保存先の権限は対象外。**各クラウドの全サービス・全 API を走査したものではない**。公式の権限分類を母集団とし、前回候補に挙がった操作を個別の権限表で確認した。今回の照合は下表の **3 クラウド、5 操作群**。全 API 件数を表す数字ではない。

| クラウド・操作群 | 公式権限表での読取 / 強い権限 | `plan` との接続 | 判定 |
| --- | --- | --- | --- |
| GCP: IAM policy の取得 | `getIamPolicy` は読み取り権限。変更は `setIamPolicy`。[IAM 権限索引](https://docs.cloud.google.com/iam/docs/roles-permissions) | provider が IAM policy を refresh する構成 | 対象の変更権限は不要。過大権限例から除外。 |
| GCP: API の有効化 | サービス有効化は変更操作。必要 API が無効なら provider の読取は失敗し得る。[provider FAQ](https://registry.terraform.io/providers/hashicorp/google/latest/docs/guides/common_issues) | 事前準備または `google_project_service` の変更を含む構成 | 読取 API の過大権限ではない。事前有効化で分離可能。 |
| Azure: Storage Account `read` | Reader は metadata を閲覧できるが key は取得できない。[Storage 認可](https://learn.microsoft.com/en-us/azure/storage/common/authorization-resource-provider) | Storage Account の通常 metadata を読む構成 | 過大権限ではない。 |
| Azure: Storage Account `listKeys/action` | Reader and Data Access は key 取得を許し、得た key でデータの読み書きが可能。[組み込みロール表](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/storage#reader-and-data-access) | AzureRM data source / resource が key を求める構成。現行 provider の全バージョンでの必須性は未検証 | **実効権限が強い候補**。権限名は `write` ではない。key 不要の GET や Entra ID 認証を選べるか構成ごとに確認。 |
| OCI: `Get*` / `List*` と Resource Manager `CreateJob` | 一般の読取は `inspect` / `read`。PLAN job 作成は `ORM_JOB_MANAGE` と `ORM_STACK_USE`。[権限体系](https://docs.oracle.com/en-us/iaas/Content/Identity/policies/permissions.htm)、[Resource Manager 表](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/resourcemanagerpolicyreference.htm) | OCI Resource Manager で PLAN job を発行するときだけ。CLI で Terraform provider を動かす場合は別 | job の管理権限であり、対象資源の write が読取に必要な例ではない。条件式で PLAN のみに絞れる。 |

## 網羅性の限界と追加照合方法

各クラウドにはサービスごとの大きな権限表があり、単一の表に「Terraform provider が plan で呼ぶ全 API」との対応は載っていない。したがって公式権限表だけから全ケースの網羅数を算定できない。実際に網羅性を上げるには、使用する provider と version、Terraform module を固定し、plan 実行時の監査ログから API 呼び出しを列挙して権限表と機械的に照合する必要がある。この表は候補を絞った調査結果であり、クラウド全体に過大権限がないという証明ではない。

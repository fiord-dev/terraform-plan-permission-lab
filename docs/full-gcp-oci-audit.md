# GCP / OCI provider 読取経路の静的走査

調査日: 2026-12-19。Terraform state は対象外。GitHub の公開 source を GCP provider `v8.12.0`、OCI provider `v10.0.0` に固定して取得した。再現用の走査コードは `scripts/audit_go_read_calls.py`。出力は `data/google-read-call-scan.json` と `data/oci-read-call-scan.json`。この走査は **直接の関数呼び出し**を拾うもので、helper を通した API、認可要件、実行時の条件を自動で確定しない。

| provider | 走査した Go ファイル | 読取名の関数 | 直接の write 形メソッド呼び出し | 評価 |
| --- | ---: | ---: | ---: | --- |
| Google `v8.12.0` | 2,516 | 1,327 | 1,216。大半は `ReplaceVars` 等の文字列処理。API 変更操作らしい直接呼び出しは確認できず。 | ただし `SendRequest` に HTTP メソッドを渡す生成コードが多く、別途 Read 関数を調べると **POST 20件**。POST は読み取り用途でも使われるため権限表との照合が必要。 |
| OCI `v10.0.0` | 3,943 | 3,332 | 7。列挙値変換などを除くと `CreateKubeconfig` と、暗号化 resource の Get から Create を呼ぶ経路。 | [`CreateKubeconfig`](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/contengpolicyreference.htm) は OCI の `use clusters` / `CLUSTER_USE` に属し、cluster 管理権限とは異なる。 |

Google の POST 20件には、Compute の `listInstances` 系、Site Verification token 取得、IAM testable permissions 等が含まれる。例として [`resourceApigeeSyncAuthorizationRead`](https://github.com/hashicorp/terraform-provider-google/blob/v8.12.0/google/services/apigee/resource_apigee_sync_authorization.go) は `:getSyncAuthorization` へ POST する。HTTP POST という形だけから管理対象の write 権限を結論できない。

OCI の [`kms_encrypted_data` resource](https://github.com/oracle/terraform-provider-oci/blob/v10.0.0/internal/service/kms/kms_encrypted_data_resource.go) は Get 時、ciphertext が state にない場合に Encrypt を呼ぶ。ただしこれは暗号化操作であり、対象インフラ設定の変更とは別。[`oci_containerengine_cluster_kube_config` data source](https://github.com/oracle/terraform-provider-oci/blob/v10.0.0/internal/service/containerengine/containerengine_cluster_kube_config_data_source.go) は `CreateKubeconfig` を呼ぶが、必要な `CLUSTER_USE` は cluster 設定の作成・更新・削除権限ではない。

**未完了の照合:** Google の POST 20件全ての必要 IAM permission、Google/OCI の helper 経由の全 API、全 API の公式権限表との一対一照合。静的走査の結果から「read 超えの権限が存在しない」とは言えない。

# PR の `terraform plan` に write 権限が必要となる実例

調査日: 2026-12-19。Terraform state 保存先は対象外。記事に使う判定基準は、(1) 通常の plan の resource refresh / data source 読取が対象 API を呼ぶ、(2) read 代替がなく write 権限が必要、(3) その権限が対象の変更にも使える、の3点。API 文書、provider v6.13.0 の source、実行結果を分けて記録する。

## 記事に採用できる主例: GitHub Codespaces repository secrets

| Terraform 対象 | plan 時の API | API に必要な権限 | 同じ権限で可能な変更 |
| --- | --- | --- | --- |
| `github_codespaces_secret` resource の refresh | `GET /repos/{owner}/{repo}/codespaces/secrets/{name}` | Repository `Codespaces secrets: write` **のみ** | 同じ secret の PUT / DELETE |
| `data.github_codespaces_secrets` | `GET /repos/{owner}/{repo}/codespaces/secrets` | 同上 | 同上 |
| `data.github_codespaces_public_key` | `GET /repos/{owner}/{repo}/codespaces/secrets/public-key` | 同上 | 同上 |

API の権限と PUT/DELETE は [GitHub 公式 API 文書](https://docs.github.com/en/rest/codespaces/repository-secrets)。provider の直接呼出しは `docs/full-github-audit.md` に source 行と共に記録。GitHub provider v6.13.0 の登録済み resource/data source **163型**の Read 入口を列挙し、GET/write 候補29 endpointと照合して発見した。**これは Codespaces repository secrets を使う構成に限定した実例であり、GitHub の通常の secret や organization ruleset 全般には一般化しない。**

検証用 repository `fiord-dev/terraform-plan-permission-lab` にダミーの Codespaces secret `TF_PLAN_TEST_CANARY` を作成。2026-12-20 に同じ repository へ限定した read 専用 fine-grained PAT と既存の `gh` token で実 API を比較した。**3つの GET は read 側がすべて HTTP 403、write 側がすべて HTTP 200**。read 側の `X-Accepted-GitHub-Permissions` はいずれも `codespaces_secrets=write`。`verification/codespaces/main.tf` の同一 `terraform plan` は read 側 exit 1（403）、write 側 exit 0（secret 名一覧の取得成功）。これは `data.github_codespaces_secrets` の実測であり、`github_codespaces_secret` resource refresh と `data.github_codespaces_public_key` の Terraform 実行は provider source と GET API の対応を根拠にする。

## 本番データの書込みに直結し得る候補: Azure Service Bus

AzureRM provider の `azurerm_servicebus_topic_authorization_rule`、queue / namespace 版の `Read` は、plan refresh 中に `ListKeys` を呼び、失敗をエラーとして返す。Azure Reader には別 action の `listkeys/action` がなく、これを与えると規則の SAS キー・接続文字列を取得できる。規則に `Send` または `Manage` があり SAS 認証が有効なら、そのキーは本番メッセージ送信等に使用可能。**これは RBAC 名称上の write 必須ではなく、plan に必要な action が実効的な書込み資格情報を渡す例。** queue 規則では Reader の ListKeys 403 と plan 失敗、追加権限後の ListKeys 200、取得した接続文字列によるダミー送信成功を Azure 実機で確認した。provider source、成立条件は `docs/azure-servicebus-candidate.md`、実測は `docs/azure-live-verification.md`。

Web サービス側にも同じ構造がある。AzureRM v5.16.0 の `azurerm_container_app` の `Read` は `ListSecrets` を無条件に呼び、失敗をエラーにする。Microsoft はこの action がアプリの secret 値を平文で返すと説明する。Service Bus SAS 接続文字列をアプリ secret に直接保存する構成なら、PR の plan に必要となる権限で送信用資格情報を取得できる。実機では Reader の ListSecrets 403、ListKeys 追加後の plan が ListSecrets 403 で失敗すること、両 action 追加後の通常の plan が差分なしで成功すること、限定権限の主体自身が得た secret 値が送信用接続文字列と一致することを確認した。サンプルは `examples/azure-web-servicebus/`、費用試算は `docs/azure-web-servicebus-cost.md`、実測は `docs/azure-live-verification.md`。

## その他の候補と調査範囲

| 領域 | 確認した範囲 | 結果 |
| --- | --- | --- |
| GitHub | GitHub App REST 権限表の GET/write **29 endpoint**、GitHub provider v6.13.0 の Read 入口 **163型**（直接 client call は137型） | Codespaces repo secrets が強い例。organization ruleset の通常 GET には `Rulesets: read` 代替あり。残り26型の helper/GraphQL 展開は未完了。`docs/full-github-audit.md` |
| AWS | 公式 Service Reference **477サービス・read 系8,778操作**を走査し、write 併記75候補。AWS provider v6.75.0 の9,226 Go ファイルと照合 | 6操作が source と直接一致。Glue `GetJob` の `iam:PassRole` 等は条件付き依存の可能性があり、実 API 比較なしに write 必須と断定しない。`docs/full-aws-audit.md` |
| Azure | AzureRM provider の Read 宣言 **1,513件**から `ListKeys` / `ListSecrets` 直接呼出し38件 | Container App Job、Service Bus 等の plan に秘密取得 action が必要な候補。取得キーの実効権限は強いが、RBAC 名称上の write 必須とは区別。`docs/full-azure-audit.md` |
| GCP / OCI | Google provider v8.12.0 の読取名関数1,327件、OCI provider v10.0.0 の Get/Read名関数3,332件を静的走査 | GCP の読取関数内 POST は20件。OCI `CreateKubeconfig` data source は `CLUSTER_USE`。helper 経由の全 API 権限照合は未完了。`docs/full-gcp-oci-audit.md` |

旧候補の GitHub `bypass_actors`、`github_repository` merge 設定の誤差分、AzureRM PIM の相反する報告は、この記事の主例には採用しない。これらは `plan` に write が不可避という証拠として不十分。HashiCorp は [HCP Terraform のセキュリティモデル](https://docs.hashicorp.com/terraform/cloud-docs/architectural-details/security-model)で、plan も任意コードを実行し workspace 変数や state にアクセスするため、plan 権限はセキュリティ上 write と同等と説明している。これは本番 API の write 必須という意味ではなく、PR plan job に強い資格情報を置く危険の一次資料となる。

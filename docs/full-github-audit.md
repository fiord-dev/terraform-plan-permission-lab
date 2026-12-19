# GitHub provider v6.13.0 の読取権限監査

調査日: 2026-12-19。Terraform provider は [integrations/terraform-provider-github v6.13.0](https://github.com/integrations/terraform-provider-github/tree/v6.13.0)（commit `20728bb30c112287ac3e8243cdb0307a45c6a0a0`）に固定した。`scripts/audit-github-provider.py` で provider 登録表と `Read` handler を抽出した結果は `docs/github-provider-read-inventory.csv` に保存した。登録数は **resource 88、data source 75、計163**。163件に `Read` 指定があり、うち137件は handler 内の `client.<service>.<method>` を直接抽出できた。残り26件は GraphQL、helper、別の client 変数、`schema.Noop` 等であり、この CSV だけで API 呼び出しを網羅したとは扱わない。

GitHub App REST API の公式権限一覧から抽出した **GET/write 29 endpoint** は `docs/github-permission-matrix.md` にある。GET/write という表記だけでは write 必須とせず、個別 endpoint の read 代替と provider の Read 接続を確認した。

## 確認した強い反例: repository Codespaces secrets

| Terraform 対象 | `plan` 時の Read | GitHub App の最小権限 | read token の帰結 |
| --- | --- | --- | --- |
| `github_codespaces_secret` resource | [`resourceGithubCodespacesSecretRead`](https://github.com/integrations/terraform-provider-github/blob/v6.13.0/github/resource_github_codespaces_secret.go#L110) は `Codespaces.GetRepoSecret` を呼び、403 を成功として扱わない。 | [`GET /repos/{owner}/{repo}/codespaces/secrets/{secret_name}`](https://docs.github.com/en/rest/codespaces/repository-secrets) は repository **Codespaces secrets: write** のみ。 | 既存 secret を state に持つ通常の `plan` refresh が失敗する。 |
| `data.github_codespaces_secrets` | [`Read`](https://github.com/integrations/terraform-provider-github/blob/v6.13.0/github/data_source_github_codespaces_secrets.go) は `Codespaces.ListRepoSecrets`。 | 同じ API 文書の `GET /repos/{owner}/{repo}/codespaces/secrets` は **Codespaces secrets: write** のみ。 | data source の plan 時評価が失敗する。 |
| `data.github_codespaces_public_key` | [`Read`](https://github.com/integrations/terraform-provider-github/blob/v6.13.0/github/data_source_github_codespaces_public_key.go) は `Codespaces.GetRepoPublicKey`。 | `GET /repos/{owner}/{repo}/codespaces/secrets/public-key` は **Codespaces secrets: write** のみ。 | data source の plan 時評価が失敗する。 |

この権限は同じ repository secret の [作成・更新・削除](https://docs.github.com/en/rest/codespaces/repository-secrets)にも使える。GET は secret の暗号値を返さないが、PR job へ `Codespaces secrets: write` を渡すと、攻撃者が変更できる Terraform や workflow から secret を上書き・削除できる。これは単なる誤差分ではなく、`plan` 失敗を避けるために本番の設定変更権限を渡したくなる実務上の例。ただし Codespaces repository secrets を Terraform で管理する場合に限定される。

対照的に [organization Codespaces secrets API](https://docs.github.com/en/rest/codespaces/organization-secrets) の GET には **Organization codespaces secrets: read** が用意されている。repository 側の権限設計を組織全体に一般化しない。

## 実 API の再現手順

検証専用 repository `fiord-dev/terraform-plan-permission-lab` にダミーの Codespaces repository secret を1件作成した。2026-12-20 に repository を限定した read 専用 fine-grained PAT と既存の `gh` token で、secret 個別 GET、一覧 GET、public-key GET を比較した。3つとも read 側が HTTP 403、write 側が HTTP 200。read 側の `X-Accepted-GitHub-Permissions` は `codespaces_secrets=write` だった。同じ provider v6.13.0・同じ `data.github_codespaces_secrets` fixture で `terraform plan` を実行した結果、read 側は `403 Resource not accessible by personal access token` で exit 1、write 側はデータ取得に成功して exit 0。resource refresh と public-key data source 自体の Terraform 実行はしていないため、それらの plan 結果は provider source と API の対応から判断する。

GET の比較は `scripts/verify-codespaces-permissions.py`、plan の比較は `scripts/compare-codespaces-plan.py` で再現できる。対象 repository と secret 名、read 専用 token ファイルの設定は `docs/live-verification.md` を参照。API 本文や token は表示しない。

## 限界

163件の `Read` 入口は列挙したが、helper/GraphQL を含む全 call graph の API endpoint への展開は未完了。GET/write 29 endpoint のうち上表以外についても、provider 実装との一致がないことをこの監査だけで保証しない。他の具体例を見落とす可能性は残る。ただし上表の3経路は provider の直接呼び出しと公式の write-only 権限要件を個別に確認した。

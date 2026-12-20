# GitHub Apps の GET / write 権限一覧の点検

調査日: 2026-12-19。母集団は [GitHub 公式の GitHub Apps 用 REST 権限一覧](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)（取得時 2,789 行）。一覧全体の `GET ... | write` 行を抽出し、重複を除いた **29 endpoint** を下表に示す。これは「GET なのに write の候補」の網羅表であり、**write 必須の確定表ではない**。一覧は権限別なので、別の read 権限にも同じ GET が掲載される場合がある。

| GET endpoint（`/` 以下） | 一覧の write 権限 | read 代替・`plan` との関係 |
| --- | --- | --- |
| `orgs/{org}/actions/policies` | Organization Administration | [個別 API](https://docs.github.com/en/rest/actions/policies)も write のみ。標準 GitHub provider の通常の `plan` 利用は未確認。 |
| `orgs/{org}/actions/policies/{policy_id}` | Organization Administration | 同上。 |
| `orgs/{org}/interaction-limits/pulls/creation-cap` | Organization Administration | read 代替・provider 利用は未確認。 |
| `orgs/{org}/rulesets` | Organization Administration | [個別 API](https://docs.github.com/en/rest/orgs/rules)に **Organization Rulesets: read** の代替あり。除外。 |
| `orgs/{org}/rulesets/rule-suites` | Organization Administration | [個別 API](https://docs.github.com/en/rest/orgs/rule-suites)に **Rulesets: read** の代替あり。除外。 |
| `orgs/{org}/rulesets/rule-suites/{rule_suite_id}` | Organization Administration | 同上。 |
| `orgs/{org}/rulesets/{ruleset_id}` | Organization Administration | **Rulesets: read** 代替あり。ただし `bypass_actors` は write 保有者のみに返す。[provider issue #3687](https://github.com/integrations/terraform-provider-github/issues/3687) は read token の plan で誤差分が出る例を報告。 |
| `orgs/{org}/rulesets/{ruleset_id}/history` | Organization Administration | 個別 API は write のみ。標準 provider の通常の `plan` 利用は未確認。 |
| `orgs/{org}/rulesets/{ruleset_id}/history/{version_id}` | Organization Administration | 同上。 |
| `repos/{owner}/{repo}/actions/policies` | Repository Administration | [個別 API](https://docs.github.com/en/rest/actions/policies)も write のみ。標準 provider の通常の `plan` 利用は未確認。 |
| `repos/{owner}/{repo}/actions/policies/{policy_id}` | Repository Administration | 同上。 |
| `repos/{owner}/{repo}/code-quality/setup` | Repository Administration | [個別 API](https://docs.github.com/en/rest/code-quality/code-quality)も write のみ。標準 provider の通常の `plan` 利用は未確認。 |
| `repos/{owner}/{repo}/interaction-limits/pulls/bypass-list` | Repository Administration | read 代替・provider 利用は未確認。 |
| `repos/{owner}/{repo}/interaction-limits/pulls/creation-cap` | Repository Administration | 同上。 |
| `repos/{owner}/{repo}/rulesets/{ruleset_id}/history` | Repository Administration | [個別 API](https://docs.github.com/en/rest/repos/rules)は write のみ。標準 provider の通常の `plan` 利用は未確認。 |
| `repos/{owner}/{repo}/rulesets/{ruleset_id}/history/{version_id}` | Repository Administration | 同上。 |
| `repos/{owner}/{repo}/secret-scanning/custom-patterns` | Repository Administration | read 代替・provider 利用は未確認。 |
| `repos/{owner}/{repo}/secret-scanning/custom-patterns/dry-runs/{dry_run_id}` | Repository Administration | 同上。 |
| `repos/{owner}/{repo}/codespaces/secrets` | Codespaces secrets | read 代替・provider 利用は未確認。値自体を返す API ではない。 |
| `repos/{owner}/{repo}/codespaces/secrets/public-key` | Codespaces secrets | 同上。 |
| `repos/{owner}/{repo}/codespaces/secrets/{secret_name}` | Codespaces secrets | 同上。 |
| `repos/{owner}/{repo}/codespaces/new` | Codespaces | read 操作かどうかの意味にも注意。provider 利用は未確認。 |
| `repos/{owner}/{repo}/codespaces/permissions_check` | Codespaces | 同上。 |
| `repos/{owner}/{repo}/dependabot/updates/{update_job_id}` | Dependabot | read 代替・provider 利用は未確認。 |
| `repos/{owner}/{repo}/pulls/{pull_number}/merge-async/{uuid}` | Pull requests | 非同期 merge の状態照会。`plan` の通常の読み取り対象ではない。 |
| `repos/{owner}/{repo}/stargazers` | Stargazers | 一覧に別権限の可能性が明記される。`plan` 対象ではない。 |
| `repos/{owner}/{repo}/subscribers` | Watching | 同上。 |
| `repos/{owner}/{repo}/pages/health` | Pages | 一覧に別権限の可能性が明記される。provider 利用は未確認。 |
| `orgs/{org}/security-advisories` | Organization security advisories | read 代替・provider 利用は未確認。 |

## Terraform への接続

29 件をそのまま「plan には write が必要」と数えない。標準 GitHub provider との接続が確認できた候補は次の 2 件。

| Terraform resource | 権限が足りないと何が起きるか | 確度 |
| --- | --- | --- |
| [`github_repository`](https://registry.terraform.io/providers/integrations/github/latest/docs/resources/repository) | GitHub App に `Contents: write` がないと、merge 設定の一部が読み取り結果から省かれ、plan の差分が不正確になる。GET/write 一覧の 29 件には現れない **フィールド単位の過大権限**。 | provider 文書に明記。 |
| `github_organization_ruleset` / `github_repository_ruleset` の `bypass_actors` | GET は Rulesets: read で成功するが、GitHub は write 権限がないと `bypass_actors` を返さない。[個別 API](https://docs.github.com/en/rest/orgs/rules)。[provider issue #3687](https://github.com/integrations/terraform-provider-github/issues/3687) で read token による誤差分が報告されている。 | GitHub API 文書と provider issue。修正状況・バージョン依存。 |

## 限界

29 件の抽出は **GitHub Apps 用 REST 権限一覧に記載された GET/write 行**を対象とする。GraphQL、PAT classic、provider の全 Read 実装、API 応答のフィールド単位の制限は母集団外。また、未確認と記した個別 endpoint は read 代替がないと断定していない。記事では「GET の HTTP 権限」「返されるフィールド」「正確な plan」を分けて説明する。

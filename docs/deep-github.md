# GitHub provider の `plan` と権限: 実害で絞った再調査

調査日: 2026-12-19。目的は「PR の通常の `terraform plan` を成立させるために、対象 repository / organization を変更できる権限を渡す必要がある」例を探すこと。単に GET/write 権限表に載る endpoint や表示上の誤差分は確定例としない。母集団となる公式表の GET/write 候補 29 件は `docs/github-permission-matrix.md` に記載。

| 対象 | read token での実害 | write で解決するか | 記事の反例か |
| --- | --- | --- | --- |
| `github_organization_ruleset` 通常 GET | [公式 API](https://docs.github.com/en/rest/orgs/rules)は `Rulesets: read` を許可。 | 不要。 | いいえ。 |
| `github_repository_ruleset` / `github_organization_ruleset` の `bypass_actors` | read token ではフィールドが省略され、毎回の誤差分が[provider issue #3687](https://github.com/integrations/terraform-provider-github/issues/3687)に報告される。 | 管理権限があればフィールドを取得できる。ただし `plan` 自体は失敗しない。 | 一部の運用では実害があるが、一般化できない。 |
| `github_repository` の merge 設定 | [provider 文書](https://registry.terraform.io/providers/integrations/github/latest/docs/resources/repository)は GitHub App の `Contents: write` 不足でフィールド省略・誤差分と記載。 | 正確な差分には必要。ただし `plan` 自体は失敗しない。 | 限定的。 |
| `github_branch_protection` の App actor `dismissal_restrictions` | [provider issue #3257](https://github.com/integrations/terraform-provider-github/issues/3257)は `plan` が 403 で失敗すると報告。 | **Administration: write を付けても失敗**。GraphQL / provider 側の制限らしい。 | いいえ。write 追加の根拠にならない。 |
| `github_enterprise_organization` の `organizationBillingEmail` | [provider issue #3696](https://github.com/integrations/terraform-provider-github/issues/3696)は GHE.com で refresh 失敗と報告。 | **Administration: write でも失敗**。同 token の REST GET では読めるが GraphQL field は不可。 | いいえ。provider/API 経路の問題。 |
| GitHub Actions Environment の GET | [過去の issue #1025](https://github.com/integrations/terraform-provider-github/issues/1025)では `Actions: read` が必要。 | 不要。 | いいえ。 |

## 判定

調べた GitHub provider の候補には、**PR の plan が read 権限では停止し、対象への write を追加すると実用的に解消する**と確認できた例はない。`bypass_actors` と merge 設定の誤差分は、正確な plan を妨げるという限定的な論点として記録する。失敗する強い事例を見つけても、write を既に付与して失敗するものを「write 必要」の証拠に数えない。

全 provider リソースの Read 実装を機械的に網羅したわけではない。広い不存在の主張には、provider のバージョンを固定して Read 実装から API 呼び出しを列挙し、個別 API 権限と照合する追加作業が要る。

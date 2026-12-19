# GitHub provider: 記事に使える過大権限例の再評価

**更新:** この文書は初期候補の評価記録です。後続の provider 全 Read 入口と API 権限表の照合で、repository Codespaces secret の強い反例が見つかりました。現在の結論は `docs/plan-write-permissions.md` と `docs/full-github-audit.md` を参照してください。

評価基準: untrusted PR の `terraform plan` が read 権限では実務上成立せず、強い write 権限を渡したくなる具体的状況。API の GET が write 欄に載るだけ、または軽微な誤差分だけの例は主張の中心にしない。

| 候補 | read での挙動・実害 | write が必要か | 記事での扱い |
| --- | --- | --- | --- |
| organization ruleset の取得 | `Rulesets: read` で取得できる。[GitHub API](https://docs.github.com/en/rest/orgs/rules) | 不要 | 除外。 |
| `bypass_actors` を Terraform で管理 | read ではフィールドが省略され、管理中の bypass actor を毎回追加する誤差分が出る。[GitHub API](https://docs.github.com/en/rest/repos/rules)、[provider issue #3687](https://github.com/integrations/terraform-provider-github/issues/3687) | 正確な差分には write が必要。ただし plan 自体は動く。 | 限定的。bypass actor を管理しない運用では影響なし。 |
| `github_repository` の merge 設定 | GitHub App の `Contents: write` がないと一部フィールドを取得できず、予期しない差分になる。[provider 文書](https://registry.terraform.io/providers/integrations/github/latest/docs/resources/repository) | 正確な差分には write が必要。ただし plan 自体は動く。 | 限定的。強い権限を PR job に与える一般的根拠にはしない。 |
| GitHub Actions Environment | [過去の provider issue #1025](https://github.com/integrations/terraform-provider-github/issues/1025) では、GET に必要だったのは `Actions: read`。 | 不要 | 除外。 |

## 結論

上の初期候補だけでは、PR の `plan` を成立させるために write が不可避な強い例は確認できなかった。その後に見つかった repository Codespaces secret は通常の read API に write 権限を要求するため、この結論を更新した。詳細は冒頭の文書を参照。

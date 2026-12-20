# GitHub API: `plan` に過大な権限が必要か

調査日: 2026-12-19。Terraform state と PR コメント投稿の権限は対象外。API 文書だけでなく、権限がない場合に `plan` が失敗するか、差分だけが不正確になるかを区別する。

| Terraform 対象 | 読取時の権限 | 判定 |
| --- | --- | --- |
| `github_organization_ruleset` | [現行 GitHub API 文書](https://docs.github.com/en/rest/orgs/rules)では `GET /orgs/{org}/rulesets` と `GET /orgs/{org}/rulesets/{id}` に `Administration: write` **または** `Rulesets: read`。 | **GET 自体は write 必須ではない。** `bypass_actors` は write 保有者にしか返されず、[provider issue #3687](https://github.com/integrations/terraform-provider-github/issues/3687) は read token の plan で誤差分を報告している。修正状況とバージョン依存。 |
| `github_repository` | [provider 文書](https://registry.terraform.io/providers/integrations/github/latest/docs/resources/repository)は GitHub App 認証時、`allow_merge_commit` 等の取得に `Contents: write` が必要と明記。 | **正確な plan には過大な権限が必要になる候補。** 権限がない場合も plan は進むが、該当属性が無視され不正確な diff が出る。対象 repository のコードを変更できる権限を渡すか、管理対象を分離するかの判断が要る。 |

組織 ruleset の history/version GET や一部 Actions 設定 GET に write が記載される場合があるが、標準 provider の通常の `plan` が呼ぶ証拠を確認できていないため、plan 必須例には数えない。[GitHub REST 権限一覧](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)の各 GET 候補は、個別 endpoint の read 代替と provider 呼び出しを突き合わせる必要がある。

前回の誤りは、API バージョン付きページの古い検索結果を現行の権限要件と扱ったことによる。GitHub App の `Rulesets: read` を使う構成が通常の選択肢である。公式権限一覧を母集団とした GET/write の [29 endpoint 点検表](github-permission-matrix.md) も参照。実トークンによる 403/200 比較や、全 provider リソースの網羅的な照合は未実施。

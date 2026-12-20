# 実 API 検証手順

## 今回の記事の主例: GitHub Codespaces repository secrets

`fiord-dev/terraform-plan-permission-lab` にダミーの Codespaces secret `TF_PLAN_TEST_CANARY` を作成済み。`verification/codespaces/main.tf` は GitHub provider `6.13.0` を固定し、secret 名一覧の data source を `plan` 中に読む。2026-12-20 に検証用 repository に限定した read 専用 fine-grained PAT（`Codespaces secrets` 未付与）と既存の `gh` token で比較した。

| 対象 | read 側 | write 側 |
| --- | --- | --- |
| secrets 一覧 GET | HTTP 403、`codespaces_secrets=write` | HTTP 200 |
| public-key GET | HTTP 403、`codespaces_secrets=write` | HTTP 200 |
| secret 個別 GET | HTTP 403、`codespaces_secrets=write` | HTTP 200 |
| `data.github_codespaces_secrets` の plan | exit 1、GET 403 | exit 0、Read complete |

API version は `2026-03-10`。token 値、API 本文、secret 値は記録していない。

デモ一式は検証用 repository の PR #1 に追加済み。PR の `Terraform demo` workflow run `50498905938` では安全な `terraform/main.tf` の plan が成功した。この workflow は Codespaces secret fixture を実行しないため、権限差の実証とは区別する。

トークン値をチャットに貼らず、作業環境で `/tmp/terraform-plan-read-token` に保存し `chmod 600` を設定する。その後、次を実行する。

```bash
export VERIFY_GH_ORG=fiord-dev
export VERIFY_GH_REPO=terraform-plan-permission-lab
export VERIFY_GH_CODESPACES_SECRET=TF_PLAN_TEST_CANARY
python3 scripts/verify-codespaces-permissions.py
python3 scripts/compare-codespaces-plan.py
```

前者は GET 3種の HTTP status と受理権限ヘッダーのみ、後者は read/write の `plan` 終了コードとエラー要約のみを表示する。write 側には現在の `gh` ログインを使う。再検証後、read token ファイルを削除する。

## GitHub

検証用リポジトリ `fiord-dev/terraform-plan-permission-lab` は公開で作成済み。`main` だけに適用する repository ruleset の ID は `29974236`。`fiord-dev` で organization ruleset の作成を試したが、GitHub API は「Upgrade to GitHub Team to enable this feature.」として HTTP 403 を返した。`admin:org` スコープは付与済みであり、権限不足ではなくプラン制限。組織 ruleset 用の設定案は `examples/org-ruleset-lab.json` に保存したが、組織のプランが対応するまで作成できない。

同じ repository を見られる **2つの GitHub App installation token** を用意する。read 側は repository `Rulesets: read` と `Metadata: read`、write 側は同じ対象に repository `Administration: write` と `Contents: write` を与える。権限以外の条件（App のインストール対象、repository、API version）を揃える。検証用 repository の merge 設定を確認する。`bypass_actors` の差分検証は、実際に bypass 設定を管理する運用で必要な場合だけ行う。organization ruleset をテストできる組織では、`VERIFY_GH_RULESET_SCOPE=organization` とし、組織側の `Rulesets: read` / `Administration: write` を使う。

```bash
export VERIFY_GH_ORG='fiord-dev'
export VERIFY_GH_REPO='terraform-plan-permission-lab'
export VERIFY_GH_RULESET_ID='29974236'
export VERIFY_GH_READ_TOKEN='...'
export VERIFY_GH_WRITE_TOKEN='...'
python3 scripts/verify-github-permissions.py
```

スクリプトは GET だけを実行し、HTTP status とフィールドの**有無**だけを表示する。トークンや API 応答値は保存・表示しない。ruleset の `bypass_actors` が read 側だけ欠ければ、[GitHub API 文書](https://docs.github.com/en/rest/orgs/rules)の記載を再現できる。merge 設定が read 側だけ欠ければ、[GitHub provider 文書](https://registry.terraform.io/providers/integrations/github/latest/docs/resources/repository)の前提を再現できる。read 側が 403 の場合はフィールド制限の比較にならないので、token の対象と権限を直す。

ruleset の Terraform plan を追加実証するには、同じ対象の既存 state と provider バージョン固定が必要。ただし ruleset は `Rulesets: read` で通常の GET ができ、今回の記事の主例にはならない。上記 Codespaces fixture では GitHub provider v6.13.0 を導入済みで、write 側の plan 成功を確認済み。

## AWS と Azure

AWS の Cloud Control `RoleArn` と Azure Storage `listKeys` も実 API の権限差を比較できる。ただし AWS は限定された role と Cloud Control 対応リソース、Azure は検証専用 Storage Account と read / key取得可の2 identity が必要。対象が決まれば、GitHub と同様に **読み取り API だけ**を呼ぶ検証器を追加する。`PassRole` や `listKeys` の許可による実効権限と、Terraform provider が実際にその API を呼ぶかは別々に記録する。

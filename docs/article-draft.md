# PR の `terraform plan` はどこまで信頼できるか

この記事の実験では、ダミー値と検証専用 repository だけを使用する。再現コマンドは README.md、権限の根拠と調査範囲は docs/plan-write-permissions.md、実 API の比較手順は docs/live-verification.md に記録した。

## 1. PR job に渡した secret は PR 作者のコードから使える

同じリポジトリ内で workflow を変更できる PR 作者は、PR job のステップに追加したコマンドから、その job に渡された環境変数や資格情報を扱える。ログの secret マスクは外部送信や値の変形を防ぐ境界ではない。`examples/vulnerable-workflow.yml` と `scripts/workflow-attack-demo.sh` はダミー値をローカルで取り出す。通常の fork PR の `pull_request` に repository secret は原則渡らないため、どのイベント・どのブランチからの PR を対象とするかを明記する。`pull_request_target` で高権限を与えて PR head を checkout する構成にも注意が必要。

## 2. workflow を固定しても、PR の Terraform 設定は plan 中に評価される

`examples/terraform-attack.tf` の `file()` はジョブが読めるファイルを `plan` 出力へ載せる。`examples/plan-code-execution/main.tf` は [`external` data source](https://registry.terraform.io/providers/hashicorp/external/latest/docs/data-sources/external) から Bash スクリプトを plan 中に実行する。`scripts/demo.sh` と `scripts/plan-exec-demo.sh` で、それぞれダミーの値・無害なマーカーファイルを使って再現できる。provider の data source や Terraform 関数が利用できるため、workflow だけをレビューしても PR 作者のコードを信頼したことにはならない。[HashiCorp の HCP Terraform セキュリティモデル](https://docs.hashicorp.com/terraform/cloud-docs/architectural-details/security-model)も、悪意ある Terraform 設定は plan 中に機密情報を外部へ持ち出し得ると説明する。保存した plan、state、ログ、artifact のアクセス管理にも注意する。

したがって、PR 用の Terraform 実行主体には、本番を変更できる資格情報を原則渡さず、`apply` 用主体と分ける。PR 側の OIDC ロール、GitHub App token、クラウド IAM を含めて権限を確認する。

## 3. 例外: 「読む」API に write 権限が必要な場合

GitHub の **repository Codespaces secret** を Terraform で管理する場合、provider v6.13.0 の `github_codespaces_secret` refresh は `GET /repos/{owner}/{repo}/codespaces/secrets/{name}` を呼ぶ。`data.github_codespaces_secrets` と `data.github_codespaces_public_key` も GET を呼ぶ。GitHub の [repository Codespaces secrets API](https://docs.github.com/en/rest/codespaces/repository-secrets)は、この3つの GET に repository `Codespaces secrets: write` を要求し、read 権限の代替を記載していない。同じ権限で secret の作成・更新・削除もできる。GET が secret の値を返すわけではないが、PR job に与えた token は設定変更に使える。

これは `plan` 自体を動かすために write を渡したくなる、対象が明確な反例である。検証 repository `fiord-dev/terraform-plan-permission-lab` にダミー secret を作成し、read 専用 fine-grained PAT と既存の `gh` token で比較した。2026-12-20 の実測では3つの GET が read 側ですべて HTTP 403、write 側ですべて HTTP 200。read 側の応答ヘッダーは `codespaces_secrets=write` を示した。同じ `data.github_codespaces_secrets` の Terraform plan は read 側 exit 1、write 側 exit 0。organization Codespaces secrets や通常の GitHub Actions secrets へ一般化しない。

| 条件 | 確認した内容 |
| --- | --- |
| `plan` が呼ぶか | GitHub provider v6.13.0 の Read 実装と、write 側 token での plan 成功 |
| read 代替があるか | GitHub 公式 REST API の該当3 GET は `Codespaces secrets: write` のみを記載 |
| 同じ権限で何を変更できるか | 同じ repository の Codespaces secret の PUT/DELETE |
| 実 API 比較 | 2026-12-20 に read 側 403 / plan 失敗、write 側 200 / plan 成功を確認。手順は `docs/live-verification.md` |

## 4. 分離できない構成での防御

その repository secret を高権限のまま PR job から管理するなら、PR 作成者・編集者と workflow / Terraform 変更の権限を厳しく管理する。保護ブランチ、必須レビュー、CODEOWNERS、Environment 承認を使い、信頼していない PR のコードを高権限の plan job で直接実行しない。検証用 repository に対象を限定した別 token とダミー secret を使えば、記事の再現実験を本番の資格情報から切り離せる。権限分離のために管理対象や実行境界を再設計できるなら、それを優先する。

ここでの結論は「すべての Terraform plan に write が要る」ではない。GitHub Codespaces repository secret は API と plan の権限差を実測した限定的な例である。Azure Service Bus の authorization rule は、plan refresh に必要な `ListKeys` が書込み可能な SAS キーを返す、記事の目的により近い候補である。さらに Azure Container Apps の Web アプリを Terraform で管理し、その secret に Service Bus 接続文字列を直接保存すると、`plan` refresh が平文 secret を返す `ListSecrets` を要求する。Web サービスのサンプルは `examples/azure-web-servicebus/`、権限の成立条件は `docs/azure-servicebus-candidate.md`、費用試算は `docs/azure-web-servicebus-cost.md`。Azure の read / 追加権限の実環境比較は未検証のため、現時点では確定例として書かない。AWS・GCP・OCI からは同じ強さの候補を得ていない。

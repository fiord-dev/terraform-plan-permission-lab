# PR の `terraform plan` はどこまで信頼できるか

この記事の実験では、ダミー値と検証専用 repository だけを使用する。再現コマンドは README.md、権限の根拠と調査範囲は docs/plan-write-permissions.md、実 API の比較手順は docs/live-verification.md に記録した。

## 1. PR job に渡した secret は PR 作者のコードから使える

同じリポジトリ内で workflow を変更できる PR 作者は、PR job のステップに追加したコマンドから、その job に渡された環境変数や資格情報を扱える。ログの secret マスクは外部送信や値の変形を防ぐ境界ではない。`examples/vulnerable-workflow.yml` と `scripts/workflow-attack-demo.sh` はダミー値をローカルで取り出す。通常の fork PR の `pull_request` に repository secret は原則渡らないため、どのイベント・どのブランチからの PR を対象とするかを明記する。`pull_request_target` で高権限を与えて PR head を checkout する構成にも注意が必要。

## 2. workflow を固定しても、PR の Terraform 設定は plan 中に評価される

`examples/terraform-attack.tf` の `file()` はジョブが読めるファイルを `plan` 出力へ載せる。`examples/plan-code-execution/main.tf` は [`external` data source](https://registry.terraform.io/providers/hashicorp/external/latest/docs/data-sources/external) から Bash スクリプトを plan 中に実行する。`scripts/demo.sh` と `scripts/plan-exec-demo.sh` で、それぞれダミーの値・無害なマーカーファイルを使って再現できる。provider の data source や Terraform 関数が利用できるため、workflow だけをレビューしても PR 作者のコードを信頼したことにはならない。[HashiCorp の HCP Terraform セキュリティモデル](https://docs.hashicorp.com/terraform/cloud-docs/architectural-details/security-model)も、悪意ある Terraform 設定は plan 中に機密情報を外部へ持ち出し得ると説明する。保存した plan、state、ログ、artifact のアクセス管理にも注意する。

したがって、PR 用の Terraform 実行主体には、本番を変更できる資格情報を原則渡さず、`apply` 用主体と分ける。PR 側の OIDC ロール、GitHub App token、クラウド IAM を含めて権限を確認する。

## 3. 例外: 「読む」API に write 権限が必要な場合

GitHub の **repository Codespaces secret** を Terraform で管理する場合、provider v6.13.0 の `github_codespaces_secret` refresh は `GET /repos/{owner}/{repo}/codespaces/secrets/{name}` を呼ぶ。`data.github_codespaces_secrets` と `data.github_codespaces_public_key` も GET を呼ぶ。GitHub の [repository Codespaces secrets API](https://docs.github.com/en/rest/codespaces/repository-secrets)は、この3つの GET に repository `Codespaces secrets: write` を要求し、read 権限の代替を記載していない。同じ権限で secret の作成・更新・削除もできる。GET が secret の値を返すわけではないが、PR job に与えた token は設定変更に使える。

これは `plan` 自体を動かすために write を渡したくなる、対象が明確な反例である。検証 repository `fiord-dev/terraform-plan-permission-lab` にはダミー secret を作成済みで、write 側 token の plan 成功を確認した。**read 専用 token による API 403 と plan 失敗は未実測**。実測前の記事では「公式 API の権限要件と provider 実装から分かる」と記し、両 token で検証できたと書かない。organization Codespaces secrets や通常の GitHub Actions secrets へ一般化しない。

| 条件 | 確認した内容 |
| --- | --- |
| `plan` が呼ぶか | GitHub provider v6.13.0 の Read 実装と、write 側 token での plan 成功 |
| read 代替があるか | GitHub 公式 REST API の該当3 GET は `Codespaces secrets: write` のみを記載 |
| 同じ権限で何を変更できるか | 同じ repository の Codespaces secret の PUT/DELETE |
| 実 API 比較 | read 専用 token 待ち。`docs/live-verification.md` の手順を使用 |

## 4. 分離できない構成での防御

その repository secret を高権限のまま PR job から管理するなら、PR 作成者・編集者と workflow / Terraform 変更の権限を厳しく管理する。保護ブランチ、必須レビュー、CODEOWNERS、Environment 承認を使い、信頼していない PR のコードを高権限の plan job で直接実行しない。検証用 repository に対象を限定した別 token とダミー secret を使えば、記事の再現実験を本番の資格情報から切り離せる。権限分離のために管理対象や実行境界を再設計できるなら、それを優先する。

ここでの結論は「すべての Terraform plan に write が要る」ではない。今回の GitHub Codespaces repository secret という限定的な対象では、API の権限設計が plan / apply の単純な権限分離を妨げる。調査対象の AWS・Azure・GCP・OCI からは、同じ強さで確認した一般的な実例はまだ得ていない。

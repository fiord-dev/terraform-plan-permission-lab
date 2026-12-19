# PR の `terraform plan` はどこまで信頼できるか

この記事の実験では、ダミー値と検証専用 repository だけを使用する。再現コマンドは README.md、権限の根拠と調査範囲は docs/plan-write-permissions.md、実 API の比較手順は docs/live-verification.md に記録した。

## 1. PR job に渡した secret は PR 作者のコードから使える

同じリポジトリ内で workflow を変更できる PR 作者は、PR job のステップに追加したコマンドから、その job に渡された環境変数や資格情報を扱える。ログの secret マスクは外部送信や値の変形を防ぐ境界ではない。`examples/vulnerable-workflow.yml` と `scripts/workflow-attack-demo.sh` はダミー値をローカルで取り出す。通常の fork PR の `pull_request` に repository secret は原則渡らないため、どのイベント・どのブランチからの PR を対象とするかを明記する。`pull_request_target` で高権限を与えて PR head を checkout する構成にも注意が必要。

## 2. workflow を固定しても、PR の Terraform 設定は plan 中に評価される

`examples/terraform-attack.tf` の `file()` はジョブが読めるファイルを `plan` 出力へ載せる。`examples/plan-code-execution/main.tf` は [`external` data source](https://registry.terraform.io/providers/hashicorp/external/latest/docs/data-sources/external) から Bash スクリプトを plan 中に実行する。`scripts/demo.sh` と `scripts/plan-exec-demo.sh` で、それぞれダミーの値・無害なマーカーファイルを使って再現できる。provider の data source や Terraform 関数が利用できるため、workflow だけをレビューしても PR 作者のコードを信頼したことにはならない。[HashiCorp の HCP Terraform セキュリティモデル](https://docs.hashicorp.com/terraform/cloud-docs/architectural-details/security-model)も、悪意ある Terraform 設定は plan 中に機密情報を外部へ持ち出し得ると説明する。保存した plan、state、ログ、artifact のアクセス管理にも注意する。

したがって、PR 用の Terraform 実行主体には、本番を変更できる資格情報を原則渡さず、`apply` 用主体と分ける。PR 側の OIDC ロール、GitHub App token、クラウド IAM を含めて権限を確認する。

## 3. 実例: `plan` の refresh が書込み可能な資格情報を要求する

Azure Service Bus の queue authorization rule を AzureRM v5.16.0 の resource として管理する。規則は Web アプリが queue に注文メッセージを送るための `Send` 権限を持つ。[provider の `Read`](https://github.com/hashicorp/terraform-provider-azurerm/blob/v5.16.0/internal/services/servicebus/resources/servicebus_queue_authorization_rule/r_read.go) は、通常の `plan` の refresh で `ListKeys` を呼ぶ。Azure の Reader は認可規則の metadata を GET できるが、`Microsoft.ServiceBus/namespaces/queues/authorizationRules/listKeys/action` は持たない。[ListKeys API](https://learn.microsoft.com/en-us/rest/api/servicebus/controlplane/queues/list-keys) は規則の SAS キーと接続文字列を返す。

専用の Azure リソースグループで試した結果、Reader の metadata GET は HTTP 200、`ListKeys` は HTTP 403、通常の `terraform plan` も `ListKeys` で失敗した。対象リソースグループに限って `ListKeys` だけを追加すると API は HTTP 200 となり、`plan` はこの箇所を通過した。さらにその主体が取得できる接続文字列で、検証用 queue へのダミーメッセージ送信が成功した。**Azure RBAC の `write` という名前の権限を付けなくても、`ListKeys` は実効的な書込み能力を渡す。**

同じ構成では Container App の secret に Service Bus 接続文字列を直接保存する。[AzureRM の Container App `Read`](https://github.com/hashicorp/terraform-provider-azurerm/blob/v5.16.0/internal/services/containerapps/resources/container_app/r_read.go) は `ListSecrets` を呼ぶ。[Microsoft の説明](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)では、この API は secret の平文値を返す。Reader では Container App の metadata GET は HTTP 200、`ListSecrets` は HTTP 403 で、`ListKeys` 追加後の `plan` はここで失敗した。`ListSecrets` も追加すると API は HTTP 200、通常の `plan` は差分なしで成功した。限定権限の主体自身が、Container App の secret と上記の送信用接続文字列が一致することを値を表示せず確認した。結果の表と条件は `docs/azure-live-verification.md`、コードは `examples/azure-web-servicebus/`、料金試算は `docs/azure-web-servicebus-cost.md` に記録した。

この例は、既存の SAS 規則を Terraform resource として管理し、SAS 認証を有効にし、通常の refresh を行う構成で成立する。設計を変えれば避けられる。アプリを Microsoft Entra ID で認証して SAS を無効化する、資格情報を Terraform の管理対象から外す、Container App では Key Vault 参照を使う、といった選択肢を検討する。`plan -refresh=false` は現状との差分確認を省くため、同等の plan とは扱わない。

## 4. 補足: GitHub Codespaces repository secret の API 権限

GitHub provider v6.13.0 の repository Codespaces secret 関連 GET は、GitHub API が repository `Codespaces secrets: write` を要求する。read 専用 fine-grained PAT では3つの GET が HTTP 403、write 側 token では HTTP 200。同じ `data.github_codespaces_secrets` の `plan` も read 側で失敗、write 側で成功した。GET は secret の値を返さないが、write token は Codespaces secret の作成・更新・削除にも使える。これは開発環境に閉じる限定例であり、通常の GitHub Actions secret や organization Codespaces secret に一般化しない。手順は `docs/live-verification.md`。

## 5. 分離が難しい構成での防御

まず plan 用 ID に書込み能力を渡さずに済むよう、管理対象や認証方式を見直す。分離できない場合は、PR の作成・編集権限、workflow と Terraform の変更権限を厳しく管理する。保護ブランチ、必須レビュー、CODEOWNERS を使い、信頼していない PR のコードを高権限の plan job で直接実行しない。apply 用 ID は別にし、Environment 承認を設定する。すべての Terraform plan に強い権限が必要という主張ではない。AWS・GCP・OCI の調査では、この記事の Azure 例と同じ強さで立証できた候補は得ていない。

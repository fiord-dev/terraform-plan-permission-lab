# Terraform PR 権限デモ

PR 時の `terraform plan` に本番シークレットや書き込み権限を渡した場合の危険を、安全なダミー値で再現する教材です。実際のクラウド資源やシークレットは不要です。

## ローカルで検証

必要なもの: Terraform 1.4 以降、Bash、`rg`、`base64`。

```bash
bash scripts/workflow-attack-demo.sh
bash scripts/demo.sh
bash scripts/plan-exec-demo.sh
```

順に、workflow ステップによるダミーシークレット取得、Terraform ファイルの `file()` による plan 出力への混入、`external` data source による plan 中のローカルスクリプト実行を確認します。いずれも一時ディレクトリだけを使い、外部へ送信しません。3つ目のデモは初回に Terraform Registry から provider を取得します。

## GitHub Actions で検証

`.github/workflows/terraform.yml` は PR で `plan`、`main` への push で `apply` を実行します。PR job にシークレット、OIDC、書き込み可能な `GITHUB_TOKEN` は渡しません。`apply` は `production` Environment を使うため、実際の利用時には Environment の承認者とデプロイブランチを設定してください。現在の Terraform は組み込みの `terraform_data` のみを使う教材で、クラウドへの変更や永続的な state 管理は行いません。

脆弱なパターンは `examples/vulnerable-workflow.yml` にあります。このファイルを `.github/workflows/` に移す必要はありません。Terraform を変更する攻撃例は `examples/terraform-attack.tf` です。

## 記事で示す段階

1. PR job にシークレットを渡すと、PR 作者が変更可能な workflow のコマンドから読み出せる。同じリポジトリ内のブランチからの PR では `pull_request` にシークレットを渡せる設定に注意する。fork からの通常の `pull_request` には、原則としてリポジトリのシークレットは渡されない。
2. workflow を固定しても、PR の Terraform ファイルを `plan` すれば、`file()` 等の式が plan 時に評価される。渡したシークレットや資格情報ファイルが plan の出力、state、保存した plan、ログに混入し得る。
3. `pull_request_target` で権限を得てから PR head を checkout し `plan` する構成は、fork PR にも危険を広げる。レビュー対象コードと高権限を同じ job に置かない。
4. `apply` 側も、マージされたコードが何を実行するかレビューする。保護ブランチ、必須レビュー、workflow と Terraform への CODEOWNERS、Environment の承認を設定する。`examples/CODEOWNERS.example` のチーム名は実際のものに置き換える。

基本方針は PR の `plan` 用 ID に必要最小限の権限を与え、本番への変更権限を `apply` 用 ID に分離することです。ただし、GitHub の repository Codespaces secret を Terraform で管理する場合、通常の `plan` が呼ぶ GET API 自体に `Codespaces secrets: write` が必要です。この限定的な反例と各サービスの調査範囲は `docs/plan-write-permissions.md`、記事に転用できる構成案は `docs/article-draft.md` を参照してください。read 専用 fine-grained PAT では GET 3種と同じ Terraform plan が HTTP 403 で失敗し、既存の `gh` token では成功することを実測しました。

本番データへの影響がより具体的な例は Azure Service Bus の authorization rule です。plan refresh が `ListKeys` を要求し、`Send` 規則のキーを使ったダミー queue へのメッセージ送信まで実測しました。Reader の plan は 403 で失敗し、`ListKeys` 追加後は Container App の `ListSecrets` で失敗し、両 action 追加後は差分なしで成功しました。詳細は `docs/azure-live-verification.md`。

Web API から Service Bus Basic queue へダミー注文を送るサンプルは `examples/azure-web-servicebus/`。Azure Container Apps の `ListSecrets` を含む plan 時の権限問題を再現する構成です。Japan East の料金試算は `docs/azure-web-servicebus-cost.md` にあります。API コードを ACR Basic に登録して Azure Container Apps に配置し、公開 API から Service Bus へのダミー注文送信を実測しました。Web-Queue-Worker 構成の送信側のみで、worker とデータベースは含みません。

GitHub の権限差を実 API で確認する手順と検証器は `docs/live-verification.md` にあります。

実運用へ移す際は、クラウドの remote state、短命の OIDC 認証、必要な provider 権限を環境ごとに設定してください。生成した plan ファイルを untrusted な PR job から高権限の apply job に渡して実行しないでください。

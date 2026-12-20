# PR の `terraform plan` に本番権限を渡してよいか、Azure で確かめた

GitHub Actions で PR の作成時に `terraform plan`、`main` へのマージ後に `terraform apply` を実行する構成はよく見かけます。`plan` は変更予定の表示、`apply` は変更の実行です。この名前だけを見ると、PR 側の資格情報は「読み取り専用」にできそうです。

しかし、PR に含まれる Terraform 設定は `plan` 中にも評価されます。さらに、既存リソースを確認するための API が、書き込みに使える資格情報を返す場合があります。今回は GitHub Actions のローカル再現と Azure の小さな検証環境で、どこまでが実測で、どこからが構成上の推論かを分けて確認しました。実際の PR job に Azure の資格情報を渡して攻撃を実行したわけではありません。

## 前提: どの PR が危険になるのか

ここで考えるのは、攻撃者が **PR に含まれる Terraform ファイルや workflow を変更できる**場合です。たとえば、同じリポジトリ内の feature ブランチに書き込める共同開発者や、侵害された開発者アカウントを想定します。PR の job が Azure へアクセスできる資格情報を受け取ると、その job で実行される PR のコードも同じ権限を使えます。

GitHub Actions の secret は、その job が workflow 内で明示的に参照した場合に使えます。通常の fork からの `pull_request` には repository secret が渡りません。一方、`pull_request_target` は base ブランチ側の workflow を使いますが、その job が PR のコードを checkout して実行すると危険です。GitHub の secret マスクはログ表示の補助であり、外部への送信を止める権限境界ではありません。以下の説明は「PR job に Azure 資格情報が届く構成」を前提にします。[GitHub の secret の説明](https://docs.github.com/en/actions/concepts/security/secrets)、[`pull_request_target` の注意](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)

## 第1段階: workflow を変更できれば、その job の権限を使える

PR 作者が `.github/workflows/` を変更でき、変更後の workflow が高権限で動くなら、Terraform に手を加えるまでもありません。job の環境変数、ファイル、クラウドの access token を読むコマンドを追加できます。ログ上で `***` とマスクされても、別の表現へ変換した値や外部への HTTP リクエストまで防げるわけではありません。

したがって、「workflow は安全なコマンドしか書いていない」という現時点の状態だけでなく、**誰が workflow を変更でき、その変更がどの権限で実行されるか**を確認する必要があります。

## 第2段階: workflow を固定しても、`plan` は PR のコードを動かす

workflow 側を固定して `terraform plan` だけを呼んでも、Terraform 設定が安全になるわけではありません。たとえば [`external` data source](https://registry.terraform.io/providers/hashicorp/external/latest/docs/data-sources/external) は外部プログラムを呼びます。次のように引数が `plan` 時点で確定していれば、PR に含まれる `plan-program.sh` が `plan` 中に実行されます。

```hcl
data "external" "demo" {
  program = ["bash", "${path.module}/plan-program.sh"]
}
```

```bash
#!/usr/bin/env bash
# plan-program.sh: 無害な実行確認例
printf 'executed during terraform plan\n' > "$DEMO_MARKER_FILE"
printf '{"message":"script ran during plan"}\n'
```

`DEMO_MARKER_FILE` を一時ファイルに設定して試すと、`plan` 実行後にそのファイルが作られました。PR 作者がプログラムの内容を変えられるなら、job が持つ資格情報を読む処理にも置き換えられます。Terraform の `file()` でも job から読めるファイルを設定へ取り込めますが、**任意のコマンド実行を示すのは上の data source** です。HashiCorp も、悪意ある Terraform 設定は `plan` 中にコードを実行し得ると説明しています。これは HCP Terraform のセキュリティモデルの説明であり、すべてのクラウド API が RBAC の `write` を要求するという意味ではありません。[HashiCorp のセキュリティモデル](https://developer.hashicorp.com/terraform/cloud-docs/architectural-details/security-model)

ここまでなら「PR 用の Azure 権限を読み取り専用にすればよい」と考えられます。次の例では、その分離が素直にできませんでした。

## 第3段階: 読み取りのための権限が、送信できる鍵を返す

Azure の用語を先に整理します。

| 用語 | この検証での意味 |
| --- | --- |
| サブスクリプション | Azure の利用・課金の単位。検証ではこの中に専用のリソースグループを作成 |
| リソースグループ | 関連する Azure リソースをまとめる単位。検証対象の権限範囲もここに限定 |
| Azure Container Apps | コンテナ化した Web API を動かすサービス。以下では「Web アプリ」 |
| ACR / `AcrPull` | Azure Container Registry。Web アプリのコンテナイメージを保存する場所と、イメージ取得だけの権限 |
| Microsoft Entra ID / managed identity | Azure の ID 基盤と、Azure のアプリへパスワードなしで割り当てられる ID |
| Service Bus / queue | アプリ間でメッセージを受け渡すサービスと、その待ち行列 |
| SAS / authorization rule | Service Bus の共有鍵方式と、鍵で許される操作を決める規則。今回は `Send` のみ |
| RBAC / Reader / action | RBAC はロールによるアクセス制御。Reader は一般的なリソース情報を読めるが、`ListKeys` や `ListSecrets` は別の action |
| secret | Container App が保持する機密設定値。今回は Service Bus の接続文字列 |
| refresh / state | Terraform が plan 前に実際のリソースを読み直す処理と、管理対象の記録。この state にも SAS 鍵が入る |

今回のサンプルは「注文受付 API が注文 ID を queue に送る」構成です。Web API の `POST /orders` は送信に成功すると `202 Accepted` を返します。この 202 は「キューへの投入を受け付けた」という意味で、注文処理の完了ではありません。実際のサービスなら別の worker が queue から受信して注文処理・保存を行います。これは [Microsoft が説明する Web-Queue-Worker 構成](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/web-queue-worker)の送信側に当たります。**このサンプルには worker とデータベースがないため、注文処理の完了までは再現していません。**

```text
利用者 → 注文受付 Web API → Service Bus queue → worker → データベース
                  ↑          ↑                （後ろ2つは実装しない）
        Container App secret   Send 用 SAS 鍵

PR の Terraform plan ── ListKeys ──→ Send 用 SAS 鍵
                 └── ListSecrets → Container App に保存した同じ鍵
```

Web アプリが使う Service Bus の authorization rule は `Send` のみです。接続文字列は Container App の secret に保存し、アプリの環境変数から読みます。Web アプリのイメージ取得には別の managed identity を使い、ACR の `AcrPull` だけを付与しました。イメージ取得用 ID と Service Bus の送信用 SAS は別物です。

検証用 Web アプリを実際に Azure に配置し、`GET /health` は HTTP 200、API キーなしの `POST /orders` は 401、API キー付きの `POST /orders` は 202 を確認しました。その後 Service Bus queue のメッセージ数が 1 件増えました。つまり、**Web アプリがこの SAS 接続文字列を利用して queue に送る**部分までは実機で動いています。

この SAS 構成は Azure がサポートしますが、[Microsoft は可能なら Microsoft Entra ID による認証を推奨](https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-sas)しています。したがって、新規設計の推奨形としてではなく、**既存の SAS 接続文字列を Web サービスで使っている構成**の検証例として扱います。HTTP リクエストを守る固定 API キーも実験用の簡略化であり、実サービスの認証設計ではありません。

### この例の現実性と省略した部分

| 観点 | 評価 |
| --- | --- |
| Web API → queue | 非同期処理の実務的な形。今回実測したのは投入までで、worker・保存先はない |
| Service Bus の SAS | サポートされる認証方式で、既存システムに残る構成の例。新規設計では Entra ID と managed identity を優先する |
| 注文処理の信頼性 | Basic tier に[重複排除はない](https://learn.microsoft.com/en-us/azure/service-bus-messaging/duplicate-detection)。`messageId=orderId` だけでは再送を防げず、実サービスでは worker 側の冪等性や永続化が必要 |

つまり、この実験から「偽の注文が実際の業務で確定する」とは言えません。確かめたのは、通常の `plan` を動かす権限から **送信用の鍵を取得し、その鍵で Web アプリと同じ queue にメッセージを送れる**ところまでです。

### `ListKeys`: 規則を読むと送信用の鍵まで取得する

Terraform AzureRM provider v5.16.0 の [`azurerm_servicebus_queue_authorization_rule` の Read 処理](https://github.com/hashicorp/terraform-provider-azurerm/blob/v5.16.0/internal/services/servicebus/resources/servicebus_queue_authorization_rule/r_read.go) は、通常の `plan` の refresh で `ListKeys` を呼びます。これは規則の名前や `Send` 設定を読む GET とは別の操作です。[Azure の `ListKeys` API](https://learn.microsoft.com/en-us/rest/api/servicebus/controlplane/queues/list-keys?view=rest-servicebus-controlplane-2026-01-01) は主・副キーと接続文字列を返します。

検証用の queue と規則を作り、AzureRM v5.16.0 で `apply` した後、同じ state に対して権限を段階的に変えて通常の `terraform plan` を実行しました。Azure の Reader では規則の metadata GET は HTTP 200 でも、`ListKeys` は HTTP 403。`plan` も `Microsoft.ServiceBus/namespaces/queues/authorizationRules/listKeys/action` がないとして失敗しました。

この action **だけ**を検証用リソースグループで追加すると `ListKeys` は HTTP 200 になります。さらに、その主体が取得できる接続文字列を使って検証用 queue にダミーメッセージを1件送れました。Azure RBAC 上は `write` という名前の権限を追加していなくても、`ListKeys` は実際の送信能力を渡します。

### `ListSecrets`: Web アプリの設定を読むと、同じ接続文字列を取得する

同じ state には `azurerm_container_app` も含めました。[AzureRM v5.16.0 の Read 処理](https://github.com/hashicorp/terraform-provider-azurerm/blob/v5.16.0/internal/services/containerapps/resources/container_app/r_read.go) は `ListSecrets` を呼びます。[Microsoft の説明](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)によると、この操作は Container App に直接保存した secret の値を平文で返します。

Reader での Web アプリ metadata GET は HTTP 200、`ListSecrets` は HTTP 403。`ListKeys` だけを追加した状態の `plan` は、次に `Microsoft.App/containerApps/listSecrets/action` の不足で失敗しました。この action も追加すると `ListSecrets` は HTTP 200 になり、`plan` は **exit 0、差分なし**で完了しました。限定権限の主体が取得した Container App secret と、先ほどダミー送信に使った接続文字列が一致することも、値を表示せずに確認しました。

| plan に与えた権限 | `ListKeys` | `ListSecrets` | `terraform plan` |
| --- | ---: | ---: | --- |
| Reader のみ | 403 | 403 | `ListKeys` で失敗 |
| Reader ＋ `ListKeys` | 200 | 403 | `ListSecrets` で失敗。取得した鍵でダミー送信に成功 |
| Reader ＋両 action | 200 | 200 | 成功、差分なし |

API の値、access token、Terraform state は公開していません。検証対象は専用の Azure リソースグループだけです。Azure のロール変更後は古い token が再利用されることがあるため、最終段階では新しい token を取得して比較しました。

## この結果を実務でどう扱うか

この例から言えるのは、**通常の `plan` に必要な権限が、アプリの書込みに使える資格情報を返す構成がある**ということです。PR job にその権限を与え、PR 作者が Terraform コードを変えられるなら、`apply` を待たずに同じ API で資格情報へ到達できます。一方、すべての `plan` に本番書込み権限が必要という主張ではありません。

まず、PR の `plan` 用 ID とマージ後の `apply` 用 ID を分けます。Web アプリには可能なら Entra ID と managed identity を使い、[Service Bus の SAS 認証を無効化](https://learn.microsoft.com/en-us/azure/service-bus-messaging/disable-local-authentication)します。SAS 規則を Terraform で管理する必要がないなら、`plan` の対象から外す方法もあります。Container App の secret に値を直接置かず Key Vault 参照へ移す場合は、参照先の権限と `ListSecrets` 応答を改めて確認する必要があります。`plan -refresh=false` なら今回の resource refresh での API 呼出しは避けられますが、data source や外部プログラムは実行され得ます。現状との差分も読み飛ばすため、通常の plan と同等には扱えません。

どうしても PR 側へ強い権限を渡す構成なら、PR を作成・編集できる人と、workflow・Terraform を変更できる人を厳しく制限します。保護ブランチ、必須レビュー、CODEOWNERS、GitHub Environment の承認を組み合わせ、高権限の job で信頼していない PR のコードを実行しない設計にします。これらは実行時に権限が届く条件を確認して初めて意味があります。

今回の検証コード、Terraform 構成、権限比較の詳細は [公開デモリポジトリの PR](https://github.com/fiord-dev/terraform-plan-permission-lab/pull/1)に置いています。

なお、この再現に使う ACR Basic には Japan East の公開単価で約 **$0.1666/日**の固定費があります。Container Apps と Service Bus には利用量に応じた料金・無料枠があり、実請求は契約で変わります。再現する場合は検証後にリソースを削除してください。[Azure Retail Prices API](https://prices.azure.com/api/retail/prices)

`plan` の目的が差分確認でも、実行するのは PR 作者が変更できるコードです。権限名が `read` や `action` かどうかだけで判断せず、その権限が返す情報と、その情報でできる操作まで確認する必要があります。

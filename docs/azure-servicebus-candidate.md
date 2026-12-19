# Azure Service Bus: plan の読取が書込可能な SAS キー取得を要求する候補

調査日: 2026-12-20。Terraform state の保存先は対象外。**provider source と Azure の権限文書による判定であり、Azure 実環境の read / ListKeys 比較は未実施。**

| 対象 | plan の refresh で呼ぶ API | Reader との差 | 得られる能力 |
| --- | --- | --- | --- |
| `azurerm_servicebus_topic_authorization_rule` | [`Read` が `ListKeys` を無条件で呼び、エラーなら失敗する](https://github.com/hashicorp/terraform-provider-azurerm/blob/0c50f4d4a0b4231c782750824dd031a4905a6361/internal/services/servicebus/resources/servicebus_topic_authorization_rule/r_read.go#L48) | [`Microsoft.ServiceBus/namespaces/topics/authorizationRules/listkeys/action`](https://learn.microsoft.com/azure/role-based-access-control/permissions/integration) は [Reader の `*/read`](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/general) に含まれない | [ListKeys API](https://learn.microsoft.com/en-us/rest/api/servicebus/controlplane/topics/list-keys) は主・副キーと接続文字列を返す。規則に `Send` または `Manage` があれば、キーで本番メッセージ送信やエンティティ管理が可能。 |
| `azurerm_servicebus_queue_authorization_rule` | [同様の `Read` と `ListKeys`](https://github.com/hashicorp/terraform-provider-azurerm/blob/0c50f4d4a0b4231c782750824dd031a4905a6361/internal/services/servicebus/resources/servicebus_queue_authorization_rule/r_read.go#L49) | queue 規則の `listkeys/action` | 規則の権利に従う。 |
| `azurerm_servicebus_namespace_authorization_rule` | [同様の `Read` と `NamespacesListKeys`](https://github.com/hashicorp/terraform-provider-azurerm/blob/0c50f4d4a0b4231c782750824dd031a4905a6361/internal/services/servicebus/resources/servicebus_namespace_authorization_rule/r_read.go#L48) | namespace 規則の `listkeys/action` | namespace 内の対象に及ぶ。 |

[Microsoft の SAS 説明](https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-sas)は `Send` がメッセージ送信、`Manage` がエンティティ管理を許し、`Manage` は `Send` と `Listen` を含むと明記する。したがって `listkeys/action` は Azure RBAC で `write` と名付けられた action ではないが、**書込み可能な資格情報を取得できる権限**になり得る。PR の `plan` に与えれば、PR 作者が変更できる Terraform コードが同じ API を使ってキーを取得できる。provider は取得したキーを resource state にも設定するため、state の機密管理も必要。

成立条件は、既存の authorization rule を Terraform resource として管理し、通常の refresh を行い、その rule に `Send` または `Manage` があり、Service Bus namespace の SAS 認証が有効なこと。[SAS 認証を無効化](https://learn.microsoft.com/en-us/azure/service-bus-messaging/disable-local-authentication)すれば取得したキーによるデータ操作はできない。Microsoft は可能なら [Microsoft Entra ID を優先](https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-sas)するよう案内している。

## 実環境で確かめること

検証用 Service Bus namespace と、`Send` を持つ topic authorization rule を作成し、AzureRM provider の版を固定する。同じ state を読む2つの主体を用意する。A は対象の Reader、B は Reader に当該 `listkeys/action` のみを追加する。API の ListKeys と `terraform plan -refresh=true` を各主体で比較し、HTTP status、plan の成否、呼ばれた API を記録する。キー値や接続文字列は出力・保存せず、メッセージ送信の実演もダミー topic だけで行う。現環境の Azure CLI は未ログインで、この比較はまだ行えていない。

## 他の候補との比較

実際の Web サービスに近い例は `azurerm_container_app`。AzureRM **v5.16.0** の [`Read`](https://github.com/hashicorp/terraform-provider-azurerm/blob/v5.16.0/internal/services/containerapps/resources/container_app/r_read.go) は `ListSecrets` を無条件で呼び、失敗をエラーにする。[Microsoft は `Microsoft.App/containerApps/listSecrets/action` が平文の secret 値を返す](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)と説明する。Web アプリの Container App secret に Service Bus の SAS 接続文字列を直接保存すると、**plan を通す権限でその接続文字列を取得できる**。この構成を `examples/azure-web-servicebus/` に用意した。Key Vault 参照を使う構成では ListSecrets 応答と危険の範囲を別途確認する。

`azurerm_container_app_job` の [`Read`](https://github.com/hashicorp/terraform-provider-azurerm/blob/0c50f4d4a0b4231c782750824dd031a4905a6361/internal/services/containerapps/resources/container_app_job/r_read.go) も `ListSecrets` を無条件で呼び、失敗時に plan を止める。ただし secret が本番書込み資格情報かは構成次第。Azure Storage Account resource の現行 `Read` は ListKeys の 401/403 を許容するため、通常の plan にキー取得が必須という例にはしない。AWS Glue `GetJob` / `iam:PassRole` は追加認可の必須性を立証できていない。GCP・OCI からも同じ強さの候補は得られていない。

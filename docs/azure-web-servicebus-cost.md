# Azure Web + Service Bus 検証費用の試算

2026-12-20 時点。Japan East、USD、通常の従量課金の公開単価で試算。実請求は契約・為替・税・同一サブスクリプションの他の利用量で変わる。`examples/azure-web-servicebus/` は Container Apps Consumption（0.25 vCPU、0.5 GiB、最小0・最大1レプリカ）、Service Bus Basic queue、公開コンテナイメージを使用する。実機の権限検証では Microsoft 公開サンプルイメージを使い、注文 API の公開時は GHCR を想定する。

単価は [Azure Retail Prices API](https://prices.azure.com/api/retail/prices) の `serviceName eq 'Service Bus'` / `serviceName eq 'Azure Container Apps'`、`armRegionName eq 'japaneast'`、`priceType eq 'Consumption'` で取得した。

| 項目 | Japan East の公開単価 | このサンプルでの扱い |
| --- | ---: | --- |
| Service Bus Basic messaging operations | $0.05 / 100万操作 | queue への送信100回/日なら30日で3,000操作、計算上 **$0.00015**。受信・再試行・管理操作は別に加算。 |
| Container Apps active vCPU | $0.000024 / vCPU秒 | 0.25 vCPU の実稼働時間に課金。 |
| Container Apps active memory | $0.000003 / GiB秒 | 0.5 GiB の実稼働時間に課金。 |
| Container Apps HTTP request | $0.40 / 100万件 | 100件/日なら30日で3,000件。 |
| Service Bus Standard base（topic が必要な場合） | $0.013441 / 時間 | Basic queue 版には不要。24時間約$0.32、7日約$2.26、30日約$9.68。月額 meter の約$10と同じ基本料であり、二重加算しない。 |

[Container Apps の月間無料枠](https://learn.microsoft.com/en-us/azure/container-apps/billing)はサブスクリプションごとに 180,000 vCPU秒、360,000 GiB秒、200万 HTTP リクエスト。最小レプリカ0なら停止時のリソース料金はない。一方、[既定の scale down は約300秒のクールダウン](https://learn.microsoft.com/en-us/azure/container-apps/scale-app)があるため、1リクエストを2秒だけ課金すると考えるのは楽観的。

| 30日間の Container Apps 稼働仮定 | 無料枠が未使用の場合の概算 |
| --- | ---: |
| 100回/日、毎回2秒だけ稼働 | $0 |
| 100回/日、各回の後に合計300秒稼働 | 約 $1.35 |
| 100回/日、各回の後に合計600秒稼働 | 約 $8.10 |
| 1レプリカが30日間ずっと active | 約 $14.04 |

上表は時間が重ならない100回/日のリクエストを仮定した単純モデル。300秒・600秒の行は実際の請求を保証しない。無料枠を別の Container Apps で使い切っている場合、1レプリカが30日 active なら約 **$19.44**。短期の1日・7日では、無料枠が十分残っていれば1レプリカが常時 active でも枠内に収まる。

この検証の概算は、**短時間ならほぼ $0、30日放置すると Container Apps の稼働状況により数ドルから十数ドル程度**。Service Bus Basic のメッセージ料金は低頻度ならごく小さい。topic が必要な Standard 構成は約 $10/月の基本料を別途見る。[Service Bus の tier と料金](https://azure.microsoft.com/en-us/pricing/details/service-bus/)、[Container Apps の料金](https://azure.microsoft.com/en-us/pricing/details/container-apps/)。

Log Analytics は設定せず、アプリログはストリームのみ。実機では Microsoft 公開イメージを使い、注文 API は公開 GHCR を想定するため、Azure Container Registry の固定費は計上しない。[公開 GitHub Packages は無料](https://docs.github.com/en/billing/concepts/product-billing/github-packages)。ネットワーク送信、追加の Azure Monitor、Private Endpoint、別サービス、GitHub 側の有料利用は上表に含まない。検証後に Terraform で削除する。

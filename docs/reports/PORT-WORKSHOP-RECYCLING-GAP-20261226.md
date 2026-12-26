# シェアサイクル公式ポートとDIY教室・回収条件の根拠再調査（2026-12-26 15:23 JST）

固定対象：157店舗、1,867行×17項目＝31,739欄。

|区分|直前|今回|差|
|---|---:|---:|---:|
|根拠不足|13,130|12,908|-222|
|個店の根拠|4,377|4,407|+30|
|共通・その他の限定根拠|14,161|14,353|+192|
|料金マーカーのみ|71|71|0|

当初23,680欄から10,772欄減。条件を推測で埋めず、店舗固有とチェーン共通を分離した。

## 実際の新資料と差分

- **シェアサイクル21欄**：ドコモ・バイクシェア7ポートとHELLO CYCLING14ポートの運営事業者公式公開GBFSを取得。コーナン設置店一覧と店舗座標・名称、ポートIDを照合し、収容枠（空き台数ではない）を記録。未記載の設備4欄と設置店17店の店舗訪問と帰路貸出を組み合わせる公式案内を追加。本山の住所表記は提供者6-6-2、店舗6-6-27と異なるため同名設置案内・約60mの座標近接と差異を併記、入口の厳密位置や料金は未確定。近江八幡の提供者は特定できず。
- **コーナン木材カット98欄**：全掲載店舗に、[公式木材カット案内](https://contents.kohnan-eshop.com/service-wood-cutting/)がDIY初心者・経験者を対象と明示する共通条件を反映。多肥店の開店コラムには一般客・職人双方の利用を明示。年齢・資格等の独自制限は未確認。
- **DCM DIY教室48欄、工作室32欄**：店舗側が材料と道具を準備する講座、持込材料・道具や個別カスタマイズ制限、同一店に別途掲載される工作室との使い分けを反映。通常型12店は購入後その場で受付して加工する公式案内、2026年11月1日改定PDFの2時間・同時電動工具2台・預かり配送なしを確認。セルフ型には通常工房PDFを転用せず、当日枠・時間制限は未確認。講座と工作室は別サービスでセット契約や連続利用を保証しない。
- **資源回収14欄**：公式回収主体が直接BOXへ投入する方式を明示する岐南・瑞穂の古着・古紙、日程時間を問わず利用案内する大東紙業の豊橋汐田橋店古紙、DCM宇和島北店の家庭向け廃食用油BOX。個別の満杯・臨時停止、業務用資源受付は不明。
- **その他9欄**：コーナン公式開店コラム44ページ取得（1～44、45～50は404）。松戸五香店のサイクルカウンター、イオンタウン防府店の工房窓口、京葉船橋インター店のLIXIL・浴室展示・SANEI水栓体験のリフォーム相談を追加。須磨インター店の加工制限は既知欄に個店根拠を付記。ハッピーベル公式の松戸五香・京葉船橋インターの営業時間、松戸五香の電話相談窓口を追加。ペット短時間預かり固有の最終受付・予約・料金、運営登録法人と店舗のブランド名を混同しない。

## 出典

- [コーナン公式設置店舗一覧](https://www.hc-kohnan.com/service/stores/cycle_shere/)
- [ドコモ・バイクシェア GBFS](https://ckan.odpt.org/dataset/c_bikeshare_gbfs-d-nationwide-bikeshare) © 株式会社ドコモ・バイクシェア / 公共交通オープンデータ協議会、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja)。[データ](https://api-public.odpt.org/api/v4/gbfs/docomo-cycle/station_information.json)を取得し個店名・座標・収容枠を抽出加工。
- [OpenStreet HELLO CYCLING GBFS](https://ckan.odpt.org/dataset/c_bikeshare_gbfs-openstreet) © OpenStreet株式会社 / 公共交通オープンデータ協議会、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja) を選択。[データ](https://api-public.odpt.org/api/v4/gbfs/hellocycling/station_information.json)から個店名・座標・収容枠を抽出加工。
- [DCM公式DIY教室・工作室の使い分け](https://www.dcm-hc.co.jp/kurashimade/c_useful/20250718103710.html)、[DCM DIY倶楽部FAQ](https://dcm-diyclub.com/about_diy_lesson)、[工作室公式案内](https://www.dcm-hc.co.jp/service/diy_workshop/)、[2026年11月版の通常工作室注意事項PDF](https://www.dcm-hc.co.jp/pdf/service/diy_workshop/20261101.pdf)。
- [エコファミリー](https://ecofamily.jp/)、[大東紙業](https://www.daito-shigyo.co.jp/guide/city_waste_paper)、[DCM廃油・古着](https://www.dcm-hc.co.jp/service/recovery/)。

## 未解決・次回

ダイキアクシス現行廃油ページは403、岐南町2026-01 PDF取得404、豊田21個別回収主体なし、コーナン免税カウンター個店条件なし、NOLL旧利用ガイド503、Kowa個店の宿泊案内を短時間料金に転用不可。公開の印刷写真機運営会社の新一致例なし。44件のコラムを再探索せず、未着手の公式提供者・店舗固有文書を次に進める。main、本番、noindexは変更しない。

検証: 66テスト合格、生成物の再現性確認、公開候補338 HTML・85,311リンク・エラー0・indexable 0。

# 2026-12-27 AI検索・SEOと情報源利用の両立
## 実装
- 157店舗・56目的・8個別質問、8,792判定、1,867条件行、根拠付き21,606欄と公開対象根拠不足7,561欄は維持。以前の公開対象外2,572欄を確認済みにしない。
- 調査用の元記録（store-detail-additions-20261226.json）と157店舗のraw_detail_recordsを配信対象から除外。内部原本は保持。店舗・目的別の221 JSONに独自判定・条件・料金例348件・出典を維持し、出典識別情報を独立した参照カタログにした。URL、確認日、資料タイトル、取得種別、既存のハッシュ情報を保持。原文・画像・原表を公開するための仕組みではない。
- 157店舗に目的別の短い回答を追加。142店舗に個店条件の参照根拠付き例を追加できた。56目的について地域別根拠付き候補数または未確認の説明を追加。31目的に地域別候補の集計あり。地域全店・最寄り・品質・予約成立を示さない。
- HTML・JSON・CSVの引用元リンク等を版ごとに抽出。269ホスト、1,794 URL（URL断片を除いた機械抽出。許諾が必要な件数ではない）。全参照ホストの利用・引用の区分、規約の適用、審査記録と公開物のハッシュを確認できない場合は公開しない。審査は自動承認しない。Vercel本番ビルドの未承認状態を拒否。
- OAI-SearchBotを明示許可、GPTBotとの区分を保持。すべてnoindexのレビュー版。検索登録・AI引用は未検証。
## 引用・事実整理の運用
原文が必要な引用は独自分析と区別し、必要性・正当な範囲・出所を確認する（固定文字数で合法とは判断しない）。事実のみの独自分析、参照リンクのみ、著作物の引用、許諾された利用は別々に評価する。元の記録を公開しないだけで取得・複製・契約の法的問題が消えるわけではない。
DCM公式規約、DCM DIY倶楽部規約、コーナン通販規約、コーナンTips規約を優先審査。コーナン店舗検索・企業サイトの規約は通販規約と同一と決めつけない。掲載元の利用条件が特定できない場合、必要なら使用範囲を確認し、根拠の許諾や再調査で解決する。無断で外部連絡せず、許諾を得たと表示しない。
### 公式資料
- Google: https://developers.google.com/search/docs/fundamentals/ai-optimization-guide
- Google: https://developers.google.com/search/docs/fundamentals/creating-helpful-content
- OpenAI: https://developers.openai.com/api/docs/bots
- 著作権法: https://laws.e-gov.go.jp/law/345AC0000000048
- 文化庁: https://www.bunka.go.jp/seisaku/bunka_gyosei/kibankyoka/faq/index.html
- DCM: https://www.dcm-hc.co.jp/terms/
- DCM DIY倶楽部: https://dcm-diyclub.com/kiyaku
- コーナン通販: https://www.kohnan-eshop.com/shop/pages/kiyaku.aspx
- コーナンTips: https://contents.kohnan-eshop.com/termsofservice/
## 検証
レビュー版340 HTML・600ファイル、内部リンク87,257件、欠落0。localhost HEAD 600件200、入口・代表店舗・代表目的・robotsの3検索UAのGET本文は同一。配信物合計115,582,651→97,900,768 bytes（およそ15.3%削減）。公開ポリシー未承認・個別情報源の権利審査未完了のため本番更新は行わない。法的な適法性確定や実AI検索の表示保証ではない。

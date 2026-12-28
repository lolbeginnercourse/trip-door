"""Conservative store-level analyses over the existing, cited projection.

A statement is evidence of the described condition, not a promise of live
availability. Missing evidence never becomes a negative. Comparisons retain
all source conditions and never rank stores from incomparable tariffs.
"""
from collections import defaultdict, Counter
from itertools import combinations
import re, unicodedata
from tools.build_purpose_analysis import E
from tools.expansion100_topics import TOPICS, area, slug_label, clean_public
from tools.expansion_research import CONDITION_LABELS

DIRECT={'store_specific','store_specific_official_directory','co_located_facility','explicit_non_offering'}
POS={'確認済み','条件付き'}
TEMP=r'期間限定|キャンペーン|年末年始|イベント期間|告知時点|取得日限定|取得日時点|確認日限定|休止期間'
def norm(v):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',v)).replace('，',',')
def stable(r):
    return r['scope'] in DIRECT and r['status'] in POS|{'利用不可'} and not re.search(TEMP,r['value']+' '+r.get('qualifier','')) and bool(r.get('url')) and bool(r.get('date'))
# Scenarios match a specific service label, field and exact explicit wording.
# No broad inference from keywords such as "猫" or "無料" on their own.
# (topic, title, label regex, fields, supporting regex, restriction regex)
SCENARIOS={
 'wood-bring':('wood','購入店を問わず木材を持ち込む',r'木材|資材加工|木工',('carry_in','prohibited','purchase_condition'),r'(?:他店購入|持[ち]?込(?:み)?木材|持[ち]?込(?:み)?品).{0,18}(?:可[能。]|対応|受付)',r'(?:持[ち]?込(?:み)?(?:木材|品)?(?:は|が)?(?:不可|禁止|お断り)|(?:当店|店舗)購入品(?:のみ|に限))'),
 'wood-own':('wood','購入品の加工受付条件',r'木材|資材加工|木工',('carry_in','purchase_condition','procedure'),r'(?:購入|お買い上げ).{0,23}(?:加工|カット|切断)',r'(?:加工|カット|切断)(?:不可|非対応)'),
 'truck-free':('truck','無料の貸出時間が設定されている',r'トラック',('fee','fee_scope','quantities'),r'無料(?:貸出|利用|で貸|時間|サービス)|(?:分|時間).{0,4}無料',r'無料(?:対象外|ではない)|有料のみ'),
 'truck-member':('truck','会員条件のあるトラック貸出',r'トラック',('eligible_user','purchase_condition'),r'(?:カード|会員).{0,8}(?:限定|のみ|が必要|必須)',r'会員登録不要|非会員(?:も|でも)利用可'),
 'tool-bring':('tool-rental','工具を借りる際の本人確認',r'工具|機械レンタル',('eligible_user','bring_items','procedure','reservation'),r'(?:本人確認|身分証|運転免許証).{0,12}(?:必要|提示|持参|確認)',r'本人確認不要'),
 'hotel-cat':('pet-hotel','猫の預かりが対象',r'ペットホテル|ドッグホテル|猫.*ホテル|ペット.*一時預かり',('eligible_user','carry_in'),r'犬[・、と及び/／]猫(?:の預かり|が対象|を預か|の宿泊)|猫(?:の預かり|も対象|も可|を預か)',r'犬(?:のみ|専用|限定)|猫(?:の預かり|の宿泊)?(?:は|が)?(?:不可|対象外|非対応)'),
 'hotel-cat-night':('pet-hotel','猫の宿泊料金・宿泊対象',r'ペットホテル|ドッグホテル|猫.*ホテル',('fee','eligible_user','quantities','prohibited'),r'猫(?:用|の)?.{0,12}(?:1泊|一泊).{0,14}(?:円|料金|プラン)|(?:1泊|一泊).{0,95}猫.{0,12}(?:円|用)|犬[・、]猫の一時預かり・宿泊',r'猫.{0,10}(?:宿泊不可|宿泊対象外)|大型犬・猫不可'),
 'hotel-large-dog':('pet-hotel','大型犬の宿泊・体格条件',r'ペットホテル|ドッグホテル|犬.*ホテル',('eligible_user','prohibited','quantities','fee'),r'大型犬(?:も|の)?(?:宿泊可|預かり可|対象)|(?:1泊|宿泊).{0,85}大型犬.{0,12}円',r'大型犬(?:・猫)?(?:の宿泊)?(?:は|が)?不可|体長\d+cm.{0,35}以上.{0,20}(?:できません|不可)'),
 'hotel-age-10':('pet-hotel','10歳の犬を預ける際の年齢条件',r'ペットホテル|ドッグホテル|犬.*ホテル',('eligible_user','prohibited','procedure'),r'原則健康な10歳までの犬|10歳までの健康な犬',r'10歳未満|10歳以上.{0,35}不可|9歳まで|1歳から8歳に限る|10歳以上の高齢犬.{0,40}不可'),
 'hotel-new-online':('pet-hotel','初回の予約方法に関する明示条件',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('reservation','same_day','procedure','eligible_user'),r'初回.{0,12}(?:オンライン|WEB|Web|ネット)予約(?:可|可能)',r'初回.{0,35}(?:電話予約|来店予約)|初回.{0,35}(?:電話|来店).{0,15}予約'),
 'hotel-initial-id':('pet-hotel','初回受付時の身分証・同意書',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('procedure','eligible_user'),r'初回.{0,35}(?:身分証|同意書|規約同意)',r'初回.{0,15}身分証不要'),
 'hotel-first-no-trial':('pet-hotel','初回の試し預かり・練習条件',r'ペットホテル|ドッグホテル|犬.*ホテル',('reservation','same_day','procedure','eligible_user'),r'初回.{0,20}(?:練習|試し預かり)不要',r'初回.{0,45}(?:事前練習|一時預かり練習|試し預かり)|初回・久しぶり.{0,35}事前練習'),
 'hotel-eight-nights':('pet-hotel','8泊以上の連泊条件',r'ペットホテル|ドッグホテル|犬.*ホテル',('quantities','eligible_user','prohibited','procedure'),r'8泊(?:以上)?(?:も|に)?(?:対応|可能)|8泊.{0,8}円',r'8泊以上.{0,70}(?:受付不可|不可)|最大7泊'),
 'hotel-medication':('pet-hotel','宿泊中に投薬が必要な場合',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('eligible_user','carry_in','prohibited','procedure'),r'投薬が必要なら薬と獣医師指示書持参|投薬(?:も|に)?(?:対応|可)',r'(?:服薬中|投薬|要投薬).{0,55}(?:預かり不可|受付不可|は不可)|持病・投薬等.{0,25}不可の場合'),
 'hotel-staff-24h':('pet-hotel','24時間スタッフ常駐の条件',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('service_hours','procedure','equipment'),r'24時間(?:スタッフ|職員).{0,10}常駐|スタッフが24時間常駐',r'24時間体制ではない|夜間スタッフ不在|営業時間外は無人'),
 'hotel-day':('pet-hotel','数時間の日帰り預かり',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('quantities','fee','reservation'),r'一時利用は3時間単位|一時預かりは1時間単位|日帰り.{0,12}円|一時預かり及び1泊以上に対応',r'日帰り(?:不可|非対応)|宿泊のみ'),
 'hotel-night':('pet-hotel','宿泊プランがある',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('fee','quantities','eligible_user','reservation'),r'(?:1泊|一泊|お泊り|宿泊).{0,14}(?:円|以上|プラン|受付|可能|預か|対応)|宿泊料金',r'日帰り(?:のみ|限定)|宿泊(?:不可|非対応)'),
 'hotel-sameday':('pet-hotel','当日予約の受付条件',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('same_day','reservation'),r'当日予約(?:も|は|が)?(?:可[能。]|受付)',r'当日(?:予約|預かり)(?:は|が)?(?:不可|非対応)|前日までの予約'),
 'hotel-vaccine':('pet-hotel','予防接種・証明書の条件',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('eligible_user','bring_items','prohibited'),r'(?:ワクチン|狂犬病).{0,35}(?:済み|証明書|必要|必須|提示|のみ)',r'(?:ワクチン|狂犬病).{0,15}不要'),
 'hotel-food':('pet-hotel','普段の食事・フードを持参',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル',('carry_in','bring_items'),r'(?:フード|食事|ごはん).{0,35}(?:持参可|持参を案内|持参ください|持参が必要|持参必須|持ち込み可)',r'(?:フード|食事).{0,10}(?:持参不可|持込不可)'),
 'wash-self':('pet-groom','飼い主が自分で洗う設備',r'セルフウォッシュ',('carry_in','equipment','worker','eligible_user'),r'飼い主.{0,20}(?:洗う|洗浄)|セルフ(?:設備|洗浄|シャンプー)|自分で.{0,12}(?:洗|シャンプー)',r'スタッフ(?:のみ|専用)'),
 'wash-tools':('pet-groom','シャンプーや道具の持参条件',r'セルフウォッシュ',('carry_in','bring_items'),r'(?:シャンプー|タオル|ブラシ).{0,40}(?:持参|持込)',r'(?:シャンプー|タオル).{0,15}(?:持参不可|持込不可)'),
 'bag-reservation':('luggage','事前予約なしの手荷物預かり',r'手荷物.*預かり|クローク',('reservation','same_day'),r'事前予約なしで利用可能|予約がなくても.{0,20}(?:持込可能|受付)|予約不要',r'完全予約制|事前予約(?:が必要|必須)'),
 'bag-day':('luggage','当日に引き取る手荷物預かり',r'手荷物.*預かり|クローク',('same_day','quantities','service_hours'),r'当日預け.{0,40}当日.{0,20}返却|当日中.{0,15}(?:引取|受取|返却)',r'当日(?:引取|返却)(?:不可|非対応)'),
 'bag-cold':('luggage','冷蔵品・冷凍品の取扱条件',r'手荷物.*預かり|クローク',('carry_in','prohibited'),r'(?:冷蔵品|冷凍品).{0,20}(?:預かり可|受付可|対応)',r'(?:冷蔵品|冷凍品|生鮮品).{0,12}(?:不可|禁止|対象外)'),
 'bag-big':('luggage','大型の荷物やスポーツ用品を預ける',r'手荷物.*預かり|クローク',('carry_in','quantities'),r'(?:ゴルフバッグ|スキー用品|サーフボード).{0,45}(?:対象|預か|受付)',r'(?:ゴルフバッグ|スキー用品|サーフボード).{0,15}(?:不可|対象外)'),
 'delivery-dispatch':('luggage-delivery','発送・ホテルへの配送受付',r'手荷物.*配送|ホテル.*配送|らくちん便',('delivery','service_hours','procedure'),r'発送受付|空港発|空港.*ホテル.*配送|ホテル.*発送',r'受取専用|受け取り専用|発送不可|発送受付なし'),
 'tire-bring':('tire','持込タイヤの交換・取付',r'タイヤ.*(?:交換|脱着|組み換え|取付)',('carry_in','eligible_user','prohibited'),r'持込取付.{0,20}(?:掲載|対象|対応)|他店購入.{0,15}(?:対応|受付)|ネット通販.{0,25}購入品にも対応',r'持[ち]?込(?:み)?(?:タイヤ|品)?(?:は|が)?(?:不可|禁止)|当店購入品のみ'),
 'tire-one':('tire','タイヤ1本単位の作業',r'タイヤ.*(?:交換|脱着|組み換え|取付)',('quantities','fee_scope','fee'),r'1本から対応|1本単位|1本あたり|1本につき',r'4本セットのみ|1本(?:は|の作業は)?不可'),
 'tire-import':('tire','輸入車の作業条件',r'タイヤ.*(?:交換|脱着|組み換え|取付)',('prohibited','eligible_user','carry_in'),r'輸入車(?:も|に)?(?:対応|可[能。])',r'輸入車(?:の作業)?(?:は|が)?(?:不可|非対応|対象外)'),
 'photo-today':('photo','当日のスピード現像',r'フィルム.*現像|写真プリント|写真印刷',('same_day','eligible_user'),r'当日スピード現像の対象|当日店頭仕上げが対象|当日仕上げ(?:可[能。]|対応)',r'当日仕上げ(?:は|が)?(?:不可|非対応)'),
 'photo-film':('photo','35mmカラーネガの店頭現像',r'フィルム.*現像',('carry_in','eligible_user'),r'35mm.{0,50}(?:カラーネガ|フィルム).{0,25}(?:対象|現像|受付)',r'35mm.{0,10}(?:不可|対象外)'),
 'photo-half':('photo','ハーフサイズフィルムの転送料金単位',r'フィルム.*現像',('quantities','fee_scope','fee'),r'ハーフサイズ.{0,55}2本分の料金',r'ハーフサイズ.{0,20}(?:不可|対象外)'),
 'sew-book':('sewing','ソーイング体験の事前予約',r'ソーイング|手芸教室|芸術学院',('reservation','same_day'),r'体験(?:レッスン)?(?:は)?事前予約制|体験.{0,10}予約(?:が必要|必須)',r'体験.{0,10}予約不要'),
 'sew-start':('sewing','初心者のソーイング体験',r'ソーイング|手芸教室|芸術学院',('eligible_user','procedure'),r'初心者(?:から|も|向け|対象)',r'初心者(?:不可|対象外)'),
 'bike-puncture':('bike','パンク修理の受付',r'自転車.*修理|パンク修理',('carry_in','fee','equipment','procedure'),r'パンク修理(?!不可|非対応)',r'パンク修理(?:不可|非対応)'),
 'storage-inspect':('bike-storage','バイク収納契約前の内覧',r'バイク収納|バイク.*保管|バイクガレージ',('reservation','procedure'),r'(?:契約前|契約前の現地)内覧(?:が|は)?必要',r'契約前内覧不要'),
 'storage-repair':('bike-storage','収納場所での洗車・修理制限',r'バイク収納|バイク.*保管|バイクガレージ',('prohibited',),r'洗車・修理(?:可|可能)',r'洗車・修理.{0,90}禁止'),
 'clean-visit':('housecleaning','業者が自宅へ訪問する方式',r'ハウスクリーニング|エアコン.*クリーニング',('carry_in','procedure','worker','delivery'),r'(?:指定業者|スタッフ).{0,15}訪問|訪問清掃',r'訪問(?:不可|非対応)'),
 'clean-old':('housecleaning','古いエアコンの受付制限',r'ハウスクリーニング|エアコン.*クリーニング',('prohibited','eligible_user'),r'製造8年以上.{0,20}受付可',r'製造8年以上.{0,55}受付不可'),
 'phone-water':('phone','対象端末の防水検査',r'スマートフォン修理|スマホ修理|iPhone修理|Google Pixel修理|店頭修理受付',('equipment','procedure','prohibited'),r'防水性能検査を実施|防水検査機',r'防水検査(?:は|が)?(?:対象外|不可)'),

 'event-free-estimate':('event','イベント見積りの無料案内',r'イベント.*(?:企画|設営|レンタル|相談)',('fee',),r'見積(?:り|もり)?無料|無料見積',r'見積(?:り|もり)?有料'),
 'event-one':('event','備品1点からの相談',r'イベント.*(?:企画|設営|レンタル|相談)',('quantities','eligible_user'),r'1点のみでも問い合わせ可|テーブル1台・椅子1脚から|1点から.{0,12}(?:相談|受付)',r'1点(?:のみ|では)(?:不可|受付不可)'),
 'event-own':('event','顧客所有機材の設置条件',r'イベント.*(?:企画|設営|レンタル|相談)',('carry_in','prohibited'),r'顧客所有機材の設置(?:も|は)?(?:可[能。]|対応)',r'(?:顧客|利用者)所有.{0,30}(?:設置|設営).{0,15}(?:対象外|不可|受け付けない)'),
 'event-cancel':('event','レンタル品の貸出後キャンセル',r'イベント.*(?:企画|設営|レンタル|相談)',('prohibited','fee'),r'貸出後のキャンセル(?:も|は)?可[能。]',r'貸出後のキャンセル.{0,25}(?:不可|できない)'),
 'beads-book':('accessory-workshop','講習会の予約・受付締切',r'講習会|ワークショップ',('reservation','same_day'),r'予約受付あり|事前予約(?:可|制)|開催日前日までの受付',r'当日申込の受付なし|当日申込(?:不可|非対応)'),
 'beads-tools':('accessory-workshop','掲載講習回の工具持参条件',r'講習会|ワークショップ',('carry_in','bring_items'),r'必要工具の持参|工具.{0,12}持参',r'工具の持参不要'),
 'cowork-dropin':('coworking','当日ドロップインの条件',r'アクセアカフェ|時間貸し個室',('same_day','reservation'),r'ドロップイン当日利用は.{0,30}可能|当日ドロップイン.{0,20}可',r'ドロップイン(?:不可|非対応)'),
 'cowork-food':('coworking','飲食物・アルコール持込み条件',r'アクセアカフェ|時間貸し個室',('carry_in','prohibited'),r'飲食物の持[ち]?込(?:み)?可',r'アルコール.{0,20}(?:不可|禁止)'),
 'cowork-room':('coworking','個室・テレワークブースの予約条件',r'アクセアカフェ|時間貸し個室',('reservation','same_day'),r'個室テレワークブースは予約制|個室.{0,15}前日予約',r'個室予約不可'),
 'cowork-minor':('coworking','18歳未満の利用条件',r'アクセアカフェ|時間貸し個室',('eligible_user','prohibited'),r'18歳未満.{0,20}保護者同伴',r'18歳未満.{0,10}利用不可'),
 'embroidery-own':('embroidery','他店購入品・ネット購入品への刺繍',r'刺繍|刺しゅう|名入れ',('carry_in','prohibited','purchase_condition'),r'他店.{0,15}(?:購入品|持込).{0,20}(?:可[能。]|対応)',r'(?:他店・ネット購入品|他店購入品|ネット購入品).{0,60}(?:不可|対象外)'),
 'embroidery-art':('embroidery','持参イラストの刺繍',r'刺繍|刺しゅう|名入れ',('carry_in','quantities','prohibited'),r'持参イラストによる刺繍も案内|手描きのイラストも持参可能',r'手描きイラスト.{0,12}(?:不可|非対応)'),
 'embroidery-lead':('embroidery','オリジナル図柄の仕上げ期間',r'刺繍|刺しゅう|名入れ',('quantities','same_day','procedure'),r'オリジナル図柄は仕上げまで.{0,20}(?:日|週間)',r'オリジナル図柄.{0,12}(?:即日不可|当日不可)'),
 'reuse-book':('reuse-dropoff','予約なしの不要品持込み',r'不要品持ち込み|不要品回収窓口',('reservation','same_day'),r'予約不要|事前予約なしで.{0,20}持込',r'完全予約制|事前予約必須'),
 'buy-fee':('used','買取査定手数料の無料案内',r'買取サロン|店頭買取|中古買取',('fee','fee_scope'),r'査定.{0,30}手数料は無料|査定無料',r'査定料.{0,6}有料'),
 'buy-age':('used','20歳未満の買取利用制限',r'買取サロン|店頭買取|中古買取',('eligible_user','prohibited'),r'20歳未満.{0,15}利用可[能。]',r'20歳未満.{0,10}利用不可'),
 'buy-walkin':('used','予約なしでの買取受付',r'買取サロン|店頭買取|中古買取',('same_day','reservation'),r'予約なしでも受付可能|予約不要',r'完全予約制|来店予約必須'),
 'wash-bedding':('laundry','布団の乾燥条件',r'乾燥機専用|セルフランドリー|コインランドリー',('carry_in','prohibited'),r'布団.{0,10}乾燥可能',r'布団.{0,12}乾燥不可'),
 'wash-delicate':('laundry','乾燥機の素材・品物制限',r'乾燥機専用|セルフランドリー|コインランドリー',('prohibited','carry_in'),r'毛・革製品.{0,10}乾燥可能',r'毛・革製品.{0,75}乾燥不可|ペット用品は乾燥不可'),
 'fab-training':('fabrication','加工機操作講習の受講条件',r'デジタル工作機器|デジタル加工|レーザーカッター|Fab加工機講習会',('eligible_user','reservation','procedure'),r'操作講習を受講した人|講習受講後|受講後に.{0,16}予約',r'講習不要'),
 'fab-beginners':('fabrication','初心者・手ぶらの体験キット',r'Fab体験キット',('eligible_user','carry_in'),r'初心者可|手ぶらで参加可',r'初心者不可|材料持参必須'),
 'chopstick-beginner':('chopstick','初心者・家族の箸作り参加',r'箸(?:作り|づくり)体験',('eligible_user',),r'初心者.{0,20}参加が可能|初心者参加可',r'初心者不可'),
 'clinic-book':('pet-clinic','予約なし診察の条件',r'動物病院|動物クリニック',('same_day','reservation'),r'予約なしでも診察(?:可|可能)',r'完全予約制|予約なし不可'),
 'dogrun-small':('dog-run','一般開放日の対象犬種・大きさ',r'ドッグラン',('eligible_user','prohibited'),r'一般開放日は原則小型犬|中型犬も利用できる日',r'大型犬.{0,10}(?:不可|対象外)'),
 'photo-id-bg':('id-photo','証明写真の背景色変更条件',r'スタジオ.*証明写真|一般証明写真',('prohibited','procedure'),r'背景色.{0,20}変更.{0,10}撮影時のみ',r'撮影後の背景色変更.{0,15}(?:受け付けない|不可|案内ではない)'),
 'photo-id-units':('id-photo','証明写真のプリント枚数',r'スタジオ.*証明写真|一般証明写真',('quantities','fee_scope'),r'(?:4枚|2枚)1組',r'1枚のみ受付不可'),
 'wrap-entry':('wrapping','ラッピング入門講座の参加条件',r'ラッピング講習会|ラッピング自習室',('eligible_user','reservation'),r'初心者参加可|男性も参加可能|開催日を選択し事前申し込み',r'初心者不可'),
 'copy-paper':('copy','持参原稿・用紙の条件',r'セルフコピー|^コピー$',('carry_in','prohibited'),r'原稿.{0,20}持参',r'コピー用紙.{0,10}持込利用不可|持込コピー用紙.{0,20}不可'),
 'clothes-bring':('clothes-repair','衣類の現物持込みによるお直し',r'衣類お直し|パンツ裾上げ|作業ズボン裾上げ',('carry_in','prohibited'),r'現物を店頭に持参|お直し品を持参',r'素材やデザイン.{0,40}お直し不可'),
 'bike-visit':('bike','出張修理の対応地域・費用',r'出張修理受付',('eligible_user','fee','prohibited'),r'富士市内.{0,20}片道20分以内|出張費片道',r'対象エリア外.{0,20}出張修理は行わない'),
 'water-bottle':('water','マイボトルでの給水',r'^給水$',('carry_in','eligible_user','fee'),r'マイボトルで給水|誰でも利用できる|^無料。?$',r'マイボトル.{0,10}不可'),
  'clothes-outside':('clothes-repair','他店で買ったパンツの裾上げ',r'衣類お直し|パンツ裾上げ|作業ズボン裾上げ',('carry_in','purchase_condition','prohibited'),r'購入品を問わず受付|他店購入品.{0,10}(?:受付|可)',r'自店購入品のみ|他店購入品不可'),
 'workshop-time':('workshop-rental','レンタル工房の利用時間・人数',r'レンタル工房|制作スペース|アトリエ',('quantities','eligible_user','reservation'),r'1時間以上30分単位|1枠1名|保護者1名同伴必須',r'個人(?:利用)?不可'),
 'clothes-bedding':('cleaning','布団専門窓口と衣類の受付条件',r'ふとんクリーニング',('prohibited','eligible_user','carry_in'),r'布団持込者を対象|布団専門',r'衣類のクリーニング受付なし'),
 'delivery-area':('luggage-delivery','当日配送の対象地域・受付時間',r'当日手荷物配送|ホテル.*配送',('delivery','eligible_user','service_hours','carry_in'),r'宿泊先限定|鹿児島県本土|ホテル.{0,16}配送',r'対象エリア外.{0,20}(?:不可|対象外)'),
 'copy-duplex':('copy','両面コピー・データ出力の条件',r'セルフコピー|^コピー$',('equipment','prohibited','carry_in'),r'両面コピー(?:可|可能)|USB.{0,10}出力可',r'両面コピー.{0,55}不可|USB・CDからの出力.{0,40}不可'),
 'shoe-heel-quick':('shoe','かかと補修の即日仕上げ例',r'靴.*修理|靴修理',('same_day','quantities','fee'),r'特殊かかと補修は即日15|特殊なかかと補修.{0,20}円',r'かかと補修.{0,12}(?:不可|非対応)'),
 'shoe-sole-limit':('shoe','ソール交換の現物状態による条件',r'靴.*修理|靴修理',('carry_in','prohibited'),r'ソール交換.{0,15}(?:対応|可能)',r'ソール交換.{0,30}修理不可の場合'),
 'umbrella-bone':('bag','傘の骨折れ・骨関節の修理相談',r'傘の修理',('carry_in','fee'),r'骨が折れたり曲がった傘|骨折れ・骨関節.{0,12}円',r'骨折れ.{0,10}修理不可'),
 'umbrella-tip':('bag','傘の露先・ハトメの料金区分',r'傘の修理',('carry_in','fee'),r'露先・ハトメ.{0,10}円|露先や骨関節の破損品',r'露先.{0,10}修理不可'),
 'bag-handle':('bag','バッグの持ち手・ファスナー交換',r'バッグ修理|鞄修理',('carry_in','fee'),r'持ち手交換.{0,15}円|ファスナー交換.{0,15}円',r'ファスナー交換.{0,10}不可'),
 'bag-dropoff':('bag','バッグの持込受付と後日引渡し',r'バッグ修理|鞄修理',('same_day','carry_in'),r'予約なし持込受付可|バッグを店頭へ持参し預ける方式',r'持込受付不可'),
 'catcafe-book':('cat-cafe','猫カフェの来店順・予約方式',r'猫カフェ併設',('reservation','same_day'),r'予約受付なし.{0,10}来店順|予約制ではなく来店順',r'完全予約制|事前予約必須'),
 'catcafe-child':('cat-cafe','中学生未満の同伴条件',r'猫カフェ併設',('eligible_user','prohibited'),r'中学生以上は単独利用可',r'中学生未満は成人の親族と同伴'),
 'catcafe-items':('cat-cafe','外部のおもちゃ・飲食物の持込制限',r'猫カフェ併設',('carry_in','prohibited'),r'外部のおもちゃ.{0,10}持込可',r'外部のおもちゃ・飲食物は持ち込み不可'),
 'pickup-proxy':('online-pickup','代理受取の条件',r'オンライン注文店舗受取|店舗受取り',('eligible_user','prohibited'),r'代理受取可',r'多数の代理受取は不可'),
 'pickup-wait':('online-pickup','商品到着通知と受取日数',r'オンライン注文店舗受取|店舗受取り',('same_day','procedure','reservation'),r'通常4.{0,2}9日程度|受取可能通知を待つ必要',r'通知前の受取不可'),
 'card-seats':('card-play','対戦スペースの公表席数',r'トレカ対戦スペース',('quantities','equipment'),r'最大\d+席|\d+席',r'対戦席利用不可'),
 'uniqlo-bring':('clothes-repair','過去に購入したユニクロ商品の持込',r'RE.UNIQLO STUDIO',('carry_in','eligible_user','prohibited'),r'過去購入したユニクロ商品を持込可|ユニクロ購入品を持つ利用者',r'他社製品.{0,12}不可'),
 'uniqlo-today':('clothes-repair','当日受取と翌日以降の条件',r'RE.UNIQLO STUDIO',('same_day','quantities'),r'当日受取の場合もある',r'混雑や作業内容により翌日以降'),
 'ink-reserve':('notebook','インク調合体験の予約枠',r'インク.*調合注文',('eligible_user','reservation','same_day'),r'1日1人1予約枠まで|店頭・電話予約制|予約枠で当日調合',r'予約なし不可'),
 'notebook-sheets':('notebook','注文ノートの中紙枚数条件',r'ノート.*注文制作',('quantities','fee'),r'リング綴じ10.{0,2}80枚|無線綴じ60枚固定|中紙10枚の場合',r'枚数指定不可'),
 'parking-height':('parking','立体駐車場の車高制限',r'^駐車場$',('prohibited','quantities','equipment'),r'高さ制限なし',r'高さ2\.1mまで'),
 'parking-hours':('parking','24時間の入出庫条件',r'^駐車場$',('same_day','service_hours'),r'24時間入出庫が可能',r'入出庫不可'),
 'name-seal-time':('name-seal','ネーム印30分仕上げの受注条件',r'ネーム印短時間仕上げ',('same_day','procedure','eligible_user'),r'SCネーム印30分仕上げ案内',r'受注・在庫状況により提供不可'),
 'car-wash-self':('car-wash','自分で洗車する屋上設備',r'セルフ洗車',('eligible_user','quantities','equipment'),r'利用者自身で洗車可能|洗車機\d+台',r'セルフ洗車不可'),
 'id-photo-walkin':('id-photo','予約なし撮影と衣装持参の条件',r'スタジオ.*証明写真|一般証明写真',('reservation','carry_in'),r'予約なし撮影にも対応|撮影衣装の持参・着替えは可',r'完全予約制|衣装持参不可'),
 'copy-ownpaper':('copy','コピー用紙の持込と紙種の制限',r'^コピー$|セルフコピー',('carry_in','prohibited'),r'標準的な厚さのコピー用紙を持ち込んで印刷可',r'コピー用紙.{0,10}持込利用不可|厚紙・インクジェット用紙は対象外'),
 'laminate-size':('print','セルフラミネートのA3サイズ条件',r'セルフラミネート',('quantities','carry_in','reservation'),r'A3サイズまでセルフ利用可|セルフサービスは来店予約不要',r'A3.{0,10}利用不可'),
 'dogcafe-accompany':('dog-cafe','愛犬同伴の飲食・休憩',r'ドッグカフェ',('eligible_user','carry_in'),r'愛犬同伴.{0,30}利用可能|犬同伴の飼い主',r'犬同伴不可'),
 'dogrun-book':('dog-run','事前予約・利用枠・登録条件',r'ドッグラン',('reservation','eligible_user','carry_in'),r'事前予約なし|定員5頭|利用条件と登録手続きが必要',r'中学生以下と犬だけの利用は不可'),
 'event-toy-weather':('event','大型遊具の天候・年齢制限',r'大型遊具レンタル',('prohibited','quantities','eligible_user'),r'遊戯者は3.{0,2}10歳|定員6名',r'雨天・強風時に使用不可'),
 'event-toy-rental':('event','大型遊具の基本貸出期間と追加料金',r'大型遊具レンタル',('quantities','fee'),r'1泊2日基本・1日単位の追加料金|1泊2日143,000円',r'追加貸出不可'),
 'clinic-timed':('pet-clinic','午前予約制・午後予約不要の診療窓口',r'動物病院',('reservation','service_hours'),r'午後.{0,25}予約不要',r'午前.{0,25}予約制'),
 'clinic-animals':('pet-clinic','診療対象の動物種',r'動物病院',('eligible_user','carry_in'),r'診療対象は犬・猫|犬、猫の診療|犬猫.{0,20}診察',r'犬猫以外.{0,12}対象外'),
 'screen-bring':('custom-print','シルクスクリーンの素材持込条件',r'シルクスクリーン',('carry_in','reservation'),r'素材持込可|試し印刷を推奨',r'素材持込不可'),
 'print-shirt':('custom-print','完成データと持参Tシャツの扱い',r'即日プリント',('carry_in','prohibited'),r'持参した写真、イラスト等の完成データ',r'持参のTシャツ等は原則非対応'),
 'pc-real':('pc-display','ゲーミングPC実機・機種選びの相談',r'ゲーミングPC実機展示',('equipment','procedure','eligible_user'),r'実機を売場で確認でき|店頭実機を確認し',r'実機展示なし'),
 'frame-size':('framing','額装希望作品の持込最大寸法',r'額装相談',('carry_in','quantities'),r'最大1,500.{0,3}900mm|額装希望の平面作品・立体物',r'額装不可'),
 'frame-guest':('framing','会員ログインなしの額装相談予約',r'額装相談',('eligible_user','reservation'),r'会員ログインせずゲスト予約が可能',r'会員登録必須'),
 'tire-storage-return':('tire','保管タイヤの返却・交換希望日の連絡',r'タイヤ保管',('reservation','carry_in'),r'返却・交換希望日を店舗へ電話|タイヤ持参時に申込受付',r'返却不可'),
 'dogschool-age':('dog-training','犬の幼稚園の年齢・健康条件',r'犬の幼稚園',('eligible_user','carry_in','prohibited'),r'小型犬12歳まで|中・大型犬10歳まで',r'発情中は参加不可'),
 'alignment-time':('alignment','アライメント測定時間・予約条件',r'ホイールアライメント',('quantities','reservation'),r'所要時間60分|事前予約推奨',r'予約不可'),
 'chopstick-child':('chopstick','子供の参加・保護者付き添い条件',r'箸(?:作り|づくり)体験',('eligible_user','prohibited'),r'子供も参加可',r'小学校高学年までは保護者付き添い'),
 'ring-one':('ring-making','自分用の指輪1本の制作・予約枠',r'手作りコース実施店.*指輪作り',('eligible_user','reservation'),r'自身用の指輪を1本作る場合にも利用できる|制作時間帯1組限定',r'単独制作不可'),
 'accessory-tools':('accessory-workshop','本店有料講習の工具持参・予約締切',r'本店有料ワークショップ',('carry_in','reservation'),r'店頭で予約、開催日前日まで受付|自分で準備して持参',r'工具は貸出なし'),
 'accessory-cafe':('accessory-workshop','アトリエカフェで初心者制作・予約条件',r'アクセサリー制作ができるアトリエカフェ',('eligible_user','reservation','same_day'),r'初心者もアクセサリー製作|1オーダーで工具を借りて製作',r'カフェ予約不可'),
 'laundrycafe-only':('laundry-cafe','洗濯利用なしでのカフェ利用',r'^カフェ$|カフェ・クリーニング',('eligible_user','carry_in'),r'洗濯をしない利用者も歓迎|洗濯待ち以外にも散歩途中',r'洗濯利用者限定'),
 'buyer-id':('used','買取依頼の本人確認書類',r'中古買取|買取と店頭販売',('carry_in','eligible_user','procedure'),r'本人確認書類を用意|本人確認書類を持参',r'本人確認書類がない場合.{0,5}不可'),
 'print-poster':('print','ポスター印刷の受付',r'大判.*(?:印刷|出力|コピー)|ポスター印刷',('fee','equipment','procedure'),r'ポスター(?:印刷|出力)(?!不可|非対応)',r'ポスター(?:印刷|出力)(?:不可|非対応)'),
}

# Additional exact questions grounded in existing individual records.
# Qualifiers and source references remain attached to each observation.
SCENARIOS.update({
 'shoe-heel-time':('shoe','女性用特殊かかと補修の時間・料金目安',r'靴.*修理|靴・鞄修理',('fee','same_day'),r'レディース特殊.{0,12}かかと補修',r'かかと補修.{0,12}不可'),
 'shoe-brandstone':('shoe','ブランドストーンのソール交換の持込相談',r'靴.*修理|靴・鞄修理',('reservation','prohibited'),r'ブランドストーンのソール修理は事前予約なし',r'ブランドストーンのソール交換.{0,40}修理不可の場合'),
 'shoe-safe-walk':('shoe','セーフウォーキング両足の料金・時間',r'靴.*修理|靴・鞄修理',('fee','quantities'),r'セーフウォーキング両足',r'セーフウォーキング.{0,10}不可'),
 'bag-zipper':('bag','バッグの持ち手・ファスナー交換の料金例',r'^バッグ修理$',('fee',),r'持ち手交換.{0,20}円.{0,12}ファスナー交換',r'ファスナー交換不可'),
 'bag-dropoff':('bag','バッグを預ける際の持参・引渡し条件',r'^バッグ修理$',('carry_in','same_day','prohibited'),r'バッグを店頭へ持参し預ける|予約なし持込受付可.{0,20}引渡しは後日|バッグの中身等.{0,25}取り除く',r'持込受付不可'),
 'umbrella-parts':('bag','傘の骨・露先・骨関節の補修料金例',r'^傘の修理$',('fee','carry_in'),r'露先・ハトメ|骨が折れたり曲がった傘',r'傘.{0,10}修理不可'),
 'copy-own-paper':('copy','自分の用紙でセルフコピーできる条件',r'^セルフコピー$',('carry_in','purchase_condition','prohibited'),r'持込用紙出力可|適合用紙を自身で用意',r'インクジェット専用用紙不可'),
 'copy-walk-in':('copy','予約なしでセルフコピーできるか',r'^セルフコピー$',('reservation',),r'来店予約不要',r'完全予約制|来店予約必須'),
 'pc-beginner-demo':('pc-display','PCゲーム初心者の実機試用',r'^ゲーミングPC実機展示$',('eligible_user',),r'PCゲーム初心者も対象.{0,70}実機を試用',r'初心者.{0,12}対象外'),
 'clinic-appointment':('pet-clinic','一般診察の予約方式・当日予約',r'動物病院|動物クリニック',('reservation','same_day'),r'一般診察は来院順で予約不要|一般診療・ワクチンは予約なし',r'予約診療のみ|平日は当日予約のみ|完全予約制'),
 'clinic-carrier':('pet-clinic','猫を受診させる際のキャリー条件',r'動物病院|動物クリニック',('carry_in','prohibited'),r'猫.{0,20}(?:キャリー|キャリーバッグ|洗濯ネット)',r'猫.{0,15}診療対象外'),
 'fab-kit-cutoff':('fabrication','体験キットの当日参加とWeb予約締切',r'^Fab体験キット$',('eligible_user','same_day','procedure'),r'空き枠次第で当日参加も可|空き枠がある場合電話・店頭にて受付|開始2時間前までWeb予約',r'当日参加不可'),
 'tire-storage-only':('tire','交換作業なしでタイヤ保管だけを依頼できるか',r'^タイヤ保管$',('carry_in','prohibited'),r'保管のみ(?:も|は)(?:受付可|可能)',r'持参だけの保管申込は対象外|作業を伴わないタイヤ保管のみの受付は行わない'),
 'tire-storage-own':('tire','購入店舗とタイヤ保管の受付条件',r'^タイヤ保管$',('carry_in','purchase_condition'),r'他店購入タイヤ.{0,12}(?:受付可|対応可)',r'当店購入者限定|当店でタイヤを購入した顧客に限定'),
 'tire-storage-pickup':('tire','タイヤの返却場所と自宅配送',r'^タイヤ保管$',('delivery',),r'自宅.{0,12}配送可能',r'自宅等.{0,25}配送(?:は)?不可'),
 'tire-storage-new':('tire','新規タイヤ預け入れ時の予約',r'^タイヤ保管$',('reservation','same_day'),r'新規タイヤ預け入れは事前予約不要|新規タイヤの即日店頭預け入れ可能',r'新規.{0,15}事前予約必須'),
 'groom-age-limit':('pet-groom','犬の大きさによるトリミング年齢上限',r'^トリミング$',('eligible_user',),r'年齢上限は大型犬9歳、中型犬10歳、小型犬12歳',r'高齢犬.{0,12}受付不可'),
 'groom-booking':('pet-groom','トリミングの事前予約方式',r'^トリミング$',('reservation',),r'予約不要',r'完全予約制|事前予約必須'),
 'hotel-check-in':('pet-hotel','チェックインから24時間を1泊と数える条件',r'^ペットホテル$',('service_hours','quantities'),r'チェックインから24時間を1泊として計算',r'24時間.{0,12}1泊の対象外'),
 'hotel-webcam':('pet-hotel','宿泊室のWebカメラ',r'^ペットホテル$',('equipment','procedure'),r'全室ウェブカメラ|宿泊室のWebカメラ視聴用ID',r'カメラ.{0,15}利用不可'),
 'event-owned-setup':('event','依頼者が所有する機材の設置を頼めるか',r'イベント.*設営',('carry_in','prohibited'),r'依頼者所有の機材の設置.{0,12}対応可',r'依頼者所有の機材の設置作業は原則引受対象外'),
 'event-individual':('event','個人の行事・レンタル依頼',r'イベント.*(?:相談|設営|レンタル)',('eligible_user',),r'個人も利用可|一般個人・企業・団体.{0,30}相談対応',r'法人のみ|個人.{0,8}利用不可'),
 'event-initial-id':('event','初回レンタル時の本人確認・支払い',r'イベント.*(?:設営|レンタル)',('eligible_user',),r'初回貸出前に身分証提示・現金払いが基本',r'本人確認不要'),
 'event-return-counter':('event','貸出・返却を行う商品センター',r'イベント.*レンタル',('delivery','prohibited'),r'店頭貸出・返却希望時は仙台商品センター',r'来店貸出・返却は営業センターではなく別所在地'),
 'event-consult-free':('event','イベント相談と見積りの費用',r'イベント相談・見積',('fee',),r'相談・見積・カタログ発送無料',r'相談.{0,12}有料'),
 'luggage-delivery-booking':('luggage-delivery','当日手荷物配送の事前予約',r'^当日手荷物配送$',('reservation',),r'当日手荷物配送は事前予約なしで申し込み可能',r'事前予約必須'),
 'luggage-delivery-cutoff':('luggage-delivery','発送締切に間に合った場合の当日配送',r'^当日手荷物配送$',('same_day',),r'当日発送締切までの受付で同日配送',r'当日配送不可'),
 'leather-care-free':('leather-care','対象革製品の基本ケアにかかる費用',r'^革製品のお手入れ$',('fee',),r'基本のお手入れ無料',r'基本のお手入れ有料'),
 'leather-care-booking':('leather-care','革製品の基本ケアの予約と持参条件',r'^革製品のお手入れ$',('reservation','carry_in'),r'基本のお手入れは予約不要|対象の土屋鞄大人向け皮革製品を店舗スタッフへ持参',r'完全予約制'),
})

# Outputs may be multiple evidence rows for the same branch. A contrary row
# does not become a universal "no": it may have a narrower scope/plan.
def decisions(store,tm):
    out={}
    for key,(topic,title,labpat,fields,yes,no) in SCENARIOS.items():
        labels=tm.get(topic,{}).get('labels',[])
        # A negative may exist in explicit service rows without a positive.
        labs={l for l in store['services'] if re.search(labpat,l) and (l in labels or any(r['status']=='利用不可' for f in store['services'][l].values() for r in f))}
        matches=[]
        for lab in sorted(labs):
            for k in fields:
                for r in store['services'][lab].get(k,[]):
                    if not stable(r):continue
                    txt=norm(r['value'])
                    p=bool(re.search(yes,txt)) and r['status'] in POS
                    n=bool(re.search(no,txt))
                    if not p and not n:continue
                    matches.append((lab,k,r,'both' if p and n else 'limit' if n else 'support'))
        if matches:
            # Prefer a concise independent statement, preserve both kinds.
            group={}
            for m in sorted(matches,key=lambda q:(len(q[2]['value']),q[0],q[1])):
                group.setdefault(m[-1],m)
            out[key]=list(group.values())
    return out

MONEY=re.compile(r'(?<!\d)(\d[\d,]*)円')
def tariff_signature(r):
    """Exact tariff context with prices masked, not a general price parser."""
    if not stable(r) or r['status'] not in POS:return None
    value=norm(r['value'])
    if re.search(r'目安|参考|程度|場合|別料金|要確認|問い合わせ|から|〜|～|以上|以下|未満|下限|税込と税別|キャンペーン',value):
        return None
    amounts=tuple(int(m.replace(',','')) for m in MONEY.findall(value))
    if not amounts or len(amounts)>5:return None
    # Retain entire context, including quantity, duration, tax, eligibility.
    return (MONEY.sub('【金額】円',value),norm(r.get('qualifier','')),r['scope'],r['status']),amounts
def comparable_fee(a,b):
    x,y=tariff_signature(a),tariff_signature(b)
    return bool(x and y and x[0]==y[0] and x[1]!=y[1])
def service_kind(topic,label):
    # Exact labels are always the first basis. For known broad topics only
    # narrowly equivalent variants qualify, not all results in the topic.
    groups={
      'pet-groom':[(r'セルフウォッシュ','セルフウォッシュ'),(r'トリミング','トリミング')],
      'tire':[(r'保管','タイヤ保管'),(r'組み換え','組み換え'),(r'ホイール.*脱着','ホイール脱着')],
      'luggage':[(r'手荷物.*預かり','手荷物預かり')],
      'bike':[(r'パンク修理','パンク修理'),(r'自転車.*修理','自転車修理')],
      'truck':[(r'軽トラック','軽トラック貸出'),(r'^トラック貸出$','トラック貸出')],
      'shoe':[(r'靴.*修理','靴修理')],
      'pet-hotel':[(r'^ペットホテル$','ペットホテル')],
      'sewing':[(r'ソーイングスクール','ソーイングスクール')],
    }
    for p,k in groups.get(topic,[]):
        if re.search(p,label):return k
    return norm(label)
def extension_interval(r):
    if not stable(r) or r['status'] not in POS:return None
    v=norm(r['value'])
    m=re.search(r'(?:以降|延長)(\d+)分(?:単位|ごと|につき)',v)
    return int(m[1]) if m else None

def wash_estimate(r):
    if not stable(r) or r['status'] not in POS:return None
    v=norm(r['value'])
    # Exact known tariff forms. Reject unparsed suffixes, ranges, ambiguity,
    # and member prices being mixed with base prices.
    patterns=[
        (r'^基本最初(\d+)分(\d+)円、会員\d+円。以降(\d+)分ごと基本(\d+)円、会員\d+円$', '基本'),
        (r'^最初の(\d+)分(\d+)円\(会員\d+円\)、延長(\d+)分(\d+)円\(会員\d+円\)税込。?$', '基本'),
        (r'^会員価格で最初(\d+)分(\d+)円、以降(\d+)分ごと(\d+)円$', '会員'),
        (r'^最初(\d+)分(\d+)円、延長(\d+)分につき(\d+)円$', '料金区分の明示なし'),
        (r'^(\d+)分(\d+)円税込、延長(\d+)分(\d+)円税込$', '料金区分の明示なし'),
    ]
    for pat,kind in patterns:
        m=re.fullmatch(pat,v)
        if not m:continue
        minutes,base,step,extra=map(int,m.groups())
        if not 0<minutes<=60 or step<=0 or (60-minutes)%step:return None
        return minutes,base,step,extra,kind,'税込' if '税込' in v else '税区分は料金案内を参照',base+extra*((60-minutes)//step)
    return None

class Analysis:
    def __init__(self,stores,tm):
        self.stores={s['id']:s for s in stores};self.tm=tm
        self.dec={s['id']:decisions(s,tm[s['id']]) for s in stores}
        self.scenarios=defaultdict(list); self.region=defaultdict(list); self.pairs=defaultdict(list)
        self.fees=defaultdict(list);self.fee_by_store=defaultdict(list);self.stats=Counter()
        self.field_coverage=defaultdict(set);self.fact_coverage=defaultdict(set);self.facts=defaultdict(list)
        self.brand_count=Counter(s['brand_id'] for s in stores)
        useful={'fee','eligible_user','carry_in','reservation','prohibited','equipment','quantities','delivery','service_hours','same_day','purchase_condition','worker','bring_items'}
        for st in stores:
            for lab,fields in st['services'].items():
                for field in sorted(useful & set(fields)):
                    for r in fields[field]:
                        if not stable(r) or len(r['value'])>220 or len(r['value'])<5:continue
                        val=norm(r['value']).replace(norm(st['name']),'【店舗】').replace(norm(st['address']),'【所在地】')
                        val=re.sub(r'(?<![0-9])0[0-9]{1,4}[-ー][0-9]{1,4}[-ー][0-9]{3,4}','【電話】',val)
                        if re.fullmatch(r'(?:店舗|個店|公式|事前)?(?:へ)?(?:要)?(?:問い合わせ|確認)(?:が必要|してください)?。?',val):continue
                        key=(st['brand_id'],lab,field);fact=(key,val,r['status'])
                        self.field_coverage[key].add(st['id']);self.fact_coverage[fact].add(st['id'])
                        self.facts[st['id']].append((key,fact,r))
        for s in stores:
            sid=s['id'];pre,city=area(s['address'])
            ts=sorted(k for k,o in tm[sid].items() if o['labels'])
            for k,ms in self.dec[sid].items():self.scenarios[k].append((s,ms))
            for k in ts:
                if pre:self.region[(pre,k)].append(sid)
            for pair in combinations(ts,2):
                # Two separate service options, not two synonyms for one.
                if not any(a!=b for a in tm[sid][pair[0]]['labels'] for b in tm[sid][pair[1]]['labels']):continue
                self.pairs[pair].append(sid)
            for lab,fields in s['services'].items():
                for r in fields.get('fee',[]):
                    t=tariff_signature(r)
                    if not t:continue
                    # Different storage units may have different dimensions; an
                    # identical room number is not a comparable product. Baggage
                    # tariffs need an explicit size tier, not merely per item.
                    if 'バイク収納' in lab:continue
                    if '手荷物' in lab and not re.search(r'(?:cm|サイズ)',norm(r['value']),re.I):continue
                    self.fees[(s['brand_id'],lab,t[0])].append((sid,r,t[1]))
        # Discard ambiguous stores with multiple price vectors for the same
        # exact template. No cross-chain price comparisons with mismatched scope.
        self.price_groups=[]
        for (bid,lab,ctx),rows in self.fees.items():
            per=defaultdict(dict)
            for sid,r,am in rows:per[sid].setdefault(am,r)
            clean=[(sid,next(iter(vals.values())),next(iter(vals))) for sid,vals in per.items() if len(vals)==1]
            if len(clean)<2 or len({am for sid,r,am in clean})<2:continue
            # Only a real difference in an explicitly equivalent single price
            # or entire same tariff template. Do not compare mixed totals.
            group=(bid,lab,ctx,clean);self.price_groups.append(group)
            for sid,r,am in clean:self.fee_by_store[sid].append(group)
        self.wash=[]
        for st in stores:
            entries=[]
            for lab,fields in st['services'].items():
                if 'セルフウォッシュ' not in lab:continue
                for r in fields.get('fee',[]):
                    parsed=wash_estimate(r)
                    if parsed:entries.append((lab,r,parsed))
            # conflicting tariff variants at one store remain separate, no rank
            if len({(x[0],x[2]) for x in entries})==1 and entries:self.wash.append((st,*entries[0]))
        self.stats.update(wash_estimate_stores=len(self.wash),scenario_types=len(self.scenarios),scenario_store_cases=sum(len(v) for v in self.scenarios.values()),scenario_supported_stores=sum(bool(x) for x in self.dec.values()),combination_types=len(self.pairs),combination_store_cases=sum(len(v) for v in self.pairs.values()),price_groups=len(self.price_groups),price_stores=len(self.fee_by_store))

    def store_markup(self,s,targets,refs):
        sid=s['id'];out=[];pre,city=area(s['address']);tm=self.tm[sid]
        pairs=[]
        for key,fact,r in self.facts[sid]:
            # Prioritize decision-relevant, non-identical local evidence rather
            # than listing common text again. Compare documentation coverage,
            # never infer other stores cannot perform the service.
            if len(self.fact_coverage[fact])!=1:continue
            field=key[2]
            score=(field not in ('fee','carry_in','eligible_user','reservation','prohibited','quantities'),-len(self.field_coverage[key]),len(r['value']))
            pairs.append((score,key,fact,r))
        chosen=[];seen=set()
        for score,key,fact,r in sorted(pairs,key=lambda q:(q[0],q[1],q[2])):
            if key in seen:continue
            seen.add(key);chosen.append((key,fact,r))
            if len(chosen)==3:break
        if chosen:
            out.append('<section><h2>店舗固有の条件を選定範囲内で比較</h2><p>同ブランドの選定'+str(self.brand_count[s['brand_id']])+'拠点について、サービス名・条件項目ごとの根拠の掲載範囲を比較しました。表記や出典範囲の違いもあるため、当店だけで利用できるという判定ではありません。</p><ul>')
            for key,fact,r in chosen:
                _,lab,field=key;n=len(self.field_coverage[key])
                out.append('<li><strong>'+E(lab)+'の'+E(CONDITION_LABELS.get(field,field))+'について、当店の案内は？</strong><br>'+E(clean_public(r['value']))+' <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small><br>同じサービス・条件項目の根拠がある選定拠点：'+str(n)+'拠点。正規化した記載内容と確認状態の組合せが一致したのは当店の記録のみ。</li>')
            out.append('</ul></section>');self.stats['store_coverage_comparison_pages']+=1
            self.stats['store_coverage_condition_examples']+=len(chosen)
        if self.dec[sid]:
            out.append('<section><h2>具体的な利用条件と制限</h2><p>下記は個店・対象サービスの根拠がある条件です。開催日や特定回の案内はその回に限ります。予約の成立やすべての利用資格を保証する判定ではありません。</p><ul>')
            for k,ms in list(self.dec[sid].items())[:8]:
                out.append('<li><strong>'+E(SCENARIOS[k][1])+'</strong><ul>')
                for lab,f,r,state in ms:
                    out.append('<li>'+E(lab)+'：'+E(clean_public(r['value']))+' <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></li>')
                out.append('</ul></li>')
            out.append('</ul></section>');self.stats['store_condition_pages']+=1
        combos=[(a,b) for (a,b),ids in self.pairs.items() if sid in ids]
        if combos:
            out.append('<section><h2>同じ拠点で案内されている複数の利用目的</h2><p>各サービス別の根拠を確認できます。同時利用、同一窓口、当日の連続利用を保証するものではありません。</p><ul>')
            for a,b in combos[:5]:
                aa,bb=next((x,y) for x in tm[a]['labels'] for y in tm[b]['labels'] if x!=y)
                out.append('<li><a href="#'+slug_label(s,aa)+'">'+E(aa)+'</a> ＋ <a href="#'+slug_label(s,bb)+'">'+E(bb)+'</a></li>')
            out.append('</ul></section>');self.stats['store_combo_pages']+=1
        alts=[]
        if pre:
            for k,obj in tm.items():
                if not obj['labels']:continue
                kinds={service_kind(k,l) for l in obj['labels']}
                candidates=[]
                for x in self.region[(pre,k)]:
                    if x==sid or self.stores[x]['address']==s['address']:continue
                    q=self.stores[x]
                    match=[l for l in self.tm[x][k]['labels'] if service_kind(k,l) in kinds]
                    if match:candidates.append((q,match[0]))
                candidates.sort(key=lambda q:(area(q[0]['address'])[1]!=city,q[0]['brand_id']==s['brand_id'],q[0]['name']))
                if candidates:alts.append((k,candidates[:3]))
        if alts:
            out.append('<section><h2>同じ都道府県で比較できる別の利用先</h2><p>所在地とサービス種別が一致する掲載候補です。距離順・同条件での利用可否・空き状況ではありません。</p>')
            for k,qs in alts[:4]:
                out.append('<h3>'+E(TOPICS[k][0])+'</h3><ul>')
                for q,lab in qs:
                    link=targets[q['id']].split('#')[0]+'#'+slug_label(q,lab)
                    out.append('<li><a href="'+E(link)+'">'+E(q['brand']+' '+q['name'])+'</a>｜'+E(q['address'])+'｜'+E(lab)+'</li>')
                out.append('</ul>')
            out.append('</section>');self.stats['store_alternative_pages']+=1
        # Where a concrete condition is documented, show same-prefecture
        # alternatives with actual affirmative evidence for that same question.
        # A contrary/combined observation is not a matching alternative.
        actionable={'wood-bring','truck-free','hotel-cat','hotel-cat-night','hotel-night','hotel-sameday','hotel-food','wash-self','bag-reservation','bag-day','bag-cold','bag-big','delivery-dispatch','tire-bring','tire-one','photo-today','photo-film','bike-puncture'}
        alt_conditions=[]
        if pre:
            for k in self.dec[sid]:
                if k not in actionable:continue
                possible=[]
                for q,ms in self.scenarios[k]:
                    if q['id']==sid or q['address']==s['address'] or area(q['address'])[0]!=pre or {m[-1] for m in ms}!={'support'}:continue
                    possible.append((q,ms[0]))
                possible.sort(key=lambda q:(area(q[0]['address'])[1]!=city,q[0]['brand_id']==s['brand_id'],q[0]['name']))
                if possible:alt_conditions.append((k,possible[:2]))
        if alt_conditions:
            out.append('<section><h2>同じ地域で指定条件の根拠がある別の候補</h2><p>この条件について肯定的な記載がある候補です。対象物・会員資格・空き状況など、根拠にある適用条件を必ず確認してください。</p><ul>')
            for k,qs in alt_conditions[:3]:
                out.append('<li><strong>'+E(SCENARIOS[k][1])+'</strong><ul>')
                for q,(lab,f,r,state) in qs:
                    out.append('<li><a href="'+E(targets[q['id']].split('#')[0]+'#'+slug_label(q,lab))+'">'+E(q['brand']+' '+q['name'])+'</a>｜'+E(q['address'])+'：'+E(clean_public(r['value']))+' <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></li>')
                out.append('</ul></li>')
            out.append('</ul></section>');self.stats['store_condition_alternative_pages']+=1
        wh=[x for x in self.wash if x[0]['id']==sid]
        if wh:
            out.append('<section><h2>セルフウォッシュ60分の掲載料金試算</h2>'+self.wash_markup(wh,targets,refs)+'</section>');self.stats['store_wash_pages']+=1
        pg=self.fee_by_store.get(sid,[])
        if pg:
            out.append('<section><h2>同じ料金記載区分での公表金額の比較</h2>'+self.price_markup(pg[:3],targets,refs,sid)+'</section>');self.stats['store_price_pages']+=1
        return ''.join(out)

    def price_markup(self,groups,targets,refs,sid=None):
        out=['<p>サービス名、金額以外の料金記載、適用範囲、確認状態が一致する料金例のみ比較しています。荷物サイズ・個店の受付制限、税・追加費用、現地見積りを別途確認してください。</p>']
        for bid,lab,ctx,rows in groups:
            # Show an actual contrast, not first two identical prices.
            ordered=sorted(rows,key=lambda x:(x[2],x[0]))
            chosen=[ordered[0],ordered[-1]]
            if sid:
                me=next(x for x in rows if x[0]==sid)
                other=next((x for x in ordered if x[2]!=me[2]),None)
                if other:chosen=[me,other]
            out.append('<h3>'+E(lab)+'</h3><ul>')
            for loc,r,am in chosen:
                st=self.stores[loc]
                out.append('<li><a href="'+E(targets[loc].split('#')[0]+'#'+slug_label(st,lab))+'">'+E(st['brand']+' '+st['name'])+'</a>：'+E(clean_public(r['value']))+' <small>'+E(r['status'])+'｜'+E(clean_public(r.get('qualifier','')))+'｜'+refs(r)+'</small></li>')
            out.append('</ul>')
            if len(chosen[0][2])==1:
                gap=abs(chosen[0][2][0]-chosen[1][2][0])
                out.append('<p>上記掲載区分の金額差：'+f'{gap:,}'+'円（価格記載の差であり、支払総額の差とは限りません）。</p>')
        return ''.join(out)

    def wash_markup(self,rows,targets,refs):
        out=['<p>最初の利用枠と延長単位が明示された料金だけを60分に換算。会員・基本・区分記載なしを分け、税区分や追加料金の条件を原文の根拠で確認できます。支払総額や最安店舗の断定ではありません。</p><ul>']
        for st,lab,r,(minutes,base,step,extra,kind,tax,total) in rows:
            out.append('<li><a href="'+E(targets[st['id']].split('#')[0]+'#'+slug_label(st,lab))+'">'+E(st['brand']+' '+st['name'])+'</a>｜'+E(kind)+'・'+E(tax)+'：'+f'{base:,}円＋{extra:,}円×{(60-minutes)//step}＝{total:,}円'+'（'+E(clean_public(r['value']))+'） <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></li>')
        return ''.join(out)+'</ul>'

    def brand_markup(self,bid,targets,refs):
        out=[]
        for key,rows in self.scenarios.items():
            records=[(st,ms) for st,ms in rows if st['brand_id']==bid]
            if not records:continue
            states=Counter()
            for st,ms in records:
                ss={m[-1] for m in ms}
                states['併記' if 'both' in ss or len(ss)>1 else '肯定記載' if ss=={'support'} else '制限記載']+=1
            out.append('<li><strong>'+E(SCENARIOS[key][1])+'</strong>：'+E('、'.join(f'{x} {n}拠点' for x,n in states.items()))+'。')
            seen=set()
            for st,ms in records:
                for lab,f,r,state in ms:
                    if state in seen:continue
                    seen.add(state)
                    out.append('<br><a href="'+E(targets[st['id']].split('#')[0]+'#'+slug_label(st,lab))+'">'+E(st['name'])+'</a>：'+E(clean_public(r['value']))+' <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small>')
            out.append('</li>')
        if not out:return ''
        self.stats['brand_condition_pages']+=1
        return '<section><h2>サービス別の利用条件・制限の根拠</h2><p>選定店舗内の記載範囲の集計です。条件の記載がない拠点を利用不可とは扱いません。</p><ul>'+''.join(out)+'</ul></section>'

    def scenario_markup(self,topic,targets,refs):
        out=[]
        for k,(t,title,*_) in SCENARIOS.items():
            if t!=topic or not self.scenarios.get(k):continue
            data=self.scenarios[k];counts=Counter()
            for s,ms in data:
                states={m[-1] for m in ms}
                counts['併記']+=bool('both' in states or ('support' in states and 'limit' in states))
                counts['肯定記載']+=states=={'support'}
                counts['制限記載']+=states=={'limit'}
            out.append('<h3 id="condition-'+E(k)+'">'+E(title)+'</h3><p>'+E('、'.join(f'{x} {n}拠点' for x,n in counts.items() if n))+'（当該条件の根拠がある選定拠点のみ）。</p><ul>')
            seen=set();ex=[]
            for s,ms in data:
                for lab,f,r,state in ms:
                    sig=(lab,r['value'],r.get('qualifier',''),state)
                    if sig in seen:continue
                    seen.add(sig);ex.append((s,lab,r,state))
            ex.sort(key=lambda q:(q[-1]=='support',len(q[2]['value'])))
            # At least one example of each observed type before additional rows.
            chosen=[]
            for state in ('support','limit','both'):
                m=next((x for x in ex if x[-1]==state),None)
                if m:chosen.append(m)
            for m in ex:
                if m not in chosen:chosen.append(m)
                if len(chosen)>=4:break
            for s,lab,r,state in chosen:
                out.append('<li><a href="'+E(targets[s['id']].split('#')[0]+'#'+slug_label(s,lab))+'">'+E(s['brand']+' '+s['name'])+'</a>｜'+E(lab)+'：'+E(clean_public(r['value']))+' <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></li>')
            out.append('</ul>')
            # Every evidenced location, grouped by actual prefecture and
            # question state. A link leads to the exact service record.
            by_region=defaultdict(list)
            for st,ms in data:by_region[area(st['address'])[0] or '所在地別'].append((st,ms))
            out.append('<details><summary>この条件の根拠がある地域・拠点一覧（'+str(len(data))+'拠点）</summary>')
            for pre,rr in sorted(by_region.items()):
                out.append('<h4>'+E(pre)+'（'+str(len(rr))+'拠点）</h4><ul>')
                for st,ms in rr:
                    states={m[-1] for m in ms}
                    status='肯定と制限の併記' if 'both' in states or len(states)>1 else '肯定記載' if states=={'support'} else '制限記載'
                    out.append('<li>'+E(status)+'：')
                    linked=set()
                    for lab,f,r,stt in ms:
                        if lab in linked:continue
                        linked.add(lab)
                        out.append('<a href="'+E(targets[st['id']].split('#')[0]+'#'+slug_label(st,lab))+'">'+E(st['brand']+' '+st['name']+'／'+lab)+'</a>　')
                    out.append('</li>')
                out.append('</ul>')
            out.append('</details>')
        return '<section><h2>条件を変えて選ぶための比較</h2><p>肯定・制限・両方の記載を分けています。掲載がないことを利用不可とみなさず、条件が異なる事例を一律の可否にしません。</p>'+''.join(out)+'</section>' if out else ''

    def combination_markup(self,topic,targets):
        pairs=[(p,ids) for p,ids in self.pairs.items() if topic in p and len(ids)>=2]
        if not pairs:return ''
        out=['<section><h2>複数の目的を同じ拠点で検討する</h2><p>別々のサービスに個店根拠が重なる拠点数です。同時・連続利用の可否は別条件です。</p><ul>']
        for pair,ids in sorted(pairs,key=lambda x:-len(x[1]))[:6]:
            other=next(k for k in pair if k!=topic)
            out.append('<li>'+E(TOPICS[other][0])+f'：{len(ids)}拠点。例：')
            for sid in ids[:4]:
                st=self.stores[sid];out.append('<a href="'+E(targets[sid])+'">'+E(st['brand']+' '+st['name'])+'</a>　')
            out.append('</li>')
        return ''.join(out)+'</ul></section>'

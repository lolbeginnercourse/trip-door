"""User-intent taxonomy for the new 100-brand cohort.
Explicit service labels are kept distinct from facility-menu leads, and a
search result is a lead, never a guarantee of user-specified conditions.
"""
import re, unicodedata, json
from pathlib import Path
from functools import lru_cache
from collections import defaultdict,Counter
from tools.build_purpose_analysis import E, page, close
from tools.expansion_research import CONDITION_LABELS
# title, service-specific matching regex, common natural-language query synonyms
TOPICS={
 'wood':('木材・建材の加工',r'木材.*(?:加工|カット|切断)|資材加工|木工加工|木材カット', ['木材','木材加工','木材カット','木を切','板を切','木材を持ち込','木工加工']),
 'tool-rental':('工具・機械のレンタル',r'工具.*(?:レンタル|貸出)|レンタル工具|機械レンタル',['工具','工具レンタル','工具を借','電動工具','機械レンタル']),
 'truck':('軽トラック・トラックの貸出',r'(?:軽)?トラック貸出|トラックレンタル',['軽トラック','トラック貸出','トラックを借','軽トラ']),
 'shoe':('靴・かかとの修理',r'靴.*(?:修理|補修|直し)|靴・鞄修理|靴修理|シュー.*リペア|かかと.*補修',['靴修理','靴の修理','靴のかかと','かかと','靴を直','靴・鞄修理']),
 'leather-care':('革製品の基本ケア',r'^革製品のお手入れ$',['革のお手入れ','革製品のお手入れ','革製品ケア']),
 'bag':('かばん・傘・革製品の修理',r'鞄.*修理|バッグ.*修理|傘の修理|革製品.*修理',['傘の修理','傘修理','かばん修理','バッグ修理','革製品修理']),
 'pet-hotel':('犬・猫を預けるペットホテル',r'ペットホテル|ドッグホテル|犬.*ホテル|猫.*ホテル|ペット.*一時預かり',['ペットホテル','猫を一泊','犬を一泊','猫を預け','犬を預け','ペットを預け','ペット預かり','犬猫ホテル']),
 'pet-groom':('ペットのトリミング・セルフ洗浄',r'トリミング|セルフウォッシュ|犬.*シャンプー',['トリミング','ペットシャンプー','セルフウォッシュ','犬を洗']),
 'luggage':('旅行の手荷物預かり',r'手荷物.*預かり|クローク|手荷物一時保管',['手荷物一時預かり','手荷物預かり','荷物を預け','荷物預かり','スーツケースを預け','手荷物を預け','クローク']),
 'luggage-delivery':('手荷物の当日配送・ホテル配送',r'当日手荷物配送|手荷物.*配送|ホテル.*配送|らくちん便',['手荷物配送','ホテルまで荷物','ホテルへ荷物','荷物を配送','宿泊先まで荷物','ホテル配送']),
 'bike':('自転車の修理・パンク修理',r'自転車.*修理|パンク修理|自転車.*部品取付|出張修理受付',['自転車修理','自転車の修理','自転車のパンク','パンク修理','パンクを直']),
 'bike-storage':('バイク専用の収納・保管',r'バイク収納|バイク.*保管|バイクガレージ',['バイク収納','バイク保管','バイクガレージ']),
 'tire':('タイヤ交換・持込タイヤ取付',r'タイヤ.*(?:交換|脱着|組み換え|保管|取付)',['タイヤ交換','タイヤを交換','持込タイヤ','タイヤの保管','タイヤ保管']),
 'print':('大判ポスター・印刷加工',r'大判.*(?:印刷|出力|コピー)|ポスター印刷|プリント.*大判|ラミネート',['大判ポスター','ポスター印刷','大判印刷','大判出力','ラミネート']),
 'photo':('写真・フィルムの現像・印刷',r'フィルム.*現像|写真プリント|写真印刷|現像',['フィルム現像','写真プリント','写真現像','写真印刷','写真を印刷']),
 'embroidery':('衣類への刺繍・名入れ',r'刺繍|刺しゅう|名入れ',['刺繍','刺しゅう','名入れ','服に名前']),
 'pc':('PCの修理・組立・設定',r'PC.*(?:修理|組立|設定)|パソコン.*(?:修理|設定|組立)|PC設定',['パソコン修理','PC修理','PC組立','パソコン設定']),
 'phone':('スマートフォン・iPhone修理',r'スマートフォン修理|スマホ修理|iPhone修理|Google Pixel修理|iPad修理|Apple正規修理サービス',['スマホ修理','スマートフォン修理','iPhone修理','画面修理','Pixel修理']),
 'housecleaning':('ハウスクリーニング・エアコン掃除',r'ハウスクリーニング|エアコン.*クリーニング',['ハウスクリーニング','エアコン掃除','エアコンクリーニング']),
 'furniture':('家具選び・家具相談',r'家具選び|家具相談|電動ソファ体感',['家具相談','家具選び','家具の相談','ソファ体感']),
 'knife':('包丁研ぎ・刃物研ぎ',r'包丁研ぎ|刃物研ぎ',['包丁研ぎ','包丁を研','刃物研ぎ']),
 'event':('イベント・展示の設営・レンタル',r'イベント企画|イベント相談|イベント.*設営|イベント.*レンタル|大型遊具レンタル',['イベント設営','イベントレンタル','イベント企画','展示会設営']),
 'sewing':('裁縫・ソーイング講習',r'ソーイングスクール|ユザワヤ芸術学院|裁縫.*講習|手芸教室',['ソーイング','裁縫教室','手芸教室','ミシン講習']),
 'reform':('住宅のリフォーム相談',r'リフォーム(?:受付|相談|ショールーム)|住宅.*リフォーム',['住宅リフォーム','リフォーム相談','リフォーム受付']),
 'used':('店頭買取・中古品の相談',r'店頭買取|中古買取|中古PC.*買取|買取サロン|買取と店頭販売',['中古買取','店頭買取','中古品買取','買取相談']),
 'shrine-photo':('お宮参りの出張撮影',r'お宮参り.*出張撮影',['お宮参り撮影','お宮参り出張撮影']),
 'vehicle-inspection':('車検の受付',r'^車検$',['車検']),
 'kerosene-delivery':('灯油の宅配受付',r'灯油宅配',['灯油宅配','灯油配達']),
 'cat-cafe':('猫カフェの利用',r'猫カフェ併設',['猫カフェ']),
 'sewing-machine':('ミシンの専門相談',r'ミシンメーカー認定|ミシン.*相談',['ミシン相談','ミシン専門販売員']),
 'online-pickup':('ネット注文の店舗受取',r'オンライン注文店舗受取|店舗受取り|店舗受取',['ネット注文店舗受取','店舗受取','店舗受け取り']),
 'digital-support':('デジタル機器の設定・相談',r'DSSデジタルサポート|トータルサポートPC設定',['デジタルサポート','DSS']),
 'car-oil':('持込オイル交換',r'持込オイル交換',['オイル交換','持込オイル交換']),
 'car-av':('カーオーディオ・カーナビ取付',r'ナビゲーション取付|カーナビゲーション取付|オーディオ取付|持込カーAV取付',['カーオーディオ取付','カーナビ取付','カーAV取付']),
 'drive-recorder':('ドライブレコーダーの取付',r'ドライブレコーダー.*取付',['ドライブレコーダー取付','ドラレコ取付']),
 'card-play':('トレーディングカードの対戦スペース',r'トレカ対戦スペース',['トレカ対戦','カード対戦スペース']),
 'coworking':('時間制の作業・コワーキングスペース',r'アクセアカフェ|時間貸し個室',['コワーキング','時間貸し個室']),
 'pc-display':('ゲーミングPC・周辺機器の実機展示',r'ゲーミングPC実機展示|周辺機器実機比較',['ゲーミングPC展示','周辺機器実機','ゲーミングPC実機']),
 'clothes-repair':('衣類のお直し・裾上げ',r'衣類お直し|パンツ裾上げ|作業ズボン裾上げ|RE.UNIQLO STUDIO',['衣類お直し','裾上げ','服のお直し']),
 'dog-run':('ドッグランの利用',r'ドッグラン',['ドッグラン']),
 'dog-training':('犬のしつけ教室',r'しつけ教室|犬の幼稚園',['犬のしつけ','しつけ教室']),
 'cleaning':('衣類クリーニング・受取ロッカー',r'^クリーニング$|24時間クリーニングロッカー|ふとんクリーニング|カフェ・クリーニング',['衣類クリーニング','クリーニングロッカー']),
 'accessory-workshop':('アクセサリー制作・ビーズ講習',r'アクセサリー制作スペース|ビーズ作家による講習会|本店有料ワークショップ|アクセサリー制作ができる',['アクセサリー制作','ビーズ講習']),
 'copy':('セルフコピー',r'^セルフコピー$|^コピー$',['セルフコピー']),
 'key-making':('合鍵の作製',r'合鍵作製|合鍵作成',['合鍵','合鍵作製']),
 'reuse-dropoff':('不要品の持込・回収',r'不要品持ち込み|不要品回収窓口',['不要品持ち込み','不要品回収','不用品回収']),
 'laundry':('セルフランドリー・乾燥機',r'乾燥機専用|セルフランドリー|コインランドリー',['コインランドリー','セルフランドリー','乾燥機']),
 'wrapping':('ラッピング講習・自習',r'ラッピング講習会|ラッピング自習室',['ラッピング講習','ラッピング教室']),
 'id-photo':('スタジオ証明写真',r'スタジオ証明写真|撮影スタジオ.*証明写真',['スタジオ証明写真','証明写真']),
 'fabrication':('デジタル工作・加工機の体験',r'Fab体験キット|Fab加工機講習会|デジタル工作機器|デジタル加工|レーザーカッター',['デジタル工作','Fab体験','レーザーカッター']),
 'chopstick':('箸作り体験',r'箸(?:作り|づくり)体験',['箸作り','箸づくり']),
 'pet-clinic':('動物病院の診察窓口',r'動物病院|動物クリニック',['動物病院','動物クリニック']),
 'car-wash':('セルフ洗車',r'セルフ洗車場|セルフ洗車',['セルフ洗車']),
 'water':('マイボトルの給水',r'^給水$',['給水','マイボトル給水']),
 'notebook':('ノートの注文制作・インク調合',r'ノート.*注文制作|インク.*調合注文',['ノート注文制作','インク調合']),
 'custom-print':('衣類・グッズのプリント制作',r'即日プリント|缶バッジ製作|シルクスクリーン',['即日プリント','缶バッジ製作','シルクスクリーン']),
 'workshop-rental':('工房・作業スペースの利用',r'レンタル工房|制作スペース設置|アクセサリー制作ができるアトリエ',['レンタル工房','アトリエカフェ']),
 'parking':('店舗併設の時間貸し駐車場',r'^駐車場$',['時間貸し駐車場','駐車場']),
 'name-seal':('ネーム印の短時間仕上げ',r'ネーム印短時間仕上げ',['ネーム印','訂正印']),
 'framing':('額装の注文・相談',r'額装相談|額装注文',['額装相談','額装']),
 'ring-making':('指輪の手作り体験',r'手作りコース実施店.*指輪作り',['指輪作り','手作り指輪']),
 'alignment':('四輪アライメント測定・調整',r'ホイールアライメント',['アライメント測定','ホイールアライメント']),
 'laundry-cafe':('ランドリー併設カフェ利用',r'^カフェ$|^カフェ・クリーニング$',['ランドリーカフェ','洗濯待ちカフェ']),
 'dog-cafe':('愛犬同伴のカフェ',r'ドッグカフェ',['ドッグカフェ']),



}
PREFS='北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split()
CITY_PREF={'京都市':'京都府','大阪市':'大阪府','名古屋市':'愛知県','横浜市':'神奈川県','川崎市':'神奈川県','札幌市':'北海道','仙台市':'宮城県','さいたま市':'埼玉県','千葉市':'千葉県','神戸市':'兵庫県','福岡市':'福岡県','北九州市':'福岡県','広島市':'広島県','岡山市':'岡山県','熊本市':'熊本県','那覇市':'沖縄県','新潟市':'新潟県','静岡市':'静岡県','浜松市':'静岡県','堺市':'大阪府','相模原市':'神奈川県'}
def normalize(x):return unicodedata.normalize('NFKC',str(x)).strip()
@lru_cache(maxsize=1)
def geo():
    p=Path(__file__).resolve().parents[1]/'data/expansion100-geography-20261228.json'
    return json.loads(p.read_text()) if p.exists() else {'areas':{},'cities':{},'counts':{}}
def area(address):
 record=geo()['areas'].get(address)
 if record:return record['prefecture'],record['city']
 a=normalize(address);a=re.sub(r'^〒?\s*\d{3}[-ー]?\d{4}\s*','',a).strip()
 for pref in PREFS:
  if a.startswith(pref): 
   rest=a[len(pref):].strip();m=re.match(r'^([^\d\s]{1,15}?[市区町村])',rest)
   return pref,m[1] if m else ''
 for city,pref in CITY_PREF.items():
  if a.startswith(city):return pref,city
 return '',''
def topic_path(k):return 'expansion100-purpose-'+k+'.html'
def slug_label(s,l):return 'svc-'+__import__('hashlib').sha256((s['id']+'|'+l).encode()).hexdigest()[:16]
def clean_public(v):
 # Replace acquisition shorthand, retaining the scope and date. Do not remove
 # a restriction or negative clause. This applies to visible text only.
 return re.sub(r'\bHTTP\s*(?:200|403|503)\b','取得状況',str(v)).replace('公式CSV','公式一覧').replace('CSV','一覧資料').replace('取得日時点','確認時点').replace('公式索引','公式案内の掲載情報').replace('個店ID','店舗識別情報').replace('減算','集計から除外')
def topic_matches(s,verified):
 out={}
 for k,(_,pat,_) in TOPICS.items():
  rexp=re.compile(pat,re.I)
  services=sorted(l for l in verified if rexp.search(l))
  # A combined provider label does not establish each repair object's
  # conditions. When a label spans shoes and bags, require an actual
  # object-specific positive scoped value before calling it direct.
  if k in ('shoe','bag'):
   objpat=r'靴|かかと|ヒール|ソール|シューズ' if k=='shoe' else r'鞄|かばん|バッグ|傘|革製品'
   services=[l for l in services if not (re.search(r'靴',l) and re.search(r'鞄|かばん|バッグ|傘',l)) or any(r['scope'] in ('store_specific','store_specific_official_directory','co_located_facility') and r['status'] in ('確認済み','条件付き') and re.search(objpat,r['value']) for field,rs in s['services'][l].items() if field not in ('provider','service_hours') for r in rs)]

  # Facility list is a discovery lead only, never evidence a specific
  # user condition is satisfied. Explicit nonavailability stays separate.
  menu=[]
  for field in ('service_list','equipment_list','unique_features'):
   for r in s['fields'].get(field,[]):
    v=r['value']
    if r['status'] in ('確認済み','条件付き') and r['scope'] in ('store_specific','store_specific_official_directory','co_located_facility') and rexp.search(v):
     if re.search(r'(?:不可|非対応|休止|終了|行っていない)',v):continue
     menu.append((field,r))
  if services or menu:out[k]={'labels':services,'menu':menu}
 return out
def field_rows(s,labels):
 # Actual store-level rows only, no chain-policy propagation. Prefer concrete
 # facts rather than solely inquiry/price markers.
 result=[]
 for lab in labels:
  for k,rs in s['services'][lab].items():
   if k not in ('eligible_user','carry_in','prohibited','fee','fee_scope','reservation','same_day','equipment','service_hours','quantities','delivery','bring_items','provider'):continue
   for r in rs:
    if r['scope'] not in ('store_specific','store_specific_official_directory','co_located_facility','explicit_non_offering'):continue
    if len(r['value'])>300:continue
    result.append((lab,k,r))
 return result
def examples(s,labels,n=3):
 rows=field_rows(s,labels)
 order=['eligible_user','carry_in','prohibited','fee','fee_scope','reservation','same_day','service_hours','quantities','delivery','equipment','bring_items','provider']
 rows.sort(key=lambda q:(order.index(q[1]),q[2]['status']=='要問い合わせ',len(q[2]['value'])))
 sels=[];seen=set()
 for lab,k,r in rows:
  if (lab,k) in seen:continue
  seen.add((lab,k));sels.append((lab,k,r))
  if len(sels)>=n:break
 return sels


def search_conditions(s,labels):
    facts=defaultdict(list)
    for lab in labels:
        for k,rows in s['services'][lab].items():
            if k not in ('eligible_user','carry_in','prohibited','fee','fee_scope','reservation','same_day','equipment','service_hours','quantities','delivery','bring_items','provider','procedure','purchase_condition','worker'):continue
            for r in rows:
                if r['scope'] not in ('store_specific','store_specific_official_directory','co_located_facility','explicit_non_offering') or len(r['value'])>300:continue
                # Temporal special offers/dated restrictions must not become
                # general current eligibility in natural-language search.
                if re.search(r'期間限定|キャンペーン|年末年始|イベント期間|取得日限定|取得日時点',r['value']):continue
                # General caution about separately announced holiday changes
                # is not an expiry date for the cited normal service.
                qualifier=r.get('qualifier','')
                if re.search(r'期間限定|キャンペーン|イベント期間|取得日限定|取得日時点|年末年始(?:限定|期間中|の条件)',qualifier):continue
                facts[k].append((normalize(r['value']),r['status'],r['url'],r.get('qualifier',''),r.get('date','')))
    out={};evidence={}
    def assign(name,fields,yes,no):
        vv=[(v,st,u,q,d) for k in fields for v,st,u,q,d in facts.get(k,[])]
        positives=[(v,u,q,d) for v,st,u,q,d in vv if st in ('確認済み','条件付き') and re.search(yes,v) and not re.search(no,v)]
        # A limitation phrased as possible/conditional is not a definitive
        # rejection of every requested case. Use it as an unresolved lead.
        negatives=[(v,u,q,d) for v,st,u,q,d in vv if st in ('確認済み','条件付き','利用不可') and any(re.search(no,clause) and not re.search(r'不可の場合|不可となる場合|断る場合|対象外の場合|できない場合',clause) for clause in re.split(r'[。；;]',v))]
        out[name]='yes' if positives and not negatives else 'no' if negatives and not positives else 'unknown'
        if out[name]=='yes':
            v,u,q,d=min(positives,key=lambda q:len(q[0]));evidence[name]=dict(value=clean_public(v)+('｜適用範囲：'+clean_public(q) if q else '')+('｜確認日：'+d if d else ''),url=u)
    assign('bring',['carry_in','prohibited','purchase_condition'],r'持[ち]?込(?:み)?(?:が|は)?(?:可|可能|対応)|持参可|持[ち]?込.*受[け]?付',r'持[ち]?込(?:み)?(?:は|が)?(?:不可|禁止|できない|お断り)|持込.*非対応|当店購入品に限|購入品(?:のみ|に限)')
    assign('free',['fee','fee_scope'],r'基本のお手入れ無料|無料貸出|無料(?:で貸|で利用|で作業)|(?:貸出|利用|作業|加工|修理|サービス|料金|工賃|持込)(?:は|が)?無料|^無料。?$|(?:利用料|工賃|料金)(?:は|が|：)?0円',r'無料ではない|無料対象外|有料のみ|無料対応なし|(?:見積|査定|相談)(?:り|もり|は|が)?無料')
    assign('freeEstimate',['fee','fee_scope'],r'(?:見積|査定|相談)(?:り|もり|は|が)?無料|無料(?:見積|査定|相談)',r'(?:見積|査定|相談)(?:料|料金)?有料')
    assign('sameDay',['same_day'],r'(?:当日|即日)(?:予約|対応|利用|仕上げ|受付)?(?:も|は|が)?(?:可|可能)',r'(?:当日|即日)(?:予約|対応|利用|仕上げ|受付)?(?:は|が)?(?:不可|禁止|できない|非対応)')
    assign('sameDayComplete',['same_day','quantities','procedure'],r'当日仕上げ(?:可|可能)|即日仕上げ|当日スピード現像の対象|即日15.{0,8}分|当日完了(?:可|可能)',r'当日(?:仕上げ|完了)(?:は|が)?(?:不可|非対応)|引渡しは後日')
    assign('cat',['eligible_user'],r'犬[・、及びと/／]猫|猫(?:の預かり|対象|可|も)|猫を預か',r'犬(?:専用|のみ|限定)|猫(?:は|が)?(?:不可|非対応|対象外)')
    assign('overnight',['quantities','eligible_user','fee','same_day','procedure'],r'宿泊|お泊り|一泊|1泊|泊まり',r'日帰りのみ|宿泊不可|一泊不可')
    assign('dispatch',['delivery','service_hours','procedure','eligible_user'],r'発送受付|空港発|空港.*ホテル.*配送|ホテル.*発送',r'受取専用|受け取り専用|発送不可|発送受付なし')
    if '（受取）' in s['name'] or '(受取)' in s['name']:out['dispatch']='no';evidence.pop('dispatch',None)
    assign('puncture',['equipment','carry_in','fee','procedure','eligible_user'],r'パンク修理|パンク.*修理',r'パンク修理(?:不可|非対応)')
    assign('heel',['carry_in','fee','same_day','procedure','eligible_user'],r'かかと(?:補修|修理)|ヒール(?:修理|交換)',r'かかと.*(?:不可|非対応)')
    assign('poster',['fee','equipment','carry_in','eligible_user','procedure'],r'ポスター(?:印刷|出力)|大判ポスター',r'ポスター.*(?:不可|対象外)')
    assign('woodMaterial',['equipment','carry_in','eligible_user','procedure','purchase_condition','prohibited'],r'木材|合板|木製|板材',r'木材.*(?:加工不可|対象外)')
    if labels and all(re.search(r'木材|木工',lab) for lab in labels) and out['woodMaterial']!='no':out['woodMaterial']='yes'

    # Service-specific conditions remain separate: refrigerated is not frozen,
    # a reservation policy is not availability, and a member-only price is not
    # a non-member entitlement. Unknown combinations remain discovery leads.
    assign('refrigerated',['carry_in','prohibited'],r'冷蔵品(?:・冷凍品)?(?:の)?(?:預かり可|受付可)',r'冷蔵品(?:は|が)?(?:預かり対象外|預かり不可|不可|禁止)')
    assign('frozen',['carry_in','prohibited'],r'冷凍品(?:の)?(?:預かり可|受付可)',r'冷凍品(?:は|が)?(?:預かり対象外|預かり不可|不可|禁止)')
    assign('noBooking',['reservation','same_day'],r'事前予約なしで利用可能|予約なしでも(?:受付可能|診察可)|予約がなくても.{0,20}(?:持込可能|受付)|予約不要',r'完全予約制|事前予約必須|予約なし不可')
    assign('beginner',['eligible_user'],r'初心者(?:から|も|向け|対象|可)',r'初心者(?:不可|対象外)')
    assign('importCar',['eligible_user','prohibited','carry_in'],r'輸入車(?:も|に)?(?:対応|可能)',r'輸入車(?:の作業)?(?:は|が)?(?:不可|非対応|対象外)')
    assign('nonmember',['eligible_user','purchase_condition'],r'非会員(?:も|でも)利用可|会員登録不要|一般利用者の基本料金',r'(?:カード|会員).{0,6}(?:限定|のみ|必須)')
    # These are the same specific pet-hotel questions used in the legacy
    # DCM/Kohnan condition pages. A combined cat + overnight finding needs
    # an actual cat lodging record, not two unrelated plan entries.
    assign('catNight',['eligible_user','fee','quantities','prohibited'],r'猫(?:用|の)?.{0,12}(?:1泊|一泊).{0,14}(?:円|料金|プラン)|(?:1泊|一泊).{0,95}猫.{0,12}(?:円|用)|犬[・、]猫の一時預かり・宿泊',r'猫.{0,10}(?:宿泊不可|宿泊対象外)|大型犬・猫不可|犬(?:のみ|専用|限定)')
    if out['catNight']=='yes' and (out['cat']=='no' or out['overnight']=='no'):
        out['catNight']='unknown';evidence.pop('catNight',None)
    elif out['catNight']=='unknown' and (out['cat']=='no' or out['overnight']=='no'):
        out['catNight']='no'
    assign('largeDog',['eligible_user','fee','quantities','prohibited'],r'大型犬(?:も|の)?(?:宿泊可|預かり可|対象)|(?:1泊|宿泊).{0,85}大型犬.{0,12}円',r'大型犬(?:・猫)?(?:の宿泊)?(?:は|が)?不可')
    assign('age10',['eligible_user','prohibited'],r'原則健康な10歳までの犬|10歳までの健康な犬',r'10歳未満|10歳以上.{0,35}不可|9歳まで|1歳から8歳に限る')
    assign('firstOnline',['reservation','procedure','same_day'],r'初回.{0,12}(?:オンライン|WEB|Web|ネット)予約(?:可|可能)',r'初回.{0,35}(?:電話予約|来店予約)|初回.{0,35}(?:電話|来店).{0,15}予約')
    assign('noTrial',['reservation','same_day','procedure','eligible_user'],r'初回.{0,20}(?:練習|試し預かり)不要',r'初回.{0,45}(?:事前練習|一時預かり練習|試し預かり)|初回・久しぶり.{0,35}事前練習')
    assign('eightNights',['quantities','eligible_user','fee','prohibited','procedure'],r'8泊(?:以上)?(?:も|に)?(?:対応|可能)|8泊.{0,8}円',r'8泊以上.{0,70}(?:受付不可|不可)|最大7泊')
    assign('medication',['eligible_user','carry_in','prohibited','procedure'],r'投薬が必要なら薬と獣医師指示書持参|投薬(?:も|に)?(?:対応|可)',r'(?:服薬中|要投薬|投薬が必要な場合).{0,55}(?:預かり不可|受付不可|は不可)|投薬中.{0,20}不可')
    assign('staff24h',['service_hours','procedure','equipment','worker'],r'24時間(?:スタッフ|職員).{0,10}常駐|スタッフが24時間常駐',r'24時間体制ではない|夜間スタッフ不在|営業時間外は無人')
    assign('hotelDay',['quantities','fee','reservation'],r'一時利用は3時間単位|一時預かりは1時間単位|日帰り.{0,12}円|一時預かり及び1泊以上に対応',r'日帰り(?:不可|非対応)|宿泊のみ')
    assign('alcohol',['carry_in','prohibited'],r'アルコール(?:の)?持[ち]?込(?:み)?(?:可|可能)|飲酒(?:可|可能)',r'アルコール(?:の)?(?:持[ち]?込(?:み)?)?(?:は|が)?(?:不可|禁止)|飲酒禁止|アルコール持込み、飲酒禁止')
    assign('minorAlone',['eligible_user','prohibited'],r'18歳未満.{0,12}(?:単独|一人).{0,8}(?:可|可能)|未成年.{0,12}保護者同伴不要',r'18歳未満.{0,20}保護者同伴|未成年.{0,20}保護者同伴(?:必須|必要)')
    assign('selfWorker',['worker','equipment','carry_in'],r'利用者が(?:加工|工作|切断)|自分で(?:加工|工作|切断)|セルフ(?:加工|工作)|自ら.{0,10}加工',r'購入した素材を店舗で加工する|スタッフのみ|スタッフが加工')
    assign('staffWorker',['worker','procedure','equipment'],r'店舗で加工するサービス|店舗スタッフが加工|スタッフによる加工|店員が加工',r'利用者が(?:加工|工作|切断)|セルフ(?:加工|工作)のみ')
    assign('tireUsed',['carry_in','prohibited','eligible_user'],r'中古タイヤ(?:も|の)?(?:持込|取付)(?:可|可能|対応)',r'中古タイヤ(?:の持ち?込み|の取付)?(?:は|が)?(?:不可|非対応)|新品のみ')
    assign('foreignEligibility',['eligible_user','prohibited','procedure'],r'外国人(?:も|の方も)(?:利用|貸出)(?:可|可能)',r'外国人(?:は|が)?(?:利用|貸出)?不可')
    assign('halfFilm',['quantities','fee_scope','eligible_user','carry_in'],r'ハーフサイズ.{0,55}2本分の料金|ハーフサイズ(?:のフィルム)?(?:も|は)?(?:現像可|受付可)',r'ハーフサイズ.{0,15}(?:不可|対象外)')
    assign('unvaccinated',['eligible_user','prohibited','carry_in'],r'(?:ワクチン|予防接種)(?:の)?(?:未接種|なし).{0,16}(?:も利用可|でも受付可|でも預かり可)',r'(?:接種|ワクチン).{0,35}(?:済みの.{0,15}のみ|証明.{0,15}(?:必要|必須)|証明書.{0,12}必須|提示.{0,10}必要)|(?:未接種|未実施).{0,30}(?:受付不可|預かり不可|お断り)|(?:接種|ワクチン).{0,12}(?:済み|済)[の・、 ]{0,3}(?:ペット|犬猫|犬|猫).{0,7}のみ|所定予防接種未実施.{0,50}不可|毎年の混合ワクチン・ノミダニ予防未実施は不可|毎年混合ワクチン接種、ノミダニ予防済みの犬・猫|接種証明必須')
    assign('bookingRequired',['reservation','same_day'],r'完全予約制|事前予約(?:制|必須|が必要)|事前に予約が必要|予約必須',r'予約不要|予約なしでも受付可能|事前予約なしで利用可能')
    assign('catGroom',['eligible_user','carry_in','fee','prohibited'],r'猫(?:の|も)(?:トリミング|美容|シャンプー).{0,12}(?:受付|対象|対応|円)|猫用.{0,18}(?:美容|シャンプー).{0,15}円',r'猫.{0,12}(?:美容|トリミング|シャンプー).{0,12}(?:不可|対象外)|犬のみ')
    return out,evidence

def numeric_limits(s,labels):
    # Extract only an explicit upper boundary for the same individual service.
    # Fee brackets, price examples, storage slot sizes and generic ranges are
    # not universal eligibility limits. Multiple conflicting numbers remain
    # unresolved. Evidence is returned verbatim with its applicability.
    found=defaultdict(dict)
    for lab in labels:
        if re.search(r'工具.*レンタル|機械レンタル|レンタル工具',lab):
            patterns={'toolDays':r'(?:最長|最大)(\d+)日|(?:レンタル期間|予約期間)(?:は|が)?(\d+)日間まで'}
        elif re.search(r'手荷物.*預かり|クローク',lab):
            patterns={'luggageCm':r'3辺(?:合計|計)(?:は|が)?(\d+)cm(?:以内|以下)','luggageKg':r'(\d+)kg(?:以内|以下)'}
        elif re.search(r'アクセアカフェ|時間貸し個室',lab):
            patterns={'meetingSeats':r'(?:貸会議室|ミーティングルーム|会議室)\s*[(（]?(\d+)名(?:用)?|最大(\d+)名収容の貸し?会議室'}
        else:continue
        for k,rows in s['services'][lab].items():
            if k not in ('quantities','prohibited','eligible_user','carry_in','fee_scope','reservation','equipment'):continue
            for r in rows:
                if r['scope'] not in ('store_specific','store_specific_official_directory','co_located_facility') or r['status'] not in ('確認済み','条件付き'):continue
                v=normalize(r['value']);q=r.get('qualifier','')
                if re.search(r'期間限定|キャンペーン|イベント期間|取得日限定|年末年始',v+' '+q):continue
                for name,pat in patterns.items():
                    for match in re.finditer(pat,v):
                        value=int(next(x for x in match.groups() if x));found[name].setdefault(value,dict(max=value,value=clean_public(r['value'])+('｜適用範囲：'+clean_public(q) if q else '')+'｜確認日：'+r.get('date',''),url=r['url']))
    return {k:next(iter(v.values())) for k,v in found.items() if len(v)==1}

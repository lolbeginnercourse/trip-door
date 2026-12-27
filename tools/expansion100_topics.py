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
 'bag':('かばん・傘・革製品の修理',r'鞄.*修理|バッグ.*修理|傘の修理|革製品.*修理',['傘の修理','傘修理','かばん修理','バッグ修理','革製品修理']),
 'pet-hotel':('犬・猫を預けるペットホテル',r'ペットホテル|犬.*ホテル|猫.*ホテル|ペット.*一時預かり',['ペットホテル','猫を一泊','犬を一泊','猫を預け','犬を預け','ペットを預け','ペット預かり','犬猫ホテル']),
 'pet-groom':('ペットのトリミング・セルフ洗浄',r'トリミング|セルフウォッシュ|犬.*シャンプー',['トリミング','ペットシャンプー','セルフウォッシュ','犬を洗']),
 'luggage':('旅行の手荷物預かり',r'手荷物.*預かり|クローク|手荷物一時保管',['手荷物一時預かり','手荷物預かり','荷物を預け','荷物預かり','スーツケースを預け','手荷物を預け','クローク']),
 'luggage-delivery':('手荷物の当日配送・ホテル配送',r'当日手荷物配送|手荷物.*配送|ホテル.*配送|らくちん便',['手荷物配送','ホテルまで荷物','ホテルへ荷物','荷物を配送','宿泊先まで荷物','ホテル配送']),
 'bike':('自転車の修理・パンク修理',r'自転車.*修理|パンク修理|自転車.*部品取付',['自転車修理','自転車の修理','自転車のパンク','パンク修理','パンクを直']),
 'bike-storage':('バイク専用の収納・保管',r'バイク収納|バイク.*保管|バイクガレージ',['バイク収納','バイク保管','バイクガレージ']),
 'tire':('タイヤ交換・持込タイヤ取付',r'タイヤ.*(?:交換|脱着|組み換え|保管|取付)',['タイヤ交換','タイヤを交換','持込タイヤ','タイヤの保管','タイヤ保管']),
 'print':('大判ポスター・印刷加工',r'大判.*(?:印刷|出力|コピー)|ポスター印刷|プリント.*大判|ラミネート',['大判ポスター','ポスター印刷','大判印刷','大判出力','ラミネート']),
 'photo':('写真・フィルムの現像・印刷',r'フィルム.*現像|写真プリント|写真印刷|現像',['フィルム現像','写真プリント','写真現像','写真印刷','写真を印刷']),
 'embroidery':('衣類への刺繍・名入れ',r'刺繍|刺しゅう|名入れ',['刺繍','刺しゅう','名入れ','服に名前']),
 'pc':('PCの修理・組立・設定',r'PC.*(?:修理|組立|設定)|パソコン.*(?:修理|設定|組立)|PC設定',['パソコン修理','PC修理','PC組立','パソコン設定']),
 'phone':('スマートフォン・iPhone修理',r'スマートフォン修理|スマホ修理|iPhone修理|Google Pixel修理|iPad修理',['スマホ修理','スマートフォン修理','iPhone修理','画面修理','Pixel修理']),
 'housecleaning':('ハウスクリーニング・エアコン掃除',r'ハウスクリーニング|エアコン.*クリーニング',['ハウスクリーニング','エアコン掃除','エアコンクリーニング']),
 'furniture':('家具選び・家具相談',r'家具選び|家具相談|電動ソファ体感',['家具相談','家具選び','家具の相談','ソファ体感']),
 'knife':('包丁研ぎ・刃物研ぎ',r'包丁研ぎ|刃物研ぎ',['包丁研ぎ','包丁を研','刃物研ぎ']),
 'event':('イベント・展示の設営・レンタル',r'イベント企画|イベント相談|イベント.*設営|イベント.*レンタル',['イベント設営','イベントレンタル','イベント企画','展示会設営']),
 'sewing':('裁縫・ソーイング講習',r'ソーイングスクール|ユザワヤ芸術学院|裁縫.*講習|手芸教室',['ソーイング','裁縫教室','手芸教室','ミシン講習']),
 'reform':('住宅のリフォーム相談',r'リフォーム(?:受付|相談|ショールーム)|住宅.*リフォーム',['住宅リフォーム','リフォーム相談','リフォーム受付']),
 'used':('店頭買取・中古品の相談',r'店頭買取|中古買取|中古PC.*買取',['中古買取','店頭買取','中古品買取','買取相談']),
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
    rr=field_rows(s,labels);facts=defaultdict(list)
    for lab,k,r in rr:facts[k].append((r['value'],r['status'],r['url']))
    out={};evidence={}
    def assign(name,fields,yes,no):
        vv=[(v,st,u) for k in fields for v,st,u in facts.get(k,[])]
        positives=[(v,u) for v,st,u in vv if st in ('確認済み','条件付き') and re.search(yes,v) and not re.search(no,v)]
        negatives=[(v,u) for v,st,u in vv if re.search(no,v) and st in ('確認済み','条件付き','利用不可')]
        out[name]='yes' if positives and not negatives else 'no' if negatives and not positives else 'unknown'
        if out[name]=='yes':
            v,u=min(positives,key=lambda q:len(q[0]));evidence[name]=dict(value=clean_public(v),url=u)
    assign('bring',['carry_in','prohibited','purchase_condition'],r'持[ち]?込(?:み)?(?:が|は)?(?:可|可能|対応)|持参可|持[ち]?込.*受[け]?付',r'持[ち]?込(?:み)?(?:は|が)?(?:不可|禁止|できない|お断り)|持込.*非対応|当店購入品に限|購入品(?:のみ|に限)')
    assign('free',['fee','fee_scope'],r'無料|(?<![0-9])0円',r'無料ではない|無料対象外|有料のみ|無料対応なし')
    assign('sameDay',['same_day'],r'当日(?:予約|対応|利用|仕上げ|受付)?(?:も|は|が)?(?:可|可能)|即日',r'当日(?:予約|対応|利用|仕上げ|受付)?(?:は|が)?(?:不可|禁止|できない|非対応)')
    assign('cat',['eligible_user'],r'犬[・、及びと/／]猫|猫(?:の預かり|対象|可|も)|猫を預か',r'犬(?:専用|のみ|限定)|猫(?:は|が)?(?:不可|非対応|対象外)')
    assign('overnight',['quantities','eligible_user','fee','same_day','procedure'],r'宿泊|お泊り|一泊|1泊|泊まり',r'日帰りのみ|宿泊不可|一泊不可')
    assign('dispatch',['delivery','service_hours','procedure','eligible_user'],r'発送受付|空港発|空港.*ホテル.*配送|ホテル.*発送',r'受取専用|受け取り専用|発送不可|発送受付なし')
    if '（受取）' in s['name'] or '(受取)' in s['name']:out['dispatch']='no';evidence.pop('dispatch',None)
    assign('puncture',['equipment','carry_in','fee','procedure','eligible_user'],r'パンク修理|パンク.*修理',r'パンク修理(?:不可|非対応)')
    assign('heel',['carry_in','fee','same_day','procedure','eligible_user'],r'かかと(?:補修|修理)|ヒール(?:修理|交換)',r'かかと.*(?:不可|非対応)')
    assign('poster',['fee','equipment','carry_in','eligible_user','procedure'],r'ポスター(?:印刷|出力)|大判ポスター',r'ポスター.*(?:不可|対象外)')
    assign('woodMaterial',['equipment','carry_in','eligible_user','procedure','purchase_condition','prohibited'],r'木材|合板|木製|板材',r'木材.*(?:加工不可|対象外)')
    if labels and all(re.search(r'木材|木工',lab) for lab in labels) and out['woodMaterial']!='no':out['woodMaterial']='yes'

    return out,evidence

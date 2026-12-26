"""Verified public FAQ SSR answers, paired wood delivery, and location-specific workshop routes."""
import hashlib,json,sys,re,unicodedata
from pathlib import Path
from lxml import html
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
P='dfw2:';STATUS='dcm_faq_wood_workshop_20261226'
COMMON='chain_policy_for_listed_service';LIMIT='purpose_limited_chain_policy';REF='third_party_store_reference_not_official';EXACT='store_specific'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('dcm_faq_wood_workshop_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};added=set();precision=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*terms):assert all(t in txt(k) for t in terms),(k,terms)
 def src(k,ext='html',retrieval='direct_official_public_page_reviewed'):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.'+ext)).read_bytes()).hexdigest()==md['sha256']
  d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval))
  return sid
 def faq(k,title,*terms):
  h=html.fromstring((base/(k+'.html')).read_bytes(),parser=html.HTMLParser(encoding='utf-8'))
  q=json.loads(h.xpath('string(//script[@id="__NEXT_DATA__"])'))['props']['pageProps']
  r=q['knowledgeKnowledgeDetailResSsr']
  assert q['publicSiteContext']['host']=='faq.dcm-hc.co.jp' and r['title']==title and all(s in q['allTextWithSpace'] for s in terms),(k,r['title'])
  return src(k,retrieval='direct_official_faq_ssr_answer_reviewed'),r['lastPublishedAt'][:10]
 def add(i,svc,sid,values,scope=COMMON,page=None):
  assert (i,svc) in m
  fs=[]
  for field,value in values.items():
   key=(i,svc,field);(added if field in m[i,svc]['unknown_fields'] or key in prior else precision).add(key)
   fs.append(dict(field=field,value=value,scope=scope,source_id=sid,source_page=page))
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 w,wd=faq('faq_wood_delivery','木材カットしたものを配送してほしい。','カット品の配送は可能です。','配送料金はお近くのＤＣＭ店舗へご確認ください。')
 c,cd=faq('faq_wood_cut','木材カットはいくらですか？また持ちこみでもできますか？','料金は1カット50円','持ちこみ品のカットは行っておりません。')
 ids=[]
 for (i,svc),r in sorted(m.items()):
  if svc!='wood_cut' or r['chain']!='dcm' or (i,'product_delivery') not in m:continue
  other=m[i,'product_delivery']
  assert r['capability_evidence']==other['capability_evidence']=='direct_listing' and r['source_checked_at']==other['source_checked_at']=='2026-12-26'
  ids.append(i)
  add(i,svc,w,{'delivery':'DCM公式FAQ（2022年1月更新、2026年12月26日現行公開）はカット済み木材の配送が可能と案内。木材カットと商品配達の両方を公式個店に掲載した店舗に限定。配送料・対象地域・長さ重量・到着日・具体的受付は購入店舗に確認。','combination':'DCM公式FAQは購入木材をカットしたあと配送できると案内。木材カットと商品配達の両方を公式個店に掲載する店舗を照合。別料金、同日作業・配送枠・積込は未確定。'},LIMIT)
  add(i,svc,c,{'fee':'DCM公式FAQの通常カット単価は1回50円（税区分記載なし）。個店・加工種別の料金は別確認。','carry_in':'DCM公式FAQでは持込品のカットを行わない。通常の購入材のカットに関する案内で、別途マイスター工房や本人作業の条件は個別確認。'},COMMON)
 assert len(ids)==41
 assert 'dcm:03_0137' not in ids and 'dcm:03_6101' not in ids
 # The current official page lists the two workshop formats separately; do not transfer its staffed rules to self-service.
 check('dcm_corp_workshop','ＤＩＹをお楽しみいただけるスペースがございます。（お申込不要）','セルフみんなの工作室内にある手工具は無料')
 cs=src('dcm_corp_workshop')
 # Original 2026 DCM opening release, not merely a generic explanation.
 check('taihei_pdf','講師のサポート','買った商品をその場で加工','北海道札幌市北区太平6条3丁目2番1号','011-790-8577')
 t=src('taihei_pdf','pdf','direct_official_dated_opening_pdf_reviewed')
 add('dcm:03_0137','diy_class',t,{'worker':'2026年9月17日太平店開店の公式資料p2でDIY倶楽部の講師による制作サポートを明示。現行の1月教室告知と照合。講師の氏名・資格・人員・当日の在店は未確認。'},EXACT,2)
 add('dcm:03_0137','self_workshop',t,{'same_day':'2026年9月17日開店の公式資料p2に購入商品をその場で加工できる工作室と明記。現行個店はセルフ型・申込不要。混雑・当日空き・受付締切・設備機種は未確認。'},EXACT,2)
 # Location-matched third-party profiles. Use their own facility description, not user reviews or workshop event terms.
 locs={'iko_tottori':'03_0208','iko_kiba':'03_3002','iko_inada':'03_3003','iko_ishikawa':'03_3004','iko_nishioka':'03_3006','iko_miyamae':'03_3009','iko_hassamu':'03_3011','iko_atsubetsu':'03_3012','iko_seinan':'03_3108','iko_hachioji':'03_3206','iko_hasunuma':'03_4203'}
 def norm(x):return re.sub(r'[\s-]', '',unicodedata.normalize('NFKC',x))
 matched={}
 for k,n in locs.items():
  h=html.fromstring((base/(k+'.html')).read_bytes(),parser=html.HTMLParser(encoding='utf-8'))
  b=next(x for x in json.loads(h.xpath('string(//script[@type="application/ld+json"])'))['@graph'] if x['@type']=='LocalBusiness')
  i='dcm:'+n;st=p['stores'][i];row=m[i,'self_workshop']
  assert norm(b['name']).startswith(norm(st['official_name'])) and norm(b['address']['streetAddress']) in norm(st['address']), (k,b['name'],st)
  assert 'その場で組立・塗装' in b['description'] and 'セルフみんなの工作室' in b['description']
  assert '情報更新者：'+b['name'] in txt(k)
  host=(base/('host_'+n+'.txt'))
  if not host.exists():host=Path('/tmp/gap29')/('host_dcm_'+n+'.txt')
  phone='0'+b['telephone'].removeprefix('+81-')
  # Tokyo number formatting in the third-party directory may group digits differently.
  assert re.sub(r'\D','',phone) in re.sub(r'\D','',host.read_text()),(i,phone)
  assert 'd_self_workroom' in row['rule_ids'] and row['source_checked_at']=='2026-12-26'
  s=src(k,retrieval='direct_external_store_authored_location_matched_facility_profile_reviewed')
  matched[i]=dict(source_id=s,phone=phone)
  add(i,'self_workshop',s,{'same_day':'個店名・所在地・電話一致、情報更新者が当店DIY倶楽部と明記された外部施設紹介で、店内の材料・木工キットを購入しその場で組立・塗装できるセルフ工作室と案内。現行公式のセルフ型・申込不要と照合。外部紹介の更新時点・満室・当日の利用可能時間・乾燥保管は未確認。'},REF)
 # The shopping complex and official lesson reservation agree on the specific take-home arrangement, not workshop delivery in general.
 check('dcm_diyplace_jan','ケーキボックスに入れてお持ち帰り','2027年')
 check('ebisu_reserve','DCM DIY place','2027/01/23','ケーキボックスに入れてお持ち帰り','キャンセル待ちの登録は予約の確定ではありません')
 ep=src('ebisu_reserve');mall=src('dcm_diyplace_jan')
 add('dcm:03_6101','diy_class',ep,{'delivery':'2027年1月23日石鹸ドーナツの講座は完成品をケーキボックスに入れて持ち帰る案内。商業施設公式の1月告知と一致。完成品の配送・別講座の持ち帰り条件は未確認。'},EXACT)
 # Separate alternative routes, never counted as ordinary service matrix facts.
 pad,_=faq('padlock','南京錠の合鍵（スペアキー）は作成してもらえますか？','作成可能な商品もございます','元キーをお持ちください')
 key,_=faq('key_general','合鍵（スペアキー）の作成は行っていますか？','変形・破損キーからの複製はお断り')
 tr,_=faq('truck_reservation','貸出トラックは事前に予約できますか？','事前予約は行っておりません')
 tf,_=faq('truck_fee','トラックの貸し出しは無料ですか？','90分以内','90分以上の貸し出しは承っておりません')
 bd,_=faq('bike_delivery','購入した自転車を配送してもらうことはできますか？','可能です','配送料については店舗サービスカウンター')
 tax,_=faq('tax_free','ＤＣＭ店舗で免税対応している店舗はありますか？','DCMなんば店、DCM成田店の2店舗')
 check('ginan_photo','WEB予約は1月28日','1月29日（金）18:00','予約に空きがある場合のみ当日受付可')
 check('ginan_provider','岐阜県羽島郡岐南町八剣8丁目103番地','1家族様 2頭まで','写真データ・商品をお求めの場合は別途有料','キーホルダーは後日ご自宅への配送')
 gp=src('ginan_photo');gq=src('ginan_provider')
 check('yourmystar','2027年1月12日（火）23:59まで','2027年2月28日（日）23:59まで','10,000円（税込）以上','他のクーポンとの併用はできません','サービス提供会社との直接契約')
 ym=src('yourmystar')
 d['dcm_faq_wood_workshop_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),wood_store_ids=ids,wood_source_ids=[w,c],wood_last_published=[wd,cd],self_workroom_source_id=cs,taihei_source_id=t,external_workroom_stores=matched,ebisu_source_ids=[ep,mall],
  wood_note='公式FAQは2022年更新・2026年12月26日に現行公開を確認。カット済み木材の配送可能、配送料は店舗確認と明記。通常木材カット掲載と商品配達掲載が揃う41店に限定。配送料・配送区域・対応寸法重量・日時・現行受付枠は別確認。太平・恵比寿の個店ページは商品配達の固定掲載がないためこの照合から除外。',
  self_note='通常型工作室の申込・時間制限とセルフ型（公式申込不要、備付手工具無料）を区別。太平の公式開店資料と店舗DIY倶楽部自身が情報更新者と表示される外部個店紹介11店では購入材や木工キットのその場利用を案内。外部施設紹介の現行適用・混雑、満室、利用時間、工具機種は未確認。',
  faq_routes=dict(key_source_ids=[pad,key],truck_source_ids=[tr,tf],bike_source_id=bd,tax_source_id=tax),
  photo_event=dict(store_id='dcm:01_0214',source_ids=[gp,gq],note='2027年1月31日10〜19時のフォトレコ撮影会（店舗・提供者公式）。参加無料、1家族1枠2頭まで、犬のみ、撮影15分・案内込約30分。写真データ・商品は有料。公式店舗はWEB1/28 18時、電話1/29 18時まで、空きがあれば当日受付。提供者側は受付期限1/29 18時と表示するためWEB期限は店舗の早い方に従い、空き・予約成立は未確認。事前予約特典キーホルダーは1家族1個、後日配送（約10週目安）。通常写真プリント・美容ではなく単発イベント。'),
  cleaning_web=dict(source_id=ym,note='DCMリフォーム経由のユアマイスターWEB限定15%割引：税込注文合計10,000円以上、注文2027/1/12 23:59まで、作業2/28 23:59まで、他券併用不可。選択作業日によって価格変動。注文額12,000円なら15%割引適用時10,200円の参考（対象・追加料金・空きは別確認）。提供会社と直接契約、DCM店頭契約や店頭価格ではない。'))
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(added),'supplement',len(precision-added),'wood',len(ids),'external',len(matched))
if __name__=='__main__':main(Path(sys.argv[1]))

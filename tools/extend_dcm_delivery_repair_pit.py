"""Direct official delivery, repair intake and provider-specific same-visit car pit routes."""
import json,hashlib,sys
from pathlib import Path
from lxml import html
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='ddrp:';STATUS='dcm_delivery_repair_pit_20261226'
COMMON='chain_policy_for_listed_service';LIMIT='purpose_limited_chain_policy';PROVIDER='provider_policy_for_verified_store';EXACT='store_specific'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('dcm_delivery_repair_pit_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};added=set();precision=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*terms):assert all(z in txt(k) for z in terms),(k,terms)
 def src(k,retrieval='direct_official_public_page_reviewed'):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k;b=(base/(k+'.html')).read_bytes()
  assert md['status']==200 and hashlib.sha256(b).hexdigest()==md['sha256']
  d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval))
  return sid
 def faq(k,title,*terms):
  h=html.fromstring((base/(k+'.html')).read_bytes(),parser=html.HTMLParser(encoding='utf-8'));q=json.loads(h.xpath('string(//script[@id="__NEXT_DATA__"])'))['props']['pageProps'];r=q['knowledgeKnowledgeDetailResSsr']
  content=html.fromstring('<div>'+r['contentHTML']+'</div>').text_content()
  assert q['publicSiteContext']['host']=='faq.dcm-hc.co.jp' and r['title']==title and all(s in content for s in terms),(k,r['title'],content)
  return src(k,'direct_official_faq_full_ssr_answer_reviewed')
 def add(i,svc,sid,values,scope=COMMON,page=None):
  assert (i,svc) in m
  fs=[]
  for field,value in values.items():
   key=(i,svc,field);(added if field in m[i,svc]['unknown_fields'] or key in prior else precision).add(key)
   fs.append(dict(field=field,value=value,scope=scope,source_id=sid,source_page=page))
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 carry=faq('delivery_carry','ＤＣＭ店舗で持ち込みの荷物を配送してもらえますか？','持ち込み荷物の配送は承っておりません。')
 fee=faq('delivery_fee','店舗で購入した商品の配送料はいくらですか？','配送場所、数量、重量などにより配送料金が変わります')
 ids=[]
 for (i,svc),r in sorted(m.items()):
  if svc!='product_delivery' or r['chain']!='dcm':continue
  assert r['source_checked_at']=='2026-12-26' and r['capability_evidence']=='direct_listing'
  ids.append(i)
  add(i,svc,carry,{'carry_in':'DCM公式FAQ（2022年8月更新・2026年12月26日現行公開）では通常の商品配送で持込荷物は受け付けない。購入商品配送とは別の宅配便取次、修理品・旧品回収などの制度を一律不可とみなさない。','prohibited':'通常の商品配送では持込荷物の配送を受け付けないと公式FAQに明記。購入商品を対象とする制度。'},COMMON)
  add(i,svc,fee,{'fee_scope':'DCM公式FAQでは店舗購入商品の配送料は配送場所・数量・重量などによって変わる。具体的な料金や上限、追加料金は個店確認。家電設置等の工賃と一般の商品配送料は別。'},COMMON)
 assert len(ids)==41
 # General merchandise aftercare FAQ: not a published unconditional physical bicycle drop-off rule.
 rt=faq('repair_thirdparty','他社で購入した商品の修理はできますか？','当社取り扱いのメーカーであれば受け付けしております。','お近くのＤＣＭ店舗にてお問い合わせ')
 rb=faq('repair_otherbranch','商品の返品・交換・修理は購入した店舗と違う店舗でも対応できますか？','購入した店舗と別の店舗でも承っております。')
 rc=faq('repair_condition','返品・交換・修理の対応はしてくれますか？','商品および商品の状態などにより、ご対応が異なる','ご購入店舗もしくは最寄りのＤＣＭ店舗')
 rp=faq('repair_purchase','購入した商品が壊れてしまった場合、修理はお願いできますか？','サービスカウンターへご相談ください')
 rd=[]
 for (i,svc),r in sorted(m.items()):
  if svc!='bike_repair' or r['chain']!='dcm':continue
  assert r['source_checked_at']=='2026-12-26' and r['capability_evidence']=='direct_listing'
  rd.append(i)
  add(i,svc,rt,{'purchase_condition':'DCM公式の購入商品修理FAQでは当社取扱メーカーの商品なら他社購入品も修理受付と案内。自転車修理掲載店への別途相談経路に限定。対象メーカー・車体の状態・実際の店頭持込や有償修理・部品在庫・納期は個別確認。'},LIMIT)
  add(i,svc,rb,{'purchase_condition':'DCM公式の購入商品修理FAQではDCMの購入店とは別のDCM店舗でも修理受付の案内。メーカー製品保証・自転車専用会員制度・個別の修理可否は別条件。'},LIMIT)
  add(i,svc,rp,{'procedure':'DCM公式FAQでは購入品故障時は最寄りDCM店舗のサービスカウンターに相談。自転車修理掲載店への商品故障相談経路として記録。整備士在店・予約・持込受入・当日修理の確約なし。'},LIMIT)
  add(i,svc,rc,{'procedure':'公式FAQでは商品や状態により返品・交換・修理対応が異なるため購入店舗または最寄りDCM店舗へ問い合わせる。自転車の個別作業、当日受付、現物持参条件は未確認。'},LIMIT)
 assert len(rd)==42
 wa=faq('warranty_proof','購入した商品の保証書に購入店舗の記載がありません。','お買い上げ証明書','保証書と一緒に保管')
 wo=faq('warranty_duration','商品の保証期間はいつまでですか？','メーカーの保証期間に準じます。')
 po=faq('parts_order','商品の部品（付属品）を紛失・破損してしまいました。取り寄せはできますか？','メーカーに確認して取り寄せ可能な場合')
 pid=faq('pickup_id','見積書（注文時の控え）が手元にないのですが、店舗で商品を受け取れますか？','原則お渡ししておりません','身分証明書での本人確認')
 pp=faq('pickup_payment','店舗で商品を取り寄せした場合、支払いは注文時になりますか？','商品受け渡し時でも可能です。')
 pi=faq('pickup_inquiry','取り寄せをした商品の入荷状況を確認することはできますか？','受付店舗にて確認','お電話などで')
 oi=faq('order_item','欲しい商品が店舗になかったのですが取り寄せはできますか？','メーカーに確認して取り寄せ可能な場合')
 # Operator's public FAQ and linked exact booking selectors; no selection or booking submission.
 check('jca_products','販売したタイヤやカーオーディオなどをその場で取り付け','お客様が他のお買い物の間に取り付けを完了','店舗により取り扱いは異なります')
 jc=src('jca_products')
 check('auto_service','お買い物している間に完了します','WEB予約なら24時間いつでも利用可能','空気圧・残溝・偏摩耗・ひび割れ等のチェックを無料')
 ac=src('auto_service')
 pit={}
 for code,name,num in [('toyota','豊田店','01_0308'),('nishioka','西岡店','03_3006'),('tamano','玉野店','02_4028'),('uwajimakita','宇和島北店','02_4063'),('shimonoseki','下関店','02_4562')]:
  i='dcm:'+num;r=m[i,'auto_in_car_pit']
  assert any('AUTO IN' in z['value'] for z in r['fields']['provider'])
  target='https://autoin-reserve.rsvsys.jp/reservations/calendar/'+code
  # These are direct links from the already reviewed operator's current store pages.
  assert target in (Path('/tmp/gap30')/('auto_shop_'+code+'.html')).read_text()
  check('booking_'+code,'タイヤ交換【'+name+'】','オイル交換【'+name+'】','その他作業【'+name+'】')
  bs=src('booking_'+code,'direct_official_provider_linked_public_calendar_reviewed')
  add(i,'auto_in_car_pit',jc,{'same_day':'運営JCAの公式案内では販売したタイヤをその場で取付し、買い物中に作業を完了する利用例を掲載。AUTO IN個店でタイヤ交換・販売を照合した店舗の購入時の作業経路に限定。実際の当日枠・所要時間・持込タイヤの即日可否・完了を保証しない。'},PROVIDER)
  add(i,'auto_in_car_pit',bs,{'reservation':'提供者公式個店の直接リンク先の公開来店予約カレンダーで'+name+'のタイヤ交換・オイル交換・その他作業の選択メニューを確認。枠選択・予約送信はしておらず、予約成立や当日枠は未確認。'},EXACT)
  pit[i]=dict(source_id=bs,name=name)
 assert len(pit)==5
 # Direct future lesson: exact finished item is intended to be completed at home.
 check('ishikawa_pin','DCM 石川店','2027/01/09','おうちで色を塗ったり、イラストを描いて仕上げてください','1,000円')
 ish=src('ishikawa_pin')
 add('dcm:03_3004','diy_class',ish,{'delivery':'2027年1月9日ピンボール講座は無塗装で完成し、自宅で色塗り・絵を描いて仕上げる案内。作品の持ち帰り前提の当該講座に限定。宅配配送や別講座の条件は未確認。'},EXACT)
 d['dcm_delivery_repair_pit_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),delivery_store_ids=ids,delivery_sources=[carry,fee],repair_store_ids=rd,repair_sources=[rt,rb,rc,rp],warranty_sources=[wa,wo,po],pickup_sources=[pid,pp,pi,oi],pit_stores=pit,pit_sources=[jc,ac],ishikawa_source_id=ish,
  delivery_note='DCM公式FAQ：通常商品配送は持込荷物不可。購入品の配送場所・数量・重量等により送料が異なる。当該公式配送掲載41店と照合。持込荷物の宅配便取次や旧品回収、修理品の別制度とは区別。料金、配送範囲、日時、受付条件は購入店確認。',
  repair_note='DCM公式一般商品修理FAQ：取扱メーカーなら他社購入商品も受付、DCMの別支店でも相談可、商品状態により対応が異なる。自転車修理掲載42店の相談経路に限定。現物持込の受付、対象メーカー/車種、実作業、当日枠は未確認。保証期間はメーカー保証に準じ、購入証明書と保証書を保管、部品取り寄せはメーカーが供給可能な場合。保証書の物理持参必須とは断定しない。',
  pickup_note='DCM店頭取り寄せ（閉店した旧オンラインとは別）：メーカーが取り寄せ可能なら受注、支払いは商品受渡し時でも可。見積書（注文控え）がないと原則受渡し不可、身分証明書で本人確認できる場合は受取り可能。入荷状況は受付店舗に電話確認。固定対象のコーナン店舗受取・DCM旧オンラインには適用しない。',
  pit_note='AUTO IN/JCAの公式5個店から直接リンクされる公開予約画面でタイヤ交換等のメニューを確認。一般案内は販売タイヤをその場で取り付ける買い物中の作業例。WEB予約は24時間利用可能だが当日枠・所要時間・作業完了は個店確認。別の無料タイヤチェックは空気圧・残溝・偏摩耗・ひび割れ等、交換工賃や現行枠とは別。南生駒は運営同一性未確認につき除外。')
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(added),'supplement',len(precision-added))
if __name__=='__main__':main(Path(sys.argv[1]))

"""Separate purchased bicycle repair enquiries from general repair availability."""
import hashlib,json,sys
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
P='bpc:';STATUS='bike_purchase_contact_20261226';LIMIT='purpose_limited_chain_policy'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('bike_purchase_contact_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 m={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']};sources={s['id']:s for s in d['sources']};added=set();precision=set()
 def check(k,*ts):
  t=(base/(k+'.txt')).read_text()
  assert all(x in t for x in ts),(k,ts)
 def src(k):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.html')).read_bytes()).hexdigest()==md['sha256']
  s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval='direct_official_public_page_reviewed')
  d['sources'].append(s);sources[sid]=s
  return sid
 check('kfaq','ご購入いただいた商品の機能・不具合・修理についてのご質問','ご購入店舗までお電話にてお伝えください','ご返答にお時間をいただく場合','営業時間外のお問い合わせはお受けしておりません')
 k=src('kfaq')
 ids=[]
 for (i,svc),r in sorted(m.items()):
  if svc!='bike_repair' or r['chain']!='kohnan':continue
  assert r['capability_evidence']=='direct_listing' and r['source_checked_at']=='2026-12-26' and r['source_url'].endswith('/'+i.split(':')[-1])
  assert 'direct:'+i in r['detail_source_ids']
  ids.append(i)
  values={'purchase_condition':'コーナン公式FAQでは当社購入商品の不具合・修理は購入店舗への電話相談を案内。自転車の簡易修理掲載店で購入した車の相談時に限定した経路。他店購入車の修理不可・購入必須とは判断できない。実作業の受入・保証適用は個別確認。',
          'procedure':'当社購入商品の不具合・修理は購入店へ電話で問い合わせる公式案内。確認・回答に時間を要する場合あり、営業時間外は問い合わせ受付なし。店頭修理受付時間・締切・整備士の在店・予約・当日完了は未確認。'}
  fs=[]
  for field,value in values.items():
   key=(i,svc,field)
   (added if field in r['unknown_fields'] or key in prior else precision).add(key)
   fs.append(dict(field=field,value=value,scope=LIMIT,source_id=k,source_page=None))
  d['records'].append(dict(store_id=i,service_id=svc,source_id=k,fields=fs,price_examples=[],status=STATUS))
 assert len(ids)==65
 check('kefaq','eショップにてご注文いただいた商品','修理および修理部品の供給対応を終了している場合','商品名および機種名','ご注文年月日','故障または異常の内容')
 o=src('kefaq')
 products={}
 for key,jan in [('bike_a','4548927069213'),('bike_b','4548927069220'),('bike_c','4548927067134')]:
  check(key,jan,'店舗受取限定商品','配送ではご注文いただけません','ご注文後はキャンセルできません','自転車1台ご購入につき無料で1台お引き取り可能','防犯登録は店舗にて承っております')
  products[jan]=src(key)
 check('gardensmall','06-6136-5737','免税（TAX FREE）')
 g=src('gardensmall')
 assert ('kohnan:804','tax_free_service') not in m
 d['bike_purchase_contact_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),store_ids=ids,source_ids=[k,o],product_sources=products,
   note='購入店で購入した車の不具合・修理の電話相談と、他店購入車を含む通常店頭修理は別。購入店舗営業時間外は電話相談を受け付けない。整備士の実在店・修理受付時間・予約・当日作業・他店購入車の可否は未確認のまま。eショップ注文品の修理は問い合わせフォームへ、氏名住所電話・商品機種名・注文日・症状を記載し取扱説明書を確認。修理部品供給終了の場合あり。保証書の対象期間と注文証明を確認。店頭持参必須・保証修理確約ではない。',
   product_note='掲載の3商品は店舗受取限定、配送不可・取り寄せ注文後の取消不可、試乗不可、購入1台につき旧車1台無料引取、防犯登録は店頭で案内。購入時条件であり、通常店頭修理の可否ではない。対象店・在庫は未照合。',
   gardens_tax_reference=dict(source_id=g,store_id='kohnan:804',note='商業施設公式の個店紹介に免税表示あり。固定比較の免税サービス掲載行は追加せず、実施方式、対象者、最低金額、受付時間は未確認。'))
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(added),'supplement',len(precision-added))
if __name__=='__main__':main(Path(sys.argv[1]))

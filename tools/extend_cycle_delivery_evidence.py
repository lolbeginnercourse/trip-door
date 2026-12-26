"""Exact TS inspection registry; DCM truck/cycle guidance; Kohnan scoped delivery links."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='cycle_delivery_20261226'
COMMON='chain_policy_for_listed_service';EXACT='store_specific_official_directory';PROVIDER='provider_policy_for_verified_store';LIMIT='purpose_limited_chain_policy'
def main(src,host):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('cdel:')]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 def source(k,detail=False,title=None):
  m=json.loads((src/(k+('.meta.json' if detail else '.json'))).read_text());p=src/(k+('.json' if detail else '.html'))
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
  sid='cdel:'+k
  if sid not in sources:
   s=dict(id=sid,url=m['url'],title=title or m['title'].strip(),checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_public_locator_data' if detail else 'direct_official_public_page_reviewed')
   if detail:s.update(endpoint=m['endpoint'],request_fields=m['request_fields'],locator_decoder_url='https://www.tmt.or.jp/common/js/tmtsearch.js',locator_decoder_sha256=hashlib.sha256((src/'tmtsearch.js').read_bytes()).hexdigest())
   sources[sid]=s;d['sources'].append(s)
  return sid
 def txt(k):return (src/(k+'.txt')).read_text()
 def add(i,svc,sid,fields,scope=COMMON,line=None):
  assert svc in stores[i]['listings'] and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=line,source_page=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
 def digits(s):return re.sub(r'\D','',norm(s))
 faq=source('ts_faq');policy=source('ts_policy')
 assert '購入した店でなくても点検整備を受けてＴＳマークを貼る' in txt('ts_faq')
 assert '部品代は別料金' in txt('ts_faq') and '点検整備を受けずにＴＳマークだけを貼ることはできません' in txt('ts_faq')
 assert '作業場が５平方メートル以上' in txt('ts_policy') and '検査器具' in txt('ts_policy')
 js=(src/'tmtsearch.js').read_text()
 assert 'kind"] == "1"' in js and 'kind_info_red">赤色TSマーク' in js
 matches=json.loads((src/'ts_matches.json').read_text());verified=[]
 conflicts={'dcm:03_3207':'協会所在地は旧住所、上尾市大字壱丁目字上原397。DCM現行は壱丁目北29番地16。','dcm:03_4302':'協会所在地は勝島1丁目6番22号 WIRA大井2、DCM現行は勝島1丁目6番16号 ウィラ大井1F。'}
 for i,x in matches.items():
  if i in conflicts:continue
  k='ts_detail_'+i.replace(':','-');j=json.loads((src/(k+'.json')).read_text())['list'][x['key']]
  assert j['id']==x['key'] and norm(j['name'])==norm(stores[i]['official_name']) and j['kind']=='1'
  p=host/(i.replace(':','-')+'.html');assert hashlib.sha256(p.read_bytes()).hexdigest()==sources['direct:'+i]['sha256']
  root=html.parse(str(p));assert any(digits(j['tel']) in digits(e.text_content()) for e in root.xpath('//tr[th[contains(.,"電話番号")]]'))
  # The name, phone, municipality and lot were cross-checked; two old/adjacent addresses above excluded.
  # Use the actual browser-visible detail result and original prefecture list.
  index=source('ts_'+x['pref'])
  idx=html.parse(str(src/('ts_'+x['pref']+'.html')))
  assert any(a.get('key')==x['key'] and norm(a.text_content())==norm(j['name']) for a in idx.xpath('//a[@class="shop_link"]'))
  detail=source(k,True)
  add(i,'bike_repair',detail,{'provider':'公益財団法人日本交通管理技術協会の自転車安全整備店検索で店舗名・番地・電話'+j['tel']+'を照合。赤色TSマーク取扱掲載。個店担当者の当日在店は別確認。','worker':'協会の自転車安全整備店登録掲載（赤色TSマーク）。点検整備を行う有資格者の勤務要件がある。個別の整備士在店・作業可否は未確認。'},EXACT)
  add(i,'bike_repair',faq,{'carry_in':'TSマーク点検整備では購入店以外の自転車も整備店で点検・貼付を受けられる制度。普通自転車か、実際の店頭受付・通常修理・持込部品可否は別確認。','purchase_condition':'TSマーク点検整備は自転車を購入した店に限定されない制度。コーナン・DCM等通常の修理料金や会員特典とは区別。','eligible_user':'TSマーク点検の対象は安全な普通自転車。団体・会社名義での貼付も制度上可能。個別車両・用途の受付は店舗確認。','fee':'TSマーク貼付には有料の点検整備が必要。交換部品代は別。個店の点検料金・総額未確認。','fee_scope':'TSマーク制度の料金は点検整備料金であり、点検後の交換部品代は別料金。通常修理・メンテナンスパックとは別適用。','prohibited':'点検整備なしのTSマーク単体貼付は不可。普通自転車基準を満たす必要あり。','combination':'TSマーク点検整備後、普通自転車の安全確認時に付帯保険のあるマーク貼付。防犯登録制度とは別であり、その登録を代替しない。','procedure':'整備士による点検整備と安全確認後、TSマークを貼付して付帯保険加入書を受領。現実の受付・予約・当日施工は個店確認。','quantities':'TSマークの有効期間は点検基準日から1年間。普通自転車の基準例は長さ190cm以下・幅60cm以下・2輪又は3輪。'},PROVIDER)
  add(i,'bike_repair',policy,{'equipment':'協会の登録要件は作業場5平方メートル以上、道路から自転車持込可能、点検整備工具・検査器具の備付。個店の機器型番・台数は未確認。'},PROVIDER)
  verified.append(i)
 assert len(verified)==29
 # Current DCM bicycle feature explicitly directs store purchase transport to service counter with driver's licence.
 f=source('d_cycle_feature');cy=source('d_cycle_actual')
 assert '免許証をお持ちの上、サービスカウンターまで' in txt('d_cycle_feature') and 'DCMの店舗でお買い上げの商品の運送に限ります' in txt('d_cycle_feature')
 assert '運送便宅配時の引き取りやご自宅への回収はお承りできません' in txt('d_cycle_actual')
 truck=[];cycle_department=[]
 for i,s in stores.items():
  if s['chain_key']!='dcm':continue
  if 'truck_rental' in s['listings']:
   add(i,'truck_rental',f,{'eligible_user':'購入商品の運搬目的で本人の運転免許証を提示する案内。車両に必要な免許種類・個別貸出可否は店舗確認。','bring_items':'運転免許証持参。','procedure':'DCMの購入品運搬用貸出について免許証を持参しサービスカウンターへ。事前予約不可・空車は別確認。','provider':'DCM店舗サービスカウンターが貸出受付窓口。現場の車種・管理条件は店舗確認。'})
   truck.append(i)
  if 'dcm_cycle_department' in s['listings']:
   cycle_department.append(i)
   if 'truck_rental' in s['listings']:
    add(i,'truck_rental',cy,{'combination':'DCMサイクルで購入した自転車の持帰りに無料トラック（原則往復90分）を案内。貸出車両・空き・免許要件は個店確認。'})
   if 'product_delivery' in s['listings']:
    add(i,'product_delivery',cy,{'fee':'購入自転車の宅配は有料。個店配送料金・他品目の金額は未確認。','combination':'DCMサイクルの購入自転車宅配案内。不要自転車の通常店頭引取とは別で、運送便宅配時の回収不可。スタッフ宅配時引取はサイクルフィールド等での明示条件に限る。'})
   if 'bike_repair' in s['listings']:
    add(i,'bike_repair',cy,{'combination':'DCMサイクルの修理・調整で預かる間、無料代車の共通案内あり。台数限定で個店の確保・利用可否は要確認。'})
 # Kohnan online bicycle pickup purchase aftercare, not an ordinary repair policy.
 kp=source('k_cycle_plan');kb=source('k_bike_pickup');kc=source('k_contact')
 assert '新車お買い上げ当日のみ' in txt('k_cycle_plan') and 'あわせて年間3回まで' in txt('k_cycle_plan') and '無料搬送距離10㎞まで' in txt('k_cycle_plan')
 assert 'ライト版' in txt('k_cycle_plan') and '6,900円' in txt('k_cycle_plan') and '3,900円' in txt('k_cycle_plan')
 assert 'ご注文時に防犯登録も一緒に' in txt('k_bike_pickup') and '専門知識を持つ店舗スタッフ' in txt('k_bike_pickup')
 assert '配達区域、配達料金につきましては' in txt('k_contact')
 # Existing wood-cut source already verified; expose reverse route without claiming new local discoveries.
 old=Path('/tmp/gap-research/k_wood.html');om=json.loads((old.with_suffix('.json')).read_text());assert hashlib.sha256(old.read_bytes()).hexdigest()==om['sha256']
 kt='cdel:k_wood_link'
 sources[kt]=dict(id=kt,url=om['url'],title=om['title'],checked_jst=om['checked_jst'],sha256=om['sha256'],retrieval='direct_official_public_page_reviewed');d['sources'].append(sources[kt])
 assert '持ち帰りが難しい場合は、「商品配送サービス」' in old.with_suffix('.txt').read_text()
 k_delivery=[];k_combo=[];bike_pickup=[];cycle_combo=[]
 for i,s in stores.items():
  if s['chain_key']!='kohnan':continue
  if 'product_delivery' in s['listings']:
   add(i,'product_delivery',kc,{'procedure':'店舗購入商品の配送区域・配送料は購入店へ直接問い合わせる公式案内。実際の予約・配送日・支払い手順は店舗確認。'})
   k_delivery.append(i)
   if 'wood_cut' in s['listings']:
    add(i,'product_delivery',kt,{'combination':'木材カット・商品配送サービスの両掲載がある店で、購入してカットした木材も配送を相談できる公式案内。対象区域・寸法・送料・日時は個店確認。'})
    k_combo.append(i)
  pickup=s['listings'].get('store_pickup_order')
  if pickup and any('自転車' in e['raw_name'] for e in pickup['evidence']):
   add(i,'store_pickup_order',kb,{'provider':'コーナンeショップ注文と指定店舗スタッフの組立・点検・受渡しの連携。自転車店舗受取の対象商品・準備完了は個別確認。','combination':'自転車注文時の防犯登録申込と、新車購入時の別途有料あんしんプラン案内あり。受取可能・料金・適用区域は個別確認。'})
   bike_pickup.append(i)
   if 'bike_repair' in s['listings']:
    add(i,'bike_repair',kp,{'combination':'店頭簡易修理とは別制度として、コーナン新車購入当日加入のあんしんプラン（通常版1年3,900円・3年6,900円、税込）を選ぶと対象地域の出張修理、搬送合計年3回まで。部品代・超過別、ライト版出張修理なし。既存の他店購入車・通常修理には転用不可。'})
    cycle_combo.append(i)
 d['cycle_delivery_review']={'ts_exact':verified,'ts_address_conflicts':conflicts,'truck_stores':truck,'cycle_department':cycle_department,'k_delivery_inquiry':k_delivery,'k_cut_delivery_reverse_links':k_combo,'k_bike_pickup':bike_pickup,'k_bike_purchased_plan_combination':cycle_combo}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print({k:len(v) for k,v in d['cycle_delivery_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

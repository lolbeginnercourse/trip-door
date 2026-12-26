"""Welfare product trial routes with individual manufacturer and store evidence."""
import collections,hashlib,json,re,sys
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='wpt:';STATUS='welfare_product_trial_20261226'
LIMIT='provider_policy_for_verified_store';COMMON='chain_policy_for_listed_service';EXACT='store_specific_provider_reviewed';DATED='dated_local_service_directory_reference'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('welfare_product_trial_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};sources={s['id']:s for s in d['sources']};added=set();precision=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*ts):assert all(t in txt(k) for t in ts),(k,ts)
 def src(k,ext='html',retrieval='direct_official_public_page_reviewed'):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.'+ext)).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval);sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,svc,sid,values,scope=LIMIT,page=None):
  assert (i,svc) in m
  fs=[]
  for k,v in values.items():
   key=(i,svc,k);missing=k in m[i,svc]['unknown_fields'] or key in prior
   fs.append(dict(field=k,value=v,scope=scope,source_id=sid,source_page=page))
   if missing:added.add(key)
   else:precision.add(key)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 svc='welfare_support_department'
 stores={
 '0205':('星が浦','星が浦大通2丁目6番36','0154-54-2115'),
 '3003':('稲田','稲田町南9線西9','0155-49-1160'),
 '3006':('西岡','西岡1条8丁目8','011-858-1717'),
 '3009':('宮前','南7条通19丁目2182-83','0166-39-1727'),
 '3011':('発寒追分通','発寒9条14丁目516','011-669-3605'),
 '3012':('厚別東','厚別東5条1丁目2番10','011-809-5008'),
 '3108':('盛南','向中野7丁目16番77','019-631-1582')}
 check('ayumi','実際に『あゆみシューズ』を手にとってお試しいただけるよう')
 check('ayumi_faq','補装具や靴下を履いた状態での計測をお願いします','左右で異なるサイズのご購入が可能です。','片足のみ購入')
 ayumi_list=src('ayumi');faq=src('ayumi_faq');welfare=src('welfare_list')
 check('yourtone_qa','デモ機の貸出しを１週間行っております。','第一医科株式会社','電制コムテック株式会社 ブランド事業部','実機をお試しできます。','「見積書」が必要な場合は')
 check('yourtone_store','オンラインショップからご購入の場合、日常生活用具の給付を','受けることはできません')
 check('yourtone_news','2020年5月27日','店頭にデモ機を設置しております')
 check('yourtone_contact','事前に修理規約へご同意')
 yl=src('yourtone_store');yq=src('yourtone_qa');yn=src('yourtone_news');yc=src('yourtone_contact')
 al=src('active');shoe={};sleep={};voice={}
 for suffix,(name,addr,phone) in stores.items():
  i='dcm:03_'+suffix;host='host_'+suffix
  # Current specialized shop directory, not a similar name or neighboring outlet.
  assert name+'店' in txt(host);assert addr in re.sub(r'\s+','',txt(host)) or suffix=='3003'
  assert phone.replace('-','') in re.sub(r'[-\s]','',txt('welfare_list')),(suffix,phone)
  h=src(host);check('yourtone_store',name+'店',phone)
  voice[i]=dict(source_ids=[yl,yq,welfare,h],phone=phone)
  add(i,svc,yl,{'equipment':'製造元の公式取扱店一覧で電気式人工喉頭ユアトーンを'+name+'店（福祉窓口）と個別照合。製造元FAQは店頭実機体験を案内。機種別の展示・在庫・貸出可否は訪問前に確認。','provider':f'ユアトーンのメーカー公式取扱店情報にDCM福祉専門窓口 {phone}。修理・貸出のメーカー窓口と別。'},LIMIT)
  add(i,svc,yq,{'procedure':'ユアトーンの給付申請は居住市区町村に確認し、見積書は当該福祉窓口または第一医科へ相談。1週間デモ機貸出の問い合わせは第一医科または電制コムテック。DCMの1週間貸出とは区別。','fee_scope':'日常生活用具給付の申請・助成は自治体の条件による。オンライン購入は給付対象外とメーカーが案内。店頭価格・自己負担額は未確定。'},LIMIT)
  if suffix=='0205':continue
  k='ayumi_'+suffix;check(k,name+'店',phone,'あゆみシューズ推奨店','福祉用具')
  a=src(k);shoe[i]=dict(source_ids=[a,ayumi_list,faq,welfare,h],phone=phone)
  add(i,svc,a,{'equipment':'徳武産業公式のあゆみシューズ推奨店に個別掲載。靴・杖などの種類を選べる案内あり。特定サイズ・商品在庫と試着時間は個店へ。','provider':f'あゆみシューズ推奨店のメーカー個店ページで福祉専門電話 {phone} と店舗を照合。公式の専門窓口一覧と突合。'},LIMIT)
  add(i,svc,faq,{'carry_in':'あゆみシューズ推奨店の試着に関連するメーカーのサイズ選び案内では、普段の補装具・靴下を着用した状態で採寸を推奨。装着した状態での靴選びのための限定的根拠。任意の持込品の修理・加工、店による採寸作業の確約は未確認。','bring_items':'あゆみシューズ選びで普段着用する補装具・靴下を使用した採寸をメーカーが推奨。左右の足それぞれのサイズを確認する。持参が全福祉用具の必須要件という意味ではない。','quantities':'あゆみシューズはメーカー共通仕様で左右異なるサイズ・片足のみの購入が可能（一部商品除く）。個店の取り寄せ日数・対象品・在庫は未確定。'},LIMIT)
 for suffix,k in [('3012','active2_3012'),('3006','active2_3006'),('3011','active_3011'),('0205','active_0205')]:
  name,addr,phone=stores[suffix];i='dcm:03_'+suffix
  check(k,name+'店','お電話で予約する','店舗体験を予約する');s=src(k)
  if suffix=='0205':
   check(k,'011-669-3605');assert phone not in txt(k)
   sleep[i]=dict(source_ids=[s,welfare,src('host_'+suffix)],phone=phone,verified_reservation=False,note='メーカー掲載の住所は星が浦だが掲載電話・地図リンクは発寒追分通店に一致。誤案内防止のためメーカー側の予約リンクは採用せず、DCM専門窓口の電話を確認先として提示。')
   continue
  check(k,phone)
  sleep[i]=dict(source_ids=[s,welfare,src('host_'+suffix)],phone=phone,verified_reservation=True,note='メーカー個店ページで体験の電話予約を案内。')
  add(i,svc,s,{'reservation':'Active Sleepの製品体験はメーカー個店ページで電話予約を案内。住所・専門窓口電話が一致。介護保険貸与やその他商品相談の予約必須・当日の空きは未確認。','equipment':'パラマウントベッド Active Sleepの公式体験店舗に掲載。特定モデルの展示・体験枠は要確認。'},LIMIT)
 d['welfare_product_trial_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),shoe=shoe,sleep=sleep,voice=voice,voice_source_ids=[yl,yq,yn,yc],shoe_source_ids=[ayumi_list,faq],sleep_source_ids=[al],scope='介護保険貸与、靴の購入、電気式人工喉頭の給付・購入、ベッドの製品体験を別経路として扱う。メーカー掲載の実機試用は在庫や当日利用を保証しない。ユアトーンの1週間貸出は第一医科・電制コムテックへ問い合わせ。石川は固定母数の福祉行なしのため追加しない。')
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(added),'supplement',len(precision-added),'breakdown',collections.Counter(s for _,s,_ in added))
if __name__=='__main__':main(Path(sys.argv[1]))

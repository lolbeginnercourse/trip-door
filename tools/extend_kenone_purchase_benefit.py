"""Reviewed provider product pages: purchase-linked discount only, not a service prerequisite."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='kenone_purchase_benefit_20261227'
P='kenpack57:'
# Manually reconciled official host location and provider location (including notation differences).
LOC={
 'kohnan:149':('倉敷北浜店','岡山県倉敷市北浜町3-6','086-435-3580'),
 'kohnan:158':('精華台店','京都府相楽郡精華町精華台6丁目2','0774-95-9700'),
 'kohnan:221':('中もず店','大阪府堺市北区中百舌鳥町3-428-2','072-240-2050'),
 'kohnan:353':('国道171号向日町店','京都府向日市森本町佃15番地','075-922-2522'),
 'kohnan:807':('八王子高尾店','東京都八王子市東浅川町546番地20','042-669-0062'),
 'dcm:03_3014':('DCM恵庭店','北海道恵庭市恵み野里美2丁目15番地','0123-25-8808'),
 'kohnan:101':('関目店','大阪府大阪市城東区関目1-4-1','06-6935-4044'),
 'kohnan:166':('JR今宮駅前店','大阪府大阪市浪速区浪速東3-1-20','06-4392-2266'),
 'kohnan:171':('名谷店','兵庫県神戸市垂水区名谷町3487-2','078-794-7911'),
 'kohnan:211':('小束山店','兵庫県神戸市垂水区多聞町868-939','078-797-6788'),
 'kohnan:230':('亀岡篠店','京都府亀岡市篠町野条井ホラ9-1','0771-25-4177'),
 'kohnan:232':('廿日市陽光台店','広島県廿日市市陽光台4丁目3-3','082-938-2522'),
 'kohnan:234':('堺店','大阪府堺市堺区石津北町90-3','072-241-5557'),
 'kohnan:245':('加西店','兵庫県加西市北条町北条110-1','0790-42-1121'),
 'kohnan:287':('羽曳野西浦店','大阪府羽曳野市西浦1547','072-958-9942'),
 'kohnan:314':('堺高須店','大阪府堺市堺区高須町1-1-38','072-275-9488'),
 'kohnan:339':('大津瀬田川店','滋賀県大津市瀬田1-1-1','077-545-0003'),
 'kohnan:345':('本山店','兵庫県神戸市東灘区本山南町6丁目6-27','078-862-6161'),
 'kohnan:387':('富田林錦織店','大阪府富田林市錦織北二丁目14番55号','0721-69-7746'),
 'kohnan:48':('外環八尾山本店','大阪府八尾市服部川1丁目101-1','072-975-6433'),
 'kohnan:52':('灘大石川店','兵庫県神戸市灘区下河原通5-1-8','078-803-2010'),
 'kohnan:63':('亀岡大井店','京都府亀岡市大井町北金岐柿木原4-1','0771-25-6560')
}
def norm(x):return re.sub(r'\s+','',unicodedata.normalize('NFKC',x))
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('kenone_purchase_benefit_review',{}).get('new_keys',[])}
 d['records']=[x for x in d['records'] if x.get('status')!=STATUS];d['sources']=[x for x in d['sources'] if not x['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 products=json.loads((base/'products.json').read_text());assert set(products)==set(LOC)
 def source(k,terms):
  md=json.loads((base/(k+'.json')).read_text());b=(base/(k+'.html')).read_bytes();t=(base/(k+'.txt')).read_text()
  assert md['status']==200 and hashlib.sha256(b).hexdigest()==md['sha256'],k
  assert all(norm(x) in norm(t) for x in terms),(k,terms)
  sid=P+k
  d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval='direct_official_public_page_reviewed'))
  return sid,t
 support,_=source('support',('トリミング割引チケット','あんしんサポートの料金は生体代金に含まれておりません'))
 keys=[]
 for i,k in sorted(products.items()):
  svc='pet_grooming';f='purchase_condition';r=m[i,svc]
  key=(i,svc,f);assert f in r['unknown_fields'] or key in prior
  name,address,phone=LOC[i]
  sid,t=source(k,('取扱店舗',name,address,phone,'トリミング割引チケット','あんしんサポートの料金は生体代金に含まれておりません'))
  assert '成約済' not in t and norm(name) in norm(t.split('取扱店舗',1)[1]),(i,k)
  assert any('ケン' in x['value'] or 'ken-one.net' in x.get('source_url','') for x in r['fields']['provider']),i
  value='ケン＆ワンの当該併設店の生体販売個別ページで、別料金の購入サポートパックにトリミング割引チケットが含まれる掲載を確認（2026-12-27時点）。その購入特典に限る。通常の美容利用に生体購入が必須とは確認できない。対象施術・割引額・期限・利用店舗・実際の受付・担当者は未確認。'
  # Separate the specific listed benefit from actual trimming eligibility, fees, and service provider identity.
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=f,value=value,scope='provider_policy_for_verified_store',source_id=sid,source_page=None)],price_examples=[],status=STATUS))
  keys.append(key)
 d['kenone_purchase_benefit_review']=dict(new_keys=keys,support_source_id=support,source_ids=[P+k for k in products.values()],not_transferred=['通常のトリミング利用に購入必須','割引額・有効期限・対象店・対象施術','生体販売価格やパック料金を美容料金に転用','担当事業者の同一性','商品一覧なしの高槻城西店','固定対象外の別店'],store_matches=[dict(store_id=i,provider_location=LOC[i][1],provider_phone=LOC[i][2]) for i in sorted(LOC)])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new scoped cells',len(keys))
if __name__=='__main__':main(Path(sys.argv[1]))

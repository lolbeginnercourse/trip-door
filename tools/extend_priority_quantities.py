"""Previously unmodeled quantity conditions from directly rechecked official material."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='priority_quantities_20261227'
def norm(x):return re.sub(r'\s+','',unicodedata.normalize('NFKC',x))
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('priority_quantities_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
 src={x['id']:x for x in d['sources']};p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 plan='brs:k_cycle_plan_current';gov='phd:chiba_register'
 meta=json.loads((base/'current_plan.json').read_text());sha=hashlib.sha256((base/'current_plan.html').read_bytes()).hexdigest()
 assert meta['status']==200 and sha==meta['sha256']==src[plan]['sha256']
 assert hashlib.sha256((base/'matsudo.pdf').read_bytes()).hexdigest()==src[gov]['sha256']
 t=(base/'current_plan.txt').read_text()
 assert all(norm(s) in norm(t) for s in ('1箇所だけでなく、2箇所以上の損傷があった場合','サービス内容に該当するトラブルである場合は、2箇所異常でも無償修理の対象（部品代は有償）','年間3回まで','新車お買い上げ当日のみ','出張修理サービスは一部エリア'))
 keys=[]
 def add(i,s,sid,val,scope,page=None):
  key=(i,s,'quantities');assert 'quantities' in m[i,s]['unknown_fields'] or key in prior
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field='quantities',value=val,scope=scope,source_id=sid,source_page=page)],price_examples=[],status=STATUS));keys.append(key)
 # Only the previous independently verified service/region cohort. New fact: FAQ
 # explicitly includes multiple damaged locations; not just moving the already-known annual cap.
 verified={r['store_id'] for r in d['records'] if r['source_id']==plan and r['service_id']=='bike_repair'}
 assert len(verified)==61
 for i in sorted(verified):
  k=(i,'bike_repair','quantities')
  if 'quantities' in m[i,'bike_repair']['unknown_fields'] or k in prior:
   add(i,'bike_repair',plan,'新車購入当日加入のあんしんプラン通常版・対象地域の出張修理に限り、公式FAQは対象トラブルなら損傷2か所以上でも無償作業対象（部品代有償）と明記。搬送・出張修理合計年3回、搬送無料10kmまでという制度条件と併せて確認。通常店頭修理の作業数・料金・修理可能性は未確認。','purpose_limited_chain_policy')
 # Registered numbers refer to preservation business, not actual lodging capacity.
 pages=(base/'matsudo.txt').read_text().split('\f')
 targets=[('kohnan:805',29,('ペットプラザ松戸','五香店','松戸市五香８－４','４－６ホームセン','犬(9), 猫(1)','24-松健福','438-7','保管'),'24-松健福438-7','犬9・猫1','松戸五香店'),('kohnan:282',31,('ペットプラザ','流山店','流山市南流山９－','１６－１コーナン','犬(3), 猫(3)','14-松健福','267-7','保管'),'14-松健福267-7','犬3・猫3','南流山店')]
 for i,page,terms,num,count,name in targets:
  text=pages[page-1];assert all(norm(s) in norm(text) for s in terms),(i,terms)
  assert any(num in f['value'].replace(' ','') for r in d['records'] if r['store_id']==i for f in r['fields'] if f['field']=='provider'),i
  add(i,'pet_hotel',gov,f'千葉県の2026-09-30第一種動物取扱業者登録簿p.{page}でペットプラザ{name}（保管登録{num}）の主として取り扱う動物の種類・数は{count}と記載。保管登録は美容・宿泊等を含み得る。ホテル専用定員、個室数、猫の現行受付、空き、追加枠を保証しない。','store_specific_official_directory',page)
 d['priority_quantities_review']=dict(new_keys=sorted(keys),rechecked_jst='2026-12-27',source_ids=[plan,gov],sha256=[src[plan]['sha256'],src[gov]['sha256']],not_transferred=['年度3回だけを既存併用欄から転記','補償の家族条件を出張修理資格と同一視','複数損傷の出張条件を通常店頭修理に転用','登録数を宿泊専用定員に転用','松戸の別店・販売登録数','道路サービスの再委託者を店舗整備事業者と同一視'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(keys))
if __name__=='__main__':main(Path(sys.argv[1]))

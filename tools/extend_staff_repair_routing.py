"""Add narrowly scoped, source-checked staff role and workshop service routing."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
P='srr:'; STATUS='staff_repair_routing_20261226'; SCOPE='chain_staff_role_example_for_listed_service'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or '')).replace('ヶ','ケ')
 def addressnorm(s):return re.sub(r'(番地の|番地|丁目|丁|番|号|[-−ー‐]|の|大字|字)','',norm(s).translate(str.maketrans('一二三四五六七八九','123456789')))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,folder=None,kind='direct_official_public_page_reviewed'):
  folder=folder or src;sid=P+k
  if sid not in sources:
   m=json.loads((folder/(k+'.json')).read_text());raw=(folder/(k+'.html')).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,svc,sid,fields,scope):
  assert (i,svc) in matrix and sid in sources
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 def card(i,label):
  j=i.split(':')[1]
  for f,k in [(src,'k_'+j),(src,'k_cycle_'+j),(Path('/tmp/gap23'),'k_'+j),(Path('/tmp/gap21'),'k_'+j),(Path('/tmp/gap22'),'k_'+j)]:
   if not (f/(k+'.json')).exists():continue
   tr=html.parse(str(f/(k+'.html')))
   if norm(stores[i]['official_name']) not in {norm(x.text_content()) for x in tr.xpath('//h1|//h2')}:continue
   if label not in {norm(x.text_content()) for x in tr.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," details-call ")]//span[contains(@class,"font-weight-bold")]')}:continue
   sid=source(k,f);assert sources[sid]['url']==stores[i]['source_url'];return sid
  return None
 assert 'パンクや故障などの修理、保険のご相談などにも対応します' in txt('k_job')
 assert 'サービスカウンターでの商品に関するお問い合わせ対応や合鍵作成、木材カットなどが基本的な業務' in txt('k_employee')
 assert '加工スペースとレンタル工具を解放するサービス' in txt('k_labo')
 job=source('k_job');key=source('k_employee',kind='direct_employer_authored_recruitment_profile_reviewed');labo=source('k_labo')
 review={};skips=[]
 for (i,svc),r in matrix.items():
  if r['chain']!='kohnan':continue
  if svc=='bike_repair' and 'procedure' in r['unknown_fields']:
   host=card(i,'自転車簡易修理・調整')
   if not host:skips.append((i,svc));continue
   add(i,svc,job,{'procedure':'コーナン公式採用業務の紹介では自転車コーナーがパンク・故障等の修理相談にも対応。公式個店に簡易修理・調整が掲載されるため、自転車売場への症状相談が一般的な入口。個店の受付時間・予約・担当者の在店・修理可否は未確認。'},SCOPE)
   review[i+':'+svc]={'card_source_id':host,'role_source_id':job}
  if svc=='key_making' and i!='kohnan:76' and 'procedure' in r['unknown_fields']:
   host=card(i,'合鍵作成')
   if not host:skips.append((i,svc));continue
   add(i,svc,key,{'procedure':'コーナン商事の採用掲載業務例ではサービスカウンターで合鍵作成を担当する案内。個店の公式合鍵作成掲載と併せ、店頭で対象品と見積を相談する一般的な入口。個店の担当窓口、鍵種、料金、受付時間を確約するものではない。'},SCOPE)
   review[i+':'+svc]={'card_source_id':host,'role_source_id':key}
  if svc=='self_workshop' and 'provider' in r['unknown_fields']:
   host=card(i,'セルフ工房')
   if not host:skips.append((i,svc));continue
   add(i,svc,host,{'provider':stores[i]['official_name']+'の公式掲載セルフ工房。チェーン公式利用案内は利用店舗で購入した材料等の加工スペースとして提供する制度。専属担当者の配置は未確認。'},'store_specific')
   review[i+':'+svc]={'card_source_id':host,'policy_source_id':labo}
 matched=[]
 for i,m in json.loads((src/'job_matches.json').read_text()).items():
  k='job_'+i.split(':')[1];t=txt(k);st=stores[i];host=card(i,'自転車簡易修理・調整')
  if not host or 'ホームセンター内のサイクル売り場で、自転車の整備・点検・修理' not in t or 'コーナン商事株式会社' not in t or addressnorm(st['address']) not in addressnorm(t):
   skips.append((i,'job_exact'));continue
  sid=source(k);assert sources[sid]['url']==m['job_url']
  add(i,'bike_repair',sid,{'provider':'公式個店募集の雇用主：コーナン商事株式会社。当該ホームセンター内サイクル売場の整備・点検・修理業務募集を確認。現在の採用充足や整備士在店は未確認。','procedure':'当該個店の採用公式案内でサイクル売場の整備・点検・修理業務を確認。実際の修理受付、対象車種・担当者は個店へ相談。'},'store_specific_official_directory')
  matched.append(i)
 d['staff_repair_routing_review']={'routes':review,'exact_jobs':matched,'skipped':skips}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('routes',len(review),'exact_jobs',matched,'skips',skips)
if __name__=='__main__':main(Path(sys.argv[1]))

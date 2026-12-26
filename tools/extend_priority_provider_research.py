"""Provider benefits and employer-authored role descriptions, not staffing guarantees."""
import csv,hashlib,json,re,sys,unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='priority_provider_research_20261227';PREFIX='ppr63:'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t)).replace('ー','-')
def main(base,baseline):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('priority_provider_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(PREFIX)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 assert sha(baseline)=='234cd927504649b54cf6df91355abcb81d424289c4ecd939db1d6325d0e1d951'
 with baseline.open(encoding='utf-8-sig') as f:priority={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
 new=set();verified={}
 def add(i,s,k,sid,v,scope):
  key=(i,s,k);assert key in priority and (k in m[i,s]['unknown_fields'] or key in old)
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None)],price_examples=[],status=STATUS));new.add(key)
 meta=json.loads((base/'noah_feature.json').read_text());t=(base/'noah_feature.txt').read_text()
 assert meta['status']==200 and sha(base/'noah_feature.html')==meta['sha256'] and all(x in t for x in ['33,000円','仔犬仔猫お買い上げ時に諸経費としてかかる費用','美容・ホテル割引','ご購入店のみ使用可能','ご購入日から1年間全店で使用できる割引パスポート','10～最大50％off'])
 sid=PREFIX+'noah_feature';d['sources'].append(dict(id=sid,url=meta['url'],title=meta['title'],sha256=meta['sha256'],checked_jst=meta['checked_jst'],retrieval='direct_official_public_page_reviewed'))
 verified[sid]=dict(hash=meta['sha256'],scope='direct_html')
 for n in [207,229,235]:
  i='kohnan:'+str(n);assert any('ノアズアーク' in f['value'] or 'petnoah.co.jp' in f.get('source_url','') for f in m[i,'pet_hotel']['fields']['provider'])
  add(i,'pet_hotel','purchase_condition',sid,'ノアズアークの生体購入時すくすく安心パック税込33,000円には購入日から1年の美容・ホテル優待パスポート（料金表から10〜最大50%引の案内）がある。購入店のみ利用可との注記と全店利用可との本文が矛盾し、当該店の適用条件・実際の割引率は確認要。通常ホテルに生体購入が必須とはしない。','provider_policy_for_verified_store')
 # Direct HTTP requests received 403/503, but the same public postings were
 # opened in the web source reader and photographed text is not used as direct HTML.
 # Hash the retrieved text evidence (not original response bytes).
 jobs={101:('関目店','関目1丁目4-1','https://www.froma.com/viewjob/a92868da9582ede7/'),149:('倉敷北浜店','北浜町3-6','https://townwork.net/viewjob/jobid_3d94bddb300f98d9/'),166:('JR今宮駅前店','浪速東3丁目1-20','https://townwork.net/viewjob/jobid_9afdb9f87f313bc7/'),245:('加西店','北条町北条110-1','https://toranet.jp/viewjob/bd7e150bdca97c9b/'),52:('灘大石川店','下河原通5丁目1-8','https://townwork.net/viewjob/jobid_a4cdc138614bf19a/')}
 for n,(name,address,url) in jobs.items():
  i='kohnan:'+str(n);s='pet_hotel';f=base/f'webjob{n}.txt';v=f.read_text();t=norm(v)
  assert all(norm(x) in t for x in (name,address,url,'ホテルのお世話','おやつや食事対応','遊び補助','他スタッフとの預かりペットの共有'))
  assert re.search(r'株式会社ケン[&＆]1',t)
  assert any('ケン＆ワン公式' in x['value'] or '株式会社ケン&1' in x['value'] or '㈱ケン＆1' in x['value'] for x in m[i,s]['fields']['provider'])
  sid=PREFIX+'ken_job_'+str(n)
  d['sources'].append(dict(id=sid,url=url,title=f'株式会社ケン＆1名義 {name} 店舗スタッフ募集',sha256=sha(f),sha256_scope='retrieved_web_page_text_excerpts_not_original_html',checked_jst='2026-12-27',retrieval='public_employer_authored_posting_reviewed_via_web_extraction'))
  verified[sid]=dict(hash=sha(f),scope='web_page_text_excerpts_not_original_html',matched_store_address=address)
  add(i,s,'worker',sid,'同住所の株式会社ケン＆1名義の店舗求人はホテル預かりペットへの食事・遊びの支援、スタッフ間の申し送り、飼い主向けの様子の報告を担当業務として案内。求人記載の職務であり、実際の在店人数・夜間常駐・個別報告の確約は未確認。','provider_policy_for_verified_store')
 d['priority_provider_review']=dict(new_keys=sorted(new),priority_new_keys=sorted(new&priority),verified=verified,excluded=['Noah共通パスポートの購入店のみ／全店矛盾を断定しない','短時間預かりへの宿泊条件転用なし','求人の勤務時間から営業時間や常駐を推論しない','Kowa販売求人は販売生体のお世話でホテル職務とは明示なし','HappyBell宿泊求人を短時間預かりへ転用しない','EC予約サイト利用規約を個店サービス料金に転用しない'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

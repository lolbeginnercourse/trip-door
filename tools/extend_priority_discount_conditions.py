"""Specific new tariff exclusions and provider post-purchase benefits, limited by scope."""
import csv,hashlib,json,sys
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='priority_discount_conditions_20261227';PREFIX='pdc62:'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(base,jnp,baseline):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('priority_discount_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(PREFIX)]
 m={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 assert sha(baseline)=='234cd927504649b54cf6df91355abcb81d424289c4ecd939db1d6325d0e1d951'
 with baseline.open(encoding='utf-8-sig') as f:priority={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
 new=set();verified={}
 def source(path,key,terms):
  meta=json.loads((path/(key+'.json')).read_text());txt=(path/(key+'.txt')).read_text()
  assert meta['status']==200 and sha(path/(key+'.html'))==meta['sha256'] and all(x in txt for x in terms),(key,terms)
  sid=PREFIX+key;d['sources'].append(dict(id=sid,url=meta['url'],title=meta['title'],checked_jst=meta['checked_jst'],sha256=meta['sha256'],retrieval='direct_official_public_page_reviewed'));verified[sid]=meta['sha256'];return sid
 def add(i,s,k,sid,value,scope):
  key=(i,s,k);assert key in priority and (k in m[i,s]['unknown_fields'] or key in old)
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=k,value=value,scope=scope,source_id=sid,source_page=None)],price_examples=[],status=STATUS));new.add(key)
 coupon=source(base,'coupon',['2026/12/1（火）～12/31（木）','トリミング料金、ホテル料金等','3万円（税込）未満の商品1点10％OFFクーポン','割引対象外商品','配達等のサービス料金'])
 # Explicit exclusion of these fees from named goods discounts; no claim
 # of purchase prerequisite, individual provider discount, or service ban.
 for (i,s),r in sorted(m.items()):
  k='fee_scope';key=(i,s,k)
  if i.startswith('kohnan:') and s in ('pet_hotel','pet_grooming') and key in priority and (k in r['unknown_fields'] or key in old):
   label='ホテル料金' if s=='pet_hotel' else 'トリミング料金'
   add(i,s,k,coupon,f'コーナンプラス2026年12月の一般商品向け200円引・3万円未満1点10%引クーポンは{label}を割引対象外と明示（12/31まで）。個店の通常料金、提供者独自の割引、他のクーポン、実際の決済額は未確認。','purpose_limited_chain_policy')
 assert sum(x[2]=='fee_scope' for x in new)==23
 guide=source(base,'peace_guide',['美容( 犬のみ)・ペットホテル優待券','割引チケット(3回分)','ペットホテル永年5%OFFカード','ペット一時預かり1時間無料券','アリオ店・くずはモール店は一時預かり無料券'])
 i='kohnan:38'
 for s,val in [('pet_grooming','ピースワン共通の生体契約時ライフサポートに犬の美容優待、シャンプー・カット割引チケット3回分を明記。'),('pet_hotel','ピースワン共通の生体契約時ライフサポートはホテル永年5%引カードまたは一時預かり1時間無料券のいずれかを案内。'),('pet_temporary_care','ピースワン共通の生体契約時ライフサポートは一時預かり1時間無料券またはホテル永年5%引カードのいずれかを案内。')]:
  assert any('ピースワン' in f['value'] or 'peace-one.jp' in f.get('source_url','') for f in m[i,s]['fields']['provider'])
  add(i,s,'purchase_condition',guide,val+'八尾楠根の現行付与・券適用は要確認。一般利用に生体購入が必須とはしない。','provider_policy_for_verified_store')
 small=source(jnp,'jnp_small',['ウサギ・ハムスター・インコ','予約はお電話で確定します','高槻店','072-677-5665','3,300円'])
 i='kohnan:36';assert any('JNP' in f['value'] for f in m[i,'pet_hotel']['fields']['provider'])
 add(i,'pet_hotel','procedure',small,'JNP公式の高槻店を含む小動物ペットホテルは空き状況を目安として、電話072-677-5665で予約確定。犬猫ホテルの予約手続・空きとは別。','store_specific_provider_reviewed')
 d['priority_discount_review']=dict(new_keys=sorted(new),priority_new_keys=sorted(new&priority),verified=verified,expiry='2026-12-31',excluded=['一般商品クーポン除外を購入必須・サービス不可・他割引不可に転用しない','犬猫ホテルと小動物予約を混同しない','ピースワンの優待2択を両券確約にしない'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

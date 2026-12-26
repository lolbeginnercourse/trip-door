"""Official online-purchase takeback, current workshop and dated local examples."""
import hashlib,json,sys,re,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='pickup_takeback_diy_20261226';P='ptd:'
def main(src):
 d=json.loads(FILE.read_text())
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,kind='direct_official_public_page_reviewed'):
  sid=P+k
  if sid not in sources:
   m=json.loads((src/(k+'.json')).read_text());b=(src/(k+'.html')).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(b).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,svc,sid,fields,scope):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 assert 'コーナンオンラインショップにてお買いあげいただきました商品の同等品も、お持ち込みに限り' in txt('k_waste')
 assert 'ご注文商品発送のお知らせ' in txt('k_eshop_order') and 'お買い上げ1点につき同等品1点を無料で引き取り' in txt('k_eshop_order')
 waste=source('k_waste');order=source('k_eshop_order')
 routes={};skip=[]
 for i,review in d['pickup_wood_review']['counters'].items():
  name=stores[i]['official_name']
  if i in ('kohnan:504','kohnan:519','kohnan:644','kohnan:804','kohnan:361'):
   skip.append(i);continue
  assert name.startswith('コーナン ') and review['source_id'] in sources and review['card_source_id'] in sources
  add(i,'store_pickup_order',order,{'carry_in':'eショップ購入品に対応する旧品の持込引取という別手続：対象品なら購入1点につき同等品1点を無料引取。領収証または発送通知メールを用意して、引取希望品を自分で店舗へ持参。品目・個店受付可否は事前確認。受取時の同時引取、ロッカーへの持込、配送車による回収、任意の外部購入品・加工材料の持込を保証しない。'},'chain_policy_for_listed_service')
  add(i,'store_pickup_order',waste,{'combination':'通販購入と旧品回収の別手続。ホームセンター業態の対象品目は工具・自転車・家具等。家電リサイクル対象機器（エアコン、洗濯機、冷蔵庫、テレビ等）は無料引取対象外。対象品目と持込店舗の受付は事前確認。受取時の同時手続は未確認。'},'chain_policy_for_listed_service')
  routes[i]=dict(counter_source_id=review['source_id'],card_source_id=review['card_source_id'])
 assert len(routes)==97
 assert '2027/01/24(日)' in txt('kitakami_tile') and '木工とタイルクラフ' in txt('kitakami_tile') and '1名2,800円' in txt('kitakami_tile')
 add('dcm:03_3103','diy_class',source('kitakami_tile'),{'combination':'2027/1/24の個別講座「タイルラック」では木材の電動工具組立、ワックス塗装、3色タイル貼りを1講座で体験。1名2,800円、180分、当該日時の予約枠限定。別の工作室や持込加工のセットではない。'},'store_specific')
 historical=[]
 for k,date,fee,cap,duration,equip in [('kiba_stool','2026/10/31','2,500','3','120','電動ドライバー、ダボ加工、塗装'),('kiba_cube','2026/10/25','800','4','60','木工用接着剤、電動工具、塗装'),('kiba_rack','2026/10/18','1,500','4','120','電動工具、アイアンペイント')]:
  t=txt(k);assert 'DCM 木場店' in t and date in t and '1名'+fee+'円' in t and cap+'名' in t and duration+'分' in t
  sid=source(k);prefix=date+'の過去の募集例（現在の開催予定・料金・設備利用を保証しない）：'
  add('dcm:03_3002','diy_class',sid,{'fee':prefix+'1名'+fee+'円。','fee_scope':prefix+'1名当たりの参加費。','equipment':prefix+equip+'。','quantities':prefix+'定員'+cap+'名、所要'+duration+'分。'},'dated_store_official_reference')
  historical.append(sid)
 t=txt('reform_180_13584');assert '神奈川県鎌倉市岡本1188番地1' in t and '店内ショールーム' in t and '展示品の管理' in t and '2026-10-16' in t
 add('kohnan:180','remodeling',source('reform_180_13584',kind='direct_employer_authored_recruitment_profile_reviewed'),{'equipment':'2026/10/16付の当該店舗（鎌倉市岡本1188番地1）公式採用案内に店内ショールーム、カタログ・展示品の管理業務を掲載。実物展示の型番・在庫、見学日時、スタッフ在店は未確認。'},'dated_store_official_reference')
 assert '灯油配達始めました' in txt('mitten_kohnan') and 'トウユクル' in txt('mitten_kohnan') and '1缶から' in txt('mitten_kohnan')
 assert '現金のみ' in txt('tykul') and '巡回日指定、巡回時間指定、巡回前の事前連絡はお受けいたしかねます' in txt('tykul')
 add('kohnan:348','product_delivery',source('mitten_kohnan',kind='direct_shopping_center_tenant_announcement_reviewed'),{'combination':'別ルート：ミッテン府中の現行テナント案内に2026/10/31付でトウユクル委託の灯油宅配・1缶から・電話やウェブで問合せ可を掲載。通常の店舗購入配送の料金・区域とは別。'},'dated_store_official_reference')
 add('kohnan:348','product_delivery',source('tykul'),{'combination':'上記灯油委託先の公開案内：1缶から、現金払いのみ、エリア別巡回曜日を案内。巡回日・時間指定・事前連絡は不可。配送区域・現行受付・単価は委託先に確認。通常の商品配送には適用しない。'},'purpose_limited_chain_policy')
 d['pickup_takeback_diy_review']={'routes':routes,'excluded_special_routes':skip,'waste_source_id':waste,'order_source_id':order,'historic_kiba_source_ids':historical}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('normal takeback routes',len(routes),'excluded',skip,'historical',historical)
if __name__=='__main__':main(Path(sys.argv[1]))

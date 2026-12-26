"""Match separate PRO directory entries to exact shared-address and telephone stores; preserve dated workshop examples."""
import collections,hashlib,json,re,sys,unicodedata
from pathlib import Path
from lxml import html
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='dfw:';STATUS='dual_format_workshop_20261226'
LIMIT='provider_policy_for_verified_store';EXACT='store_specific_official_directory';DATED='dated_store_official_reference'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('dual_format_workshop_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};stores=p['stores'];sources={s['id']:s for s in d['sources']};added=set();precision=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*ts):assert all(t in txt(k) for t in ts),(k,ts)
 def src(k,retrieval='direct_official_public_page_reviewed'):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.html')).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval);sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,svc,sid,values,scope=LIMIT):
  if (i,svc) not in m:return
  fs=[]
  for k,v in values.items():
   key=(i,svc,k);missing=k in m[i,svc]['unknown_fields'] or key in prior
   fs.append(dict(field=k,value=v,scope=scope,source_id=sid))
   if missing:added.add(key)
   else:precision.add(key)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
 def addr(s):
  s=norm(s)
  s=re.sub(r'([一二三四五六七八九])(?=丁目|条|番地|番|号|線)',lambda q:str('一二三四五六七八九'.index(q.group(1))+1),s)
  return re.sub(r'番地の|番地|丁目|番|号|[-−ー‐]|の|大字|字','',s)
 def brief(k):
  t=txt(k).splitlines();a=t.index('住所');b=t.index('電話番号',a)
  return t[a-1],t[a+3],t[b+1]
 # Official separate PRO listing ID from official directory; require same address and same exact main telephone,
 # same name and explicit hemming on BOTH pages. Different same-name nearby branches are not equivalent.
 routes={};conflicts={}
 assert 'sdsk:k_hemming_pro' in sources
 for f in sorted(base.glob('hostk_*.txt')):
  n=f.stem.split('_')[1];i='kohnan:'+n;k='pro_'+n
  alt='pro2_'+n
  if (base/(alt+'.txt')).exists():k=alt
  if not (base/(k+'.txt')).exists():continue
  name,ad,tel=brief(k);hn,ha,ht=brief(f.stem)
  if name!='コーナンPRO '+stores[i]['official_name'].removeprefix('コーナン '):continue
  if addr(ad)!=addr(ha) or addr(ha)!=addr(stores[i]['address']) or tel!=ht:
   conflicts[i]=dict(pro_name=name,pro_address=ad,pro_phone=tel,host_address=ha,host_phone=ht,source_id=src(k),host_source_id=src(f.stem));continue
  for kk in (k,f.stem):
   check(kk,'すそ上げ','店舗でお買い上げいただいた衣服を無料ですそ上げするサービスです。')
  ps,hs=src(k),src(f.stem);routes[i]=dict(pro_name=name,source_id=ps,host_source_id=hs,address=ad,phone=tel,pro_policy_source_id='sdsk:k_hemming_pro')
  add(i,'hemming',ps,{'provider':f'同一所在地・代表電話{tel}の公式{ name }個店ページとホームセンター側の無料すそ上げ掲載を照合。PRO側にも購入衣類対象の案内。実作業の担当・委託先・受付時間は未確認。'},EXACT)
  add(i,'hemming','sdsk:k_hemming_pro',{
   'procedure':f'個店PRO側の同一所在地・電話・無料すそ上げ掲載（{name}）に照合したPRO共通2022年案内：詳細は係員へ相談。ホームセンター側の受付窓口・当日枠は未確認。',
   'quantities':'同一店PRO側の共通2022年案内は購入ズボン1枚から何枚でも受付。注文数が多いと日数を要する。個店での今回の枚数上限・現行納期は未確認。',
   'prohibited':'同一店PRO側の共通2022年案内では商品によって裾上げできない場合あり。加工不可の型番・持込品の受付可否は未確認。',
   'same_day':'同一店PRO側の共通2022年案内では注文数が多い場合は日数を要する。当日完了・個店の現行納期は保証されない。'},LIMIT)
 # Official historical examples: not current store policy, not equipment dimensions or limits.
 check('ageo_diy','2018/01/14','DCMホーマック上尾店','大字壱丁目字上原397','048-783-8211','直線カットだけではなく、曲線カット、穴あけ','木材はすべて店内で購入可能')
 assert 'nplt:ageo_conversion' in sources
 a=src('ageo_diy')
 add('dcm:03_3207','staff_wood_processing_workshop',a,{
  'purchase_condition':'DCM編集部2018/1/14の上尾店実例では店舗購入木材をマイスター工房へ加工依頼。上尾市旧新住所対照表（旧397→現壱丁目北29番地16）で照合。現行の持込材料・受付は未確認。',
  'combination':'DCM編集部2018/1/14の実例：スタッフによる直線・曲線カット、穴あけの案内と、隣接するお客様工作室での組立工程。現行同時利用・設備・予約は未確認。',
  'quantities':'DCM編集部2018/1/14のウッドボックス例は2×2材4本（250×38×38mm）、板5枚（厚15mm）を店舗購入材加工の工程に使用。実例の寸法で、現行の機械加工最大寸法・受注数ではない。'},DATED)
 add('dcm:03_3207','self_workshop',a,{'combination':'DCM編集部2018/1/14の上尾店で購入木材のスタッフ加工を依頼し、隣接したお客様工作室で組立・塗装実例。旧住所と市対照表で照合。現在の同日利用や塗装許可は未確認。'},DATED)
 check('hachioji_diy','DCMホーマック八王子みなみ野店','東京都八王子市みなみ野1-3-1','042-632-6868','225x45x32mm','180x45x32mm','曲線のカット')
 h=src('hachioji_diy')
 add('dcm:03_3206','staff_wood_processing_workshop',h,{
  'purchase_condition':'DCM公式DIY記事（2018年原稿、2021/6/9公開）の八王子みなみ野店フォトフレーム例は店内購入木材をマイスター工房でスタッフ加工。現行持込品・特殊加工受付は未確認。',
  'combination':'DCM公式DIY記事の同店例：購入木材をマイスター工房で切断し、お客様工作室でフォトフレームを組立。曲線も対応する当時の説明。現行同日受付・加工枠・機器は未確認。',
  'quantities':'DCM公式DIY記事の同店例：225×45×32mm材4本、180×45×32mm材4本、さらに幅35mm・30mmへ切断した例。実例寸法であり受注上限や現行機械寸法ではない。'},DATED)
 check('hachioji_bepal','BE-PAL 2026年2月号より','DCM八王子みなみ野店','1カットあたり50円','長さは1.5mに決定')
 b=src('hachioji_bepal','direct_external_dated_interview_reviewed')
 add('dcm:03_3206','staff_wood_processing_workshop',b,{'fee':'BE-PAL 2026年2月号の同店取材では隣接マイスター工房の木材加工1カット50円の実例。曲線・オーダーメイド工賃・現在の料金・予約とは別。','quantities':'BE-PAL 2026年2月号の同店取材では2×8材2mから長さ1.5mに切断して棚を作成。現行加工の最大長・厚さ・精度・個店の受付は未確認。'},'third_party_store_reference_not_official')
 # Official workshop profiles clarify precise site-specific separate service relationships.
 check('class_dcm_01_0308','みんなの工作室','正面入り口入ってすぐ','DIYイベントを定期的に開催')
 t=src('class_dcm_01_0308')
 add('dcm:01_0308','self_workshop',t,{'combination':'公式DIY倶楽部の豊田店紹介では正面入口すぐのみんなの工作室と定期DIYイベントを案内。自由作業と予約教室の同一予約、当日の開催・空きは未確認。'},'store_co_listing_not_combination_confirmed')
 check('class_dcm_03_3206','自由に使える「セルフみんなの工作室」','マイスター工房','ワークショップ開催日以外も相談')
 c=src('class_dcm_03_3206')
 add('dcm:03_3206','staff_wood_processing_workshop',c,{'combination':'公式DIY倶楽部の個店案内にセルフみんなの工作室とマイスター工房を併設、教室開催日以外も相談可。教室と加工枠の同時確保や現行加工内容は未確認。'},'store_co_listing_not_combination_confirmed')
 check('class_dcm_03_3003','マイスター工房','各種相談も承っております','DCM DIY倶楽部')
 c=src('class_dcm_03_3003')
 add('dcm:03_3003','staff_wood_processing_workshop',c,{'combination':'公式DIY倶楽部稲田店プロフィールにマイスター工房・DIYリフォーム・教室を併記し各種相談を案内。同一受付・作業枠の併用は未確認。'},'store_co_listing_not_combination_confirmed')
 check('class_dcm_03_3006','マイスター工房','DIYリフォーム','DCM DIY倶楽部')
 c=src('class_dcm_03_3006')
 add('dcm:03_3006','staff_wood_processing_workshop',c,{'combination':'公式DIY倶楽部西岡店プロフィールでマイスター工房・DIYリフォーム・教室を別コーナーとして併記。同一予約・同日作業は未確認。'},'store_co_listing_not_combination_confirmed')
 d['dual_format_workshop_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),matched_pro=routes,unmatched_pro=conflicts,workshop_examples=[
  dict(store_id='dcm:03_3207',source_id=a,address_source_id='nplt:ageo_conversion',year='2018/1/14',example='購入材直線・曲線加工、穴あけの案内。250×38×38mmの材4本、厚15mmの板5枚を使う組立例。'),
  dict(store_id='dcm:03_3206',source_id=h,year='2018年原稿・2021/6/9掲載',example='購入木材をスタッフ加工。225×45×32mmと180×45×32mm各4本、幅35/30mmにも切断した例。'),
  dict(store_id='dcm:03_3206',source_id=b,year='2026年2月号（外部取材）',example='2×8材2mを1.5mに切断した棚製作例、1カット50円の取材時価格。現在の料金・作業受付とは別。',external=True)],
  scope='同一所在地・代表電話・個店の無料すそ上げ掲載を両業態の公式ページで照合した場合に限り、2022年PRO側の共通条件を限定適用。持込衣類、当日完成、現行受付、別業態の購入レシートの扱いは未確定。異なる番地・電話の別店は転用しない。')
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(added),'supplement',len(precision-added),'matched',sorted(routes),'conflicts',sorted(conflicts),'breakdown',collections.Counter(s for _,s,_ in added))
if __name__=='__main__':main(Path(sys.argv[1]))

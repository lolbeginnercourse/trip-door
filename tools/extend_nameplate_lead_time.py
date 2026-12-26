"""Manufacturer catalogue lead time and municipality address reconciliation."""
import collections,hashlib,json,re,sys,unicodedata
from datetime import date,timedelta
from pathlib import Path
from lxml import html
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';STATUS='nameplate_lead_time_20261226';P='nplt:'
LIMIT='provider_policy_for_verified_store';EXACT='store_specific_official_directory'
def production_example(start,days):
    # Illustrative only: assumes the start date is the first actual production day.
    d=date.fromisoformat(start);remaining=days
    while True:
        if d.weekday()<5 and not (date(2026,12,29)<=d<=date(2027,1,4)) and d!=date(2027,1,11):
            remaining-=1
            if remaining==0:return d.isoformat()
        d+=timedelta(days=1)
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('nameplate_lead_time_review',{}).get('new_keys',[])}
 d['records']=[x for x in d['records'] if x.get('status')!=STATUS];d['sources']=[x for x in d['sources'] if not x['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};sources={x['id']:x for x in d['sources']};added=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*ts):assert all(t in txt(k) for t in ts),(k,ts)
 def src(k,ext='html'):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.'+ext)).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval='direct_official_public_page_reviewed');sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,svc,sid,values,scope=LIMIT,page=None):
  fs=[]
  for k,v in values.items():
   key=(i,svc,k)
   if k in m[i,svc]['unknown_fields'] or key in prior:added.add(key)
   fs.append(dict(field=k,value=v,scope=scope,source_id=sid,source_page=page))
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 check('nameplate_article','10日から２週間程度','ホームセンターで受け取りもしくは自宅に直送','電話やメールなどで連絡')
 check('nameplate_faq','土・日・祝日を省いた実稼働日','税込1,100円','4箇所まで')
 check('mhs_holiday','2026年12月29日（火）から2027年1月4日（月）まで')
 check('cao_holidays','令和9年（2027年）','成人の日\n1月11日')
 article=src('nameplate_article');faq=src('nameplate_faq');holiday=src('mhs_holiday');cao=src('cao_holidays')
 models=[]
 for k,model,badges,price,days,detail,token in [
 ('grand_fast','NSMD-S-',['GRAND'],9680,5,'2色以上7日・別寸10日','5日間（2色以上7日間・別寸10日間）'),
 ('grand_slow','NKGY2-B-',['GRAND'],29480,10,'サイズ変更可・色変更不可','10日間'),
 ('edge_change_alt','NBSY-',['GRAND','EDGE'],14080,7,'別寸10日','7日間（別寸10日間）'),
 ('edge_fixed','NUM-PV-',['EDGE'],26180,7,'サイズ変更不可','7日間')]:
  check(k,model,f'{price:,}円（税込）',token,*['「'+b+'」' for b in badges])
  size=re.search(r'サイズ\n([^\n]+)',txt(k)).group(1)
  models.append(dict(model=model,badges=badges,price_yen=price,days=days,detail=detail,size=size,example_dec28=production_example('2026-12-28',days),example_jan05=production_example('2027-01-05',days),source_id=src(k)))
 ids=d['nameplate_maker_review']['matched_dealers'];badges={}
 for i in ids:
  fields=m[i,'nameplate_making']['fields']['provider'];v=next(x for x in fields if x['scope']==EXACT and 'nameplate:dealer_' in x['source_id'])
  b=re.search(r'(GRAND|EDGE)区分',v['value']).group(1);badges[i]=dict(badge=b,source_id=v['source_id'])
 i='dcm:03_3207';check('dealer_new_11','DCM 上尾店','埼玉県上尾市大字壱丁目字上原397')
 check('ageo_conversion','大字壱丁目   397番地     〒362-0081   壱丁目北    29番地16')
 assert '壱丁目北29' in p['stores'][i]['address'].replace(' ','')
 conversion=src('ageo_conversion','pdf');dealer=src('dealer_new_11');badges[i]=dict(badge='GRAND',source_id=dealer,address_source_id=conversion)
 add(i,'nameplate_making',dealer,{'provider':'丸三タカギ取扱店一覧のDCM上尾店（GRAND）は旧大字壱丁目字上原397。上尾市公式旧新住所対照表p.6の現行壱丁目北29番地16と一致。実際の受付・商品は別確認。'},EXACT)
 add(i,'nameplate_making',conversion,{'provider':'上尾市の旧新住所対照表p.6で大字壱丁目397番地→壱丁目北29番地16（郵便番号362-0046→362-0081）の対応を確認。メーカー旧住所と現行DCM所在地を照合。'},EXACT,6)
 # Separate existing colocated provider identities; never infer actual machine status or service availability.
 photo=next(x for x in json.loads(Path('/tmp/gap7/photo_query_ascii.json').read_text()) if '上尾店' in x['LocNmKanji'])
 assert '壱丁目上原３９７' in photo['Address'] and photo['TelNo']=='048-783-8211'
 assert '埼玉県上尾市大字壱丁目字上原397' in Path('/tmp/gap6/lover_ageo.txt').read_text()
 add(i,'certificate_photo',conversion,{'provider':'ME Group Japan掲載の上尾市壱丁目上原397は上尾市旧新住所対照表p.6で現行壱丁目北29番地16と照合済。機器稼働・機種別料金は未確認。','equipment':'ME Group Japan設置場所の旧住所と現行DCM上尾店の所在地を上尾市旧新住所対照表p.6で照合。撮影機能の現況は別確認。'},EXACT,6)
 for svc in ('pet_grooming','pet_hotel'):
  add(i,svc,conversion,{'provider':'ラバーズ・ドッグ公式のPCP埼玉上尾店の旧所在地（大字壱丁目字上原397）を上尾市旧新住所対照表p.6で現行壱丁目北29番地16に照合。サービス担当・受付は別途確認。'},EXACT,6)
 # Copy only independently verified common terms, not an individual store price.
 vals=next(x for x in d['records'] if x['store_id']==ids[0] and x['source_id']=='nameplate:mhs_faq' and x['service_id']=='nameplate_making')
 add(i,'nameplate_making',faq,{x['field']:x['value'] for x in vals['fields'] if x['field'] in ('fee','fee_scope','quantities','purchase_condition')})
 for i,b in badges.items():
  variants=[x for x in models if b['badge'] in x['badges']]
  for x in variants:
   add(i,'nameplate_making',x['source_id'],{'same_day':f"取扱店区分{b['badge']}のメーカー製品例{x['model']}は製作{x['days']}実稼働日（{x['detail']}）。校正・注文確定・配送・店頭受取の所要日数は別。個店での扱い・即日受取は未確認。"})
  add(i,'nameplate_making',holiday,{'same_day':'メーカーの年末年始休業は2026/12/29〜2027/1/4。土日祝以外の製作実稼働日とは別に休業を考慮し、店頭の受付・納期は確認。'})
  add(i,'nameplate_making',article,{'delivery':'丸三タカギのホームセンター購入一般案内では完成時に電話・メール等で連絡し、店頭受取または自宅直送を選ぶ例。個店の受取方法、送料、配送地域・確約日は未確認。'})
 # Manufacturer directory only, distinct from Kohnan official listing matrix.
 krows={}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
 for i,(k,name,b,addr) in json.loads((base/'k_dealer_matches.json').read_text()).items():
  el=[e for e in html.parse(str(base/(k+'.html'))).xpath('//h3[@class="heading05"]') if norm(e.text or '').replace('ホームセンター','').replace('ヶ','ケ')==norm(name).replace('ヶ','ケ')]
  assert len(el)==1 and norm(addr) in norm(el[0].getparent().text_content()) and el[0].xpath('string(./span[@class="mark"])').strip()==b,(i,k,name,b,addr,len(el))
  krows[i]=dict(name=name,badge=b,address=addr,source_id=src(k))
 d['nameplate_lead_time_review']=dict(new_keys=sorted(added),dcm_dealers=badges,kohnan_directory_candidates=krows,models=models,source_ids=[article,faq,holiday,cao,conversion],scope='メーカーのカタログ区分・掲載品の製作実稼働日数と税込掲載価格。各店の販売価格・個別型番取扱・製作開始日・店着日・直送条件は別確認。コーナンはメーカーの取扱店一覧の一致候補で、店舗サービス公式掲載・比較母数とは別。',address_resolution={'store_id':'dcm:03_3207','old':'大字壱丁目397番地','new':'壱丁目北29番地16','source_id':conversion,'source_page':6})
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');print(len(added),len(badges),len(krows))
if __name__=='__main__':main(Path(sys.argv[1]))

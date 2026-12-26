"""Exact local animal-business register rows and scoped public care standards."""
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
import json,hashlib,sys,re,unicodedata,csv,io,collections
from openpyxl import load_workbook
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='pcs:';STATUS='pet_registry_care_standards_20261226'
EXACT='store_specific_official_directory';NATIONAL='national_policy_not_store_confirmed';HIST='dated_store_official_reference'
def main(src,older,hosts):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 snap={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 lic=json.loads((older/'license_matches.json').read_text())
 assert hashlib.sha256((older/'pet_licence.pdf').read_bytes()).hexdigest()==sources['licpet:pet_licence']['sha256']
 norm=lambda v:re.sub(r'[\s−‐ー－-]+','',unicodedata.normalize('NFKC',str(v))).casefold().replace('株式会社','').replace('(株)','').replace('有限会社','').replace('(有)','')
 def txt(k,base=src):return (base/(k+'.txt')).read_text()
 def source(k,ext='html',base=src,retrieval='direct_official_public_page_reviewed'):
  sid=P+k;md=json.loads((base/(k+'.json')).read_text());b=(base/(k+'.'+ext)).read_bytes()
  assert md['status']==200 and md['sha256']==hashlib.sha256(b).hexdigest(),k
  if sid not in sources:sources[sid]=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval);d['sources'].append(sources[sid])
  return sid
 added=set()
 def missing(i,svc,k):return (i,svc,k) not in added and (k in m[i,svc]['unknown_fields'] or any(x.get('source_id','').startswith(P) for x in m[i,svc]['fields'].get(k,[])))
 def add(i,svc,sid,fields,scope=EXACT,page=None,line=None):
  assert (i,svc) in m and sid in sources;f=[]
  for k,v in fields.items():
   if missing(i,svc,k):
    added.add((i,svc,k));f.append(dict(field=k,value=v,scope=scope,source_id=sid,source_page=page,source_line=line))
  if f:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=f,price_examples=[],status=STATUS))
 def match(i,reg,name,owner):
  hits=[x for x in lic.get(i,[]) if norm(reg) in norm(x['reg']) and (norm(x['name']) in norm(name) or norm(name) in norm(x['name'])) and (norm(x['owner']) in norm(owner) or norm(owner) in norm(x['owner']))]
  assert len(hits)==1,(i,reg,name,owner,hits)
  return hits[0]
 registry={};excluded={}
 def record(i,k,reg,name,owner,counts,dated,ext,page=None,line=None,purpose='保管',match_reg=None):
  r=match(i,match_reg or reg,name,owner)
  assert '保管' in r['type'] and counts
  sid=source(k,ext,retrieval='direct_official_public_business_register_reviewed')
  item=dict(source_id=sid,kohnan_license_source_id='licpet:pet_licence',register_number=reg,registration_scope=purpose,register_date=dated,counts=counts,source_page=page,source_line=line)
  registry.setdefault(i,[]).append(item)
  if purpose=='保管' and (i,'pet_hotel') in m:
   # A registered business quantity is NOT the hotel's present capacity.
   add(i,'pet_hotel',sid,{'quantities':dated+'時点の自治体保管登録における「主として取り扱う動物の種類及び数」：'+counts+'。店舗公式の保管登録番号照合。ホテル専用定員・ケージ数・空き・現在の受付対象とは別。'},EXACT,page,line)
 # Osaka city exact business records, source spreadsheet row matched to current Kohnan official permit.
 ox=load_workbook(src/'reg_osakacity_xlsx2.xlsx',data_only=True,read_only=True).active
 for n,r in enumerate(ox.values,1):
  if len(r)<15 or r[9]!='保管' or not r[1] or not r[5]:continue
  reg,name,owner=str(r[1]),str(r[5]),str(r[2])
  hits=[i for i,ls in lic.items() if any(norm(reg) in norm(x['reg']) and (norm(x['name']) in norm(name) or norm(name) in norm(x['name'])) and norm(x['owner']) in norm(owner) for x in ls)]
  if len(hits)!=1:continue
  i=hits[0];counts='、'.join(str(x).replace('\n','') for x in r[12:15] if x)
  if not counts or not re.search(r'\d',counts):continue
  if norm('トリミングコーナー') in norm(name):
   excluded[i]='自治体保管登録がトリミングコーナー名義のためホテルの定員に用いない。';continue
  record(i,'reg_osakacity_xlsx2',reg,name,owner,counts,'2026-06-25','xlsx',line=n)
 # Kobe UTF-16/TSV, unaltered registration number including the local prefix.
 rows=list(csv.reader(io.StringIO((src/'reg_kobe_csv.csv').read_text(encoding='utf-16')),delimiter='\t'))
 assert rows[0][-2:]==['登録番号','業種']
 for n,r in enumerate(rows[1:],2):
  if len(r)!=10 or r[9]!='保管':continue
  owner,name,ward,town,ma,bi,rept,start,reg,_=r
  if '小動物コーナー' in name:continue
  short=re.search(r'(\d{7})号',reg)
  if not short:continue
  hits=[i for i,ls in lic.items() if any(short.group(1) in norm(x['reg']) and norm(x['name'])==norm(name) and norm(x['owner'])==norm(owner) for x in ls)]
  if len(hits)!=1:continue
  i=hits[0];assert norm(town) in norm(snap[i]['address'])
  counts='、'.join(x for x in (ma,bi,rept) if x)
  if counts and re.search(r'\d',counts):record(i,'reg_kobe_csv',reg,name,owner,counts,'2026-09-30','csv',line=n,match_reg=short.group(1))
 # Kanagawa pref: exact ID, full address/owner/name.
 ws=load_workbook(src/'reg_kanagawa_xlsx.xlsx',read_only=True,data_only=True).active
 for n,r in enumerate(ws.values,1):
  if len(r)<13 or r[9]!='保管' or not r[4]:continue
  reg=norm(r[0]);name=str(r[4]);owner=str(r[2])
  hits=[i for i,ls in lic.items() if any(reg in norm(x['reg']) and norm(x['name'])==norm(name) and norm(x['owner'])==norm(owner) for x in ls)]
  if len(hits)!=1:continue
  i=hits[0];counts='、'.join(str(x).strip() for x in r[10:13] if x)
  if counts and re.search(r'\d',counts):record(i,'reg_kanagawa_xlsx',reg,name,owner,counts,'2026-09-30','xlsx',line=n)
 # Hiroshima and Shizuoka exact PDF row IDs and count cells, verified against layout text.
 for i,k,reg,name,owner,counts,date,page,checks in [
  ('kohnan:154','reg_hiroshima_pdf','230039','ペットプラザ宇品店','株式会社ケン＆１','犬12、ネコ2','2026-10-14',8,['230039','保管','犬12ネコ2','宇品西六丁目5番3号']),
  ('kohnan:309','reg_hiroshima_pdf','260033','ペットプラザ広島皆実町店','有限会社高山ペットショップ','犬7、ネコ3','2026-10-14',9,['260033','保管','犬7ネコ3','皆実町二丁目8番25号']),
  ('kohnan:355','reg_shizuoka_pdf','227621017','ペットプラザ ノブレスパルク袋井店','戸塚 覚','犬8、猫2、げっ歯類10、うさぎ5、フェレット3、インコ10、フィンチ10、猛禽類2、カメ10、トカゲ5、ヘビ2','2026-09-30',18,['227621017','保管','犬                 8','猫               2','げっ歯類        10','うさぎ             5','袋井市高尾3000番'])]:
  page_text=txt(k).split('\f')[page-1];assert all(norm(x) in norm(page_text) for x in checks),(k,page)
  record(i,k,reg,name,owner,counts,date,'pdf',page)
 # Previous registration is not evidence of current post-renewal registered quantity.
 excluded['kohnan:215']='徳島県2026-03-23登録簿には犬猫併せ18頭、旧期限2026-08-28。現行更新後の数は未確認。'
 excluded['dcm:03_4203']='さいたま市2026-07-31登録簿961は販売・保管の合算行（犬10・猫9）。ホテルのみの登録数量とはしない。'
 # Exact current store specialist information independent of registration quantity.
 extra={}
 i='dcm:13_0304';s=source('petit_kara');n=source('petit_notice');h=source('petit_hotel_blog');q=source('petit_trim_blog')
 assert all(x in txt('petit_kara') for x in ('DCM唐木田店内','トリミングルーム','トリミングの様子をご覧'))
 assert all(x in txt('petit_notice') for x in ('2025.03.31','毎月1日','毎月15日','6ヶ月以上前'))
 assert all(x in txt('petit_hotel_blog') for x in ('2024.08.31','閉店後は無人','監視カメラ','1日分多め','080-6974-0996'))
 add(i,'pet_grooming',s,{'equipment':'現行個店公式にトリミングルームと愛犬の施術見学を案内。個別機材や空きは未確認。'},'store_specific_provider_reviewed')
 add(i,'pet_hotel',h,{'fee':'公式個店から現在リンクする2024-08-31記事の1泊掲載額：5kgまで3,300円、6〜10kg3,850円、11〜15kg4,400円、15kg以上相談。税込表記・最新価格は個店確認。','worker':'2024-08-31の個店記事に宿泊中の管理体制の説明あり。現行の管理体制・24時間対応の有無は未確認。個店に確認。','equipment':'2024-08-31の個店記事に室内での散歩案内あり。現行の設備・運用は未確認。個店に確認。','combination':'2024-08-31公式個店記事：宿泊と時間単位一時預かりの別料金、屋外でなく室内散歩。現在の時間料金・受付条件は確認。','bring_items':'2024-08-31個店記事：証明書、1食ずつ小分けの食事・予備1日分、首輪またはハーネスとリード。食器・敷物・トイレは当時店側提供。現行条件は確認。'},HIST)
 extra[i]={'source_ids':[s,n,h,q],'title':'唐木田：公式個店の美容予約案内と過去のホテル条件','details':'2025年3月31日告知：既存客は毎月1日、新規・最終利用6か月以上前は15日から予約開始。2024年6月の翌月予約案内・2024年8月の宿泊料金/持参物/管理体制の説明は過去の記録として日付を明示し、現在の料金・空き・営業時間は店舗確認。'}
 i='kohnan:227';s=source('petit_kohoku');b=source('petit_kohoku_dec20')
 assert '2026.12.20' in txt('petit_kohoku_dec20') and all(x in txt('petit_kohoku_dec20') for x in ('港北センター南店','ホテルご利用中のグルーミング','炭酸泉'))
 add(i,'pet_hotel',b,{'combination':'公式個店2026-12-20記事で宿泊中にグルーミング・炭酸泉シャンプーを利用した事例。併用の相談経路はあるが、空き枠・対象動物・費用は個店確認。'},'store_specific_provider_reviewed')
 extra[i]={'source_ids':[s,b],'title':'港北センター南：宿泊中の美容実例','details':'2026年12月20日の公式個店記事に宿泊中のグルーミングと炭酸泉シャンプー事例。個別料金、全犬種・同時予約の保証なし。'}
 # Old operator page is NOT proof of current Takayama policies after registration change.
 mr=source('mary_about');mh=source('mary_hotel_actual');mm=source('mary_minami');tg=source('takayama_home')
 extra['kohnan:309']={'source_ids':[registry['kohnan:309'][0]['source_id'],mr,mh,mm,tg],'title':'広島皆実町：登録名義と旧公式料金案内の区別','details':'広島市2026-10-14登録簿およびコーナン12月公式は2026-08-26高山ペットショップの保管登録260033。マリー公式サイトは同店・電話を掲載するが別法人名。旧マリー料金や高山公式他店共通条件を現行皆実町店の確定料金・規約には転用しない。現行予約ページ掲載の価格も改定有無を店舗確認。'}
 # Public statutory baseline only for verified licensed dog/cat facilities with existing hotel/short-care listings.
 guide=source('moe_dogcat','pdf',retrieval='direct_official_ministry_guidance_reviewed');future=source('moe_nondogcat','pdf',retrieval='direct_official_ministry_guidance_reviewed')
 gp=txt('moe_dogcat').split('\f');assert '温度計及び湿度計を備え付け' in gp[29] and '犬については20頭' in gp[21] and '販売業と保管業等' in gp[27] and '数日' in gp[12]
 verified=set(d['pet_license_provider_review']['legal_registration_store_ids']);applied=[]
 for (i,svc),r in m.items():
  if svc not in ('pet_hotel','pet_temporary_care'):continue
  if r['chain']=='dcm':
   k='host_'+i.replace(':','_');path=hosts/(k+'.txt')
   if not path.exists():continue
   t=txt(k,hosts).split('Pet Shop')[-1]
   if '犬' not in t or 'ペットホテル' not in t or '登録番号' not in t or '保管' not in t:continue
   hs=source(k,base=hosts)
  else:
   if i in excluded or i not in verified or not any('保管' in x['type'] for x in lic.get(i,[])):continue
   # Actual dog/cat route needs a documented animal-specific answer or provider rate.
   if not any(re.search(r'犬|猫',x['value']) for f in ('eligible_user','fee','bring_items','quantities') for x in r['fields'].get(f,[])):continue
   hs='licpet:pet_licence'
  filled=[]
  for f,value,page in [
   ('equipment','犬猫の飼養施設について環境省の基準は温度計・湿度計の備付と低高温・清潔・採光/照明管理を求める。実際の当店の機器、空調、監視、部屋は未確認。',30),
   ('quantities','犬猫の飼養・保管について環境省基準：飼養保管従事職員1人当たり犬のみ20頭、猫のみ30頭が上限（両方は別表、繁殖は別基準、常勤換算/業種ごと算定）。店舗の定員・実人員・空きは未確認。',22)]:
   if missing(i,svc,f):add(i,svc,guide,{f:value},NATIONAL,page);filled.append(f)
  if filled:applied.append(dict(store_id=i,service_id=svc,fields=filled,registration_source_id=hs))
 d['pet_registry_care_review']={'registry':registry,'excluded':excluded,'specialist_additions':extra,'national':{'source_ids':[guide,future],'applied':applied,'scope':'犬猫の飼養施設に適用される国の設備・人員基準。個店の保有設備・営業状況・定員・予約確約ではない。数日のホテルや短時間トリミングは長期飼養用運動スペース/3時間運動が必須とは限らない。犬猫以外哺乳類基準は2026-10-15公布、2027-06-01施行（既存施設の規模は経過措置2028-06-01）、現在の個店条件への転用なし。'}}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('registry stores',len(registry),'registry rows',sum(map(len,registry.values())),'new fields',len(added),'scope national',sum(len(x['fields']) for x in applied),'national rows',len(applied))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))

"""Current legal registration and provider guidance for directly listed pet services."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
import pdfplumber
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='pet_license_provider_20261226'
EXACT='store_specific_official_directory'
PROVIDER='provider_policy_for_verified_store'
COMMON='chain_policy_for_listed_service'
PETS=('pet_hotel','pet_grooming','pet_temporary_care')
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('licpet:')]
 sources={s['id']:s for s in d['sources']}
 stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 def norm(x):return re.sub(r'\s+','',unicodedata.normalize('NFKC',x or ''))
 def source(k,folder=src,ext='html',title=None):
  m=json.loads((folder/(k+'.json')).read_text());p=folder/(k+'.'+ext)
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
  sid='licpet:'+k
  if sid not in sources:
   s=dict(id=sid,url=m['url'],title=title or m['title'],checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_pdf_reviewed' if ext=='pdf' else 'direct_official_public_page_reviewed')
   if k=='pet_licence':s['publisher_updated_date']='2026-12-11'
   sources[sid]=s;d['sources'].append(s)
  return sid
 def txt(k,folder=src):return (folder/(k+'.txt')).read_text()
 def add(i,svc,sid,fields,scope=COMMON,page=None):
  assert svc in stores[i]['listings'] and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=None,source_page=page) for k,v in fields.items()],price_examples=[],status=STATUS))
 pdf=source('pet_licence',ext='pdf')
 # Re-extract and forward-fill merged cells only; reset at heading or new establishment.
 rows=[]
 with pdfplumber.open(src/'pet_licence.pdf') as doc:
  for p,page in enumerate(doc.pages,1):
   previous=None
   for tab in page.extract_tables():
    for r in tab:
     if len(r)!=8 or r[0]=='事業所の名称':previous=None;continue
     if r[0] is not None:previous=None
     if previous is not None:r=[a if a is not None else b for a,b in zip(r,previous)]
     previous=r
     if all(r[x] for x in (0,1,2,4,5,7)) and '保管' in r[4]:rows.append(dict(page=p,name=r[0],owner=r[1],address=r[2],type=r[4],reg=r[5],start=r[6],end=r[7]))
 matches=json.loads((src/'license_matches.json').read_text())
 extras={'kohnan:183':'西宮今津店','kohnan:215':'徳島藍住店','kohnan:221':'中もず店','kohnan:348':'ミッテン府中店','kohnan:151':'保土ヶ谷星川店','kohnan:227':'港北センター南店'}
 for i,name in extras.items():
  candidates=[r for r in rows if name in norm(r['name']) and (i!='kohnan:215' or '千鳥ヶ浜87' in norm(r['address']))]
  if i=='kohnan:183':candidates=[r for r in candidates if '今津港町1番26' in norm(r['address'])]
  assert candidates,(i,name);matches.setdefault(i,[]).extend(candidates)
 skip={'kohnan:211','kohnan:239','kohnan:282','kohnan:76','kohnan:166'}
 verified=[];registrations=0
 def org(x):
  s=norm(x).replace('(株)','株式会社').replace('(有)','有限会社')
  return s if any(n in s for n in ('株式会社','有限会社','合同会社','合資会社','法人')) and '\n' not in x else '個人事業者等（公式登録一覧に名称掲載）'
 for i,records in matches.items():
  if i in skip:continue
  assert i in stores
  seen=set()
  for r in records:
   assert any(all(norm(x.get(k))==norm(r.get(k)) for k in ('name','owner','address','type','reg','end')) and x['page']==r['page'] for x in rows),(i,r['page'])
   end=re.search(r'(20\d\d)年(\d+)月(\d+)日',norm(r['end']))
   if not end or tuple(map(int,end.groups()))<(2026,12,26):continue
   key=(r['page'],norm(r['reg']))
   if key in seen:continue
   seen.add(key)
   provider=org(r['owner'])
   detail=f'コーナン公式動物取扱業登録一覧（2026-12-11更新・{r["page"]}ページ）に当該所在地の保管登録事業者として{provider}掲載。登録番号 {norm(r["reg"])}、有効期限 {norm(r["end"])}。登録とサービス掲載は別根拠。サービス別の実際の担当、当日受付・空きは店舗に確認。'
   for svc in PETS:
    if svc in stores[i]['listings']:add(i,svc,pdf,{'provider':detail},EXACT,r['page'])
   registrations+=1
  if seen:verified.append(i)
 flow=source('k_pet_flow')
 assert 'お買い物をお楽しみの間の短い時間から' in txt('k_pet_flow') and '詳しい内容は、対象店舗にお問い合わせください' in txt('k_pet_flow')
 short=[]
 for i,s in stores.items():
  if s['chain_key']=='kohnan' and all(z in s['listings'] for z in ('pet_hotel','pet_temporary_care')):
   add(i,'pet_temporary_care',flow,{'procedure':'ペットプラザ公式共通案内は買物中の短時間預かりから宿泊まで。両サービスを掲載する当店の短時間利用は対象店舗へ相談。専用受付・予約枠は未確認。','fee_scope':'公式ホテル共通案内では短時間から長期まで預かりに対応し店舗ごとに料金が異なる。短時間の個店料金・延長条件は未確認。','combination':'ペットホテルの共通案内は買物中の短時間預かりも対象。当店に両サービス掲載あり。宿泊条件と短時間条件の同一適用は未確認。'})
   short.append(i)
 east='dcm:03_3005';sid=source('kowa_higashikariki');contact=source('kowa_contact_higashikariki')
 assert '011-791-0170' in txt('kowa_higashikariki') and '店舗へお電話にて承っております' in txt('kowa_contact_higashikariki')
 for svc in ('pet_hotel','pet_grooming'):
  add(east,svc,sid,{'provider':'公式運営事業者：コーワペッツコーポレーション、PET POWERS東雁来店（DCM東雁来店内）。電話011-791-0170。','service_hours':'運営事業者掲載のペットショップ営業時間10時～19時。各サービス受付・お迎え時間は要確認。'},EXACT)
  add(east,svc,contact,{'reservation':'トリミング・ホテル予約は店舗へ電話。運営事業者の公式問い合わせフォームでは予約不可。','procedure':'店舗011-791-0170へ電話でサービス予約を相談。オンライン問い合わせフォームは予約受付対象外。'},PROVIDER)
 peace=source('peace_yao');trim=source('peace_trim')
 assert '072-928-7911' in txt('peace_yao') and '火・水お休み' in txt('peace_trim')
 add('kohnan:38','pet_grooming',trim,{'service_hours':'八尾楠根店の美容受付10:00～17:00、火・水休み（店舗別一覧）。','reservation':'完全予約制、来店遅延やキャンセルは事前連絡。','prohibited':'未接種・生後4か月未満、初回10歳以上、闘犬種は受付不可。健康状態等で断る場合あり。','eligible_user':'ワクチン3回以上接種した犬。既存利用10歳以上は同意書と体調等で判断。','fee_scope':'毛玉・もつれの程度に応じ500～5000円の追加料金案内。薬用ノミ取りも追加料金の場合あり。','procedure':'予約→スタッフと犬の体調確認→施術→引取時の仕上がり確認。帰宅後の返金・やり直しは不可との案内。','bring_items':'緊急連絡先の記入必須。'},PROVIDER)
 add('kohnan:38','pet_hotel',peace,{'provider':'運営事業者公式店舗ページのペットホテル完備、電話072-928-7911。','procedure':'八尾楠根店のペットホテルについて同店舗の問い合わせ窓口072-928-7911へ相談。個別予約手段・料金は未確認。'},EXACT)
 lovely=source('lovely_trim');directory=source('lovely_dir')
 assert 'ご連絡がなく15分以上遅れられた場合' in txt('lovely_trim') and '5種以上の混合ワクチン' in txt('lovely_trim')
 for i in ('kohnan:63','kohnan:353','kohnan:831','kohnan:383'):
  assert any('Lovely' in r['owner'] for r in matches[i])
  if 'pet_grooming' not in stores[i]['listings']:continue
  add(i,'pet_grooming',lovely,{'bring_items':'運営事業者共通美容案内：5種以上の混合・狂犬病の1年以内のワクチン証明書。','prohibited':'ワクチン未接種は受付不可。10歳以上、療養中、過去の大病等は受付しない場合あり。無連絡で15分以上遅刻はキャンセル扱い。','fee_scope':'運営事業者共通料金例は犬のサイズやコース別、オプション別。個別店舗・犬の状態による最終価格は確認。','procedure':'共通美容案内：証明書提示、同意手続、遅刻時は事前連絡。個店の予約枠は確認。'},PROVIDER)
 hb=source('hb_hotel_koto')
 assert '一時的に中断されています' in txt('hb_hotel_koto')
 add('kohnan:205','pet_hotel',hb,{'reservation':'運営事業者の江東店予約ページ確認時、ネット予約未開始または一時中断と表示。店舗直接問い合わせ。','procedure':'運営事業者江東店予約ページでは現在ネット予約未開始または中断と表示されるため店舗へ直接問い合わせ。'},EXACT)
 dcm=source('d_pet',Path('/tmp/gap-research'))
 for i,s in stores.items():
  if s['chain_key']!='dcm':continue
  if 'pet_grooming' in s['listings']:add(i,'pet_grooming',dcm,{'procedure':'DCM公式ペットサービス共通案内では詳細を各店舗に問い合わせ。個別トリミング受付・予約方法は店舗確認。','fee_scope':'DCMペットサービス共通案内の料金は各店舗の案内で確認。個店のコース別料金未確認。'})
  if 'pet_hotel' in s['listings']:add(i,'pet_hotel',dcm,{'fee_scope':'DCMペットホテル共通案内では詳細は各店舗確認。個店の宿泊料金・追加料金は別確認。'})
 d['pet_license_provider_review']={'legal_registration_store_ids':verified,'registration_rows':registrations,'excluded_ids':sorted(skip),'short_care_route':short,'provider_branch_ids':[east,'kohnan:38','kohnan:63','kohnan:353','kohnan:831','kohnan:383','kohnan:205']}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print({k:len(v) if isinstance(v,list) else v for k,v in d['pet_license_provider_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]))

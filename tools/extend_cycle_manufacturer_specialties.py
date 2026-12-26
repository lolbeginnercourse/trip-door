"""Direct manufacturer specialty bicycle routes and separate registration/recall information."""
import collections,hashlib,json,re,sys,unicodedata
from pathlib import Path
from lxml import html
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='cmsr:';STATUS='cycle_manufacturer_specialties_20261226';LIMIT='provider_policy_for_verified_store';EXACT='store_specific_official_directory'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('cycle_manufacturer_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};stores=p['stores'];sources={s['id']:s for s in d['sources']};added=set();precision=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*ts):assert all(t in txt(k) for t in ts),(k,ts)
 def src(k,ext='html'):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.'+ext)).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval='direct_official_public_page_reviewed');sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,sid,values,scope=LIMIT,page=None):
  svc='bike_repair'
  if (i,svc) not in m:return
  fs=[]
  for k,v in values.items():
   key=(i,svc,k);missing=k in m[i,svc]['unknown_fields'] or key in prior
   fs.append(dict(field=k,value=v,scope=scope,source_id=sid,source_page=page))
   if missing:added.add(key)
   else:precision.add(key)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('ヶ','ケ')
 def phone(s):return re.sub(r'\D','',s)
 def name(s):
  return norm(s).replace('ホームセンター','').replace('スーパーデポ','').replace('DCMホーマック','DCM').replace('DCMカーマ','DCM').replace('DCMダイキ','DCM').replace('DCMサンワ','DCM').replace('DCMくろがねや','DCM')
 def addr(s):
  s=re.sub(r'〒\d{3}-\d{4}','',norm(s))
  s=re.sub(r'([一二三四五六七八九])(?=丁目|条|番地|番|号|線)',lambda q:str('一二三四五六七八九'.index(q.group(1))+1),s)
  return re.sub(r'番地の|番地|丁目|番|号|[-−ー‐]|の|大字|字','',s)
 def host(i,tel):
  k='host_'+i.replace(':','_');doc=html.parse(str(base/(k+'.html')))
  assert phone(tel) in {phone(x) for x in doc.xpath('//a[starts-with(@href,"tel:")]/@href')},(i,tel)
  return src(k)
 check('takeda_faq','ご購入店舗・もしくは取扱い店舗へお問い合わせください','販売店で修理が行えない場合','販売店を介してのご対応','部品のお取り寄せ','鍵番号が不明な場合は、スペアキーの作成ができません')
 check('chacle_main','購入店もしくはCHACLE取扱店での交換を推奨','3年保証','タイヤ代金無償','摩耗状態が分かるタイヤ画像','購入証明（レシート等）','ご購入日から3０日以内')
 check('easy_main','補助輪を付ける事は出来ません','専用のドロヨケは販売しておりません','専用の前カゴは販売しておりません')
 takeda, chacle, easy=[src(k) for k in ('takeda_faq','chacle_main','easy_main')]
 # Extract exact official directory records from the captured public HTML, plus carefully documented address-format exceptions.
 rows=[]
 for f in sorted(base.glob('head_*.html'))+sorted(base.glob('chacle_*.html')):
  for tr in html.parse(str(f)).xpath('//tr'):
   c=[' '.join(x.text_content().split()) for x in tr.xpath('./td')]
   if len(c) in (4,5) and re.search(r'\d-\d',c[3]):rows.append([f.stem,c[1],c[2],c[3],c[4] if len(c)==5 else '',c[0]])
 for e in html.parse(str(base/'easy_store.html')).xpath('//div[@class="item_inner"][h4]'):
  rows.append(['easy_store',e.xpath('string(h4)'),' '.join(e.xpath('./p//text()')),e.xpath('string(div[@class="tel"]/a)'),'',''])
 exceptions={('dcm:03_3207','head_03'):'市公式旧新住所対照表p.6で旧397番地と現行壱丁目北29番地16を照合',('dcm:03_3207','chacle_3'):'市公式旧新住所対照表p.6で旧397番地と現行壱丁目北29番地16を照合',('dcm:03_4302','head_03'):'同一番地、建物名省略',('dcm:03_4302','chacle_3'):'同一番地、建物名省略',('dcm:02_4563','chacle_6'):'同一番地、建物名省略',('dcm:02_4063','chacle_10'):'同一伊吹町1263番、字名省略',('dcm:02_4507','chacle_7'):'同一藤田560-236、行政区名省略',('dcm:01_0268','chacle_9'):'浜松市公式の2024年区再編で東区中田町→中央区中田町'}
 check('hamamatsu_conversion','中郡町、中里町、中田町、長鶴町、中野町','東区','中央区')
 ham=src('hamamatsu_conversion');assert 'nplt:ageo_conversion' in sources
 routes={}
 for k,n,ad,tel,flag,pref in rows:
  for i,s in stores.items():
   if (i,'bike_repair') not in m or name(n)!=name(s['official_name']):continue
   if pref and pref!=s['prefecture']:continue
   a=addr(s['address']).removeprefix(s['prefecture']);b=addr(ad).removeprefix(s['prefecture'])
   note=exceptions.get((i,k))
   if a!=b and not note:continue
   hp=base/('host_'+i.replace(':','_')+'.html')
   if not hp.exists():continue
   if phone(tel) not in {phone(x) for x in html.parse(str(hp)).xpath('//a[starts-with(@href,"tel:")]/@href')}:continue
   hs=host(i,tel);sid=src(k);brand='HEAD' if k.startswith('head') else 'CHACLE' if k.startswith('chacle') else 'EASYBIKE'
   q=routes.setdefault(i,{})
   if brand in q:continue
   q[brand]=dict(source_id=sid,host_source_id=hs,listed_name=n,listed_address=ad,phone=tel,display_listed=flag.strip()=='〇',address_note=note)
   if note and i=='dcm:03_3207':q[brand]['address_source_id']='nplt:ageo_conversion'
   if note and i=='dcm:01_0268':q[brand]['address_source_id']=ham
   add(i,sid,{'provider':f'{brand}公式取扱店一覧の店舗名・所在地・電話を現行店と照合。'+(note+'。' if note else '')+'実際の修理受付、展示・在庫、担当者は未確認。'},EXACT)
   if brand in ('HEAD','CHACLE'):
    add(i,takeda,{'procedure':f'武田産業の{brand}製品の不具合は購入店・取扱店へ相談し、販売店修理が困難な場合は販売店を介してメーカー修理。通常の他社車両・店頭即時修理とは別。','purchase_condition':f'{brand}購入後の製品サポートは購入店または取扱店への相談経路。一般車の修理受付・他店購入車の作業成立は未確認。','combination':f'{brand}製品の部品取寄せとメーカー修理相談は販売店経由の別経路。店内作業が可能か、取寄せ価格・納期は個店確認。','same_day':'武田産業製品の内容によってメーカー修理に時間がかかる場合あり。個店での即日対応、一般修理の納期は未確認。'})
   if brand=='CHACLE':
    add(i,chacle,{'carry_in':'メーカーはCHACLEのエアレスタイヤ交換を購入店または取扱店へ相談することを推奨。リムへの適切な取付が必要。持込車の実作業・予約枠は個店確認。','eligible_user':'対象CHACLE購入者のW補償を登録し保証期間内の摩耗状態・登録内容確認後のメーカータイヤ保証経路。一般修理とは別。','prohibited':'CHACLEエアレスタイヤ保証はW補償未登録の場合対象外。QRカード再発行による保証期限延長なし。一般修理不可を意味しない。','fee':'登録済み対象CHACLEのエアレスタイヤ3年保証は摩耗状態・登録内容確認後のタイヤ代金無償。交換工賃・通常修理料・不適用時の価格は未確認。','fee_scope':'CHACLEタイヤ保証の無償はタイヤ代金に限定。取付工賃が無料とは断定しない。','quantities':'メーカーW補償の申込みは購入から30日以内、エアレスタイヤ保証は3年。保証対象確認と通常受付時間は別。','bring_items':'CHACLEメーカー保証申請は摩耗状態が分かるタイヤ画像、購入証明（レシート等）をアップロードし同梱QRカードの申請経路を利用。一般店頭修理の必須持参物とは別。'})
   if brand=='EASYBIKE':
    add(i,easy,{'prohibited':'サカイサイクルEASYBIKE専用製品条件：補助輪は取付不可、専用泥除け・前かごは販売していない。通常の別車種への取付・一般修理条件ではない。'})
 # Product-specific Maruishi listings, shown as such rather than repair certification.
 check('maruishi_contact','修理・調整、不具合などは、','お買い求めの販売店','車種名・車種記号')
 mr=src('maruishi_contact');rr=src('rebike_list','pdf');pa=src('petassist_list','pdf');maru={}
 for i,k,sid,n,ad,tel in [('kohnan:803','rebike_list',rr,'コーナン京葉船橋インター店','千葉県船橋市海神町三丁目124番地3','047-495-5700'),('kohnan:345','rebike_list',rr,'コーナン本山店','兵庫県神戸市東灘区本山南町6丁目6番27号','078-436-5750'),('kohnan:803','petassist_list',pa,'コーナン京葉船橋インター店','千葉県船橋市海神町三丁目124番地3','047-495-5700'),('kohnan:338','petassist_list',pa,'ホームセンターコーナン足立扇店','東京都足立区扇3-14-10','03-5647-5751')]:
  check(k,n,ad,tel);hs=host(i,tel)
  assert addr(ad)==addr(stores[i]['address']),(i,ad,stores[i]['address'])
  model='Re:BIKE' if k=='rebike_list' else 'ペットアシスト'
  maru.setdefault(i,[]).append(dict(model=model,source_id=sid,host_source_id=hs))
  add(i,sid,{'provider':f'丸石サイクル公式{model}公開取扱・展示資料の名・住所・電話と一致。掲載時点のモデル情報で、今の在庫、試乗、他店品修理は未確認。'},'dated_store_official_reference')
  add(i,mr,{'procedure':f'丸石サイクル製品の修理・調整・不具合は購入店に相談（通販なら通販購入先）。{model}購入経路の参考、個店の作業受付・料金は未確認。','purchase_condition':'丸石サイクル製品の購入後サポートは購入した販売店へ問い合わせる公式案内。通常修理の他店購入可否は未確認。','bring_items':'丸石サイクル商品問い合わせは車種名と車種記号を事前確認。通常店頭修理の必須書類・持参品とは別。'})
 # Separate registration route, only when independent exact register rows match.
 check('ibaraki_reg','DCM 鹿嶋店','鹿嶋市宮中2002','0299-84-5111');check('ibaraki_guide','800円(非課税)','8年間')
 check('yamaguchi_list','DCM 下関店','下関市東大和町2-12-12','083-261-4466','イオンタウン防府店','0835-26-5725')
 check('yamaguchi_guide','７００円（非課税）','譲渡証明書');check('yamaguchi_period','８年','事前連絡')
 reg={}
 for i,k,g,fee,tel,ext,years in [('dcm:03_3208','ibaraki_reg','ibaraki_guide',800,'0299-84-5111','html',8),('dcm:02_4562','yamaguchi_list','yamaguchi_guide',700,'083-261-4466','pdf',8),('kohnan:381','yamaguchi_list','yamaguchi_guide',700,'0835-26-5725','pdf',8)]:
  hs=host(i,tel);rs=src(k,ext);gs=src(g);reg[i]=dict(source_id=rs,guide_source_id=gs,host_source_id=hs,fee_yen=fee,years=years)
  add(i,rs,{'combination':'指定団体公式の防犯登録所一覧に店舗名・所在地・電話一致。通常修理と別の防犯登録手続きであり、同一枠での処理、他店購入品の修理・整備士在店は未確認。'},EXACT)
  add(i,gs,{'bring_items':f'県の防犯登録の別手続きに限り自転車本体・本人確認・購入証明または譲渡証明等、登録料{fee}円。通常の修理持参物とは別。'},'purpose_limited_chain_policy')
  if k=='yamaguchi_list':
   add(i,src('yamaguchi_period'),{'reservation':'山口県の自転車防犯登録指定団体は担当者不在等に備え事前連絡を求めている。防犯登録の手続きに限り、一般修理の予約枠・当日受付は未確認。'},'purpose_limited_chain_policy')
 # Safety-specific instructions are not ordinary repair, recycling, or store claim.
 check('recall_reminder','過去に対象外と確認された方や、予備として保管されている方も')
 check('recall_main','充電をされずに周辺に可燃物が無い場所','全11桁のロット記号','0120-870-355','2024年4月23日')
 check('jbrc_flow','破損、水濡れや膨張等の異常のある電池','JBRC会員企業製')
 check('jbrc_search','協力店ではスタッフへお声掛け','会員企業外品、回収対象外品の処分')
 d['cycle_manufacturer_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),dealer_routes=routes,maruishi_routes=maru,registration=reg,source_ids=[takeda,chacle,easy,mr],recall=dict(source_ids=[src('recall_reminder'),src('recall_main'),src('recall_lookup'),src('jbrc_flow'),src('jbrc_search'),src('jbrc_system')],notice_date='2026-12-10',underlying_notice_date='2024-04-23',phone='0120-870-355',scope='2026年12月10日は既存回収の再確認のお願い。電動アシスト自転車用の対象バッテリーは品番とロットで公式照会し、予備・過去対象外も再確認。対象なら充電せず可燃物のない場所に保管しメーカー無償交換窓口へ。自転車本体型番や購入年、取扱店から対象判定しない。通常回収のJBRCは会員企業の対象電池に限り、破損・水濡れ・膨張品等を除外する。回収店でスタッフに相談し、対象外はメーカー・自治体へ。販売店の通常修理・旧品引取・リコール受付は別であり、個店の回収対応を断定しない。'))
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');print(len(added),collections.Counter(x[2] for x in added),len(routes),collections.Counter(b for x in routes.values() for b in x),len(maru),len(reg))
if __name__=='__main__':main(Path(sys.argv[1]))

"""Official care registers, ceramics branch details, tax conditions and recycling operators."""
import csv,hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='welfare_culture_tax_recycling_20261226';EXACT='store_specific';DIR='store_specific_official_directory';PROVIDER='provider_policy_for_verified_store';NATIONAL='national_policy_not_store_confirmed';COMMON='chain_policy_for_listed_service'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('wctr:')]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 rows={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t or ''))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html',title=None):
  m=json.loads((src/(k+'.json')).read_text());p=src/(k+'.'+ext)
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
  sid='wctr:'+k
  if sid not in sources:
   obj=dict(id=sid,url=m['url'],title=title or m['title'],checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval={'pdf':'direct_official_pdf_reviewed','csv':'direct_official_government_open_data'}.get(ext,'direct_official_public_page_reviewed'))
   if ext=='csv':obj.update(data_as_of='2026-06-30',published_date='2026-07-09')
   sources[sid]=obj;d['sources'].append(obj)
  return sid
 def add(i,svc,sid,fields,scope=COMMON,page=None,line=None):
  assert (i,svc) in rows and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=line,source_page=page) for k,v in fields.items()],price_examples=[],status=STATUS))
 # Government registry: verify office identity and service dates against the current store and operator source.
 registry=source('welfare_registry');ids=['dcm:03_0205','dcm:03_3003','dcm:03_3006','dcm:03_3009','dcm:03_3011','dcm:03_3012','dcm:03_3108']
 lots={'dcm:03_0205':('星が浦大通2丁目6番36号','0154542115'),'dcm:03_3003':('稲田町南9線西9-1','0155491160'),'dcm:03_3006':('西岡1条8丁目8','0118581717'),'dcm:03_3009':('南7条通19丁目2182','0166391727'),'dcm:03_3011':('発寒9条14丁目516番地210','0116693605'),'dcm:03_3012':('厚別東5条1丁目2','0118095008'),'dcm:03_3108':('向中野7丁目16番77号','0196311582')}
 welfare=[]
 for code,kind in [('170','福祉用具貸与'),('410','特定福祉用具販売')]:
  key='welfare_'+code;sid=source(key,'csv');assert sources[sid]['url'].split('/')[-1] in (src/'welfare_registry.html').read_text()
  raw=(src/(key+'.csv')).read_bytes()
  for enc in ('utf-8-sig','cp932'):
   try:decoded=raw.decode(enc);break
   except UnicodeDecodeError:continue
  found=[]
  for line,r in enumerate(csv.DictReader(decoded.splitlines()),2):
   if norm(r['法人の名称'])!='DCM株式会社':continue
   for i in ids:
    if norm(r['事業所名'])!=norm(stores[i]['official_name']):continue
    lot,tel=lots[i]
    assert lot in norm(r['住所']) and lot in norm(stores[i]['address'])
    assert re.sub(r'\D','',norm(r['電話番号']))==tel
    assert r['事業所番号'].isdigit() and kind in r['サービスの種類']
    add(i,'welfare_support_department',sid,{'provider':f'厚生労働省の2026年6月末公表データ：{kind}のDCM株式会社・当店事業所番号{r["事業所番号"]}、電話{r["電話番号"]}。現行指定・受付可否は窓口に確認。','service_hours':f'2026年6月末公表の{kind}利用可能曜日：{r["利用可能曜日"]}。小売店・相談窓口全体の営業日とは区別。'},DIR,line=line)
    found.append(i);welfare.append([i,code,r['事業所番号']])
  assert set(found)==set(ids)
 about=source('welfare_about');assert '見積もりはすべて無料' in txt('welfare_about') and '実際に現物を触れて確認' in txt('welfare_about')
 for i in ids:
  add(i,'welfare_support_department',about,{'fee':'公式の住宅改修見積もりは無料。福祉用具購入代・レンタル代・施工費は別。','equipment':'公式共通紹介では車いす・浴槽手すり・歩行器等の現物を触れて確認できる窓口。個店の在庫・型番は未確認。'},PROVIDER)
 display=source('welfare_display');tr=[x for x in html.parse(str(src/'welfare_display.html')).xpath('//tr') if '発寒追分通店' in x.text_content()];assert len(tr)==1 and '011-669-3605' in tr[0].text_content() and 'ピタットチェアピタットクッションFit' in norm(tr[0].text_content())
 add('dcm:03_3011','welfare_support_department',display,{'equipment':'製造販売元オフィス・ラボ公式展示場一覧で当店名・住所・電話一致。ピタットチェア、ピタットクッションFit展示案内。現物・試用可否は個店確認。'},DIR)
 # Current pottery branch pages and linked booking catalogues. Preserve conflicting reference prices.
 pottery=source('culture_pottery')
 clays=[('dcm:03_3006','nishioka','西岡陶房',2000,2500,2300,2800,'週6日以上、火曜以外は10:30・14:00・15:30の掲載'),('dcm:03_3012','atsubetsu','厚別陶房',2300,2800,2300,2800,'週6日以上、曜日別表は10:00・13:30の枠掲載'),('dcm:03_3011','hassamu','発寒陶房',2300,2800,2300,2800,'週6日、1日体験受付は開講中10:30・14:00・18:00の掲載'),('dcm:03_3206','minamino','みなみ野陶房',3000,3500,2600,3200,'週6日以上、曜日別表10:00・13:30。第2・第4水曜休講'),('dcm:03_3207','ageo','上尾陶房',2800,3400,2800,3400,'週5～6日開講、曜日別時間表・偶数週等の条件あり'),('dcm:03_3108','seinan','盛南陶房',2300,2800,2300,2800,'週5～6日、曜日別午前10:00・午後13:30・夜間枠の掲載')]
 for i,key,name,p1,p2,b1,b2,hours in clays:
  bp='clay_'+key;sid=source(bp);t=txt(bp);assert name in t and f'¥{p1:,}' in t and f'¥{p2:,}' in t and name in txt('culture_pottery') and '窯や電動ろくろ' in t
  booking='clay_booking_'+key;bsid=source(booking);bt=txt(booking);assert name in bt and f'{b1:,}' in bt and f'{b2:,}' in bt
  link=json.loads((src/'clay_booking_urls.json').read_text())[booking];assert link in (src/(bp+'.html')).read_text() and link.split('/offices/')[-1]==sources[bsid]['url'].split('/offices/')[-1] and link.split('//')[1].split('.')[0] in sources[bsid]['url'];sources[bsid]['linked_provider_url']=link
  fields={'provider':f'DCM公式の陶芸教室一覧・円山陶房の当該クレイスペース{name}の個店案内。','worker':'陶芸コースに専門講師常駐、初心者に基礎から指導。','equipment':'当該陶房は窯・電動ろくろ等の基本設備完備。','service_hours':f'{name}の公式開講表：{hours}。祝日・臨時・空きは予約ページへ。','reservation':'陶房個店ページの体験予約リンクに手びねり・電動ろくろ。チケット制の通常教室とは別。','eligible_user':'初心者・団体の体験相談を案内。年齢・コース別条件は予約ページ確認。','procedure':'当該陶房の公式体験予約ページでプランを選び空きを確認。制作は講師指導。','fee_scope':f'陶房ページの手びねり{p1:,}円・電動ろくろ{p2:,}円、個別体験料。税区分は記載揺れ、総額は予約時確認。','fee':f'陶房の体験料金例：手びねり{p1:,}円、電動ろくろ{p2:,}円（税区分未確定）。','combination':'単発1日体験と、曜日固定でないチケット制通学コースの別プランあり。料金と条件はプラン毎。'}
  if key=='minamino':fields['eligible_user']='陶房個店案内：手びねり5歳以上、電動ろくろ12歳以上。'
  if key=='nishioka':fields['quantities']='当該陶房ページは最大100名同時講習が可能なスペースと記載。体験枠の定員は別確認。'
  add(i,'culture_class',sid,fields,EXACT)
  more={'fee':f'リンク先予約ページ参考料金：手びねり{b1:,}円、電動ろくろ{b2:,}円。'+('陶房紹介ページと金額相違、予約時確認。' if (p1,p2)!=(b1,b2) else '掲載価格例、税区分・追加費用は予約時確認。'),'fee_scope':'個店リンク先の1日体験参考料金。紹介ページとの相違・税区分・追加費用は確認。'}
  if key=='nishioka':
   more.update(eligible_user='手びねり5歳以上、電動ろくろ小学3年生以上の予約プラン。',quantities='手びねり最大2作品、電動ろくろ2点製作案内。',bring_items='エプロン持参、道具は無料貸出の手びねり体験案内。',delivery='焼成まで約1か月、発送可（送料別）。電動ろくろプランの記載。')
  elif key in ('ageo','seinan'):
   more.update(eligible_user='手びねり4歳程度以上、電動ろくろ小学3年生以上の予約プラン。',delivery='焼成約1か月後、郵送可（送料別）。',quantities='両体験ともお茶碗など2点程度の制作案内、個人差あり。')
   if key=='ageo':more['prohibited']='プチ体験ページの題名では未就学児限定、本文では大人も歓迎と記載が異なるため受付年齢を店舗確認。通常体験とは別。'
  elif key=='hassamu':more['quantities']='電動ろくろ体験の予約プラン名に茶碗・湯呑み等2個製作。'
  add(i,'culture_class',bsid,more,EXACT)
 # Additional lecture-level specifics, not all courses or all stores.
 examples=[('dcm:03_3011','culture_260107','バルーンアート教室',{'quantities':'第2・4木曜のバルーン教室は定員15名。','carry_in':'バルーン教室は作品持帰り袋・空気ポンプ持参（ポンプ貸出あり）。','equipment':'バルーン教室は空気ポンプ貸出あり。','fee_scope':'バルーン教室の月2回3,000円・材料費500円、入会無料（税区分未記載）。'}),('dcm:03_3006','culture_260710','前結び着付け教室',{'carry_in':'着付け教室は手持ち着物、帯、着付け道具を持参。貸出相談可。','fee_scope':'着付け教室は入会2,200円、月2回4,400円、教本代別。初回浴衣体験は入会・受講料なし（税区分未記載）。'}),('dcm:03_3108','culture_241015','バトン＆ポンポン',{'carry_in':'バトン＆ポンポン教室は動きやすい服、飲み物、上履き。','quantities':'同教室は月3回または4回。','fee_scope':'同教室の入会5,000円、月3回5,500円/月4回6,800円、用具別。体験1,100円は事前申込（税区分未記載）。'}),('dcm:03_3012','culture_stained','ステンドグラス教室',{'carry_in':'ステンドグラス用工具持込み、教室購入可。','purchase_condition':'ステンドグラス体験に使う専用工具は持参または教室購入可。教室への入会要件とは別確認。','fee_scope':'厚別東店ステンドグラス月2回150分4,950円税込、4時間7,920円税込。材料費別、入会2,200円（入会金税区分不明）。','quantities':'厚別東店のステンドグラス教室は150分または4時間、月2回コース。'})]
 for i,key,name,fields in examples:
  sid=source(key);assert name in txt(key) and norm(stores[i]['official_name']) in norm(txt(key))
  add(i,'culture_class',sid,fields,EXACT)
 # National refund rules, no claim about actual shop-specific method or no fee.
 tax=source('tax');buy=source('tax_buy');refund=source('tax_refund');faq=source('tax_faq');elig=source('tax_eligibility','pdf')
 assert '2026年11月１日' in txt('tax') and '一つでも所持していない場合' in txt('tax') and '政府が返金手続に係る手数料を徴収することはありません' in txt('tax_faq')
 coupon=source('k_coupon');assert '2026/12/21（月）～12/31（木）' in txt('k_coupon') and '免税販売' in txt('k_coupon')
 tax_ids=[]
 for i,s in stores.items():
  if (i,'tax_free_service') not in rows:continue
  add(i,'tax_free_service',tax,{'prohibited':'2026年11月1日以降購入分の国制度：国内消費した消耗品は返金対象外。レシート単位で購入物品が一つでも欠けると全体の確認・返金不可。金・白金地金等、非課税物品対象外。','quantities':'出国時自分で全て所持し国外持出できる数量に限る。同一店同日税抜5,000円以上等。','bring_items':'出国時は旅券と購入物品全てを所持し、手荷物預け前に税関確認。入店・購入時の証明書類は資格別。'},NATIONAL)
  add(i,'tax_free_service',buy,{'delivery':'国制度では免税店で運送契約して引渡す直送や事業者輸出の別方式あり。自分で持出す場合と別。対象店の海外発送対応は未確認。'},NATIONAL)
  add(i,'tax_free_service',faq,{'fee':'国は返金手続の手数料を徴収しない。代行業者利用時の手数料負担は法令上一定でなく、当店固有の手数料・返金額は未確認。'},NATIONAL)
  add(i,'tax_free_service',refund,{'procedure':'購入時に案内される返金方法を確認し、出国時税関確認の後に免税店等から返金。方法・具体期限は免税店等へ問い合わせ。'},NATIONAL)
  add(i,'tax_free_service',elig,{'eligible_user':'外国籍非居住者は対象の在留資格等・原則入国から6か月未満（外交、公用、米軍例外）。日本国籍非居住者は一時帰国後6か月未満、海外住所・居所継続2年以上を書類で確認。','bring_items':'国の対象者一覧：旅券等、資格により上陸許可書・特定登録者カード。日本国籍非居住者は旅券と国外転出記載のマイナンバーカード、在留証明または戸籍附票写し等。'},NATIONAL,page=1)
  if s['chain_key']=='kohnan':add(i,'tax_free_service',coupon,{'combination':'コーナンプラス2026年12月クーポン（200円引・商品1点10%引）は免税販売を割引対象外と明記。2026年12月31日までの掲載に限定。'},COMMON)
  tax_ids.append(i)
 # Exact operator's receipt instructions for three sites, no transfer to unknown Toyota operator.
 paper=source('paper_toyohashi',title='大東紙業公式 東三河地区古紙回収BOX一覧');common=source('paper_common',title='大東紙業公式 古紙回収BOX受入品目')
 assert 'DCM21豊橋汐田橋店' in txt('paper_toyohashi') and '愛知県豊橋市牟呂町字扇田21番地3' in txt('paper_toyohashi')
 add('dcm:01_0251','paper_recycling',paper,{'provider':'大東紙業株式会社公式東三河回収BOX一覧で当店名と住所一致。','equipment':'大東紙業の古紙回収BOX。'},DIR)
 add('dcm:01_0251','paper_recycling',common,{'carry_in':'大東紙業公式回収BOXの対象：段ボール、新聞（チラシ含む）、雑誌・雑がみ。個店の追加品目未確認。','prohibited':'油がしみた段ボール、燃えがら、使用済ティッシュ・紙おむつ等、木くず・鉄・発泡スチロール・プラスチック等は回収不可。','procedure':'古紙回収BOXへ対象古紙を持ち込む。個別回収時間と投入量は確認。'},PROVIDER)
 eh=source('eco_home',title='エコファミリー公式 回収品目・分別・アプリ案内');assert 'ヒモで縛って入れてください' in txt('eco_home') and '古着は中身が出ないように袋に入れてください' in txt('eco_home')
 for i in ('dcm:01_0214','dcm:01_0302'):
  add(i,'paper_recycling',eh,{'eligible_user':'提供者共通では誰でも利用できる無料古紙・古着回収。個店BOX時間は9～20時。','prohibited':'写真、カーボン紙、紙トレー、アルミ箔、銀紙、シールは受入不可。紙以外の付着物は除去。','procedure':'新聞・雑誌はひもで束ね、段ボールは畳み、牛乳パックは洗い切り開いて投入する。','bring_items':'対象古紙を分別、新聞・雑誌はひもで束ねる。','fee_scope':'公式回収BOX対象品目を無料で受入。店舗側の他リサイクル制度とは区別。','combination':'任意の公式アプリでスタンプ1個・1エコポイント、景品キャンペーン応募。個別特典は時期による。'},PROVIDER)
  add(i,'used_clothing_recycling_free',eh,{'eligible_user':'提供者共通案内は誰でも利用可能。個店BOX時間9～20時。','carry_in':'共通対象は古着、靴、鞄、毛布、帽子、子供服、タオル等。個店追加品目要確認。','prohibited':'濡れたもの、敷・掛布団、座布団、枕、ベッドマット、ベッドパッド、羽毛布団は不可。','procedure':'古着は中身が出ないよう袋に入れて古着BOXへ。靴・鞄も同じBOX。','bring_items':'中身が出ない袋に入れる。','fee_scope':'エコファミリー対象衣類無料回収。その他廃品の処理とは区別。','combination':'任意のエコファミリーアプリのスタンプ・景品キャンペーン案内。'},PROVIDER)
 # Additional exact, provider-specific tire service menu and FAQ; no unrelated brand transfer.
 auto=[('dcm:01_0308','toyota','豊田店'),('dcm:02_4028','tamano','玉野店'),('dcm:02_4063','uwajima','宇和島北店'),('dcm:02_4562','shimonoseki','下関店'),('dcm:03_3006','nishioka','西岡店')]
 for i,key,name in auto:
  sid=source('auto_'+key);t=txt('auto_'+key)
  assert name in t and '他店やインターネットで購入されたタイヤ' in t and '各種作業は（組み替え、バランス調整、脱着、廃タイヤ処分）1本から' in t
  add(i,'auto_in_car_pit',sid,{'purchase_condition':'店舗購入タイヤと他店・ネット購入タイヤ交換の工賃表が別。持込は新品純正サイズ16インチまでが共通範囲、それ以上は個店相談。','quantities':'タイヤ交換や組替・バランス調整、脱着、廃タイヤ処分は1本から。一般的作業30分～1時間程度、現車状態により変わる。','combination':'タイヤ組替・バランス調整・脱着・廃タイヤ処分のほか、個店工賃表にパンク修理・バッテリー交換等。個別作業可否は確認。','procedure':'当該店の電話または公式WEB予約案内。持込・車格・タイヤ寸法は事前に店舗へ作業可否を確認。','eligible_user':'持込は新品の純正サイズ16インチまでの共通案内、輸入車・TPMS装着車・車検非対応車は受付外。個別車両は事前確認。','prohibited':'違法改造車、車検非対応車、取付後に違法状態となるものは作業を断る。'},DIR)
 sid=source('dcm_minami');assert 'タイヤ交換など、お車のメンテナンスを承ります' in txt('dcm_minami') and 'カーピット 9:00～20:00' in txt('dcm_minami')
 add('dcm:02_4453','auto_in_car_pit',sid,{'service_hours':'DCM南生駒店公式カーピット通常9:00～20:00。作業受付終了は未確認。','procedure':'公式店舗ページはカーピットでタイヤ交換等を掲載。個別作業の相談は店舗へ。運営事業者・料金は未確認。'},EXACT)
 d['welfare_culture_tax_recycling_review']={'welfare_registry_rows':welfare,'welfare_store_ids':ids,'clay_ids':[x[0] for x in clays],'clay_price_conflict_ids':['dcm:03_3006','dcm:03_3206'],'tax_ids':tax_ids,'auto_ids':[x[0] for x in auto],'paper_operator_toyohashi':'dcm:01_0251','eco_scope_ids':['dcm:01_0214','dcm:01_0302']}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');print({k:len(v) if isinstance(v,list) else v for k,v in d['welfare_culture_tax_recycling_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]))

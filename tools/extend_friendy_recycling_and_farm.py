"""Independent pet provider sources, dated recycling report and separate farm-rental reference."""
import json,sys,hashlib,collections,re
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
P='frf:';STATUS='friendy_recycling_farm_20261226'
EXACT='store_specific_provider_reviewed';PDF='store_specific_provider_pdf_service_reviewed';LIMIT='provider_policy_for_verified_store';DATED='dated_store_official_reference'
def main(base):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 d['condition_checks']=[x for x in d['condition_checks'] if not x.get('source_id','').startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 sources={s['id']:s for s in d['sources']};added=set();summary=collections.Counter()
 def txt(k):return (base/(k+'.txt')).read_text()
 def source(k,ext='html',kind='direct_official_public_page_reviewed'):
  sid=P+k;md=json.loads((base/(k+'.json')).read_text());b=(base/(k+'.'+ext)).read_bytes()
  assert md['status']==200 and md['sha256']==hashlib.sha256(b).hexdigest(),k
  if sid not in sources:
   sources[sid]=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=kind);d['sources'].append(sources[sid])
  return sid
 def add(i,svc,k,fields,scope=EXACT,ext='html',page=None,also=False,prices=(),kind='direct_official_public_page_reviewed'):
  assert (i,svc) in m
  fs=[]
  for f,v in fields.items():
   key=(i,svc,f);existing=m[i,svc]['fields'].get(f,[])
   was=f in m[i,svc]['unknown_fields'] or (bool(existing) and all(x.get('source_id','').startswith(P) for x in existing))
   if (was and key not in added) or also:
    fs.append(dict(field=f,value=v,scope=scope,source_id=source(k,ext,kind),source_page=page))
    if was and key not in added:summary[scope]+=1;added.add(key)
  pp=[dict(service_id=svc,label=l,unit=u,yen=y,lower_bound=False,tax='税込',page=pg,condition=c,source_id=source(k,ext,kind)) for l,u,y,pg,c in prices]
  if fs or pp:d['records'].append(dict(store_id=i,service_id=svc,source_id=source(k,ext,kind),fields=fs,price_examples=pp,status=STATUS))
 def check(k,*phrases):assert all(x in txt(k) for x in phrases),(k,phrases)
 # Same branch: official host has both the general pet desk and specific salon numbers;
 # provider store and salon pages both contain the matching renewed boarding registration.
 i='kohnan:264'
 check('k264','あすと長町二丁目3番10号','022-395-5949','022-746-8981')
 check('friendy_store','あすと長町２丁目３番１０号','022-395-5949','登録番号 第21117002号','令和 8年 4月13日')
 check('friendy_salon','あすと長町２丁目３番１０号','022-746-8981','登録番号 第21117002号','9:30～18:30')
 check('friendy_store','ホテル預かりはワンちゃんのみ','小型犬８歳以下、中型犬7歳以下','５種以上','疾患治療中や手術直後で獣医師の許可がない場合','飼い主様の身分証明書','カウンセリングシート','お電話で承ります')
 add(i,'pet_hotel','friendy_store',{'prohibited':'個店公式ホテルは犬のみ、小型犬8歳以下・中型犬7歳以下。混合5種以上・狂犬病ワクチン、ノミ・ダニ予防済み。疾患治療中・手術直後で獣医師許可がない場合は不可。',
  'procedure':'電話で氏名・予定時間を申告し、受付でカウンセリングシート、食欲・排泄・食事量等を確認。迎え時に荷物確認と預かり中の日記の引渡し。',
  'bring_items':'普段のフード・おやつ・おもちゃ、混合ワクチン証明、飼い主の身分証、狂犬病接種証明等。詳細個店案内。'})
 add(i,'pet_hotel','friendy_store',{'eligible_user':'当該個店公式では犬のみ（猫は宿泊対象外）、小型犬8歳以下・中型犬7歳以下。ワクチン5種以上・狂犬病・ノミダニ予防済み。体格や健康状態を相談。',
  'reservation':'個店ドッグホテル案内では電話で受付。Pet Plazaのオンライン予約経路とは別、予約成立と空きは未確認。',
  'provider':'ペットプラザあすと長町のフレンディ個店公式ホテル案内。住所・保管登録番号・電話照合。店舗一般窓口022-395-5949、サロン窓口022-746-8981。'},also=True)
 check('friendy_hotel','宿泊はもちろん、一時お預かり','専門のスタッフ','ペットプラザあすと長町店','022-746-8981','9:30～18:30','店舗により異なります')
 add(i,'pet_hotel','friendy_hotel',{'worker':'照合済み提供者のドッグホテル共通案内は動物の知識を持つスタッフによる預かり。個店の常駐人数・夜間体制は未確認。',
  'fee_scope':'提供者のホテル案内では料金メニューは店舗別、各店舗へ確認と明記。現行の個店料金・追加費用は未確認。'},LIMIT)
 add(i,'pet_hotel','friendy_salon',{'service_hours':'同住所のサロン公式店舗窓口9:30～18:30、電話022-746-8981。Pet Plaza一般窓口・チェックイン/アウトの具体枠・臨時営業とは別。'},also=True)
 check('friendy_faq','24時間エアコン完備','個別部屋','宿泊中にトリミング','ご予約の際にお問い合わせください')
 add(i,'pet_hotel','friendy_faq',{'equipment':'照合済み提供者共通FAQは夜に24時間空調・ベッド・トイレ付きの個別部屋と説明。個店の実設備・部屋数・夜間スタッフ常駐とは別で未確認。',
  'combination':'提供者の共通FAQでは宿泊中のトリミングは状況により予約時相談。個店同時受付・割引は未確認。'},LIMIT)
 for q,reason in [('hotel_cat','当該個店公式のホテルは犬のみ。猫は対象外。'),('hotel_large_dog','当該個店公式の対象は小型犬8歳以下・中型犬7歳以下のみ。大型犬の宿泊条件とは不一致。'),('hotel_age_10','小型犬8歳以下と明記され、10歳の小型犬は年齢条件と不一致。')]:
  d['condition_checks'].append(dict(store_id=i,service_id='pet_hotel',question_id=q,status='condition_excluded',reason=reason,scope=EXACT,source_id=source('friendy_store')))
 # Same provider explicitly advertises short-time care alongside lodging; shared
 # hotel terms are limited candidates, not a claim that the overnight-only
 # food/bed rules apply to short care.
 add(i,'pet_temporary_care','friendy_hotel',{'eligible_user':'同住所店舗が対応一覧にある提供者のドッグホテル共通案内は一時預かりも掲載。犬のワクチン・小型犬8歳以下/中型犬7歳以下の共通条件あり。短時間個別受付は未確認。',
  'prohibited':'提供者共通ドッグホテル（短時間の案内併記）では疾患治療中・手術直後で獣医師許可がない場合不可、ワクチン要件あり。短時間個別規約は未確認。',
  'reservation':'一時預かりも案内する提供者共通フローでは電話予約。短時間枠、即日利用の可否は未確認。',
  'worker':'提供者のドッグホテル共通案内は動物の知識を持つスタッフが担当。一時預かりの個別担当・人数未確認。',
  'service_hours':'提供者ドッグホテル対応一覧のあすと長町受付時間9:30～18:30。短時間預かり最終受付・個別利用時間は未確認。'},LIMIT)
 add(i,'pet_temporary_care','friendy_hotel',{'provider':'提供者のドッグホテル案内に一時預かりも明記、同店名・電話・保管登録の照合済。短時間の具体条件は個店へ。'},LIMIT,also=True)
 check('friendy_store','予定時刻を３０分すぎた場合はキャンセル','１０分につき５６０円','ネコちゃんのシャンプー','猫のカットについては')
 add(i,'pet_grooming','friendy_store',{'prohibited':'犬は混合5種以上・狂犬病接種とノミダニ予防。疾患治療中・手術直後は獣医師許可がない場合受付不可。無連絡30分遅刻はキャンセル。年齢制限は問い合わせ。猫カットは店舗により異なる。','fee_scope':'個店公式の毛玉・抜毛処理は10分560円、別オプション料金あり。種別・体格・状態別の価格表を案内。'})
 add(i,'pet_grooming','friendy_store',{'eligible_user':'犬のワクチン・ノミダニ予防要件、猫シャンプー・お手入れ案内。猫カットは店舗別、年齢制限は要問い合わせ。','bring_items':'犬は毎年のワクチン接種後に証明提示。猫具備書類は個店確認。','equipment':'個店提供者のトリミング工程案内にブロワー、ドライヤー、休憩用ケージの記述。個別機材型式・使用可否は未確認。'},also=True)
 add(i,'pet_grooming','friendy_salon',{'service_hours':'同住所サロン公式窓口9:30～18:30、電話022-746-8981。一般ペット売場時間9:30～20:00等やオンライン予約窓口表示9:30～19:00とは別。個別最終受付は未確認。','provider':'フレンディの個店サロン公式ページ、住所・電話・保管番号照合。'},also=True)
 # Two independent official entry points link identical binary tariffs. Keep only
 # distinct examples, and preserve size/coat and store-specific adaptation.
 for a,b in [('friendy_dog_new','friendy_dog_old'),('friendy_cat_new','friendy_cat_old')]:
  assert (base/(a+'.pdf')).read_bytes()==(base/(b+'.pdf')).read_bytes()
  source(b,'pdf')
 dog=[]
 for label,pg,amounts,line in [('チワワ ロング',3,(5400,7500),'チワワ ロング'),('柴犬',2,(7300,10900),'柴犬'),('プードル 5kg台まで',3,(7100,10300),'プードル 5kg台まで')]:
  t=txt('friendy_dog_new').split('\f')[pg-1]
  assert any(line in ln and all(format(y,',')+'円' in ln for y in amounts) for ln in t.splitlines()),(label,amounts)
  dog += [(label,u,y,pg,'あすと長町個店公式のリンク料金表。犬種・体重区分に限定、毛玉・状態・オプション追加別。') for u,y in zip(('シャンプーコース','カットコース'),amounts)]
 add(i,'pet_grooming','friendy_dog_new',{'fee':'税込掲載例：柴犬シャンプー7,300円・カット10,900円、チワワ長毛5,400円・7,500円、プードル5kg台まで7,100円・10,300円。追加料金別。'},PDF,'pdf',None,also=True,prices=dog)
 t=txt('friendy_cat_new')
 assert '短毛' in t and '8,940円' in t and '11,310円' in t and '15,530円' in t and '店舗によって対応が異なります' in t
 cats=[(l,u,y,1,'あすと長町個店公式リンクの猫料金表。猫カットは店舗により異なり当店受付可否は問い合わせ。') for l,u,y in [('猫 短毛','シャンプーコース',8940),('猫 長毛','シャンプーコース',11310),('猫 長毛','カットコース',15530)]]
 add(i,'pet_grooming','friendy_cat_new',{'fee':'猫料金表：短毛シャンプー8,940円、長毛シャンプー11,310円、長毛カット15,530円（各税込）。猫カットは個店要確認。料金表の空欄から不可とは断定しない。'},PDF,'pdf',1,also=True,prices=cats)
 # Distinct pet operator in Fukuroi, exact phone and address. Generic boarding
 # wording must not establish specific short-time or overnight acceptance.
 i='kohnan:355'
 check('k355','静岡県袋井市高尾3000番地','0538-31-3338','ペットプラザノブレスパルク袋井店')
 check('kamoya','ペットプラザ　ノブレスパルク袋井店','0538-31-3338','静岡県袋井市高尾3000番地','AM9:30～PM8:00','犬・猫の預かり')
 for svc in ('pet_hotel','pet_grooming','pet_temporary_care'):
  add(i,svc,'kamoya',{'service_hours':'照合済みカモヤ公式ペット部門掲載9:30～20:00・元日休み、電話0538-31-3338。コーナン側週末9:00開始表記と差異があり、個別受付・最終時間は未確認。'})
  add(i,svc,'kamoya',{'provider':'ペットショップカモヤの袋井個店公式ページ、店名・住所・電話一致。犬猫美容・預かりを事業内容に掲載。宿泊/短時間の具体の受入は未確認。'},also=True)
 add(i,'pet_temporary_care','kamoya',{'eligible_user':'照合済み提供者の個店案内に犬・猫の預かりを掲載。コーナン本体の一時預かり掲載と照合し、宿泊/短時間ごとの対象・体格・年齢・当日受入は未確定。'},LIMIT)
 add(i,'pet_hotel','kamoya',{'eligible_user':'照合済み個店提供者の案内には犬・猫の預かりあり。ただし宿泊と短時間の区分は明示せず、猫の宿泊可能とは断定しない。'},LIMIT,also=True)
 # Takatsuki exact alternate official domain: 15-minute price differs from the
 # corporate guide's 30min increments. Preserve both, no guessed application.
 check('takatsuki_self','JNP株式会社','高槻市芝生町4丁目5-4','072-677-5665','１５分：¥２５０＋税','ご予約者様優先制','シャンプーやカット等ができます')
 check('jnp_current','30分ごとに追加できます（最大3時間）')
 add('kohnan:36','pet_self_wash','takatsuki_self',{'combination':'同じ個店のセルフ洗浄室で利用者自らシャンプーとカット等の作業ができると別公式ページに記載。スタッフによるトリミング施術とは別。'})
 add('kohnan:36','pet_self_wash','takatsuki_self',{'fee_scope':'個店の別公式ページは30分税別500円・15分税別250円、法人側案内は30分税込550円・30分ごと追加。15分区分の現在適用、延長単位・最終額は窓口確認。',
  'quantities':'個店別公式ページには15分区分の記載、法人公式は30分追加・最大3時間。記載差があるため最短時間や延長単位は未確定。',
  'reservation':'個店別案内は予約者優先制、法人公式は電話または受付カウンターで予約を案内。無予約・当日利用成立は未確認。'},also=True)
 # A 2026 operator-authored local-government report verifies the same building.
 # Other documents have an address difference and are not transferred.
 check('seto2026','ＤＣＭカーマ２１瀬戸店 本館','愛知県瀬戸市西原町二丁目68番地','令和 8 年 5 月 29 日','インクカート')
 page=next(n for n,x in enumerate(txt('seto2026').split('\f'),1) if 'インクカート' in x and '毎営業日' in x)
 add('dcm:01_0208','ink_cartridge_recycling','seto2026',{'service_hours':'愛知県公表のDCM提出2026年5月29日・令和7年度実績報告（21瀬戸店本館、住所一致）ではインクカートリッジ等の回収を毎営業日実施と記載。当時の実績で、現在の回収時間・休止は未確認。',
  'combination':'同じ2026年提出実績には車バッテリー・刃物・インクカートリッジ回収の併記あり。各品目の現行持込条件・同時回収可否は未確認。'},DATED,'pdf',page,kind='direct_operator_report_published_by_local_government')
 # Independent agricultural rental comparison. Never attach to any matrix row.
 check('nakae_small','小規模の家庭菜園','約330','サイズ区分：　小型','3,300','円（税込）','馬淵町633-1')
 check('nakae_delivery','レンタル配送料金表（片道）','道のり換算','～10km','3,000円','～15km','4,500円','～50km','15,000円')
 check('nakae_process','免許証などの本人確認書類','契約書面にサイン','延長料金','ご契約者様立ち会い')
 bands=[(10,3000),(15,4500),(20,6000),(25,7500),(30,9000),(35,10500),(40,12000),(45,13500),(50,15000)]
 for km,yen in bands:
  assert re.search(r'～'+str(km)+r'km\s+'+format(yen,',')+r'円',txt('nakae_delivery'))
 d['independent_farm_rental_reference']={'store_context':'kohnan:831','provider':'株式会社ナカエ','address':'滋賀県近江八幡市馬淵町633-1','machine':'ミニ耕耘機A（小規模菜園用）','daily_price_yen':3300,'tax':'レンタル料税込。配送料の税区分・追加費用は未確定。','size_class':'小型','reference_plot_area_m2':330,'scope':'別事業者・選定157店の固定集計外。コーナンの貸出機種、料金、配達は未確認。掲載機種や面積は参考例、在庫・日程・受付は要確認。修理と貸出は別。','delivery_bands':[{'max_road_km':km,'one_way_yen':y} for km,y in bands],'delivery_note':'道路距離上限の区分、片道料金。配達と引取の両方は2便分。50km超は相談。複数品同乗・空き便の条件、混在受取方法は個別見積。','process':'電話または申込フォーム、日時確定の連絡。本人確認書類（免許証等）、契約署名、代金支払。返却時本人立会い。事故等の保険、破損・延長の費用等は個別規約を確認。本人確認と運転資格を区別。','source_ids':[source(k) for k in ('nakae_small','nakae_delivery','nakae_process')]}
 d['friendy_recycling_review']={'source_ids':sorted(s for s in sources if s.startswith(P)),'added_by_scope':dict(summary),'unmapped':['豊橋汐田橋専門館は扇田35番1、本体21番3と異なるため回収条件を転用せず。','稲沢2024報告の陸前宮前表記と現行陸田宮前に差、現行店の回収日へ転用せず。','ダイキアクシス2URL及び新DASP公式403、旧DCMペット3候補503。']}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print(dict(summary),len(added),sum(len(r['price_examples']) for r in d['records'] if r.get('status')==STATUS))
if __name__=='__main__':main(Path(sys.argv[1]))

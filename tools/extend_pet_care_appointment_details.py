"""New provider routes and a second pass on explicitly short-care tariff conditions."""
import collections, hashlib, json, re, sys, unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='pet_care_appointment_detail_20261226';P='pca:'
EXACT='store_specific_provider_reviewed'
PDF='store_specific_provider_pdf_service_reviewed'
LIMIT='provider_policy_for_verified_store'
DATED='dated_store_official_reference'

def main(base):
 d=json.loads(FILE.read_text())
 old={tuple(x) for x in d.get('pet_care_appointment_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
 d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 d['condition_checks']=[q for q in d['condition_checks'] if not q.get('source_id','').startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 sources={s['id']:s for s in d['sources']};done=set();counts=collections.Counter();precise=set()
 def text(k):return (base/(k+'.txt')).read_text()
 def check(k,*tokens):assert all(t in text(k) for t in tokens),(k,tokens)
 def src(k,ext='html',retrieval='direct_official_public_page_reviewed'):
  sid=P+k;md=json.loads((base/(k+'.json')).read_text())
  assert md['status']==200 and hashlib.sha256((base/(k+'.'+ext)).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,title=md['title'],url=md['url'],checked_jst=md['checked_jst'][:10],sha256=md['sha256'],retrieval=retrieval)
   d['sources'].append(s);sources[sid]=s
  return sid
 def add(i,svc,sid,values,scope=EXACT,page=None,also=False,prices=()):
  r=m[i,svc];fs=[]
  for k,v in values.items():
   key=(i,svc,k);existing=r['fields'].get(k,[])
   missing=k in r['unknown_fields'] or key in old
   if (missing and key not in done) or also:
    fs.append(dict(field=k,value=v,scope=scope,source_id=sid,source_page=page))
    if missing and key not in done:counts[scope]+=1;done.add(key)
    elif not missing:precise.add(key)
  pp=[dict(service_id=svc,label=l,unit=u,yen=y,lower_bound=False,tax='税込',page=page,condition=c,source_id=sid) for l,u,y,c in prices]
  if fs or pp:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=pp,status=STATUS))
 def linked(k,name):
  assert any(name in a.get('href','') for a in html.parse(str(base/(k+'.html'))).xpath('//a[@href]')),k
 # New direct retrieval of the booking-linked two-page tariff. It was
 # previously available but its unusual day-column labels were not mapped.
 check('k38','ペットプラザ八尾楠根店','072-928-7911','大阪府八尾市楠根町')
 check('peace_yao','072-928-7911','ペットホテル完備','AM 9:00 ～　PM 8:30')
 check('yao_booking','ペットプラザ 八尾楠根店','072-998-9980')
 linked('yao_booking','1740988846.pdf')
 check('yao_salon','☎072-928-7911','初日（税込）','2日目以降（税込）','ネコちゃんのトリミングは、お受けできません','お散歩は、お客様のご希望に応じて行います。')
 i='kohnan:38';yao=src('yao_salon','pdf','direct_official_linked_price_pdf')
 check('yao_salon','大型犬                5,500円          11,500円','中型犬                4,500円           9,000円','小型犬                3,500円           7,000円','猫                3,500円           7,000円')
 note='個店公式予約リンクの列見出しをそのまま区別。2日目以降が累計か追加額か不明。泊数別総額・繁忙期・受入は要確認。'
 hotels=[(label,unit,y,note) for label,a,b in [('大型犬',5500,11500),('中型犬',4500,9000),('小型犬',3500,7000),('猫',3500,7000)] for unit,y in [('初日（表記）',a),('2日目以降（表記）',b)]]
 add(i,'pet_hotel',yao,{'fee_scope':'個店の税込料金表は初日と2日目以降の別列。後者の累計・追加額の意味と宿泊総額は明示されず、実際の見積が必要。','quantities':'料金表には初日・2日目以降の区分あり。最長泊数、部屋数、空きは不明。'},PDF,2)
 add(i,'pet_hotel',yao,{'fee':'税込初日：小型犬・猫3,500円、中型犬4,500円、大型犬5,500円。2日目以降の列は順に7,000円、9,000円、11,500円。累計・追加額か不明、総額換算しない。','eligible_user':'個店ホテル料金表には猫・小型・中型・大型犬の区分がある。年齢・健康状態・体格・空きの受入条件は要確認。'},PDF,2,True,hotels)
 add(i,'pet_hotel',src('peace_yao'),{'service_hours':'個店提供者公式は売場9:00〜20:30、コーナン側ペット窓口9:00〜20:00。宿泊のチェックイン・アウトと最終受付は別途確認。'})
 # The corporate hotel guide does not list this franchise in its specific
 # booking table, so only general guidance is used, never confirmed terms.
 check('peace_hotel','料金は前納になります','普段あげているフードを、宿泊日数分ご用意ください。','3ヶ月未満（ワクチンが終わっていない仔）はお預かりできません。','お預かり期限以前のお引き取りによる返金は不可')
 sh=src('peace_hotel')
 add(i,'pet_hotel',sh,{'carry_in':'提供者の共通ホテル案内では宿泊日数分の普段の食事を持参、食物持参が必要。八尾楠根は共通案内の予約対象店表に載らず、個店適用は要確認。','bring_items':'提供者共通ホテル案内は1年以内のワクチン接種証明・狂犬病予防接種証明・食事の持参、個店適用は要確認。','prohibited':'提供者共通ホテル案内では3か月未満でワクチン未完了は不可、シニア犬猫は事前相談。八尾楠根個店の年齢・接種条件は未確認。','worker':'提供者共通ホテル案内ではMIX犬の体格をスタッフが実際に確認、散歩2回と案内。個店料金表には希望に応じ散歩と記載され、回数・スタッフ常駐は未確認。'},LIMIT)
 # In the actually linked salon PDF, cats are expressly excluded, unlike
 # overnight boarding; do not use the hotel cat price for grooming.
 groom=[]
 for label,a,b in [('チワワ（ロング）',4000,5500),('柴犬',6000,8000),('トイプードル',6000,8000)]:
  assert any(label in line and f'{a:,}円' in line and f'{b:,}円' in line for line in text('yao_salon').split('\f')[0].splitlines())
  groom.extend([(label,u,y,'個店予約リンクの税込掲載額。毛玉・状態・追加時間は別料金、改定要確認。') for u,y in [('シャンプーコース',a),('カットコース',b)]])
 add(i,'pet_grooming',yao,{'fee':'個店料金表の税込例：長毛チワワ4,000円/5,500円、柴犬6,000円/8,000円、トイプードル6,000円/8,000円（シャンプー/カット）。','prohibited':'個店予約リンクの価格表では猫トリミング不可。年齢・ワクチン未接種・体調不良・噛み癖等で中断/拒否の場合。ホテルの猫料金とはサービス別。'},PDF,1,True,groom)
 yg=src('yao_groom','pdf','direct_official_linked_price_pdf')
 linked('peace_yao','60d6e64ed08611f634c8f51ef17902a3.pdf')
 assert '小 型 1 0 歳 以 上' in text('yao_groom') and '大型7歳以上' in text('yao_groom')
 add(i,'pet_grooming',yg,{'eligible_user':'提供者の個店リンクPDFでは初回小型10歳以上・中型8歳以上・大型7歳以上は受付不可。現在の別予約PDFは年齢等で断る場合とだけ記載し、個別年齢基準は要確認。','service_hours':'提供者の個店PDFは美容受付10:00〜16:00、共通一覧10:00〜17:00、オンライン窓口10:00〜18:00と記載差。現在の最終受付は電話確認。'},PDF,1,True)
 # New independently published clinic provides vaccinations at the same site,
 # which is a separate service and does not establish a same-day hotel booking.
 check('k338','03-5691-5500','03-6807-1302','東京都足立区扇')
 check('adachi_clinic','足立区扇3-14-10','03-6807-1302','各種予防接種','1コマ20分の予約優先制（当日予約可）')
 add('kohnan:338','pet_hotel',src('adachi_clinic'),{'combination':'同施設の別窓口「コーナン足立扇どうぶつ病院」は予防接種・診察を案内（20分枠、予約優先、当日予約可、03-6807-1302）。ホテルのワクチン要件・接種当日の預かり・併用予約は別途確認。病院診療曜日は本体案内と異なるため予約確認。'})
 # Independent official account matches address and number. Only grooming,
 # not pet hotel or self-wash hours, can be attributed to its special hours.
 check('south_line','南十番町1丁目1-2','0526535151','トリミングは09:00~19:00')
 check('k222','052-653-5151','全日10:00-19:00')
 add('kohnan:222','pet_grooming',src('south_line',retrieval='direct_store_official_social_account_reviewed'),{'service_hours':'同住所・電話の店舗公式LINEは美容9:00〜19:00、本体のペット窓口は10:00〜19:00。9時台の受付可否・最終施術は未確認。'})
 # Newly found official recruitment page confirms the actual operator, but
 # qualifications are hiring criteria, not proof of staffing at a given time.
 check('matsudo_job','株式会社イノセントテール','五香八丁目44-6','トリマー資格必須')
 add('kohnan:805','pet_grooming',src('matsudo_job'),{'worker':'同地の登録事業者イノセントテール名義の公式求人ではトリミング担当の採用要件はトリマー資格。実際の担当者の資格・在店、ホテル人員は未確認。'},LIMIT,also=True)
 # Explicitly short-time columns and common emergency-care clauses in each
 # independently linked store PDF. Never move overnight-only rules to short care.
 raw=Path('/tmp/pet-conditions');texts=Path('/tmp/gap18/pdftext'); norm=lambda t:re.sub(r'\s+','',unicodedata.normalize('NFKC',t))
 choices={}
 for f in sorted(texts.glob('kohnan-*-*-0.txt'),reverse=True):
  match=re.fullmatch(r'kohnan-(\d+)-(hotel|trimming)-0\.txt',f.name)
  if not match:continue
  n,kind=match.groups();i='kohnan:'+n;svc='pet_temporary_care'
  if (i,svc) not in m or i in choices:continue
  sid=f'booking:{i}:{kind}:pdf0'
  if sid not in sources:continue
  binary=raw/(f.stem+'.pdf')
  if not binary.exists() or hashlib.sha256(binary.read_bytes()).hexdigest()!=sources[sid]['sha256']:continue
  for pg,page in enumerate(f.read_text().split('\f'),1):
   t=norm(page)
   if not ('ホテル料金一覧' in t and re.search(r'一時預かり|一時お預かり|時間預かり|日帰り|当日預かり|1時預かり',t)):continue
   # Existing price table is genuine; shared emergency clause applies to
   # "お預かり中" without an overnight-only restriction. Staff headcount and
   # continuous monitoring are expressly not established.
   if all(x in t for x in ('お預かり中に、万が一健康を害した場合','緊急連絡先にご連絡し、獣医にて治療','お預かり中の治療は、お客様負担')):
    choices[i]=(sid,pg,t)
    add(i,svc,sid,{'worker':'一時預かり料金を併記する個店預かり規約では体調急変時に緊急連絡先へ連絡し、獣医の指示で治療（費用は飼い主負担）。短時間中の実スタッフ人数・常駐は未確認。'},PDF,pg)
    # Same clause in lodging is also applicable to that service.
    if (i,'pet_hotel') in m:
     add(i,'pet_hotel',sid,{'worker':'個店ホテル規約は体調急変時に緊急連絡先へ連絡し獣医の指示で治療、連絡不通時も獣医判断（費用は飼い主負担）。夜間常駐・監視は未確認。'},PDF,pg)
   break
 # Specific new rates and conditions at Niihama, whose fixed service
 # population does not include grooming (even though a booking link exists).
 i='kohnan:327';check('niihama_booking','0897-66-7090','愛媛県新居浜市東田');linked('niihama_booking','1741587851.pdf')
 sid='booking:kohnan:327:trimming:pdf0';f=texts/'kohnan-327-trimming-0.txt';t=f.read_text().split('\f')[1]
 assert '大型犬' in t and '取扱なし' in t and '中型犬' in t and '5,500円' in t and '880円' in t and 'ワクチン・狂犬病未接種の場合はお断り' in t
 extra=lambda unit:[(l,unit,y,'店舗公式PDFの税込価格例。短時間上限・繁忙期・受付可否は未確認。') for l,y in [('中型犬',5500 if unit=='1泊' else 880),('猫',5500 if unit=='1泊' else 880)]]
 add(i,'pet_temporary_care',sid,{'prohibited':'個店料金表の1時間預かり欄は大型犬取扱なし。共通預かり規則ではワクチン・狂犬病未接種不可、仔犬仔猫は最終接種後2週間経過必要。','bring_items':'宿泊と1時間預かりを併記する個店規約ではワクチン・狂犬病接種証明、身分証の持参。'},PDF,2)
 add(i,'pet_temporary_care',sid,{'fee_scope':'小型犬1時間550円、中型犬・猫880円（税込）、大型犬取扱なし。延長・最長利用時間未確認。'},PDF,2,True,extra('1時間'))
 add(i,'pet_hotel',sid,{'fee_scope':'個店税込1泊小型犬4,400円、中型犬・猫5,500円、大型犬取扱なし。繁忙期・追加費用・空きは未確認。'},PDF,2,False,extra('1泊'))
 # Narrowly stated day-care conditions in branch documents, separate from
 # any general overnight-only items.
 def existing_pdf(n,kind,anchors,fields,svc='pet_temporary_care',also=False):
  i='kohnan:'+str(n);sid=f'booking:{i}:{kind}:pdf0';f=texts/f'kohnan-{n}-{kind}-0.txt';b=raw/(f.stem+'.pdf')
  assert hashlib.sha256(b.read_bytes()).hexdigest()==sources[sid]['sha256']
  hits=[pg for pg,t in enumerate(f.read_text().split('\f'),1) if all(norm(a) in norm(t) for a in anchors)]
  assert len(hits)==1,(n,anchors,hits)
  add(i,svc,sid,fields,PDF,hits[0],also)
 existing_pdf(383,'hotel',['当日預かり営業時間内','お預かりできるワンちゃんネコちゃんは1歳～8歳','1年以内のワクチン証明書'],{'prohibited':'当日預かり欄を併記する個店規約で犬猫の年齢1〜8歳、1年以内のワクチン証明を指定。その他の健康条件は未確認。','bring_items':'当日預かりを併記する個店規約は1年以内のワクチン証明書を持参。','service_hours':'個店料金表の当日預かりは営業時間内と明記。最終受付・個別時刻は未確認。'})
 existing_pdf(219,'hotel',['一時預かり（１時間以内）','お客様の緊急連絡先は、必ず３か所以上'],{'procedure':'一時預かり料金と宿泊料金を掲載する規約に緊急連絡先3か所以上の申告あり。短時間にも一律適用かは要確認。'},also=True)
 existing_pdf(207,'hotel',['時間預かり（1時間）','混合ワクチン未接種、噛み癖がある、老犬','1週間以上前'],{'prohibited':'時間預かりを併記する個店規約で混合ワクチン未接種・噛み癖・老犬・病犬（皮膚病を含む）は不可。猫は預かり取扱なし。','reservation':'時間預かりを併記する個店規約は年末年始・GW・お盆に1週間以上前の予約を推奨。初回は安全のため事前状況確認。'})
 existing_pdf(239,'hotel',['時間預かり','ゲージ飼いされていること前提','猫は、事前に爪切り'],{'prohibited':'時間預かり併記の個店規約ではケージ飼いに慣れていることが前提。シニア犬は注意事項確認・署名の場合。猫は事前爪切り、未実施なら有料で店が対応。'})
 existing_pdf(127,'hotel',['一時預かり（2時間）','停電及び災害時などこちらの判断で移動'],{'worker':'一時預かりも併記する個店規約に、停電・災害等は店舗判断で移動する場合あり。担当・移動先は未確認。'})
 # Time-limited new official notice for PETLAND inside DCM. Thick-east is
 # not included in the image. A store desk schedule is not a service slot.
 check('petland_holiday','2026.12.10','【2026-2027 】年末年始の営業日のお知らせ')
 linked('petland_holiday','IMG_9856.png') if any('IMG_9856.png' in a.get('href','') for a in html.parse(str(base/'petland_holiday.html')).xpath('//a[@href]')) else None
 assert any('IMG_9856.png' in x.get('src','') for x in html.parse(str(base/'petland_holiday.html')).xpath('//img[@src]'))
 hd=src('petland_holiday_img','png','direct_official_dated_schedule_image_visually_reviewed')
 src('petland_holiday')
 for i in ('dcm:03_3002','dcm:03_3004','dcm:03_3006','dcm:03_3009','dcm:03_3011'):
  for svc in ('pet_hotel','pet_grooming','pet_temporary_care'):
   if (i,svc) in m:
    add(i,svc,hd,{'service_hours':'提供者2026/12/10の年末年始営業日表に当該DCM内店舗を明記。12/31・2027/1/2・1/3は10:00〜18:00、1/1休業、1/4は10:00〜19:00。ペット売場の営業予定であり美容受付・宿泊中の世話・チェックイン/アウトや空きとは別。'},DATED,also=True)
 d['pet_care_appointment_review']={'new_fields':dict(counts),'new_keys':sorted(done),'known_field_updates':len(precise),'shared_emergency_store_ids':sorted(choices),'unmapped':['ニューサンドッグ南流山は既取得FAQと店舗案内以外の新規条件なし、住所旧表記・電話一致。','松戸五香公式ホテル予約絞込に当該店なし、一般サービス掲載のみ。','ココロ西尾独立案内の最終日付2020年、現行ホテル条件なし。','コーワペッツ足立扇・蟹江は既取得の店舗情報を照合。','旧松戸ペットプラザ独立サイト404。','ペットランド年末年始画像に厚別東掲載なし。']}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print(dict(counts),len(done),'known precision',len(precise),'price additions',sum(len(r['price_examples']) for r in d['records'] if r.get('status')==STATUS))
if __name__=='__main__':main(Path(sys.argv[1]))

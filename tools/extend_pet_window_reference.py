"""Provider-linked pet booking and dated remodel guidance; independently labelled third-party references."""
import collections,hashlib,json,re,sys
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='pwr:';STATUS='pet_window_reference_20261226'
LIMIT='provider_policy_for_verified_store';COMMON='chain_policy_for_listed_service';EXACT='store_specific_provider_reviewed';DATED='dated_local_service_directory_reference'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('pet_window_reference_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};sources={s['id']:s for s in d['sources']};added=set();precision=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*ts):assert all(t in txt(k) for t in ts),(k,ts)
 def src(k,ext='html',retrieval='direct_official_public_page_reviewed'):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.'+ext)).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval);sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,svc,sid,values,scope=LIMIT,page=None):
  assert (i,svc) in m
  fs=[]
  for k,v in values.items():
   key=(i,svc,k);missing=k in m[i,svc]['unknown_fields'] or key in prior
   fs.append(dict(field=k,value=v,scope=scope,source_id=sid,source_page=page))
   if missing:added.add(key)
   else:precision.add(key)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 REF='third_party_store_reference_not_official';HIST='dated_store_official_reference'
 routes={}
 for n,name,phone,addr in [(205,'江東深川','03-3643-1202','深川1-6-2'),(248,'吉川栄町','048-983-5088','栄町797-1'),(253,'港北インター','045-476-1015','折本町191'),(803,'京葉船橋インター','047-402-4411','海神町三丁目124番地3')]:
  h='h'+str(n);b='hb'+str(n);l='lp'+str(n)
  check(h,name+'店',phone);check(b,name+'店',phone,addr)
  check(l,name+'店',addr,'情報提供元　EPARKペットライフ')
  hs=src(h);bs=src(b);ls=src(l,retrieval='direct_external_booking_partner_store_profile_reviewed')
  tr=b+'_trim';check(tr,phone,'当日のご予約は店舗に直接お問い合わせください')
  ts=src(tr);r=dict(host_source_id=hs,provider_source_id=bs,external_source_id=ls,trimming_source_id=ts,phone=phone)
  if n!=803:
   ht=b+'_hotel';check(ht,phone)
   r['hotel_source_id']=src(ht)
  routes['kohnan:'+str(n)]=r
 i='kohnan:205';r=routes[i]
 check('hb205_hotel','お泊りのお荷物を忘れた場合はその場でご購入して頂きます。','最長のお預かり期間は７泊まで','ネット予約サービスが開始されていないか、一時的に中断')
 add(i,'pet_hotel',r['hotel_source_id'],{'purchase_condition':'提供者の個店公式予約案内：宿泊持参物を忘れた場合は店で購入する案内。通常のホテル利用自体の購入必須・金額は明示なし。','prohibited':'提供者の個店宿泊予約案内は最長7泊と明示。8泊以上の通常受付不可、個別の例外相談は未確認。','quantities':'ホテル宿泊最長7泊。短時間預かり・予約の空きとは別。','reservation':'提供者公式のリンク先ホテル予約画面はネット受付が開始されていないか中断中と表示、店へ直接問い合わせ。カレンダー表示は予約成立ではない。'},EXACT)
 check('hb205_trim','打ってない場合はお断り','第二土曜日・22日','猫のトリミングの日はワンちゃんはお断り','猫のカットコースのご予約はお電話')
 add(i,'pet_grooming',r['trimming_source_id'],{'prohibited':'初回は1年以内の混合・狂犬病接種証明の記載、未接種は受付不可。第2土曜と22日（22日が休祝日は前後平日）は猫専用日で犬は不可。犬猫別の詳細なワクチン種・例外は個店確認。','reservation':'猫カットは電話予約。猫専用日は第2土曜・22日（22日が土日祝は前後平日）。犬の誤予約は日程変更。'},EXACT)
 check('lp205','ワンちゃん1頭につきスタッフが1人付き','二重リード','ホテル滞在中にシャンプーカットコース','事前に一時預かりやサロン利用')
 add(i,'pet_hotel',r['external_source_id'],{'worker':'店舗所在地一致のEPARK提供・外部店舗紹介には散歩時は犬1頭ごとにスタッフ1人が付き二重リードと案内。ホテル全体の人員・夜間配置は未確認。','combination':'所在地一致のEPARK提供外部店舗紹介は宿泊中美容、宿泊前の一時預かり・サロンでの慣らしを案内。公式現行の併用枠・割引率・短時間受付は要確認。','equipment':'外部紹介は大小9室、猫用2段ケージ1室を掲載。現行の部屋数や空きは未確定。'},REF)
 i='kohnan:248';r=routes[i]
 check('hb248_hotel','１歳' if '１歳' in txt('hb248_hotel') else '1歳～8歳','夜間は無人になります。','10日前までのお支払い')
 add(i,'pet_hotel',r['hotel_source_id'],{'worker':'個店提供者の宿泊予約案内は夜間無人と明記。夜間の常駐を想定せず、緊急時の連絡手順・夜間見守り機器は別確認。','fee_scope':'5・8・12・1月の繁忙期は部屋確定のため10日前までに支払う旨、通常は預け時精算と記載。取消時の返金条件は個店規定。'},EXACT)
 check('lp248','1人のスタッフが複数のワンちゃんを一度にお連れすることはありません','ホテル滞在中に施術')
 add(i,'pet_hotel',r['external_source_id'],{'worker':'EPARK提供の個店外部紹介では散歩時の複数犬同時引率はしないと案内。公式夜間無人の条件を変更しない。','combination':'EPARK提供の所在地一致の個店紹介は宿泊中のトリミング併用を案内。現行の同時受付枠・割引有無・料金は要確認。','equipment':'EPARK提供の外部紹介では大小15室。現行のケージ数や空きは未確認。'},REF)
 i='kohnan:253';r=routes[i]
 check('hb253_hotel','中型犬、大型犬','猫ちゃんに関しましては負担を考慮し最長3泊4日','12月20日～1月5日')
 add(i,'pet_hotel',r['hotel_source_id'],{'eligible_user':'提供者の個店公式予約画面は中大型犬不可、小型犬10歳以上不可。猫は最大3泊4日。小動物は個別に確認。','fee_scope':'提供者の個店公式予約画面で8/12〜8/16、12/20〜1/5の繁忙期割増を案内、金額は電話確認。'},EXACT)
 check('lp253','スタッフがあそんであげたり','提携している近隣の動物病院')
 add(i,'pet_hotel',r['external_source_id'],{'worker':'EPARK提供の個店外部紹介は性格に応じたスタッフの世話と体調悪化時の近隣提携動物病院への搬送を説明。夜間常駐・実人員・医療費・搬送確約は未確認。'},REF)
 # LP264's older small-dog-only note conflicts with current official provider middle-size eligibility; never copy the restriction.
 check('h264','あすと長町店','022-395-5949');check('friend264','小型犬８歳以下、中型犬7歳以下')
 check('lp264h','あすと長町','各10分～15分程度','普段から使用しているリードやハーネスをご持参','情報提供元　EPARKペットライフ')
 check('lp264g','小型犬のみの受け入れ')
 f=src('friend264');l=src('lp264h',retrieval='direct_external_booking_partner_store_profile_reviewed');lg=src('lp264g',retrieval='direct_external_booking_partner_store_profile_reviewed');hh=src('h264')
 i='kohnan:264'
 add(i,'pet_hotel',l,{'carry_in':'個店住所一致のEPARK提供外部ホテル紹介では散歩希望の場合に普段のリード・ハーネス持参を依頼。店舗用と二重に使用するとの説明。一般の荷物持込・一時預かり・現行条件は個店要確認。','quantities':'個店住所一致のEPARK提供紹介では散歩は通常朝夕各10～15分程度、天候・希望に応じ相談。現行の散歩時間や部屋数は未確定。','worker':'外部個店紹介は夕食前後の個別の遊び時間、食事・排せつ状況の預かり日記を案内。実人員・夜間常駐は未確認。'},REF)
 routes[i]=dict(host_source_id=hh,provider_source_id=f,external_source_id=l,external_conflict_source_id=lg,phone='022-746-8981',conflict='外部美容紹介はホテル小型犬のみ、提供者現行の個店公式は小型犬8歳以下・中型犬7歳以下。後者を優先し、個店確認。')
 # current vendor-authored shop profile, not a general review or a booking made.
 check('natori','ディスワン名取店','022-383-3929','個別の問い合わせについてはこちらのサイトからのお問い合わせは受け付けておりません。')
 check('host_natori','ディスワン名取店','022-383-3929')
 n=src('natori',retrieval='direct_store_authored_marketplace_profile_reviewed');nh=src('host_natori')
 add('dcm:03_3101','pet_hotel',n,{'procedure':'店名・住所・電話一致の店舗投稿プロフィールは、個別問い合わせは掲載サイトのチャット等でなく店へ電話するよう案内。宿泊予約枠・予約必須・当日可否は未確認。'},REF)
 add('dcm:03_3101','pet_grooming',n,{'procedure':'店舗投稿プロフィールで個別問い合わせは店の電話へ案内。2021年の施術時写真キャンペーンは過去例で現在の特典ではない。'},REF)
 # Dated official flyer image reviewed directly on pages 1–2; no historic amount presented as current.
 check('host_k305','洲本インター店','上内膳417番地1','合鍵作成')
 sh=src('host_k305');ss=src('sumoto','pdf','direct_dated_official_pdf_visual_review')
 add('kohnan:305','key_making',ss,{'prohibited':'2016年12月23日開店の個店公式チラシp2は作成できない鍵もあると説明。2026年の対応鍵種・当日・現行価格は未確定。','fee_scope':'2016年の個店開店チラシp2の当時の参考表示は400円〜。現行価格や税区分、鍵種ごとの料金には転用しない。'},HIST,2)
 check('april2021','港南台バーズ店オープンのお知らせ','貸出用工具もご用意しています。')
 check('may2021','ミッテン府中店オープンのお知らせ','貸出用工具もご用意しています。')
 for i,k,hn in [('kohnan:347','april2021','h347'),('kohnan:348','may2021','h348')]:
  s=src(k,'pdf');h=src(hn)
  add(i,'self_workshop',s,{'equipment':'2021年開店の公式案内p2でD.I.Yラボ内貸出工具を案内。自宅向け有料工具レンタルとは別で、現在の型式・数量・使用条件は未確定。'},HIST,2)
 # Independently dated national policy note; never a store condition.
 check('win27','同予算の成立が前提です','令和８年12月25日','令和９年４月１日以降に工事が完了するものを対象とする予定')
 check('win26','2027年1月31日','受付終了までに交付申請を提出された事業者の方へ','上限額（100％）に達するまで')
 check('winapp','消費者等は、自ら申請できません。','施工業者等')
 check('winstatus','予算上限（100％）に達し次第、交付申請の受付を終了します。')
 w=[src(k) for k in ('win27','win26','winapp','winstatus')]
 d['pet_window_reference_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),pet_routes=routes,natori_sources=[n,nh],sumoto_sources=[ss,sh],window=dict(source_ids=w,checked='2026-12-26',note='窓リノベ2027は2026年12月25日公表の予算案に基づく予定。予算成立が前提で申請開始前。断熱窓を含むリフォーム全体の着手が2026年12月25日以降、完了が2027年4月1日以降の両方。たとえば1月着工・3月完了は時期条件を満たさず、1月着工・4月完了は時期条件のみを満たす予定（補助の確約ではない）。窓リノベ2026は予算上限到達又は遅くとも12月31日で新規申請終了、2027年1月31日は提出済みの不備訂正の最終日。消費者による直接申請でなく登録施工事業者等が対象工事の完了後申請する制度。店舗の登録有無、対象製品、契約・施工条件、給付決定は別確認。給湯器・別制度への日付転用不可。'))
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(added),'supplement',len(precision-added),'breakdown',collections.Counter(s for _,s,_ in added))
if __name__=='__main__':main(Path(sys.argv[1]))

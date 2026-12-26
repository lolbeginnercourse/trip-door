"""Separate Rakuten direct-delivery tire route, photo booth and HELLO CYCLING evidence."""
import collections,hashlib,json,re,sys
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
P='tdpc:';STATUS='tire_delivery_photo_cycle_20261226'
EXACT='store_specific_provider_reviewed';LIMIT='provider_policy_for_verified_store'
REF='third_party_store_reference_not_official';DATED='dated_store_official_reference'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('tire_delivery_photo_cycle_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 sources={s['id']:s for s in d['sources']};added=set();precision=set();counts=collections.Counter()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*ts):assert all(t in txt(k) for t in ts),(k,ts)
 def src(k,retrieval='direct_official_public_page_reviewed'):
  sid=P+k;md=json.loads((base/(k+'.json')).read_text())
  assert md['status']==200 and hashlib.sha256((base/(k+'.html')).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval);sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,svc,sid,values,scope=EXACT,also=False):
  fs=[]
  for k,v in values.items():
   key=(i,svc,k);missing=k in m[i,svc]['unknown_fields'] or key in prior
   if (missing and key not in added) or also:
    fs.append(dict(field=k,value=v,scope=scope,source_id=sid))
    if missing and key not in added:counts[scope]+=1;added.add(key)
    elif not missing:precision.add(key)
  if fs:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 # A platform operates a distinct sale + shipping + tire installation
 # transaction; named current stores match the existing JCA listing.
 check('jca_network','全ての店舗は業務委託で営業しています','DCM西岡店敷地内','ＤＣＭ21豊田店敷地内')
 jca=src('jca_network')
 check('rak_guide','対象のタイヤとチケットを同時購入','取付店舗と来店日時が書かれたメール','タイヤは店舗に直送されています')
 g=src('rak_guide')
 check('rak_bring','タイヤ＆ホイールセットの対応','タイヤのみの対応はしておりません','7日以上経過','自動でキャンセル')
 # The bring-in service guide is a general separate platform route. The
 # individual stores only link to its generic landing page; no enrollment confirmed.
 src('rak_bring')
 routes={}
 for i,k,host,location,addr,phone,hours,ratio,b in [
 ('dcm:03_3006','rak_nishioka','AUTO IN 西岡店','西岡一条8-8-1','西岡1条8丁目8番1号','080-4781-0192','10:00～17:00',50,440),
 ('dcm:02_4562','rak_shimonoseki','AUTO IN 下関店','下関市東大和町2-12-12','山口県下関市東大和町2-12-12','070-5367-8188','9:30～17:30',50,550),
 ('dcm:02_4063','rak_uwajima','AUTO IN 宇和島北店','宇和島市伊吹町1263','愛媛県宇和島市伊吹町1263','070-5451-5092','9:30～16:00',55,550),
 ('dcm:02_4028','rak_tamano','AUTO IN 玉野店','玉野市宇野1-16-1','岡山県玉野市宇野1-16-1','070-5029-8972','10:30～17:00',45,550),
 ]:
  check('jca_network',host,location,phone)
  check(k,addr,hours,'JCA',f'扁平率\xa0{ratio}まで','12～16インチ','17インチ','ゴムバルブ交換(1本) : '+str(b)+'円〜','タイヤ引き取り(1本) : '+str(b)+'円〜',
    '楽天市場のショップで購入したタイヤをご希望の取付店へ直送','手ぶらで来店','クルマでタイヤ取付店へ行くだけ','タイヤとタイヤ交換チケットを購入','12～16インチ\n2,630円\n10,520円','12～18インチ\n1,650円\n6,600円','作業内容：タイヤの脱着・組み換え・バランス調整')
  sid=src(k,'direct_transaction_platform_store_listing_reviewed')
  svc='auto_in_car_pit'
  add(i,svc,sid,{'delivery':'楽天Carの個店取付先ページは楽天市場の対象タイヤ＋交換チケット購入時の店舗直送経路を案内。通常の持込、任意ECからの直送・荷物預かり、即日利用は別。','bring_items':'楽天市場対象タイヤ・交換チケットの予約済直送経路ではタイヤの手持ち不要、対象車両で指定日時に来店。通常持込時の必要書類・部品は未確認。'})
  add(i,svc,g,{'procedure':'楽天専用経路は取付店舗を選び対象タイヤと交換チケットを同時注文、予約結果の来店日時メール受信後に車で来店。一般的なAUTO INへの直接持込・予約とは別。'},LIMIT,True)
  add(i,svc,sid,{'service_hours':f'楽天Car取付経路の個店登録受付は{hours}。AUTO IN通常作業受付・店の営業時間と異なる。空き、臨時休業、火曜祝日の扱いは要確認。',
   'fee_scope':f'楽天Car直送経路のタイヤのみ12〜16インチ4本10,520円（税込、脱着・組替え・バランス調整）、ゴムバルブと廃タイヤ引取は各1本{b}円〜別料金。タイヤ・送料・車種追加費用は別。ホイールセットの脱着のみ4本6,600円は作業範囲が異なる。',
   'quantities':f'楽天Car個店対応サイズ欄は扁平率{ratio}まで、12〜16/17インチ。一般料金表に18インチ以上も載るが、この個店での受付可否は未確認。直接持込の新品純正16インチ以下条件とは別。'},EXACT,True)
  old=d['pet_specialist_tire_review']['tire_comparison'][i]['bring_15']['four_yen']
  route_total=10520+8*b
  routes[i]=dict(source_id=sid,jca_source_id=jca,guide_source_id=g,registered_name=host,listed_address=addr,phone=phone,platform_hours=hours,aspect_ratio_max=ratio,listed_sizes=['12〜16','17'],ticket_four_yen=10520,valve_each_from_yen=b,disposal_each_from_yen=b,minimum_example_four_yen=route_total,direct_bring_four_yen=old,minimum_example_difference_yen=route_total-old,wheel_set_four_yen=6600,scope='楽天市場の対象タイヤ直送・交換予約経路。タイヤ本体・送料・車種追加費用・現車条件は別。バルブ・廃タイヤ各4本を掲載下限で仮算定、総額や予約成立保証なし。')
 # DCM's 3 named DNP machines have been independently verified in prior
 # official location records. New consumer guidance gives useful scope-limited
 # numbers, not machine-specific tariffs or store purchase conditions.
 check('dnp_cost','通常900円〜2,000円（税込）で撮影できます')
 check('dnp_exam','予約不要・数分で撮影完了','約900〜2,000円ほどで撮影可能')
 check('dnp_faq','撮影料金は設置場所により異なります','5,000円札や10,000円札はご使用いただけません')
 dnp=[]
 for i in ('dcm:01_0281','dcm:01_0305','dcm:01_0308'):
  svc='certificate_photo';assert any('DNP' in f['value'] and '住所一致' in f['value'] for f in m[i,svc]['fields']['provider'])
  add(i,svc,src('dnp_cost'),{'fee':'DNP提供者の一般的な参考価格は税込900〜2,000円（美肌補正・紙プリントの有無等で変動）。当該機の料金は未公表、設置先・メニュー表示で確認。'},LIMIT)
  add(i,svc,src('dnp_exam'),{'reservation':'DNP公式Ki-Re-i案内は通常撮影に事前予約不要・数分で撮影。個店機の稼働・待ち時間は別確認。スマホ画像のプリント予約とは別。','eligible_user':'DNP公式案内に受験・出願用証明写真の用途を掲載し、初めての利用者も操作できるガイド付き。年齢・車いす等の具体条件と提出先の規格は別確認。'},LIMIT)
  dnp.append(i)
 # 3 ME devices had exact site identification but lacked procedure/physical
 # payment guidance. Use manufacturer's standard-model specification only
 # as a reference, because these location records do not disclose model.
 check('me_service','対応硬貨・紙幣','10円、50円、100円、500円、1,000円','キャッシュレス決済のみ（現金決済非対応）')
 check('me_license','お仕事帰りやお出かけの際に気軽に立ち寄って','証明写真を撮影することが可能')
 for i in ('dcm:02_4453','dcm:02_4562','dcm:03_3009'):
  svc='certificate_photo';assert any('ME Group Japan' in f['value'] for f in m[i,svc]['fields']['provider'])
  src('me_service')  # ND71 and EVO differ; actual model unknown, no payment mapping.
  add(i,svc,src('me_license'),{'same_day':'提供者の通常証明写真機案内は外出時に立ち寄って撮影できると説明。個店の稼働・受付時間・当日利用成立は確認できない。'},LIMIT)
 # Independent local directory only confirms a booth-type listing. It
 # does not identify the vendor or confirm current operating state.
 check('tiki_okayama','DCMダイキ岡山店','ホームセンター 証明写真機設置場所','岡山市南区藤田560-236','086-296-0303')
 i='dcm:02_4507'
 assert '藤田' in p['stores'][i]['address']
 host=Path('/tmp/gap30/host_dcm_02_4507.txt').read_text()
 assert '086-296-0303' in host and '藤田560-236' in host
 add(i,'certificate_photo',src('tiki_okayama','external_local_directory_public_page_reviewed'),{'equipment':'店舗の現行証明写真表示と、地域情報サイトTikiナビの旧屋号・所在地一致の証明写真機設置場所案内を照合。外部情報の掲載更新日不明、機種・提供事業者・現在稼働は未確認。'},REF)
 # The operator's interview contains explicit public-neighborhood use and
 # separation of private bicycle parking from shared fleet stations.
 check('hello_interview','店舗周辺住民皆様の利便性向上','お客さまが所有する自転車の駐輪場とは別の場所')
 check('hello_cenex','お客様のみならず周辺住民の皆様にとっての利便性向上')
 check('hello_omi','現在ステーションはありません')
 check('hello_shiga','滋賀県に現在ステーションはありません')
 hs=src('hello_interview','direct_provider_published_partner_interview_reviewed')
 src('hello_cenex');src('hello_omi');src('hello_shiga')
 hello=[]
 for (i,svc),r in m.items():
  if svc!='bike_share' or not any('HELLO CYCLINGの公式設置店一覧' in f['value'] for f in r['fields']['provider']):continue
  hello.append(i)
  add(i,svc,hs,{'purchase_condition':'HELLO CYCLING運営者公式のコーナン担当者インタビューは来店客だけでなく周辺住民の利便性のために設置したと説明。利用者は提供者の会員登録・利用料で借りる別経路。個店の購入証明や施設入場制限までは未確認。','carry_in':'同インタビューは個人所有自転車の駐輪場とシェアサイクルの専用ステーションを分ける方針。自分の自転車の通常駐輪・場所・台数上限は各店確認。個人所有車両の貸出・返却サービスではない。'},LIMIT)
 assert len(hello)==14
 d['tire_delivery_routes']={'stores':routes,'scope':'楽天Carの公開掲載・現行JCA所在地を照合した4店の別経路。店頭購入・直接持込と混同しない。タイヤのみの同じ15インチ作業範囲・バルブと廃タイヤ処分各4本を比較する場合のみの参考額。実際の対象タイヤ、配送費、車種、扁平率制限、作業受付は要確認。','generic_bring_scope':'楽天Carの持ち込み交換一般ガイドはホイール付セット限定・仮予約後取付店承認、7日無回答なら自動取消。4個店が持込経路に対応するとの掲載は確認されず、個店条件へ転用しない。','generic_bring_source_id':P+'rak_bring'}
 d['tire_delivery_photo_cycle_review']={'added_by_scope':dict(counts),'new_keys':sorted(added),'known_field_updates':len(precision),'dnp_store_ids':dnp,'hello_store_ids':hello,'excluded':['豊田・南生駒の楽天Car取付先個店ページ未発見。南生駒運営者未確定。','愛媛油旧事業者サイトは前回403、再取得しない。新規公的個店なし。','HELLO CYCLING近江八幡市・滋賀県の現在のステーション一覧はなし。近江八幡店の他社の運営・実稼働は未確定。','玉野・宇和島北・なんばの証明写真機の確定提供者なし。岡山は地域情報サイトの機器案内のみ。','MEの11/17 i-keep記事は対応機に限定、既知のデータ保存情報。別機種へ適用しない。','新たな選定店の自治体買い物支援資料なし、宇治・十和田は対象集合外。']}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print(dict(counts),len(added),len(precision))
if __name__=='__main__':main(Path(sys.argv[1]))

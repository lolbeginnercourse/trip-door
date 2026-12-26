"""Model-specific farm equipment aftercare, June 2026 municipal paper rules, and direct salon conditions."""
import collections,hashlib,json,re,sys
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='fmr:';STATUS='farm_model_recycling_20261226'
LIMIT='provider_policy_for_verified_store';COMMON='chain_policy_for_listed_service';EXACT='store_specific_provider_reviewed';DATED='dated_local_service_directory_reference'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('farm_model_recycling_review',{}).get('new_keys',[])}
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
 i='kohnan:831';check('k831','土田町1359番地1','0748-32-5711','ファーマーズカウンター','エンジン刈払機の修理・農業機械のレンタルを承ります。')
 check('service','ファーマーズカウンター\n有料\nエンジン刈払機の修理・農業機械のレンタルを承ります。')
 service=src('service');host=src('k831')
 for svc,label in [('farm_engine_repair','エンジン刈払機の修理'),('farm_machine_rental','農業機械のレンタル')]:
  add(i,svc,service,{'fee':'公式店舗サービスのファーマーズカウンターは有料と明示。'+label+'の対象機種・個別料金・見積は未公表。','fee_scope':'有料表示はファーマーズカウンターの'+label+'を含むサービス案内。実際の工賃・部品代・保険・配送費・貸出期間別料金は個店確認。'},COMMON)
 # Item-specific official stock selection confirms purchase route only. Never infer rental lineup or independent repair eligibility.
 items={}
 for k,sku,model,price,ship,n in [('maru_bc','4941735104624','BC260T',22880,4000,4),('maru_bk1','4941735140554','BK2360S',21780,7700,3),('maru_bk2','4941735140561','BK2360SL',28380,3300,3),('maru_bk3','4941735140578','BK2630RS',30580,7700,3)]:
  check(k,sku,str(ship)+'円（税込）','店舗受取対象商品')
  s=src(k);sk='farm_stock_'+sku;sr=src(sk,'raw','direct_official_public_product_store_selection_json')
  x=json.loads((base/(sk+'.decoded.json')).read_text());z=x['zaikoJoho'];assert x['result'] and z['tenpoCd']=='0831' and z['janCd']==sku and z['isCartOk'] and int(z['zkomiTentoBaikaTnk'])==price and int(z['sumSoteiZaikoSu'])==n
  items[sku]=dict(model=model,store_id=i,source_id=s,selection_source_id=sr,displayed_price_yen=price,delivery_surcharge_yen=ship,displayed_stock=n,stock_update=z['zaikoUriKoshinYmd']+' '+z['zaikoUriKoshinJikokuHms'],selectable=True)
 check('manual_bc','BC200T, BC260T','保証書はお客様が保証期間中に保証修理を受けるときに、ご提示いただくものです。','このときの整備は有料となります。','製造打ち切り後８年','販売店名')
 check('manual_bk','BK2360S','BK2360SL','BK2630RS','メーカーの保証対象外','製造打ち切り後 8 年','修理依頼、補修用部品・オプションのご注文は、','ご購入の販売店または取扱店へ依頼してください。')
 bc=src('manual_bc','pdf');bk=src('manual_bk','pdf')
 for sid,models,pg in ((bc,'BC260T',35),(bk,'BK2360S・BK2360SL・BK2630RS',63)):
  add(i,'farm_engine_repair',sid,{'purchase_condition':f'当店で公式商品別受取選択を照合した丸山製作所{models}のメーカー説明書：製品不具合は購入販売店へ相談。一般の他店購入品・他社機種の店頭修理は未確認。','prohibited':f'丸山製作所{models}説明書では改造・目的外使用・誤使用はメーカー保証対象外。店頭有償修理の可否とは別。','bring_items':f'丸山製作所{models}の保証修理は保証書を提示。修理相談時に型式、製造番号、不具合内容を準備。通常の農機全般の受付条件ではない。','quantities':f'丸山製作所{models}の年1回の点検整備は有料。補修部品供給は製造打切り後8年が原則、特殊部品や年限後は納期・価格相談。実際の修理納期は未確認。','fee_scope':f'{models}のメーカー説明書の年1回点検整備は有料。保証対象修理とは別で、個店の工賃・部品代・診断料は未公表。'},LIMIT,pg)
  add(i,'farm_engine_repair',sid,{'bring_items':f'丸山製作所{models}メーカー相談時は製品型式・製造番号・購入年月日・販売店名を準備。通常店舗修理の必須書類とは別。'},LIMIT,pg+1)
  add(i,'farm_engine_repair',sid,{'procedure':f'丸山製作所{models}購入者向けの説明書は販売店またはメーカーサポート窓口へ相談。個店の即日作業、他店購入機の修理、貸出機への適用は未確定。'},LIMIT,pg+1)
 check('maru_home','カスタマーサポートセンターは2026年12月29日15時から翌年1月5日まで、年末年始休業')
 support=src('maru_home')
 # City latest register explicitly limits opening times; older general recycler notice must not be treated as 24-hour store access.
 check('toyohashi','民間古紙回収拠点一覧','（令和８年６月現在）','お買い物のついでに、ご利用ください。')
 check('toyohashi_list','DCM21豊橋汐田橋店','豊橋市牟呂町字扇田21-3','店舗開店時間内※店舗休業日は除く')
 row=next(x for x in txt('toyohashi_list').splitlines() if 'DCM21豊橋汐田橋店' in x);assert row.count('○')==3 and row.count('〇')==1
 t=src('toyohashi');tl=src('toyohashi_list','pdf')
 add('dcm:01_0251','paper_recycling',tl,{'service_hours':'豊橋市の2026年6月現在の民間古紙回収拠点一覧：豊橋汐田橋店（牟呂町字扇田21-3）受入は店舗開店時間内、店舗休業日除く。一般の大東紙業案内を24時間と取り違えない。','carry_in':'同市2026年6月の個店行では新聞・チラシ、段ボール、雑誌、雑がみの4列が受入○。牛乳パック・臨時休止・業務用大量排出などは個店要確認。'},DATED,1)
 add('dcm:01_0251','paper_recycling',t,{'combination':'豊橋市公式の民間古紙業者回収拠点説明は買物のついでの持込を案内。同市2026年6月一覧で豊橋汐田橋店を個別照合。店頭購入必須や同時回収の約束ではない。'},DATED)
 # Exact current provider page: separate service conditions not implied from paid/registration alone.
 check('inagi','稲城市押立１７７７－１','1年以内に必要な予防接種済みのわんちゃんに限ります。','サポート（２人で担当）','爪切り、耳掃除、足裏、足回り、肛門腺しぼり','一時預かり（1時間）','ペットホテル料金')
 ag=src('inagi')
 add('dcm:12_0487','pet_grooming',ag,{'eligible_user':'個店公式の美容条件は1年以内の混合・狂犬病予防接種済みの犬。幼犬・高齢犬・持病・体調不良は事前相談。猫美容の可否・当日空きは未確認。','worker':'個店公式のサポートが必要な場合は2人で担当し、追加料金が生じることがある。通常の全件2名体制や資格・在店人数は未確認。','combination':'個店公式シャンプーコースは爪切り・耳掃除・足裏・足周り・肛門腺しぼり込み。薬用シャンプー・トリートメントは追加料金。宿泊や別サービス同時予約は未確認。'},EXACT)
 add('dcm:12_0487','pet_temporary_care',ag,{'combination':'個店公式の同じ料金表にROOM S/M/Lの1時間預かりと1泊料金が別列で掲載。1時間枠と宿泊の単位を混同しない。延長・連続・同時トリミングの受付は未確認。'},'store_co_listing_not_combination_confirmed')
 # Independent manufacturer direct options, separate from all fixed store rows; no user key identifiers collected.
 check('miwa_calendar','2営業日以内に出荷','出荷が遅れる場合')
 check('goal','￥1,144（消費税込）','代金引換郵便','キャンセル・返品・交換はお受けできません')
 c=src('miwa_calendar');g=src('goal');mw=src('miwa')
 d['farm_model_recycling_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),farm_products=items,farm_source_ids=[host,service,bc,bk,support],farm_support='丸山製作所カスタマーサポートは2026/12/29 15時〜2027/1/5休業と最新の公式本社告知。通常の問い合わせ時間9〜17時（土日祝除く）。メーカーの窓口であり近江八幡店の受付時間と別。',farm_scope='2026/12/26 20時更新の公式商品別選択情報は購入候補に限定。販売価格・配送追加送料を修理料・レンタル料に転用しない。機種別の購入店への修理相談・保証書・点検整備・部品供給条件はメーカー説明書の範囲であり修理受付や貸出は未確認。',paper_source_ids=[t,tl],key_direct=dict(miwa_source_ids=[mw,c],goal_source_ids=[g],note='メーカー純正キーを希望する場合の独立した公式経路。本人が所有/管理を許可された鍵のみ対象とし、賃貸は管理者に相談。鍵番号や画像を第三者へ送らない。店頭の複製受付や料金とは別。MIWA Directは原則注文受付完了から2営業日以内の出荷（休業日・遅延あり）。GOAL直接注文は代金引換郵便、製品代別で送料手数料税込1,144円、受注生産の都合取消/返品交換不可。'))
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(added),'supplement',len(precision-added),'breakdown',collections.Counter(s for _,s,_ in added))
if __name__=='__main__':main(Path(sys.argv[1]))

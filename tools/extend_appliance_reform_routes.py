"""Scope-specific appliance delivery fees and official reform service reception lists."""
import collections,hashlib,json,re,sys,unicodedata
from pathlib import Path
from lxml import html
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='aprf:';STATUS='appliance_reform_routes_20261226';COMMON='chain_policy_for_listed_service';EXACT='store_specific_official_directory'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('appliance_reform_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};stores=p['stores'];sources={s['id']:s for s in d['sources']};added=set();precision=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def check(k,*ts):assert all(t in txt(k) for t in ts),(k,ts)
 def src(k):
  md=json.loads((base/(k+'.json')).read_text());sid=P+k
  assert md['status']==200 and hashlib.sha256((base/(k+'.html')).read_bytes()).hexdigest()==md['sha256']
  if sid not in sources:
   s=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval='direct_official_public_page_reviewed');sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,svc,sid,values,scope=COMMON,also=True):
  fs=[]
  for k,v in values.items():
   key=(i,svc,k);missing=k in m[i,svc]['unknown_fields'] or key in prior
   if missing or also:
    fs.append(dict(field=k,value=v,scope=scope,source_id=sid))
    if missing:added.add(key)
    else:precision.add(key)
  if fs:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
 check('appliance_0','４３インチ未満','４３インチ以上','6,600円','8,800円','＋5,500円','2,000円','不足する場合は予めお買い求めください','（45インチ以上）3階以上でエレベーターがない場合','税込2,200円','税込1,100円')
 check('appliance_1','170L未満','170L以上','6,600円','8,800円','回収の12時間前','夏場で一日、冬場で半日','3階以上でエレベーターがない場合')
 check('appliance_2','7.0㎏未満','7.0㎏以上','ドラム式','10,450円','給排水接続工賃','5,500円','搬入路の広さの確認','3階以上でエレベーターがない場合')
 check('appliance_3','5,500円','2,000円','アース端子が無い状態での設置は出来かねる場合')
 tv,fr,wa,mw=[src('appliance_'+str(i)) for i in range(4)]
 appliances=[
  dict(name='テレビ',bands=[['43インチ未満',6600],['43インチ以上',8800]],scope='DCM購入品の配送・設置・チャンネル設定。録画機器の設置追加5,500円・処分2,000円、テレビ旧品リサイクル別、45インチ以上のみ階上料金。',source_id=tv),
  dict(name='冷蔵庫',bands=[['170L未満',6600],['170L以上',8800]],scope='DCM購入品の指定場所設置。旧品回収時12時間前に電源を抜く。使用開始までの目安は夏1日・冬半日。階上料金・旧品処理別。',source_id=fr),
  dict(name='洗濯機',bands=[['7.0kg未満',6600],['7.0kg以上',8800],['ドラム式',10450]],scope='DCM購入品の配送・設置・給排水接続。現在使用中の機器の接続不備の再接続は別作業5,500円。階上料金・旧品処理別。搬入路確認。',source_id=wa),
  dict(name='電子レンジ',bands=[['電源・アース接続',5500]],scope='DCM購入品の指定場所設置、アース端子がないと設置不可の場合あり。既設品処分2,000円。',source_id=mw)]
 delivery=[]
 for (i,svc),r in m.items():
  if not (i.startswith('dcm:') and svc=='product_delivery'):continue
  assert any(x.get('source_id')=='inst:helper_appliance' for x in r['fields']['provider']),i
  delivery.append(i)
  add(i,svc,tv,{'fee':'住まいるヘルパーの購入テレビ配送設置工賃例：43インチ未満6,600円、43インチ以上8,800円（税込）、録画再生機器設置追加5,500円。一般商品配達料、商品代・追加条件は別。','quantities':'家電配送設置の工賃区分はテレビ43インチ未満/以上。45インチ以上かつエレベーターなし3階以上で階上料金。最大搬入サイズ・重量は未公表。','bring_items':'購入テレビの配送設置で場所変更により不足するケーブル等の部材を事前に購入して用意。一般配送の必要書類・持参品は未確認。','combination':'購入テレビ配送設置にはチャンネル設定を含む。録画機器設置は追加、既設録画機器処分は別料金、テレビの既設品引取は法定リサイクル費・収集運搬費別。通常配送と区別。','service_hours':'家電配送設置の公式相談窓口0120-178-053、9〜18時（1月1日・2日を除く）。個店の配送受付時間、作業時間は別確認。','fee_scope':'購入テレビ配送設置で45インチ以上かつエレベーターなし3階以上は3階税込2,200円、以降1階につき税込1,100円追加。Wi-Fi設定・部材・旧品処理別。'})
  add(i,svc,fr,{'fee':'購入冷蔵庫設置工賃例170L未満6,600円、170L以上8,800円（税込）。旧品リサイクル費・収集運搬費別、現場条件による。','quantities':'購入冷蔵庫170L未満/以上で工賃差。エレベーターなし3階以上は階上料金。使用開始目安は夏1日、冬半日。配送時刻・最大容量の保証なし。','procedure':'購入冷蔵庫設置で旧品の引取がある場合、回収12時間前に電源を抜く指定。家電リサイクル費と収集運搬費は別。','fee_scope':'購入冷蔵庫設置でエレベーターなし3階以上は3階税込2,200円、以降1階ごと税込1,100円追加。旧品回収・追加作業は別。'})
  add(i,svc,wa,{'fee':'購入洗濯機の配送設置・給排水接続は7.0kg未満6,600円、7.0kg以上8,800円、ドラム式10,450円（税込工賃）。現在使用中の機器の接続不備の再接続は別作業税込5,500円。','quantities':'購入洗濯機は7.0kg未満/以上とドラム式で工賃が異なる。搬入路幅を事前確認。最大積載量・配達個数は未確認。','equipment':'購入洗濯機の給排水接続を含む設置経路。搬入路幅の事前確認、エレベーターの有無は追加費用に関係。個店の配送車・運搬設備・実際の設備条件は未確認。','fee_scope':'購入洗濯機設置でエレベーターなし3階以上は3階税込2,200円、以降1階ごと税込1,100円追加。旧品リサイクル費・収集運搬費・現場追加費別。'})
  add(i,svc,mw,{'fee':'電子レンジ指定場所設置と電源・アース接続の工賃税込5,500円、既設品処分別税込2,000円。商品代・追加費用別。','equipment':'購入電子レンジ配送設置は電源・アース線接続を含み、アース端子なしでは設置不可の場合あり。設置先設備の条件であり、店の配送車・設備は未確認。'})
 assert len(delivery)==41
 # Newly inspected official specialty reception lists. Exact store name under the correct regional heading; no carryover to nonmatches.
 regions={kind:{f.stem:{norm(t) for t in html.parse(str(f)).xpath('//li/text()') if t.strip()} for f in sorted(base.glob(kind+'_region_*.html'))} for kind in ('clean','termite','drain')}
 allowed={'clean':[{'北海道'},{'岩手県','宮城県','青森県','秋田県','山形県','福島県'},{'茨城県','栃木県','群馬県','山梨県','長野県','新潟県','埼玉県'},{'埼玉県','千葉県','東京都','神奈川県'},{'愛知県','岐阜県','静岡県','三重県'},{'富山県','石川県','福井県','滋賀県','京都府','大阪府','兵庫県','奈良県','和歌山県'},{'岡山県','広島県','山口県','香川県','徳島県','愛媛県','高知県','福岡県','熊本県'}]}
 allowed['termite']=allowed['clean'];allowed['drain']=[allowed['clean'][j] for j in (1,2,3,4,5)]
 for k in ('reform_clean','termite2','drain'):check(k,'お問い合わせの回答には数日かかる場合がございます','受付可能店舗')
 clean,termite,drain=[src(k) for k in ('reform_clean','termite2','drain')]
 check('reform_clean','料金全額をお支払いいただきます','提供会社との直接契約')
 check('termite2','5,980','シロアリ予防の場合','調査・お見積りは無料')
 check('drain','9,900','専用のノズル（10m）','施工時間は約2時間程度','借家、賃貸物件については承ることが出来ません')
 paths={}
 for kind,rs in regions.items():
  assert len(rs)==len(allowed[kind])
  for k,names in rs.items():
   if kind=='termite':
    # Both official landing pages point to the same regional URL; use newest captured version.
    old=base/(k+'.json');new=base/(k.replace('termite_region','termite2_region')+'.json')
    assert json.loads(old.read_text())['url']==json.loads(new.read_text())['url']
    names={norm(t) for t in html.parse(str(new.with_suffix('.html'))).xpath('//li/text()') if t.strip()}
    k=k.replace('termite_region','termite2_region')
   idx=int(k.rsplit('_',1)[1])
   for (i,svc),r in m.items():
    if svc!='remodeling' or not i.startswith('dcm:'):continue
    s=stores[i];name=norm(s['official_name'])
    if name not in names:continue
    assert s['prefecture'] in allowed[kind][idx],(kind,i,s['prefecture'])
    sid=src(k);paths.setdefault(i,{})[kind]=sid
    label={'clean':'ハウスクリーニング','termite':'シロアリ予防・駆除','drain':'排水管クリーニング'}[kind]
    add(i,svc,sid,{'provider':f'{label}公式受付可能店舗の地域別一覧に当店の名称を照合（{s["prefecture"]}）。住所単位の訪問可否・施工担当は別確認。'},EXACT)
    source={'clean':clean,'termite':termite,'drain':drain}[kind]
    add(i,svc,source,{'same_day':f'{label}の公式見積問い合わせは回答まで数日を要する場合がある。即日施工や他工種の来店相談の可否を意味しない。'})
    if kind=='drain':
     add(i,svc,source,{'fee':'DCM排水管クリーニング標準工事税込9,900円。専用10mノズルで屋外汚水マスから洗浄。追加・現場条件は別。','quantities':'排水管クリーニングの作業時間は約2時間、専用ノズル10m。申込〜訪問までの日数は別。','eligible_user':'排水管クリーニングは集合住宅、店舗兼住宅、店舗、事務所、借家・賃貸物件は受付対象外。住宅構造等で作業不可の場合あり。','prohibited':'排水管クリーニングでは浄化槽・関連マス対象外、完全詰まりや水漏れ点検不可の場合は作業不可となることがある。'})
    elif kind=='clean':
     add(i,svc,source,{'procedure':'ハウスクリーニングの店頭契約経路はウェブ見積→対応可否・料金をメール回答→指定店舗で全額支払い→訪問日時調整。リンク先Web限定の提供会社との直接契約とは別。'})
    elif kind=='termite':
     add(i,svc,source,{'fee':'シロアリ予防の公式標準工事費は1坪（3.3㎡）税込5,980円〜、調査・見積無料。駆除や追加条件は別。'})
 # Distinct dated fair route, not a warranty of stock or individual installation.
 check('reform_fair','2027年1月18日（月）まで','RWX-406C','115,280','RWX-F403CSV','184,580','657,800','767,800','943,800')
 fair=src('reform_fair');fs=src('fair_stores');fdoc=html.parse(str(base/'fair_stores.html'));fairs={}
 for (i,svc),r in m.items():
  if svc!='remodeling' or not i.startswith('dcm:'):continue
  name=norm(stores[i]['official_name']);es=[a for a in fdoc.xpath('//a[contains(@href,"shufoo")]') if norm(a.text_content())==name]
  if len(es)==1:
   fairs[i]=dict(source_id=fs,flyer_url=es[0].get('href'))
 # Never infer a provider or price from absence.
 assert len(fairs)==33
 # Manufacturer exhibition listings are separate from actual loan stocks.
 check('rt_display','DCM西岡店2階','展示品:RT.2、RT.3','DCM石川店','DCM盛南店','展示品:RT.3')
 rt=src('rt_display');display={'dcm:03_3006':'RT.2・RT.3','dcm:03_3004':'RT.3','dcm:03_3108':'RT.3'}
 for i,v in display.items():
  if (i,'welfare_support_department') not in m:continue  # separate manufacturer display only; no service row expansion
  add(i,'welfare_support_department',rt,{'equipment':f'RTワークス公式常設展示一覧に、はぁ～とふるの森当店のロボットアシストウォーカー展示型番{v}を掲載。実際の展示・試用・貸与在庫・予約は店舗に確認。'},'store_specific_provider_reviewed')
 # A genuinely different scope for the two chains, no simple savings claim.
 check('k_pipe','54,780','屋内器具配管+枝管','屋外排水マス+本管')
 check('k_pipe_ec','￥54,780','１ヶ所追加につき5,500円','約2か月程度','宅配、店舗受取は承っておりません')
 kp=src('k_pipe');ke=src('k_pipe_ec')
 d['appliance_reform_review']=dict(new_keys=sorted(added),known_field_updates=len(precision-added),delivery_store_ids=delivery,appliance_prices=appliances,scope='住まいるヘルパー購入家電の配送設置に限るメーカー・個店一般配送料とは別のDCM共通工賃。個店受付・出張区域・商品代・追加作業は未確認。',stair_example={'floor_3_yen':2200,'each_extra_floor_yen':1100,'example_floor_4_yen':3300,'washer_drum_floor4_reference_yen':13750,'scope':'エレベーターなし4階のドラム式、標準工賃と階上料のみ。家電本体・処分・追加費用別。','source_ids':[tv,fr,wa]},reform_store_routes=paths,reform_source_ids={'clean':clean,'termite':termite,'drain':drain},fair={'store_ids':fairs,'through':'2027-01-18','source_ids':[fair,fs],'prices':[['LIXIL DCMキッチン・シンプル',657800],['LIXIL DCMキッチン・スタンダード',767800],['LIXIL DCMキッチン・ハイグレード',943800],['Rinnai RWX-406C',115280],['Rinnai RWX-F403CSV',184580]],'scope':'フェア対象店と誌面価格の照合。標準工事・既設処分込みの掲載例。施工可否、地域、追加費用・実際の見積は別。'},drain_comparison={'dcm_yen':9900,'dcm_source_id':drain,'kohnan_yen':54780,'kohnan_source_ids':[kp,ke],'scope':'DCMは屋外汚水マスから10mノズルで洗浄、集合住宅・賃貸等対象外。コーナンは屋内器具配管・枝管と屋外マス・本管のセット、配管6箇所以上は1箇所追加5,500円、台所のみカメラ確認。どちらも作業約2時間。作業範囲の相違があり金額差を同一作業の節約額としない。Kは店舗/工事地域・契約可否別確認。関東5〜8月土日祝希望時は約2か月の場合あり。'},welfare_display={'store_ids':display,'source_id':rt})
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');print(len(added),collections.Counter(x[1] for x in added),collections.Counter(x[2] for x in added),len(paths),{k:sum(k in v for v in paths.values()) for k in regions})
if __name__=='__main__':main(Path(sys.argv[1]))

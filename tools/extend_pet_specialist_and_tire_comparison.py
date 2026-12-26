"""Independent branch-provider evidence and a like-for-like tire purchase comparison."""
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
import json,re,hashlib,sys,unicodedata
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='pst:';STATUS='pet_specialist_tire_comparison_20261226'
EXACT='store_specific_provider_reviewed';LIMIT='provider_policy_for_verified_store'
def tire_break_even(store_quote,online_delivered_quote,store_fee,carry_fee,*,eligible):
    """Compare quoted new tire sets only for the screened like-for-like work."""
    if not eligible:return None
    return online_delivered_quote+carry_fee-store_quote-store_fee

def main(src,hosts):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']}
 snap={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 prev=read_purpose(ROOT);matrix={(r['store_id'],r['service_id']):r for r in prev['condition_matrix']}
 def txt(k,base=src):return (base/(k+'.txt')).read_text()
 norm=lambda x:re.sub(r'[\s‐ｰー−－-]','',unicodedata.normalize('NFKC',x))
 def source(k,base=src,ext='html',retrieval='direct_official_public_page_reviewed',title=None):
  sid=P+k;m=json.loads((base/(k+'.json')).read_text());raw=(base/(k+'.'+ext)).read_bytes()
  assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
  if sid not in sources:
   sources[sid]=dict(id=sid,url=m['url'],title=title or m['title'],sha256=m['sha256'],checked_jst=m['checked_jst'][:10],retrieval=retrieval);d['sources'].append(sources[sid])
  return sid
 def add(i,svc,sid,fields,prices=(),scope=EXACT):
  assert (i,svc) in matrix and sid in sources
  r=matrix[i,svc]
  selected={k:v for k,v in fields.items() if k in r['unknown_fields'] or any(x.get('source_id','').startswith(P) for x in r['fields'].get(k,[]))}
  pp=[dict(service_id=svc,label=label,unit=unit,yen=yen,lower_bound=lower,tax='税込',page=None,condition=condition,source_id=sid) for label,unit,yen,lower,condition in prices]
  if selected or pp:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in selected.items()],price_examples=pp,status=STATUS))
 def host(i,checks):
  k='host_'+i.replace(':','_');t=txt(k,hosts)
  assert all(norm(x) in norm(t) for x in checks),(i,checks)
  sid=source(k,hosts);assert sources[sid]['url']==snap[i]['source_url'];return sid
 def confirm(k,checks):assert all(norm(x) in norm(txt(k)) for x in checks),(k,checks)
 pet={}
 # Animal clinic route, independently matched using the specialized phone and address.
 i='dcm:01_0308';h=host(i,['0565-36-1767','本間獣医科医院 エキスポ豊田医院','愛知県豊田市上挙母3丁目67','トリミング、ペットホテル、動物病院'])
 a=source('dcc_toyota');b=source('dcc_rules')
 confirm('dcc_toyota',['0565-36-1767','愛知県豊田市上挙母3丁目67','旧：本間獣医科医院','トリミング','ホテル','犬・猫','動本第1162号'])
 confirm('dcc_rules',['トリミングは予約制','カルテ登録が必要','別途、診察料金','ペットホテルは予約制','かかりつけとして来院されている方','当院処方のノミ・マダニ予防','本日、明日、あさって','ワクチン証明書'])
 add(i,'pet_grooming',b,{'eligible_user':'DCC動物病院のトリミング経路：犬猫。カルテ登録と初回受診（別途診察料）が必要。高齢・持病のある子も体調・個院の対応状況に応じ相談。','prohibited':'DCCトリミング共通案内では狂犬病・混合ワクチン、ノミ・マダニ予防を事前に済ませる必要あり。','reservation':'DCCのトリミングは電話又は来院で予約制。','same_day':'DCC公式は今日・明日・明後日は院へ電話で相談と案内。空き枠や当日施術の保証なし。','bring_items':'DCCトリミングではワクチン証明書を提示。','combination':'動物病院での体調に合わせたトリミング・部分カット/部分シャンプー相談の共通案内。通常の店舗美容と同一条件とは限らず、個院の対応を確認。'},scope=LIMIT)
 add(i,'pet_hotel',b,{'eligible_user':'DCC動物病院のホテルはかかりつけとして来院する方が対象。高齢・持病の犬猫も相談、投薬等は別料金。','prohibited':'DCCホテル共通案内：狂犬病・混合ワクチン、当院処方のノミ・マダニ予防が事前に必要。','reservation':'DCCホテルは電話又は来院で予約制。','same_day':'DCC公式は今日・明日・明後日は院へ電話相談。空き枠・当日受入は未確定。','procedure':'DCCホテルはかかりつけの院に電話又は来院で予約し、持ち物・チェックイン/アウト時間を院に確認。','bring_items':'DCCホテルはワクチン証明書提示。その他の持ち物は個院へ確認。','combination':'DCCホテルは半日以内の短時間預かりも相談可能との共通案内。現実の受入・投薬対応・費用は個院へ確認。'},scope=LIMIT)
 pet[i]={'source_ids':[h,a,b],'provider':'DCC動物病院 エキスポ豊田','phone':'0565-36-1767','hotel':'かかりつけ患者限定・予約。高齢/持病や半日以内の預かりは相談、投薬等は別料金。','groom':'初回受診（診察費別）とカルテ登録、電話/来院予約。ワクチン証明書と予防条件あり。','scope':'店舗公式と動物病院個店の電話・所在地一致。犬猫生体販売はDCM公式で行っていない。動物病院と小動物売場は別。料金、受入枠、個院サービス時間未確認。'}
 # Freesia exact two stores with directly published mixed service rates.
 fhome=source('freesia_home')
 for i,k,ph,address,reg,provider,oy in [
  ('dcm:03_3208','freesia_kashima','0299-95-9093','宮中2002','第1673号','PCP鹿嶋店',False),
  ('dcm:03_4302','freesia_oi','03-6271-6155','勝島1丁目6番22号','第008180号','PETEXPO大井競馬場前店',True)]:
  h=host(i,[ph,address,reg,'株式会社フリージア','トリミング、ペットホテル']);s=source(k)
  confirm(k,[ph,address,reg,'専属のプロトリマー','空調完備','一時預かり','2泊以上','表示価格は税込価格'])
  base={'worker':'公式個店案内に専属のプロトリマーによる施術を明記。','eligible_user':'公式料金表に犬種別のコースを掲載。ミックス犬は相談。猫は'+('短毛/長毛のシャンプー例、全身カットは相談。' if oy else '美容料金未掲載・要確認。'),'fee':'公式個店トイプードルのシャンプー税込'+('5,500円〜、カット7,700〜8,800円〜（同列掲載のため要見積）。' if oy else '5,000円〜、カット6,500円〜。'),'combination':'シャンプーは爪切り・耳掃除・バリカン等も含む。'+('トリートメント・泥パック等は相談、ホテルの同時受付は未確認。' if oy else 'スタッフ施術と、用品レンタルもある別のセルフウォッシュを掲載。ホテルと同時受付は未確認。')}
  if oy:
   confirm(k,['上記犬種5㎏以上','上記犬種8㎏以上','LINEでのご予約はこちら','猫(ショートヘアー)','1時間¥380','¥3,000'])
   base.update({'reservation':'公式個店ページにLINE予約入口あり。予約成立・当日空きは未確認。','quantities':'トイプードル等の掲載シャンプー料金は5kg以上＋500円〜、8kg以上＋1,000円〜。他犬種・コースに転用しない。'})
  else:
   confirm(k,['マイクロバブル','オゾンシャワー','シャンプーなど各種用品のレンタル','LINE予約は現在準備中','1時間¥400','¥3,500'])
   base.update({'equipment':'個店公式にマイクロバブル・オゾンシャワーの施術設備を掲載。実機稼働・追加費用は確認。'})
  groom_prices=[('トイプードル（シャンプー）','1頭',5500 if oy else 5000,True,'税込の犬種別基本料金。被毛・体重・追加施術は別確認。')]
  if not oy:groom_prices.append(('トイプードル（全身カットコース）','1頭',6500,True,'税込シャンプー＋全身カット。追加条件は店舗確認。'))
  if oy:groom_prices.append(('猫（短毛・シャンプー）','1頭',5500,True,'税込基本。猫カットは要相談。'))
  add(i,'pet_grooming',s,base,groom_prices)
  fees={'small':3000 if oy else 3500,'medium':4000 if oy else 4500}
  hotel={'eligible_user':'公式個店1泊2日料金は猫・小型犬・中型犬'+('。うさぎ等小動物は相談、大型犬の料金掲載なし。' if oy else '・大型犬・小動物区分（ハムスター/鳥、ウサギ/フェレット）。'),'fee':'公式個店1泊2日、猫・小型犬税込'+str(fees['small'])+'円、中型犬'+str(fees['medium'])+'円。2泊以上はスタッフに相談。','worker':'公式個店ペットホテルの管理スタッフによる預かりを掲載。夜間常駐は確認していない。','equipment':'公式個店ホテルは空調完備の部屋と案内。部屋数、サイズ、空きは未確認。','combination':'同一公式個店で短時間預かりと1泊2日ホテルを別料金で掲載。併用・同枠利用は未確認。','procedure':'2泊以上の希望はスタッフに問い合わせ。具体的チェックイン・持参物・規約は個店確認。'}
  if oy:hotel['reservation']='公式個店のLINE予約入口を掲載。ホテルの具体的予約成立・当日枠は個店確認。'
  hotel_prices=[('猫・小型犬','1泊2日',fees['small'],False,'2泊以上は店舗相談。持参物・追加料金未確認。'),('中型犬','1泊2日',fees['medium'],False,'2泊以上は店舗相談。')]
  if not oy:hotel_prices.extend([('大型犬','1泊2日',6500,False,'2泊以上は店舗相談。'),('ハムスター・鳥','1泊2日',2500,False,'小動物区分。'),('ウサギ・フェレット','1泊2日',3500,False,'小動物区分。')])
  add(i,'pet_hotel',s,hotel,hotel_prices)
  short=[{'animal':'猫・小型犬','hour_yen':380 if oy else 400,'day_cap_yen':2000 if oy else 2400},{'animal':'中型犬','hour_yen':480 if oy else 500,'day_cap_yen':2600 if oy else 3000}]
  if not oy:short.append({'animal':'大型犬','hour_yen':700,'day_cap_yen':4200})
  pet[i]={'source_ids':[h,s,fhome],'provider':'株式会社フリージア '+provider,'phone':ph,'groom':base['fee']+' '+base['eligible_user'],'hotel':hotel['fee'],'hotel_examples':hotel_prices,'short':short,'scope':'公式個店の公開料金、今の空き・ワクチン・持ち物・定員は未確認。'+('LINE予約入口掲載。' if oy else 'LINE予約準備中。セルフウォッシュ別経路あり。')}
 # Current HTTP-only operator page + image linked directly: age and same-day limits.
 i='dcm:03_3103';h=host(i,['0197-61-4620','藤沢20地割36番地1','北総保　第93－30号','Ｓ＆Ｒカンパニー'])
 a=source('kitakami_official_http');confirm('kitakami_official_http',['0197-61-4620','藤沢20地割36番地1','北総保第93-30号','サービス料金一覧はこちら'])
 img=source('kitakami_fee',ext='png',retrieval='official_store_linked_image_price_table_visually_reviewed',title='PCP北上藤沢・PETCLUB トリミング料金表（公式個店リンク画像）')
 tree=html.parse(str(src/'kitakami_official_http.html'))
 from urllib.parse import unquote
 assert any(unquote(sources[img]['url'])==unquote(x) for x in tree.xpath('//a/@href'))
 assert sources[img]['sha256']=='1c449dc76408690b4a88ff91a02a911c8652c3a449ff8f7b1cdeca1ecb16ab87'
 add(i,'pet_grooming',img,{'eligible_user':'公式個店が現在リンクする料金表に犬と短毛/長毛猫を掲載。新規の7歳以上の犬猫は受付不可と明記。','fee':'公式個店リンクの税込料金表：トイプードルはシャンプー5,500円〜、シャンプー＋カット8,000円〜。短毛猫は8,000円〜/10,000円〜。','prohibited':'新規7歳以上の犬猫は受付不可。攻撃性・体調不良と判断した犬は作業中断の場合あり。','reservation':'公式料金表に予約優先と明記。実際の予約枠・方法は店舗確認。','same_day':'当日受付も可能との公式料金表記載だが、予約優先。空き枠・当日完了は未確認。','bring_items':'初回は1年以内に接種した混合ワクチン証明書を提示。','combination':'コースには爪切り・耳掃除・肛門腺絞り・ヒゲカットを含む。ホテルとの同時受付は未確認。'},[('トイプードル（シャンプー）','1頭',5500,True,'個店リンクの料金表。体格・毛玉等により変更あり。'),('トイプードル（シャンプー・カット）','1頭',8000,True,'同じ料金表、追加条件は確認。'),('短毛猫（シャンプー）','1頭',8000,True,'長毛猫は別料金。')])
 pet[i]={'source_ids':[h,a,img],'provider':'有限会社S&Rカンパニー PET CLUB・PCP北上藤沢店','phone':'0197-61-4620','groom':'新規7歳以上不可。初回は1年以内の混合ワクチン証明、当日受付可だが予約優先。トイプードル税込5,500円〜/8,000円〜。','hotel':'現行DCM個店にホテル掲載・ペットサービス18時まで。公式提供者リンクは美容料金画像のみ。ホテル詳細規約・料金は未確認。','scope':'電話・住所・登録番号照合。2022/12配下の画像は現在公式個店からリンク、料金改定・空きは別確認。'}
 # Petland branch pages checked directly. The common hotel page expressly covers all
 # listed branches; don't transfer the trimming policy to branches that lack an explicit listing.
 ph=source('petland_hotel');pt=source('petland_trim')
 confirm('petland_hotel',['1晩以上','数時間だけ','ペットホテルサービスは全店','店舗により料金やシステムが異なる'])
 confirm('petland_trim',['担当トリマー','愛犬の健康状態','カットのリクエスト','カルテに書き込み'])
 pl={}
 for i,k,phone,addr,reg,explicit in [
  ('dcm:03_3002','petland_kiba','0154-39-1212','木場2丁目2','130620006',True),
  ('dcm:03_3004','petland_ishikawa','0138-47-3100','石川町231','020620006',True),
  ('dcm:03_3009','petland_miyamae','0166-35-1411','南7条通19丁目2182','060820156',True),
  ('dcm:03_3011','petland_hassamu','011-671-2220','発寒9条14丁目516','1795',False),
  ('dcm:03_3012','petland_atsubetsu','011-899-7577','厚別東5条1丁目2','1300',False)]:
  h=host(i,[phone,addr,reg]);s=source(k);confirm(k,[phone,addr,reg])
  caveat='発寒追分通は現行DCM保管登録の事業者がトロピカルファーム。共通案内の具体的適用と担当は個店確認。' if i=='dcm:03_3011' else '実際の対象動物・予約枠・料金は個店確認。'
  add(i,'pet_hotel',ph,{'combination':'ペットランド公式は全店ホテル実施と、1晩以上の宿泊・数時間の一時預かりの2経路を案内。'+caveat},scope=LIMIT)
  if explicit:
   confirm(k,['トリミング','ホテル','予約制'])
   add(i,'pet_grooming',pt,{'eligible_user':'個店の美容掲載を照合したペットランド公式共通案内：愛犬の健康状態・希望カットを施術前に担当トリマーが聞き取り、施術後に皮膚や毛並の所見を伝える。犬の相談経路。猫・年齢・疾患等の対象は個店確認。'},scope=LIMIT)
  pl[i]={'source_ids':[h,s,ph]+([pt] if explicit else []),'phone':phone,'explicit_grooming':explicit,'scope':caveat}
 # Exact public tariff rows: same component comparison; above 16 inch displayed tariff is not proof of compatibility.
 pit={}
 for i,name,category in [('dcm:01_0308','toyota','乗用サイズ（14インチ～16インチ）'),('dcm:02_4028','tamano','普通車'),('dcm:02_4063','uwajimakita','普通車'),('dcm:02_4562','shimonoseki','普通車'),('dcm:03_3006','nishioka','サイズ（12インチ～17インチ）')]:
  k='auto_fee_'+name;s=source(k);t=txt(k);a,b=t.split('持込 タイヤ交換 工賃',1)
  def fee_block(t,label):
   m=re.search(re.escape(label)+r'\n合計価格\n①\+②\+③合計\n([\d,]+)\n円 /1本\n([\d,]+)\n円 /4本\n① 組替・バランス調整\n([\d,]+)円\n([\d,]+)円\n② 廃タイヤ料金\n([\d,]+)円\n([\d,]+)円\n③ バルブ交換\n([\d,]+)円\n([\d,]+)円',t)
   assert m,(k,label);v=[int(x.replace(',','')) for x in m.groups()];assert v[1]==sum(v[j] for j in (3,5,7))==4*v[0]
   return {'per_tire_yen':v[0],'four_yen':v[1],'mount_balance_four_yen':v[3],'disposal_four_yen':v[5],'valve_four_yen':v[7]}
  in_store=fee_block(a,category);bring=fee_block(b,'15インチ' if name=='nishioka' else '15インチまで');over=fee_block(b,'17インチ')
  assert '16インチまでの純正サイズに限り全店対応可能' in t and '中古品不可' in t and '税込' in t
  pit[i]={'source_id':s,'in_store_category':category,'in_store':in_store,'bring_15':bring,'published_17_bring_unconfirmed':over,'break_even_yen':bring['four_yen']-in_store['four_yen'],'scope':'新品純正15インチ・国産乗用車・TPMSなし、4本の組替/バランス・廃タイヤ・バルブ。タイヤ本体・配送・他作業別。17インチの掲載額は16インチまでの共通条件と別、適用未確認。'}
 assert pit['dcm:01_0308']['break_even_yen']==3960
 d['pet_specialist_tire_review']={'pets':pet,'petland_routes':pl,'tire_comparison':pit,'other_leads':{'nishio':{'source_id':source('kokoro'),'scope':'医院公式ページに西尾分院住所と電話の記載。ただし2020年の案内が残り、新しい個別料金・規約なし。'},'minamino':{'source_id':source('zpk_mina',retrieval='association_directory_reviewed'),'scope':'加盟店の住所・電話は現行DCM個店一致。旧登録期限2026-04-17で現行DCMの2031-04-17と異なるため新しい資格・利用条件に採用しない。'}}}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('pets',len(pet),'tariff',len(pit),'new records',sum(r['status']==STATUS for r in d['records']))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

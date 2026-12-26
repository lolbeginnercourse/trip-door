"""Review already captured branch-linked tariffs using independent current phone identity."""
import csv,hashlib,json,re,sys,unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='phone_verified_tariffs_20261227'
SCOPE='store_specific_provider_pdf_service_reviewed'
def norm(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(base,raw,baseline):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('phone_verified_tariff_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
 d['sources']=[s for s in d['sources'] if not s['id'].startswith('pvt60:')]
 sources={s['id']:s for s in d['sources']}
 m={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 with baseline.open(encoding='utf-8-sig') as f:priority={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
 assert sha(baseline)=='234cd927504649b54cf6df91355abcb81d424289c4ecd939db1d6325d0e1d951'
 new=set();verified={};precise=set();seen_prices={(r['store_id'],r['service_id'],p['label'],p['unit'],p['yen']) for r in d['records'] for p in r['price_examples']}
 def check(n,page,*terms):
  assert all(norm(s) in norm(pages[n][page-1]) for s in terms),(n,page,terms)
 def add(n,svc,page,fields,prices=(),upgrade=()):
  i='kohnan:'+str(n);sid=f'booking:{i}:hotel:pdf0'; r=m[i,svc]; fs=[];pp=[]
  for k,v in fields.items():
   key=(i,svc,k);missing=k in r['unknown_fields'] or key in old
   if missing or k in upgrade:
    fs.append(dict(field=k,value=v,scope=SCOPE,source_id=sid,source_page=page))
    (new if missing else precise).add(key)
  for label,unit,yen,condition in prices:
   key=(i,svc,label,unit,yen)
   if key not in seen_prices:
    pp.append(dict(service_id=svc,label=label,unit=unit,yen=yen,lower_bound=False,tax='税込',page=page,condition=condition,source_id=sid));seen_prices.add(key)
  if fs or pp:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=pp,status=STATUS))
 phones={151:'045-348-2141',180:'0467-42-8522',201:'06-6748-7667',219:'042-677-1148',265:'078-682-1066',347:'045-830-3010',89:'078-341-6641'}
 pages={}
 for n,phone in phones.items():
  i='kohnan:'+str(n);sid=f'booking:{i}:hotel:pdf0'
  capture=json.loads((raw/f'kohnan-{n}-hotel.json').read_text())
  h=raw/f'kohnan-{n}-hotel.html';pdf=raw/f'kohnan-{n}-hotel-0.pdf'
  assert capture['http_status']==200 and sha(h)==capture['sha256'] and capture['pdfs'][0]['sha256']==sha(pdf)==sources[sid]['sha256']
  assert capture['pdfs'][0]['source_url']==sources[sid]['url'] and Path(sources[sid]['url']).name in h.read_text()
  meta=json.loads((base/f'host{n}.json').read_text());assert meta['status']==200 and meta['sha256']==sha(base/f'host{n}.html')
  assert meta['url']==f'https://map.hc-kohnan.com/shop/{n}' and phone in (base/f'host{n}.txt').read_text()
  pages[n]=(base/'original'/f'{n}.txt').read_text().split('\f')
  for pg in [1,2]:check(n,pg,phone)
  hostid=f'pvt60:host{n}';d['sources'].append(dict(id=hostid,url=meta['url'],title=meta['title'],checked_jst=meta['checked_jst'],sha256=meta['sha256'],retrieval='direct_official_public_page_reviewed'))
  verified[i]=dict(tariff_source_id=sid,corroboration_source_id=hostid,phone=phone,pdf_retrieved_jst=capture['retrieved_jst'],pdf_sha256=sha(pdf),identity_checked_jst=meta['checked_jst'])
  # Attach independent identity to the existing service provider field; no counting as a resolved condition if already known.
  for svc in ['pet_hotel','pet_grooming']:
   if (i,svc) in m:
    assert 'provider' in m[i,svc]['fields']
    d['records'].append(dict(store_id=i,service_id=svc,source_id=hostid,fields=[dict(field='provider',value=f'コーナン個店公式のペット窓口電話{phone}と、12月26日に個店予約ページから取得した料金表p.1・2掲載電話が一致。料金表自体の12月27日再取得は未成立。',scope='store_specific_provider_reviewed',source_id=hostid,source_page=None)],price_examples=[],status=STATUS))
 rates={151:[('中型犬',7150,2200),('小型犬',6325,1925)],180:[('中型犬',7150,2200),('小型犬',6325,1925),('猫',5500,1650)],201:[('中型犬',6600,3300),('小型犬',5500,2750)],347:[('中型犬',7150,2200),('小型犬',6325,1925)]}
 for n,rows in rates.items():
  check(n,2,'1泊2日（税込）','2泊目以降（税込）','新規受付は10歳未満','完全予約制','生後120日以内','ワクチン未接種','治療中及び投薬中','その他当店が適切ではないと判断','散歩につきましては','停電及び災害時','大型犬','取扱なし')
  for l,a,b in rows:assert any(l in ln and f'{a:,}円' in ln and f'{b:,}円' in ln for ln in pages[n][1].splitlines())
  check(n,1,'接種済ワクチンの証明書','年齢・ワクチン未接種・体調不良・咬み癖','ニャンちゃんのトリミングは、お受けできません','終了予定時刻より２時間を超えるお迎え','追加料金')
  scope='個店予約リンク料金表の税込額。2泊目以降は表記上の追加料金区分、実際の総額・繁忙期・空きは要確認。'
  prices=[(l,u,y,scope) for l,a,b in rows for u,y in [('1泊2日',a),('2泊目以降',b)]]
  fees='、'.join(f'{l} {a:,}円/{b:,}円' for l,a,b in rows)
  unavailable='大型犬は取扱なし'+('、猫も取扱なし' if n!=180 else '')
  fields={'fee_scope':f'個店税込料金（1泊2日/2泊目以降）：{fees}。{unavailable}。総額・繁忙期・空きは要確認。','prohibited':f'{unavailable}。新規受付10歳未満。生後120日以内、ワクチン未接種、持病・治療・投薬中、噛む・暴れる・極端に怖がる等はお断りの場合。','worker':'停電・災害時は店の判断で移動、天候・気温・体調により散歩を実施しない場合。夜間常駐、人数は未確認。','eligible_user':f'新規受付は10歳未満、完全予約制。{unavailable}。既存利用者の10歳以上の扱いは未確認。'}
  if n==201:fields['procedure']='完全予約制。預け入れ・迎えは営業時間内。具体的な予約確定・必要書類は未確認。'
  add(n,'pet_hotel',2,fields,prices,upgrade=('eligible_user',))
  add(n,'pet_grooming',1,{'prohibited':'猫のトリミングは不可。年齢・ワクチン未接種・体調不良・咬み癖等で受付拒否または中断の場合。','fee_scope':'毛玉・もつれ・暴れる・カット内容等による延長は追加料金の場合。仕上がり予定時刻から2時間超の迎えは別途預かり料金。追加額は未確認。'})
 # Each below is branch-specific and independently matched.
 check(219,1,'小型犬 １３歳以上、中型犬 １０歳以上、大型犬 ８歳以上','猫 ： １０歳以上','１時間前','１時間まで無料','１時間あたり550円','別途550円','全身ハサミ仕上げ','1,100円')
 add(219,'pet_grooming',1,{'prohibited':'小型犬13歳以上・中型犬10歳以上・大型犬8歳以上・猫10歳以上は不可。猫のシャンプーは暴れる等の場合途中でも断る場合。','fee_scope':'予約1時間前・終了後1時間まで預かり無料、以降1時間550円〜。毛玉等550円〜、全身ハサミ仕上げ1,100円〜追加（税込）。'})
 check(219,2,'お客様の緊急連絡先は、必ず３か所以上','当店指定獣医にて治療','ご利用料金は前払い制','一時預かり（１時間以内）')
 # Hotel document does not explicitly require a physical document; no bring-items assignment for 219.
 check(265,2,'大型犬','取扱なし','中型犬','5,500円','880円','小型犬','4,400円','550円','ワクチン・狂犬病未接種の場合はお断り','2週間以上経過','お客様の身分証明書','ノミ取りシャンプー','別途お客様のご負担')
 common={'prohibited':'大型犬取扱なし。ワクチン・狂犬病未接種は不可、仔犬仔猫は最終ワクチン後2週間以上経過が必要。','bring_items':'ワクチン接種証明書・狂犬病予防注射接種証明書・本人の身分証明書を持参。'}
 add(265,'pet_hotel',2,{**common,'fee_scope':'1泊小型犬4,400円、中型犬・猫5,500円（税込）、大型犬取扱なし。ノミ・ダニ未駆除時の除去シャンプー代別途負担。'},[(l,'1泊',y,'個店税込表、追加費用・空き要確認。') for l,y in [('小型犬',4400),('中型犬',5500),('猫',5500)]])
 add(265,'pet_temporary_care',2,common)
 check(265,1,'MIX犬は、サイズ毛量により','上記犬種に近い種類をこちらで判断','お断りする場合')
 add(265,'pet_grooming',1,{'fee_scope':'MIX犬はサイズ・毛量により近い犬種の料金を店舗判断。料金表に載る犬種でも受付を断る場合あり。'})
 check(89,2,'10歳以上・6ヶ月以下','30kg以上','最⻑3日','5時間以上','ホテル料金、終日を無料','ホテル日数分のフード','食器2個','トイレ砂')
 add(89,'pet_hotel',2,{'prohibited':'病気・混合ワクチン未接種、10歳以上・6か月以下は不可。30kg以上の犬は要事前相談。猫は最長3日。','bring_items':'宿泊日数分フード・おやつ・食器2個・おもちゃ。犬は散歩用リード・首輪、猫はトイレ砂も案内。','combination':'宿泊中シャンプーセットまたはシャンプー＆カットセット利用でホテル料金終日無料と表記。対象日や連泊時の適用範囲は要確認。','fee_scope':'一時預かり5時間以上は1日分、宿泊中の指定美容セット利用はホテル料金終日無料と記載。日割・例外は要確認。'})
 check(89,1,'もつれ取りや抜け毛取り','別途料金','660円','大型犬は各単品メニューに+330')
 add(89,'pet_grooming',1,{'fee_scope':'もつれ・抜け毛取りは別途660円〜の場合。大型犬は各単品メニュー330円追加と記載。'})
 d['phone_verified_tariff_review']=dict(new_keys=sorted(new),priority_new_keys=sorted(new&priority),precise_keys=sorted(precise),verified=verified,excluded={'kohnan:78':'リンク先PDFは平野瓜破店、南津守店に転用不可','kohnan:378':'画像PDF・文字比照未完了','kohnan:41':'画像PDF・文字比照未完了'},note='2026-12-26直接取得PDFのSHAとリンク、12月27日公式店舗電話を照合。料金表そのものの当日再取得ではない。宿泊専用条件を短時間に無条件転用せず、空き・現行価格を保証しない。')
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new),'priority',len(new&priority),'precise',len(precise))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

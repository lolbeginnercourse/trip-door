"""New official port open data, current workshop terms, exact branch and recycling details."""
import datetime,hashlib,json,math,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='port_workshop_20261226';EXACT='store_specific';COMMON='chain_policy_for_listed_service';PROVIDER='store_specific_provider_reviewed';DIR='store_specific_official_directory';PROVIDER_COMMON='provider_policy_for_verified_store'
def main(src,prior):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('portwork:')]
 sources={s['id']:s for s in d['sources']}
 stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or ''))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html',folder=src,title=None):
  m=json.loads((folder/(k+'.json')).read_text());p=folder/(k+'.'+ext)
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256'],k
  sid='portwork:'+k
  if sid not in sources:
   sources[sid]=dict(id=sid,url=m['url'],title=title or m['title'],checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_pdf_reviewed' if ext=='pdf' else 'direct_official_public_page_reviewed' if ext=='html' else 'direct_official_public_dataset_reviewed');d['sources'].append(sources[sid])
  return sid
 def add(i,svc,sid,fields,scope=EXACT,page=None):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=None,source_page=page) for k,v in fields.items()],price_examples=[],status=STATUS))
 def geo(i):
  k='k_'+i.split(':')[-1];p=prior/(k+'.html')
  raw=json.loads((prior/(k+'.json')).read_text());assert raw['url']==stores[i]['source_url'] and hashlib.sha256(p.read_bytes()).hexdigest()==raw['sha256']
  t=html.parse(str(p));g=next(x['geo'] for z in t.xpath('//script[@type="application/ld+json"]/text()') for x in [json.loads(z)] if isinstance(x,dict) and x.get('@type')=='LocalBusiness')
  return float(g['latitude']),float(g['longitude'])
 # ODPT data are capacity/location, not live availability; both operator names independently linked by Kohnan.
 n=source('noll','data.json',title='株式会社ドコモ・バイクシェア / 公共交通オープンデータ協議会 GBFS station_information（CC BY 4.0）')
 h=source('hello','data.json',title='OpenStreet株式会社 / 公共交通オープンデータ協議会 GBFS station_information（CC BY 4.0）')
 policy=source('k_share');catalog=source('gbfs_catalog');announcement=source('hello_odpt')
 assert 'コーナン本羽田萩中店' in txt('k_share') and 'コーナン川崎小田栄店' in txt('k_share')
 assert 'コーナン店舗以外でも同サービスを利用できる' in txt('k_share') and '帰りはシェアサイクルを利用して' in txt('k_share')
 assert 'CC BY 4.0' in txt('gbfs_catalog')
 port_ids={'noll':{'101':'4770','153':'10929','279':'205','227':'5245','144':'7922','78':'4814','166':'7920'},'hello':{'331':'12330','205':'12339','337':'12332','227':'12337','151':'12336','180':'13149','335':'13155','144':'12823','78':'13143','166':'14011','85':'14517','345':'13145','52':'13146','89':'13147'}}
 matched=d['cycle_operator_check']['matched'];review={}
 for key,ids in port_ids.items():
  data=json.loads((src/(key+'.data.json')).read_text());time=datetime.datetime.fromtimestamp(data['last_updated'],datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec='minutes')
  byid={x['station_id']:x for x in data['data']['stations']};sid=n if key=='noll' else h
  name='ドコモ・バイクシェア／NOLL' if key=='noll' else 'HELLO CYCLING'
  attribution='株式会社ドコモ・バイクシェア / 公共交通オープンデータ協議会' if key=='noll' else 'OpenStreet株式会社 / 公共交通オープンデータ協議会'
  for k,pid in ids.items():
   i='kohnan:'+k;s=byid[pid];assert ('ドコモ・バイクシェア' if key=='noll' else 'HELLO CYCLING') in matched[i]
   want=norm(stores[i]['official_name']);actual=norm(s['name'])
   assert want in actual or (k=='337' and '東向島店' in actual),(i,want,actual)
   lat,lon=geo(i);distance=math.hypot((s['lat']-lat)*111000,(s['lon']-lon)*111000*math.cos(math.radians(lat)))
   assert distance<200,(i,round(distance),s['name'])
   cap=int(s['capacity'] if key=='noll' else s['vehicle_capacity'])
   suffix='。本山店の提供者住所は6-6-2、店舗公式6-6-27と異なる。同名設置一覧と約60mの座標近接でポート名を照合したが正確な入口位置はアプリで確認' if k=='345' else '。旧表示名ドイト東向島店と現行店名miniプラス東向島店、既存同一住所確認' if k=='337' else ''
   if k=='345':assert s['address'].endswith('6-6-2') and 40<distance<90
   add(i,'bike_share',sid,{'equipment':name+'の公式公開ポートデータ：'+s['name']+'（ポートID '+pid+'）'+suffix+'。車種・空車は未確認。出典 '+attribution+'、CC BY 4.0、'+time+' JST。','quantities':name+'の公開収容枠 '+str(cap)+'台（ポートID '+pid+'、'+time+' JST）。駐輪可能枠の設定値で空車・現在の返却空き台数ではない。出典 '+attribution+'、CC BY 4.0。'},DIR)
   review[key+':'+i]={'port_id':pid,'capacity':cap,'host_distance_m':round(distance),'dataset_time':time}
 for i in matched:
  add(i,'bike_share',policy,{'combination':'公式設置店案内では徒歩で来店し、帰路はシェアサイクルを借りて自宅近くの専用返却場所へ返す利用例を明示。店舗で買った荷物の大きさ・車載可否、ポート間の返却互換性は個別規約・アプリ確認。'},COMMON)
 # Exact current wood-cut customers explicitly include DIY beginners; use only listed service.
 wood=source('k_wood');assert 'DIY初心者から経験者まで、お気軽にご利用いただける' in txt('k_wood')
 for (i,svc),r in matrix.items():
  if r['chain']=='kohnan' and svc=='wood_cut':
   add(i,svc,wood,{'eligible_user':'コーナン公式木材カット案内はDIY初心者から経験者まで利用できると明示。当該店で購入した対象材の加工に限る。年齢・保護者同伴・資格等の追加制限は個店確認。'},COMMON)
 # New official article separates scheduled instructor course from personal workshop.
 dc=source('d_diy_column');da=source('d_diyabout');dw=source('d_workroom');pdf=source('workroom_pdf','pdf')
 assert '店舗側で材料や道具を用意し手ぶらでお気軽に参加' in txt('d_diy_column')
 assert '参加費は現地にてお支払いください' in txt('d_diyabout')
 assert '材料・道具のお持ち込みはご遠慮' in (src/'d_diyabout.html').read_text()
 assert '買ってその場でDIY' in txt('d_workroom') and 'お申込不要' in txt('d_workroom')
 assert '/pdf/service/diy_workshop/20261101.pdf' in (src/'d_workroom.html').read_text() and '2026 年11月1日 改定' in txt('workroom_pdf')
 for (i,svc),r in matrix.items():
  if r['chain']!='dcm':continue
  if svc=='diy_class':
   add(i,svc,dc,{'purchase_condition':'DCM公式DIY教室案内では店舗が材料・道具を用意して手ぶらで参加できる講座を開催。工作室の購入材限定とは別の利用方式。個別メニューの参加費・追加費用は別確認。'},COMMON)
   extra={}
   for k,v in {'carry_in':'公式DIY倶楽部FAQでは安全・仕上がり統一のため塗料・ステンシル等の持込材料・道具は不可。','prohibited':'公式DIY倶楽部FAQ：個別持ち込み材料・道具や見本と異なる仕様・サイズへのカスタマイズは不可。','bring_items':'公式DIY倶楽部の標準講座は店舗側が材料・道具を準備。特定メニューの衣服等の指定は別確認。'}.items():
    if (k=='carry_in' and i in ('dcm:02_4507','dcm:03_3002','dcm:03_3004','dcm:03_3206','dcm:03_6101')) or (k in ('prohibited','bring_items') and i=='dcm:03_3002'):extra[k]=v
   if 'bring_items' in extra:add(i,svc,dc,{'bring_items':extra.pop('bring_items')},COMMON)
   if extra:add(i,svc,da,extra,COMMON)
   if (i,'self_workshop') in matrix and i!='dcm:03_6101':
    add(i,svc,dc,{'combination':'当該店は講師付きDIY教室と工作室を別々に公式掲載。標準講座は材料・道具を店舗が準備し、工作室は購入材で自由制作する別の選択肢。連続利用・セット料金・同時枠は未確認。'},COMMON)
    add(i,'self_workshop',dc,{'combination':'当該店は講師付きDIY教室も公式掲載。工作室と講座は別受付・別目的（講座は店舗準備の材料、工作室は購入材）。セット利用・同時開催可否は未確認。'},COMMON)
  elif svc=='self_workshop' and 'gap_d_workroom_extra' in r['rule_ids']:
   add(i,svc,dw,{'same_day':'通常のみんなの工作室について公式が「買ってその場でDIY」と案内。店舗で購入→申込書→営業時間内利用。満室時・スタッフ不在時・当日の枠は未確認。'},COMMON)
   add(i,svc,pdf,{'quantities':'公式2026年11月1日改定の通常工作室注意事項：1人2時間まで、同時貸出電動工具2台まで。','delivery':'通常工作室では私物、制作された作品・材料の預かりや配送は行わない。'},COMMON,page=1)
 # Individual official shop introductions: confirmed named service and location, no adjacent PRO transfer.
 for i,k,svc,token,fields in [
 ('kohnan:382','col_15','wood_cut','職人さまはもちろん、一般のお客様もDIYで気軽にご活用',{'eligible_user':'多肥店の開店時公式コラムは木材カットを職人・一般客双方に案内。現行個店にも木材カット掲載。'}),
 ('kohnan:381','col_9','self_workshop','ご利用のご依頼はスタッフ、またはサービスカウンターまで',{'provider':'イオンタウン防府店公式開店案内のセルフ工房受付：スタッフまたはサービスカウンター。現行個店にセルフ工房掲載。'}),
 ('kohnan:805','col_40','bike_repair','サイクルカウンターも備えております',{'provider':'松戸五香店公式紹介はサイクルカウンター設置を明示し相談を案内。現行公式自転車簡易修理・調整掲載との照合。','procedure':'松戸五香店のサイクルカウンターで相談。対象の修理箇所、料金、整備士の当日在店は確認。'}),
 ('kohnan:803','col_38','remodeling','SANEI様の水栓体験コーナー「fureru」を完備',{'combination':'京葉船橋インター店の公式開店紹介：カスタムリフォームでLIXIL専用コーナー、浴室展示、SANEI水栓体験fureruを一緒に見て相談できる案内。工事の同時契約や価格は別確認。','equipment':'公式開店時のLIXIL専用展示・浴室展示・SANEI水栓体験fureruを明示。現在の展示機種・稼働は要確認。'}),
 ('kohnan:389','col_32','wood_cut','分厚い木材のカットや、曲線でのカットは出来かねます',{'prohibited':'須磨インター店公式開店コラムで厚い木材や曲線カット不可を明示。具体的な厚さ上限は未確認。'})]:
  cs=source(k);assert token in txt(k) and norm(stores[i]['official_name']).replace('コーナン','') in norm(txt(k)) and svc in stores[i]['listings']
  add(i,svc,cs,fields)
 # Provider branch explicitly publishes operating hours; short-care hours are desk hours not final slot.
 for i,k,tel,addr,hours in [('kohnan:805','happy805','047-710-3377','五香八丁目44番地6','10:00〜20:00'),('kohnan:803','happy803','047-402-4411','海神町三丁目124番地3','9：30～20：00')]:
  sid=source(k);assert addr in norm(txt(k)) and tel in txt(k) and hours in txt(k) and 'ペットホテル' in txt(k)
  # booking provider office and independently published storefront can differ.
  svc='pet_temporary_care'
  add(i,svc,sid,{'service_hours':'同住所のハッピーベル公式ペットプラザ店舗営業時間 '+hours+'。施設休業日と同じ。短時間預かりの最終受付・当日枠は未確認、予約窓口時間と区別。'},PROVIDER)
  if i=='kohnan:805':
   add(i,'pet_hotel',sid,{'service_hours':'同住所のハッピーベル公式店舗営業時間10:00〜20:00。施設休業日と同じ。ホテル受付・最終チェックインアウトは別確認。','procedure':'電話 '+tel+' の同住所ペットプラザへ希望日・犬猫条件を相談。公式店舗案内のホテル掲載。登録事業者名とは区別。'},PROVIDER)
   add(i,'pet_grooming',sid,{'service_hours':'同住所のハッピーベル公式店舗営業時間10:00〜20:00。施設休業日と同じ。美容の受付締切・施術枠は別確認。'},PROVIDER)
 # Recycling operator names exact previously; concrete schedule and direct BOX route.
 eco=source('eco_home');assert 'いつでもだれでも利用できる' in txt('eco_home') and '回収ボックスに入れてください' in txt('eco_home')
 for i,k in [('dcm:01_0214','eco_ginan'),('dcm:01_0302','eco_mizuho')]:
  ss=source(k);assert '9:00-20:00' in txt(k)
  for svc in ('paper_recycling','used_clothing_recycling_free'):
   add(i,svc,eco,{'same_day':'エコファミリー公式は誰でもいつでも利用できる回収BOXと案内。当該設置先の受付時間内に持込可能。満杯・臨時休止は別確認。','worker':'利用者自身が対象品を分別して指定回収BOXへ投入する公式案内。自社工場で回収後の加工を行うが個別の収集担当・時刻は非公開。'},PROVIDER_COMMON)
 daito=source('daito_common');assert '日程・時間は問いません。お好きな時に、いつでもご利用下さい' in txt('daito_common')
 add('dcm:01_0251','paper_recycling',daito,{'eligible_user':'提供者公式は定期地域資源回収や学校リサイクル活動を利用しにくい人のための古紙回収BOXと説明。事業系大量排出の受入は未確認。','reservation':'大東紙業公式回収BOXは日程・時間を問わないと案内。訪問日時の予約制ではない。個店の営業・満杯・臨時休止は確認。','same_day':'提供者は好きな時に直接利用できるBOXと案内。豊橋汐田橋店固有の開放・臨時休止は未確認。','worker':'対象古紙を利用者が分別し回収BOXへ投入。集荷担当者・時刻は未確認。'},PROVIDER_COMMON)
 rec=source('d_recovery');assert 'ＤＣＭ宇和島北店' in txt('d_recovery') and 'ぜひ家で眠っている古着や不要になった食用油をお持ち込みください' in txt('d_recovery')
 add('dcm:02_4063','cooking_oil_recycling',rec,{'eligible_user':'DCM公式愛媛の回収事業は家庭で不要になった食用油の持込を案内。宇和島北店は廃食用油対象店。事業者の業務用油はこの案内の対象として確認できない。','same_day':'対象店の営業時間内に屋外精算所近辺の回収BOXへ持ち込むと公式案内。個店休業・満杯は別確認。'},COMMON)
 d['port_workshop_review']={'ports':review,'wood_eligibility':98,'diy_class_count':22,'regular_workshop_pdf':'2026-11-01','columns_reviewed':44,'motoyama_address_conflict':True}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('records',sum(r.get('status')==STATUS for r in d['records']),'ports',len(review))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

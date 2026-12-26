"""Exact specialist desk, workshop directory, current notices and municipal program."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';SUP=ROOT/'data/supplemental-store-facts-20261226.json'
STATUS='specialty_desk_20261226';DIR='store_specific_official_directory';EXACT='store_specific';PROVIDER='store_specific_provider_reviewed';COMMON='chain_policy_for_listed_service'
def main(src,prior):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('sdsk:')]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or ''))
 def txt(k,folder=src):return (folder/(k+'.txt')).read_text()
 def meta(k,ext='html',folder=src,title=None):
  m=json.loads((folder/(k+'.json')).read_text());p=folder/(k+'.'+ext)
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
  return dict(url=m['url'],title=title or m['title'],checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_pdf_reviewed' if ext=='pdf' else 'direct_official_public_page_reviewed')
 def source(k,ext='html',folder=src,title=None):
  s=meta(k,ext,folder,title);sid='sdsk:'+k
  if sid not in sources:sources[sid]=dict(id=sid,**s);d['sources'].append(sources[sid])
  return sid
 def add(i,svc,sid,fields,scope=COMMON,page=None):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=None,source_page=page) for k,v in fields.items()],price_examples=[],status=STATUS))
 # Exact Nanba pet salon is confirmed by host listing and matched provider branch + linked price table.
 host=source('dcm_nanba');n=source('kdc_nanba');salon=source('kdc_salon_branch',title='空港ドッグセンター KDC DOG SALON なんば店');price=source('kdc_salon_price',title='KDC DOG SALON なんば店料金表');menu=source('kdc_salon_common',title='KDC DOG SALON 共通施術案内')
 assert 'マイクロバブルシャンプー' in txt('dcm_nanba') and '（トリミング受付時間）10:00～19:00' in txt('dcm_nanba')
 assert '湊町1-2-3' in norm(txt('kdc_nanba')) and '湊町1-2-3' in norm(txt('kdc_salon_branch'))
 assert '06-6633-7728' in txt('kdc_salon_branch') and b'kdc_salon_s_nan_pri.html' in (src/'kdc_salon_branch.html').read_bytes()
 assert 'すべてのコースにはカウンセリング、マイクロバブル、肉球マッサージ、香水がついています' in txt('kdc_salon_price') and '全て税抜き価格です' in txt('kdc_salon_price')
 assert '完全予約制' in txt('kdc_salon_price')
 specifically='DCMなんば店2階・空港ドッグセンター KDC DOG SALONなんば店'
 for svc in ('pet_microbubble_shampoo','pet_grooming'):
  add('dcm:02_4563',svc,salon,{'provider':specifically+'。美容窓口06-6633-7728（ペット売場の代表電話と区別）。','procedure':'美容窓口06-6633-7728へ犬種・希望コース等を相談。別途マイクロバブル単独施術が受付可能かは未確認。','worker':'当該サロンのトリマーが事前カウンセリングし施術。','service_hours':'DCM公式のトリミング受付10:00～19:00、運営サロン営業時間10:00～19:00の一致。個別施術枠は別確認。'},PROVIDER)
  add('dcm:02_4563',svc,price,{'reservation':'個店の公開美容料金表は完全予約制と明示。単独オプションの受付枠は別確認。','eligible_user':'犬種別コース料金の案内。その他犬種は問い合わせ。猫等のマイクロバブル施術可否は未確認。','fee':'個店料金表の税抜例：チワワ（スムースの別区分を除く）シャンプー3,800円・カット4,500円、トイプードルシャンプー5,500円。掲載更新日不明、現行税込総額は確認。マイクロバブル単独料金は未確認。','fee_scope':'なんば店公表料金表ではマイクロバブルを全美容コースに含む。犬種・大きさ・毛量・もつれ、部分カット等で追加料金。単独施術料ではない。','combination':'シャンプー/カットの各コースにカウンセリング・マイクロバブル・肉球マッサージ・香水を含む案内。炭酸泉や温浴の別メニューとは区別。'},PROVIDER)
 add('dcm:02_4563','pet_microbubble_shampoo',menu,{'equipment':'KDCサロン共通施術案内で細かい泡のシャワーを掲載。なんば個店の具体機種・温浴受付は未確認。'},'provider_policy_for_verified_store')
 # Official opening release plus same-address current shop; no assertion of tariff or exact eligibility.
 f=source('farm_release','pdf');shop=source('k_farm')
 assert 'ファーマーズカウンターを設けておりますので、刈払機の修理、農機具のレンタルも承' in txt('farm_release') and '土田町1359番地1' in norm(txt('k_farm'))
 assert 'エンジン刈払機の修理・農業機械のレンタルを承ります' in txt('k_farm')
 for svc in ('farm_engine_repair','farm_machine_rental'):
  add('kohnan:831',svc,f,{'provider':'2026年11月11日開店のコーナン近江八幡店、公式リリースにファーマーズカウンターを明示。','combination':'同じカウンターに刈払機修理・農機具レンタルの窓口を併設。セット契約、修理中代替機の保証は未確認。'},EXACT,page=2)
  add('kohnan:831',svc,shop,{'procedure':'コーナン近江八幡店のファーマーズカウンターで該当サービスを相談。機種・送料・予約・納期・料金は個別確認。'},EXACT)
 # Laser: only before the published pause; avoid promising reopening.
 l=source('k_laser');lt=txt('k_laser');assert '時間貸し及び加工サービスのご利用を2027年1月より当面の間、休止' in lt and 'Illustratorのソフトを使える方' in lt
 limit='2027年1月から当面休止の告知あり。以下は休止前の公開条件で、再開時は改めて確認。'
 add('kohnan:331','laser_processing',l,{'provider':'コーナンドイト西新井店のレーザー加工受付カウンター。'+limit,'eligible_user':'時間貸出はIllustrator操作が可能な利用者。個人利用目的、営利・権利侵害目的不可。'+limit,'same_day':'時間貸出を当日訪問してすぐ利用することは不可、3日前までに電話/店頭予約。'+limit,'procedure':'加工可の素材を確認→方式を選択→適合データをSD/USBで持参または名入れ文言指定→受付カウンターへ。初回時間貸出は予約15分前来店、無連絡遅刻キャンセル。'+limit,'quantities':'名入れは基本1行、文字数は品物により異なる。時間貸出は15分単位の案内。業務大量加工不可。'+limit},EXACT)
 # Current official directory of Meister and independent workshop classifications.
 meister=source('d_meister_list');mhtml=html.parse(str(src/'d_meister_list.html'));m_ids={a.get('href').split('/')[-1].split('.')[0] for a in mhtml.xpath('//a[@href]') if '/shop/detail/' in a.get('href')}
 guide=source('dcm_meister');assert '詳細は店舗へお問い合わせ' in txt('dcm_meister')
 ms=[]
 for i,s in stores.items():
  if (i,'staff_wood_processing_workshop') not in matrix:continue
  assert i.split(':')[-1] in m_ids
  add(i,'staff_wood_processing_workshop',meister,{'provider':'DCMの公式マイスター工房店舗検索で当店名・店舗コードを照合。専任スタッフ加工窓口。'},DIR)
  add(i,'staff_wood_processing_workshop',guide,{'procedure':'オーダーメイド・加工を依頼する際は店舗へ加工内容を問い合わせ。曜日時間で直線のみの場合、材料・加工額・納期は個店確認。'},COMMON)
  ms.append(i)
 assert len(ms)==14
 workguide=source('d_workroom',folder=prior);wt=txt('d_workroom',prior)
 assert 'セルフみんなの工作室内にある手工具は無料' in wt
 workids=[];selfids=[]
 for i,s in stores.items():
  if s['chain_key']!='dcm' or 'self_workshop' not in s['listings']:continue
  tag='self_workroom' if any('セルフ' in e['raw_name'] for e in s['listings']['self_workshop']['evidence']) else 'diy_workroom'
  key='d_'+tag+'_'+s['prefecture_code'];match=None
  for k in [key,key+'_page2']:
   if not (src/(k+'.html')).exists():continue
   r=html.parse(str(src/(k+'.html')))
   if any(a.get('href')=='/shop/detail/'+i.split(':')[-1]+'.html' and norm(s['official_name'])==norm(a.text_content()) for a in r.xpath('//a[@href]')):match=k;break
  if match:
   sid=source(match)
   add(i,'self_workshop',sid,{'provider':'DCM公式対象店舗検索で当店名・店舗コード一致：'+('セルフみんなの工作室' if tag=='self_workroom' else 'みんなの工作室（店頭申込型）')+'。'},DIR)
   workids.append(i)
  if tag=='self_workroom':
   add(i,'self_workshop',workguide,{'equipment':'公式セルフ型の室内手工具が無料利用可能。電動工具や工具種類・在庫は未確認。','eligible_user':'DCMの購入材でDIYをする利用者に向けたセルフ型工作スペース。個別年齢・利用時間制限未確認。'},COMMON)
   selfids.append(i)
 # PRO-specific published hemming conditions only for exact PRO branch.
 hem=source('k_hemming_pro');assert '当店にてお買上のズボン1枚から' in txt('k_hemming_pro') and '商品によっては裾上げができない場合' in txt('k_hemming_pro')
 assert stores['kohnan:644']['official_name']=='コーナンPRO 関目店'
 add('kohnan:644','hemming',hem,{'procedure':'PRO公式すそ上げ案内は詳しくは係員へ相談。2022年掲載の共通案内と当店現行の無料掲載を照合、現行詳細は確認。','quantities':'PRO共通案内では購入ズボン1枚から、何枚でも受付。依頼数により日数を要する場合あり。','prohibited':'PRO共通案内：商品によっては裾上げ不可。','same_day':'PRO共通案内：注文が多い場合は日数を要する。当日完了保証なし。'},COMMON)
 # Exact officially named oil drop-off, no fabricated partner from a blocked provider site.
 oil=source('d_oil');assert 'ＤＣＭ宇和島北店\n○\n×' in txt('d_oil') and '回収ボックスは屋外精算所近辺' in txt('d_oil')
 add('dcm:02_4063','cooking_oil_recycling',oil,{'provider':'DCM公式の愛媛県廃食用油回収協力店舗表で宇和島北店は油○・古着×。','service_hours':'公式案内では当店営業中の回収、屋外精算所近辺の回収BOX。特別営業時間は確認。','worker':'公式回収BOXへの持込み・投函。収集運搬はハートフルプラザ松山の事業案内（個別委託先は確認）。','fee_scope':'当店サービス欄の無料食用油回収と公式愛媛回収対象品の案内。古着回収は対象外の表示。'},DIR)
 so=source('sapporo_oil');assert '回収拠点にある回収ボックスに、ペットボトルごと入れてください' in txt('sapporo_oil') and 'ご家庭で使用済みまたは不要になった食用油（廃食油）を、市内約400カ所の回収拠点で無料回収' in txt('sapporo_oil')
 for i in ('dcm:03_3005','dcm:03_3006','dcm:03_3011','dcm:03_3012'):
  add(i,'cooking_oil_recycling',so,{'worker':'札幌市公式回収拠点で利用者がペットボトルごと回収BOXへ投入。事業者の個別収集日は未確認。','fee_scope':'札幌市家庭用廃食油の無料回収制度。事業者から出た油、動物性油脂・鉱物油は対象外。'},'provider_policy_for_verified_store')
 # Explicit discontinued lockers at named branches, not entire pickup service.
 for i,key in [('kohnan:344','k_pickup_stop_tanashi'),('kohnan:353','k_pickup_stop_muko')]:
  sid=source(key);t=txt(key);assert 'ご利用を停止' in t and 'サービスカウンターでお受取' in t and norm(stores[i]['official_name']).replace('コーナン','') in norm(t)
  add(i,'store_pickup_order',sid,{'equipment':'公式eショップ停止告知：'+('2025年1月10日で受取ロッカー停止。' if i=='kohnan:344' else '6月23日(日)終日でQR決済ロッカー停止（告知本文に年記載なし）。')+'通常店舗受取は継続し'+('同店1階' if i=='kohnan:353' else '')+'サービスカウンターで受取。現行ロッカー再開は確認できず。'},EXACT)
 d['specialty_desk_review']={'meister_ids':ms,'workroom_directory_ids':workids,'self_workroom_ids':selfids,'microbubble_id':'dcm:02_4563','farm_id':'kohnan:831','locker_stop_ids':['kohnan:344','kohnan:353'],'oil_ids':['dcm:02_4063','dcm:03_3005','dcm:03_3006','dcm:03_3011','dcm:03_3012']}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 # Non-matrix supplement: independent municipality program, explicitly not new welfare department.
 sup=json.loads(SUP.read_text());s1=meta('toyota_support');s2=meta('toyota_support_list','pdf')
 st=txt('toyota_support');sl=norm(txt('toyota_support_list'))
 assert '商品を購入する前に市の決定を受ける必要があります' in st and '上限10,000円' in st and '見積書' in st
 assert 'DCM21豊田店93013477471-0866豊田市上挙母4丁目1番地10565-36-2000' in sl and '×○有料'*7 in sl
 sup['sources']['toyota-silvercar-guide']=s1;sup['sources']['toyota-silvercar-list']=dict(**s2,published_date='2026-11-11',page=1)
 sup.setdefault('municipal_programs',{})['dcm:01_0308']={'title':'豊田市シルバーカー購入費助成の協力店','fact':'豊田市のシルバーカー購入費助成を利用する場合、購入前に市の決定を受ける必要があります。市の2026年11月11日協力店一覧ではDCM21豊田店（住所・電話一致）は全7地区で配達有料・家庭訪問による商品説明なしと掲載。申請には見積書と製品の形状が分かる仕様書等が必要。歩行に不安がある65歳以上で所定の要件を満たす人に対象品購入費の2分の1、上限1万円・1人1回の助成を案内。対象機種、在庫、配送料、本人の対象要件は市・店舗確認。制度固有の協力店であり、一般福祉部門の設置・利用成立とは別。','source':'toyota-silvercar-guide','directory_source':'toyota-silvercar-list','scope':'municipal_program_specific_not_matrix'}
 SUP.write_text(json.dumps(sup,ensure_ascii=False,indent=2)+'\n')
 print({k:len(v) if isinstance(v,list) else v for k,v in d['specialty_desk_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

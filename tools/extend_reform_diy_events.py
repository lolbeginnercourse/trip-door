"""Review store reform office/ showroom directories and dated official DIY flyers."""
import hashlib,json,re,sys
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='reform_diy_events_20261226'
COMMON='chain_policy_for_listed_service'
DIRECT='store_specific_official_directory'
EVENT='store_specific'
# Visually read one representative course per flyer. Date, project, time(s), yen, capacity, duration, materials/technique.
# These are explicitly dated examples, not the whole schedule or future availability.
EXAMPLES={
'01_0208':('1月6日','マジカルボックス','10:00〜11:30／14:00〜15:30',1100,'各回4名','約90分','カット済木材・木工用接着剤・水性塗料',True),
'01_0251':('1月4日・11日','小型ベンチ','10:00〜12:30／14:30〜17:00',2000,'各回4名','約150分','カット済木材・電動工具・水性塗料等',True),
'01_0300':('1月12日','ベンチストッカー','10:00〜12:30／14:30〜17:00',3800,'各回2名','約150分','カット済木材・電動工具・ワックス・水性塗料',True),
'01_0301':('1月5日','オリジナルおみくじ','10:00〜11:00／11:30〜12:30／14:30〜15:30／16:00〜17:00',500,'各回4名','約60分','箱・木工用接着剤・ステンシル',True),
'01_0302':('1月6日','タイルラック','10:00〜12:30',2800,'2名','約150分','カット済木材・電動工具・タイル・ワックス',True),
'02_4507':('1月24日','親子でままごとミニキッチン','14:00〜16:00',4000,'2名','約120分','カット済木材・電動工具・水性塗料',False),
'03_0137':('1月9日','ゴロゴロ迷路','10:00〜11:30／14:00〜15:30',1500,'各回2名','約90分','木のパーツ・塗装',True),
'03_0208':('1月9日','からくり貯金箱26','10:00〜11:30／14:00〜15:30',1500,'各回4名','約90分','カット済木材・木工用接着剤・ダイヤル',True),
'03_3003':('1月16日','4段ディスプレイラック','10:00〜13:00',2500,'2名','約180分','木製棚の組立',True),
'03_3006':('1月23日','マイボックス','10:00〜12:00／14:00〜16:00',2000,'各回4名','約120分','カット済木材・電動工具・水性塗料等',True),
'03_3009':('1月18日','図工室のイス','10:00〜12:00',1800,'4名','約120分','カット済木材・電動工具・ワックス',True),
'03_3011':('1月28日','リバーシブルBOXミニ（発寒追分通店限定メニュー）','10:00〜12:00',1800,'4名','約120分','6マスの収納BOX製作',True),
'03_3012':('1月4日','キャンディボックス','14:00〜15:30',500,'4名','約90分','フタ付き箱の製作',True),
'03_3103':('1月16日','からくり貯金箱25','10:00〜11:30／14:00〜15:30',1200,'各回3名','約90分','カット済木材・木工用接着剤・水性塗料',True),
'03_3108':('1月16日','親子でままごとミニキッチン','10:00〜13:00',4000,'2名','約180分','カット済木材・電動工具・水性塗料',True),
'03_4203':('1月17日','キャスター付きワゴン','10:00〜12:30',3800,'4名','約150分','カット済木材・電動工具・水性塗料等',True),
'13_0297':('1月23日','オリジナル柄グラス','10:00〜11:00／11:30〜12:30／14:30〜15:30／16:00〜17:00',500,'各回4名','約60分','ホビールーターを使用してグラスへ模様を彫る',True),
'13_0304':('1月5日','木のコマ','10:00〜10:30／11:00〜11:30／13:30〜14:00',300,'各回4名','約30分','木製コマの塗装',True),
}
def main(src,host):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('rdiy:')]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 def source(k,ext='html',title=None):
  m=json.loads((src/(k+'.json')).read_text());p=src/(k+'.'+ext)
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
  sid='rdiy:'+k
  if sid not in sources:
   s=dict(id=sid,url=m['url'],title=title or m['title'].strip(),checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_flyer_visually_reviewed' if ext=='jpg' else 'direct_official_public_page_reviewed')
   sources[sid]=s;d['sources'].append(s)
  return sid
 def txt(k):return (src/(k+'.txt')).read_text()
 def add(i,svc,sid,fields,scope=COMMON,line=None):
  assert (svc in stores[i]['listings'] or (i,svc)==('dcm:03_0137','diy_class')) and sid in sources,(i,svc,sid)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=line,source_page=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 faq=source('k_reform_faq');flow=source('k_reform_flow');contact=source('k_reform_contact');office=source('k_reform_offices');show=source('k_reform_showroom')
 for token in ('コーナンで購入された商品に限らせて','家主さまの承諾','簡単なお見積もりであればその場','商品変更・キャンセルは、原則お受けしておりません','0120-001-126','10:00～19:00','平面図等があれば'):
  assert token in txt('k_reform_faq'),token
 assert '工事日に商品を持参し伺います' in txt('k_reform_flow')
 assert '訪問日時について、見積もり担当者よりお電話' in txt('k_reform_contact')
 reform=[]
 for i,s in stores.items():
  if not i.startswith('kohnan:') or 'remodeling' not in s['listings']:continue
  reform.append(i)
  add(i,'remodeling',faq,{'carry_in':'他社購入品の取付は受付対象外（コーナン購入品のみ）。','eligible_user':'賃貸は家主の承諾、マンションは管理組合への確認が必要。','same_day':'簡易見積は当日の書面交付が可能な場合あり。工事自体の当日施工は未確認。','purchase_condition':'取付工事はコーナン購入商品に限定。','prohibited':'他社購入品の取付不可、工事注文後の商品変更・キャンセルは原則不可。工事内容変更は可能な範囲で相談。','fee':'訪問・プラン作成・見積提出までは原則無料。ただし設計・デザイン費が別途発生する場合あり。工事料金は個別見積。','fee_scope':'洗浄便座・洗面台・混合水栓・インターホン・照明の取替、収納庫設置等は訪問見積ではなく店頭チェックシートで商品・工事代を支払う方式。','bring_items':'店舗見積相談に特別な持参物は不要との公式案内。平面図があれば持参。個別工事のチェックシートやオンライン受付は別。','service_hours':'共通の電話相談窓口0120-001-126、受付10:00〜19:00。個店ショールームや施工時間とは別。','provider':'コーナン受付、協力施工業者が見積・工事対応。個別施工業者は未確認。'})
  add(i,'remodeling',flow,{'procedure':'店頭・WEB等で受付→工種により現調またはチェックシート→契約→施工担当と日程調整→施工。見積先行工事と事前支払工事を区別。','delivery':'工事日には施工担当が対象商品を持参して訪問する公式手順。商品だけの配送は別。'})
  add(i,'remodeling',contact,{'reservation':'見積受付後、担当者から訪問日時の電話調整。予約日時確定は個別連絡、メールによる打合わせは行わない。','prohibited':'商圏外では受けられない場合あり。'})
 # ID matches directory links, not just names or nearby locations. Keep showroom and office times separate.
 showroom=[];offices=[]
 for a in html.parse(str(src/'k_reform_showroom.html')).xpath('//a[contains(normalize-space(.),"店舗詳細")]'):
  href=a.get('href') or '';i='kohnan:'+href.rsplit('/',1)[-1]
  if i not in reform:continue
  assert stores[i]['source_url'].rstrip('/')==href.rstrip('/')
  t=' '.join(a.getparent().getparent().text_content().split())
  mt=re.search(r'営業時間\s*］\s*(\d+:\d+)\s*[～-]\s*(\d+:\d+)',t);ph=re.search(r'0\d{1,3}-\d{2,4}-\d{4}',t)
  assert mt and ph,(i,t)
  add(i,'remodeling',show,{'service_hours':'カスタムショールーム通常掲載時間'+mt[1]+'〜'+mt[2]+'、電話'+ph[0]+'。現地施工・臨時営業時間・最終受付は別。','equipment':'公式カスタムリフォームショールームの所在地・店舗詳細リンク掲載。展示品の個別型番・台数・在庫は未確認。','provider':'コーナンカスタムショールームが当該店舗IDで確認できる。施工協力業者の個別社名は未確認。'},DIRECT,a.sourceline)
  showroom.append(i)
 for a in html.parse(str(src/'k_reform_offices.html')).xpath('//a[contains(normalize-space(.),"店舗詳細")]'):
  href=a.get('href') or '';i='kohnan:'+href.rsplit('/',1)[-1]
  if i not in reform:continue
  assert stores[i]['source_url'].rstrip('/')==href.rstrip('/')
  e=a
  for _ in range(6):
   t=' '.join(e.text_content().split())
   if '管轄地域' in t and '営業時間' in t:break
   e=e.getparent()
  mt=re.search(r'営業時間\s*〕\s*(\d+:\d+)\s*[～-]\s*(\d+:\d+)',t);ph=re.search(r'TEL．\s*(0\d{1,3}-\d{2,4}-\d{4})',t);area=re.search(r'管轄地域\s*〕\s*(.*)',t)
  assert mt and ph and area,(i,t[:400])
  area_note=area[1]
  if i=='kohnan:153':area_note+='（原文の横浜市・川崎区の区分に地理的な不整合があるため、該当地域は営業所に確認）'
  if i=='kohnan:204':area_note+='（松坂市は原文表記。対象の市町村は営業所に確認）'
  add(i,'remodeling',office,{'service_hours':'店内リフォーム営業所の通常掲載時間'+mt[1]+'〜'+mt[2]+'、電話'+ph[1]+'。ショールーム時間とは別。','provider':'公式営業所一覧で当該店舗内の工事管理・手配窓口を照合。管轄掲載：'+area_note+'。個々の工事可否・施工業者は別確認。'},DIRECT,a.sourceline)
  offices.append(i)
 # Exact event pages and visually reviewed official flyer. Do not convert dates into normal business hours.
 events=[]
 for n,(day,project,times,price,cap,duration,equipment,sewing) in EXAMPLES.items():
  i='dcm:'+n;k='event_dcm-'+n
  ep=source(k);fkey=k+'_1';fp=source(fkey,'jpg',stores[i]['official_name']+' 2027年1月DIY教室チラシ')
  t=txt(k);p=host/(i.replace(':','-')+'.html');assert sources['direct:'+i]['sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
  root=html.parse(str(p));assert any(a.get('href') and sources[ep]['url'].endswith(a.get('href')) for a in root.xpath('//a[contains(@href,"20271_diyworkshop")]'))
  e=html.parse(str(src/(k+'.html')));assert any(a.get('src') and sources[fp]['url'].endswith(a.get('src')) for a in e.xpath('//img'))
  assert '01月04日(月)' in t and '01月31日(日)' in t and '定員になり次第' in t and 'マイバッグとエプロン' in t and '無料会員登録' in t and '電話申込み可' in t
  add(i,'diy_class',ep,{'provider':'個店公式2027年1月告知：開催場所は当該店DCM DIY倶楽部。','bring_items':'1月教室は作品持帰り用のマイバッグ・エプロン持参の案内。','delivery':'1月教室は作成した作品を持ち帰る案内。配送の可否は未確認。','reservation':'2027年1月教室は公式WEB予約（無料会員登録）、店頭サービスカウンターの事前申込、電話申込。定員で受付終了。'},EVENT)
  prefix='2027年1月教室の公開例：'+day+'「'+project+'」'
  fields={'fee':prefix+'、税込'+f'{price:,}'+'円（材料費込）。他講座料金、開催変更・空きは別確認。','fee_scope':prefix+'の参加料金には材料費を含む。別講座・別月には適用しない。','service_hours':prefix+'、'+times+'（掲載開催枠。店舗・教室の通常営業時間ではない）。','quantities':prefix+'は'+cap+'、所要'+duration+'。満席・変更は未確認。','equipment':prefix+'では'+equipment+'を使用する案内。工具の一般貸出や他講座の設備は別。','eligible_user':'2027年1月教室では一人で制作が難しい子どもは保護者と共同作業、付添1名までの掲載。','same_day':'2027年1月予定チラシは事前予約優先。当日参加希望は電話相談。空き・予約成立は未確認。','procedure':'2027年1月教室は開始10分前までにサービスカウンターへ（岡山は現地集合案内）。取消は開催前日18時まで。','prohibited':'1月教室の開始時刻を過ぎると途中参加を断られることがあるとの案内。'}
  # For examples whose project materials do not establish a specific tool, use
  # a separate course on the same verified flyer with explicitly named tools.
  tool_examples={
   '01_0208':'1月14日プランターラックは電動工具で組立',
   '01_0301':'1月9日親子でままごとミニキッチンは電動工具で組立',
   '03_0137':'1月16日・17日親子でままごとミニキッチンは電動工具で組立',
   '03_0208':'1月16日可動式マルチラックは電動工具で組立',
   '03_3003':'1月17日親子でままごとミニキッチンは電動工具で組立',
   '03_3011':'1月6日小型ベンチは電動工具で組立',
   '03_3103':'1月24日タイルラックは電動工具で組立',
   '13_0304':'1月9日ツールスタンドは電動工具で組立',
  }
  if n in tool_examples:fields['equipment']='2027年1月の講座例：'+tool_examples[n]+'。一般の工具貸出可否は別確認。'
  if n=='03_3012':fields.pop('equipment')
  if n=='02_4507':fields['procedure']='2027年1月チラシは開始10分前までに会場へ。取消は開催前日18時まで。'
  else:fields['procedure']='2027年1月教室は開始10分前までにサービスカウンターへ。取消は開催前日18時まで。'
  if sewing and n=='03_3012':
   fkey2=k+'_2';fp2=source(fkey2,'jpg',stores[i]['official_name']+' 2027年1月DIY教室チラシ後半')
   assert any(a.get('src') and sources[fp2]['url'].endswith(a.get('src')) for a in e.xpath('//img'))
   add(i,'diy_class',fp2,{'carry_in':'2027年1月24日ソーイングボックス講座は350×270mm以上の布を持参。一般の持込材料利用は別。','bring_items':'同講座では350×270mm以上の布が必要。','equipment':'2027年1月30日サイドテーブル講座では電動工具で組立。一般工具貸出の可否は別確認。'},EVENT)
  elif sewing:
   fields['carry_in']='2027年1月のソーイングボックス講座では350×270mm以上の布を持参する条件。一般材料・工具の持込可否は別確認。'
   fields['bring_items']='1月ソーイングボックス講座は350×270mm以上の布持参。汚れてよい服装、マイバッグ等を案内。'
  add(i,'diy_class',fp,fields,EVENT);events.append(i)
 assert len(reform)==21 and len(events)==18
 d['reform_diy_events_review']={'reform_stores':reform,'showroom_stores':showroom,'office_stores':offices,'january_diy_stores':events,'period':'2027-01 only','review':'visually verified course examples; do not extrapolate'}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print({k:len(v) for k,v in d['reform_diy_events_review'].items() if isinstance(v,list)})
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

"""DCM-linked nameplate maker and official exact dealership directory."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='nameplate_maker_20261226'
COMMON='chain_policy_for_listed_service';PROVIDER='provider_policy_for_verified_store';EXACT='store_specific_official_directory'
# Manually confirmed matching store name / municipal lot, accepting numeral/chome formatting only.
MATCH={
'01_0208':('23b','DCM21 瀬戸店','愛知県瀬戸市西原町2-68'),
'01_0251':('23b','DCM21 豊橋汐田橋店','愛知県豊橋市牟呂町字扇田21番地3'),
'01_0281':('23a','DCM21 熱田店','愛知県名古屋市熱田区花表町2103番1'),
'01_0300':('23b','DCM21 稲沢店','愛知県稲沢市陸田宮前1-1-1'),
'01_0301':('23a','DCM21 名古屋城北店','愛知県名古屋市北区浪打町1丁目51番地'),
'01_0302':('21','DCM21 瑞穂店','岐阜県瑞穂市穂積字タリ3110番1'),
'01_0308':('23b','DCM21 豊田店','愛知県豊田市上挙母4丁目1-1'),
'01_0323':('23b','DCM 豊川正岡店','愛知県豊川市正岡町池田706-1'),
'02_4028':('33','DCM 玉野店','岡山県玉野市宇野1丁目16-1'),
'02_4063':('38','DCM 宇和島北店','愛媛県宇和島市伊吹町カネツキ田1263番'),
'02_4453':('29','DCM 南生駒店','奈良県生駒市小瀬町88'),
'02_4507':('33','DCM リフォーム岡山店','岡山県岡山市南区藤田560-236'),
'02_4563':('27a','DCM なんば店','大阪府大阪市浪速区湊町1丁目2番3号'),
'03_0205':('1','DCM 星が浦店','北海道釧路市星が浦大通2丁目6番36'),
'03_0208':('1','DCM 鳥取大通店','北海道釧路市鳥取大通2-2-8'),
'03_3003':('1','DCM 稲田店','北海道帯広市稲田町南9線西9-1'),
'03_3004':('1','DCM 石川店','北海道函館市石川町231番1'),
'03_3005':('1','DCM 東雁来店','北海道札幌市東区東雁来十条3丁目1-1'),
'03_3006':('1','DCM 西岡店','北海道札幌市豊平区西岡一条8丁目8-1'),
'03_3009':('1','DCM 宮前店','北海道旭川市南七条通19丁目2182-83'),
'03_3011':('1','DCM 発寒追分通店','北海道札幌市西区発寒九条14丁目516番地210'),
'03_3012':('1','DCM 厚別東店','北海道札幌市厚別区厚別東五条1丁目2番10号'),
'03_3014':('1','DCM 恵庭店','北海道恵庭市恵み野里美2丁目15番地'),
'03_3101':('4','DCM 名取店','宮城県名取市田高字原509番地'),
'03_3103':('3','DCM 北上藤沢店','岩手県北上市藤沢20地割36番地1'),
'03_3108':('3','DCM 盛南店','岩手県盛岡市向中野7-16-771F'),
'03_3206':('13b','DCM 八王子みなみ野店','東京都八王子市みなみ野一丁目3番1'),
'03_3208':('8','DCM 鹿嶋店','茨城県鹿嶋市宮中2002'),
'03_4202':('11','DCM 東鷲宮店','埼玉県久喜市桜田2-6-1'),
'03_4203':('11','DCM さいたま蓮沼店','埼玉県さいたま市見沼区大字蓮沼1406番地1'),
'03_4302':('13a','DCM 大井競馬場前店','東京都品川区勝島1丁目6-16'),
'12_0487':('13b','DCM 稲城押立店','東京都稲城市押立1777-1'),
'13_0297':('12','DCM 新船橋店','千葉県船橋市山手1-2-7'),
'13_0304':('13b','DCM 唐木田店','東京都多摩市唐木田1-3'),
}
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('nameplate:')]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 def source(k):
  m=json.loads((src/(k+'.json')).read_text());p=src/(k+'.html');assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
  sid='nameplate:'+k
  if sid not in sources:
   s=dict(id=sid,url=m['url'],title=m['title'].strip(),checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_public_page_reviewed')
   sources[sid]=s;d['sources'].append(s)
  return sid
 def text(k):return (src/(k+'.txt')).read_text()
 def add(i,svc,sid,fields,scope=COMMON,line=None):
  assert svc in stores[i]['listings'] and sid in sources
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=line,source_page=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
 mh=source('mhs');faq=source('mhs_faq');feature=source('d_nameplate_feature');inst=source('d_nameplate_install')
 assert '表札シミュレーション' in text('d_nameplate_feature')
 for t in ('株式会社 丸三タカギが運営','校正番号と商品記号','有効期限は4週間','デザインが他のデザインや表札の柄と重なっている'):
  assert t in text('mhs')
 for t in ('3案まで無料','税込1,100円','￥550(税込)','4箇所まで','土・日・祝日を省いた実稼働日','オプション商品(別売り)'):
  assert t in text('mhs_faq'),t
 assert '当社購入品に限ります' in text('d_nameplate_install') and '15,000円（税込）' in text('d_nameplate_install')
 # Verify the linked simulator from the previously captured official DCM service.
 old=Path('/tmp/gap-research/d_nameplate.html')
 assert any(a.get('href')==sources[mh]['url'] for a in html.parse(str(old)).xpath('//a[contains(.,"表札シミュレーション")]'))
 linked=[];installed=[]
 for i,s in stores.items():
  if s['chain_key']!='dcm' or 'nameplate_making' not in s['listings']:continue
  linked.append(i)
  add(i,'nameplate_making',mh,{'provider':'DCM公式の表札サービスから案内するシミュレーターは株式会社丸三タカギ運営。個店が同社の全商品を販売するとは断定しない。','worker':'DCMの公開案内にあるデザインは利用者自身で作成し、取扱店サービスカウンターで注文する方式。店頭で即時製作するかは未確認。','bring_items':'製品記号と校正番号（PDF出力も可）をサービスカウンターへ提示。保存したデザインの有効期限は4週間。','procedure':'完成画面で商品記号・校正番号を控え、4週間以内に取扱店へ注文。実際の色・影・文字形は異なる場合があり製作前校正推奨。','prohibited':'文字や模様が重なるデザインは正しく製作できない場合。シミュレーション表示は現物の色・陰影の保証ではない。'})
  if 'living_support' in s['listings']:
   add(i,'nameplate_making',inst,{'combination':'店舗に住まいるヘルパー掲載があり、DCM共通案内には表札の訪問取付・交換もある。当社購入品限定、工事は別途相談・料金、個店地域の可否は未確認。'})
   add(i,'living_support',inst,{'eligible_user':'表札の取付交換の例では、賃貸で管理会社承認が必要な場合は承認済が条件。','combination':'DCM購入表札の貼付け・既設剥がし交換の訪問工事。標準貼付け工賃8,000円、剥がし貼付け15,000円、既設品処分1,500円（全て税込・商品別）。ねじ穴を開けられる場所か確認、下地損傷や追加費用あり。'})
   installed.append(i)
 matches=[]
 for n,(code,name,addr) in MATCH.items():
  i='dcm:'+n;k='dealer_'+code;root=html.parse(str(src/(k+'.html')))
  els=[e for e in root.xpath('//h3[@class="heading05"]') if norm(e.text or '')==norm(name)]
  assert len(els)==1 and norm(addr) in norm(els[0].getparent().text_content()),i
  e=els[0];badge=e.xpath('string(./span[@class="mark"])').strip();assert badge in ('GRAND','EDGE'),(i,badge)
  # All addresses above were manually cross-checked against the listing-snapshot municipal lot.
  sid=source(k);note='（リフォーム岡山店名で同一所在地掲載）' if n=='02_4507' else ''
  add(i,'nameplate_making',sid,{'provider':'丸三タカギ公式取扱店舗一覧に当該店舗名・所在地一致'+note+'。'+badge+'区分の取扱案内。すべてのカタログ品・在庫・実際の受付は別確認。'},EXACT,e.sourceline)
  add(i,'nameplate_making',faq,{'fee':'丸三タカギ公式のレイアウト作成は3案まで無料、4案目以降1案税込1,100円。対象品の貫通穴開け（4か所まで）は税込550円追加のメーカー案内。個店販売価格・最終見積は未確認。','fee_scope':'丸三タカギ製品の校正・対象品加工のメーカー条件。接着剤・両面テープ別売。色数を増やさないワンポイント追加などは無料の案内、実際の店頭価格・総額は別。','quantities':'メーカーの校正無料上限3案、4案目以降有料。サイズ変更可能商品の対象品のみ、貫通穴開け4か所まで。','purchase_condition':'カタログのシミュレーション対応QR掲載商品が対象。サイズ変更は対応を明示した型番のみ、シミュレーター自体のサイズ変更不可。','procedure':'メーカー納期はカタログ商品別の実稼働日（土日祝除く）、特注は問い合わせ。旧字は新字で仮入力し販売店で旧字差替え依頼。','prohibited':'廃番商品は製作不可、サイズ変更非対応品・書体制限あり。貫通穴開けの可否は対象商品ごと確認。','equipment':'メーカーのカタログ・施工動画で取付方法を確認できる。接着剤等は別売、店頭展示の個別型番は未確認。'},PROVIDER)
  matches.append(i)
 # A named match with differing address is not a verified dealer.
 conflicts={'dcm:01_0305':'公式取扱店の杢座28番地とDCM現行の杢左28番地の表記差','dcm:02_4562':'取扱店の東大和町2-14-1とDCM現行2丁目12-12の所在地差','dcm:03_3207':'取扱店の旧壱丁目字上原397とDCM現行壱丁目北29番地16の所在地差'}
 for i in conflicts:assert i in linked and i not in matches
 d['nameplate_maker_review']={'linked_stores':linked,'matched_dealers':matches,'installation_candidates':installed,'address_conflicts':conflicts,'unmatched_stores':[i for i in linked if i not in matches and i not in conflicts]}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print({k:len(v) for k,v in d['nameplate_maker_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]))

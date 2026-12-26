"""Exact manufacturer directory + limited purchased-product warranty; rare services reviewed."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='manufacturer_rare_20261226'
DIRECT='store_specific_official_directory'
COMMON='provider_policy_for_verified_store'
def main(src,hosts):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[r for r in d['sources'] if not r['id'].startswith('mrare:')]
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 stores={r['store_id']:r for r in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or ''))
 def addr(s):return re.sub('-+','-',re.sub('丁目|番地|番|号|[―ー−‐]','-',norm(s).translate(str.maketrans('一二三四五六七八九','123456789')))).strip('-')
 def phone(s):return re.sub(r'\D','',norm(s))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html',title=None):
  s=json.loads((src/(k+('.meta.json' if ext=='json' else '.json'))).read_text());raw=(src/(k+'.'+ext)).read_bytes()
  assert s['status']==200 and s['sha256']==hashlib.sha256(raw).hexdigest()
  sid='mrare:'+k;d['sources'].append({'id':sid,'url':s['url'],'title':title or s.get('title',k),'sha256':s['sha256'],'checked_jst':s['checked_jst'][:10],'retrieval':{'json':'official_directory_response_reviewed','pdf':'direct_official_pdf_reviewed','html':'direct_official_public_page_reviewed'}[ext]})
  return sid
 def add(i,svc,source,fields,scope=COMMON,page=None):
  assert (i,svc) in matrix
  d['records'].append({'store_id':i,'service_id':svc,'source_id':source,'fields':[{'field':k,'value':v,'scope':scope,'source_id':source,'source_line':None,'source_page':page} for k,v in fields.items()],'price_examples':[],'status':STATUS})
 def host_text(i):
  return html.parse(str(hosts/(i.replace(':','-')+'.html')))
 def host_phones(i):
  return {phone(a.get('href')[4:]) for a in host_text(i).xpath('//a[starts-with(@href,"tel:")]') if re.fullmatch('tel:[0-9-]+',a.get('href'))}
 # Rare certificate photo: search old Daiki brand, match exact store name, address and phone.
 me=source('me_daiki','json','ME Group Japan公式設置名検索（ダイキ・旧屋号）')
 user=source('photo_me_user');bus=source('photo_me_business')
 assert '自動証明写真機' in txt('photo_me_user') and '証明写真サイズ一覧' in txt('photo_me_user') and '当社コールセンター' in txt('photo_me_business')
 me_rows=json.loads((src/'me_daiki.json').read_text());photos=[]
 for i,old,expected,ph,host in [('dcm:02_4453','ダイキ南生駒店','生駒市小瀬町88','0743-76-1188','dcm_minami'),('dcm:02_4562','ダイキone下関店','下関市東大和町2-12-12','0832-61-4466','dcm_shimonoseki')]:
  matches=[r for r in me_rows if norm(r['LocNmKanji']).lower()==old.lower()];assert len(matches)==1
  r=matches[0];assert addr(r['Address'])==addr(expected) and phone(r['TelNo'])==phone(ph) and r['MachineType']=='S' and r['MachServ']=='美肌'
  assert phone(ph) in host_phones(i) and addr(stores[i]['address'])==addr(stores[i]['prefecture']+expected)
  assert '証明写真' in txt(host)
  hs=source(host)
  add(i,'certificate_photo',me,{'provider':'ME Group Japan Photo ME設置検索の旧屋号「'+r['LocNmKanji']+'」とDCM現行の所在地・電話一致。現在の稼働は別確認。','equipment':'Photo ME公式検索の機器区分S・美肌表示。型番・データ出力・マイナンバー機能の可否は未確認。'},DIRECT)
  add(i,'certificate_photo',user,{'worker':'提供者の自動証明写真機で利用者自身が撮影する方式。','quantities':'Photo ME共通の参考サイズ例は履歴書40×30mm・6枚、免許30×25mm・3枚、45×35mm・4枚等。機種によって異なる。実際の選択肢・料金は機器表示を確認。'},COMMON)
  photos.append(i)
 # Manufacturer directory is NOT designation as an all-customer support shop.
 pd=source('pana_shoplist','json','パナソニック公式販売店検索データ（個店照合）')
 loc=source('panasonic_locator');w=source('pana_warranty');bat=source('pana_battery')
 assert 'その自転車の保証修理を含めお客様のアフターサポートの窓口' in txt('panasonic_locator')
 assert 'お買い求めいただいた販売店にて無料で修理' in txt('pana_warranty') and '車両と保証書の内容を確認' in txt('pana_warranty')
 assert 'ご購入時に付属する保証書が必要' in txt('pana_warranty') and '満充電回数700回以内' in txt('pana_warranty')
 rows=json.loads((src/'pana_shoplist.json').read_text());matches=[];excluded=[];eshop_matches=[]
 for i,s in stores.items():
  if (i,'bike_repair') not in matrix:continue
  phs=host_phones(i)
  brand=('DCM','ＤＣＭ','ホーマック','カーマ','ダイキ','ケーヨー') if s['chain_key']=='dcm' else ('コーナン',)
  candidates=[r for r in rows if r['HBIFADRA']==s['prefecture'] and any(x in r['HBIFNAMA'] for x in brand) and addr(r['HBIFADRA']+r['HBIFADRB']+r['HBIFADRC'])==addr(s['address'])]
  if not candidates:continue
  verified=[r for r in candidates if phone(r['HBIFTELN']) in phs]
  alt=None
  if not verified and i in ('kohnan:221','kohnan:234','kohnan:76','kohnan:78'):
   ek='eshop_'+i.split(':')[1];et=txt(ek)
   assert norm(s['official_name'].replace('コーナン','')) in norm(et) and norm(s['address']) in norm(et)
   verified=[r for r in candidates if r['HBIFTELN'] in et]
   if len(verified)==1:
    alt=source(ek);eshop_matches.append(i)
  if len(verified)!=1:
   excluded.append(i);continue
  r=verified[0];assert r['HBIFRPSK']=='0' # separate repair/support designation is not established
  matches.append(i)
  add(i,'bike_repair',pd,{'provider':'メーカー公式販売店データ「'+norm(r['HBIFNAMA'])+'」と現行店舗の名称・所在地・電話を照合。購入店としての保証修理窓口の根拠。修理・サポート店の指定、他店購入車修理、当日作業はこの掲載から確認できない。'},DIRECT)
  if alt:
   add(i,'bike_repair',alt,{'provider':'同じ所在地・店名のコーナン公式eショップ店舗詳細にメーカー側掲載電話番号を確認。現行本体店舗ページの案内電話とは異なる番号であり、修理直通番号を示すものではない。'},DIRECT)
  caveat='当店で購入したパナソニック電動アシスト自転車のメーカー製品保証に限る。通常の有料簡易修理・他店購入車・現場作業の条件とは別。'
  add(i,'bike_repair',w,{
    'eligible_user':caveat+' 保証期間中に適正使用で品質不良・欠陥が発生した購入者が対象。',
    'purchase_condition':caveat+' 公式メーカー案内は購入した販売店が窓口。',
    'fee':caveat+' 保証対象となる品質不良・欠陥の修理は無料。保証対象かどうかは車両と保証書で販売店が判断。',
    'fee_scope':caveat+' 保証内の修理費用と一般工賃は別。保証外費用・納期は個別確認。',
    'procedure':caveat+' 購入販売店へ車両・購入時の保証書を提示し、保証対象か確認を依頼。',
    'bring_items':caveat+' 車両と購入時に付属する保証書。',
    'quantities':caveat+' バッテリーは購入から2年以内、満充電700回以内で初期容量50％以下が保証基準。商品登録で2年から3年へ延長する制度あり。対象モデル等は保証書確認。'
  },COMMON)
 # opening release for a genuinely specialist branch, current store terms remain controlling.
 so=source('soka_release','pdf','コーナン草加Cycle Plaza館オープンのお知らせ（2025-03-31）')
 assert '自転車整備士常駐店舗として、即日修理(一部例外有り)にも対応' in txt('soka_release') and 'https://map.hc-kohnan.com/shop/820' in txt('soka_release')
 assert '整備士不在の場合や修理内容により、即時対応できない場合' in txt('soka_cycle')
 add('kohnan:820','bike_repair',so,{'worker':'2025年開店リリースで整備士常駐のサイクル強化型店舗と案内。現在の個別担当・在店は要確認。','same_day':'開店時は即日修理（一部例外）対応と明示。現行店舗案内は整備士不在・修理内容により即時対応不可の場合あり。即日を保証しない。','provider':'公式開店告知上、コーナン商事運営のサイクル強化型店舗（スーパーバリュー草加店内）。現在も店舗公式ページが自転車簡易修理を掲載。'},DIRECT,page=1)
 # Garden: direct official service page explicitly limits seasonal availability and price-size tiers.
 g=source('garden_service')
 gt=txt('garden_service')
 assert '当店では購入者への植え替えサービスを有料' in gt and '夏季/冬季期間' in gt and '詳しくは店舗にてご確認下さい' in gt and '11号鉢以上' in gt
 add('kohnan:804','plant_repotting',g,{'eligible_user':'当店で植物・鉢を購入した利用者向け。持込植物・鉢は対応しないと明記。','prohibited':'夏季・冬季は植物への負担を理由に一時休止、実施時期は気温により変動。持ち込みの植物・鉢は不可。','procedure':'季節・気温により休止するため購入する前に当店で実施状況、対象の植物・鉢を確認。','quantities':'税込料金は鉢サイズ別：3号まで600円、6号まで1,000円、9号まで2,000円、10号まで3,000円、11号鉢以上4,000円。数量上限・まとめ依頼は未確認。','provider':'gardens umekita公式の当店購入者向け植え替えサービス。作業担当者・実際の納期は未確認。'},DIRECT)
 # Chain's explicit self-wash scope only, do NOT infer grooming operator, price or conditions.
 k=source('kohnan_services');assert '店舗の設備を使って、お客様のペットの洗浄ができます' in txt('kohnan_services')
 selfwash=[]
 for i,r in matrix:
  if r!='pet_self_wash' or i in ('kohnan:36','kohnan:229'):continue
  assert 'ペットセルフウォッシュ' in host_text(i).xpath('string(//body)')
  add(i,'pet_self_wash',k,{'eligible_user':'コーナン公式のセルフウォッシュ案内は利用者自身のペットの洗浄用。犬種・猫等の種類、他店購入・予防接種・年齢等の個店条件は未確認。'},'chain_policy_for_listed_service')
  selfwash.append(i)
 d['manufacturer_rare_review']={'photo_old_brand_ids':photos,'panasonic_warranty_store_ids':matches,'panasonic_address_without_matching_host_phone':excluded,'panasonic_eshop_phone_matches':eshop_matches,'selfwash_store_ids':selfwash,'garden_id':'kohnan:804','soka_cycle_id':'kohnan:820'}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print({k:len(v) if isinstance(v,list) else v for k,v in d['manufacturer_rare_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

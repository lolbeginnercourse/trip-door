"""Store opening interview and registered provider corroboration; dated details never current guarantees."""
import hashlib,json,sys,unicodedata as ud
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
P='kh55:';STATUS='kutchan_hachioji_provider_20261226'
EXT='third_party_store_reference_not_official';EXACT='store_specific_provider_reviewed';LIMIT='provider_policy_for_verified_store'
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('kutchan_hachioji_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 m={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 stores={r['store_id']:r for r in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 new=set();known=set()
 def src(k,*terms,kind):
  t=ud.normalize('NFKC',(base/(k+'.txt')).read_text())
  assert all(ud.normalize('NFKC',a) in t for a in terms),(k,terms)
  md=json.loads((base/(k+'.json')).read_text());assert md['status']==200 and hashlib.sha256((base/(k+'.html')).read_bytes()).hexdigest()==md['sha256']
  title=md['title']
  if k.startswith('hachi_pet') or k=='hachi_store':title={'hachi_store':'PCP八王子みなみ野店の提供者掲載ページ','hachi_pet_current':'PCP八王子みなみ野店の2026年掲載商品・店舗プロフィール'}[k]
  sid=P+k;d['sources'].append(dict(id=sid,url=md['url'],title=title,sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=kind));return sid
 def add(i,s,sid,fields,scope=EXT):
  r=m[i,s];assert s in stores[i]['listings']
  for f in fields:
   key=(i,s,f);(new if f in r['unknown_fields'] or key in prior else known).add(key)
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=f,value=v,scope=scope,source_id=sid) for f,v in fields.items()],price_examples=[],status=STATUS))
 # Same relocated address and shop telephone. A 2015 quoted company interview is historical,
 # not an assertion that the winter sports service or staff assistance still exists.
 k='dcm:03_0706'
 kh=src('kutchan_host','倶知安町字高砂91-21','0136-23-1496','セルフみんなの工作室','（お申込不要）','マイスター工房',kind='direct_official_public_page_reviewed')
 ni=src('kutchan_interview','2015年 11月 26日','総務課長','カスタムオーダー','いつでも使用できる','2台のスキー、スノーボードワックス掛けのブース','高砂91-21','0136-23-1496',kind='direct_local_business_dated_store_management_interview')
 nr=src('kutchan_news','倶知安店','マイスター工房',kind='direct_local_trade_press_dated_opening_report')
 add(k,'staff_wood_processing_workshop',ni,{'purchase_condition':'2015/11/26の移転開店当日、DCM総務担当者への現地取材は店頭購入木材のカスタムオーダーを紹介。現行公式同住所店もマイスター工房を掲載。現在の加工対象材・持込可否・費用は要確認。'})
 add(k,'self_workshop',ni,{'same_day':'2015/11/26の移転開店取材では無料開放の工作室を随時利用できる案内。現行同住所店もセルフ型・申込不要の掲載がある。現在の利用枠・時間・事前予約の有無、スキー台の存続は別確認。','quantities':'2015年開店時の独立取材ではスキー・スノーボードのワックス掛け用ブース2台を紹介。現在の台数・使用時間・貸出機材・作業可否は未確認。通常の木工作業人数の上限には転用しない。','equipment':'2015年の開店時取材：備付け工作工具、ワックス用ブース2台を当時案内。現行公式は購入材加工のセルフ型を掲載、ウィンタースポーツ設備の現存は確認できない。','worker':'2015年の開店時取材では工作の利用者が工具の使い方等を専任者に質問できた。当時の案内であり現行の常駐・指導・スタッフ代行を保証しない。'})
 # Individual association record and directly authored current shop profile.
 # Current host license supersedes old license numbers and expired records.
 i='dcm:03_3206'
 hh=src('hachi_host','25東京都保第101451号','2031/4/17','有限会社ユーフォリア','0426-32-2266','トリミング、ペットホテル',kind='direct_official_public_page_reviewed')
 ha=src('hachi_assoc','犬美容・猫美容・ホテル','042-632-2266','20東京都保第101451号','2026/04/17',kind='direct_professional_association_dated_member_profile')
 hs=src('hachi_store','2026.12.24','2017.5.6','ワンちゃん１匹仕上げられる方','042-632-2266','チャットでお問い合わせ','メールでお問い合わせ',kind='direct_provider_authored_marketplace_profile_with_dated_posts')
 hp=src('hachi_pet_current','2026.12.24','有限会社　ユーフォリア','20東京都保第101451号','トリミング','ホテル','042-632-2266',kind='direct_provider_authored_current_listing_and_shop_profile')
 hd=src('hachi_dogbeauty','2015/09/17','ガラス張りの美容部屋','042-632-2266','販売102127.保管102128',kind='direct_dated_salon_profile_registration_discrepancy')
 for s in ('pet_grooming','pet_hotel'):
  add(i,s,hh,{'provider':'現在のDCM個店の保管登録25東京都保第101451号（期限2031/4/17）、有限会社ユーフォリア。店住所と電話042-632-2266は独立協会と店舗投稿プロフィールにも一致。外部の20東京都保表記は更新前、ドッグビューティーの異なる登録番号を現行の根拠としない。'},EXACT)
 add(i,'pet_grooming',ha,{'eligible_user':'全国ペット協会の同名・同所在地・電話一致の登録店情報に犬美容・猫美容を明記。協会登録の期限表記は更新前だが、現行DCMの同提供者・同番号更新と美容掲載、2026年12月24日更新の店投稿を照合。猫カット・犬種・年齢・接種の現行受付条件は要確認。'},EXT)
 add(i,'pet_grooming',hs,{'worker':'店舗名義プロフィールの2017/5/6のトリマー募集では犬1頭を仕上げられる経験者を歓迎。当時の採用要件であり現行の担当者の人数・在籍資格・指名可否は未確認。2026年12月の生体更新日を求人日と混同しない。'})
 add(i,'pet_grooming',hd,{'equipment':'2015/9/17更新の同電話・同所在地のサロン紹介にはガラス張りの美容室と見学例。掲載登録番号が現行のDCM記載と異なるため、歴史的設備の参考だけとし現行設備・見学可否・予約要否を保証しない。'})
 add(i,'pet_hotel',hs,{'procedure':'現行提供者の2026年12月更新店舗プロフィールに一般問い合わせ（電話・メール・ログイン後チャット）の窓口。現行DCM個店の同電話とホテル掲載を照合。宿泊予約がメールやチャットで成立すること、空き、預入手続の詳細は未確認。'},LIMIT)
 d['kutchan_hachioji_review']=dict(new_keys=sorted(new),known_field_updates=len(known-new),source_ids=[kh,ni,nr,hh,ha,hs,hp,hd],notes='古い運営情報と現行公式を区別。倶知安ブース現存・現行台数不明、八王子旧登録・営業時間・無予約を現行条件に転用せず。')
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new),'known',len(known-new))
if __name__=='__main__':main(Path(sys.argv[1]))

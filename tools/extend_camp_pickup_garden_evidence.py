"""Explicit CAMP DEPOT item-specific pickup checks and confirmed garden routes."""
import json,hashlib,re,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from collections import Counter
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';SRC=Path('/tmp/gap20')
STATUS='camp_pickup_garden_20261226';P='cpg:'
DIRECT='store_specific_provider_reviewed';DIRECTORY='store_specific_official_directory';COMMON='chain_policy_for_listed_service';BRAND='brand_common_store_candidates';LIMIT='provider_policy_for_verified_store'
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or '')).replace('ヶ','ケ')
def addressnorm(s):
 return re.sub(r'(番地の|番地|丁目|丁|番|号|[-−ー‐]|の|\s)','',norm(s).translate(str.maketrans('一二三四五六七八九','123456789')))
def main():
 d=json.loads(FILE.read_text());previous={(r['store_id'],r['service_id'],f['field']) for r in d['records'] if r.get('status')==STATUS for f in r['fields']}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[r for r in d['sources'] if not r['id'].startswith(P)]
 sources={r['id']:r for r in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 counts=Counter()
 def source(k,ext='html',retrieval='direct_official_public_page_reviewed'):
  sid=P+k
  if sid not in sources:
   m=json.loads((SRC/(k+'.json')).read_text());raw=(SRC/(k+'.'+ext)).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':retrieval};d['sources'].append(v);sources[sid]=v
  return sid
 def txt(k):return (SRC/(k+'.txt')).read_text()
 def add(i,svc,sid,fields,scope=DIRECT,supplement=()):
  assert (i,svc) in matrix and sid in sources,(i,svc,sid)
  r=matrix[i,svc]
  fs=[{'field':k,'value':v,'scope':scope,'source_id':sid,'source_page':None,'source_line':None} for k,v in fields.items() if k in r['unknown_fields'] or (i,svc,k) in previous or k in supplement]
  if fs:
   d['records'].append({'store_id':i,'service_id':svc,'source_id':sid,'fields':fs,'price_examples':[],'status':STATUS})
   for f in fs:
    if f['field'] not in supplement:counts[f['field']]+=1
 # Read-only public store selection + corresponding product stock check. Do not treat stock as reservation.
 lookup=source('camp_search','raw','direct_official_public_store_selection_json')
 listing=json.loads((SRC/'camp_search.decoded.json').read_text())['searchName']['items']
 camp={int(x['urlcode']):x for x in listing if x.get('store')};assert set(camp)=={571,573,574,575,576,690,691,692}
 selected={571:1,574:2,575:4,576:2,690:2,691:5,692:4}
 pick=source('pickup');order=source('order');delivery=source('delivery');manu=source('manufacturer')
 assert 'キャンプデポの店舗でも店舗受取が可能' in txt('pickup') and '会員登録' in txt('pickup') and '準備完了メール' in txt('pickup')
 assert 'キャンプデポ店舗受取のみ' in txt('order') and '通常配送注文についてはお受けできません' in txt('order')
 assert 'キャンプデポ' in txt('delivery') and '店頭商品準備にはご注文から2日～10日程度' in txt('delivery') and '店舗受取なら金額に関わらず送料無料' in txt('delivery')
 assert '対象商品以外を合わせてご注文の場合、全ての商品が揃ってから' in txt('manufacturer')
 positive={}
 svc='store_pickup_order'
 for n,j in selected.items():
  i='kohnan:'+str(n);ec=source('ec_'+str(n));page=source('k_'+str(n));prod=source('camp_product'+str(j));api=source('camp_stock'+str(j),'raw','direct_official_public_product_store_selection_json')
  s=camp[n];assert s['dealer_type']=='CD' and s['name'] in txt('ec_'+str(n))
  assert addressnorm(stores[i]['address']) in addressnorm(s['address']) or (n==574 and '衣川37番10号' in s['address'])
  assert addressnorm(stores[i]['address']) in addressnorm(txt('ec_'+str(n))) or (n==574 and '衣川37番10号' in txt('ec_'+str(n)))
  sku=next(x['janCd'] for x in json.loads((SRC/f'camp_stock{j}.decoded.json').read_text())['sumZaikoJohoList'] if x['tenpoCd']==s['store'] and x['isCartOk'])
  assert sku in sources[prod]['url'] and ('キャンプデポ店舗受取のみ' in txt('camp_product'+str(j)) or 'キャンプデポ店舗受取可' in txt('camp_product'+str(j)))
  positive[i]={'store_code':s['store'],'sample_jan':sku,'product_source_id':prod,'api_source_id':api,'directory_source_id':ec,'checked_jst':sources[api]['checked_jst']}
  add(i,svc,api,{'purchase_condition':f'2026-12-26の商品別公式受取選択情報で当店コード{s["store"]}・JAN {sku} が選択可能と確認。キャンプデポ対象品に限る1商品例。現在の在庫・注文成立は保証しない。'},DIRECT,supplement=('purchase_condition',))
  add(i,svc,ec,{'provider':'コーナンeショップ公式店舗詳細にCAMP DEPOT個店名、所在地、店頭で従業員に声がけする受取場所の案内。商品別の受取可否は個別確認。','worker':'eショップ個店の受取場所案内は従業員へ声がけ。自動ロッカー受取を保証しない。'},DIRECTORY)
  add(i,svc,pick,{'eligible_user':'公式店舗受取共通手順はeショップ会員登録（受取のみ簡易登録可）。原則本人、代理人は注文コメントか受取店舗へ連絡。キャンプデポ対象マークの商品に限る。','reservation':'キャンプデポ対応マークの商品をオンライン注文し、受取店舗指定・準備完了メール待ち。店頭取置のみとは別。','procedure':'対象マークの商品・店舗指定→会員注文→準備完了メール後に指定店舗のスタッフへ提示。対象外商品・個店選択は注文前に確認。','bring_items':'準備完了メール・ET受注番号・購入履歴のいずれかを提示する共通手順。'},LIMIT)
  add(i,svc,delivery,{'fee':'公式店舗受取案内の基本送料は無料。商品代・追加費用は注文画面確認。','fee_scope':'店舗受取の送料無料（商品代は別）。キャンプデポ専用商品は通常宅配対象外。','same_day':'キャンプデポ店舗受取のみマークは準備2～10日程度、10日超の場合あり。当日受取保証なし。'},LIMIT)
  add(i,svc,order,{'prohibited':'キャンプデポ店舗受取のみ商品はHC・HS・PRO・WORK&TOOLでの受取、お取り寄せ、eショップ通常配送不可。受取可マークは宅配選択可能。'},LIMIT,supplement=('prohibited',))
  add(i,svc,manu,{'combination':'メーカー直送店舗受取対象品と他の対象商品を混ぜて注文すると全品が揃ってから案内。メーカー直送とキャンプデポ専用商品は別条件、個店の商品取扱は確認。'},BRAND)
  add(i,svc,page,{'service_hours':'公式個店の営業日・営業時間内が受取の目安。準備完了メールの受取場所・時刻、閉店前受付、特別営業時間を確認。'},DIRECTORY)
 # Official closure is a separate status, not a numerical gap workaround.
 close=source('ayagawa_close');assert '2027年1月24日（日）' in txt('ayagawa_close') and '先行して終了' in txt('ayagawa_close') and 'shop/573' in txt('ayagawa_close')
 assert '2027年1月24日(日)' in txt('k_573')
 n='kohnan:573';sid=source('ec_573')
 add(n,svc,sid,{'provider':'コーナンeショップ店舗詳細は綾川店を掲載するが、別の公式閉店告知により店舗受取サービスは先行終了する。現時点の新規受付は要確認。'},DIRECTORY)
 add(n,svc,close,{'prohibited':'2026-12-24の公式告知：CAMP DEPOT綾川店は2027-01-24閉店、店舗受取は先行終了。先行終了の具体日は明示なし。新規受付を保証しない。','service_hours':'2027-01-24閉店、店舗受取はそれより前に終了と告知。具体停止日・最終時刻は未公表のため個店に確認。','procedure':'公式告知による閉店後の問い合わせ先はホームセンター上天神中央通店。綾川店で現行の注文・受取が可能とは確認していない。'},DIRECTORY,supplement=('prohibited',))
 negative=[]
 for j in range(1,11):
  sid=source('camp_stock'+str(j),'raw','direct_official_public_product_store_selection_json')
  r=next(x for x in json.loads((SRC/f'camp_stock{j}.decoded.json').read_text())['sumZaikoJohoList'] if x['tenpoCd']=='0573')
  assert not r['isCartOk'] and r['sumSoteiZaikoSu']=='サービス対象外'
  negative.append(sid)
  add(n,svc,sid,{'purchase_condition':f'2026-12-26 商品別公式照会で綾川店の対象JAN {r["janCd"]} はサービス対象外。商品限定の結果で、先行停止の具体日を決める根拠ではない。'},DIRECT,supplement=('purchase_condition',))
 # Normal outlets with previously missing provider. Official EC directory gives specific desk names.
 directory=source('ec_list');h=html.parse(str(SRC/'ec_list.html'))
 normal=[183,264,331,335,355,356,361,371,382,504,519,644,804]
 for j in normal:
  i='kohnan:'+str(j);sid=source('ec_'+str(j));t=txt('ec_'+str(j));ll=t.splitlines()
  a=next(a for a in h.xpath('//a[@href]') if a.get('href','').rstrip('/').endswith('/o'+str(j)))
  loc=ll[ll.index('住所')+2];assert 'カウンター' in loc and (addressnorm(stores[i]['address']) in addressnorm(loc) or addressnorm(loc.split('サービスカウンター')[0]) in addressnorm(stores[i]['address']) or j==804 and '大深町' in loc and '6番38号' in norm(loc)),(j,loc,stores[i]['address'])
  assert addressnorm(stores[i]['address']) in addressnorm(a.text_content()) or (j==804 and '大深町' in a.text_content() and '6番38号' in norm(a.text_content())),j
  tel=ll[ll.index('電話番号')+1]
  add(i,svc,sid,{'provider':f'コーナンeショップ公式の当店詳細と店舗一覧でID {j}・住所照合。受取場所案内：{loc}。窓口電話{tel}。実際の対象商品・準備完了メールを確認。'},DIRECTORY)
 # Small store dedicated guide applies to Hachioji Octore only, not every small/HS store.
 small=source('small');t=txt('small')
 assert 'お受取店舗（八王子オクトーレ店）' in t and '15万円未満（税込）' in t and 'お受取店舗でのお支払い' in t
 add('kohnan:361',svc,small,{'prohibited':'八王子オクトーレ店指定の小型店舗受取案内では1注文税込15万円未満、受取先1店。受取対象外商品と一緒の注文では受取選択不可。14日超は取消。通常店30万円の条件より当店専用案内を優先。','fee_scope':'八王子オクトーレ店指定の小型店案内は店舗受取送料無料・商品代別、お受取店舗で支払。一般店のネット事前決済案内より当店専用案内を優先。','quantities':'八王子オクトーレ店指定の案内は1注文税込15万円未満、1店舗。準備2～10日、連絡から14日以内。','combination':'八王子オクトーレ店の専用案内：受取対象品と対象外品を同時購入すると店舗受取は選択不可。対象外商品は宅配注文を別に確認。'},DIRECT,supplement=('prohibited','fee_scope','quantities'))
 # DCM gardening service provides specific evidence for the confirmed garden-work route.
 sidg=source('garden');sidm=source('garden_menu')
 assert '住まいるヘルパー' in txt('garden_menu') and '芝刈り機による作業' in txt('garden') and '草刈り機による作業' in txt('garden')
 assert '店舗でご購入いただいた植木をご自宅まで配送し、植栽' in txt('garden') and '当社指定の施工担当者が訪問し作業' in txt('garden')
 assert '受付時間／9:00～18:00' in txt('garden')
 garden=[]
 for i,s in stores.items():
  if s['chain_key']!='dcm':continue
  name=norm(s['official_name'])
  hits=[f.stem for f in SRC.glob('garden_dir*.txt') if any(norm(t)==name or (i=='dcm:03_4302' and norm(t)==name+'本館') for t in f.read_text().splitlines())]
  if not hits:continue
  assert len(hits)==1,(i,hits)
  sd=source(hits[0]);garden.append(i)
  add(i,'living_support',sd,{'provider':'DCMの庭木剪定受付可能店舗の地域別公式一覧に当店名掲載（大井競馬場前は本館指定）。工事担当は別途見積、すべての訪問地域の対応を保証しない。'},DIRECTORY,supplement=('provider',))
  add(i,'living_support',sidg,{'equipment':'対象店の庭木・庭の手入れメニューは芝刈り機・草刈り機を用いる作業を明記。スタッフ訪問作業の機材であり、利用者に貸出する設備や店内常備・機種ではない。'},COMMON)
  if (i,'product_delivery') in matrix:
   add(i,'product_delivery',sidg,{'carry_in':'庭木手入れの限定経路では当店購入植木をご自宅へ配送・植栽（時期に適さない場合は断る）。自己所有の植木や一般持込品の配送可否は未確認。','reservation':'植木配送・植栽を含む庭木手入れは相談後、指定担当者と現地見積日時を調整し、契約後に作業日時を相談。一般商品の配送予約とは別。','worker':'植木配送と植栽を一体で受ける庭木手入れでは、指定施工担当者が訪問して作業。物流配送だけの担当者・法人は未確認。','service_hours':'植木配送・植栽を含む庭木手入れの相談窓口0120-178-053、9～18時（年末年始除く）。配達時刻や一般配送の最終受付は別。','combination':'店舗購入植木を自宅まで配送し植栽する一体サービス（見積、季節・地域・現場条件による）。一般商品配送とは区別。'},COMMON)
 assert len(garden)==26
 d['camp_pickup_garden_review']={'verified_camp_products':positive,'ayagawa_notice':{'store_id':n,'source_id':close,'notice_date_jst':'2026-12-24','closing_date_jst':'2027-01-24','confirmed_unavailable_from_jst':'2027-01-25','pickup_stop_date_jst':None,'tested_sample_source_ids':negative,'notice':'2026年12月24日公式告知：2027年1月24日閉店、店舗受取は先行終了（具体停止日は未公表）。12月26日確認の10商品は全てサービス対象外。新規受付の可否は確認要。閉店後の問い合わせ先は上天神中央通店。'},'standard_pickup_provider_ids':['kohnan:'+str(j) for j in normal],'garden_directory_ids':garden,'field_additions':dict(counts)}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('positive',len(positive),'garden',len(garden),'count',dict(counts))
if __name__=='__main__':main()

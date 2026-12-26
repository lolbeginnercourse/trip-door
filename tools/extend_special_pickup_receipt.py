"""Product-specific CAMP DEPOT BBQ pickup and receipt exceptions, with store scopes."""
import json,hashlib,re,unicodedata,sys
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
P='spr:';STATUS='special_pickup_receipt_20261226';C='chain_policy_for_listed_service';LIMIT='provider_policy_for_verified_store';EXACT='store_specific_provider_reviewed'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html',kind='direct_official_public_page_reviewed'):
  sid=P+k
  if sid not in sources:
   m=json.loads((src/(k+'.json')).read_text());raw=(src/(k+'.'+ext)).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,sid,fields,scope):
  assert (i,'store_pickup_order') in matrix and sid in sources
  d['records'].append(dict(store_id=i,service_id='store_pickup_order',source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('ヶ','ケ')
 def addr(s):return re.sub(r'(番地の|番地|丁目|丁|番|号|[-−ー‐]|の|大字|字|\s)','',norm(s).translate(str.maketrans('一二三四五六七八九','123456789')))
 def counter(i):
  n=i.split(':')[1];t=txt('ec_'+n);sid=source('ec_'+n)
  assert sources[sid]['url'].rstrip('/').endswith('/o'+n)
  assert addr(stores[i]['address']) in addr(t) or (n=='574' and '衣川37番10号' in t),i
  return sid
 assert '店舗受取サービス利用時の領収証については、受取店舗で発行するレシートを領収証' in txt('payment')
 assert 'マイページから発行できません' in txt('payment')
 assert 'QRコード決済の場合、レシートは発行されません。ご入用の場合は店舗従業員までご連絡ください' in txt('camp_pickup')
 assert 'キャンプデポ店舗ではBBQコンロのみ回収' in txt('waste') and 'ホームストック店舗ではお受けしておりません' in txt('waste') and 'コーナンPRO引取り商品一覧' in txt('waste')
 assert 'ご注文商品発送のお知らせ' in txt('order') and 'お買い上げ1点につき同等品1点を無料で引き取り' in txt('order')
 pay=source('payment');pick=source('camp_pickup');waste=source('waste');order=source('order')
 normal=list(d['pickup_wood_review']['counters'])
 corrected=[]
 for rec in d['records']:
  if rec.get('status')=='pickup_takeback_diy_20261226' and rec['service_id']=='store_pickup_order':
   for f in rec['fields']:
    if f['source_id']=='ptd:k_eshop_order' and f['field']=='carry_in':
     f['value']=f['value'].replace('領収証（会員ページから印刷・PDF保管可）','領収証');corrected.append(rec['store_id'])
 assert len(corrected)==97
 receipt='店舗受取時の領収証は受取店舗発行のレシート（マイページ発行不可）。出荷後のマイページ領収証は宅配等の別経路。QRロッカーの例外は別案内。'
 for i in normal:
  add(i,pay,{'bring_items':receipt},C)
  if i in ('kohnan:331','kohnan:804'):
   add(i,pick,{'bring_items':'店外ロッカーでQR決済した場合はレシート非発行。必要なら店舗従業員に連絡。ロッカーへ旧品を入れる手順ではない。'},C)
 special={}
 for i in ('kohnan:504','kohnan:519','kohnan:644','kohnan:361'):
  sid=counter(i);n=i.split(':')[1];assert 'サービスカウンター' in txt('ec_'+n)
  assert 'k_pickup' in matrix[i,'store_pickup_order']['rule_ids']
  if n in ('504','519'):
   brand='ホームストック';limits='ホームストックでは自転車は無料引取対象外。対象品目は業態一覧と店舗に要確認。'
  elif n=='644':
   brand='PRO';limits='PRO向け対象品目の例は電動工具・チェーンソー・工具箱・安全靴等。通常HC品目を一律適用しない。'
  else:
   brand='小型ホームセンター';limits='対象品目は個店に要確認。八王子オクトーレ店の受取注文限度額は税込15万円未満。'
   assert '八王子オクトーレ店' in txt('small_pickup') and '15万円未満' in txt('small_pickup')
  add(i,waste,{'carry_in':'eショップ購入品の対象同等旧品を自分で店舗に持込む別手続（購入1点につき同等1点無料）。'+limits+' 受取時の同時引取・配送車回収・ロッカー持込は保証しない。'},C)
  if n in ('504','519','644'):
   add(i,order,{'combination':'ネット購入と旧品回収は別手続。領収証または発送通知メールを準備し、対象品と受付先を事前確認。'+limits},C)
  special[i]={'brand':brand,'counter_source_id':sid,'receipt_source_id':pay,'waste_source_id':waste}
 # Bike-only official listing: do not promote it to ordinary ecommerce pickup.
 i='kohnan:338';n='338';t=txt('k_338')
 assert 'ネットで注文・店舗で受取（自転車）' in t and 'ネットで注文、店舗で受取サービス' not in t
 assert 'gap_k_pickup_bike' in matrix[i,'store_pickup_order']['rule_ids']
 assert '自転車1点お買い上げで古い自転車を1点無料でお引き取り' in txt('camp_pickup')
 assert 'サイトに掲載のない商品はお取り扱いございません' in txt('camp_pickup')
 assert '店舗受取には会員登録が必要' in txt('camp_pickup')
 host=source('k_338');b=source('bike');ec338=counter(i)
 add(i,pick,{'carry_in':'自転車店舗受取の別手続に限定。自転車1点購入で旧自転車1点無料引取。引取場所は個店確認。','eligible_user':'公式店舗受取は会員登録（店舗受取のみ簡易登録可）。本人受取、代理は注文コメントまたは事前連絡。自転車対象商品・店舗指定に限る。','prohibited':'公式自転車受取FAQではサイト非掲載商品を取り扱わない。通常商品・別店舗の受取はこの自転車掲載から確認不能。','bring_items':'準備完了メール・ET受注番号のメモ・購入履歴のいずれか。自転車固有の受取場所は準備完了メールを確認。'},C)
 add(i,b,{'combination':'自転車注文時の防犯登録申込に対応する公式案内、別途有料の盗難保証・出張修理等。個店受付成立は未確認。'},C)
 add(i,ec338,{'provider':'当該IDのeショップ店舗詳細にサービスカウンター記載。ただし自転車は通常商品と異なる受付カウンターの場合があり、準備完了メールを優先。'},'store_specific_official_directory')
 add(i,pay,{'bring_items':receipt},C)
 # CAMP DEPOT: each active store must have a positive item-specific selection result
 # for a real BBQ appliance, not merely generic product or accessory.
 assert 'キャンプデポの店舗でも店舗受取が可能' in txt('camp_pickup')
 sku_list=['4522831024131','0077924148453','0077924148460','0077924148477','0077924148378','4560464266603','4983771964930']
 names=['折畳式卓上角型コンロ KG23-4131','Weber ゴーエニウェア','Weber コンパクトケトル47cm','Weber コンパクトケトル57cm','Weber ジャンボジョー47cm','CAPTAIN STAG ステンレスソログリル','山善 クイックBBQコンロ']
 stores_active=['kohnan:'+str(n) for n in (571,574,575,576,690,691,692)]
 product_rows={}
 for sku,name in zip(sku_list,names):
  html=txt('bbq_'+sku)
  assert 'キャンプデポ店舗受取' in html,sku
  prod=source('bbq_'+sku)
  stock=source('bbq_stock_'+sku,'raw','direct_official_public_product_store_selection_json')
  x=json.loads((src/('bbq_stock_'+sku+'.decoded.json')).read_text());assert x['result'] is True
  by={r['tenpoCd']:r for r in x['sumZaikoJohoList']}
  assert set(by)=={i.split(':')[1].zfill(4) for i in stores_active}
  selected={}
  for i in stores_active:
   z=by[i.split(':')[1].zfill(4)];assert z['janCd']==sku
   selected[i]={'selectable':z['isCartOk'] is True,'displayed_state':z['sumSoteiZaikoSu'],'displayed_price_yen':int(z['zkomiTentoBaikaTnk']) if str(z['zkomiTentoBaikaTnk']).isdigit() else None}
  product_rows[sku]={'name':name,'product_source_id':prod,'selection_source_id':stock,'checked_jst':sources[stock]['checked_jst'],'stores':selected}
 assert all(x['selectable'] and x['displayed_price_yen']==5038 for x in product_rows[sku_list[0]]['stores'].values())
 cp=source('bbq_blog')
 assert 'ステンレスBBQコンロ' in txt('bbq_blog')
 camp={}
 for i in stores_active:
  sid=counter(i);assert '従業員にお声がけ下さい' in txt('ec_'+i.split(':')[1])
  assert i in d['camp_pickup_garden_review']['verified_camp_products']
  add(i,waste,{'carry_in':'CAMP DEPOTの無料回収品目はBBQコンロのみ。通販購入対象品と同等の旧コンロ1点の持込相談という別手続。対象品・持込先・同時回収の可否は事前確認。家具・自転車等のHC回収品目は適用しない。'},LIMIT)
  r=product_rows[sku_list[0]]['stores'][i]
  add(i,product_rows[sku_list[0]]['selection_source_id'],{'purchase_condition':'確認日2026/12/26：折畳式卓上角型コンロ KG23-4131（JAN4522831024131）の店舗受取を当店で選択可能、表示価格5,038円税込。'+('取寄せ表示。' if r['displayed_state']=='取り寄せ' else '数量表示あり。')+' 現在の在庫、受取成立、旧コンロ同時引取は未確認。'},EXACT)
  add(i,pay,{'bring_items':receipt},C)
  camp[i]={'counter_source_id':sid,'takeback_source_id':waste,'prior_product_source_id':d['camp_pickup_garden_review']['verified_camp_products'][i]['product_source_id']}
 d['special_pickup_receipt_review']={'corrected_normal_ids':sorted(corrected),'receipt_source_id':pay,'pickup_source_id':pick,'waste_source_id':waste,'special_stores':special,'bike_only':{'store_id':'kohnan:338','card_source_id':host,'bike_source_id':b,'eshop_source_id':ec338},'camp_stores':camp,'camp_products':product_rows,'brand_blog_source_id':cp,'excluded_closed_store_id':'kohnan:573','gardens_unconfirmed_id':'kohnan:804','notice':'2026/12/26の商品別選択結果。選択可能は注文成立・現時点在庫・同時引取を保証しない。用品ごとの対象外は他商品や店舗全体の不可を意味しない。CAMP DEPOT無料回収品目はBBQコンロのみ。領収証・対象品・引取店舗を事前確認。'}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('receipt correction',len(corrected),'special',len(special),'camp',len(camp),'products',len(product_rows))
if __name__=='__main__':main(Path(sys.argv[1]))

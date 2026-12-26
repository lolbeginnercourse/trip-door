"""Evidence of independently verified bicycle registration and distinct assistance routes."""
import collections,hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='brs:';STATUS='bike_registration_support_20261226'
EXACT='store_specific_official_directory';LIMIT='purpose_limited_chain_policy'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};snap={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 prev=read_purpose(ROOT);matrix={(r['store_id'],r['service_id']):r for r in prev['condition_matrix']}
 norm=lambda x:re.sub(r'\s+','',unicodedata.normalize('NFKC',x)).replace('ヶ','ケ')
 phone=lambda x:re.sub(r'\D','',norm(x))
 def addr(x):
  x=norm(x)
  for pref in ('北海道','京都府','滋賀県','神奈川県'):x=x.removeprefix(pref)
  x=x.replace('東雁来町','東雁来')
  return re.sub(r'番地の|番地|丁目|番|号|[-−ー‐]|の|大字|字','',x)
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html',retrieval='direct_official_public_page_reviewed'):
  sid=P+k;m=json.loads((src/(k+'.json')).read_text());raw=(src/(k+'.'+ext)).read_bytes()
  assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
  if sid not in sources:
   sources[sid]=dict(id=sid,url=m['url'],title=m['title'],sha256=m['sha256'],checked_jst=m['checked_jst'][:10],retrieval=retrieval);d['sources'].append(sources[sid])
  return sid
 def add(i,svc,sid,fields,scope):
  assert (i,svc) in matrix and sid in sources
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 # Public directories: distinguish registration from repair and TS inspection.
 klist=source('b_kanagawa_list_current');kdata=source('b_kanagawa_data','js','public_official_directory_javascript_referenced_by_page_reviewed')
 assert 'data/bohantoroku.js' in (src/'b_kanagawa_list_current.html').read_text()
 q=json.loads((src/'b_kanagawa_data.js').read_text().split('=',1)[1].strip().rstrip(';'));assert len(q)==1083
 reg={};reject=[];subdept=[]
 regguides={};rows=[]
 for fn,pref in [('b_hokkaido_list','北海道'),('b_kyoto_list','京都府'),('b_shiga_list','滋賀県')]:
  t=html.parse(str(src/(fn+'.html')));sid=source(fn)
  if pref=='北海道':rs=[(c[1],c[2],c[3]) for r in t.xpath('//tr') if len(c:=[' '.join(x.text_content().split()) for x in r.xpath('./td')])==4 and re.search(r'\d-\d',c[3])]
  elif pref=='京都府':rs=[(c[0],c[2],c[3]) for r in t.xpath('//tr') if len(c:=[' '.join(x.text_content().split()) for x in r.xpath('./td')])==4 and re.search(r'\d-\d',c[3])]
  else:rs=[(dl.xpath('string(dt)'),re.sub(r'〒\d{3}-\d{4}','',dl.xpath('string(dd[@class="adr"])')),dl.xpath('string(dd[@class="tel"])')) for dl in t.xpath('//dl[dt and dd[@class="adr"] and dd[@class="tel"]]')]
  rows.extend((pref,sid,name,ad,tel,None) for name,ad,tel in rs)
  assert len(rs)=={'北海道':404,'京都府':531,'滋賀県':293}[pref]
 rows.extend(('神奈川県',kdata,x['name'],x['address'],x['phone'],x['code']) for x in q)
 for pref,sid,name,ad,tel,code in rows:
  n=norm(name).removeprefix('■').removeprefix('ホームセンター')
  for i,st in snap.items():
   if st['prefecture']!=pref:continue
   if n!=norm(st['official_name']):
    if n==norm(st['official_name'])+'レジャーフィールド' and i=='dcm:03_3004':
     subdept.append({'name':name,'address':ad,'phone':tel,'source_id':sid})
    continue
   host='host_'+i.replace(':','_');hfile=src/(host+'.html')
   if not hfile.exists():continue
   h=html.parse(str(hfile));hphones=h.xpath('//a[starts-with(@href,"tel:")]/@href');phmatch=any(phone(x)==phone(tel) for x in hphones)
   a,b=addr(st['address']),addr(ad);match=a==b or a.startswith(b) or b.startswith(a)
   if not phmatch or not match:
    reject.append({'store_id':i,'source_id':sid,'directory_name':name,'directory_address':ad,'directory_phone':tel,'official_phone_values':hphones,'reason':'address_or_phone_mismatch'});continue
   assert i not in reg
   hs=source(host);assert sources[hs]['url']==st['source_url']
   reg[i]={'source_id':sid,'host_source_id':hs,'directory_name':name,'directory_address':ad,'phone':tel.strip(),'prefecture':pref,'public_store_code':code,'bike_repair_listed':(i,'bike_repair') in matrix,'address_notation_variation':a!=b or '東雁来町' in ad}
 assert len(reg)==28,len(reg)
 assert len(reject)==2 and {x['store_id'] for x in reject}=={'kohnan:127','kohnan:230'},reject
 assert len(subdept)==1
 assert phone(subdept[0]['phone']) in {phone(x) for x in html.parse(str(src/'host_dcm_03_3004.html')).xpath('//a[starts-with(@href,"tel:")]/@href')}
 for pref,fn,fee,years,conditions in [
 ('北海道','b_hokkaido_rules',800,20,'他店購入・他県転入・譲受車も指定店に持参。車体・本人確認書類、購入や譲受を示す資料を準備。2023年末までの旧登録は10年。'),
 ('神奈川県','b_kanagawa_faq',700,7,'通販・他店購入車も防犯登録所で手続可能。車体、本人確認書類、販売証明書・保証書・注文確認書など出所を示す書類のいずれか。店舗事情・混雑があるため事前電話確認。'),
 ('京都府','b_kyoto_rules',600,10,'通販・譲受車は車体と本人確認書類、販売証明書または譲渡証明書等。保証書がある場合は用意。'),
 ('滋賀県','b_shiga_rules',800,None,'他店購入・通販は車体、本人確認書類、保証書または販売証明書等を持参。予定店舗に事前電話確認。')]:
  s=source(fn);t=txt(fn);assert str(fee) in norm(t),pref
  regguides[pref]={'source_id':s,'fee_yen':fee,'tax':'非課税','valid_years':years,'conditions':conditions}
 hp=source('b_hokkaido_police');assert '20年間' in txt('b_hokkaido_police');regguides['北海道']['supporting_source_id']=hp
 # Independent exact storefront match, not simultaneous reception proof.
 for i,v in reg.items():
  if (i,'bike_repair') not in matrix:continue
  add(i,'bike_repair',v['source_id'],{'combination':'当店の所在地・電話・店舗名が'+v['prefecture']+'の防犯登録指定団体の公開登録所一覧と一致。通常自転車修理とは別の防犯登録相談を同一店舗で比較可能。同じ受付枠での同時処理、修理持込条件、整備資格・当日受付は未確認。TSマーク点検登録とも別。'},EXACT)
 # Newly extracted precise restrictions for new-purchase membership route.
 plan=source('k_cycle_plan_current')
 t=txt('k_cycle_plan_current')
 assert all(x in t for x in ('現場点検、サドル・ハンドル調整等','出張修理対象外','別途、搬送業者を手配','キャンセル費用は発生いたしません','後日、再出動か別協力会社を手配、搬送業者を手配','新車お買い上げ当日のみ','部品代は有償'))
 plan_rows={}
 for i,v in prev['separate_service_routes']['aftercare']['stores'].items():
  if v['status']!='published_municipality_match':continue
  assert (i,'bike_repair') in matrix
  add(i,'bike_repair',plan,{'prohibited':'新車購入当日加入のあんしんプラン通常版・出張修理対象地域の別経路に限定：現場点検やサドル・ハンドル調整など走行不能に該当しない作業は対象外。部品代有償、見積了承後作業、現地到着後の部品代を理由とした取消は無料。通常店頭修理の禁止事項ではない。','delivery':'同プランの出張修理で現場対応不能の場合は別途搬送業者を手配。汎用部品欠品なら後日再出動・別協力会社・搬送を手配する公式案内。通常店頭修理の引取・配送は未確認。故障場所の地域・予約・当日到着を保証しない。'},LIMIT)
  plan_rows[i]={'source_id':plan,'municipality':v['municipality']}
 assert len(plan_rows)==61
 # Existing fixed matrix of convenience services: add new fixture specs.
 conv=source('k_conven_current');service=source('k_service_current');t=txt('k_conven_current')
 assert all(x in t for x in ('高さ2.8m以内','蛇口直結型のみ','転倒防止ポールの取付','普通便座／暖房便座の取付・交換','組立家具、ベッドの組立','小型収納庫の組立','5,500円～','8,800円～'))
 assert '店舗でご購入の家具をご自宅まで配送し、お客様に代わって組み立てます' in txt('k_service_current')
 convrows={};joint=[]
 for i,svc in matrix:
  if svc!='convenience_support':continue
  assert snap[i]['chain_key']=='kohnan' and 'convenience_support' in snap[i]['listings']
  add(i,svc,conv,{'equipment':'コンビニサポート公式作業対象例：電球・蛍光灯と転倒防止ポールは高さ2.8m以内、浄水器は蛇口直結型のみ、普通/暖房便座、照明器具、換気扇、ガステーブル、組立家具・ベッド、小型/木製収納庫、犬小屋。本体購入・現地条件・作業料別、貸出工具や店頭設備の保有は未確認。'},LIMIT)
  convrows[i]={'source_id':conv}
  if (i,'furniture_assembly_delivery') in matrix:
   assert 'furniture_assembly_delivery' in snap[i]['listings']
   add(i,svc,conv,{'combination':'当店は家具組立配送とコンビニサポートの両サービスを公式掲載。前者は購入家具の配送＋組立、後者は購入組立家具・ベッドの自宅施工（基本税込5,500円〜/台）、小型・木製収納庫（8,800円〜/台）などの別手段。セット注文可否、費用合計、実際の施工・配送条件は個店確認。'},LIMIT)
   joint.append(i)
 assert len(convrows)==47 and len(joint)==39
 # Safety-specific recall routes do not populate ordinary repair cells.
 recall=source('d_recall_pdf','pdf','direct_official_image_pdf_visually_reviewed');rm=source('d_cycle_recall');news=source('d_news')
 assert '電動アシスト自転車のメーカーリコール（商品回収）に関するお知らせ' in txt('d_news')
 assert all(x in txt('d_cycle_recall') for x in ('FEV266BHR1','FEV266BHR2','FBEV266BHR2','FBEV266BHR3_D','2024年5月～2026年7月','直ちに使用をお控え','24時間受付しております'))
 # Current exact outlet product pages, including a list/detail price conflict.
 ko=source('k_outlet_kitchen');kt=source('k_kawanishi_treasia');ks=source('k_kawanishi_stedia')
 assert '川西久代店' in txt('k_outlet_kitchen') and '1,059,300' in txt('k_outlet_kitchen') and '528,000' in txt('k_outlet_kitchen') and '2027年2月28日まで' in txt('k_outlet_kitchen')
 for k in ('k_kawanishi_treasia','k_kawanishi_stedia'):
  assert all(z in txt(k) for z in ('コーナン川西久代','展示月2020年12月','展示品の取り外し','商談中','売約済み','あんしん延長サポート、水のトラブル駆けつけ'))
 assert '767,800' in txt('k_kawanishi_stedia') and '528,000' in txt('k_kawanishi_treasia')
 add('kohnan:124','remodeling',kt,{'equipment':'公式展示処分個別商品に川西久代店のシステムキッチン・タカラ トレーシア（キッチンW2550、カップボードW1650、レンジフードW900）の展示履歴と設置店舗を明記。商談中・売約済み・撤去の可能性があり、今日の現物展示や在庫を保証しない。'},EXACT)
 add('kohnan:124','remodeling',ks,{'equipment':'川西久代店のクリナップSTEDIA（壁付I型2550）展示処分個別ページも確認。商品一覧1,059,300円（税込）と詳細767,800円（税込）が不一致、価格・在庫は店舗確認。工事費・処分費別。'},EXACT)
 kam=source('k_kamakura_event');kpdf=source('k_kamakura_2024','pdf','direct_official_company_release_reviewed')
 assert 'リフォーム感謝祭' in txt('k_kamakura_event') and '12/12' in txt('k_kamakura_event') and '12/20' in txt('k_kamakura_event')
 assert '2024 年 3 月 30 日' in txt('k_kamakura_2024') and '【カスタムリフォーム】' in txt('k_kamakura_2024')
 st135=source('k_storage135');st157=source('k_storage157')
 storage=[]
 for fn,sid,model,product,work,blocks in [('k_storage135',st135,'TKA-135B',54780,15400,4),('k_storage157',st157,'TKA-157A',75680,16500,6)]:
  t=txt(fn)
  assert all(z in t for z in (model,f'{product:,}',f'別途{work}円税込',f'ブロック必要数：{blocks}ケ','2026年12月31日まで','本体組立時間：約60分','アスファルト下地:約90分','アンカー工事費別途必要'))
  storage.append({'source_id':sid,'model':model,'product_taxin_yen':product,'base_assembly_taxin_yen':work,'simple_sum_reference_yen':product+work,'valid_through':'2026-12-31','blocks':blocks})
 outlet={'kawanishi':{'store_id':'kohnan:124','source_ids':[ko,kt,ks],'treasia':{'model':'トレーシア','list_taxin_yen':528000,'detail_taxin_yen':528000,'valid_through_in_list':'2027-02-28'},'stedia':{'model':'STEDIA','list_taxin_yen':1059300,'detail_taxin_yen':767800,'price_conflict':True},'details':'展示品は商談中・売約済みの場合があり、現物確認が必要。商品代のみ、取付工事・処分費別、商品だけ購入する場合の取り外しは買主。延長サポートと水トラブル駆けつけは対象外。価格不一致時は現行の確定価格として推奨しない。'},'kamakura':{'store_id':'kohnan:180','source_ids':[kam,kpdf],'event_valid_from':'2026-12-12','event_valid_through':'2026-12-20','details':'2024年改装資料のカスタムリフォーム写真、2026/12/12〜20の終了したリフォーム感謝祭（システムバス・キッチン、コンロ、物置等対象）を確認。現時点の展示機種・機器在庫は未確認。終了イベントの値引きは現行料金にしない。'},'storage_reform_examples':storage}
 d['bike_registration_support_review']={'registration_stores':reg,'outlet_and_storage':outlet,'rejected_registration_matches':reject,'additional_branch_rows':subdept,'region_guides':regguides,'registration_directory_row_counts':{'北海道':404,'京都府':531,'滋賀県':293,'神奈川県':1083},'kanagawa_directory_page_source_id':klist,'aftercare_details':{'stores':plan_rows,'source_id':plan,'restriction':'現場点検・サドル・ハンドル調整等は走行不能トラブルではなく出張修理対象外。部品代が想定より高い場合の到着後取消は無料。現場対応不能時は別搬送業者、汎用品欠品は後日再出動・別協力会社・搬送を手配。','scope':'新車購入当日加入の通常版・対象エリアの故障場所のみ。店頭通常修理とは別。'},
 'convenience_support':{'stores':convrows,'both_furniture_delivery_store_ids':joint,'source_ids':[conv,service],'fixtures':[{'name':'電球・蛍光灯交換','yen':4950,'unit':'1か所','condition':'高さ2.8m以内'},{'name':'転倒防止ポール取付','yen':6600,'unit':'1台','condition':'高さ2.8m以内'},{'name':'浄水器取付','yen':4950,'unit':'1か所','condition':'蛇口直結型のみ'},{'name':'組立家具・ベッド','yen':5500,'unit':'1台','condition':'サイズ・商品代金により異なる'},{'name':'小型・木製収納庫','yen':8800,'unit':'1台','condition':'基本作業料・追加部材等別'}]},
 'recall':{'source_ids':[recall,rm,news],'published_jst':'2026-08-19','dcm_sales_from':'2024-07','dcm_sales_through':'2026-07-22','dcm_names':['DECODE','WORTHY'],'manufacturer_shipping_from':'2024-05','manufacturer_shipping_through':'2026-07','manufacturer_models':['FEV266BHR1','FEV266BHR2','FBEV266BHR2','FBEV266BHR3_D'],'details':'一部製品のフレーム破損のおそれ。対象の可能性があれば大日産業の公式確認ページを参照し、対象の場合は直ちに使用中止・乗車せず、メーカー公式受付または購入店舗サービスカウンター、DCMお客さま相談室0120-042-110（9〜17時、土日祝年末年始除く）へ相談。通常修理や全ての販売個店での受付・交換実施を保証しない。車体番号はサイトの公式確認欄のみに入力。'}}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('registration',len(reg),'repair',sum(v['bike_repair_listed'] for v in reg.values()),'excluded',len(reject),'plan',len(plan_rows),'convenience',len(convrows),'joint',len(joint))
if __name__=='__main__':main(Path(sys.argv[1]))

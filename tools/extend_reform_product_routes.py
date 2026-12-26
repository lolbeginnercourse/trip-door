"""Current DCM product-form store selectors and K construction region/product examples."""
import hashlib,json,re,unicodedata,sys
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='rpr:';STATUS='reform_product_routes_20261226'
DIRECT='store_specific_official_directory';COMMON='purpose_limited_chain_policy';EXACT='store_specific';REVIEW='store_specific_provider_reviewed'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or '')).replace('ヶ','ケ')
 def addr(s):return re.sub(r'(番地の|番地|丁目|丁|番|号|[-−ー‐?]|の|大字|字)','',norm(s).translate(str.maketrans('一二三四五六七八九','123456789')))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html',kind='direct_official_public_page_reviewed'):
  sid=P+k
  if sid not in sources:
   m=json.loads((src/(k+'.json')).read_text());raw=(src/(k+'.'+ext)).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,svc,sid,fields,scope=EXACT):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 # Public product pages contain form configuration for multiple categories;
 # select only a tag-applicable option set, and follow the conditional parent keys.
 lead=source('d_new_service');release=source('d_reform_new',ext='pdf',kind='direct_official_linked_terms_pdf_reviewed')
 assert '発行された受付番号' in txt('d_new_service') and '工事契約にはご来店が必要' in txt('d_new_service')
 forms=[('d_doorphone','【チェック表】ドアホン','ドアホン','VL-SWZ200KL'),
  ('d_check_shower2','【チェック表】シャワーヘッド・ホース交換','シャワーヘッド・ホース','HI07-007'),
  ('d_mix','【チェック表】水栓','水栓','173-110'),
  ('d_product_bidet','【チェック表】温水洗浄便座','温水洗浄便座','TCF8CKM01'),
  ('d_product_gas','【チェック表】ガステーブル','ガステーブル','IC-S39DX-R'),
  ('d_product_washer','【チェック表】洗濯機用吐水口','洗濯機用吐水口','772-540'),
  ('d_product_fan','【チェック表】換気扇','換気扇','FY-20T3')]
 dforms={};drows={}
 for k,name,tag,model in forms:
  body=(src/(k+'.html')).read_text();sid=source(k,kind='direct_official_product_page_public_form_configuration_reviewed')
  tags=json.loads(re.search(r'"tags"\s*:\s*(\[[^\]]*\])',body).group(1));assert tag in tags,(k,tags)
  configs=[json.loads(x) for x in re.findall(r'window\.ap_front_settings\.config\["optionset"\]\.push\((\{[^\n]*?\})\);',body)]
  cfg=next(x for x in configs if x['name']==name)
  assert any(c['type']=='tag' and c['keywordCompareType']=='is_equal_to' and c['selector']==tag for c in cfg['conditional_applying_product']['conditions'])
  opts=cfg['options'];idx={o['key']:o for o in opts}
  prose=[]
  for o in opts:
   if o.get('type')=='paragraph':prose.append(norm(html.fromstring(o.get('rich_text_value') or '<p></p>').text_content()))
  assert any('本受付はお近くの店舗にて受付番号' in x for x in prose),(k,'number')
  assert any('店舗名が表示されている店舗にて受付可能' in x for x in prose),(k,'selector')
  def path(o):
   result=[o['label_product']];seen={o['key']}
   while True:
    cs=o.get('conditional_logic',{}).get('condition_items',[])
    if not cs or len({c['field_option_key'] for c in cs})!=1:break
    c=cs[0];par=idx.get(c['field_option_key'])
    if not par or par['key'] in seen:break
    assert all(c0['value'] in {v['value'] for v in par.get('option_values',[])} for c0 in cs),(k,c['field'])
    seen.add(par['key']);result.append(par['label_product']);o=par
   return list(reversed(result))
  matches={};unmatched=[]
  for i,st in stores.items():
   if st['chain_key']!='dcm':continue
   found=[]
   for o in opts:
    for v in o.get('option_values',[]):
     m=re.fullmatch(r'(.+?)\((.+)\)',norm(v['value']))
     if not m or m.group(1)!=norm(st['official_name']):continue
     pp=path(o);city=m.group(2)
     # Match exact normalized name and parent prefecture, then city/ward or county.
     if (st['prefecture'] in pp or st['prefecture']=='北海道' and '北海道地方' in pp) and (city in norm(st['municipality']) or city in norm(st['address'])) and pp[0]=='工事希望' and '地域' in pp:
      found.append({'display_name':v['value'],'selector_path':pp})
   if found:
    assert len({norm(x['display_name']) for x in found})==1,(k,i,found)
    matches[i]=found;drows.setdefault(i,{})[tag]={'source_id':sid,'paths':found}
   else:unmatched.append(i)
  # Prices exposed by current product form options, not combined live quotes or stock.
  selected=[]
  for o in opts:
   label=o.get('label_product','')
   vals=[{'label':v['value'],'option_yen':int(v['price'])} for v in o.get('option_values',[]) if str(v.get('price','')).isdigit() and int(v['price'])>0]
   if vals and not any('ＤＣＭ' in v['label'] for v in vals):selected.append({'option':label,'values':vals})
  dforms[tag]={'source_id':sid,'eligibility_gate':'温水洗浄便座の当該フォームは現在のトイレ型が背面型または隅付型の選択時に地域欄を表示。他型は同じ地域選択を確認できない。' if tag=='温水洗浄便座' else '工事希望を選択して地域を選ぶ対象製品の仮受付。','product_model':model,'option_set_name':name,'matched_store_ids':sorted(matches),'not_matched_store_ids':unmatched,'conditional_priced_options':selected,'source_scope':'選択表示により仮受付・店頭本受付の相談先を確認。実工事の受付・出張範囲・総額は現場状況で変動。'}
  print(tag,len(matches),unmatched,'priced choices',len(selected))
 for i,types in drows.items():
  names='、'.join(types)
  # Shower form source is an exact store selector; all other products retain their own independent source in structured metadata.
  sid=types.get('シャワーヘッド・ホース',next(iter(types.values())))['source_id']
  if (i,'remodeling') in matrix:
   add(i,'remodeling',sid,{'bring_items':'DCMリフォーム専門サイトの対象機器取付の事前チェックシート（例：シャワーヘッド・ホース）で当店名と地域を照合。Web仮受付を行った場合は発行受付番号を店頭で提示。一般のリフォーム相談全般の必須物ではなく、製品・工種選択が必要。'},DIRECT)
  if (i,'living_support') in matrix:
   add(i,'living_support',sid,{'procedure':'公式製品ごとの工事・受付店舗選択肢に当店名と地域が一致した別経路。'+names+'の各確認済み対象製品はWeb仮受付番号を発行し、店頭本受付。表示は出張先・契約・予約枠を保証しない。'},DIRECT)
 # K official area images: the selected municipalities were visually checked in the
 # eight named menu tables. Do not infer that a branch accepts every project.
 area_page=source('k_area');tree=html.parse(str(src/'k_area.html'))
 menus={2:'洗浄便座',3:'便器',4:'洗面化粧台',8:'ビルトインIH',13:'ユニットバス',14:'システムキッチン',16:'給湯器',21:'カーポート'}
 manual={'奈良県':{'橿原市','奈良市'},'兵庫県':{'川西市','神戸市垂水区','明石市'},'東京都':{'大田区','八王子市','足立区'},'京都府':{'相楽郡精華町','亀岡市','向日市'},'神奈川県':{'鎌倉市','横浜市都筑区','横浜市青葉区'},'愛知県':{'小牧市'},'大阪府':{'箕面市','堺市堺区','八尾市','東大阪市'},'千葉県':{'船橋市'}}
 area_sources={}
 for j,label in menus.items():
  sid=source('area_'+str(j),ext='png',kind='direct_official_service_image_visually_reviewed')
  filename=sources[sid]['url'].rsplit('/',1)[-1]
  assert tree.xpath('//img[contains(@src,$name)]',name=filename),(j,filename)
  area_sources[label]=sid
 # Map-derived item examples use real current product pages with explicit
 # advertised duration/installation cost and date, separately from estimates.
 specs=[
 ('k_466850','洗浄便座','東芝 SCS-TRS1',19580,'2027-01-06','約１時間','取付工事費別途9900円税込～','取付9,900円～、処分2,200円～別途'),
 ('k_466855','便器','TOTO GGA1 200芯',239800,'2026-12-31','約３時間','取付工事費・処分費込価格','取付工事・処分費込み'),
 ('k_466714','洗面化粧台','LIXIL D7 75cm',59180,'2026-12-31','約3時間','取付工事費（処分費含む）別途35200円税込～','取付・処分35,200円～別途'),
 ('k_469338','ビルトインIH','Panasonic Jシリーズ',99880,'2026-12-31','約3時間','取付工事費・処分費込価格','取付工事・処分費込み'),
 ('k_469139','システムキッチン','EIDAI Lapotte 210～255cm',646800,'2026-12-31','約３日','取付工事費・処分費込価格','取付・処分費込み、食洗機は追加オプション'),
 ('k_469452','給湯器','Paloma 20号',175780,'2026-12-31','約3時間','取付工事費・処分費込価格','取付・処分費込み'),
 ('k_462872','カーポート','LIXIL カーポートSC 1台用',492833,'2026-12-31','約１日','標準工事費（積算）　税込39600円～','標準工事39,600円～別途、コンクリート床は追加')]
 examples={}
 for k,label,product,fee,until,duration,term,note in specs:
  sid=source(k);t=txt(k);assert duration in t and norm(term) in norm(t) and str(f'{fee:,}') in t,k
  year,month,day=until.split('-');assert f'{year}年{int(month)}月{int(day)}日まで' in t,k
  examples[label]={'source_id':sid,'simple_sum_reference_yen':{'洗浄便座':31680,'洗面化粧台':94380,'カーポート':532433}.get(label,fee),'product':product,'listed_taxin_yen':fee,'valid_through':until,'work_duration':duration,'price_scope':note,'area_source_id':area_sources[label]}
 assert '食洗機：オプション追加で設置可能' in txt('k_469139')
 assert '工事期間:2日' in txt('k_case_toilet') and '工事期間：　２．５日' in txt('k_case_kitchen')
 kcase=source('k_case_toilet');kcase2=source('k_case_kitchen')
 krows={}
 for (i,service),r in matrix.items():
  if r['chain']!='kohnan' or service!='remodeling':continue
  st=stores[i];assert st['municipality'] in manual[st['prefecture']],(i,st['municipality'])
  krows[i]={'prefecture':st['prefecture'],'municipality':st['municipality'],'visual_menu_matches':list(menus.values())}
  add(i,'remodeling',examples['便器']['source_id'],{'quantities':'コーナン公式の現行取付商品例：TOTO GGA1便器は工事目安約3時間。個店相談からの即日施工や、他機種の工期を保証しない。'},COMMON)
  add(i,'remodeling',examples['システムキッチン']['source_id'],{'quantities':'EIDAI Lapotte 210～255cmの現行公開工事目安約3日。商品・現地条件に依存し、一般リフォームの工期とは区別。','combination':'現行のEIDAIシステムキッチンの案内はシンク・水栓・ビルトインコンロ・レンジフードを備え、食洗機を追加オプションにできる。掲載パックは取付・処分費込み。個別現場の適合・追加工事・最終金額は現地見積。'},COMMON)
  add(i,'remodeling',examples['洗浄便座']['source_id'],{'quantities':'洗浄便座（東芝 SCS-TRS1）の公開工事時間目安約1時間。取付・処分費は別途の標準例。'},COMMON)
  add(i,'remodeling',area_sources['便器'],{'delivery':'公式の工種別対応市区町村表を目視確認し、店舗所在地'+st['prefecture']+st['municipality']+'が便器・洗浄便座・洗面化粧台・IH・ユニットバス/システムキッチン・給湯器・カーポートの掲載地域と一致。工事場所が当該地域か、町村ごとの例外、実際の利用可否は別確認。'},COMMON)
 # New co-located specialist operator, exact addresses and current official provider pages.
 hpdf=source('d_hometech',ext='pdf',kind='direct_official_company_release_reviewed');merit=source('d_home_merit')
 assert '間取り図やお写真をご持参いただけますと' in txt('d_home_merit')
 hrows={}
 for i,k,phone,when in [('dcm:13_0297','d_home_fun','047-413-7321','2026-09-19'),('dcm:13_0304','d_home_kara','042-204-0617','2026-11-21')]:
  st=stores[i];t=txt(k);sid=source(k)
  assert addr(st['address']) in addr(t) and phone in t and '水曜定休' in t and '10:00～18:00' in t,(k,st['address'])
  assert 'DCM' in t and 'ホームテック株式会社' in t
  assert 'どちらの売場でも相談でき' in norm(txt('d_hometech'))
  add(i,'remodeling',hpdf,{'equipment':'2026年11月21日DCM公式発表で当店内のリフォームプライスにキッチン・リビングの体感型空間展示、DCM売場に住宅設備・価格比較展示を確認。現行の展示型番・在庫は未確認。','combination':'同一店舗にDCMリフォームの設備交換窓口とホームテックのリフォームプライス（間取り変更・大規模改修等）の別窓口を併設。公式発表は両売場で相談可能と明示。施工会社や契約は個別確認。'},EXACT)
  add(i,'remodeling',sid,{'provider':'併設専門窓口リフォームプライス（ホームテック株式会社）。DCM設備交換サービスとは別の窓口で、指定業者による施工を案内。','service_hours':'リフォームプライス専用電話'+phone+'、公式10:00～18:00・水曜定休。DCM本体の受付・工事時間とは別。','reservation':'併設リフォームプライスの専用来店予約フォーム。空き時刻・予約なしの当日相談は未確認。','procedure':'併設窓口の相談→現地事前調査→プラン・見積→契約・近隣挨拶→指定業者施工→竣工検査・引渡し→定期点検。通常DCM設備交換契約とは区別。'},REVIEW)
  add(i,'remodeling',merit,{'bring_items':'リフォームプライスへの来店相談は間取り図や写真があると詳細提案しやすいとの公式案内。必須ではない。DCM通常窓口の持参物と区別。'},'provider_policy_for_verified_store')
  hrows[i]={'source_id':sid,'release_source_id':hpdf,'merit_source_id':merit,'operator':'ホームテック株式会社','phone':phone,'hours':'10:00～18:00（水曜定休）','opened':when}
 d['reform_product_route_review']={'dcm_form_source_ids':[lead,release],'dcm_product_forms':dforms,'dcm_store_routes':drows,'kohnan_area_index_source_id':area_page,'kohnan_area_sources':area_sources,'kohnan_area_store_matches':krows,'kohnan_product_examples':examples,'historical_case_source_ids':[kcase,kcase2],'dcm_specialist_showrooms':hrows}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 assert all(len(x['matched_store_ids'])==42 for x in dforms.values())
 print('DCM form stores',len(drows),'K area stores',len(krows),'specialist showrooms',len(hrows))
if __name__=='__main__':main(Path(sys.argv[1]))

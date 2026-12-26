"""Extract scoped tool rental, fixture routes, store-matched map/pit and display evidence."""
import collections,hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='tro:';STATUS='tool_reform_outlet_20261226'
LIMIT='purpose_limited_chain_policy';EXACT='store_specific_provider_reviewed'
def main(src,prior):
 d=json.loads(FILE.read_text());old_review=d.get('tool_reform_outlet_review',{});d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};snap={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 prev=read_purpose(ROOT);matrix={(r['store_id'],r['service_id']):r for r in prev['condition_matrix']}
 norm=lambda x:re.sub(r'\s+','',unicodedata.normalize('NFKC',x)).replace('ヶ','ケ').casefold()
 def txt(k,base=src):return (base/(k+'.txt')).read_text()
 def source(k,ext='html',base=src,retrieval='direct_official_public_page_reviewed'):
  sid=P+k;m=json.loads((base/(k+'.json')).read_text());raw=(base/(k+'.'+ext)).read_bytes()
  assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
  if sid not in sources:
   sources[sid]=dict(id=sid,url=m['url'],title=m['title'],sha256=m['sha256'],checked_jst=m['checked_jst'][:10],retrieval=retrieval);d['sources'].append(sources[sid])
  return sid
 def missing(i,svc,k):
  r=matrix[i,svc]
  return (svc=='remodeling' and k=='equipment' and i in old_review.get('fixture_form_store_ids',{})) or k in r['unknown_fields'] or all(x.get('source_id','').startswith(P) for x in r['fields'].get(k,[]))
 def add(i,svc,sid,fields,scope=LIMIT):
  assert (i,svc) in matrix and sid in sources
  particular={k:v for k,v in fields.items() if missing(i,svc,k)}
  if not particular:return
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in particular.items()],price_examples=[],status=STATUS))
 # Separate product-location tool from service availability.
 floor=source('d_floor_explain');maps={}
 for i,st in snap.items():
  if st['chain_key']!='dcm':continue
  hk='host_'+i.replace(':','_');mk='map_'+i.replace(':','_')
  hs=source(hk);ms=source(mk);assert sources[hs]['url']==st['source_url']
  h=html.parse(str(src/(hk+'.html')));m=html.parse(str(src/(mk+'.html')))
  assert sources[ms]['url'] in h.xpath('//a/@href')
  title=m.xpath('string(//title)');nm=m.xpath('//input[@id="store_nm"]/@value')[0]
  assert (norm(nm) in norm(st['official_name']) or (i=='dcm:03_6101' and norm(st['official_name']) in norm(title))) and norm(nm) in norm(title),(i,nm,title)
  maps[i]={'host_source_id':hs,'map_source_id':ms}
 assert len(maps)==43
 # These conditions expressly apply to the offered rental, not purchase of the tool.
 tool=source('d_tool');tt=txt('d_tool')
 assert all(k in tt for k in ('購入する前に一度試してみたい方','購入するまでもない簡単な作業','サービスカウンターまたはDIYリフォームカウンター','2泊3日','ドリルビット等の先端工具は含まれません'))
 ws='portwork:d_workroom';assert ws in sources
 toolrows={};dual=[]
 for i,svc in matrix:
  if svc!='tool_rental' or snap[i]['chain_key']!='dcm':continue
  assert 'tool_rental' in snap[i]['listings'] and i in maps
  f={'purchase_condition':'DCM共通のレンタル電動工具案内：購入するまでもない作業や購入前の試用を対象としており、工具本体の購入は前提でない。希望機種の貸出在庫・個店受付は未確認。','provider':'DCM公式は店のサービスカウンターまたはDIYリフォームカウンターで申込と案内。個店公式の貸出掲載と照合。実際の担当カウンター、担当者・外部委託の有無は店舗確認。'}
  if (i,'self_workshop') in matrix and missing(i,svc,'combination'):
   assert 'self_workshop' in snap[i]['listings']
   f['combination']='個店公式に工具貸出とセルフ工作室の両方を掲載。購入前の工具試用として店外で使う貸出と、購入材料を店内で加工する工作室は別の利用経路。同時利用・貸出工具の工作室持込・予約枠は未確認。';dual.append(i)
  filled=[k for k in f if missing(i,svc,k)]
  if filled:toolrows[i]=filled
  add(i,svc,tool,f)
 assert len(dual)==16,len(dual)
 # Product-specific form examples: describe equipment eligible for a quoted project, not store assets.
 forms=prev['reform_product_routes']['dcm_product_forms'];routes=prev['reform_product_routes']['dcm_store_routes'];fixture={}
 desc='DCM公式製品別仮受付で選択可能な当店の相談経路に限る。対象例：'+'、'.join(k+' '+v['product_model'] for k,v in forms.items())+'。温水洗浄便座の当該フォームは背面型・隅付型選択時の地域表示を確認。施工可否・対象型式・店頭の実機展示、工具保有は未確認。'
 for i,svc in matrix:
  if svc!='remodeling' or snap[i]['chain_key']!='dcm' or not missing(i,svc,'equipment'):continue
  if i not in routes or len(routes[i])!=7:continue
  assert all(i in v['matched_store_ids'] and v['source_id'] in sources for v in forms.values())
  for k,v in forms.items():
   # Single cross-referenced record per category, each assertion grounded in its own official form.
   add(i,svc,v['source_id'],{'equipment':'対象工種の製品別仮受付例：'+k+' '+v['product_model']+'。'+v['eligibility_gate']+' 取付可否・店内の展示や設備保有は別確認。'})
  fixture[i]=list(forms)
 assert len(fixture)==32,len(fixture)
 # Store-specific imagery: distinguish visible fixtures from current inventory/availability.
 pit={}
 for i,name,pic,obs in [
  ('dcm:01_0308','toyota','pic_toyota_2','床埋込型の車両用昇降設備が掲載写真で見える'),
  ('dcm:02_4028','tamano','pic_tamano_2','青い支柱の車両用昇降設備が作業場写真で見える'),
  ('dcm:02_4063','uwajimakita','pic_uwajimakita_2','青い支柱の車両用昇降設備が作業場写真で見える'),
  ('dcm:02_4562','shimonoseki','pic_shimonoseki_3','赤い車両作業用昇降台が並ぶ作業場写真を掲載'),
  ('dcm:03_3006','nishioka','pic_nishioka_2',None)]:
  ss=source('auto_shop_'+name);ps=source(pic,'png',retrieval='official_store_linked_photo_visually_reviewed')
  h=html.parse(str(src/('auto_shop_'+name+'.html')))
  assert sources[ps]['url'] in (src/('auto_shop_'+name+'.html')).read_text()
  branch=sources[ss]['title'].split('店')[0]+'店'
  assert norm(branch) in norm(snap[i]['official_name']),(i,branch)
  pit[i]={'source_id':ss,'image_source_id':ps,'observation':obs or '作業場受付の写真を掲載。機械種別は断定しない。','scope':'公式個店写真の記録。現在の稼働・能力・機種・空き枠は未確認。'}
  if obs:add(i,'auto_in_car_pit',ps,{'equipment':obs+'。AUTO IN個店ページに紐付く2025年の掲載画像。現在の稼働・能力・機種・台数・利用可否は未確認。'},EXACT)
 # Outlet comparisons from lists and detail, including older display month. No new store/service rows.
 lists={k:html.parse(str(prior/(k+'.html'))) for k in ('k_outlet','k_outlet_kitchen')}
 ls={k:source(k,base=prior) for k in lists}
 outlet=[]
 for fn,url in json.loads((src/'outlet_selected_all_urls.json').read_text()).items():
  if fn.startswith('outlet_124_'):continue
  i='kohnan:'+fn.split('_')[1];sid=source(fn);assert sources[sid]['url']==url
  t=txt(fn);a=re.search(r'展示店舗：\s*([^\n]+)\s*([^\n]+)\s*展示月\s*([^\n]+)',t)
  assert a,(fn,t[:1000]);store,title,month=a.groups()
  assert norm(store).replace('コーナン','') in norm(snap[i]['official_name']) or (i=='kohnan:227' and '港北センター南店' in title), (i,store,snap[i]['official_name'])
  p=re.search(r'販売価格：\s*展示処分価格\s*([\d,]+)\s*円\s*（税抜）\s*([\d,]+)\s*円\s*（税込）',t)
  assert p,fn;yen=int(p.group(2).replace(',',''));listings=[]
  for k,tree in lists.items():
   for el in tree.xpath('//*[@onclick and contains(@onclick,"'+url+'")]'):
    x=norm(el.text_content());mm=re.search(r'([\d,]+)円\(税込\)',x);date=re.search(r'(\d{4}年\d+月\d+日)まで',x)
    if mm:listings.append({'source_id':ls[k],'taxin_yen':int(mm.group(1).replace(',','')),'valid_through_in_list':date.group(1) if date else None})
  assert listings,fn
  outlet.append({'store_id':i,'source_id':sid,'title':title.strip(),'display_month':month.strip(),'detail_taxin_yen':yen,'lists':listings,'price_conflict':any(x['taxin_yen']!=yen for x in listings),'remodeling_listed':(i,'remodeling') in matrix})
 assert len(outlet)==10
 d['tool_reform_outlet_review']={'tool_rental':{'source_ids':[tool,ws],'changed_store_fields':toolrows,'dual_workroom_store_ids':dual},'floor_search':{'source_id':floor,'stores':maps,'scope':'公式の売場検索は商品の売場位置を探す目的。商品在庫・サービス設備・当日受付の根拠にしない。'},'fixture_form_store_ids':fixture,'fixture_scope':desc,'pit_photos':pit,'outlet_products':outlet,'outlet_scope':'過去の展示月を記載した掲載商品。現在の展示・在庫・確定価格を保証しない。商品代と工事費・処分費は別。商品だけを購入する場合、取り外しは購入者。工事エリア・現物・傷・価格は展示店舗に確認。'}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('tool fields',collections.Counter(k for v in toolrows.values() for k in v),'fixture',len(fixture),'pit',sum(v['observation']!='作業場受付の写真を掲載。機械種別は断定しない。' for v in pit.values()),'outlet',len(outlet),'conflicts',sum(x['price_conflict'] for x in outlet))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

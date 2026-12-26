"""Exact supported recycling routes, photo-booth details and fixture compatibility."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='spe:';STATUS='soil_photo_equipment_20261226'
DIRECT='store_specific_official_directory';COMMON='provider_policy_for_verified_store';LIMIT='purpose_limited_chain_policy'
def main(src,prev):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 norm=lambda s:re.sub(r'\s+','',unicodedata.normalize('NFKC',s or '')).replace('ヶ','ケ')
 addr=lambda s:re.sub(r'番地の|番地|丁目|番|号|[-−ー‐]|の|大字|字','',norm(s))
 def txt(k,f=src):return (f/(k+'.txt')).read_text()
 def source(k,f=src,ext='html',kind='direct_official_public_page_reviewed'):
  sid=P+k
  if sid not in sources:
   m=json.loads((f/(k+'.json')).read_text());raw=(f/(k+'.'+ext)).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,svc,sid,fields,scope):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 # New official closure notice: the old retail EC route is NOT the photo provider or reform site.
 close=source('d_online_close',ext='pdf',kind='direct_official_company_release_reviewed')
 t=norm(txt('d_online_close'))
 assert all(term in t for term in ['2026年11月5日','このまま閉店','店舗で受け取れるサービスの使いやすさ向上','開設の時期や詳しい内容は、決まりしだい']),t[:300]
 assert not [r for r in matrix.values() if r['chain']=='dcm' and r['service_id']=='store_pickup_order']
 closure={'source_id':close,'published_jst':'2026-12-15','suspended_from_jst':'2026-11-05','status':'old_dcm_online_closed','replacement_opening_date':None,'details':'旧DCMオンラインは2026年11月5日に停止後、12月15日の公式告知でそのまま閉店。新版の開設日は未公表。旧通販の通常店舗受取・新規注文は利用できる前提にしない。DCM実店舗、会員制度、アプリ、ポイントは継続。別サービスの日本ジャンボーによるスマホプリントとリフォーム専用サイト仮受付は、旧通販の閉店を理由に終了とは扱わない。'}
 # DCM soil official page links both exact store list and product JAN table.
 soil=source('d_soil');lista=source('d_soil_stores',ext='pdf',kind='direct_official_linked_store_directory_pdf_reviewed');products=source('d_soil_products',ext='pdf',kind='direct_official_linked_product_directory_pdf_reviewed')
 tree=html.parse(str(src/'d_soil.html'))
 for item in ('tenpo.pdf','fuyoudo.pdf'):assert tree.xpath('//a[contains(@href,$item)]',item=item)
 assert all(x in txt('d_soil') for x in ['不要用土回収対象商品','購入した商品の空袋','異物','サービスカウンターまたは園芸カウンター'])
 directory=[l for l in txt('d_soil_stores').splitlines() if re.search(r'\d{2,4}-\d{2,4}-\d{4}\s*$',l)];assert len(directory)==165
 soil_stores={}
 for i,st in stores.items():
  if st['chain_key']!='dcm':continue
  rows=[l for l in directory if norm(st['official_name']) in norm(l)]
  if not rows:continue
  assert len(rows)==1
  l=rows[0];phone=re.search(r'(\d{2,4}-\d{2,4}-\d{4})\s*$',l).group(1);j=i.split('_')[-1]
  host=source('d_'+j);assert sources[host]['url']==st['source_url']
  tr=html.parse(str(src/('d_'+j+'.html')))
  assert 'tel:'+phone in tr.xpath('//a[starts-with(@href,"tel:")]/@href')
  same=addr(st['address']) in addr(l)
  if not same:
   assert i=='dcm:03_4302' and '品川区勝島1616' in addr(st['address']) and '品川区勝島1616' in addr(l) and 'WIRA' in norm(l),(i,l)
  soil_stores[i]={'source_id':lista,'host_source_id':host,'directory_row':norm(l),'official_name':st['official_name'],'address':st['address'],'phone':phone,'building_notation_variant':not same}
 assert len(soil_stores)==9
 jan=[]
 for l in txt('d_soil_products').splitlines():
  m=re.search(r'(\d{13})\s+(.+?)\s+(\d+L)\s*$',l)
  if m:jan.append({'jan':m.group(1),'product_name':' '.join(m.group(2).split()),'capacity':m.group(3)})
 assert len(jan)==15 and len({x['jan'] for x in jan})==15
 kw=source('k_waste');ko=source('k_order')
 assert all(x in txt('k_waste') for x in ['鉢・プランター','お買上げ1点につき同等品1点','店舗により異なる','キャンプデポ店舗ではBBQコンロのみ'])
 assert '「領収証※1」または' in txt('k_order') and 'ご注文商品発送のお知らせ' in txt('k_order')
 cf=source('c_soil');cc=source('c_katori');cs=source('c_store');cp=source('c_katori_pdf',ext='pdf',kind='direct_municipal_linked_service_leaflet_reviewed')
 assert all(x in txt('c_soil') for x in ('香取小見川店','2026年12月19日','2027年6月30日','カインズ以外で購入した園芸用土でもOK','カインズ会員限定'))
 assert '家庭で不要となった園芸用土を無料で回収する実証事業' in txt('c_katori')
 assert '香取小見川店 20261219〜20270630' in txt('c_katori_pdf') and '異臭が' in txt('c_katori_pdf')
 # Supplemental services do not enlarge the 157-store, fixed service condition matrix.
 soil_review={'outside_fixed_condition_denominator':True,'kohnan_pot':{'source_ids':[kw,ko],'condition':'ホームセンターコーナン・ホームストックで対象の鉢・プランターを買替え、同等品を1購入点につき1点、店頭へ持参する無料引取。店舗・品目の例外あり、サービスカウンターへ事前確認。PRO対象一覧に鉢の記載なし、CAMP DEPOTはBBQコンロのみ。使用済み土はこの対象一覧に明記されない。eショップ購入時は領収証または商品発送のお知らせメールと引取品を店舗へ持参。宅配時引取・土入り鉢の受入は未確認。'},'dcm_soil':{'source_ids':[soil,lista,products],'directory_total_stores':165,'target_product_count':15,'exact_selected_stores':soil_stores,'products':jan,'condition':'DCMの回収対象マーク付きの購入商品袋に不要用土を戻し、石・根・プラスチック等を除いて指定店舗サービスまたは園芸カウンターに持参。対象マーク・JAN・元袋を確認。汎用袋や他店購入品の無条件回収は未確認。'},'cainz_soil':{'source_ids':[cf,cc,cs,cp],'outside_fixed_stores':True,'pilot_store_name':'カインズ香取小見川店','valid_from':'2026-12-19','valid_through':'2027-06-30','fees_yen':0,'member_required':True,'condition':'会員限定、対象店舗で家庭の使用済み園芸用土（他店購入可）を無料回収。異物を除き空袋等へ入れ、屋外園芸レジで受付、ふるい後専用回収袋へ。石・鉢底ネット・植物根等と異臭肥料（豚ぷん・牛ふん等）は対象外例。対象外品は持ち帰る。香取小見川店の自治体実証期間は2026年12月19日〜2027年6月30日。期間終了後・新規対象店は公式で確認。'}}
 # Current manufacturer branch pages give exact 24h opening rather than the host store's hours.
 photo={}
 for i,k,n,place,ad in [
 ('dcm:01_0305','dnp_nishio','DCM西尾店','西尾市役所前DCM西尾店正面入口右','愛知県西尾市丁田町杢左28番地'),
 ('dcm:01_0308','dnp_toyota','DCM豊田店','DCM豊田店店舗正面出入口横','愛知県豊田市上挙母4-1-1'),
 ('dcm:01_0281','dnp_atsuta','DCM熱田','DCM熱田店屋外','愛知県名古屋市熱田区花表町2103-1')]:
  t=txt(k);sid=source(k)
  assert n in t and ad in t and place in t and '営業時間\n24時間' in t and '2026年12月25日' in t
  assert any('Ki-Re-i' in f['value'] for f in matrix[i,'certificate_photo']['fields']['provider'])
  add(i,'certificate_photo',sid,{'service_hours':'設置事業者DNP公式個別ページ（掲載データ2026-12-25）に証明写真機の営業時間24時間と明記。'+place+'。施設出入口・臨時休止・故障時の利用は別確認。ホームセンターの営業時間とは区別。','equipment':'DNP公式の個別機設置位置：'+place+'。マイナンバー直接申請・Withスマホ・QR決済・エクセレントモード・クーポン対応の掲載を確認。'},DIRECT)
  photo[i]={'source_id':sid,'location':place,'published_service_hours':'24時間','access_not_guaranteed':True}
 # Passport image acceptance rules are a purpose constraint, not a restriction on using the booth.
 me=source('me_passport_requirements');mofa=source('mofa_passport')
 assert 'Photo ME / Photomaton' in txt('me_passport_requirements') and 'パスポート' in txt('me_passport_requirements')
 assert '顔の形状や特徴が変わる加工' in txt('mofa_passport') and '美白処理' in txt('mofa_passport')
 me_rows=[]
 for (i,service),r in matrix.items():
  if service!='certificate_photo' or not any('ME Group Japan' in f['value'] for f in r['fields'].get('provider',[])):continue
  add(i,service,mofa,{'prohibited':'パスポートオンライン申請に使う写真に限る提出条件：外務省は顔の形状や特徴が変わる加工（目の拡大、美白処理、ほくろ等の修正、輪郭補正など）を不可と案内。証明写真機で加工モードを選べることと申請用写真の適合は別。一般撮影禁止ではなく提出先条件。'},'national_policy_not_store_confirmed')
  me_rows.append(i)
 # Real fixture types, not customer tool rental or unverified staff tools.
 fan=source('d_blog_fan',prev);washer=source('d_blog_washer',prev);gas=source('d_blog_gas',prev);bidet=source('d_blog_bidet',prev)
 assert '天井埋込型パイプファン' in txt('d_blog_fan',prev) and '壁付パイプファン' in txt('d_blog_fan',prev) and '原則同一メーカーの後継品番' in txt('d_blog_fan',prev)
 assert '8,000円' in txt('d_blog_fan',prev) and '10,000円' in txt('d_blog_fan',prev) and '既設品処分費' in txt('d_blog_fan',prev)
 prior=d['reform_product_route_review'];helper={}
 for i,types in prior['dcm_store_routes'].items():
  if (i,'living_support') not in matrix:continue
  if i not in {'dcm:02_4562','dcm:03_0137','dcm:03_0205','dcm:03_0208','dcm:03_0706','dcm:03_3002','dcm:03_3003','dcm:03_3004','dcm:03_3005','dcm:03_3006','dcm:03_3009','dcm:03_3011','dcm:03_3012','dcm:03_3014','dcm:03_3103','dcm:03_3108'}:continue
  route=types['換気扇'];assert route['source_id'] in sources
  add(i,'living_support',fan,{'equipment':'住まいるヘルパーの換気扇取付交換の対象設備例：台所一般換気扇（フード有・無）、壁付パイプファン、天井埋込型パイプファン。公式製品別受付フォームで当店所在地と名称一致。パイプファン・天井埋込型は原則同メーカー同型番/後継品に交換、補強・新設は見積。現場の施工対象機器であり、店頭設備・貸出工具・スタッフ使用工具は未確認。'},LIMIT)
  helper[i]={'product_form_source_id':route['source_id'],'service_source_id':fan}
 assert len(helper)==16
 d['soil_photo_equipment_review']={'dcm_online_closure':closure,'soil_routes':soil_review,'dnp_exact_hours':photo,'passport_photo_source_ids':[me,mofa],'passport_photo_store_ids':me_rows,'helper_target_equipment':helper,'helper_price_sources':[fan,washer,gas,bidet]}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('soil exact',len(soil_stores),'JAN',len(jan),'DNP 24h',len(photo),'ME passport',len(me_rows),'helper equipment',len(helper))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

"""Current BenBen service graphics, exact DCM duty evidence, distinct online/aftercare alternatives."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='bar:';STATUS='benben_aftercare_routes_20261226'
EXACT='store_specific';COMMON='chain_policy_for_listed_service';DIRECT='store_specific_official_directory'
def main(old,src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or '')).replace('ヶ','ケ')
 def addr(s):return re.sub(r'(番地の|番地|丁目|丁|番|号|[-−ー‐?]|の|大字|字)','',norm(s).translate(str.maketrans('一二三四五六七八九','123456789')))
 def txt(k,f=src):return (f/(k+'.txt')).read_text()
 def source(k,f=src,ext='html',kind='direct_official_public_page_reviewed'):
  sid=P+k
  if sid not in sources:
   m=json.loads((f/(k+'.json')).read_text());raw=(f/(k+'.'+ext)).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,svc,sid,fields,scope=EXACT):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 # Both the current named branch directory and the branch's own specialist card must agree.
 official=source('d_handyman',old);picture1=source('bb_1',ext='jpg',kind='direct_official_service_image_visually_reviewed');picture5=source('bb_5',ext='jpg',kind='direct_official_service_image_visually_reviewed')
 assert '※厚別東店では靴修理を実施しておりません。' in txt('d_handyman',old)
 directory=html.parse(str(old/'d_handyman.html'))
 assert directory.xpath('//img[@src="/images/service/handyman/01.jpg"][@alt="靴修理"]') and directory.xpath('//img[@src="/images/service/handyman/05.jpg"]')
 benben={}
 for j in ('3012','3011','3108','3206'):
  i='dcm:03_'+j; host=source('d_'+j);st=stores[i]
  assert sources[host]['url']==st['source_url'] and norm(st['official_name']) in norm(txt('d_'+j))
  assert norm(st['official_name']) in norm(txt('d_handyman',old))
  assert '便利屋ベンベン' in txt('d_'+j) and '時計の電池交換' in txt('d_'+j) and '厚別東店では靴修理を実施しておりません' in txt('d_'+j)
  svc=['key_making','watch_battery','nameplate_making']+([] if j=='3012' else ['shoe_repair'])
  grouped='個店公式の便利屋ベンベン専門窓口では、合鍵・表札の作成、腕時計電池交換'+('（厚別東店は靴修理なし）' if j=='3012' else '、靴修理')+'を別々の有料サービスとして案内。複数の相談先を同一店舗内で比較できるが、同時作業・セット価格・受付時間は未確認。'
  for s in svc:
   fields={'combination':grouped}
   if s!='nameplate_making':fields['procedure']='当店の公式専門コーナー「便利屋ベンベン」に当該サービスの相談先が掲載。作業可否・見積・受取予定を個別確認。専用受付時間・予約・即日完了は未確認。'
   add(i,s,host,fields)
  add(i,'watch_battery',picture5,{'bring_items':'公式ベンベン案内画像は腕時計の電池交換を明示。対象は腕時計本体。交換電池の持参要否、対応機種、他店購入品の受付条件は未確認。'},COMMON)
  if j!='3012':
   add(i,'shoe_repair',picture1,{'carry_in':'公式ベンベン案内画像は履き慣れた靴の修理を案内。使用済みの靴が修理対象であることを確認。ただし購入店、材質、破損範囲、受付条件は個店確認。','bring_items':'修理を希望する履き慣れた靴本体が作業対象。画像は靴底修理例を示すが、特定部材・靴種・料金・持参書類の条件は未確認。'},COMMON)
  benben[i]={'branch_source_id':host,'directory_source_id':official,'service_ids':svc,'shoe_repair_explicit_exclusion':j=='3012'}
 # DCM's own recruiting site identifies staff duties, not an availability timetable.
 matched_jobs=json.loads((src/'matched_jobs.json').read_text())
 jobs=[]
 def resolve(k,i,needle):
  m=next(x for x in matched_jobs.values() if x['key']==k);assert m['id']==i
  content=txt(k);st=stores[i];assert norm(st['official_name']) in norm(content) and addr(st['address']) in addr(content),(k,st['address'])
  if i=='dcm:03_3006':
   # The job page displays one hyphen as '?'; verify exact official host telephone as well.
   host=html.parse('/tmp/gap9/event_dcm-03_3006.html')
   assert 'tel:011-858-1700' in host.xpath('//a[starts-with(@href,"tel:")]/@href') and '011-858-1700' in content
  assert needle in norm(content),(k,needle)
  sid=source(k,kind='direct_employer_authored_recruitment_profile_reviewed')
  jobs.append({'store_id':i,'source_id':sid,'duty_text_verified':needle});return sid
 for i,k in [('dcm:03_3006','j_03_3006_M0001357'),('dcm:03_3011','j_03_3011_M0002630')]:
  sid=resolve(k,i,'大型機械(パネルソー、クロスカットソー丸ノコ盤、自動カンナ、バンドソー)などを使用して木材カット、加工工作')
  add(i,'staff_wood_processing_workshop',sid,{'equipment':'個店公式求人がマイスター工房でのパネルソー、クロスカットソー・丸ノコ盤、自動カンナ、バンドソー等の使用業務を記載。スタッフ作業用設備の情報。機種、最大寸法、稼働状態、利用者のセルフ使用は未確認。','worker':'個店の公式募集はマイスター工房での木材加工担当。現在の採用充足・作業担当の在店や作業受付枠は未確認。'},DIRECT)
  add(i,'wood_cut',sid,{'combination':'通常の木材カットとは別の相談経路として、同店舗のマイスター工房で大型機械を用いた木材加工業務の公式求人を確認。特殊加工の可否・費用は工房へ確認。通常カットにすべての設備が使えることは保証しない。'},DIRECT)
 sid=resolve('j_01_0302_M0000280','dcm:01_0302','接客対応、木材などのカット作業')
 add('dcm:01_0302','wood_cut',sid,{'provider':'DCM21瑞穂店の公式資材・工具売場担当募集に木材等のカット作業が明示。個店の担当売場を確認。実際の担当者・受付枠は未確認。','procedure':'木材カット相談は当該店の資材・工具売場へ。公式募集の具体業務で確認した相談経路であり、対象材・寸法・当日受付を確約しない。'},DIRECT)
 for i,k in [('dcm:03_3006','j_03_3006_M0002073'),('dcm:01_0251','j_01_0251_M0000401')]:
  sid=resolve(k,i,'自転車の修理が主な仕事です。')
  add(i,'bike_repair',sid,{'procedure':'個店公式求人の自転車売場業務に問い合わせ対応と自転車修理を明示。売場へ症状を相談する経路を確認。修理受付時刻・予約・部品在庫・当日修理などは未確認。','provider':'当該DCM個店の自転車売場担当募集が修理業務を明示。担当者の在店や資格は未確認。'},DIRECT)
 sid=resolve('j_03_6101_M0000073','dcm:03_6101','DIY教室(ワークショップ)の運営、お客さまが自由に使える工作スペースの管理、加工室での木材カット作業')
 for s in ('diy_class','wood_cut','self_workshop'):
  add('dcm:03_6101',s,sid,{'combination':'DCM DIY placeの公式求人はDIY教室の運営、自由工作スペース管理、加工室での木材カットを別業務として明示。同じ施設内に複数の相談・作業経路があるが、一括予約、同時利用、材料・料金の共通扱いは未確認。'},DIRECT)
 for i,k in [('dcm:03_3006','j_03_3006_M0001356'),('dcm:03_3004','j_03_3004_M0001161'),('dcm:03_0706','j_03_0706_M0001208')]:
  sid=resolve(k,i,'お問い合わせ対応、売場案内、配達手続き')
  add(i,'product_delivery',sid,{'procedure':'公式の個店採用案内でサービスカウンターの配達手続き業務を明記。店頭の同窓口へ配送先・商品を相談できる経路。実配送担当・配送費用・配送区域・日程は未確認。'},DIRECT)
 for i,k in [('dcm:03_3011','j_03_3011_M0002585'),('dcm:03_3003','j_03_3003_M0003208')]:
  sid=resolve(k,i,'店内でお客様のご相談受付・アドバイス')
  add(i,'welfare_support_department',sid,{'procedure':'当該店の福祉サポートショップの公式募集は福祉用具相談受付と助言を店内で行う業務を明示。相談員の在店・予約・その場での貸与契約は未確認。','worker':'個店公式募集は福祉用具専門相談員を対象とし、無資格者の勤務しながらの資格取得も案内。個人の資格保有や当日在店を保証しない。'},DIRECT)
 # K aftercare: match municipality, not a store service or actual emergency location.
 plan=source('k_cycle_plan',old);pickup=source('k_bike_pickup',old)
 t=txt('k_cycle_plan',old)
 for needle in ('新車お買い上げ当日のみご加入','あわせて年間3回まで','6,900円','3,900円','無料搬送距離10㎞まで','現場点検、サドル・ハンドル調整','キャンセル費用は発生いたしません'):
  assert needle in t,needle
 tr=html.parse(str(old/'k_cycle_plan.html'));areas={}
 for h in tr.xpath('//div[@id="area_06"]//h4[contains(@class,"__hdg_04")]'):
  a=norm(h.text_content());rows={norm(x.text_content()) for x in h.xpath('../ul/li')}
  if rows:areas[a]=rows
 route={}
 for i in d['cycle_delivery_review']['k_bike_purchased_plan_combination']:
  st=stores[i];found=norm(st['municipality']) in areas.get(norm(st['prefecture']),set())
  route[i]={'prefecture':st['prefecture'],'municipality':st['municipality'],'status':'published_municipality_match' if found else 'municipality_not_found_in_list'}
  text='新車購入当日に加入できるコーナン自転車あんしんプラン通常版の別ルート：1年3,900円、3年6,900円（税込）。ライト版に出張修理なし。搬送と出張修理は合計年3回まで、無料搬送10kmまで。専門業者の現場作業、部品代有料の場合あり。'
  text+=('公式の出張修理対象市区町村一覧に当該店舗所在地 '+st['municipality']+' を照合。ただし実際の故障場所が対象地域か別確認。' if found else '公式の出張修理対象市区町村一覧に当該店舗所在地 '+st['municipality']+' の名称は確認できず。実際の故障場所について公式へ確認。')
  text+='通常の店頭簡易修理や当日の到着・完了を保証しない。'
  for s in ('bike_repair','store_pickup_order'):
   assert 'combination' not in matrix[i,s]['unknown_fields'],(i,s)
   add(i,s,plan,{'combination':text},'purpose_limited_chain_policy')
 assert len(route)==62 and [i for i,v in route.items() if v['status']!='published_municipality_match']==['kohnan:381']
 aftercare={'source_ids':[plan,pickup],'stores':route,'matched_store_municipality_rows':61,'unique_matched_municipalities':len({(v['prefecture'],v['municipality']) for v in route.values() if v['status']=='published_municipality_match'}),'new_purchase_enrollment_same_day':True,'normal_1y_yen':3900,'normal_3y_yen':6900,'annual_combined_call_limit':3,'free_transport_km':10,'lite_mobile_repair':False,'details':'店頭通常修理と別制度。パンク・チェーン調整・ブレーキ調整等の対象作業あり、部品等は有償の場合があり事前に費用提示・同意。現場点検・サドル・ハンドル調整は対象外。現場で直せない場合は搬送を別手配、費用提示後キャンセル可（キャンセル費なし）。出張先の対象地域・到着時間・部品在庫は確認要。'}
 # Official PDF currently linked from the DCM page, newly acquired: separate plan choices.
 d_plan=source('d_cycle_insurance');d_pdf=source('d_cycle_terms_0',ext='pdf',kind='direct_official_linked_terms_pdf_reviewed')
 policy=norm(txt('d_cycle_terms_0'))
 assert all(v in policy for v in ['修理工賃が50%off','部品代、自転車運搬料','チェーン注油','20%','30%','新車購入の']),policy[:250]
 assert 'cyclemaintenancepac2024.pdf' in (src/'d_cycle_insurance.html').read_text()
 d_stores=d['cycle_delivery_review']['cycle_department']
 for i in d_stores:
  add(i,'bike_repair',d_pdf,{'fee_scope':'DCM公式の購入時加入型パックPDF（現行公式ページからリンク）ではセット加入の修理工賃50%引、安心サイクリング単体20%引、安心防犯単体30%引。修理に必要な部品代・自転車運搬料等は工賃の割引対象外。個店の一般工賃・加入料は未確認。','quantities':'各パックの点検調整無料と工賃割引は1年間。指定箇所の点検、増し締め、チェーン注油、ブレーキ・変速調整等が無料。一般修理と別条件。'},'purpose_limited_chain_policy')
 d_aftercare={'source_ids':[d_plan,d_pdf],'store_ids':d_stores,'new_purchase_enrollment_same_day':True,'check_adjustment_years':1,'labor_discount_set_percent':50,'labor_discount_cycling_only_percent':20,'labor_discount_security_only_percent':30,'exclusions':'修理部品代・自転車運搬料等は工賃割引対象外。加入料、通常工賃、実際の受付時刻は未確認。'}
 # December coupons are dated supplementary price-policy context only, not durable field coverage.
 cp=source('k_plus_coupon');cpt=txt('k_plus_coupon')
 assert '2026/12/21（月）～12/31（木）' in cpt and 'トリミング料金、ホテル料金等' in cpt and '配達等のサービス料金' in cpt and 'ネットで注文店舗で受取サービス' in cpt
 coupons={'source_ids':[cp],'valid_from':'2026-12-01','valid_through':'2026-12-31','current_period_from':'2026-12-21','not_a_general_price_rule':True,'details':'2026年12月のコーナンプラス会員200円引（3,000円以上）・1点10%引（3万円未満）の各クーポンでは、配達等サービス料金、トリミング料金、ホテル料金等、工事代金、免税販売が割引対象外。eショップ注文・ネット店舗受取も対象外。店頭商品代と手数料・提供者独自割引は別。2027年以降や個別サービスの通常料金へ転用しない。'}
 # DCM online photo alternative: not the store's onsite photo service, not counted in matrix.
 photo_ids=[source(k,old) for k in ('photo_home','photo_faq','photo_price','photo_app','photo_pay','photo_law','photo_cart')]
 assert '日本ジャンボー株式会社' in txt('photo_law',old) and 'スマホプリントはこちらから' in txt('photo_app',old)
 assert '2週間後のお渡し' in txt('photo_home',old) and '2027年1月12日' in txt('photo_home',old) and '送料はかかりません' in txt('photo_pay',old)
 assert '999枚まで' in txt('photo_faq',old) and '50枚まで' in txt('photo_faq',old)
 pt=txt('photo_price',old)
 assert '1〜29枚' in pt and '36円' in pt and '20円' in pt and '同じサイズを30枚以上' in pt
 photo={'source_ids':photo_ids,'provider':'日本ジャンボー株式会社','store_selection_status':'login_required_store_not_verified','store_ids':[],'onsite_service':False,'membership_required':True,'standard_notice':'トップの通常納期は注文後10日。別のお支払い・納期ページには北海道・四国・九州は8日の記載もあるが、同ページの後段は10日表示。個別の実際の納期は注文画面で確認。','holiday_notice':'2026年12月21日～2027年1月12日注文分は2週間後店頭渡し（トップ最新告知）。','holiday_from':'2026-12-21','holiday_through':'2027-01-12','payment':'選択した受取店舗で写真を受け取る際に支払い、送料なし。','size_price_example':{'eligible_sizes':['L','カード','DSC','ましかく'],'one_to_29_taxin_yen':36,'same_size_30_plus_taxin_yen':20,'example_29_yen':1044,'example_30_yen':600},'image_conditions':'JPEG・PNG・GIF静止画。1回アップロード999画像まで、1画像50枚まで。クラウド上の画像は端末へ保存してからアップロード。店舗受取先はログイン後選択であり当対象店の選択可否は未確認。一般の店内即時プリントではない。'}
 d['benben_aftercare_review']={'benben_stores':benben,'exact_jobs':jobs,'aftercare':aftercare,'dcm_aftercare':d_aftercare,'dated_coupon_context':coupons,'photo_online_alternative':photo,'jobs_screened':len(matched_jobs)}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('benben',len(benben),'job sources',len(jobs),'aftercare',len(route),'photo distinct alternative')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

"""Resolve additional short-stay, care-device and home improvement conditions.
Sources are branch-linked provider price tables, direct public pages or explicit
provider-authored plans. Do not promote lodging-only terms to short care.
"""
import hashlib,json,re,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from collections import Counter
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
SRC=Path('/tmp/gap19');RAW=Path('/tmp/pet-conditions');PDFTEXT=Path('/tmp/gap18/pdftext')
STATUS='shortcare_reform_20261226'
DIRECT='store_specific_provider_reviewed';PDF='store_specific_provider_pdf_service_reviewed';DIRECTORY='store_specific_official_directory';PROVIDER='provider_policy_for_verified_store';COMMON='chain_policy_for_listed_service'
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or ''))
def main():
 d=json.loads(FILE.read_text());previous={(r['store_id'],r['service_id'],f['field']) for r in d['records'] if r.get('status')==STATUS for f in r['fields']}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[r for r in d['sources'] if not r['id'].startswith('scr:')]
 sources={x['id']:x for x in d['sources']};p=read_purpose(ROOT)
 matrix={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 counts=Counter()
 def source(k,folder=SRC,retrieval='direct_official_public_page_reviewed'):
  sid='scr:'+k
  if sid not in sources:
   meta=json.loads((folder/(k+'.json')).read_text());raw=(folder/(k+'.html')).read_bytes()
   assert meta['status']==200 and meta['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':meta.get('url',meta.get('final_url')),'title':meta['title'],'sha256':meta['sha256'],'checked_jst':'2026-12-26','retrieval':retrieval};sources[sid]=v;d['sources'].append(v)
  return sid,(folder/(k+'.txt')).read_text()
 def add(i,svc,sid,fields,scope=DIRECT,page=None,supplement=()):
  assert (i,svc) in matrix and sid in sources,(i,svc,sid)
  r=matrix[i,svc]
  fs=[{'field':k,'value':v,'scope':scope,'source_id':sid,'source_page':page,'source_line':None} for k,v in fields.items() if k in r['unknown_fields'] or (i,svc,k) in previous or k in supplement]
  if fs:
   d['records'].append({'store_id':i,'service_id':svc,'source_id':sid,'fields':fs,'price_examples':[],'status':STATUS})
   for f in fs:
    if f['field'] not in supplement:counts[f['field']]+=1
 def pdf(i,anchor,fields,kind='trimming',supplement=()):
  sid=f'booking:kohnan:{i}:{kind}:pdf0';n=f'kohnan-{i}-{kind}-0'
  assert hashlib.sha256((RAW/(n+'.pdf')).read_bytes()).hexdigest()==sources[sid]['sha256']
  hit=[j+1 for j,t in enumerate((PDFTEXT/(n+'.txt')).read_text().split('\f')) if norm(anchor) in norm(t)]
  assert len(hit)==1,(i,anchor,hit)
  add('kohnan:'+str(i),'pet_temporary_care',sid,fields,PDF,hit[0],supplement)
 # Lower service rows first: short-stay clinic/desk conditions, not lodging claims.
 sid,t=source('land_ishi');assert 'ペットランド石川店' in t and '0138-47-3100' in t and '一時預かり（予約制）' in t
 add('dcm:03_3004','pet_temporary_care',sid,{'procedure':'個店公式で一時預かりは予約制。ペットランド石川店の電話0138-47-3100へ受付・空き確認。','service_hours':'ペット窓口は平日・土日祝10:00～19:00の個店案内。短時間預かりの最終受付・臨時変更は要確認。'})
 sid,t=source('land_hotel');assert '数時間だけお預かりする一時預かり' in t and '専門のドッグトレーナー' in t
 add('dcm:03_3004','pet_temporary_care',sid,{'quantities':'ペットランド共通案内で数時間の一時預かりコース（1晩以上のコースとは別）。石川店の最大時間・料金は未確認。','worker':'提供者共通案内では専門ドッグトレーナーが預かりを担当。個店の当日の人員・常駐時間は未確認。','combination':'提供者共通案内は買物中の短時間預かりを案内。宿泊、トリミングのセット条件は未確認。'},PROVIDER)
 sid,t=source('inagi_shop');assert 'DCM稲城押立店内' in t and '26東京都保第100212号' in t and '一時預かり（1時間）' in t and '1匹（1羽）につき1ケージ' in t
 i='dcm:12_0487';svc='pet_temporary_care'
 add(i,svc,sid,{'eligible_user':'一時預かりを含む料金表のROOM S・M・Lと、預かり条件として1年以内の必要な予防接種済みの健康なペット、ノミダニ予防確認を掲載。エキゾチックの1時間料金は表で確定できない。','prohibited':'同じ預かり料金表の注意では高齢犬、持病、体調不良の犬猫・エキゾチックは断る場合あり。必要予防接種の確認。','equipment':'1時間料金が掲載されたROOM S 55×70×55cm、M 55×70×85cm、L 115×70×120cm。実際の部屋の割当・空きは確認。','reservation':'一時預かりと宿泊の料金表下にペットホテル予約制と明記。1時間枠の予約方法・空きは窓口確認。','procedure':'受付窓口042-377-1981。預け時の料金支払と予約制案内。','service_hours':'ペット家族個店の窓口9:30～19:00。1時間預かりの最終受付は個別確認。'},DIRECT)
 # Lodging-only food/vet comments explicitly not transferred to hourly care.
 sid,t=source('inagi_book');assert '東京都稲城市押立1777-1DCM稲城押立店内' in t and '042-377-1981' in t
 add(i,'pet_hotel',sid,{'worker':'個店の予約案内では病院施設内にホテル部屋があり、獣医師とペットショップスタッフが連携。必要時は入院室移動相談。24時間常駐は未確認。'},DIRECT)
 sid,t=source('inagi_first');assert '持ち物（必ず必要なもの）' in t and '猶予証明' in t and '1回分ずつ小分け' in t and 'ご予約には会員登録が必要' in t
 add(i,'pet_hotel',sid,{'carry_in':'宿泊用はいつもの食事を1回分ずつ小分け、犬の首輪等とリード、猫のキャリー、服用中の薬・サプリ。玩具・タオル・トイレ用品は任意。','bring_items':'予約案内の必要物は接種証明（獣医師の猶予証明・抗体価結果も有効）、食事、犬首輪等・リード、猫キャリー、服用中の薬・サプリ。','procedure':'提供者のWEB・LINE予約は会員登録、日時・必要事項を入力し規約に同意。チェックイン時に接種証明。'},PROVIDER)
 # Combined hourly and lodging tables. Exact location titles retained.
 pdf(248,'一時預かり',{'carry_in':'預かり共通の案内で普段のフード・用品を持参。短時間中の給餌は未確認。','eligible_user':'犬猫は1～8歳。1年以内のワクチン証明、犬は狂犬病予防接種証明も持参。','bring_items':'1年以内のワクチン証明（犬は狂犬病も）と普段のフード・用品。','service_hours':'個店料金表に利用時間9時～19時。短時間の具体的空きは確認。','fee_scope':'税込、1時間につき猫・小型770円～、中型1,100円～、大型1,300円～。6時間以上は別区分。'},supplement=('fee_scope',))
 pdf(253,'一時預かり',{'carry_in':'犬猫の預かり共通案内で普段のフード・おもちゃ・ベッドまたはタオル持参。短時間中の給餌は未確認。','eligible_user':'犬猫原則1～10歳、犬は5種以上の混合・狂犬病、猫3種混合ワクチン証明。','prohibited':'未接種、ノミダニ未駆除、治療中・持病等は預かり不可の場合。','reservation':'預かりは予約優先、電話・来店で事前確認。','bring_items':'1年以内接種証明、身分証、普段のフード・おもちゃ・ベッドかタオル。','fee_scope':'猫と10kg未満小型犬は2時間まで550円、延長1時間毎550円（税込）。その他の体格は確認。'},supplement=('fee_scope',))
 pdf(803,'一時預かり',{'carry_in':'預かり共通で普段のフード・リード・ベッドかタオル持参、貸出なし。短時間中の給餌は未確認。','eligible_user':'犬猫1～8歳。犬5種以上混合と狂犬病、猫3種混合の接種証明。','prohibited':'ノミダニ未駆除、治療中・持病等で適切でないと判断された場合は預かり不可の場合。','reservation':'預かり共通の予約優先案内。電話・来店で事前確認。','bring_items':'1年以内接種証明・犬狂犬病証明、身分証、普段のフード・リード・ベッドかタオル。','fee_scope':'3時間以内の料金例：猫1,100円～、小型犬1,500円～、中型2,000円～、大型3,000円～（税込）。3時間以上にも別料金区分（境界は要確認）。'},supplement=('fee_scope',))
 for n in (279,348):
  pdf(n,'ご自宅にてご使用のフード',{'carry_in':'短時間料金を掲載した同じ預かり共通注意で普段のフード・おやつ・毛布・玩具の持参を推奨（必須とは記載なし）。短時間中の給餌は未確認。'})
 for n in (310,344,361):
  pdf(n,'下記の各項目に該当する場合は、お預かりすることができません',{'prohibited':'日帰り・宿泊共通の料金表注意：1年以内混合・年度内狂犬病未接種、体調不良・持病・負傷・障害・介護必要・通院・発情・外部寄生虫等は預かり不可。','reservation':'同じ日帰り・宿泊料金表でケージ数に限り、予約は先着順。短時間枠と空きを確認。','equipment':'日帰り・宿泊の料金表にはサイズ別ケージ、ケージ数に限り。個店ごとのLサイズ取扱い等は料金表を確認。','bring_items':'預かり料金表の共通持参物として身分証、1年以内混合ワクチン・狂犬病予防ワクチン接種証明。宿泊用食事等は短時間に転用しない。','purchase_condition':'同じ預かり料金表は当店出身以外の生後4カ月未満の犬猫を年齢制限対象とする。他の年齢層の当店購入義務は記載なし。'})
 pdf(219,'一時預かり（１時間以内）',{'eligible_user':'日帰り・宿泊料金表はS8kgまで、M15kgまで、L25kgまで。犬猫4カ月未満、犬小型13歳・中型10歳・大型8歳以上、猫8歳以上は対象外。','prohibited':'共通の預かり注意では指定ワクチン未接種、体調不良・持病・負傷・障害・投薬必要・発情・ノミダニ等は不可。','service_hours':'日帰り料金表と共通注意に預け入れと迎えは営業時間内と明記。','fee_scope':'税込：1時間以内S770円/M880円/L1,100円、以降30分毎S550円/M660円/L880円、営業時間内1日S2,970円/M3,520円/L4,620円。'},'hotel',supplement=('fee_scope',))
 pdf(831,'お預かり中に、万が一健康を害した場合',{'worker':'日帰り・時間預かり料金表に、体調急変時は緊急連絡先に連絡し獣医の治療、連絡がつかない場合も獣医指示で対応。治療費は利用者負担。'})
 # Exact named provider directory and registration concordance; desk hours, not cutoff.
 desk=[]
 for n in (147,151,153,168,201,215,286,289,321,347,41,85):
  i='kohnan:'+str(n);sid,t=source('kowa_'+str(n));r=matrix[i,'pet_temporary_care'];l=t.splitlines()
  legal=next(x['value'] for x in r['fields']['provider'] if '保管登録事業者として' in x['value'])
  op=next(x.split('名称',1)[1].strip() for x in l if x.startswith('名称') and ('株式会社' in x or '有限会社' in x));assert norm(op) in norm(legal),(i,op)
  assert 'ワンちゃんペットホテル' in t.split('当店のペット情報')[0] and 'コーナン' in t and '営業時間' in l
  address=next(' '.join(l[j+1:j+3]) for j,x in enumerate(l) if x=='所在地');lot=stores[i]['address']
  # Compare meaningful address suffix after normalizing common legal notation.
  simple=lambda a:re.sub(r'(番地の|番地|丁目|番|号|[-−ー‐]|の|\s)','',unicodedata.normalize('NFKC',a).replace('ヶ','ケ').translate(str.maketrans('一二三四五六七八九','123456789')))
  assert simple(lot) in simple(address) or simple(address.split('ホームセンター')[0]).replace('〒','')[-12:] in simple(lot),(i,lot,address)
  hrs=l[l.index('営業時間')+1];closed=l[l.index('休館情報')+1] if '休館情報' in l else ''
  add(i,'pet_temporary_care',sid,{'service_hours':f'同一保管事業者の個店ペット窓口通常時間 {hrs}（休館案内 {closed}）。店の一時預かり掲載と照合。短時間預かりの実際の最終受付は店舗確認。'},DIRECTORY);desk.append(i)
 # Welfare support: distinction between actual rental item and purchase of a new one.
 sid,t=source('welfare_rental');assert 'レンタル品その物の' in t and '新品をご購入することはできます' in t
 care=[i for i,s in stores.items() if (i,'welfare_support_department') in matrix]
 assert len(care)==7
 for i in care:
  add(i,'welfare_support_department',sid,{'purchase_condition':'DCM公式福祉レンタルQ&A：レンタル品そのものの買い取りは不可、新品を新規注文して購入可。その際にはレンタル契約を解約。介護保険を利用しない一般購入の案内もあり。'},COMMON)
 sid,t=source('sapporo_form');assert '指定事業者以外からの購入は支給対象外' in t and '介護保険被保険者証' in t and '居宅サービス計画' in t
 for i in ('dcm:03_3006','dcm:03_3011','dcm:03_3012'):
  add(i,'welfare_support_department',sid,{'bring_items':'札幌市の受領委任方式を選ぶ場合の申請書類：介護保険被保険者証、領収証、商品パンフレット、居宅サービス計画または福祉用具販売計画。排泄予測支援機器は追加書類。通常来店での必須携行品ではない。'},PROVIDER)
 # Confirm each remodel outlet in the service-filtered official directory.
 dr=[]
 sidb,t=source('ref_bath');assert all(x in t for x in ('現地調査調整','日程をご連絡','フィルムのみ1日','在来浴室2日／パネル4日','壁・浴槽・床は自由に組み合わせ可能','寒冷地、降雪地は冬季間の施工ができない場合'))
 sidm,mt=source('ref_menu');assert 'かんたん浴室リフォーム' in mt and any('kantan-yokushitsu-reform' in (a.get('href') or '') for a in html.parse(str(SRC/'ref_menu.html')).xpath('//a[@href]'))
 for i,s in stores.items():
  if s['chain_key']!='dcm':continue
  if (i,'remodeling') in matrix:
   ds=[]
   for f in sorted(SRC.glob('ref_dir_'+s['prefecture_code']+'*.html')):
    h=html.parse(str(f))
    if any(a.get('href')=='/shop/detail/'+i.split(':')[1]+'.html' and norm(a.text_content())==norm(s['official_name']) for a in h.xpath('//a[@href]')):ds.append(f.stem)
   assert len(ds)==1,(i,ds)
   sd,_=source(ds[0]);dr.append(i)
   add(i,'remodeling',sd,{'provider':'DCMの公式リフォームコーナー設置店舗検索で個店名・店舗コード一致。受付窓口は当店。実際の施工企業・担当者、工種の取扱いは現地見積で確認。'},DIRECTORY)
   add(i,'remodeling',sidb,{'reservation':'かんたん浴室リフォームの共通手順は専用フォーム相談→現地調査の日程連絡→現地調査・見積→契約→施工。来店予約や当日工事を保証しない。','combination':'かんたん浴室リフォームの壁・浴槽・床工法は自由に組合せ可能と公式案内。個別現場の適合・金額は見積。','quantities':'かんたん浴室の価格表は0.75坪浴室・浴槽850×1100mm（床パン含む）の基準例。一日作業9～17時目安、工期例はフィルム標準1日、在来浴室2日、パネル4日で下地等により変動。申込当日施工を意味しない。寒冷・降雪地では冬季施工不可の場合あり。','delivery':'かんたん浴室は現地調査で寸法・状態を確認し、契約後に現場施工。在宅施工可だが溶剤臭の場合あり。製品のみの配送サービスとは別。'},COMMON)
  if (i,'living_support') in matrix:
   add(i,'living_support',sidb,{'reservation':'住まいるヘルパーメニューからリンクするかんたん浴室リフォームでは、問い合わせ後に現地調査日程の連絡・調整、見積、契約、施工。浴室工種に限る受付例、その他工種の予約条件は別。'},COMMON)
 assert len(dr)==34

 # Provider-authored listing on a booking platform, not ratings or availability.
 for i,key,branch in [('dcm:03_3011','clay_has_jalan','発寒追分通店内'),('dcm:03_3012','clay_ats_jalan','厚別東店内')]:
  sid,t=source(key,retrieval='provider_authored_booking_plan_reviewed')
  assert branch in t and '発送することもできます（※送料は別途）' in t and '焼成まで約１か月' in t
  add(i,'culture_class',sid,{'delivery':'発寒・厚別それぞれの電動ろくろ午前体験の提供者掲載プランは、焼成約1か月後に教室引取または送料別で発送可。実際の完成日・送料は確認。','prohibited':'電動ろくろ午前体験のプランは対象年齢9歳以上（小学3年生以上の案内）。他の体験の年齢条件は別。'},DIRECT)
 sid,t=source('clay_min_jalan',retrieval='provider_authored_booking_plan_reviewed')
 assert 'クレイスペースみなみ野陶房' in t and '作品１点を作る' in t and '30〜60分の陶芸お試しプラン' in t
 add('dcm:03_3206','culture_class',sid,{'quantities':'提供者掲載のプチ陶芸体験は作品1点、30～60分、税込2,000円のプラン例。通常手びねり・電動ろくろとは別。'},DIRECT)
 # Separate-provider and tax-free investigations not used to infer generic conditions.
 d['shortcare_reform_review']={'reform_directory_ids':dr,'shortcare_desk_ids':desk,'field_additions':dict(counts)}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('reviewed',len(dr),len(desk),dict(counts))
if __name__=='__main__':main()

"""Review applicable public-road rules and independent current pet provider directories.
No claim about individual rental acceptance, booking, or vehicle specs based on law.
"""
import hashlib,json,re,sys,unicodedata,collections
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json';P='trpd:';STATUS='truck_road_pet_directory_20261226'
LAW='national_policy_not_store_confirmed';EXACT='store_specific_official_directory'
def main(src,vehicle):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};snap={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 old=read_purpose(ROOT);matrix={(r['store_id'],r['service_id']):r for r in old['condition_matrix']}
 norm=lambda x:re.sub(r'\s+','',unicodedata.normalize('NFKC',x))
 addr=lambda x:re.sub(r'番地の|番地|丁目|番|号|[-−ー‐]|の|大字|字','',norm(x).translate(str.maketrans({'二':'2','六':'6'})))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html'):
  sid=P+k;m=json.loads((src/(k+'.json')).read_text());b=(src/(k+'.'+ext)).read_bytes()
  assert m['status']==200 and m['sha256']==hashlib.sha256(b).hexdigest(),k
  if sid not in sources:
   sources[sid]={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':'direct_official_public_page_reviewed'}
   d['sources'].append(sources[sid])
  return sid
 def add(i,svc,sid,fields,scope):
  assert (i,svc) in matrix and sid in sources
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 licence=source('police_licenses');ishi=source('police_ishikawa');myna=source('police_myna');load=source('police_load');cainz=source('cainz_truck')
 assert all(x in txt('police_licenses') for x in ('3.5トン未満','2トン未満','5トン未満','8トン未満','必ず車検証を目で見て確認','車両総重量又は最大積載量のどちらかが基準を超えていれば'))
 assert all(x in txt('police_ishikawa') for x in ('平成29年3月12日','最大積載量','乗車定員の3点を確認','5トン限定準中型免許','8トン限定中型免許'))
 assert '免許証又はマイナ免許証のいずれかを携帯する必要があります' in txt('police_myna')
 assert all(x in txt('police_load') for x in ('積載物の重量、大きさ、積載方法','自動車検査証等に記載された最大積載量','1','警察署長'))
 assert all(x in txt('cainz_truck') for x in ('最長120分','走行距離80km','121分～180分：2,000円','電話でのサービスカーご利用のご予約はお受けできません','車両借用書','国内運転免許','レシートを確認','閉店時刻の120分前'))
 rows={};counts=collections.Counter()
 for i in d['vehicle_branch_review']['service_rows']['truck_rental']:
  st=snap[i];r=matrix[i,'truck_rental'];assert r['capability_evidence']=='direct_listing' and st['chain_key']=='kohnan'
  options=sorted({e['raw_name'] for e in st['listings']['truck_rental']['evidence']});assert options and all('トラック貸出' in v for v in options)
  counts.update(options);rows[i]={'vehicle_labels':options,'individual_card_source_id':'vbranch:k_'+i.split(':')[-1],'public_road_rule_source_ids':[licence,ishi,myna,load],'rental_contract_conditions_unknown':True}
  assert rows[i]['individual_card_source_id'] in sources
  # The licence qualification, documents carried for driving and physical load
  # prohibition are separate actual conditions, not proof of rental acceptance.
  # Enrich all rows consistently (idempotent). Already-populated cells do not count.
  add(i,'truck_rental',licence,{'eligible_user':'公道を運転する条件（警察公式）：車検証の車両総重量・最大積載量・乗車定員と本人の免許区分・限定条件の一致が必要。新普通免許は総重量3.5t未満・積載2t未満・定員10人以下。1.5t等の店頭表示のみで適合を判定しない。店頭の貸出資格・年齢等は別途確認。'},LAW)
  add(i,'truck_rental',myna,{'bring_items':'公道で自ら運転する際は本人の運転免許証またはマイナ免許証を携帯（警察庁）。店頭での提示・レシート・申込書・マイナ免許証の受付運用は未確認。'},LAW)
  add(i,'truck_rental',load,{'prohibited':'公道で車検証の最大積載量や法定寸法・積載方法等を超過した運転は原則禁止（奈良県警、制限外は所轄警察署長の許可が必要な場合あり）。貸出車の実積載・寸法、個店の利用禁止事項は未確認。'},LAW)
 assert len(rows)==104 and counts=={'軽トラック貸出 (90分)':103,'1.5tトラック貸出 (90分)':15,'1.5t超トラック貸出 (90分)':5}
 # Independently retrieved exact provider pages. Preserve species/branch/phone
 # metadata, but do not confuse separate animal sales with grooming or hotel.
 pets={}
 for p in sorted(src.glob('kowa_new_kohnan_*.txt')):
  i='kohnan:'+p.stem.rsplit('_',1)[1];st=snap[i];t=p.read_text();sid=source(p.stem)
  name=norm(st['official_name'])
  v=t.split('所在地\n',1)[1].split('\nGoogle Mapで見る',1)[0]
  assert name in norm(v) and addr(st['address']) in addr(v),(i,st['address'],v)
  lines=t.splitlines();h=lines.index('営業時間');hours=lines[h+1].strip()
  phones=re.findall(r'\d{2,4}-\d{2,4}-\d{4}',t.split('所在地\n')[0]);assert phones
  hostfile=vehicle/('k_'+i.split(':')[-1]+'.txt');host=hostfile.read_text()
  assert any(re.sub(r'\D','',n) in re.sub(r'\D','',host) for n in phones),i
  section=t.split('行っているサービス\n',1)[1] if '行っているサービス\n' in t else ''
  labels=[k for k in ('ワンちゃんトリミング','ネコちゃんトリミング','ワンちゃんペットホテル','ネコちゃんペットホテル','しつけ教室') if k in section.split('当店のペット情報')[0].split('当店からのコメント')[0].split('動物取扱業の登録内容')[0]]
  if i=='kohnan:76':
   assert not labels and '小動物\n観賞魚' in t
  pets[i]={'source_id':sid,'official_name':st['official_name'],'location':v.replace('\n',' '),'phones':phones,'provider_shop_hours':hours,'listed_services':labels,'individual_booking_service_unconfirmed':not bool(labels)}
  if i=='kohnan:76':continue
  for svc,term in [('pet_grooming','トリミング'),('pet_hotel','ペットホテル')]:
   if (i,svc) not in matrix:continue
   species=[x for x,w in [('犬','ワンちゃん'),('猫','ネコちゃん')] if w+term in labels]
   if not species:continue
   # These are corroboration, not new availability or booking guarantee.
   add(i,svc,sid,{'eligible_user':'提供者の現行個店ページに「'+ '・'.join(species)+'」向けのサービス掲載。表示外動物の受付は未確認。','service_hours':'提供者の個店案内の店舗営業時間：'+hours+'。個別サービスの最終受付・予約枠・短時間預かりへの適用は別確認。'},EXACT)
   if i=='kohnan:204':
    assert 'ご予約は、店頭またはお電話にてお願いいたします' in t
    add(i,svc,sid,{'reservation':'提供者の現行個店ページで犬の当該サービスの店頭または電話予約を明記（公式Pet Plazaオンライン経路とは別）。受付成立・当日の空きは未確認。'},EXACT)
 assert len(pets)==14
 # Another independent operator at the exact same property has a separate phone
 # and animal handling registration. Do not promote its general service links
 # or pricing to this location without a current service-directory match.
 ken=source('ken_hishie');kcontact=source('kowa_hishie_contact')
 assert all(x in txt('ken_hishie') for x in ('中野南1番71号','072-975-5333','コーナン東大阪菱江店内','大阪府登録第4628-2号'))
 assert all(x in txt('kowa_new_kohnan_76') for x in ('072-960-4441','第878-2号（保管）'))
 assert '店舗へお電話にて承っております' in txt('kowa_hishie_contact') and 'こちらのフォームでは受け付けておりません' in txt('kowa_hishie_contact')
 pets['kohnan:76']['separate_registered_operator']={'source_id':ken,'phone':'072-975-5333','registration':'大阪府登録第4628-2号（保管）','kowa_registration':'大阪府登録第878-2号（保管）','contact_source_id':kcontact,'note':'異なる保管登録・電話が同一所在地に存在。KEN & ONEの店舗情報・生体掲載と、コーワペッツの小動物・観賞魚掲載、Pet Plaza予約の担当主体を同一と断定しない。個店公式料金表・予約窓口を優先。'}
 care={}
 for i,city,site,pdf,requirements,more in [
 ('dcm:03_0205','釧路市','w_kushiro','w_kushiro_0','申請書に領収証・福祉用具パンフレット等を添付し、購入月ごとに申請。',[]),
 ('dcm:03_3003','帯広市','w_obihiro','w_obihiro_1','償還払は支給申請書・領収証・福祉用具パンフレット等。受領委任払は申請書・領収証・購入内訳書・パンフレット（受領委任の登録・利用可否は別途確認）。',['w_obihiro_2','w_obihiro_org_3']),
 ('dcm:03_3108','盛岡市','w_morioka','w_morioka_7','支給申請書・販売事業所名と社印のある領収書原本・福祉用具パンフレットまたは写し。受領委任払は別様式（個店の登録・利用可否は未確認）。',['w_morioka_4','w_morioka_5'])]:
  assert any(f.get('source_id')=='wctr:welfare_410' for f in matrix[i,'welfare_support_department']['fields']['provider'])
  t=txt(pdf);assert 'パンフレット' in t and ('領収書' in t or '領収証' in t)
  if i=='dcm:03_0205':assert '申請は購入月毎に必要' in t
  if i=='dcm:03_3003':assert '福祉用具購入内訳書とパンフレットを添付' in txt('w_obihiro_2')
  if i=='dcm:03_3108':assert '社名・社印が記載・押印された原本' in t
  sid=source(pdf,'pdf');ids=[source(site),sid]+[source(k,'pdf') for k in more]
  add(i,'welfare_support_department',sid,{'bring_items':city+'の被保険者が指定販売事業者から介護保険対象福祉用具を購入し、市へ給付申請する場合の書類：'+requirements+' レンタル・通常購入・初回店頭相談の必須持参品ではない。給付決定・現行指定・受領委任払取扱・住民の保険者は別確認。'},LAW)
  care[i]={'city':city,'source_ids':ids,'requirements':requirements,'purchase_not_rental':True,'municipal_agent_registration_not_confirmed':True}
 d['truck_road_pet_directory_review']={'vehicle_store_count':len(rows),'vehicle_label_counts':dict(counts),'stores':rows,'source_ids':[licence,ishi,myna,load],
  'scope_note':'法令上の公道走行条件であり、個店の貸出規約、当日空車、実車の車検証・運転条件・受付書類は未確認。5t限定や8t限定免許も取得年月日と限定条件を確認する。',
  'license_table':[{'licence':'現行普通','gross_under_t':3.5,'payload_under_t':2,'seats_max':10},{'licence':'5t限定準中型','gross_under_t':5,'payload_under_t':3,'seats_max':10},{'licence':'準中型','gross_under_t':7.5,'payload_under_t':4.5,'seats_max':10},{'licence':'8t限定中型','gross_under_t':8,'payload_under_t':5,'seats_max':10}],
  'cainz_comparison':{'source_id':cainz,'outside_fixed_stores':True,'max_minutes':120,'max_km':80,'last_acceptance_minutes_before_close':120,'late_charge_yen':[{'interval':'121〜180分','yen':2000},{'interval':'181〜240分','yen':5000},{'interval':'241〜300分','yen':9000},{'interval':'301分超60分毎','yen':5000}],'conditions':'当日店舗で購入した、乗用車に積めない大型品・汚れや臭いが気になる品。レシート確認、国内免許、車両借用書署名、電話予約不可。一部店舗を除き、禁煙・飲酒やペット同乗等で貸出不可の場合あり。'},
  'pet_independent_pages':pets,'welfare_municipal_purchase_documents':care,'kowa_hotel_search_source_id':source('kowa_hotel_search'),'kowa_trim_search_source_id':source('kowa_trim_search')}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('truck scope',len(rows),dict(counts),'independent pet pages',len(pets))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

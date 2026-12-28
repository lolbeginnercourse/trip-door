import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.expansion_research import load,validate,stats,path,HUB
from tools.build_public import build,verify
class ExpansionResearchTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=load();cls.sources=validate(cls.d);cls.stores={s['store_id']:s for s in cls.d['stores']}
  cls.tmp=TemporaryDirectory();cls.out=Path(cls.tmp.name)/'site'
  cls.manifest=build(cls.out,include_expansion=True)
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_cohort_scope(self):
  self.assertEqual(len(self.stores),93)
  self.assertEqual(len(list(self.out.rglob('*.html'))),406+self.manifest['legacy_shared_stats']['pages']+len(self.manifest['quality_comparison_guides']))
  self.assertEqual({k:self.manifest['expansion_research_stats'][k] for k in stats(self.d)},stats(self.d))
  self.assertEqual(self.manifest['expansion_research_stats']['standalone_pages'],55)
  self.assertEqual(self.manifest['expansion_research_stats']['consolidated_locations'],38)
  self.assertFalse(self.manifest['approved_pages'])
  self.assertNotIn(HUB,self.manifest['candidate_pages'])
  self.assertIn(HUB,(self.out/'index.html').read_text())
  verify(self.out)
 def test_public_projection(self):
  from tools.expansion_research import clean_fact,chain_path,CHAIN_COUNTS,standalone
  from html.parser import HTMLParser
  self.assertEqual(clean_fact('店舗スタッフが修理相談を受付。実際の作業主体は未確認'),'店舗スタッフが修理相談を受付')
  self.assertEqual(clean_fact('裁断機と作業台（機種別仕様・設置台数は未確認）'),'裁断機と作業台')
  self.assertIn('素材は指定適合品に限る',clean_fact('画像は別添。素材は指定適合品に限り購入先の条件は未確認'))
  for s in self.stores.values():
   if not standalone(s):continue
   body=(self.out/path(s)).read_text()
   for word in ('根拠不足','掲載候補','未確認','未確定','未調査'):
    self.assertNotIn(word,body,(s['store_id'],word))
   for k,z in s['services'].items():
    if z['listing']['status']=='掲載確認' and z['listing']['scope']!='dated_official_announcement':
     self.assertIn('id="'+k+'"',body)
  for k in CHAIN_COUNTS:
   body=(self.out/chain_path(k)).read_text()
   for word in ('根拠不足','掲載候補','未確認','未確定','未調査','未検証'):self.assertNotIn(word,body)
  self.assertEqual(stats(self.d)['conditions']['根拠不足'],5573)
 def test_selection_reason_tree(self):
  from tools.expansion_research import expansion_reasons,target,standalone,chain_path
  from tools.store_selection import legacy_reasons
  from tools.build_purpose_analysis import read
  from html import escape
  from urllib.parse import urlsplit
  from collections import Counter
  d=self.d;expanded=expansion_reasons(d)
  snap=read('data/listing-snapshot.json')
  legacy=legacy_reasons(snap,read('data/store-detail-additions-20261226.json'),read('data/supplemental-store-facts-20261226.json'))
  self.assertEqual(len(legacy),157);self.assertEqual(len(expanded),93)
  tree=(self.out/'facility-search.html').read_text().split('id="store-tree"',1)[1].split('</section>',1)[0]
  self.assertEqual(tree.count('class="selection-reason"'),250)
  self.assertIn('facility-search.html#store-tree',(self.out/'index.html').read_text())
  for r in list(legacy.values())+list(expanded.values()):
   self.assertTrue(r['reason']);self.assertEqual(urlsplit(r['source_url']).scheme,'https')
   self.assertIn(escape(r['reason'],quote=True),tree)
  for s in d['stores']:
   rr=expanded[s['store_id']]; chain=(self.out/chain_path(s['chain_key'])).read_text()
   self.assertIn(escape(rr['reason'],quote=True),chain)
   self.assertIn(target(s),tree)
   if standalone(s):self.assertIn(escape(rr['reason'],quote=True),(self.out/path(s)).read_text())
   for f in rr['features']:
    z=s['services'][f['id']]
    self.assertEqual(z['listing']['status'],'掲載確認')
    self.assertEqual(f['source_url'],self.sources[z['listing']['source_id']]['url'])
  for s in snap['stores']:
   rr=legacy[s['store_id']]
   for f in rr['features']:
    self.assertEqual(s['listings'][f['id']]['status'],'listed')
    self.assertEqual(f['listed_count'],sum(1 for t in snap['stores'] if t['chain_key']==s['chain_key'] and t['listings'].get(f['id'],{}).get('status')=='listed'))
  self.assertIn('アウトドア専門業態',legacy['kohnan:575']['reason'])
  self.assertIn('レジレス無人売店',expanded['cainz:yoshikawa']['reason'])
  self.assertIn('犬用リハビリ・運動プール',expanded['petemo:makuhari']['reason'])
 def test_shared_source_scope_and_coverage(self):
  from tools.expansion_research import shared_conditions,standalone,chain_path,fingerprint
  groups,mapping,refs=shared_conditions(self.d)
  self.assertGreater(len(mapping),3000)
  for brand,gs in groups.items():
   body=(self.out/chain_path(brand)).read_text()
   for anchor,i,ids,rows in gs:
    self.assertGreaterEqual(len(ids),2)
    self.assertIn('id="'+anchor+'"',body)
    for kind,f,fp,obj in rows:
     self.assertNotIn(obj['scope'],('store_specific','store_specific_official_directory','co_located_facility'))
     for sid in ids:
      z=self.stores[sid]['services'][i]
      self.assertEqual(z['listing']['status'],'掲載確認')
      if kind=='condition':self.assertEqual(fingerprint(z['conditions'][f]),fp)
      else:self.assertIn(fp,[fingerprint(p) for p in z['price_examples']])
      if standalone(self.stores[sid]):self.assertIn(chain_path(brand)+'#'+anchor,(self.out/path(self.stores[sid])).read_text())
  s=(self.out/path(self.stores['magic:makuhari'])).read_text()
  self.assertIn('20:00以降は隣接するリアット！で受取りのみ',s)
  self.assertIn('素材は指定適合品に限る',(self.out/path(self.stores['cainz:map-urawa'])).read_text())
  self.assertIn('最も早いグループ',(self.out/path(self.stores['minit:2044'])).read_text())
  self.assertIn('最も遅いグループ',(self.out/path(self.stores['minit:2035'])).read_text())
 def test_ahb_school_and_kitamura_distinct_services(self):
  s=self.stores['cainz:yoshikawa']['services']
  self.assertIn('登園10',s['dog_nursery']['conditions']['service_hours']['value'])
  self.assertIn('セット',s['dog_training_overnight']['conditions']['fee_scope']['value'])
  self.assertIn('12か月未満',s['dog_training']['conditions']['eligible_user']['value'])
  self.assertEqual(s['dog_training']['conditions']['service_hours']['status'],'根拠不足')
  for k in ('4937','8436','4994','4012'):
   t=self.stores['kitamura:'+k]['services']
   self.assertEqual(t['portrait_studio']['listing']['status'],'掲載確認')
  self.assertIn('モールディング背景なし',self.stores['kitamura:4994']['services']['self_photo_studio']['conditions']['equipment']['value'])
 def test_space_hands_and_petemo_local_conditions(self):
  s=self.stores['cainz:map-urawa']['services']
  self.assertIn('最大4時間',s['diy_space_rental']['conditions']['quantities']['value'])
  self.assertIn('他店購入',s['diy_space_rental']['conditions']['carry_in']['value'])
  self.assertIn('免税対象商品',s['other_4af6c463a258']['conditions']['prohibited']['value'])
  self.assertNotIn('diy_space_rental',self.stores['cainz:normal']['services'])
  a=self.stores['hands:map-shinjuku']['services']['seal_order']['price_examples']
  b=self.stores['hands:map-hakata']['services']['seal_order']['price_examples']
  self.assertEqual([x['yen'] for x in a],[3300,550])
  self.assertEqual([x['yen'] for x in b],[2200,220])
  self.assertIn('4名',self.stores['petemo:takamatsu']['services']['dog_run']['conditions']['quantities']['value'])
  self.assertIn('1時間',self.stores['petemo:hiroshima']['services']['dog_run_outdoor']['conditions']['quantities']['value'])
 def test_nonoffering_and_scope(self):
  self.assertEqual(self.stores['minit:normal']['services']['shoe_waterproof']['listing']['status'],'利用不可')
  s=self.stores['minit:2007']
  self.assertEqual(s['services']['suitcase_wheel']['conditions']['fee']['scope'],'chain_policy_for_listed_service')
  self.assertEqual(s['services']['suitcase_specialist']['listing']['status'],'掲載確認')
  self.assertEqual(self.stores['kitamura:4125']['services'].get('self_photo_studio'),None)
  self.assertEqual(self.stores['kinkos:n001']['services']['heat_transfer_self']['price_examples'][0]['yen'],1650)
  self.assertEqual(self.stores['kinkos:n001']['services']['heat_transfer_staff']['price_examples'][0]['yen'],1980)
 def test_linked_individual_pages(self):
  from tools.expansion_research import standalone,chain_path,loc_anchor,target
  hub=(self.out/HUB).read_text()
  for s in self.stores.values():
   p=self.out/path(s)
   if standalone(s):
    self.assertTrue(p.is_file());self.assertIn('noindex,follow',p.read_text())
   else:
    self.assertFalse(p.exists())
    self.assertIn('id="'+loc_anchor(s)+'"',(self.out/chain_path(s['chain_key'])).read_text())
   self.assertIn(target(s),hub)
  self.assertFalse((self.out/'data/expansion-research-20261227.json.gz').exists())

 def test_special_print_and_adoption_conditions(self):
  t=self.stores['kinkos:t012']['services']
  self.assertIn('スタッフ加工が可能',t['other_cb7c27fdbed6']['conditions']['carry_in']['value'])
  self.assertIn('金銀は店頭',t['other_cb7c27fdbed6']['conditions']['purchase_condition']['value'])
  self.assertEqual(t['other_c05678df4742']['price_examples'][0]['scope'],'dated_official_announcement')
  sakae=self.stores['kinkos:n003']['services']['other_cb7c27fdbed6']
  self.assertEqual(sakae['conditions']['reservation']['value'],'利用は予約制')
  self.assertIn('スタッフ加工は持参不可',sakae['conditions']['carry_in']['value'])
  self.assertIn('2〜3週間',self.stores['kitamura:normal']['services']['camera_repair']['conditions']['same_day']['value'])
  self.assertEqual(self.stores['petemo:inage']['services']['pet_adoption']['conditions']['service_hours']['value'],'10:00〜17:00')
  self.assertEqual(self.stores['petemo:makuhari']['services']['pet_adoption']['conditions']['service_hours']['value'],'10:00〜20:00')
 def test_pickup_specialist_and_provider_scope(self):
  c=self.stores['cainz:map-urawa']['services']
  self.assertIn('ゲスト',c['other_b917f6719320']['conditions']['eligible_user']['value'])
  tax=c['other_2b58421c8bbd']
  self.assertIn('90日',tax['conditions']['procedure']['value'])
  self.assertEqual(tax['conditions']['procedure']['scope'],'provider_policy_not_store_confirmed')
  self.assertEqual(tax['conditions']['fee']['status'],'根拠不足')
  n=self.stores['minit:2001']
  self.assertIn('予約不要',n['services']['suitcase_body']['conditions']['reservation']['value'])
  self.assertIn('渋谷明治通り店',n['fields']['restrictions']['value'])
  self.assertIn('12月18日',n['services']['insurance_estimate']['conditions']['fee_scope']['value'])
  for k in ('shinjuku','hakata'):
   self.assertNotIn('other_2354ad2f193a',self.stores['hands:map-'+k]['services'])
   self.assertIn('ミリ単位',self.stores['hands:map-'+k]['services']['other_7ac914d03cd1']['conditions']['quantities']['value'])
  self.assertIn('火土休診',self.stores['petemo:hiroshima']['services']['pet_medical_listing']['conditions']['service_hours']['value'])
  self.assertIn('4.6',self.stores['petemo:makuhari']['services']['dog_pool']['conditions']['equipment']['value'])
 def test_hiroshima_menu_and_standard_poster(self):
  s=self.stores['kitamura:hiroshima']
  self.assertEqual(s['fields']['official_url']['value'],'https://store.kitamura.jp/kitamura/detail/4585/')
  self.assertIn('スマートフォンには非対応',s['services']['camera_coating']['conditions']['prohibited']['value'])
  self.assertIn('最短1時間',s['services']['film_development']['conditions']['same_day']['value'])
  self.assertEqual(s['services']['certificate_photo']['conditions']['reservation']['scope'],'store_specific')
  self.assertIn(1200,[p['yen'] for p in s['services']['smartphone_dvd']['price_examples']])
  for x in self.stores.values():
   if x['chain_key']=='kinkos':
    self.assertIn(6710,[p['yen'] for p in x['services']['poster_print']['price_examples']])
  for x in self.stores.values():
   if x['chain_key']=='petemo':self.assertNotEqual(x['fields']['contact']['status'],'根拠不足')
 def test_provider_specific_hotel_and_shinjuku_studio(self):
  a=self.stores['cainz:map-asaka']['services']['pet_hotel']
  self.assertIn('休止中',a['conditions']['same_day']['value'])
  self.assertNotEqual(a['listing']['status'],'利用不可')
  for k,n in [('map-tomiya',4500),('map-shingu',3000),('map-lect',3000)]:
   z=self.stores['cainz:'+k]['services']['pet_hotel']
   self.assertIn(n,[p['yen'] for p in z['price_examples'] if p['scope']=='store_specific'])
   self.assertEqual(z['conditions']['service_hours']['value'],'ホテル受付10:00〜18:00（営業日）')
   self.assertEqual(z['conditions']['same_day']['status'],'根拠不足')
  x=self.stores['kitamura:shinjuku']['services']
  self.assertIn(3800,[p['yen'] for p in x['self_photo_studio']['price_examples']])
  self.assertIn('30日',x['self_photo_studio']['conditions']['delivery']['value'])
  self.assertIn('ペット同伴不可',x['self_photo_studio']['conditions']['prohibited']['value'])
  self.assertIn('14日',x['other_sh_reversal']['conditions']['same_day']['value'])
  self.assertIn('40人',x['photo_gallery']['conditions']['quantities']['value'])
  k=self.stores['kinkos:n001']['services']['other_7b943c27aebf']
  self.assertIn('図面の宅配受付',k['label'])
  self.assertIn('見積り',k['conditions']['fee']['value'])
  self.assertEqual(self.stores['kinkos:n003']['services']['other_fb0e47d43c0e']['conditions']['fee_scope']['scope'],'provider_policy_not_store_confirmed')
 def test_provider_tariff_and_terms_scope(self):
  u=self.stores['cainz:map-urawa']['services']
  self.assertIn('猫のトリミングは現在受付停止',u['pet_grooming']['conditions']['prohibited']['value'])
  self.assertIn(4200,[p['yen'] for p in u['pet_grooming']['price_examples']])
  self.assertIn(1200,[p['yen'] for p in u['tool_rental']['price_examples']])
  y=self.stores['cainz:yoshikawa']['services']
  self.assertIn(4890,[p['yen'] for p in y['pet_hotel']['price_examples']])
  self.assertIn('猫のトリミング予約は安全面から電話のみ',y['pet_grooming']['conditions']['reservation']['value'])
  self.assertIn('2週間未満',y['pet_grooming']['conditions']['prohibited']['value'])
  self.assertEqual('根拠不足',self.stores['cainz:map-lect']['services']['pet_grooming']['conditions']['service_hours']['status'])
  m=self.stores['petemo:makuhari']['services']
  self.assertIn(3300,[p['yen'] for p in m['pet_medical_listing']['price_examples']])
  self.assertIn('事前電話必須',m['pet_emergency']['conditions']['reservation']['value'])
  self.assertIn(6380,[p['yen'] for p in m['dog_training_overnight']['price_examples']])
  h=self.stores['petemo:hinode-shop']['services']['pet_medical_listing']
  self.assertIn(1045,[p['yen'] for p in h['price_examples']])
  j=self.stores['magic:kemigawahama']['services']
  self.assertIn('3か月',j['name_embroidery']['conditions']['delivery']['value'])
  self.assertIn('余り革返却なし',j['other_492cd62407ab']['conditions']['prohibited']['value'])
  self.assertEqual(j['onepoint_embroidery']['conditions']['fee']['status'],'根拠不足')
  k=self.stores['hands:map-shinsaibashi']['services']
  self.assertIn('予約必須ではない',k['other_c2313c4501f2']['conditions']['reservation']['value'])
  self.assertIn('保証',k['other_d739a07eea6b']['conditions']['fee_scope']['value'])
 def test_empty_gap_csv(self):
  from tools.expansion_gap_triage import write_csv,CSV_FIELDS
  import csv
  p=Path(self.tmp.name)/'empty-gap.csv'
  write_csv(p,[])
  with p.open(encoding='utf-8-sig',newline='') as f:
   reader=csv.DictReader(f)
   self.assertEqual(tuple(reader.fieldnames),CSV_FIELDS)
   self.assertEqual(list(reader),[])
 def test_gap_triage_exact_partition(self):
  from tools.expansion_gap_triage import triage,summaries
  rows=triage(self.d);ss=summaries(rows)
  self.assertEqual(ss['service']['total'],stats(self.d)['conditions']['根拠不足'])
  self.assertEqual(ss['facility']['total'],stats(self.d)['facility']['根拠不足'])
  self.assertEqual(sum(ss['service']['priority'].values()),ss['service']['total'])
  self.assertEqual(sum(ss['facility']['priority'].values()),ss['facility']['total'])
  self.assertEqual(len({(r['kind'],r['store_id'],r['service_id'],r['field']) for r in rows}),len(rows))
  for s in self.stores.values():
   self.assertFalse(any(z['label'] in ['／','【新宿南口店】'] or z['label'].startswith('ドックランでは') for z in s['services'].values()))
 def test_current_store_specific_details(self):
  # Never treat the common 15-minute estimate as the Hamamatsucho branch's stated timing.
  self.assertIn('30分',self.stores['minit:1184']['services']['suitcase_wheel']['conditions']['same_day']['value'])
  self.assertEqual(self.stores['minit:1184']['services']['suitcase_wheel']['conditions']['same_day']['scope'],'store_specific')
  kyoto=self.stores['petemo:normal']['services']['pet_grooming']
  kaihin=self.stores['petemo:kaihin']['services']['pet_grooming']
  self.assertEqual(kyoto['price_examples'][0]['yen'],5390)
  self.assertEqual(kaihin['price_examples'][0]['yen'],5170)
  self.assertIn('猫・大型犬',kaihin['conditions']['reservation']['value'])
  self.assertEqual(self.stores['kitamura:normal']['services']['certificate_photo']['listing']['status'],'掲載確認')
  self.assertIn('普通紙プランのみ',self.stores['kinkos:n001']['services']['self_pc']['conditions']['prohibited']['value'])
 def test_distinct_providers_and_specific_gallery(self):
  niihama=self.stores['petemo:niihama']['services']
  self.assertIn('AHB',niihama['pet_grooming']['conditions']['provider']['value'])
  self.assertEqual(niihama['pet_hotel']['listing']['scope'],'co_located_facility')
  self.assertIn(4400,[p['yen'] for p in niihama['pet_hotel']['price_examples']])
  self.assertIn('ミネルバ',self.stores['petemo:takamatsu']['services']['pet_grooming']['conditions']['provider']['value'])
  self.assertEqual(self.stores['petemo:takamatsu']['services']['pet_grooming']['conditions']['reservation']['status'],'根拠不足')
  self.assertEqual(self.stores['cainz:map-asaka']['services']['pet_grooming']['conditions']['service_hours']['status'],'根拠不足')
  for sid in ['4937','8436','4994','4125','4012']:
   t=self.stores['kitamura:'+sid]['services']['photo_gallery']
   self.assertIn(22000,[p['yen'] for p in t['price_examples']])
  self.assertFalse(any(p['yen']==2500 for p in self.stores['kitamura:shinjuku']['services']['self_photo_studio']['price_examples']))
 def test_hands_scope_and_minit_service_price(self):
  j=self.stores['hands:map-shinjuku']['services']
  h=self.stores['hands:map-hakata']['services']
  self.assertIn('約5日',j['knife_sharpening']['conditions']['same_day']['value'])
  self.assertIn('2丁',h['knife_sharpening']['conditions']['same_day']['value'])
  self.assertIn(70,[p['yen'] for p in j['wood_cut']['price_examples']])
  self.assertIn('ハンズで購入',j['bag_repair']['conditions']['purchase_condition']['value'])
  n=self.stores['minit:normal']['services']
  self.assertIn(1980,[p['yen'] for p in n['watch_battery']['price_examples']])
  self.assertIn('2025年11月',n['shoe_sole']['price_examples'][-1]['condition'])
  self.assertEqual(n['shoe_sole']['price_examples'][-1]['scope'],'dated_official_announcement')
  photo=self.stores['kitamura:normal']['services']['photo_print']
  self.assertTrue({59,69}<={p['yen'] for p in photo['price_examples']})
 def test_pet_run_exception_scopes(self):
  p=self.stores
  a=p['petemo:takamatsu']['services']['dog_run']
  self.assertIn('抗体価',a['conditions']['bring_items']['value'])
  n=p['petemo:niihama']['services']['dog_run']
  self.assertIn('アプリ',n['conditions']['eligible_user']['value'])
  h=p['petemo:hiroshima']['services']
  self.assertEqual(h['dog_run_outdoor']['conditions']['service_hours']['status'],'根拠不足')
  self.assertIn(110,[v['yen'] for v in h['dog_run_indoor']['price_examples']])
  self.assertIn('水曜',p['petemo:hinode-shop']['services']['dog_run']['conditions']['combination']['value'])
  self.assertIn('iPad',p['petemo:makuhari']['services']['dog_run_indoor']['conditions']['procedure']['value'])
 def test_print_alias_and_distinct_methods(self):
  for sid in ('t012','t048','y003','n003'):
   z=self.stores['kinkos:'+sid]['services']
   self.assertIn('self_foil',z)
   self.assertNotIn('other_dc2e566ea056',z)
  a=self.stores['kinkos:akihabara']['services']
  self.assertIn('fabric_poster',a)
  self.assertNotIn('other_8f282996314e',a)
  t=self.stores['kinkos:t012']['services']['other_cb7c27fdbed6']
  self.assertIn('綿',t['conditions']['carry_in']['value'])
  z=self.stores['kinkos:n001']['services']['heat_transfer_self']
  self.assertIn('ポリエステル',z['conditions']['carry_in']['value'])
  v=self.stores['cainz:map-asaka']['services']['other_5fb37599f902']
  self.assertEqual(v['conditions']['fee_scope']['scope'],'provider_policy_not_store_confirmed')
 def test_pass13_local_workshops_and_mobile_store(self):
  d=self.stores
  self.assertIn('1000円',d['cainz:map-tomiya']['services']['other_6b88b8a7560d']['conditions']['fee']['value'])
  self.assertIn('4800円',d['cainz:map-urawa']['services']['other_6b88b8a7560d']['conditions']['fee']['value'])
  self.assertIn('初回講習5000円',d['cainz:map-lect']['services']['other_6b88b8a7560d']['conditions']['fee']['value'])
  self.assertIn('LINE',d['cainz:yoshikawa']['services']['cashierless_shop']['conditions']['eligible_user']['value'])
  self.assertIn('退店可',d['cainz:yoshikawa']['services']['cashierless_shop']['conditions']['purchase_condition']['value'])
  self.assertIn('17時',d['hands:map-hakata']['services']['smartphone_repair_icracked']['conditions']['service_hours']['value'])
  self.assertIn('20時',d['hands:map-shinjuku']['services']['smartphone_repair_icracked']['conditions']['service_hours']['value'])
  self.assertNotIn('smartphone_repair_icracked',d['hands:map-normal']['services'])
  self.assertEqual(d['petemo:hiroshima']['services']['dog_run_outdoor']['conditions']['service_hours']['status'],'根拠不足')
  self.assertEqual(d['cainz:map-lect']['services']['pet_grooming']['conditions']['service_hours']['status'],'根拠不足')
  self.assertEqual(d['cainz:map-urawa']['services']['other_7226ebc1f390']['conditions']['fee']['status'],'根拠不足')
 def test_pass14_named_store_engraving(self):
  d=self.stores
  self.assertIn('数日',d['hands:map-shinjuku']['services']['personalized_gift']['conditions']['same_day']['value'])
  self.assertIn('13〜18',d['hands:map-shinjuku']['services']['chopstick_engraving']['conditions']['service_hours']['value'])
  self.assertIn('3時間',d['hands:map-hakata']['services']['personalized_gift']['conditions']['same_day']['value'])
  self.assertNotIn('towel_embroidery',d['hands:map-shinsaibashi']['services'])
  self.assertIn('翌日',d['hands:map-normal']['services']['leather_personalization']['conditions']['same_day']['value'])
  self.assertIn('部門別',d['petemo:nagoyanishi']['fields']['opening_hours']['value'])
 def test_pass17_soil_and_tenant_scope(self):
  d=self.stores
  for sid in ('yoshikawa','map-urawa','map-asaka'):
   t=d['cainz:'+sid]['services']['garden_soil_recycling']
   self.assertIn('回収料金なし',t['conditions']['fee']['value'])
   self.assertIn('会員',t['conditions']['eligible_user']['value'])
   self.assertEqual(t['listing']['source_id'],'pass17-soil')
  self.assertNotIn('garden_soil_recycling',d['cainz:map-shingu']['services'])
  self.assertIn('量上限なし',d['cainz:yoshikawa']['services']['garden_soil_recycling']['conditions']['quantities']['value'])
  self.assertEqual(d['cainz:map-asaka']['services']['garden_soil_recycling']['conditions']['quantities']['status'],'根拠不足')
  self.assertIn('当日に猫を連れて帰ることは不可',d['cainz:yoshikawa']['services']['cat_adoption_event']['conditions']['same_day']['value'])
  self.assertEqual(d['cainz:yoshikawa']['services']['co_located_vet']['conditions']['equipment']['scope'],'co_located_facility')
  for p in d['kinkos:n003']['services']['other_fb0e47d43c0e']['price_examples']:
   if p['source_id']=='pass17-ad-price':
    self.assertEqual(p['scope'],'provider_policy_not_store_confirmed')
  self.assertEqual(d['cainz:map-asaka']['services']['other_b917f6719320']['conditions']['fee']['status'],'根拠不足')
 def test_pass18_service_scope_and_calendar(self):
  d=self.stores
  s=d['cainz:yoshikawa']['services']['pet_photo_studio']
  self.assertIn('完全予約制',s['conditions']['reservation']['value'])
  self.assertIn('1枠1頭',s['conditions']['quantities']['value'])
  self.assertIn('税区分明記なし',s['conditions']['fee']['value'])
  self.assertFalse(s['price_examples'])
  for sid,k,n in [('map-shingu','pass18-cal-828',2500),('map-urawa','pass18-cal-816',2800),('yoshikawa','pass18-cal-956',1000)]:
   t=d['cainz:'+sid]['services']['other_5f8f64c94be1']
   self.assertTrue(any(p['source_id']==k and p['yen']==n and p['scope']=='dated_official_announcement' for p in t['price_examples']))
  for sid in ('map-shinjuku','map-hakata','map-shinsaibashi'):
   self.assertIn('手数料0円',d['hands:'+sid]['services']['hands_keeper']['conditions']['fee']['value'])
  self.assertEqual(d['cainz:map-urawa']['services']['pet_self_wash']['conditions']['delivery']['status'],'該当なし')
  self.assertEqual(d['cainz:map-lect']['services']['pet_grooming']['conditions']['service_hours']['status'],'根拠不足')
  self.assertEqual(d['kinkos:normal']['services']['other_3cd345752207']['conditions']['delivery']['status'],'該当なし')

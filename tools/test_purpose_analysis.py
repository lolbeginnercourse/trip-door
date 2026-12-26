"""Purpose-analysis regression tests, run from the repository root."""
import csv,json,unittest
from collections import Counter
from pathlib import Path
from html.parser import HTMLParser
from tools.purpose_artifact import PURPOSE_JSON,purpose_bytes
from tools.build_purpose_analysis import build,render,POS,STATUS,FIELDS,QUESTION_DEFS,QUESTION_STATUS,detail_anchor,dated_price_outcome,pickup_to_wood_cut_outcome,compact_purpose_payload,independent_farm_reference_total
ROOT=Path(__file__).resolve().parents[1]
class Page(HTMLParser):
    def __init__(self,body):
        super().__init__();self.ids=set();self.robots=[];self.feed(body)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:
            if a['id'] in self.ids:raise AssertionError('duplicate id '+a['id'])
            self.ids.add(a['id'])
        if tag=='meta' and a.get('name')=='robots':self.robots.append(a.get('content'))

class PurposeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=build()
        cls.rows={(r['scenario_id'],r['store_id']):r for r in cls.p['results']}
        cls.snap=json.loads((ROOT/'data/listing-snapshot.json').read_text())
        cls.base={s['store_id']:s for s in cls.snap['stores']}
        cls.rules={r['id']:r for r in cls.p['rules']}
    def test_editorial_publication_exclusions_preserve_evidence(self):
        from tools.build_purpose_analysis import publication_scope, PUBLICATION_EXCLUSIONS
        public=publication_scope(self.p)
        with (ROOT/PUBLICATION_EXCLUSIONS).open(newline='',encoding='utf-8') as f:
            omit={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
        self.assertEqual(len(omit),2572)
        self.assertEqual(public['results'],self.p['results'])
        self.assertEqual(public['condition_questions'],self.p['condition_questions'])
        actual=set()
        for raw,row in zip(self.p['condition_matrix'],public['condition_matrix'],strict=True):
            self.assertEqual(raw['fields'],row['fields'])
            self.assertEqual(raw['rule_ids'],row['rule_ids'])
            diff=set(raw['unknown_fields'])-set(row['unknown_fields'])
            actual.update((row['store_id'],row['service_id'],k) for k in diff)
            self.assertEqual(len(diff),row['omitted_field_count'])
            self.assertEqual(len(row['fields'])+len(row['unknown_fields'])+row['omitted_field_count'],17)
        self.assertEqual(actual,omit)
        self.assertEqual(sum(len(r['unknown_fields']) for r in public['condition_matrix']),7561)
        self.assertEqual(public['condition_publication_scope']['active_field_cells'],29167)
        self.assertEqual(sum(s['field_cells'] for s in public['store_profiles'].values()),29167)
        self.assertEqual(sum(s['omitted_field_count'] for s in public['store_profiles'].values()),2572)
        self.assertEqual(publication_scope(public),public)

    def test_compact_payload_is_lossless_except_null_locators(self):
        packed=compact_purpose_payload(self.p)
        self.assertIn('null',packed['provenance_locator_note'])
        self.assertEqual({k:v for k,v in packed.items() if k not in ('condition_matrix','provenance_locator_note')},
                         {k:v for k,v in self.p.items() if k!='condition_matrix'})
        for old,new in zip(self.p['condition_matrix'],packed['condition_matrix'],strict=True):
            self.assertEqual({k:v for k,v in old.items() if k!='fields'},{k:v for k,v in new.items() if k!='fields'})
            self.assertEqual(old['fields'].keys(),new['fields'].keys())
            for key in old['fields']:
                for f,g in zip(old['fields'][key],new['fields'][key],strict=True):
                    self.assertEqual({k:v for k,v in f.items() if k not in ('source_line','source_page') or v is not None},g)
                    for loc in ('source_line','source_page'):
                        self.assertEqual(f.get(loc),g.get(loc))
    def test_security_tenant_specific_conditions(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in ('dcm:01_0251','dcm:01_0268','dcm:01_0301'):
            self.assertTrue(any(f['source_id'].startswith('securitydesk:aisapo_') for f in m[i,'watch_battery']['fields']['provider']))
            self.assertIn('fee',m[i,'watch_battery']['unknown_fields'])
            self.assertIn('reservation',m[i,'key_making']['unknown_fields'])
        self.assertIn('service_hours',m['dcm:01_0208','key_making']['unknown_fields'])
        self.assertIn('fee',m['dcm:01_0208','key_making']['unknown_fields'])
        n=m['dcm:02_4563','key_making']['fields']
        self.assertTrue(any(f['scope']=='third_party_store_reference_not_official' and '650円' in f['value'] for f in n['fee']))
        self.assertTrue(any('差異' in f['value'] and '未確定' in f['value'] for f in n['prohibited']))
        self.assertTrue(any('1月2日・3日' in f['value'] for f in n['service_hours']))
        self.assertIn('same_day',m['dcm:02_4563','key_making']['unknown_fields'])
    def test_municipal_delivery_steel_scopes(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        self.assertEqual(sum(d['municipal_delivery_steel_review']['added_by_scope'].values()),172)
        self.assertEqual(d['municipal_delivery_steel_review']['added_by_scope']['store_specific_provider_reviewed'],7)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        steel=[r for r in m.values() if r['service_id']=='steel_cut']
        self.assertEqual(len(steel),14)
        for r in steel:
            self.assertTrue(any(f['scope']=='store_co_listing_not_combination_confirmed' and '未確認' in f['value'] for f in r['fields']['combination']))
            self.assertIn('same_day',r['unknown_fields'])
            self.assertIn('carry_in',r['unknown_fields'])
        for r in m.values():
            if r['service_id']=='tax_free_service':
                self.assertTrue(any(f['scope']=='national_policy_not_store_confirmed' and '同じ日' in f['value'] for f in r['fields']['same_day']))
                self.assertIn('service_hours',r['unknown_fields'])
        g=m['kohnan:804','product_delivery']['fields']
        self.assertTrue(any('高さ2m以内' in x['value'] for x in g['quantities']))
        self.assertTrue(any('室内設置なし' in x['value'] for x in g['prohibited']))
        self.assertIn('same_day',m['kohnan:804','product_delivery']['unknown_fields'])
        self.assertIn('bring_items',m['kohnan:804','product_delivery']['unknown_fields'])
        self.assertTrue(any(x['scope']=='dated_local_service_directory_reference' and '2022年8月' in x['value'] for x in m['kohnan:44','product_delivery']['fields']['same_day']))
        self.assertTrue(any(x['scope']=='purpose_limited_chain_policy' and '通常配達の必要書類は未確認' in x['value'] for x in m['kohnan:121','product_delivery']['fields']['bring_items']))
    def test_friendy_private_provider_scope(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        h=m['kohnan:264','pet_hotel']['fields']
        self.assertTrue(any('犬のみ' in x['value'] and '8歳以下' in x['value'] for x in h['prohibited']))
        for q in ('hotel_cat','hotel_large_dog','hotel_age_10'):
            self.assertEqual(next(r['status'] for r in self.p['condition_questions'][q]['results'] if r['store_id']=='kohnan:264'),'condition_excluded')
        self.assertIn('equipment',m['kohnan:264','pet_temporary_care']['unknown_fields'])
        self.assertIn('bring_items',m['kohnan:264','pet_temporary_care']['unknown_fields'])
        self.assertTrue(any('記載差' in x['value'] for x in m['kohnan:36','pet_self_wash']['fields']['quantities']))
        self.assertIn('same_day',m['kohnan:36','pet_self_wash']['unknown_fields'])
        self.assertIn('service_hours',m['dcm:01_0251','ink_cartridge_recycling']['unknown_fields'])
        self.assertTrue(any('毎営業日' in x['value'] for x in m['dcm:01_0208','ink_cartridge_recycling']['fields']['service_hours']))
    def test_independent_farm_reference_separate_from_matrix(self):
        spec=self.p['independent_farm_rental_reference']
        self.assertEqual(spec['store_context'],'kohnan:831')
        self.assertIn('別事業者',spec['scope'])
        self.assertEqual(independent_farm_reference_total(spec,1,10,2)['total_yen'],9300)
        self.assertEqual(independent_farm_reference_total(spec,1,10.01,2)['total_yen'],12300)
        self.assertEqual(independent_farm_reference_total(spec,1,10,1)['total_yen'],6300)
        self.assertEqual(independent_farm_reference_total(spec,1,None,0)['total_yen'],3300)
        self.assertIsNone(independent_farm_reference_total(spec,1,50.01,2)['total_yen'])
        with self.assertRaises(ValueError):independent_farm_reference_total(spec,1,-1,2)
        m=next(r for r in self.p['condition_matrix'] if r['store_id']=='kohnan:831' and r['service_id']=='farm_machine_rental')
        self.assertTrue(any('有料' in f['value'] and '個別料金' in f['value'] for f in m['fields']['fee']))
        self.assertIn('delivery',m['unknown_fields'])
        self.assertFalse(any('ナカエ' in f['value'] for fs in m['fields'].values() for f in fs))
    def test_full_matrix(self):
        self.assertEqual(len(self.p['stores']),157)
        self.assertEqual(len(self.p['scenarios']),56)
        self.assertEqual(len(self.rows),8792)
        for q in self.p['scenarios']:
            self.assertEqual({i for a,i in self.rows if a==q},set(self.base))
        # All service-bearing stores have at least one purpose candidate, and all listed service IDs
        # appeared in a purpose requirement. CAMP DEPOT is only brand-policy evidence.
        positive={i for (q,i),r in self.rows.items() if r['status'] in POS}
        expected={i for i,s in self.base.items() if any(r['entity_type']=='service' for r in s['listings'].values())}
        self.assertEqual(positive,expected)
        self.assertEqual(len(positive),149)
        required={k for q in self.p['scenarios'].values() for m in q['definition']['methods'] for k in m['requires']}
        self.assertTrue({k for s in self.base.values() for k,r in s['listings'].items() if r['entity_type']=='service'}<=required)
    def test_counts(self):
        for q,v in self.p['scenarios'].items():
            for ch,N in [('dcm',43),('kohnan',114)]:
                values=[r for (qid,_),r in self.rows.items() if qid==q and r['chain']==ch]
                self.assertEqual(len(values),N)
                self.assertEqual(v['chain_counts'][ch],Counter(r['status'] for r in values))
            for r in v['regional_counts']:
                values=[a for (qid,_),a in self.rows.items() if qid==q and a['chain']==r['chain'] and a['prefecture_code']==r['prefecture_code']]
                self.assertEqual(r['counts'],Counter(a['status'] for a in values))
    def get(self,q,i):return self.rows[(q,i)]['status']
    def test_specific_processing_and_prices(self):
        self.assertEqual(self.get('wood-10','dcm:03_6101'),'documented_fit')
        self.assertEqual(self.get('own-wood','dcm:03_6101'),'condition_excluded')
        self.assertEqual(self.get('own-wood','kohnan:63'),'condition_excluded')
        self.assertEqual(self.get('own-wood','dcm:03_3004'),'condition_excluded')
        self.assertEqual(self.p['scenarios']['wood-10']['price_comparison']['difference_yen'],170)
        self.assertEqual(self.p['scenarios']['drill-2n']['price_comparison']['difference_yen'],60)
        self.assertEqual(self.get('drill-4n','dcm:03_3004'),'condition_excluded')
        self.assertEqual(self.get('drill-4n','kohnan:63'),'conditional_candidate')
    def test_rental_benefit_not_extension_and_expiry(self):
        for q,standard,extension,eligible in [('drill-2n',660,0,330),('drill-4n',1980,1320,1650)]:
            d=self.p['scenarios'][q]['dated_price_benefit']
            self.assertEqual(d['observed_period']['eligible_reference_yen'],eligible)
            self.assertEqual(d['observed_period']['extension_yen'],extension)
            self.assertEqual(d['observed_period']['standard_yen'],standard)
            self.assertEqual(d['observed_period']['discount_yen'],330)
            for dt in ('2026-12-26','2027-01-31'):
                self.assertEqual(dated_price_outcome(d['spec'],standard,660,dt)['eligible_reference_yen'],eligible)
            for dt in ('2027-02-01','2028-03-21'):
                out=dated_price_outcome(d['spec'],standard,660,dt)
                self.assertEqual(out['status'],'expired')
                self.assertIsNone(out['eligible_reference_yen'])
                self.assertEqual(out['discount_yen'],0)
                self.assertEqual(out['standard_yen'],standard)
            self.assertIsNone(dated_price_outcome(d['spec'],standard,660,'2026-12-25')['eligible_reference_yen'])
            self.assertIn('ホームストック',d['spec']['eligibility'])
            self.assertIn('終了日をまたぐ貸出',d['spec']['caveat'])
        self.assertEqual(self.p['scenarios']['drill-2n']['dated_price_benefit']['comparison_to_other_standard_yen'],270)
        self.assertEqual(self.p['scenarios']['drill-2n']['price_comparison']['difference_yen'],60)
        self.assertIsNone(self.p['scenarios']['wood-10']['dated_price_benefit'])
        text=render(self.p)['facility-purpose-analysis.html']
        self.assertIn('1,650円（税込、本体＋ヘッド）',text)
        self.assertIn('2027-02-01以降',text)
        self.assertIn('基本料金660円から330円を割引し、延長料金1,320円は割引しない',text)
    def test_self_workroom_application_not_booking_or_availability(self):
        rows=[r for r in self.p['condition_matrix'] if r['chain']=='dcm' and r['service_id']=='self_workshop' and
            any('申込不要' in f['value'] for f in r['fields'].get('procedure',[]))]
        self.assertEqual(len(rows),18)
        for r in rows:
            self.assertIn('reservation',r['unknown_fields'])
        methods=[m for q in self.p['scenarios'].values() for m in q['definition']['methods'] if 'd_self_workroom' in m['rule_ids'] and m['decision']=='conditional_candidate']
        self.assertTrue(methods)
        self.assertTrue(all('利用申込不要' in m['reason'] and '事前予約の可否' in m['reason'] and '未確認' in m['reason'] for m in methods))
    def test_wood_and_steel_not_combined_from_single(self):
        self.assertEqual(self.get('wood-steel','dcm:03_3004'),'partial_listing')
        self.assertEqual(self.p['scenarios']['wood-steel']['chain_counts']['kohnan']['listing_only'],14)
    def test_variant(self):
        x=self.p['scenarios']['heavy-truck']['chain_counts']['kohnan']
        self.assertEqual(x['conditional_candidate'],5)
        self.assertEqual(self.get('heavy-truck','kohnan:171'),'conditional_candidate')
        self.assertEqual(self.get('heavy-truck','kohnan:63'),'unknown')
    def test_laser_and_dates(self):
        i='kohnan:331'
        self.assertEqual(self.get('laser-staff',i),'documented_fit')
        self.assertEqual(self.get('laser-own-self',i),'documented_fit')
        self.assertEqual(self.get('laser-metal',i),'condition_excluded')
        self.assertEqual(self.get('laser-no-data',i),'condition_excluded')
        self.assertEqual(self.get('laser-jan',i),'condition_excluded')
    def test_pickup_variant_and_camp(self):
        self.assertEqual(self.get('online-pickup','kohnan:804'),'conditional_candidate')
        self.assertEqual(self.get('manufacturer-pickup','kohnan:804'),'condition_excluded')
        for i,s in self.base.items():
            if 'CAMP DEPOT' in s['official_name']:
                self.assertEqual(self.get('online-pickup',i),'unknown')
                self.assertEqual(self.get('manufacturer-pickup',i),'unknown' if i=='kohnan:573' else 'brand_policy_only')
                self.assertFalse('store_pickup_order' in s['listings'])
                r=self.rows['online-pickup',i]
                self.assertEqual(r['alternative_status'],'unknown' if i=='kohnan:573' else 'conditional_candidate')
                alt=next(a for a in r['routes'] if a['method_id']=='camp-marked')
                if i=='kohnan:573':
                    self.assertIn('先行終了',alt['availability_notice'])
                    self.assertIn('2027年1月24日',alt['availability_notice'])
                else:
                    self.assertTrue(any(s.startswith('cpg:camp_stock') for s in alt['specific_source_ids']))
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertTrue(any('税込15万円未満' in f['value'] and f.get('source_id')=='cpg:small' for f in m['kohnan:361','store_pickup_order']['fields']['prohibited']))
        self.assertTrue(any('芝刈り機・草刈り機' in f['value'] and '貸出' in f['value'] for f in m['dcm:01_0208','living_support']['fields']['equipment']))
        self.assertTrue(any('植木' in f['value'] and '一般商品配送とは区別' in f['value'] for f in m['dcm:01_0281','product_delivery']['fields']['combination']))
        self.assertTrue(any('店頭設備・貸出工具' in f['value'] for f in m['dcm:03_3004','living_support']['fields']['equipment']))
    def test_explicit_store_ending_not_other_stores(self):
        for q in ('online-pickup','duplicate-key','drill-2n'):
            self.assertEqual(self.get(q,'kohnan:337'),'condition_excluded')
            r=self.rows[(q,'kohnan:337')]
            self.assertTrue(any(a.get('explicit_store_exclusion') for a in r['routes']))
        self.assertEqual(self.get('shoe','dcm:03_3012'),'unknown')
        self.assertEqual(self.get('benben-shoe','dcm:03_3012'),'condition_excluded')
    def test_alternative_not_primary(self):
        r=self.rows[('own-wood','kohnan:63')]
        self.assertEqual(r['status'],'condition_excluded')
        self.assertEqual(r['alternative_status'],'conditional_candidate')
    def test_same_region_and_no_self(self):
        for (q,i),r in self.rows.items():
            for c in r['same_prefecture_candidates']:
                self.assertNotEqual(i,c['store_id'])
                self.assertEqual(self.base[i]['prefecture_code'],self.base[c['store_id']]['prefecture_code'])
                self.assertEqual(self.rows[(q,c['store_id'])]['status'],c['status'])
                self.assertIn(c['status'],POS)
    def test_scope_and_negatives(self):
        for (q,i),r in self.rows.items():
            for a in r['routes']:
                if a['status']=='documented_fit':
                    self.assertTrue(any(i in self.rules[k]['store_ids'] for k in a['rule_ids']))
                if a['status']=='condition_excluded':
                    self.assertTrue(a['rule_ids'] or a.get('explicit_store_exclusion'))
                if a['status']=='unknown':self.assertNotIn(a['status'],POS)
                for k in a['rule_ids']:
                    v=self.rules[k]
                    self.assertEqual(v['chain'],self.base[i]['chain_key'])
                    self.assertTrue(not v['store_ids'] or i in v['store_ids'])
    def test_condition_matrix_scope_and_unknown(self):
        seen=set()
        for r in self.p['condition_matrix']:
            key=(r['store_id'],r['service_id'])
            self.assertNotIn(key,seen);seen.add(key)
            self.assertEqual(set(r['fields'])|set(r['unknown_fields']),set(FIELDS))
            self.assertFalse(set(r['fields'])&set(r['unknown_fields']))
            for field,values in r['fields'].items():
                for a in values:
                    self.assertTrue(a.get('rule_id') or a.get('source_url'))
                    self.assertTrue(a.get('scope'))
            # Generic provider policy does not silently become an individual store fact.
            self.assertNotIn('k_petplaza',r['rule_ids'])
        self.assertEqual(len(seen),1867)
        self.assertEqual(sum(r['capability_evidence']=='product_specific_pickup_candidate' for r in self.p['condition_matrix']),7)
        self.assertEqual(sum(r['capability_evidence']=='brand_policy_with_closure_notice' for r in self.p['condition_matrix']),1)
        self.assertEqual(len({r['store_id'] for r in self.p['condition_matrix']}),157)
    def test_priority_quantities_not_generalized(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        r=[r for r in d['records'] if r['status']=='priority_quantities_20261227']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(r),53)
        self.assertEqual(sum(v['service_id']=='bike_repair' for v in r),51)
        for v in r:
            self.assertEqual(v['price_examples'],[])
            self.assertEqual(len(v['fields']),1)
            f=v['fields'][0]
            self.assertEqual(f['field'],'quantities')
            self.assertTrue(any(x['source_id']==f['source_id'] for x in m[v['store_id'],v['service_id']]['fields']['quantities']))
            if v['service_id']=='bike_repair':
                self.assertIn('損傷2か所以上',f['value'])
                self.assertIn('通常店頭修理の作業数',f['value'])
                self.assertEqual(f['scope'],'purpose_limited_chain_policy')
            else:
                self.assertIn('ホテル専用定員',f['value'])
                self.assertIn('保証しない',f['value'])
                self.assertEqual(f['scope'],'store_specific_official_directory')
    def test_noah_clinic_conditions_scoped(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        r=[r for r in d['records'] if r['status']=='noah_clinic_conditions_20261227']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(d['noah_clinic_conditions_review']['new_keys']),17)
        self.assertEqual({v['store_id'] for v in r},{'kohnan:75','kohnan:803','kohnan:180','kohnan:207','kohnan:229','kohnan:235'})
        self.assertTrue(all(not v['price_examples'] for v in r))
        for i in ('kohnan:207','kohnan:229','kohnan:235'):
            f=m[i,'pet_grooming']['fields']['purchase_condition']
            self.assertTrue(any('通常の美容利用に購入必須との意味ではなく' in x['value'] for x in f))
            self.assertTrue(all(f.get('source_id')=='ppr63:noah_feature' for f in m[i,'pet_hotel']['fields'].get('purchase_condition',[])))
        for i in ('kohnan:180','kohnan:803','kohnan:75'):
            f=m[i,'pet_hotel']['fields']['combination']
            self.assertTrue(all(x['scope']=='provider_policy_for_verified_store' for x in f))
            self.assertTrue(any('別確認' in x['value'] for x in f))
        self.assertTrue(any('所在地表記差' in x['value'] for x in m['kohnan:75','pet_hotel']['fields']['combination']))
        self.assertNotIn(('kohnan:235','pet_temporary_care'),m)
        for i in ('kohnan:207','kohnan:229'):
            self.assertTrue(any('受付成立は保証しない' in x['value'] for x in m[i,'pet_temporary_care']['fields']['same_day']))
    def test_kenone_purchase_benefit_only(self):
        from tools.extend_kenone_purchase_benefit import LOC
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        records=[r for r in d['records'] if r['status']=='kenone_purchase_benefit_20261227']
        self.assertEqual(len(records),22)
        self.assertEqual({r['store_id'] for r in records},set(LOC))
        for r in records:
            self.assertEqual(r['service_id'],'pet_grooming')
            self.assertEqual(r['price_examples'],[])
            self.assertEqual(len(r['fields']),1)
            f=r['fields'][0]
            self.assertEqual(f['field'],'purchase_condition')
            self.assertEqual(f['scope'],'provider_policy_for_verified_store')
            self.assertIn('通常の美容利用に生体購入が必須とは確認できない',f['value'])
            self.assertIn('割引額・期限・利用店舗',f['value'])
            self.assertTrue(any(x['source_id']==f['source_id'] for x in m[r['store_id'],'pet_grooming']['fields']['purchase_condition']))
        self.assertIn('purchase_condition',m['kohnan:152','pet_grooming']['unknown_fields'])
    def test_legacy_photo_nishio_scope_and_limits(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        o=m['dcm:02_4507','certificate_photo']
        self.assertTrue(any('DAIKI EX岡山店' in f['value'] and f['scope']=='store_specific_official_directory' for f in o['fields']['provider']))
        self.assertTrue(any('美肌' in f['value'] and '直接申請の対応は未確認' in f['value'] for f in o['fields']['equipment']))
        self.assertTrue({'fee','reservation','service_hours','delivery','carry_in'}<=set(o['unknown_fields']))
        for i in ('dcm:02_4028','dcm:02_4063','dcm:02_4563'):
            self.assertIn('provider',m[i,'certificate_photo']['unknown_fields'])
        n=m['dcm:01_0305','nameplate_making']
        self.assertTrue(any('杢座/杢左' in f['value'] and f['scope']=='provider_policy_for_verified_store' for f in n['fields']['provider']))
        self.assertIn('fee',m['dcm:02_4562','nameplate_making']['unknown_fields'])
        self.assertIn('reservation',n['unknown_fields'])
        k=m['kohnan:152','self_workshop']
        self.assertTrue(any('2018/11/6' in f['value'] and '確約はない' in f['value'] for f in k['fields']['same_day']))
        self.assertIn('service_hours',k['unknown_fields'])
        self.assertIn('same_day',m['kohnan:152','tool_rental']['unknown_fields'])
    def test_kutchan_hachioji_dated_evidence_separation(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        k=m['dcm:03_0706','self_workshop']
        self.assertTrue(any('2015年' in f['value'] and '現存は確認できない' in f['value'] for f in k['fields']['equipment']))
        self.assertIn('reservation',k['unknown_fields'])
        self.assertIn('service_hours',k['unknown_fields'])
        self.assertIn('carry_in',m['dcm:03_0706','staff_wood_processing_workshop']['unknown_fields'])
        h=m['dcm:03_3206','pet_grooming']
        self.assertTrue(any('旧' not in f['value'] and '2031/4/17' in f['value'] and f['scope']=='store_specific_provider_reviewed' for f in h['fields']['provider']))
        self.assertTrue(any('協会' in f['value'] and '猫カット' in f['value'] for f in h['fields']['eligible_user']))
        self.assertIn('reservation',h['unknown_fields'])
        self.assertIn('same_day',h['unknown_fields'])
        self.assertIn('reservation',m['dcm:03_3206','pet_hotel']['unknown_fields'])
    def test_editorial_dated_workshop_observations_keep_limits(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i,fs in [('kohnan:803',('same_day','quantities')),('kohnan:89',('same_day',))]:
            r=m[i,'self_workshop']
            for f in fs:
                self.assertTrue(any(x.get('source_id','').startswith('ewo54:') and x['scope']=='third_party_store_reference_not_official' for x in r['fields'][f]))
            self.assertIn('reservation',r['unknown_fields'])
            self.assertIn('delivery',r['unknown_fields'])
        self.assertIn('service_hours',m['kohnan:803','self_workshop']['unknown_fields'])
        self.assertIn('reservation',m['dcm:13_0304','self_workshop']['unknown_fields'])
    def test_all_store_detail_sources(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        self.assertEqual({s['store_id'] for s in d['contexts']},set(self.base))
        self.assertTrue(all(s['opening_hours'] for s in d['contexts']))
        src={r['id']:r for r in d['sources']}
        self.assertEqual(sum(r['retrieval']=='official_linked_provider_page' for r in src.values()),167)
        self.assertEqual(len(d['provider_failures']),0)
        self.assertEqual(len(d['dcm_provider_detail_rechecks']),16)
        self.assertTrue(all(r['status']=='fetch_failed' for r in d['dcm_provider_detail_rechecks']))
        for r in d['records']:
            self.assertFalse(r['store_id']=='kohnan:327' and r['service_id']=='pet_grooming')
            for f in r['fields']:self.assertIn(f['source_id'],src)
        pp=[(r['store_id'],p) for r in d['records'] for p in r['price_examples'] if p['service_id']==r['service_id']]
        self.assertEqual(len(pp),321)
        self.assertEqual(len({i for i,p in pp}),84)
        self.assertTrue(any(i=='dcm:12_0487' and p['yen']==4950 and p['unit']=='1泊' for i,p in pp))
        self.assertTrue(any(i=='kohnan:205' and p['yen']==4500 and p['unit']=='1泊2日' for i,p in pp))
        self.assertTrue(any(i=='kohnan:211' and '換算不可' in p['unit'] for i,p in pp))
        matrix={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertNotIn(('kohnan:327','pet_grooming'),matrix)
        for i in ('dcm:12_0487','dcm:03_3004'):self.assertEqual(self.get('pet-short',i),'conditional_candidate')
        self.assertEqual(self.get('repair-brushcutter','kohnan:831'),'conditional_candidate')
        self.assertEqual(self.get('farm-rental','kohnan:831'),'conditional_candidate')
        self.assertEqual(self.get('farm-rental','kohnan:63'),'unknown')
        self.assertEqual(sum(len(r['fields']) for r in self.p['condition_matrix' ]),21606)
        self.assertEqual(sum(len(r['unknown_fields']) for r in self.p['condition_matrix' ]),10133)
    def test_phone_verified_tariff_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        review=d['phone_verified_tariff_review']
        self.assertEqual(len(review['new_keys']),34)
        self.assertEqual(review['new_keys'],review['priority_new_keys'])
        self.assertEqual(len(review['verified']),7)
        self.assertIn('kohnan:78',review['excluded'])
        rows=[r for r in d['records'] if r.get('status')=='phone_verified_tariffs_20261227']
        self.assertTrue(all(r['store_id'] in review['verified'] for r in rows))
        matrix={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in ('kohnan:151','kohnan:201','kohnan:347'):
            self.assertTrue(any('猫も取扱なし' in f['value'] for f in matrix[i,'pet_hotel']['fields']['prohibited']))
            self.assertIn('prohibited',matrix[i,'pet_temporary_care']['unknown_fields'])
        self.assertTrue(any('猫5,500円' in f['value'].replace(' ','') for f in matrix['kohnan:180','pet_hotel']['fields']['fee_scope']))
        self.assertTrue(any('最長3日' in f['value'] for f in matrix['kohnan:89','pet_hotel']['fields']['prohibited']))
        self.assertTrue(any('身分証明書' in f['value'] for f in matrix['kohnan:265','pet_temporary_care']['fields']['bring_items']))
    def test_image_verified_tariff_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        review=d['image_verified_tariff_review']
        self.assertEqual(len(review['new_keys']),17)
        self.assertEqual(review['new_keys'],review['priority_new_keys'])
        self.assertEqual(set(review['verified']),{'kohnan:41','kohnan:378'})
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertNotIn(('kohnan:378','pet_temporary_care'),m)
        self.assertTrue(any('営業時間外はスタッフ不在' in f['value'] for f in m['kohnan:41','pet_hotel']['fields']['worker']))
        self.assertIn('prohibited',m['kohnan:41','pet_temporary_care']['unknown_fields'])
        self.assertTrue(any('DXルーム' in f['value'] for f in m['kohnan:378','pet_hotel']['fields']['equipment']))
        self.assertTrue(any('生体購入を通常サービス利用の必須条件とはしていない' in f['value'] for f in m['dcm:02_4563','pet_hotel']['fields']['purchase_condition']))
        self.assertIn('purchase_condition',m['dcm:02_4563','pet_microbubble_shampoo']['unknown_fields'])
        rows=[r for r in d['records'] if r.get('status')=='image_verified_tariffs_20261227']
        prices=[p for r in rows if r['store_id']=='kohnan:41' for p in r['price_examples']]
        self.assertTrue(any(p['unit']=='4泊目以降の1泊' and p['yen']==3080 for p in prices))
        self.assertTrue(any(p['unit']=='日帰り（4時間以上）' and p['yen']==1760 for p in prices))
    def test_priority_discount_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        review=d['priority_discount_review']
        self.assertEqual(len(review['new_keys']),27)
        self.assertEqual(review['new_keys'],review['priority_new_keys'])
        rows=[r for r in d['records'] if r.get('status')=='priority_discount_conditions_20261227']
        self.assertEqual(sum(r['source_id']=='pdc62:coupon' for r in rows),23)
        for r in rows:
            if r['source_id']=='pdc62:coupon':
                self.assertTrue(all(f['field']=='fee_scope' and '12/31まで' in f['value'] and '通常料金' in f['value'] for f in r['fields']))
                self.assertIn(r['service_id'],('pet_hotel','pet_grooming'))
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertTrue(any('生体購入が必須とはしない' in f['value'] for f in m['kohnan:38','pet_hotel']['fields']['purchase_condition']))
        self.assertTrue(any('犬猫ホテルの予約手続' in f['value'] for f in m['kohnan:36','pet_hotel']['fields']['procedure']))
    def test_store_note_conditions(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        review=d['store_note_conditions_review']
        self.assertEqual(len(review['priority_new_keys']),9)
        self.assertEqual(review['priority_new_keys'],review['new_keys'])
        rows=[r for r in d['records'] if r.get('status')=='store_note_conditions_20261227']
        short=[r for r in rows if r['service_id']=='pet_temporary_care']
        self.assertEqual({r['store_id'] for r in short},{'kohnan:211','kohnan:309'})
        self.assertTrue(all(r['fields'][0]['field']=='prohibited' and r['fields'][0]['source_page']==2 for r in short))
        hotel=[r for r in rows if r['service_id']=='pet_hotel']
        self.assertEqual(len(hotel),7)
        self.assertTrue(any(r['store_id']=='kohnan:338' and '中断' in r['fields'][0]['value'] for r in hotel))
        self.assertTrue(any(r['store_id']=='kohnan:239' and '最大連泊数' in r['fields'][0]['value'] for r in hotel))
        self.assertTrue(any(r['store_id']=='kohnan:239' and '営業時間外スタッフ不在' in r['fields'][0]['value'] for r in hotel))

    def test_current_pet_booking_routes(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        review=d['current_pet_booking_review']
        self.assertEqual(len(review['priority_new_keys']),18)
        self.assertEqual(review['priority_new_keys'],review['new_keys'])
        rows=[r for r in d['records'] if r.get('status')=='current_pet_booking_routes_20261227']
        procedures=[r for r in rows if r['fields'][0]['field']=='procedure']
        self.assertEqual(len(procedures),10)
        for r in procedures:
            self.assertEqual(r['service_id'],'pet_hotel')
            self.assertIn('短時間預かり',r['fields'][0]['value'])
            self.assertIn('予約完了',r['fields'][0]['value'])
            self.assertIn('未確認',r['fields'][0]['value'])
        offers=[r for r in rows if r['fields'][0]['field']=='purchase_condition']
        self.assertEqual({r['store_id'] for r in offers},{'kohnan:154','kohnan:254','kohnan:371','kohnan:389','kohnan:806'})
        self.assertTrue(all('必須とはしない' in r['fields'][0]['value'] for r in offers))
        self.assertTrue(any(r['store_id']=='kohnan:254' and r['fields'][0]['field']=='quantities' and '1回につき1頭' in r['fields'][0]['value'] for r in rows))
        self.assertFalse(any(r['store_id'] in ('kohnan:258','kohnan:279','kohnan:282','kohnan:348') for r in procedures))

    def test_photo_reprint_and_dated_workshop(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        review=d['photo_reprint_wood_review']
        self.assertEqual(len(review['priority_new_keys']),6)
        rows=[r for r in d['records'] if r.get('status')=='photo_reprint_wood_20261227']
        photos=[r for r in rows if r['service_id']=='certificate_photo']
        self.assertEqual(len(photos),3)
        for r in photos:
            self.assertEqual({f['field'] for f in r['fields']},{'carry_in'})
            self.assertIn('任意のJPEG',r['fields'][0]['value'])
            self.assertIn('24時間以内',r['fields'][1]['value'])
        wood=[r for r in rows if r['service_id']=='wood_cut']
        self.assertEqual(len(wood),3)
        for r in wood:
            self.assertEqual(r['fields'][0]['scope'],'dated_store_official_reference')
            self.assertIn('2018年',r['fields'][0]['value'])
            self.assertIn('現在',r['fields'][0]['value'])

    def test_priority_provider_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        review=d['priority_provider_review']
        self.assertEqual(len(review['new_keys']),8)
        self.assertEqual(review['new_keys'],review['priority_new_keys'])
        rows=[r for r in d['records'] if r.get('status')=='priority_provider_research_20261227']
        self.assertEqual(sum(r['source_id'].startswith('ppr63:ken_job_') for r in rows),5)
        for r in rows:
            if r['source_id'].startswith('ppr63:ken_job_'):
                self.assertTrue(all(f['field']=='worker' and '夜間常駐' in f['value'] and '未確認' in f['value'] for f in r['fields']))
        sources={s['id']:s for s in d['sources']}
        self.assertTrue(all(sources[r['source_id']]['sha256_scope']=='retrieved_web_page_text_excerpts_not_original_html' for r in rows if r['source_id'].startswith('ppr63:ken_job_')))
        self.assertTrue(all('矛盾' in f['value'] for r in rows if r['source_id']=='ppr63:noah_feature' for f in r['fields']))
    def test_tire_delivery_photo_and_cycle_routes(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=self.p['tire_delivery_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(set(v['stores']),{'dcm:03_3006','dcm:02_4562','dcm:02_4063','dcm:02_4028'})
        for i,r in v['stores'].items():
            self.assertEqual(r['ticket_four_yen'],10520)
            self.assertEqual(r['minimum_example_four_yen'],r['ticket_four_yen']+4*(r['valve_each_from_yen']+r['disposal_each_from_yen']))
            self.assertEqual(r['minimum_example_difference_yen'],2160)
            self.assertEqual(r['wheel_set_four_yen'],6600)
            self.assertTrue(any('通常の持込' in f['value'] for f in m[i,'auto_in_car_pit']['fields']['delivery']))
            self.assertFalse(any(x.get('source_id','').startswith('tdpc:') for x in m[i,'auto_in_car_pit']['fields'].get('same_day',[])))
            self.assertTrue(all(x.get('source_id')=='ddrp:jca_products' and '持込タイヤの即日可否' in x['value'] for x in m[i,'auto_in_car_pit']['fields'].get('same_day',[])))
        self.assertIn('仮予約',v['generic_bring_scope'])
        for i in ('dcm:01_0281','dcm:01_0305','dcm:01_0308'):
            self.assertTrue(any('未公表' in f['value'] and f['scope']=='provider_policy_for_verified_store' for f in m[i,'certificate_photo']['fields']['fee']))
        self.assertTrue(any(f['scope']=='third_party_store_reference_not_official' for f in m['dcm:02_4507','certificate_photo']['fields']['equipment']))
        self.assertTrue(any(f['scope']=='store_specific_official_directory' and 'DAIKI EX岡山店' in f['value'] for f in m['dcm:02_4507','certificate_photo']['fields']['provider']))
        self.assertIn('bring_items',m['dcm:02_4453','certificate_photo']['unknown_fields'])
        self.assertIn('purchase_condition',m['kohnan:831','bike_share']['unknown_fields'])
        self.assertIn('purchase_condition',m['kohnan:101','bike_share']['unknown_fields'])
        self.assertEqual(len(d['tire_delivery_photo_cycle_review']['hello_store_ids']),14)
        self.assertEqual(len(d['tire_delivery_photo_cycle_review']['new_keys']),49)
        self.assertTrue(any('個人所有車両' in f['value'] and f['scope']=='provider_policy_for_verified_store' for f in m['kohnan:144','bike_share']['fields']['carry_in']))
    def test_pet_care_appointment_detail_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        v=d['pet_care_appointment_review']
        self.assertEqual(sum(v['new_fields'].values()),54)
        self.assertEqual(len(v['shared_emergency_store_ids']),18)
        self.assertEqual(len(v['new_keys']),54)
        self.assertTrue(any('猫トリミング不可' in f['value'] for f in m['kohnan:38','pet_grooming']['fields']['prohibited']))
        self.assertTrue(any('累計・追加額' in f['value'] for f in m['kohnan:38','pet_hotel']['fields']['fee_scope']))
        self.assertTrue(all(f.get('source_id')!='pca:peace_hotel' for f in m['kohnan:38','pet_hotel']['fields'].get('purchase_condition',[])))
        self.assertTrue(any('大型犬取扱なし' in f['value'] for f in m['kohnan:327','pet_temporary_care']['fields']['prohibited']))
        self.assertNotIn(('kohnan:327','pet_grooming'),m)
        self.assertTrue(any('病院' in f['value'] and '併用予約は別途確認' in f['value'] for f in m['kohnan:338','pet_hotel']['fields']['combination']))
        self.assertTrue(any('9時台' in f['value'] for f in m['kohnan:222','pet_grooming']['fields']['service_hours']))
        self.assertTrue(any('1/1休業' in f['value'] for f in m['dcm:03_3004','pet_temporary_care']['fields']['service_hours']))
        self.assertFalse(any(f.get('source_id')=='pca:petland_holiday_img' for f in m['dcm:03_3012','pet_hotel']['fields']['service_hours']))
        prices=[p for r in d['records'] if r['store_id']=='kohnan:38' and r['service_id']=='pet_hotel' and r.get('status')=='pet_care_appointment_detail_20261226' for p in r['price_examples']]
        self.assertEqual(len(prices),8)
        self.assertTrue(all(p['unit'] in ('初日（表記）','2日目以降（表記）') and '総額' in p['condition'] for p in prices))
    def test_registry_quantity_and_public_care_scope(self):
        v=self.p['pet_registry_care_routes'];m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['registry']),13)
        self.assertNotIn('kohnan:75',v['registry'])
        self.assertIn('quantities',m['kohnan:75','pet_hotel']['unknown_fields'])
        self.assertEqual(v['registry']['kohnan:154'][0]['register_number'],'230039')
        self.assertEqual(v['registry']['kohnan:154'][0]['counts'],'犬12、ネコ2')
        self.assertEqual(v['registry']['kohnan:309'][0]['register_number'],'260033')
        self.assertTrue(any('ホテル専用定員' in x['value'] and x['scope']=='store_specific_official_directory' for x in m['kohnan:309','pet_hotel']['fields']['quantities']))
        self.assertEqual(sum(len(x['fields']) for x in v['national']['applied']),125)
        self.assertTrue(any(x['scope']=='national_policy_not_store_confirmed' and '個店' not in x['value'] and '未確認' in x['value'] for r in self.p['condition_matrix'] for x in r['fields'].get('equipment',[]) if x.get('source_id')=='pcs:moe_dogcat'))
        self.assertTrue(any(x['scope']=='dated_store_official_reference' and '2024-08-31' in x['value'] for x in m['dcm:13_0304','pet_hotel']['fields']['fee']))
        self.assertTrue(any('2026-12-20' in x['value'] for x in m['kohnan:227','pet_hotel']['fields']['combination']))
        self.assertIn('旧マリー料金',v['specialist_additions']['kohnan:309']['details'])
    def test_independent_pet_providers_and_tire_purchase_comparison(self):
        from tools.extend_pet_specialist_and_tire_comparison import tire_break_even
        v=self.p['pet_specialist_tire_routes'];m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['pets']),4)
        self.assertEqual(len(v['petland_routes']),5)
        self.assertFalse(v['petland_routes']['dcm:03_3011']['explicit_grooming'])
        self.assertTrue(any('トロピカルファーム' in x['value'] for x in m['dcm:03_3011','pet_hotel']['fields']['combination']))
        self.assertIn('eligible_user',m['dcm:03_3012','pet_grooming']['unknown_fields'])
        self.assertEqual(v['pets']['dcm:03_3208']['short'][2]['day_cap_yen'],4200)
        self.assertEqual(v['pets']['dcm:03_4302']['short'][0]['hour_yen'],380)
        self.assertNotIn(('dcm:03_4302','pet_temporary_care'),m)
        self.assertIn('fee',m['dcm:03_3103','pet_hotel']['unknown_fields'])
        self.assertTrue(any('新規の7歳以上' in x['value'] for x in m['dcm:03_3103','pet_grooming']['fields']['eligible_user']))
        self.assertTrue(any('予約優先' in x['value'] for x in m['dcm:03_3103','pet_grooming']['fields']['same_day']))
        self.assertTrue(any('かかりつけ' in x['value'] and x['scope']=='provider_policy_for_verified_store' for x in m['dcm:01_0308','pet_hotel']['fields']['eligible_user']))
        self.assertIn('same_day',m['dcm:03_4302','pet_hotel']['unknown_fields'])
        t=v['tire_comparison']
        self.assertEqual(len(t),5)
        self.assertNotIn('dcm:02_4453',t)
        self.assertEqual(t['dcm:01_0308']['in_store']['four_yen'],8360)
        self.assertEqual(t['dcm:01_0308']['bring_15']['four_yen'],12320)
        self.assertEqual(t['dcm:01_0308']['published_17_bring_unconfirmed']['four_yen'],14080)
        self.assertEqual(t['dcm:01_0308']['break_even_yen'],3960)
        self.assertEqual(tire_break_even(40000,36500,8360,12320,eligible=True),460)
        self.assertEqual(tire_break_even(40000,35500,8360,12320,eligible=True),-540)
        self.assertEqual(tire_break_even(40000,36040,8360,12320,eligible=True),0)
        self.assertIsNone(tire_break_even(40000,35500,8360,12320,eligible=False))
    def test_tool_reform_and_outlet_scope(self):
        v=self.p['tool_reform_outlet_routes'];m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['floor_search']['stores']),43)
        self.assertEqual(len(v['tool_rental']['dual_workroom_store_ids']),16)
        self.assertEqual(sum(len(x) for x in v['tool_rental']['changed_store_fields'].values()),70)
        for i,fs in v['tool_rental']['changed_store_fields'].items():
            self.assertTrue(set(fs)<={'provider','purchase_condition','combination'})
            for f in fs:
                self.assertTrue(any(x['source_id']=='tro:d_tool' and x['scope']=='purpose_limited_chain_policy' for x in m[i,'tool_rental']['fields'][f]))
        self.assertEqual(len(v['fixture_form_store_ids']),32)
        for i,fs in v['fixture_form_store_ids'].items():
            self.assertEqual(len(fs),7)
            self.assertTrue(all(x['scope']=='purpose_limited_chain_policy' for x in m[i,'remodeling']['fields']['equipment']))
        self.assertEqual(len(v['pit_photos']),5)
        self.assertIn('equipment',m['dcm:03_3006','auto_in_car_pit']['unknown_fields'])
        self.assertIn('equipment',m['dcm:02_4453','auto_in_car_pit']['unknown_fields'])
        self.assertTrue(any(x['source_id']=='tro:pic_toyota_2' for x in m['dcm:01_0308','auto_in_car_pit']['fields']['equipment']))
        self.assertEqual(len(v['outlet_products']),10)
        self.assertEqual(len({x['store_id'] for x in v['outlet_products']}),8)
        self.assertEqual(sum(x['remodeling_listed'] for x in v['outlet_products']),6)
        self.assertTrue(all(not x['price_conflict'] for x in v['outlet_products']))
        self.assertEqual(next(x['detail_taxin_yen'] for x in v['outlet_products'] if 'mitte' in x['title']),512600)
    def test_bike_registration_and_distinct_support_routes(self):
        v=self.p['bike_registration_support_routes'];m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['registration_stores']),28)
        self.assertEqual(sum(x['bike_repair_listed'] for x in v['registration_stores'].values()),19)
        self.assertEqual({x['store_id'] for x in v['rejected_registration_matches']},{'kohnan:127','kohnan:230'})
        self.assertEqual(v['registration_stores']['kohnan:227']['phone'],'045-948-6045')
        self.assertEqual(v['region_guides']['神奈川県']['fee_yen'],700)
        self.assertIn('reservation',m['dcm:03_0205','bike_repair']['unknown_fields'])
        self.assertTrue(any('通常自転車修理とは別の防犯登録' in f['value'] for f in m['dcm:03_0205','bike_repair']['fields']['combination']))
        self.assertEqual(len(v['aftercare_details']['stores']),61)
        self.assertNotIn('kohnan:381',v['aftercare_details']['stores'])
        for i in v['aftercare_details']['stores']:
            self.assertTrue(any('通常店頭修理の禁止事項ではない' in f['value'] for f in m[i,'bike_repair']['fields']['prohibited']))
            self.assertIn('reservation',m[i,'bike_repair']['unknown_fields'])
        self.assertEqual(len(v['convenience_support']['stores']),47)
        self.assertEqual(len(v['convenience_support']['both_furniture_delivery_store_ids']),39)
        self.assertTrue(any('蛇口直結型のみ' in f['value'] for f in m['kohnan:831','convenience_support']['fields']['equipment']))
        self.assertIn('procedure',m['kohnan:831','furniture_assembly_delivery']['unknown_fields'])
        o=v['outlet_and_storage'];self.assertTrue(o['kawanishi']['stedia']['price_conflict'])
        self.assertEqual((o['kawanishi']['stedia']['list_taxin_yen'],o['kawanishi']['stedia']['detail_taxin_yen']),(1059300,767800))
        self.assertTrue(all(x.get('source_id')=='ptd:reform_180_13584' and x['scope']=='dated_store_official_reference' for x in m['kohnan:180','remodeling']['fields']['equipment']))
        self.assertNotIn('equipment',m['kohnan:124','remodeling']['unknown_fields'])
        self.assertEqual([x['simple_sum_reference_yen'] for x in o['storage_reform_examples']],[70180,92180])
        self.assertEqual(v['recall']['published_jst'],'2026-08-19')
        self.assertEqual(v['recall']['dcm_sales_through'],'2026-07-22')
        self.assertEqual(len(v['recall']['manufacturer_models']),4)
        h=(ROOT/'facility-purpose-analysis.html').read_text()
        for k in ('bike-security-registration-directory','bike-repair-membership-exclusions','dcm-electric-cycle-recall','convenience-support-fixture-conditions','furniture-delivery-vs-home-support','small-shed-product-examples','kohnan-exhibit-price-conflict'):self.assertIn('id="'+k+'"',h)
    def test_truck_public_road_and_independent_pet_directory(self):
        v=self.p['truck_road_pet_directory_routes'];m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(v['vehicle_store_count'],104)
        self.assertEqual(v['vehicle_label_counts'],{'軽トラック貸出 (90分)':103,'1.5tトラック貸出 (90分)':15,'1.5t超トラック貸出 (90分)':5})
        for i,entry in v['stores'].items():
            self.assertTrue(entry['rental_contract_conditions_unknown'])
            r=m[i,'truck_rental']
            for key in ('eligible_user','bring_items','prohibited'):
                self.assertTrue(any(f['scope']=='national_policy_not_store_confirmed' for f in r['fields'][key]))
            self.assertTrue('same_day' in r['unknown_fields'] and 'reservation' in r['unknown_fields'])
            self.assertTrue(any('マイナ免許証の受付運用は未確認' in f['value'] for f in r['fields']['bring_items']))
        self.assertTrue(any('準中型' in f['value'] and f['scope']=='direct_store_listing_condition' for f in m['kohnan:803','truck_rental']['fields']['eligible_user']))
        self.assertEqual(v['license_table'][0]['gross_under_t'],3.5)
        self.assertEqual(v['license_table'][1]['payload_under_t'],3)
        self.assertTrue(v['cainz_comparison']['outside_fixed_stores'])
        self.assertEqual((v['cainz_comparison']['max_minutes'],v['cainz_comparison']['max_km']),(120,80))
        q=v['pet_independent_pages']
        self.assertEqual(len(q),14)
        self.assertEqual(q['kohnan:89']['listed_services'],['ワンちゃんトリミング','ネコちゃんトリミング','ワンちゃんペットホテル','ネコちゃんペットホテル'])
        self.assertEqual(q['kohnan:76']['listed_services'],[])
        self.assertNotEqual(q['kohnan:76']['phones'][0],q['kohnan:76']['separate_registered_operator']['phone'])
        self.assertEqual(len(v['welfare_municipal_purchase_documents']),3)
        for i,x in v['welfare_municipal_purchase_documents'].items():
            self.assertTrue(x['purchase_not_rental'] and x['municipal_agent_registration_not_confirmed'])
            self.assertTrue(any('レンタル・通常購入・初回店頭相談の必須持参品ではない' in f['value'] for f in m[i,'welfare_support_department']['fields']['bring_items']))
            self.assertIn('reservation',m[i,'welfare_support_department']['unknown_fields'])
        h=(ROOT/'facility-purpose-analysis.html').read_text()
        for k in ('truck-public-road-conditions','truck-weight-licence-check','pet-independent-provider-list','welfare-local-purchase-application'):self.assertIn('id="'+k+'"',h)
    def test_soil_photo_and_fixture_evidence(self):
        v=self.p['soil_photo_equipment_routes'];m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(v['dcm_online_closure']['published_jst'],'2026-12-15')
        self.assertIsNone(v['dcm_online_closure']['replacement_opening_date'])
        self.assertFalse(any(r['chain']=='dcm' and r['service_id']=='store_pickup_order' for r in m.values()))
        d=v['soil_routes']['dcm_soil']
        self.assertEqual((d['directory_total_stores'],len(d['exact_selected_stores']),len(d['products'])),(165,9,15))
        self.assertEqual(len({x['jan'] for x in d['products']}),15)
        self.assertTrue(v['soil_routes']['outside_fixed_condition_denominator'])
        c=v['soil_routes']['cainz_soil']
        self.assertTrue(c['outside_fixed_stores'])
        self.assertEqual((c['valid_from'],c['valid_through'],c['fees_yen']),('2026-12-19','2027-06-30',0))
        self.assertEqual(len(v['dnp_exact_hours']),3)
        for i,x in v['dnp_exact_hours'].items():
            self.assertEqual(x['published_service_hours'],'24時間')
            self.assertTrue(any('24時間' in f['value'] for f in m[i,'certificate_photo']['fields']['service_hours']))
            self.assertTrue(x['access_not_guaranteed'])
        self.assertEqual(len(v['passport_photo_store_ids']),11)
        for i in v['passport_photo_store_ids']:
            self.assertTrue(any(f['scope']=='national_policy_not_store_confirmed' and '提出先条件' in f['value'] for f in m[i,'certificate_photo']['fields']['prohibited']))
        self.assertEqual(len(v['helper_target_equipment']),16)
        for i in v['helper_target_equipment']:
            self.assertTrue(any('店頭設備・貸出工具' in f['value'] for f in m[i,'living_support']['fields']['equipment']))
        h=(ROOT/'facility-purpose-analysis.html').read_text()
        for k in ('dcm-old-online-closure','used-soil-pot-routes','dnp-certificate-photo-hours'):self.assertIn('id="'+k+'"',h)
    def test_reform_exact_form_product_routes(self):
        v=self.p['reform_product_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['dcm_product_forms']),7)
        self.assertEqual(len(v['dcm_store_routes']),42)
        self.assertTrue(all(len(q['matched_store_ids'])==42 for q in v['dcm_product_forms'].values()))
        self.assertTrue(all(q['not_matched_store_ids']==['dcm:03_6101'] for q in v['dcm_product_forms'].values()))
        self.assertIn('背面型または隅付型',v['dcm_product_forms']['温水洗浄便座']['eligibility_gate'])
        self.assertEqual(len(v['dcm_store_routes']['dcm:03_3012']['ドアホン']['paths']),2)
        self.assertTrue(any('発行受付番号' in f['value'] for f in m['dcm:03_3012','remodeling']['fields']['bring_items']))
        self.assertTrue(any('回答まで数日' in f['value'] and '即日施工' in f['value'] for f in m['dcm:03_3012','remodeling']['fields']['same_day']))
        self.assertEqual(len(v['kohnan_area_store_matches']),21)
        self.assertEqual(len(v['kohnan_area_sources']),8)
        self.assertEqual(len(v['kohnan_product_examples']),7)
        self.assertEqual(v['kohnan_product_examples']['洗面化粧台']['simple_sum_reference_yen'],94380)
        self.assertEqual(v['kohnan_product_examples']['洗浄便座']['valid_through'],'2027-01-06')
        self.assertEqual(v['kohnan_product_examples']['システムキッチン']['work_duration'],'約３日')
        self.assertIn('kohnan:803',v['kohnan_area_store_matches'])
        self.assertEqual(v['dcm_specialist_showrooms']['dcm:13_0297']['phone'],'047-413-7321')
        self.assertTrue(any('体感型空間展示' in f['value'] for f in m['dcm:13_0297','remodeling']['fields']['equipment']))
        self.assertTrue(any('回答まで数日' in f['value'] and '即日施工' in f['value'] for f in m['dcm:13_0297','remodeling']['fields']['same_day']))
        h=(ROOT/'facility-purpose-analysis.html').read_text()
        for k in ('reform-exact-product-routes','reform-kohnan-work-examples','reform-hometech'):self.assertIn('id="'+k+'"',h)
    def test_separate_benben_aftercare_and_photo_routes(self):
        v=self.p['separate_service_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['benben_stores']),4)
        self.assertTrue(v['benben_stores']['dcm:03_3012']['shoe_repair_explicit_exclusion'])
        self.assertNotIn(('dcm:03_3012','shoe_repair'),m)
        for i in ('dcm:03_3011','dcm:03_3108','dcm:03_3206'):
            self.assertTrue(any('履き慣れた靴' in f['value'] for f in m[i,'shoe_repair']['fields']['carry_in']))
            self.assertIn('same_day',m[i,'shoe_repair']['unknown_fields'])
        self.assertTrue(any('バンドソー' in f['value'] for f in m['dcm:03_3011','staff_wood_processing_workshop']['fields']['equipment']))
        self.assertIn('equipment',m['dcm:03_3011','wood_cut']['unknown_fields'])
        self.assertEqual(v['aftercare']['matched_store_municipality_rows'],61)
        self.assertEqual(len(v['aftercare']['stores']),62)
        self.assertEqual(v['aftercare']['stores']['kohnan:381']['status'],'municipality_not_found_in_list')
        self.assertFalse(v['aftercare']['lite_mobile_repair'])
        self.assertIn('service_hours',m['kohnan:381','bike_repair']['unknown_fields'])
        self.assertEqual(v['dcm_aftercare']['labor_discount_set_percent'],50)
        self.assertEqual(v['dcm_aftercare']['labor_discount_security_only_percent'],30)
        self.assertEqual(v['dcm_aftercare']['labor_discount_cycling_only_percent'],20)
        self.assertFalse(v['photo_online_alternative']['onsite_service'])
        self.assertEqual(v['photo_online_alternative']['store_ids'],[])
        self.assertEqual(v['photo_online_alternative']['size_price_example']['example_30_yen'],600)
        self.assertEqual(v['dated_coupon_context']['valid_through'],'2026-12-31')
        for i in ('dcm:02_4563','dcm:03_0137'):
            self.assertEqual(len(m[i,'photo_print']['unknown_fields']),17)
        h=(ROOT/'facility-purpose-analysis.html').read_text()
        self.assertIn('id="photo-online-alternative"',h)
        self.assertIn('id="bike-purchase-aftercare"',h)
    def test_staff_routing_scope_and_exceptions(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['staff_repair_routing_review']
        self.assertEqual(len(v['routes']),177)
        self.assertEqual(len(v['exact_jobs']),9)
        self.assertEqual(v['skipped'],[])
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertTrue(any(f['scope']=='chain_staff_role_example_for_listed_service' for f in m['kohnan:183','key_making']['fields']['procedure']))
        self.assertTrue(any(f['scope']=='store_specific_official_directory' and '在店は未確認' in f['value'] for f in m['kohnan:183','bike_repair']['fields']['provider']))
        self.assertIn('reservation',m['kohnan:183','bike_repair']['unknown_fields'])
        self.assertNotIn('kohnan:76:key_making',v['routes'])
        self.assertIn('procedure',m['kohnan:76','key_making']['unknown_fields'])
        self.assertTrue(all(x['card_source_id'] in {q['id'] for q in d['sources']} for x in v['routes'].values()))
    def test_shortcare_reform_scopes(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertTrue(any('0138-47-3100' in f['value'] for f in m['dcm:03_3004','pet_temporary_care']['fields']['procedure']))
        self.assertTrue(any('55×70×55cm' in f['value'] for f in m['dcm:12_0487','pet_temporary_care']['fields']['equipment']))
        self.assertIn('carry_in',m['dcm:12_0487','pet_temporary_care']['unknown_fields'])
        self.assertTrue(any('2時間まで550円' in f['value'] for f in m['kohnan:253','pet_temporary_care']['fields']['fee_scope']))
        self.assertTrue(any('給餌は未確認' in f['value'] for f in m['kohnan:279','pet_temporary_care']['fields']['carry_in']))
        self.assertTrue(any('買い取りは不可' in f['value'] for f in m['dcm:03_3003','welfare_support_department']['fields']['purchase_condition']))
        self.assertTrue(any('通常来店での必須携行品ではない' in f['value'] for f in m['dcm:03_3011','welfare_support_department']['fields']['bring_items']))
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())['shortcare_reform_review']
        self.assertEqual(len(d['reform_directory_ids']),34)
        self.assertEqual(len(d['shortcare_desk_ids']),12)
        for i in d['reform_directory_ids']:
            self.assertTrue(any('個店名・店舗コード一致' in f['value'] for f in m[i,'remodeling']['fields']['provider']))
            if i not in self.p['appliance_reform_routes']['reform_store_routes']:
                self.assertIn('same_day',m[i,'remodeling']['unknown_fields'])
            else:
                self.assertTrue(all('即日施工' in f['value'] and f['scope']=='chain_policy_for_listed_service' for f in m[i,'remodeling']['fields']['same_day']))
            self.assertTrue(any('申込当日施工を意味しない' in f['value'] for f in m[i,'remodeling']['fields']['quantities']))
    def test_appliance_reform_specialized_routes(self):
        v=self.p['appliance_reform_routes'];m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['new_keys']),194)
        self.assertEqual(len(v['delivery_store_ids']),41)
        self.assertEqual(len(v['reform_store_routes']),30)
        self.assertEqual(sum('clean' in x for x in v['reform_store_routes'].values()),28)
        self.assertEqual(sum('drain' in x for x in v['reform_store_routes'].values()),20)
        self.assertEqual(len(v['fair']['store_ids']),33)
        self.assertEqual(v['stair_example']['washer_drum_floor4_reference_yen'],10450+2200+1100)
        self.assertEqual(v['drain_comparison']['dcm_yen'],9900)
        self.assertEqual(v['drain_comparison']['kohnan_yen'],54780)
        self.assertIn('作業範囲の相違',v['drain_comparison']['scope'])
        for i in v['delivery_store_ids']:
            r=m[i,'product_delivery']
            self.assertNotIn('quantities',r['unknown_fields'])
            self.assertTrue(any('最大搬入サイズ' in f['value'] for f in r['fields']['quantities']))
            self.assertTrue(any(f['scope']=='chain_policy_for_listed_service' and 'アース端子' in f['value'] for f in r['fields']['equipment']))
            self.assertNotIn('eligible_user',r['fields']) # no general customer eligibility inferred
        for i in v['reform_store_routes']:
            self.assertNotIn('same_day',m[i,'remodeling']['unknown_fields'])
        for i in ('dcm:03_0137','dcm:03_3002','dcm:03_3003','dcm:03_3009'):
            self.assertIn('same_day',m[i,'remodeling']['unknown_fields'])
        self.assertNotIn(('dcm:03_3004','welfare_support_department'),m)
        h=(ROOT/'facility-purpose-analysis.html').read_text()
        for id in ('appliance-delivery-installation','reform-specialty-reception','drain-cleaning-scope-comparison','reform-winter-fair-2026','welfare-manufacturer-display'):
            self.assertIn('id="'+id+'"',h)
    def test_pet_hotel_detail_evidence(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertTrue(any('1頭ごと' in f['value'] and f['scope']=='store_specific_provider_reviewed' for f in m['kohnan:121','pet_grooming']['fields']['quantities']))
        # Former suspended booking endpoint is not the current official directory route.
        # The newly verified public route specifies one pet per procedure, not capacity.
        self.assertNotIn('quantities',m['kohnan:254','pet_grooming']['unknown_fields'])
        self.assertTrue(all(x['source_id']=='cpbr65:dr254trim' and '受付上限' in x['value'] and '未確認' in x['value'] for x in m['kohnan:254','pet_grooming']['fields']['quantities']))
        self.assertTrue(any('1回分ずつ' in f['value'] for f in m['kohnan:121','pet_hotel']['fields']['carry_in']))
        self.assertTrue(any('必須とは記載されていない' in f['value'] for f in m['kohnan:258','pet_hotel']['fields']['carry_in']))
        self.assertTrue(any('ケン＆1' in f['value'] and '旧株式会社mahalo' in f['value'] for f in m['kohnan:254','pet_temporary_care']['fields']['provider']))
        self.assertTrue(any('14-松健福267-7' in f['value'] for f in m['kohnan:282','pet_temporary_care']['fields']['provider']))
        self.assertTrue(any('14日以内' in f['value'] for f in m['kohnan:219','pet_hotel']['fields']['quantities']))
        self.assertTrue(any('1～7歳' in f['value'] for f in m['kohnan:313','pet_temporary_care']['fields']['eligible_user']))
    def test_installation_diy_and_municipal_conditions(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['installation_diy_review']
        self.assertEqual(len(v['helper_ids']),42)
        self.assertEqual(len(v['appliance_delivery_ids']),41)
        self.assertEqual(len(v['diy_rental_ids']),16)
        self.assertEqual(len(v['k_furniture_ids']),55)
        self.assertEqual(len(v['k_convenience_ids']),47)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in v['helper_ids']:
            self.assertTrue(any('浴室工種に限る受付例' in f['value'] and f['scope']=='chain_policy_for_listed_service' for f in m[i,'living_support']['fields']['reservation']))
            self.assertTrue(any('個店の配置人数' in f['value'] for f in m[i,'living_support']['fields']['provider']))
        for i in v['appliance_delivery_ids']:
            self.assertTrue(any('一般配送の日程' in f['value'] and '2～3日' in f['value'] for f in m[i,'product_delivery']['fields']['same_day']))
        for i in v['diy_rental_ids']:
            self.assertTrue(any('DIYリフォーム相談' in f['value'] and '一般レンタル' in f['value'] for f in m[i,'tool_rental']['fields']['purchase_condition']))
        for i in v['k_furniture_ids']:
            self.assertTrue(any('他店購入家具' in f['value'] and '未確認' in f['value'] for f in m[i,'furniture_assembly_delivery']['fields']['carry_in']))
        self.assertTrue(any('令和8年12月' in f['value'] and '受領委任払' in f['value'] for f in m['dcm:03_3009','welfare_support_department']['fields']['provider']))
        self.assertFalse(any(r['store_id']!='dcm:03_3009' and r['source_id'].startswith('inst:welfare_asahikawa') for r in d['records']))
    def test_cycle_specialty_manufacturer_and_recall_scope(self):
        v=self.p['cycle_manufacturer_routes'];rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['new_keys']),55)
        self.assertEqual(len(v['dealer_routes']),36)
        self.assertEqual(sum('CHACLE' in x for x in v['dealer_routes'].values()),27)
        self.assertEqual(sum('HEAD' in x for x in v['dealer_routes'].values()),25)
        self.assertEqual(sum('EASYBIKE' in x for x in v['dealer_routes'].values()),17)
        self.assertEqual(len(v['maruishi_routes']),3)
        self.assertEqual(set(v['registration']),{'dcm:03_3208','dcm:02_4562','kohnan:381'})
        self.assertEqual(v['dealer_routes']['dcm:03_3207']['HEAD']['address_source_id'],'nplt:ageo_conversion')
        self.assertNotIn('CHACLE',v['dealer_routes']['dcm:02_4562']) # old mismatched phone
        self.assertNotIn('CHACLE',v['dealer_routes']['dcm:01_0214']) # old mismatched address
        self.assertNotIn('EASYBIKE',v['dealer_routes']['dcm:03_3012'])
        for i,r in v['dealer_routes'].items():
            if 'CHACLE' in r:
                self.assertTrue(any('タイヤ代金' in x['value'] and '工賃' in x['value'] and x['scope']=='provider_policy_for_verified_store' for x in rows[i,'bike_repair']['fields']['fee']))
        self.assertEqual(v['recall']['notice_date'],'2026-12-10')
        ids=set(v['recall']['source_ids'])
        self.assertFalse(any(f.get('source_id') in ids for r in self.p['condition_matrix'] for fs in r['fields'].values() for f in fs))
        h=(ROOT/'facility-purpose-analysis.html').read_text()
        for anchor in ('bike-manufacturer-specialty-routes','bike-additional-registration','panasonic-bicycle-battery-recall'):
            self.assertIn('id="'+anchor+'"',h)
    def test_manufacturer_warranty_and_rare_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['manufacturer_rare_review']
        self.assertEqual(len(v['panasonic_warranty_store_ids']),35)
        self.assertEqual(len(v['panasonic_eshop_phone_matches']),4)
        self.assertEqual(v['panasonic_address_without_matching_host_phone'],['dcm:03_3206'])
        self.assertEqual(len(v['photo_old_brand_ids']),2)
        self.assertEqual(len(v['selfwash_store_ids']),7)
        records=[r for r in d['records'] if r.get('status')=='manufacturer_rare_20261226']
        warranty=[r for r in records if r['source_id']=='mrare:pana_warranty']
        self.assertEqual({r['store_id'] for r in warranty},set(v['panasonic_warranty_store_ids']))
        for r in warranty:
            for f in r['fields']:
                self.assertEqual(f['scope'],'provider_policy_for_verified_store')
                self.assertIn('当店で購入したパナソニック',f['value'])
                self.assertIn('他店購入車',f['value'])
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in v['photo_old_brand_ids']:
            self.assertTrue(any('美肌' in f['value'] for f in m[i,'certificate_photo']['fields']['equipment']))
            self.assertIn('delivery',m[i,'certificate_photo']['unknown_fields'])
        self.assertTrue(any('夏季・冬季' in f['value'] for f in m['kohnan:804','plant_repotting']['fields']['prohibited']))
    def test_specialty_desk_exact_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['specialty_desk_review']
        self.assertEqual(len(v['meister_ids']),14)
        self.assertEqual(len(v['workroom_directory_ids']),30)
        self.assertEqual(len(v['self_workroom_ids']),18)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertTrue(any('完全予約制' in f['value'] for f in m['dcm:02_4563','pet_microbubble_shampoo']['fields']['reservation']))
        self.assertTrue(any('2027年1月' in f['value'] and '休止' in f['value'] for f in m['kohnan:331','laser_processing']['fields']['procedure']))
        for i in v['locker_stop_ids']:
            self.assertTrue(any('停止' in f['value'] and 'サービスカウンター' in f['value'] for f in m[i,'store_pickup_order']['fields']['equipment']))
        sup=json.loads((ROOT/'data/supplemental-store-facts-20261226.json').read_text())
        r=sup['municipal_programs']['dcm:01_0308']
        self.assertEqual(r['scope'],'municipal_program_specific_not_matrix')
        self.assertIn('購入前',r['fact'])
        self.assertFalse(any(x['source_id'].startswith('toyota-silvercar') for r in d['records'] for x in r['fields']))
    def test_welfare_culture_tax_recycling(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['welfare_culture_tax_recycling_review']
        self.assertEqual(len(v['welfare_registry_rows']),14)
        self.assertEqual(len(v['welfare_store_ids']),7)
        self.assertEqual(len(v['clay_ids']),6)
        self.assertEqual(len(v['tax_ids']),14)
        self.assertEqual(len(v['auto_ids']),5)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,f,token,scope=None):
            self.assertTrue(any(token in x['value'] and (scope is None or x['scope']==scope) for x in rows[i,svc]['fields'][f]),(i,svc,f,token))
        for i,code,num in v['welfare_registry_rows']:
            has(i,'welfare_support_department','provider',num,'store_specific_official_directory')
        self.assertNotIn('dcm:03_3004',v['welfare_store_ids'])
        for i in v['clay_price_conflict_ids']:
            has(i,'culture_class','fee','金額相違')
        has('dcm:03_3207','culture_class','prohibited','記載が異なる')
        for i in v['tax_ids']:
            has(i,'tax_free_service','fee','当店固有','national_policy_not_store_confirmed')
            has(i,'tax_free_service','delivery','海外発送対応は未確認','national_policy_not_store_confirmed')
            self.assertIn('service_hours',rows[i,'tax_free_service']['unknown_fields'])
        has('dcm:01_0251','paper_recycling','provider','大東紙業')
        self.assertIn('provider',rows['dcm:01_0308','paper_recycling']['unknown_fields'])
        for i in v['eco_scope_ids']:
            has(i,'paper_recycling','prohibited','カーボン紙')
            has(i,'used_clothing_recycling_free','prohibited','濡れたもの')
        self.assertIn('provider',rows['dcm:02_4453','auto_in_car_pit']['unknown_fields'])
    def test_diy_provider_branch_and_pet_selfwash(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['diy_pet_provider_review']
        self.assertEqual(len(v['rental_route_ids']),99)
        self.assertEqual(len(v['labo_directory_ids']),59)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,f,token):
            self.assertTrue(any(token in x['value'] for x in rows[i,svc]['fields'][f]),(i,svc,f))
        has('kohnan:229','pet_self_wash','reservation','電話予約不可')
        has('kohnan:229','pet_self_wash','prohibited','刃物持込不可')
        has('kohnan:222','pet_self_wash','fee_scope','660円')
        has('kohnan:235','pet_hotel','eligible_user','矛盾')
        has('dcm:03_3002','diy_class','procedure','今後の開催予定なし')
        has('dcm:03_3004','diy_class','service_hours','2027/01/09')
        has('dcm:03_3206','diy_class','fee','500円')
        for i in v['rental_route_ids']:has(i,'tool_rental','carry_in','互換性')
        for i in v['labo_directory_ids']:has(i,'self_workshop','provider','店舗ID一致')
    def test_pet_license_and_service_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['pet_license_provider_review']
        self.assertEqual(len(v['legal_registration_store_ids']),80)
        self.assertEqual(v['registration_rows'],85)
        self.assertEqual(len(v['short_care_route']),65)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        records=[r for r in d['records'] if r['status']=='pet_license_provider_20261226']
        for r in records:
            self.assertIn((r['store_id'],r['service_id']),rows)
            if r['source_id']=='licpet:pet_licence':
                self.assertNotIn(r['store_id'],v['excluded_ids'])
                for f in r['fields']:
                    self.assertEqual(f['field'],'provider')
                    self.assertTrue(1<=f['source_page']<=12)
                    self.assertIn('当日受付・空きは店舗に確認',f['value'])
                    self.assertIn('保管登録事業者',f['value'])
        for i in v['short_care_route']:
            self.assertIn((i,'pet_hotel'),rows)
            self.assertTrue(any('宿泊条件と短時間条件の同一適用は未確認' in f['value'] for f in rows[i,'pet_temporary_care']['fields']['combination']))
        self.assertTrue(any('中断' in f['value'] for f in rows['kohnan:205','pet_hotel']['fields']['reservation']))
        self.assertTrue(any('フォーム' in f['value'] for f in rows['dcm:03_3005','pet_hotel']['fields']['reservation']))
    def test_cycle_safety_registry_and_delivery_reverse_links(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['cycle_delivery_review']
        for k,n in [('ts_exact',29),('ts_address_conflicts',2),('truck_stores',42),('cycle_department',22),('k_delivery_inquiry',103),('k_cut_delivery_reverse_links',97),('k_bike_pickup',90),('k_bike_purchased_plan_combination',62)]:
            self.assertEqual(len(v[k]),n)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,k,token,scope=None):
            self.assertTrue(any(token in x['value'] and (scope is None or x['scope']==scope) for x in rows[i,svc]['fields'][k]),(i,svc,k,token))
        for i in v['ts_exact']:
            has(i,'bike_repair','provider','赤色TSマーク','store_specific_official_directory')
            has(i,'bike_repair','carry_in','購入店以外','provider_policy_for_verified_store')
            has(i,'bike_repair','fee_scope','交換部品代','provider_policy_for_verified_store')
            has(i,'bike_repair','prohibited','点検整備なし','provider_policy_for_verified_store')
        for i in v['ts_address_conflicts']:
            self.assertFalse(any(x.get('source_id','').startswith('cdel:ts_detail_') for x in rows[i,'bike_repair']['fields'].get('provider',[])))
        for i in v['truck_stores']:
            has(i,'truck_rental','bring_items','運転免許証','chain_policy_for_listed_service')
        for i in v['k_delivery_inquiry']:
            has(i,'product_delivery','procedure','問い合わせる','chain_policy_for_listed_service')
        for i in v['k_cut_delivery_reverse_links']:
            self.assertIn((i,'wood_cut'),rows)
            has(i,'product_delivery','combination','カットした木材','chain_policy_for_listed_service')
        for i in set(v['k_delivery_inquiry'])-set(v['k_cut_delivery_reverse_links']):
            self.assertFalse(any(x.get('source_id')=='cdel:k_wood_link' for x in rows[i,'product_delivery']['fields'].get('combination',[])))
        for i in v['k_bike_purchased_plan_combination']:
            has(i,'bike_repair','combination','ライト版出張修理なし','chain_policy_for_listed_service')
            self.assertIn('carry_in',rows[i,'bike_repair']['unknown_fields'])
        self.assertIn('2027/1/4休止',self.rules['k_pickup']['summary'])
        self.assertIn('通常の店舗受取・店舗購入配送を一律停止する意味ではない',self.rules['k_pickup']['summary'])
    def test_nameplate_maker_retailer_and_installation_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['nameplate_maker_review']
        self.assertEqual(len(v['linked_stores']),42)
        self.assertEqual(len(v['matched_dealers']),34)
        self.assertEqual(len(v['installation_candidates']),42)
        self.assertEqual(len(v['address_conflicts']),3)
        self.assertEqual(len(v['unmatched_stores']),5)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,k,token,scope=None):
            self.assertTrue(any(token in x['value'] and (scope is None or x['scope']==scope) for x in rows[i,svc]['fields'][k]),(i,svc,k,token))
        for i in v['linked_stores']:
            has(i,'nameplate_making','bring_items','4週間','chain_policy_for_listed_service')
            has(i,'nameplate_making','combination','工事は別途相談','chain_policy_for_listed_service')
            if i not in [*v['matched_dealers'],'dcm:03_3207','dcm:01_0305']:
                self.assertIn('same_day',rows[i,'nameplate_making']['unknown_fields'])
        for i in v['matched_dealers']:
            has(i,'nameplate_making','provider','公式取扱店舗一覧','store_specific_official_directory')
            has(i,'nameplate_making','fee','1,100円','provider_policy_for_verified_store')
            has(i,'nameplate_making','fee_scope','別売','provider_policy_for_verified_store')
        has('dcm:02_4507','nameplate_making','provider','リフォーム岡山店名','store_specific_official_directory')
        for i in [*v['address_conflicts'],*v['unmatched_stores']]:
            self.assertFalse(any(x.get('source_id','').startswith('nameplate:dealer_') for x in rows[i,'nameplate_making']['fields']['provider']))
            if i=='dcm:01_0305':
                has(i,'nameplate_making','fee','杢座/杢左','provider_policy_for_verified_store')
            else:
                self.assertFalse(any(x.get('source_id')=='nameplate:mhs_faq' for x in rows[i,'nameplate_making']['fields'].get('fee',[])))
        for i in v['installation_candidates']:
            has(i,'living_support','combination','15,000円','chain_policy_for_listed_service')
            has(i,'living_support','eligible_user','管理会社承認','chain_policy_for_listed_service')
    def test_nameplate_lead_time_and_resolved_address(self):
        v=self.p['nameplate_lead_time']
        self.assertEqual(len(v['dcm_dealers']),35)
        self.assertEqual(len(v['kohnan_directory_candidates']),88)
        self.assertEqual(len(v['new_keys']),74)
        self.assertEqual(v['address_resolution']['source_page'],6)
        self.assertEqual(v['address_resolution']['new'],'壱丁目北29番地16')
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i,b in v['dcm_dealers'].items():
            r=rows[i,'nameplate_making']
            self.assertNotIn('same_day',r['unknown_fields'])
            self.assertNotIn('delivery',r['unknown_fields'])
            self.assertTrue(any(x['scope']=='provider_policy_for_verified_store' and '受取は未確認' in x['value'] for x in r['fields']['same_day']))
        for i in v['kohnan_directory_candidates']:
            self.assertNotIn((i,'nameplate_making'),rows)
        self.assertNotIn('dcm:02_4562',v['dcm_dealers'])
        self.assertNotIn('dcm:01_0305',v['dcm_dealers'])
    def test_reform_showrooms_and_dated_diy_events(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['reform_diy_events_review']
        for k,n in [('reform_stores',21),('showroom_stores',19),('office_stores',8),('january_diy_stores',18)]:
            self.assertEqual(len(v[k]),n)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,k,token,scope=None):
            self.assertTrue(any(token in x['value'] and (scope is None or x['scope']==scope) for x in rows[i,svc]['fields'][k]),(i,svc,k,token))
        for i in v['reform_stores']:
            has(i,'remodeling','carry_in','他社購入品','chain_policy_for_listed_service')
            has(i,'remodeling','same_day','工事自体の当日施工は未確認','chain_policy_for_listed_service')
            has(i,'remodeling','service_hours','0120-001-126','chain_policy_for_listed_service')
        has('kohnan:219','remodeling','service_hours','10:00〜20:00','store_specific_official_directory')
        has('kohnan:219','remodeling','service_hours','9:00〜19:00','store_specific_official_directory')
        has('kohnan:803','remodeling','service_hours','9:00〜21:00','store_specific_official_directory')
        has('kohnan:153','remodeling','provider','地理的な不整合','store_specific_official_directory')
        self.assertFalse(any(x['scope']=='store_specific_official_directory' for x in rows['kohnan:180','remodeling']['fields']['service_hours']))
        has('dcm:01_0208','diy_class','fee','1,100円','store_specific')
        has('dcm:03_3011','diy_class','fee','発寒追分通店限定メニュー','store_specific')
        has('dcm:13_0304','diy_class','fee','300円','store_specific')
        has('dcm:03_3012','diy_class','carry_in','350×270mm','store_specific')
        has('dcm:02_4507','diy_class','procedure','会場へ','store_specific')
        self.assertTrue(any(x.get('source_id')=='portwork:d_diyabout' and '持込材料・道具は不可' in x['value'] for x in rows['dcm:02_4507','diy_class']['fields']['carry_in']))
        for i in v['january_diy_stores']:
            has(i,'diy_class','service_hours','2027年1月','store_specific')
            has(i,'diy_class','service_hours','通常営業時間ではない','store_specific')
            has(i,'diy_class','same_day','空き・予約成立は未確認','store_specific')
        self.assertFalse(any(x.get('source_id','').startswith('rdiy:') for x in rows['dcm:03_3002','diy_class']['fields'].get('fee',[])))
    def test_reform_reception_is_shared_not_local(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['reform_reception_review']
        self.assertEqual(len(v['living_support']),42)
        self.assertEqual(len(v['remodeling']),34)
        self.assertEqual(len(v['security_hours']),2)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for svc,group in [('living_support','living_support'),('remodeling','remodeling')]:
            for i in v[group]:
                self.assertTrue(any('0120-178-053' in x['value'] and '1月1日・2日' in x['value'] and '個店窓口' in x['value'] and x['scope']=='chain_policy_for_listed_service' for x in rows[i,svc]['fields']['service_hours']))
                if svc=='remodeling':
                    if i not in self.p['appliance_reform_routes']['reform_store_routes']:self.assertIn('same_day',rows[i,svc]['unknown_fields'])
                    else:self.assertTrue(any('回答まで数日' in f['value'] for f in rows[i,svc]['fields']['same_day']))
                else:
                    self.assertTrue(any('2～3日' in f['value'] and '工事完了日ではなく' in f['value'] for f in rows[i,svc]['fields']['same_day']))
        for i in v['living_support']:
            row=rows[i,'living_support']
            self.assertTrue(any('受付番号' in x['value'] and '必須物とは断定しない' in x['value'] for x in row['fields']['bring_items']))
            self.assertTrue(any('2,000円' in x['value'] and '3,000円〜表示とは異なる' in x['value'] for x in row['fields']['fee']))
            self.assertTrue(any('浴室工種に限る受付例' in f['value'] and f['scope']=='chain_policy_for_listed_service' for f in row['fields']['reservation']))
        for i in v['security_hours']:
            self.assertTrue(any(x['scope']=='direct_store_listing_condition' and '最終受付' in x['value'] for x in rows[i,'key_making']['fields']['service_hours']))
        self.assertFalse(any(x.get('source_id','').startswith('reformreception:') for row in rows.values() if row['chain']=='kohnan' for xs in row['fields'].values() for x in xs))
    def test_store_notes_and_exact_photo_flower_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        v=d['store_note_photo_review']
        self.assertEqual(len(v['flower_stores']),11)
        self.assertEqual(len(v['ink_stores']),41)
        self.assertEqual(len(v['photo_me_exact']),7)
        self.assertEqual(len(v['photo_me_address_conflict']),2)
        self.assertEqual(len(v['dnp_stores']),3)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,k,token,scope=None):
            self.assertTrue(any(token in x['value'] and (scope is None or x['scope']==scope) for x in rows[i,svc]['fields'][k]),(i,svc,k,token))
        has('kohnan:100','truck_rental','service_hours','19:00まで','direct_store_listing_condition')
        has('kohnan:100','truck_rental','procedure','隣接PRO店','direct_store_listing_condition')
        has('kohnan:803','truck_rental','equipment','1.55t','direct_store_listing_condition')
        has('kohnan:234','hemming','same_day','約1週間','direct_store_listing_condition')
        has('dcm:02_4453','plant_wrapping','fee','有料','provider_policy_for_verified_store')
        self.assertIn('fee',rows['dcm:03_3101','plant_wrapping']['unknown_fields'])
        has('dcm:03_3101','ink_cartridge_recycling','fee_scope','無料','direct_store_listing_condition')
        has('dcm:03_3101','certificate_photo','equipment','マイナンバー','store_specific_official_directory')
        has('dcm:03_3101','certificate_photo','delivery','PC','provider_policy_for_verified_store')
        self.assertIn('delivery',rows['dcm:03_3009','certificate_photo']['unknown_fields'])
        has('dcm:03_3207','certificate_photo','provider','住所表記','provider_policy_for_verified_store')
        has('dcm:01_0308','certificate_photo','equipment','Withスマホ','store_specific_official_directory')
        has('dcm:01_0305','certificate_photo','quantities','最大4ショット','provider_policy_for_verified_store')
        self.assertTrue(any(f['scope']=='provider_policy_for_verified_store' and '当該機の料金は未公表' in f['value'] for f in rows['dcm:01_0305','certificate_photo']['fields']['fee']))
    def test_cycle_pet_conditions_provider_scoping(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        info=d['cycle_pet_review']
        self.assertEqual(len(info['hello_stores']),14)
        self.assertEqual(len(info['hello_official_ports']),13)
        self.assertEqual(len(info['hello_port_price_examples']),8)
        self.assertEqual(len(info['noll_stores']),7)
        self.assertEqual(info['hello_port_address_conflict'],['kohnan:345'])
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,k,token,scope=None):
            self.assertTrue(any(token in x['value'] and (scope is None or x['scope']==scope) for x in rows[i,svc]['fields'][k]),(i,svc,k,token))
        has('kohnan:151','bike_share','fee','最初30分160円','store_specific_official_directory')
        has('kohnan:227','bike_share','fee','2027年1月5日に改定予定','provider_policy_for_verified_store')
        has('kohnan:101','bike_share','fee','99円/10分','provider_policy_for_verified_store')
        has('kohnan:144','bike_share','equipment','最大駐輪5台','store_specific_official_directory')
        self.assertFalse(any(x.get('source_id','').startswith('cycpet:') for x in rows['kohnan:831','bike_share']['fields'].get('fee',[])))
        self.assertFalse(any(x.get('source_id')=='cycpet:hc_345' for x in rows['kohnan:345','bike_share']['fields'].get('fee',[])))
        has('dcm:03_3207','pet_hotel','provider','旧住所表示','provider_policy_for_verified_store')
        has('dcm:03_3108','pet_hotel','bring_items','ワクチン証明','provider_policy_for_verified_store')
        has('dcm:03_3003','pet_grooming','service_hours','個別施術','direct_store_listing_condition')
        self.assertFalse(any(x.get('source_id')=='direct:dcm:01_0308' for x in rows['dcm:01_0308','pet_grooming']['fields'].get('service_hours',[])))
    def test_easy_conditions_precise_daycare_and_provider(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        info=d['easy_conditions_review']
        self.assertEqual(len(info['daycare_pdf_rows']),16)
        self.assertEqual(len({x[0] for x in info['kowa_directory_matches']}),24)
        self.assertEqual(len(info['kowa_directory_matches']),46)
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,k,token,scope=None):
            self.assertTrue(any(token in x['value'] and (scope is None or x['scope']==scope) for x in rows[i,svc]['fields'][k]),(i,svc,k,token))
        has('kohnan:310','pet_temporary_care','fee','L25kgまで880円')
        has('kohnan:344','pet_temporary_care','eligible_user','L25kgまでの区分は取扱なし')
        has('kohnan:353','pet_temporary_care','fee_scope','宿泊料金ではない')
        has('kohnan:227','pet_temporary_care','combination','食事・散歩サービスなし')
        has('dcm:03_3006','pet_hotel','fee','猫3,850円','store_specific_official_directory')
        has('dcm:03_3006','pet_grooming','service_hours','10:00〜18:00','store_specific_official_directory')
        self.assertNotIn(('dcm:03_3006','pet_temporary_care'),rows)
        has('dcm:13_0304','pet_hotel','reservation','完全予約制','provider_policy_for_verified_store')
        has('dcm:01_0208','pet_hotel','reservation','問い合わせフォームでは不可','provider_policy_for_verified_store')
        has('dcm:03_3206','staff_wood_processing_workshop','service_hours','9:30～18:00','direct_store_listing_condition')
        self.assertFalse(any(x.get('source_id','').startswith('easycond:') for x in rows['kohnan:327','pet_hotel']['fields'].get('eligible_user',[])))
    def test_fast_gap_evidence_precise_scope(self):
        from tools.extend_fast_gap_evidence import grooming_notes
        rows={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        self.assertEqual(len(d['fast_gap_review']['grooming_pages']),54)
        self.assertEqual(len(d['fast_gap_review']['hourly_care_pages']),14)
        self.assertEqual(d['fast_gap_review']['verified_portal_counts'],{'pet_hotel':85,'pet_grooming':82})
        self.assertEqual(grooming_notes('トリミング料金一覧 ホテル料金一覧 7歳以上は、トリマーと要相談'),{})
        self.assertEqual(grooming_notes('トリミング料金一覧 7歳以上は、トリマーと要相談')['eligible_user'],'7歳以上はトリマーに相談。')
        for field,token in [('fee','550円'),('quantities','最大3時間'),('bring_items','タオル')]:
            self.assertTrue(any(token in x['value'] and x['scope']=='store_specific_official_directory' for x in rows['kohnan:36','pet_self_wash']['fields'][field]))
        self.assertTrue(any('DXルーム' in x['value'] and '880円' in x['value'] for x in rows['kohnan:371','pet_temporary_care']['fields']['fee']))
        self.assertTrue(any('会員登録' in x['value'] and x['scope']=='provider_policy_for_verified_store' for x in rows['kohnan:101','pet_grooming']['fields']['eligible_user']))
        self.assertNotIn(('kohnan:327','pet_grooming'),rows)
        self.assertTrue(any('加入者' in x['value'] and x['scope']=='purpose_limited_chain_policy' for x in rows['dcm:01_0208','bike_repair']['fields']['fee']))
        self.assertFalse(any(x.get('scope')=='purpose_limited_chain_policy' for x in rows['dcm:01_0281','bike_repair']['fields'].get('fee',[])))
    def test_followup_provider_scope(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        self.assertEqual(len(d['provider_followup_20261226']['matched_ken_stores']),36)
        self.assertEqual(len(d['provider_followup_20261226']['kowa_stores']),9)
        self.assertTrue(any(r['store_id']=='dcm:02_4563' and any(p['yen']==4400 and p['unit']=='1泊2日' for p in r['price_examples']) for r in d['records']))
        for q in ('hotel_8_nights','hotel_staff_24h'):
            self.assertEqual(next(r for r in self.p['condition_questions'][q]['results'] if r['store_id']=='dcm:02_4563')['status'],'condition_excluded')
        records=[r for r in d['records'] if r.get('status')=='provider_followup_20261226']
        self.assertFalse(any(r['store_id']=='kohnan:327' and r['service_id']=='pet_grooming' for r in records))
        self.assertTrue(all(not (r['store_id']=='kohnan:234' and 'bell-maju' in r['source_id']) for r in records))
    def test_mixed_pdf_conditions_service_scoped(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        self.assertEqual(d['refinement']['removed_unscoped_fields'],54)
        self.assertEqual(d['refinement']['mixed_service_store_count'],7)
        mixed={'kohnan:'+str(i) for i in (205,207,222,235,248,253,803)}
        for r in d['records']:
            if r['store_id'] in mixed and r['service_id']=='pet_hotel':
                for f in r['fields']:
                    self.assertFalse(f['scope']=='store_specific_provider_pdf' and f.get('source_page')==1)
                    self.assertNotIn('被毛状態・仕上げ',f['value'])
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        hotel=m['kohnan:239','pet_hotel']
        self.assertTrue(any('平日10:00〜19:30' in f['value'] for f in hotel['fields']['service_hours']))
        self.assertTrue(any('前日まで' in f['value'] for f in hotel['fields']['reservation']))
        self.assertTrue(any('お盆・年末年始' in f['value'] for f in hotel['fields']['prohibited']))
        self.assertTrue(any('別予約' in f['value'] for f in m['kohnan:235','pet_hotel']['fields']['combination']))
        self.assertTrue(any('矛盾' in f['value'] for f in m['kohnan:235','pet_hotel']['fields']['eligible_user']))
        self.assertTrue(any('原則1〜10歳' in f['value'] for f in m['kohnan:253','pet_hotel']['fields']['eligible_user']))
        self.assertNotIn(('kohnan:327','pet_grooming'),m)
    def test_condition_questions_full_scope(self):
        qs=self.p['condition_questions']
        self.assertEqual(set(qs),set(QUESTION_DEFS))
        for q,v in qs.items():
            self.assertEqual({r['store_id'] for r in v['results']},set(self.base))
            self.assertEqual(v['counts'],Counter(r['status'] for r in v['results']))
            for r in v['results']:
                self.assertIn(r['status'],QUESTION_STATUS)
                self.assertEqual(r['status']=='unknown',not r['evidence'])
                for e in r['evidence']:
                    self.assertEqual((e['store_id'],e['service_id'],e['question_id']),(r['store_id'],'pet_hotel',q))
        state=lambda q,i:next(r['status'] for r in qs[q]['results'] if r['store_id']==i)
        self.assertEqual(state('hotel_age_10','kohnan:239'),'conditional_restriction')
        self.assertEqual(state('hotel_age_10','kohnan:253'),'condition_excluded')
        self.assertEqual(state('hotel_cat','kohnan:207'),'condition_excluded')
        self.assertEqual(state('hotel_cat','kohnan:205'),'listing_candidate')
        self.assertEqual(state('hotel_large_dog','kohnan:235'),'condition_excluded')
        self.assertEqual(state('hotel_new_online','kohnan:341'),'condition_excluded')
        self.assertEqual(state('hotel_medication','kohnan:803'),'condition_excluded')
        self.assertEqual(state('hotel_staff_24h','kohnan:63'),'unknown')
    def test_directory_and_repotting(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        c=d['cycle_operator_check']
        self.assertEqual(c['listed_stores'],18)
        self.assertEqual(len(c['matched']),17)
        self.assertEqual(c['unresolved'],['kohnan:831'])
        self.assertEqual(c['matched']['kohnan:335'],['HELLO CYCLING'])
        self.assertEqual(c['matched']['kohnan:337'],['HELLO CYCLING'])
        self.assertEqual(set(c['matched']['kohnan:227']),{'HELLO CYCLING','ドコモ・バイクシェア'})
        self.assertEqual(self.get('repot-purchased','kohnan:804'),'conditional_candidate')
        self.assertEqual(self.get('repot-own','kohnan:804'),'condition_excluded')
        self.assertEqual(self.get('repot-own','kohnan:63'),'unknown')
    def test_nonpet_followup_and_price_comparison(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        self.assertEqual(len(d['tire_price_examples']),5)
        by={r['store_id']:r for r in d['tire_price_examples']}
        self.assertEqual(by['dcm:02_4028']['yen'],12760)
        self.assertEqual(by['dcm:03_3006']['yen'],11880)
        self.assertEqual(self.p['scenarios']['tire-carry15']['price_comparison']['difference_yen'],880)
        self.assertEqual(self.get('tire-general','dcm:02_4453'),'conditional_candidate')
        self.assertEqual(self.get('tire-carry15','dcm:02_4453'),'unknown')
        for i in by:
            self.assertEqual(self.get('tire-carry15',i),'conditional_candidate')
            self.assertEqual(self.get('tire-used',i),'condition_excluded')
        self.assertEqual(len(d['welfare_scope_check']['matched']),7)
        self.assertEqual(self.get('welfare-rental','dcm:03_0205'),'conditional_candidate')
        self.assertEqual(self.get('welfare-rental','dcm:03_3004'),'unknown')
        self.assertEqual(self.get('diy-lesson','dcm:03_0137'),'conditional_candidate')
        self.assertTrue(any(r['store_id']=='kohnan:504' and 'くらし館サービスカウンター' in str(r['fields']) for r in d['records']))
        self.assertFalse({i for i,v in self.p['store_profiles'].items() if not v['additional_detail_service_ids']})
        for i,s in self.base.items():
            if 'CAMP DEPOT' in s['official_name']:
                self.assertEqual(self.p['store_profiles'][i]['additional_detail_service_ids'],['store_pickup_order'])
    def test_linked_conditions_and_profiles(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        pairs={(r['store_id'],r['service_id']) for r in d['records']}
        ids=Page((ROOT/'facility-store-specific-conditions.html').read_text()).ids
        self.assertTrue({detail_anchor(i,k) for i,k in pairs}<=ids)
        for r in self.p['results']:
            for route in r['routes']:
                for k in route.get('store_condition_service_ids',[]):
                    self.assertIn((r['store_id'],k),pairs)
                    self.assertIn(k,route['matched'])
        self.assertEqual(set(self.p['store_profiles']),set(self.base))
        self.assertEqual(sum(bool(v['additional_detail_service_ids']) for v in self.p['store_profiles'].values()),157)
        self.assertEqual(sum(v['selected_chain_service_composition_count']==1 for v in self.p['store_profiles'].values()),95)
        for i,v in self.p['store_profiles'].items():
            for k in v['selected_prefecture_only_service_ids']:
                self.assertIn(k,self.base[i]['listings'])
                self.assertTrue(v['same_prefecture_comparison_count'])
                self.assertFalse(any(k in z['listings'] and z['listings'][k]['entity_type']=='service' for j,z in self.base.items() if j!=i and z['prefecture_code']==self.base[i]['prefecture_code']))
    def test_html_and_csv_reproducibility(self):
        generated=render(self.p)
        for k,v in generated.items():self.assertEqual(purpose_bytes(ROOT) if k==PURPOSE_JSON else (ROOT/k).read_bytes(),v.encode(),k)
        for filename in ('facility-purpose-analysis.html','facility-purpose-store-matrix.html','facility-store-specific-conditions.html'):
            page=Page((ROOT/filename).read_text());self.assertIn('noindex,follow',page.robots)
        self.assertTrue(set(self.p['scenarios'])<=Page((ROOT/'facility-purpose-analysis.html').read_text()).ids)
        self.assertTrue(set(self.base)<=Page((ROOT/'facility-purpose-store-matrix.html').read_text()).ids)
        with (ROOT/'data/purpose-store-matrix.csv').open(newline='') as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),8792);self.assertEqual({r['data_version'] for r in rows},{self.p['data_version']})
        for r in rows:self.assertEqual(r['status'],self.rows[(r['scenario_id'],r['store_id'])]['status'])
    def test_gap_faq_scope(self):
        r=self.rows['own-wood','dcm:03_3004'];self.assertEqual(r['status'],'condition_excluded')
        self.assertTrue(any('gap_d_wood_faq' in a['rule_ids'] for a in r['routes']))
        matrix={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertTrue(any('事前予約なし' in r['value'] for r in matrix['dcm:03_3004','truck_rental']['fields']['reservation']))
        self.assertFalse(any('gap_d_wood_faq'==x for x in matrix['dcm:03_3004','tool_rental']['rule_ids']))
        for q in self.p['condition_questions'].values():
            for row in q['results']:
                for e in row['evidence']:
                    if e.get('gap_pdf_review'):
                        self.assertEqual(e['source_page'],2)
                        self.assertNotEqual(e['store_id'],'kohnan:78')
        self.assertEqual(next(r for r in self.p['condition_questions']['hotel_large_dog']['results'] if r['store_id']=='kohnan:63')['status'],'condition_excluded')
    def test_vehicle_branch_card_scope(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,field,token):
            self.assertTrue(any(token in f['value'] for f in m[i,svc]['fields'][field]),(i,svc,field,token))
        has('kohnan:227','truck_rental','equipment','軽トラック貸出 (90分)')
        self.assertFalse(any('1.5t' in f['value'] for f in m['kohnan:227','truck_rental']['fields']['equipment']))
        has('kohnan:153','truck_rental','equipment','1.5tトラック貸出 (90分)')
        has('kohnan:100','truck_rental','provider','隣接PRO店依頼時のみ')
        has('kohnan:803','truck_rental','equipment','1.55t')
        has('kohnan:153','steel_cut','provider','実際の加工担当者・委託先・使用機材は未確認')
        self.assertIn('equipment',m['kohnan:153','steel_cut']['unknown_fields'])
        has('kohnan:227','pet_self_wash','provider','プチマリア')
        has('kohnan:227','pet_self_wash','service_hours','日祝の9時台')
        self.assertIn('reservation',m['kohnan:227','pet_self_wash']['unknown_fields'])
        self.assertIn('same_day',m['kohnan:227','pet_self_wash']['unknown_fields'])
        self.assertEqual(sum('provider' in r['fields'] for r in m.values() if r['chain']=='kohnan' and r['service_id']=='truck_rental'),104)
    def test_port_workshop_and_recycling_scope(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        def has(i,svc,field,token):
            self.assertTrue(any(token in f['value'] for f in m[i,svc]['fields'][field]),(i,svc,field,token))
        has('kohnan:101','bike_share','equipment','4770')
        has('kohnan:153','bike_share','quantities','25台')
        has('kohnan:345','bike_share','equipment','6-6-27と異なる')
        self.assertIn('equipment',m['kohnan:831','bike_share']['unknown_fields'])
        has('kohnan:382','wood_cut','eligible_user','職人・一般客双方')
        has('kohnan:227','wood_cut','eligible_user','DIY初心者から経験者')
        has('dcm:01_0208','self_workshop','same_day','買ってその場でDIY')
        self.assertTrue(all(x.get('source_id')=='dfw2:taihei_pdf' for x in m['dcm:03_0137','self_workshop']['fields']['same_day']))
        self.assertIn('quantities',m['dcm:03_0137','self_workshop']['unknown_fields'])
        has('dcm:03_3002','diy_class','carry_in','持込材料・道具は不可')
        has('dcm:01_0251','paper_recycling','reservation','予約制ではない')
        has('kohnan:805','pet_hotel','service_hours','10:00〜20:00')
        self.assertIn('same_day',m['kohnan:805','pet_temporary_care']['unknown_fields'])
        self.assertIn('reservation',m['kohnan:805','pet_temporary_care']['unknown_fields'])
    def test_conditional_pickup_wood_and_closure(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        cross=self.p['pickup_wood_cross_service'];self.assertEqual(len(cross['store_ids']),97)
        self.assertIn('同一商品の店頭在庫を保証しません',cross['conditional_text'])
        self.assertIn('通販自宅配送の加工注文は不可',cross['conditional_text'])
        self.assertEqual(pickup_to_wood_cut_outcome('ordinary_counter',True,None),'conditional_candidate')
        self.assertEqual(pickup_to_wood_cut_outcome('ordinary_counter',True,True),'conditional_candidate')
        self.assertEqual(pickup_to_wood_cut_outcome('ordinary_counter',True,False),'condition_excluded')
        self.assertEqual(pickup_to_wood_cut_outcome('ordinary_counter',False,True),'unknown')
        self.assertEqual(pickup_to_wood_cut_outcome('home_delivery',True,True),'condition_excluded')
        for method in ('locker','manufacturer_direct','camp_only'):
            self.assertEqual(pickup_to_wood_cut_outcome(method,True,True),'unknown')
        for i in cross['store_ids']:
            r=next(x for x in self.rows['online-pickup',i]['routes'] if x.get('pickup_to_wood_cut'))
            self.assertIsNone(r['pickup_to_wood_cut']['identical_local_stock'])
            self.assertTrue(r['pickup_to_wood_cut']['stock_required'])
            self.assertIn('wood_cut',self.base[i]['listings'])
        for i in ('kohnan:183','kohnan:264','kohnan:331','kohnan:335','kohnan:355','kohnan:356','kohnan:371','kohnan:382','kohnan:644'):
            self.assertTrue(any('同一品' in f['value'] and f.get('source_id')=='pwcu:k_wood' for f in m[i,'store_pickup_order']['fields']['combination']))
        self.assertTrue(any('本館サービスカウンター' in f['value'] for f in m['kohnan:100','store_pickup_order']['fields']['equipment']))
        self.assertTrue(any('店外ロッカーまたはサービスカウンター' in f['value'] for f in m['kohnan:804','store_pickup_order']['fields']['equipment']))
        for q in ('online-pickup','manufacturer-pickup'):
            r=self.rows[q,'kohnan:573']
            opts=next(t['closure_support_options'] for t in r['routes'] if 'closure_support_options' in t)
            self.assertEqual(opts['support_store_id'],'kohnan:378')
            self.assertTrue(opts['new_order_candidates'][0]['outside_fixed_matrix'])
            self.assertNotIn('kohnan:238',self.p['stores'])
            self.assertIn('既存注文の移管',opts['notice'])
        for date_value in ('2027-01-24','2027-01-25'):
            future=build(date_value);rs={(r['scenario_id'],r['store_id']):r for r in future['results']}
            for q in ('online-pickup','manufacturer-pickup'):
                r=rs[q,'kohnan:573']
                self.assertFalse(any(t['status'] in POS or t['status']=='brand_policy_only' for t in r['routes']))
                self.assertFalse(any(c['store_id']=='kohnan:573' for z in future['results'] if z['scenario_id']==q for c in z['same_prefecture_candidates']))
                if date_value=='2027-01-25':self.assertEqual(r['status'],'condition_excluded')
            if date_value=='2027-01-25':
                cell=next(z for z in future['condition_matrix'] if z['store_id']=='kohnan:573' and z['service_id']=='store_pickup_order')
                self.assertEqual(cell['capability_evidence'],'confirmed_closed')
        self.assertIn('pickup-wood-cut',Page(render(self.p)['facility-purpose-analysis.html']).ids)
    def test_culture_public_plan_scope(self):
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in ('dcm:03_3206','dcm:03_3207','dcm:03_3006','dcm:03_3011','dcm:03_3012','dcm:03_3108'):
            self.assertTrue(any('当日の新規受付はできない' in f['value'] and '直接来店での当日枠は未確認' in f['value'] for f in m[i,'culture_class']['fields']['same_day']))
        self.assertTrue(any('エプロン' in f['value'] for f in m['dcm:03_3206','culture_class']['fields']['bring_items']))
        self.assertIn('carry_in',m['dcm:03_3206','culture_class']['unknown_fields'])
    def test_pickup_takeback_and_dated_workshop_routes(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())['pickup_takeback_diy_review']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(d['routes']),97)
        for i in d['routes']:
            f=m[i,'store_pickup_order']['fields']['carry_in']
            self.assertTrue(any(x.get('source_id')=='ptd:k_eshop_order' and '領収証' in x['value'] and '配送車による回収' in x['value'] and '保証しない' in x['value'] and x['scope']=='chain_policy_for_listed_service' for x in f))
        for i in ('kohnan:804','kohnan:573'):
            self.assertIn('carry_in',m[i,'store_pickup_order']['unknown_fields'])
        for i in ('kohnan:361','kohnan:504','kohnan:519','kohnan:644'):
            self.assertNotIn('carry_in',m[i,'store_pickup_order']['unknown_fields'])
        for r in m.values():
            if r['service_id']=='product_delivery':
                self.assertFalse(any(x.get('source_id')=='ptd:k_eshop_order' for x in r['fields'].get('carry_in',[])))
        for name in ('fee','fee_scope','equipment','quantities'):
            self.assertTrue(all(x['scope']=='dated_store_official_reference' and '現在の開催予定' in x['value'] for x in m['dcm:03_3002','diy_class']['fields'][name]))
        self.assertIn('service_hours',m['dcm:03_3002','diy_class']['unknown_fields'])
        self.assertTrue(any('2027/1/24' in x['value'] for x in m['dcm:03_3103','diy_class']['fields']['combination']))
        self.assertTrue(any('ショールーム' in x['value'] and '型番・在庫' in x['value'] for x in m['kohnan:180','remodeling']['fields']['equipment']))
        self.assertTrue(any('トウユクル' in x['value'] for x in m['kohnan:348','product_delivery']['fields']['combination']))
    def test_tool_handoff_tax_archive(self):
        d=json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())['tool_handoff_tax_archive_review']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual([len(d['tool_store_ids'][c]) for c in ('kohnan','dcm')],[99,43])
        for c,ids in d['tool_store_ids'].items():
            for i in ids:
                r=m[i,'tool_rental']
                sid,limit=('tha:k_wood','明示なし') if c=='kohnan' else ('tha:d_rental','未確認')
                self.assertTrue(any(x.get('source_id')==sid and '配送' in x['value'] and limit in x['value'] and x['scope']=='chain_policy_for_listed_service' for x in r['fields']['delivery']))
                self.assertIn('reservation',r['unknown_fields'])
                self.assertIn('same_day',r['unknown_fields'])
        self.assertEqual(set(d['historic_railway_stores']),{'kohnan:89','kohnan:52','kohnan:345','kohnan:183'})
        for i in d['historic_railway_stores']:
            for f in ('service_hours','quantities'):
                self.assertTrue(all(x['scope']=='third_party_store_reference_not_official' and '2022/2/4' in x['value'] for x in m[i,'self_workshop']['fields'][f]))
            if i!='kohnan:89': self.assertIn('same_day',m[i,'self_workshop']['unknown_fields'])
            else: self.assertTrue(any(x.get('source_id')=='ewo54:harbor_blog' and x['scope']=='third_party_store_reference_not_official' for x in m[i,'self_workshop']['fields']['same_day']))
            self.assertTrue(any(x.get('source_id')=='tha:enkachi' and '現行の同時利用' in x['value'] for x in m[i,'truck_rental']['fields']['combination']))
        self.assertTrue(all(x['scope']=='dated_store_official_reference' for x in m['kohnan:89','tax_free_service']['fields']['equipment']))
        for i in d['tax_store_ids']:
            self.assertTrue(any('日本人不可' in x['value'] and x['scope']=='national_policy_not_store_confirmed' for x in m[i,'tax_free_service']['fields']['procedure']))
            if i!='kohnan:89':
                self.assertIn('equipment',m[i,'tax_free_service']['unknown_fields'])
        self.assertTrue(any('2018年10月' in x['value'] for x in m['dcm:03_3206','wood_cut']['fields']['procedure']))
    def test_special_pickup_receipt_and_bbq_selection(self):
        v=self.p['special_pickup_receipt_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['corrected_normal_ids']),97)
        for i in v['corrected_normal_ids']:
            f=m[i,'store_pickup_order']['fields']
            self.assertFalse(any('会員ページから印刷・PDF保管可' in x['value'] for x in f['carry_in']))
            self.assertTrue(any(x.get('source_id')=='spr:payment' and 'マイページ発行不可' in x['value'] for x in f['bring_items']))
        for i in ('kohnan:504','kohnan:519'):
            self.assertTrue(any('自転車は無料引取対象外' in x['value'] for x in m[i,'store_pickup_order']['fields']['carry_in']))
        self.assertTrue(any('PRO向け対象品目' in x['value'] for x in m['kohnan:644','store_pickup_order']['fields']['carry_in']))
        self.assertEqual(m['kohnan:338','store_pickup_order']['rule_ids'],['gap_k_pickup_bike'])
        self.assertTrue(any('自転車店舗受取の別手続に限定' in x['value'] for x in m['kohnan:338','store_pickup_order']['fields']['carry_in']))
        self.assertIn('equipment',m['kohnan:338','store_pickup_order']['unknown_fields'])
        self.assertEqual(len(v['camp_stores']),7)
        products=v['camp_products'];base=products['4522831024131']['stores'];weber=products['0077924148460']['stores']
        self.assertEqual(set(base),set(v['camp_stores']))
        self.assertTrue(all(x['selectable'] and x['displayed_price_yen']==5038 for x in base.values()))
        self.assertEqual({i for i,x in weber.items() if not x['selectable']},{'kohnan:571','kohnan:574'})
        for i in base:
            r=m[i,'store_pickup_order']
            self.assertTrue(any('BBQコンロのみ' in x['value'] and '事前確認' in x['value'] for x in r['fields']['carry_in']))
            self.assertIn('equipment',r['unknown_fields'])
        self.assertNotIn('kohnan:573',base)
        self.assertIn('carry_in',m['kohnan:573','store_pickup_order']['unknown_fields'])
        self.assertIn('carry_in',m['kohnan:804','store_pickup_order']['unknown_fields'])
        self.assertIn('camp-bbq-takeback',Page(render(self.p)['facility-purpose-analysis.html']).ids)
    def test_dual_format_workshop(self):
        v=self.p['dual_format_workshop_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(set(v['matched_pro']),{'kohnan:153','kohnan:154','kohnan:171','kohnan:180','kohnan:353','kohnan:370','kohnan:383','kohnan:802','kohnan:803','kohnan:806','kohnan:807','kohnan:831'})
        self.assertEqual(set(v['unmatched_pro']),{'kohnan:100','kohnan:183','kohnan:230','kohnan:78','kohnan:85'})
        for i,x in v['matched_pro'].items():
            r=m[i,'hemming']
            self.assertTrue(any(z.get('source_id')==x['source_id'] and z['scope']=='store_specific_official_directory' and x['phone'] in z['value'] for z in r['fields']['provider']))
            for k in ('procedure','quantities','prohibited','same_day'):
                self.assertTrue(any(z.get('source_id')=='sdsk:k_hemming_pro' and z['scope']=='provider_policy_for_verified_store' for z in r['fields'][k]))
            for k in ('carry_in','reservation','equipment','service_hours','delivery'):
                self.assertIn(k,r['unknown_fields'])
        for i in v['unmatched_pro']:
            self.assertFalse(any(z.get('source_id')=='sdsk:k_hemming_pro' for z in m[i,'hemming']['fields'].get('quantities',[])))
            self.assertIn('carry_in',m[i,'hemming']['unknown_fields'])
        for i in ('dcm:03_3207','dcm:03_3206'):
            r=m[i,'staff_wood_processing_workshop']
            self.assertTrue(any(z['scope']=='dated_store_official_reference' and '現行' in z['value'] for z in r['fields']['quantities']))
            self.assertIn('carry_in',r['unknown_fields'])
            self.assertIn('same_day',r['unknown_fields'])
        self.assertEqual(len(v['new_keys']),70)
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        self.assertIn('hemming-pro-verified-pairs',page.ids)
        self.assertIn('wood-staff-dated-examples',page.ids)
    def test_farm_model_recycling(self):
        v=self.p['farm_model_recycling_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['new_keys']),14)
        self.assertEqual({x['model']: x['displayed_price_yen'] for x in v['farm_products'].values()},{'BC260T':22880,'BK2360S':21780,'BK2360SL':28380,'BK2630RS':30580})
        self.assertTrue(all(x['store_id']=='kohnan:831' and x['selectable'] for x in v['farm_products'].values()))
        for svc in ('farm_engine_repair','farm_machine_rental'):
            r=m['kohnan:831',svc]
            self.assertTrue(any('有料' in z['value'] and '個別料金' in z['value'] for z in r['fields']['fee']))
            for f in ('carry_in','eligible_user','reservation','same_day','service_hours','delivery'):
                self.assertIn(f,r['unknown_fields'])
        r=m['kohnan:831','farm_engine_repair']
        self.assertTrue(any('保証書' in z['value'] and z['source_page'] in (35,63) for z in r['fields']['bring_items']))
        self.assertTrue(any('8年' in z['value'] and '未確認' in z['value'] for z in r['fields']['quantities']))
        self.assertIn('2027/1/5休業',v['farm_support'])
        self.assertTrue(any('店舗開店時間内' in z['value'] and '24時間' in z['value'] for z in m['dcm:01_0251','paper_recycling']['fields']['service_hours']))
        self.assertIn('service_hours',m['dcm:01_0251','ink_cartridge_recycling']['unknown_fields'])
        self.assertTrue(any('シャンプーコース' in z['value'] and '薬用' in z['value'] for z in m['dcm:12_0487','pet_grooming']['fields']['combination']))
        self.assertIn('same_day',m['dcm:12_0487','pet_temporary_care']['unknown_fields'])
        self.assertFalse(any(x.get('source_id','').startswith('fmr:miwa') for r in self.p['condition_matrix'] for fs in r['fields'].values() for x in fs))
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        self.assertIn('farm-model-aftercare-repair-brushcutter',page.ids)
        self.assertIn('key-manufacturer-direct-alternative',page.ids)
    def test_welfare_product_trial_routes(self):
        v=self.p['welfare_product_trial_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['new_keys']),9)
        self.assertEqual(len(v['shoe']),6)
        self.assertEqual(len(v['voice']),7)
        self.assertEqual({i for i,x in v['sleep'].items() if x['verified_reservation']},{'dcm:03_3011','dcm:03_3012','dcm:03_3006'})
        star=m['dcm:03_0205','welfare_support_department']
        self.assertIn('reservation',star['unknown_fields'])
        self.assertIn('carry_in',star['unknown_fields'])
        self.assertEqual(v['sleep']['dcm:03_0205']['phone'],'0154-54-2115')
        self.assertFalse(any(x.get('source_id')=='wpt:active_0205' for f in star['fields'].values() for x in f))
        for i in v['voice']:
            r=m[i,'welfare_support_department']
            self.assertIn('same_day',r['unknown_fields'])
            self.assertTrue(any('1週間' in z['value'] and '区別' in z['value'] for z in r['fields']['procedure']))
        for i in v['shoe']:
            r=m[i,'welfare_support_department']
            self.assertTrue(any(z.get('source_id')=='wpt:ayumi_faq' and '補装具' in z['value'] and '未確認' in z['value'] for z in r['fields']['carry_in']))
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        self.assertIn('welfare-product-trial-routes',page.ids)
    def test_pet_window_reference_routes(self):
        v=self.p['pet_window_reference_routes']
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertEqual(len(v['new_keys']),12)
        self.assertEqual(len(v['pet_routes']),5)
        rr=m['kohnan:205','pet_hotel']
        self.assertTrue(any('忘れた場合' in z['value'] and '購入' in z['value'] for z in rr['fields']['purchase_condition']))
        self.assertTrue(any('7泊' in z['value'] and '未確認' in z['value'] for z in rr['fields']['prohibited']))
        self.assertTrue(any('EPARK' in z['value'] and z['scope']=='third_party_store_reference_not_official' for z in rr['fields']['combination']))
        self.assertTrue(any('夜間無人' in z['value'] for z in m['kohnan:248','pet_hotel']['fields']['worker']))
        self.assertIn('same_day',m['kohnan:248','pet_temporary_care']['unknown_fields'])
        self.assertIn('中型犬7歳以下',v['pet_routes']['kohnan:264']['conflict'])
        self.assertTrue(any('2016年' in z['value'] and '現行価格' in z['value'] for z in m['kohnan:305','key_making']['fields']['prohibited']))
        self.assertIn('2027年4月1日',v['window']['note'])
        self.assertIn('2027年1月31日',v['window']['note'])
        self.assertFalse(any(z.get('source_id','').startswith('pwr:win') for r in self.p['condition_matrix'] for fs in r['fields'].values() for z in fs))
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        self.assertIn('window-subsidy-2026-2027',page.ids)
    def test_bike_purchase_contact_routes(self):
        v=self.p['bike_purchase_contact_routes']
        self.assertEqual(len(v['store_ids']),65)
        self.assertEqual(len(v['new_keys']),52)
        self.assertEqual(v['known_field_updates'],78)
        self.assertEqual(len(v['product_sources']),3)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in v['store_ids']:
            r=m[i,'bike_repair']
            self.assertTrue(any(x.get('source_id')=='bpc:kfaq' and x['scope']=='purpose_limited_chain_policy' and '他店購入車の修理不可・購入必須とは判断できない' in x['value'] for x in r['fields']['purchase_condition']))
            self.assertTrue(any(x.get('source_id')=='bpc:kfaq' and '営業時間外は問い合わせ受付なし' in x['value'] for x in r['fields']['procedure']))
            self.assertIn('service_hours',r['unknown_fields'])
            self.assertIn('carry_in',r['unknown_fields'])
            self.assertFalse(any(x.get('source_id','').startswith('bpc:') for k in ('reservation','same_day','bring_items') for x in r['fields'].get(k,[])))
        self.assertNotIn(('kohnan:804','tax_free_service'),m)
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        self.assertIn('bike-purchase-contact',page.ids)
        self.assertIn('gardens-mall-tax-reference',page.ids)
    def test_dcm_faq_wood_workshop_routes(self):
        v=self.p['dcm_faq_wood_workshop_routes']
        self.assertEqual(len(v['new_keys']),94)
        self.assertEqual(len(v['wood_store_ids']),41)
        self.assertEqual(len(v['external_workroom_stores']),11)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in v['wood_store_ids']:
            self.assertIn((i,'product_delivery'),m)
            r=m[i,'wood_cut']
            self.assertTrue(any(x.get('source_id')=='dfw2:faq_wood_delivery' and '配送料・対象地域' in x['value'] and x['scope']=='purpose_limited_chain_policy' for x in r['fields']['delivery']))
            self.assertIn('same_day',r['unknown_fields'])
            self.assertIn('reservation',r['unknown_fields'])
        for i in ('dcm:03_0137','dcm:03_6101'):
            self.assertNotIn(i,v['wood_store_ids'])
            self.assertIn('delivery',m[i,'wood_cut']['unknown_fields'])
        self.assertTrue(any(x.get('source_id')=='dfw2:taihei_pdf' and '講師' in x['value'] for x in m['dcm:03_0137','diy_class']['fields']['worker']))
        for i,x in v['external_workroom_stores'].items():
            self.assertTrue(any(z.get('source_id')==x['source_id'] and z['scope']=='third_party_store_reference_not_official' for z in m[i,'self_workshop']['fields']['same_day']))
            self.assertIn('service_hours',m[i,'self_workshop']['unknown_fields'])
            self.assertIn('reservation',m[i,'self_workshop']['unknown_fields'])
        self.assertTrue(any('ケーキボックス' in x['value'] for x in m['dcm:03_6101','diy_class']['fields']['delivery']))
        self.assertFalse(any(x.get('source_id','') in (v['photo_event']['source_ids']+[v['cleaning_web']['source_id']]) for r in self.p['condition_matrix'] for f in r['fields'].values() for x in f))
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        for id in ('dcm-wood-cut-delivery-wood-transport','dcm-self-workshop-same-visit','dcm-ebisu-lesson-takehome','dcm-ginan-photo-event','dcm-web-cleaning-discount'):
            self.assertIn(id,page.ids)
    def test_dcm_delivery_repair_pit_routes(self):
        v=self.p['dcm_delivery_repair_pit_routes']
        self.assertEqual(len(v['new_keys']),27)
        self.assertEqual(v['known_field_updates'],191)
        self.assertEqual(len(v['delivery_store_ids']),41)
        self.assertEqual(len(v['repair_store_ids']),42)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in v['delivery_store_ids']:
            r=m[i,'product_delivery']
            self.assertTrue(any(x.get('source_id')=='ddrp:delivery_carry' and '持込荷物は受け付けない' in x['value'] for x in r['fields']['carry_in']))
            self.assertIn('eligible_user',r['unknown_fields'])
        for i in v['repair_store_ids']:
            r=m[i,'bike_repair']
            self.assertTrue(any(x.get('source_id')=='ddrp:repair_thirdparty' and '実際の店頭持込' in x['value'] and x['scope']=='purpose_limited_chain_policy' for x in r['fields']['purchase_condition']))
            self.assertFalse(any(x.get('source_id','').startswith('ddrp:') for k in ('carry_in','bring_items','reservation','same_day') for x in r['fields'].get(k,[])))
            self.assertIn('service_hours',r['unknown_fields'])
        self.assertEqual(len(v['pit_stores']),5)
        for i,x in v['pit_stores'].items():
            r=m[i,'auto_in_car_pit']
            self.assertTrue(any(a.get('source_id')=='ddrp:jca_products' and '当日枠' in a['value'] for a in r['fields']['same_day']))
            self.assertTrue(any(a.get('source_id')==x['source_id'] and '予約送信はしておらず' in a['value'] for a in r['fields']['reservation']))
        self.assertIn('same_day',m['dcm:02_4453','auto_in_car_pit']['unknown_fields'])
        self.assertTrue(any('自宅で色塗り' in x['value'] for x in m['dcm:03_3004','diy_class']['fields']['delivery']))
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        for id in ('dcm-purchase-delivery-conditions','dcm-other-purchase-repair','dcm-store-order-pickup','jca-pit-same-visit','dcm-ishikawa-pinball'):
            self.assertIn(id,page.ids)
    def test_pro_advertisement_and_union_are_scope_limited(self):
        v=self.p['pro_flyer_union_routes']
        self.assertEqual(len(v['new_keys']),12)
        self.assertEqual(v['known_field_updates'],11)
        self.assertEqual(len(v['wood']),11)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertNotIn(('kohnan:644','product_delivery'),m)
        for i in v['delivery']:
            r=m[i,'product_delivery']
            values=[a for a in r['fields']['prohibited'] if a.get('source_id')=='pro51:pro_flyer']
            self.assertEqual(len(values),1)
            self.assertIn('2027年1月6日',values[0]['value'])
            self.assertIn('通常のホームセンター購入品配送',values[0]['value'])
            self.assertEqual(values[0]['scope'],'purpose_limited_chain_policy')
            self.assertFalse(any(a.get('source_id','').startswith('pro51:') for k in ('reservation','eligible_user','delivery') for a in r['fields'].get(k,[])))
        for i in v['wood']:
            self.assertTrue(any(a.get('source_id')=='pro51:pro_union' and 'サービス料金は対象外' in a['value'] for a in m[i,'wood_cut']['fields']['fee_scope']))
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        for i in ('pro-advertisement-delivery-wood-transport','pro-advertisement-delivery-large-transport','pro-advertisement-delivery-furniture-delivery','pro-union-product-wood-fee'):
            self.assertIn(i,page.ids)
    def test_kowa_groom_provider_and_trial_different_from_hotel(self):
        v=self.p['kowa_groom_trial_routes']
        self.assertEqual(len(v['new_keys']),19)
        self.assertEqual(v['known_field_updates'],3)
        self.assertEqual(len(v['groom']),9)
        self.assertEqual(len(v['trial_stores']),5)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        for i in v['groom']:
            r=m[i,'pet_grooming']
            self.assertTrue(any(x.get('source_id')=='kg52:kowa_recruit' and '個店在席人数' in x['value'] for x in r['fields']['worker']))
            self.assertTrue(any(x.get('source_id')=='kg52:kowa_home' and '個店の実施有無' in x['value'] for x in r['fields']['combination']))
            self.assertIn('same_day',r['unknown_fields'])
        s=m['dcm:01_0208','pet_grooming']
        self.assertTrue(any(x.get('source_id')=='kg52:seto_promo' and '通常トリミングへの生体購入必須条件ではない' in x['value'] for x in s['fields']['purchase_condition']))
        self.assertFalse(any(x.get('source_id','').startswith('kg52:') for r in self.p['condition_matrix'] if r['service_id']!='pet_grooming' for f in r['fields'].values() for x in f))
        self.assertIn('税込11,000円',v['trial_note'])
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        self.assertIn('kowa-groom-role-options',page.ids)
        self.assertIn('kowa-purchase-dog-trial',page.ids)
    def test_independent_pet_provider_terms_are_limited(self):
        v=self.p['independent_pet_policy_routes']
        self.assertEqual(len(v['new_keys']),15)
        self.assertEqual(v['known_field_updates'],16)
        m={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        r=m['dcm:03_3103','pet_hotel']
        self.assertTrue(any(x.get('source_id')=='ip53:club_service' and '一年以上' in x['value'] and '一年以内' in x['value'] for x in r['fields']['eligible_user']))
        self.assertTrue(any(x.get('source_id')=='ip53:club_service' and '前払い' in x['value'] for x in r['fields']['procedure']))
        self.assertTrue(any(x.get('source_id')=='ip53:kitakami_trimtrim' and x['scope']=='third_party_store_reference_not_official' for x in r['fields']['worker']))
        self.assertIn('fee',r['unknown_fields'])
        self.assertIn('same_day',r['unknown_fields'])
        self.assertTrue(any(x.get('source_id')=='ip53:smile_hp' and '予約成立' in x['value'] for x in m['dcm:03_3003','pet_hotel']['fields']['procedure']))
        self.assertTrue(any(x.get('source_id')=='ip53:hasunuma_job' and '終了済' in x['value'] for x in m['dcm:03_4203','pet_hotel']['fields']['worker']))
        self.assertIn('delivery',m['dcm:03_4203','pet_grooming']['unknown_fields'])
        self.assertTrue(any(x.get('source_id')=='ip53:onedo_bank' and '散歩は原則' in x['value'] and x['source_page']==15 for x in m['kohnan:356','pet_hotel']['fields']['combination']))
        self.assertFalse(any(x.get('source_id','').startswith('ip53:') for r in self.p['condition_matrix'] if r['service_id']=='pet_temporary_care' for xs in r['fields'].values() for x in xs))
        page=Page(render(self.p)['facility-purpose-analysis.html'])
        for k in ('kitakami','inada','hasunuma','onedo'):
            for q in ('pet-groom','pet-overnight'):
                self.assertIn('independent-pet-'+k+'-'+q,page.ids)
    def test_reference_prices_are_not_total(self):
        for q in self.p['scenarios'].values():
            for m in q['definition']['methods']:
                if m['price_example']:
                    self.assertTrue(m['price_example']['scope'])
                    self.assertTrue(m['price_example']['formula'])
                    self.assertGreaterEqual(m['price_example']['yen'],0)
        self.assertEqual(self.p['scenarios']['drill-4n']['definition']['methods'][1]['price_example']['yen'],1980)
if __name__=='__main__':unittest.main()

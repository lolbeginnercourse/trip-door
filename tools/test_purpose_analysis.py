"""Purpose-analysis regression tests, run from the repository root."""
import csv,json,unittest
from collections import Counter
from pathlib import Path
from html.parser import HTMLParser
from tools.build_purpose_analysis import build,render,POS,STATUS,FIELDS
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
    def test_full_matrix(self):
        self.assertEqual(len(self.p['stores']),157)
        self.assertEqual(len(self.p['scenarios']),50)
        self.assertEqual(len(self.rows),7850)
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
        self.assertEqual(self.get('own-wood','dcm:03_3004'),'listing_only')
        self.assertEqual(self.p['scenarios']['wood-10']['price_comparison']['difference_yen'],170)
        self.assertEqual(self.p['scenarios']['drill-2n']['price_comparison']['difference_yen'],60)
        self.assertEqual(self.get('drill-4n','dcm:03_3004'),'condition_excluded')
        self.assertEqual(self.get('drill-4n','kohnan:63'),'conditional_candidate')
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
                self.assertEqual(self.get('manufacturer-pickup',i),'brand_policy_only')
                self.assertFalse('store_pickup_order' in s['listings'])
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
        self.assertEqual(len(seen),1852)
        self.assertEqual(sum(r['capability_evidence']=='brand_policy_only' for r in self.p['condition_matrix']),8)
        self.assertEqual(len({r['store_id'] for r in self.p['condition_matrix']}),157)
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
        self.assertEqual(len(pp),207)
        self.assertEqual(len({i for i,p in pp}),70)
        self.assertTrue(any(i=='dcm:12_0487' and p['yen']==4950 and p['unit']=='1泊' for i,p in pp))
        self.assertTrue(any(i=='kohnan:205' and p['yen']==4500 and p['unit']=='1泊2日' for i,p in pp))
        self.assertTrue(any(i=='kohnan:211' and '換算不可' in p['unit'] for i,p in pp))
        matrix={(r['store_id'],r['service_id']):r for r in self.p['condition_matrix']}
        self.assertNotIn(('kohnan:327','pet_grooming'),matrix)
        for i in ('dcm:12_0487','dcm:03_3004'):self.assertEqual(self.get('pet-short',i),'conditional_candidate')
        self.assertEqual(self.get('repair-brushcutter','kohnan:831'),'conditional_candidate')
        self.assertEqual(self.get('farm-rental','kohnan:831'),'conditional_candidate')
        self.assertEqual(self.get('farm-rental','kohnan:63'),'unknown')
        self.assertEqual(sum(len(r['fields']) for r in self.p['condition_matrix']),7960)
        self.assertEqual(sum(len(r['unknown_fields']) for r in self.p['condition_matrix']),23524)
    def test_html_and_csv_reproducibility(self):
        generated=render(self.p)
        for k,v in generated.items():self.assertEqual((ROOT/k).read_bytes(),v.encode(),k)
        for filename in ('facility-purpose-analysis.html','facility-purpose-store-matrix.html','facility-store-specific-conditions.html'):
            page=Page((ROOT/filename).read_text());self.assertIn('noindex,follow',page.robots)
        self.assertTrue(set(self.p['scenarios'])<=Page((ROOT/'facility-purpose-analysis.html').read_text()).ids)
        self.assertTrue(set(self.base)<=Page((ROOT/'facility-purpose-store-matrix.html').read_text()).ids)
        with (ROOT/'data/purpose-store-matrix.csv').open(newline='') as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),7850);self.assertEqual({r['data_version'] for r in rows},{self.p['data_version']})
        for r in rows:self.assertEqual(r['status'],self.rows[(r['scenario_id'],r['store_id'])]['status'])
    def test_reference_prices_are_not_total(self):
        for q in self.p['scenarios'].values():
            for m in q['definition']['methods']:
                if m['price_example']:
                    self.assertTrue(m['price_example']['scope'])
                    self.assertTrue(m['price_example']['formula'])
                    self.assertGreaterEqual(m['price_example']['yen'],0)
        self.assertEqual(self.p['scenarios']['drill-4n']['definition']['methods'][1]['price_example']['yen'],1980)
if __name__=='__main__':unittest.main()

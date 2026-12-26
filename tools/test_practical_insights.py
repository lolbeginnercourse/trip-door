import unittest
from collections import Counter
from tools.build_purpose_analysis import read,QUALIFIED
from tools.supplemental_analysis import hours_review
from tools.practical_insights import build_practical,claim_path,primary_reason_records,PRICE_SERVICE
class PracticalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=read('data/purpose-analysis.json');cls.d=read('data/store-detail-additions-20261226.json')
        cls.h=hours_review(cls.d);cls.m=build_practical(cls.p,cls.d,cls.h)
        cls.rows={(r['scenario_id'],r['store_id']):r for r in cls.p['results']}
    def test_alternatives_exact_and_not_primary_fit(self):
        m=self.m
        expected={(q,s) for (q,s),r in self.rows.items() if r['status'] not in QUALIFIED and r.get('alternative_status') in QUALIFIED}
        actual={(q,r['store_id']) for q,v in m['alternatives'].items() for r in v['rows']}
        self.assertEqual(actual,expected);self.assertEqual(len(actual),449);self.assertEqual(len(m['alternatives']),7)
        for q,v in m['alternatives'].items():
            for r in v['rows']:
                self.assertNotIn(r['primary_status'],QUALIFIED)
                self.assertEqual(r['claim_url'],claim_path(r['store_id'],q))
                for route in r['routes']:
                    self.assertIn(route['status'],QUALIFIED)
                    self.assertTrue(route['source_ids'])
                    self.assertTrue(set(route['source_ids'])<=set(m['sources']))
                    self.assertTrue(any(x['method_id']==route['method_id'] and x['kind']=='alternative' for x in self.rows[q,r['store_id']]['routes']))
    def test_multi_purpose_intersections_exact(self):
        for plan in self.m['plans']:
            self.assertIn(len(plan['purpose_ids']),(3,4))
            self.assertEqual(set(plan['candidate_store_ids']),{s for s in self.p['stores'] if all(self.rows[q,s]['status'] in QUALIFIED for q in plan['purpose_ids'])})
            self.assertIn('同じ日時',plan['scope'])
        self.assertEqual([x['count'] for x in self.m['plans'][:4]],[119,97,88,62])
    def test_crosschain_denominators_and_regions(self):
        self.assertEqual(len(self.m['crosschain']),6)
        n=0
        for q,v in self.m['crosschain'].items():
            for group in [v]+v['regions']:
                for c,x in group['chains'].items():
                    ids=[s for s,st in self.p['stores'].items() if st['chain_key']==c and ('prefecture_code' not in group or st['prefecture_code']==group['prefecture_code'])]
                    self.assertEqual(x['selected'],len(ids))
                    self.assertEqual(Counter({k:v for k,v in x['counts'].items() if v}),Counter(self.rows[q,s]['status'] for s in ids))
                    self.assertEqual(set(x['candidate_store_ids']),{s for s in ids if self.rows[q,s]['status'] in QUALIFIED})
                    self.assertTrue(x['candidate_store_ids'])
            n+=len(v['regions'])
        self.assertEqual(n,43)
    def test_dated_records_not_inferred(self):
        m=self.m['dated_hours']
        rows=[(day,r['store_id'],r['statement']) for day,v in m.items() for r in v['rows']]
        expected=[(x['date'],s,x['store_statement']) for s,v in self.h.items() for x in v['dated_exceptions']]
        self.assertEqual(sorted(rows),sorted(expected));self.assertEqual(len(rows),252);self.assertEqual(len(m),6)
        self.assertEqual(m['2027-01-01']['closed_count'],42)
        self.assertEqual(m['2027-01-02']['closed_count'],3)
        self.assertEqual(m['2027-01-02']['no_dated_record_count'],115)
        for v in m.values():self.assertEqual(v['closed_count']+v['ordinary_label_count']+v['other_label_count']+v['no_dated_record_count'],157)
    def test_price_only_explicit_units(self):
        prices=[{'store_id':r['store_id'],**x} for r in self.d['records'] for x in r.get('price_examples',[])]
        self.assertEqual(self.m['price_examples'],prices)
        self.assertEqual(len(prices),348)
        self.assertTrue(all(p['unit'] and p['tax'] and p['source_id'] in self.m['sources'] and p['service_id'] in PRICE_SERVICE for p in prices))
        for r in self.m['wood_rate_examples']:
            self.assertEqual(r['yen_per_cut']*r['example_count'],r['example_yen'])
        self.assertEqual({r['purpose_id'] for r in self.m['fixed_price_examples']},{'drill-2n','tire-carry15'})

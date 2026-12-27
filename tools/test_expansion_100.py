import unittest
from collections import Counter
from tools.expansion_100 import *

class Expansion100Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=load()
        cls.by,cls.ind,cls.reasons,cls.freq,cls.dist=classify(cls.d)

    def test_scope_and_source(self):
        d=self.d
        self.assertEqual(d['stats']['candidates'],3815)
        self.assertEqual(len(self.by),100)
        self.assertEqual(len(d['stores']),3788)
        self.assertEqual(len({s['id'] for s in d['stores']}),len(d['stores']))
        self.assertEqual(sum(d['stats'][k] for k in ('published_locations','held_or_duplicate','no_safe_location','no_useful_service_evidence')),3815)
        for s in d['stores']:
            self.assertTrue(url_ok(s['location_ref']))
            self.assertTrue(s['location_date'])
            for rows in list(s['fields'].values())+[rs for fields in s['services'].values() for rs in fields.values()]:
                for r in rows:
                    self.assertIn(r['status'],VALID)
                    self.assertIn(r['scope'],SCOPES)
                    self.assertTrue(url_ok(r['url']))
                    self.assertTrue(r['date'])
                    self.assertFalse(UNCERTAIN.search(r['value']))
                    self.assertFalse(INTERNAL.search(r['value']))

    def test_distinct_page_gate(self):
        self.assertTrue(self.ind)
        self.assertLess(len(self.ind),len(self.d['stores']))
        for bid,stores in self.by.items():
            traits={s['id']:useful_traits(s) for s in stores}
            cnt=Counter(t for ts in traits.values() for t in ts)
            for s in stores:
                self.assertTrue(self.reasons[s['id']])
                if s['id'] in self.ind:
                    self.assertFalse(s['reference'])
                    self.assertGreater(len(stores),1)
                    self.assertGreaterEqual(len({x[:2] for x in traits[s['id']] if cnt[x]==1}),2)

    def test_omit_not_rephrase_uncertain(self):
        self.assertEqual(clean('木材の持込可否は未確認。料金は200円。'),'料金は200円。')
        self.assertEqual(clean('当日予約可かは不明。'),'')
        self.assertEqual(clean('購入品に限り加工。持込は不可。'),'購入品に限り加工。 持込は不可。')
        self.assertFalse(url_ok('javascript:alert(1)'))
        self.assertFalse(url_ok('https://name:password@example.com/'))

    def test_nonlocal_policy_is_not_standalone_source(self):
        d=dict(id='a',name='店',address='住所',services={'x':{'reservation':[dict(status='条件付き',scope='chain_policy_for_listed_service',value='予約可',qualifier='')]}})
        self.assertEqual(useful_traits(d),set())
        self.assertEqual(verified_services(d),set())

if __name__=='__main__':unittest.main()

"""Regression tests for generated listing snapshot (not a substitute for v89)."""
from collections import Counter
import csv, hashlib, json, unittest
from html.parser import HTMLParser
from pathlib import Path
from tools.build_listing_snapshot import create_snapshot, compare, render, historical_notices, digest, enc
ROOT=Path(__file__).resolve().parents[1]
class Page(HTMLParser):
    def __init__(self,text):
        super().__init__();self.ids=set();self.robots=[];self.feed(text)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:
            if a['id'] in self.ids:raise AssertionError('Duplicate HTML ID '+a['id'])
            self.ids.add(a['id'])
        if tag=='meta' and a.get('name')=='robots':self.robots.append(a.get('content'))

class SnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=create_snapshot();cls.stores={s['store_id']:s for s in cls.x['stores']}
    def test_store_ids_and_coverage(self):
        self.assertEqual(len(self.stores),157)
        self.assertEqual(Counter(s['chain_key'] for s in self.stores.values()),{'dcm':43,'kohnan':114})
        self.assertEqual(self.x['chains']['kohnan']['section_status_counts'],
                         {'listed':105,'combined_section':1,'section_not_observed':8})
        self.assertEqual(self.x['chains']['dcm']['section_status_counts'],{'listed':43})
        for i,s in self.stores.items():
            self.assertEqual(i,s['store_id'])
            self.assertTrue(i.startswith(s['chain_key']+':'))
            if s['chain_key']=='kohnan':self.assertTrue(s['source_url'].endswith('/'+i.split(':')[1]))
    def test_direct_retrieval_and_notices(self):
        direct=json.loads((ROOT/'data/direct-store-observations-20261226.json').read_text())
        self.assertFalse(direct['failed'])
        self.assertEqual(len(direct['stores']),157)
        self.assertEqual({r['store_id'] for r in direct['stores']},set(self.stores))
        for r in direct['stores']:
            self.assertEqual(r['http_status'],200)
            self.assertEqual(r['retrieval_method'],'direct_official_http_html')
            self.assertRegex(r['source_html_sha256'],r'^[0-9a-f]{64}$')
            self.assertEqual(self.stores[r['store_id']]['official_name'],r['official_heading'])
        d=self.stores['dcm:03_3012']
        self.assertEqual([a['canonical_service_id'] for a in d['scope_limited_negative_observations']],['shoe_repair'])
        self.assertNotIn('shoe_repair',d['explicit_ended_services'])
        k=self.stores['kohnan:331']
        self.assertIn('laser_processing',k['listings'])
        self.assertEqual(k['notice_review'][0]['effective_month'],'2027-01')
    def test_region_buckets(self):
        for ch,chain in self.x['chains'].items():
            groups=[i for r in chain['regions'] for i in r['store_ids']]
            self.assertEqual(len(groups),len(set(groups)))
            self.assertEqual(set(groups)|set(chain['unresolved_region_store_ids']),{i for i,s in self.stores.items() if s['chain_key']==ch})
            for region in chain['regions']:
                self.assertEqual(region['N'],len(region['store_ids']))
                for i in region['store_ids']:
                    self.assertEqual(region['prefecture_code'],self.stores[i]['prefecture_code'])
                    self.assertEqual(region['prefecture'],self.stores[i]['prefecture'])
                self.verify_frequency(region,region['store_ids'])
    def verify_frequency(self,group,ids):
        self.assertEqual(group['N'],len(ids))
        expected={k for i in ids for k in self.stores[i]['listings']}|{k for i in ids for k in self.stores[i]['explicit_ended_services']}
        self.assertEqual({r['id'] for r in group['services']},expected)
        for r in group['services']:
            k=r['id'];p={i for i in ids if k in self.stores[i]['listings']};a={i for i in ids if k in self.stores[i]['explicit_ended_services']}
            self.assertFalse(p&a)
            self.assertEqual((r['P'],r['A'],r['U']),(len(p),len(a),len(ids)-len(p)-len(a)))
            self.assertEqual(set(r['listed_store_ids']),p)
            self.assertEqual(set(r['explicit_ended_store_ids']),a)
            self.assertEqual(r['listing_rate_percent'],round(len(p)*100/len(ids),1))
    def test_chain_frequency(self):
        for ch,group in self.x['chains'].items():
            self.verify_frequency(group,[i for i,s in self.stores.items() if s['chain_key']==ch])
    def test_similarity_invariants(self):
        pairs=0
        for s in self.stores.values():
            for t in self.stores.values():
                if s['chain_key']!=t['chain_key'] or s['store_id']==t['store_id']:continue
                pairs+=1;r=compare(s,t)
                a={k for k,v in s['listings'].items() if v['entity_type']=='service'}
                b={k for k,v in t['listings'].items() if v['entity_type']=='service'}
                ac=set(s['explicit_ended_services']);bc=set(t['explicit_ended_services'])
                c=(a|ac)&(b|bc)
                self.assertEqual(r['common_listed_count'],len(a&b))
                self.assertEqual(r['listing_union_count'],len(a|b))
                self.assertEqual(r['comparable_item_count'],len(c))
                self.assertEqual(r['comparable_positive_union_count'],len(c&(a|b)))
                if not c:
                    self.assertIsNone(r['confirmed_state_similarity_percent'])
                    self.assertIsNone(r['listing_jaccard_percent'])
                if not a or not b:self.assertIsNone(r['listing_jaccard_percent'])
                if r['listing_jaccard_percent'] is not None:self.assertEqual(r['listing_jaccard_percent'],round(100*len(a&b)/len(a|b),1))
                if r['confirmed_state_similarity_percent'] is not None:self.assertEqual(r['confirmed_state_similarity_percent'],round(100*len(a&b)/len(c&(a|b)),1))
        self.assertEqual(pairs,14688)
    def test_zero_comparison_fixture(self):
        a={'store_id':'k:1','listings':{'x':{'entity_type':'service'}},'explicit_ended_services':{},'region_status':'confirmed','prefecture_code':'01'}
        b={'store_id':'k:2','listings':{'y':{'entity_type':'service'}},'explicit_ended_services':{},'region_status':'confirmed','prefecture_code':'01'}
        r=compare(a,b)
        self.assertEqual(r['comparable_item_count'],0)
        self.assertIsNone(r['listing_jaccard_percent'])
        self.assertIsNone(r['confirmed_state_similarity_percent'])
    def test_regional_id_match(self):
        for ch,chain in self.x['chains'].items():
            for p in chain['store_profiles']:
                s=self.stores[p['store_id']]
                for r in p['regional_candidates']:
                    t=self.stores[r['store_id']]
                    self.assertNotEqual(s['store_id'],t['store_id'])
                    self.assertEqual(s['prefecture_code'],t['prefecture_code'])
                    self.assertEqual(s['chain_key'],t['chain_key'])
                    self.assertEqual(s['region_status'],t['region_status'],'both confirmed')
                    self.assertEqual(r,compare(s,t))
                    self.assertIsNotNone(r['listing_jaccard_percent'])
    def test_camp_and_explicit_end(self):
        camp=[s for s in self.stores.values() if 'CAMP DEPOT' in s['official_name']]
        self.assertEqual(len(camp),8)
        for s in camp:
            self.assertEqual(s['service_list_status'],'section_not_observed')
            self.assertEqual(set(s['listings']),{'aed'})
            self.assertFalse(s['explicit_ended_services'])
        s=self.stores['kohnan:337'];self.assertEqual(set(s['explicit_ended_services']),{'key_making','tool_rental','store_pickup_order'})
        self.assertFalse(set(s['listings'])&set(s['explicit_ended_services']))
        for r in s['explicit_ended_services'].values():self.assertEqual(r['effective_date'],'2026-10-25')
    def test_evidence_and_availability(self):
        for s in self.stores.values():
            for k,r in s['listings'].items():
                self.assertEqual(r['availability_status'],'unknown')
                self.assertTrue(r['evidence'])
                for e in r['evidence']:
                    self.assertEqual(e['canonical_id'],k)
                    self.assertEqual(e['source_url'],s['source_url'])
                    self.assertTrue(e['raw_name'])
            for k,r in s['explicit_ended_services'].items():
                self.assertEqual(r['source_url'],s['source_url'])
                self.assertTrue(r['effective_date'])
    def test_version_integrity(self):
        p=dict(self.x);v=p.pop('data_version');self.assertEqual(v,digest(enc(p)))
        for f,sha in p['inputs_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT/f).read_bytes()).hexdigest(),sha)
    def test_csv_search_and_html(self):
        p=self.x;v=p['data_version'];data=json.loads((ROOT/'data/listing-snapshot-search.json').read_text())
        self.assertEqual(data['data_version'],v);self.assertEqual(data['store_count'],157)
        with (ROOT/'data/listing-snapshot.csv').open(newline='') as f:rows=list(csv.DictReader(f))
        self.assertEqual({r['data_version'] for r in rows},{v})
        self.assertEqual(len({(r['store_id'],r['canonical_id']) for r in rows}),len(rows))
        for s in data['stores']:
            x=self.stores[s['store_id']];rr=[r for r in rows if r['store_id']==s['store_id']]
            self.assertEqual(set(s['listed_ids']),set(x['listings']))
            self.assertEqual({r['canonical_id'] for r in rr if r['status']=='listed'},set(x['listings']))
            self.assertEqual(set(s['explicit_ended_ids']),set(x['explicit_ended_services']))
            self.assertEqual({r['canonical_id'] for r in rr if r['status']=='explicit_ended'},set(x['explicit_ended_services']))
        raw=(ROOT/'facility-listing-snapshot.html').read_text();page=Page(raw)
        self.assertEqual(page.robots,['noindex,follow'])
        self.assertIn(v,raw)
        self.assertTrue(set(self.stores)<=page.ids)
    def test_change_history_and_reproducibility(self):
        changes={r['store_id']:r for r in self.x['changes']}
        self.assertEqual(len(changes),157)
        self.assertEqual(set(changes['kohnan:337']['explicit_ended_ids']),{'key_making','tool_rental','store_pickup_order'})
        with (ROOT/'data/listing-snapshot-changes.csv').open(newline='') as f: rows=list(csv.DictReader(f))
        self.assertEqual({r['store_id'] for r in rows},set(changes))
        self.assertEqual({r['data_version'] for r in rows},{self.x['data_version']})
        generated=render(self.x);generated.update(historical_notices(self.x))
        for name,text in generated.items():
            self.assertEqual((ROOT/name).read_bytes(),text.encode(),name)
            if name.endswith('.html'):self.assertIn('noindex,follow',Page(text).robots)
if __name__=='__main__':unittest.main()

import json, unittest, subprocess
from itertools import combinations
from collections import Counter
from tools.build_purpose_analysis import read,STATUS,QUALIFIED,QUESTION_STATUS
from tools.decision_insights import build_insights,coarse,GROUPS,CONTRASTS,COMBINATIONS

class DecisionInsightsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=read('data/purpose-analysis.json')
        cls.m=build_insights(cls.p)
        cls.rows={(r['scenario_id'],r['store_id']):r for r in cls.p['results']}
    def test_full_matrix_and_individual_questions_remain_separate(self):
        m=self.m
        self.assertEqual(len(m['purpose_ids']),56)
        self.assertEqual(len(m['individual_question_ids']),8)
        self.assertEqual(len(m['stores']),157)
        self.assertEqual(set(m['purpose_ids']) & set(m['individual_question_ids']),set())
        for q in m['purpose_ids']:
            self.assertEqual(m['questions'][q]['statuses'],{sid:self.rows[q,sid]['status'] for sid in m['stores']})
        for q in m['individual_question_ids']:
            self.assertEqual(m['questions'][q]['statuses'],{r['store_id']:r['status'] for r in self.p['condition_questions'][q]['results']})
        with self.assertRaises(ValueError):coarse('listing_candidate')
        self.assertEqual(coarse('brand_policy_only'),'lead')
    def test_every_region_exact_and_no_unsampled_regions(self):
        m=self.m
        for q,info in m['questions'].items():
            expected={sid:st['prefecture_code'] for sid,st in m['stores'].items()}
            self.assertEqual({r['prefecture_code'] for r in info['prefectures']},set(expected.values()))
            self.assertEqual(sum(r['sample_count'] for r in info['prefectures']),157)
            for r in info['prefectures']:
                ids=[sid for sid,code in expected.items() if code==r['prefecture_code']]
                stat=info['statuses']
                self.assertEqual(Counter({k:v for k,v in r['counts'].items() if v}),Counter(stat[s] for s in ids))
                positive=QUALIFIED if q in m['purpose_ids'] else {'listing_candidate'}
                self.assertEqual(set(r['positive_store_ids']),{sid for sid in ids if stat[sid] in positive})
            for r in info['municipalities']:
                self.assertGreaterEqual(len(r['positive_store_ids']),2)
        self.assertEqual(m['stats']['prefecture_positive_groups'],345)
        self.assertEqual(m['stats']['prefecture_comparable_groups'],220)
        self.assertEqual(m['stats']['municipality_comparable_groups'],145)
    def test_all_pairs_transition_exact_primary_no_alternative(self):
        m=self.m
        self.assertEqual(len(m['comparisons']),len(CONTRASTS)+len(COMBINATIONS))
        for c in m['comparisons']:
            a,b=c['a'],c['b'];both={sid for sid in m['stores'] if self.rows[a,sid]['status'] in QUALIFIED and self.rows[b,sid]['status'] in QUALIFIED}
            self.assertEqual(c['both_candidate'],len(both))
            self.assertEqual(set(c['transition_store_ids']['candidate:candidate']),both)
            seen=[]
            for x in GROUPS:
                for y in GROUPS:
                    k=x+':'+y;ids=c['transition_store_ids'][k];seen.extend(ids)
                    self.assertEqual(len(ids),c['transition_counts'][k])
                    self.assertTrue(all(coarse(self.rows[a,s]['status'])==x and coarse(self.rows[b,s]['status'])==y for s in ids))
            self.assertEqual(len(seen),157);self.assertEqual(set(seen),set(m['stores']))
            self.assertEqual(c['both_candidate']+c['a_only_candidate']+c['b_only_candidate']+c['neither_candidate'],157)
        by={c['id']:c for c in m['comparisons']}
        self.assertEqual(by['contrast-wood-10--own-wood']['transition_counts']['candidate:excluded'],141)
        self.assertEqual(by['contrast-drill-2n--drill-4n']['both_candidate'],99)
        self.assertEqual(by['combination-wood-10--large-transport']['both_candidate'],97)
        self.assertEqual(by['combination-pet-groom--pet-overnight']['both_candidate'],81)
    def test_every_store_summary_and_related_links(self):
        m=self.m
        self.assertEqual(set(m['store_summaries']),set(m['stores']))
        for sid,v in m['store_summaries'].items():
            self.assertEqual(set(v['qualified_purpose_ids']),{q for q in m['purpose_ids'] if self.rows[q,sid]['status'] in QUALIFIED})
        for q,v in m['questions'].items():
            self.assertNotIn(q,v['related_ids'])
            self.assertTrue(set(v['related_ids'])<=set(m['questions']))
            self.assertTrue(v['related_ids'] or v['category'] in ('生活支援','園芸'))

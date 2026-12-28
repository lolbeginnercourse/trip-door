import gzip,json,re,unittest
from tools.expansion_100 import ROOT,DATA,load
from tools.editorial_fact_rewrite import apply_projection,rewrite_value,SOURCE_VOICE,factual_text

class EditorialProjectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=json.loads(gzip.decompress((ROOT/DATA).read_bytes()))
        cls.edited=load()
    def test_same_scope_evidence_and_rows(self):
        self.assertEqual(self.original['stats'],self.edited['stats'])
        self.assertEqual(len(self.original['stores']),len(self.edited['stores']))
        for a,b in zip(self.original['stores'],self.edited['stores']):
            for key in ('id','brand_id','brand','group','location_ref','location_url','location_date','reference'):
                self.assertEqual(a[key],b[key])
            self.assertEqual(a['fields'].keys(),b['fields'].keys())
            self.assertEqual(a['services'].keys(),b['services'].keys())
            for x,y in [(a['fields'],b['fields']),*((a['services'][k],b['services'][k]) for k in a['services'])]:
                self.assertEqual(x.keys(),y.keys())
                for field in x:
                    self.assertEqual(len(x[field]),len(y[field]))
                    for old,new in zip(x[field],y[field]):
                        self.assertEqual({k:v for k,v in old.items() if k not in ('value','qualifier')},{k:v for k,v in new.items() if k not in ('value','qualifier')})
                        self.assertTrue(new['value'])
    def test_no_audited_source_voice(self):
        for s in self.edited['stores']:
            for fields in [s['fields'],*s['services'].values()]:
                for rows in fields.values():
                    for r in rows:
                        self.assertFalse(SOURCE_VOICE.search(r['value']+' '+r.get('qualifier','')), (s['id'],r['value']))
        self.assertEqual(apply_projection(self.edited)['changed_values'],0)
    def test_red_cases(self):
        accea=[s for s in self.edited['stores'] if s['brand']=='アクセア']
        for name in ('東京駅八重洲','永田町','本町'):
            stores=[s for s in accea if name in s['name'] and 'カフェ' in s['name']]
            self.assertTrue(stores)
            for s in stores:
                v=' '.join(x['value'] for x in s['fields']['opening_hours'])
                self.assertNotIn('改装のため下記の日程',v)
                self.assertNotIn('清潔で快適な空間',v)
                if '八重洲' in name:
                    self.assertIn('12/27 16:00',v)
                    self.assertIn('12/29',v)
                    self.assertIn('日付と曜日の不一致',v)
    def test_hotel_threshold_scope(self):
        before='※入間店では、体長31cm、体高24cm（猫16cm）以上のペットをお預かりすることができませんのでご了承ください。'
        after=factual_text(before)
        self.assertIn('預かり不可',after)
        for term in ('入間店','31cm','24cm','猫16cm','以上'):self.assertIn(term,after)
        self.assertNotIn('以下',after)
        from tools.expansion100_decisions import SCENARIOS
        self.assertRegex(after,SCENARIOS['hotel-large-dog'][-1])
    def test_source_numbers_and_restrictions(self):
        v='公式駐車場案内：ショッピングセンターの駐車場をご利用いただけます(2時間無料 ※1000円以上のお買い上げで1日最大4時間まで無料、1日最大料金平日：500円、土日祝：700円)'
        w=rewrite_value('スタジオアリス','equipment_list',v)
        for x in ('2時間','1000円以上','最大4時間','500円','700円'):self.assertIn(x,w)
        v='料金表の機種一覧：signature、edge 70 fusion、razr fold'
        w=rewrite_value('iCracked','equipment',v)
        self.assertEqual(set(v.split('：')[1].split('、')),set(w.split('：')[1].split('、')))
    def test_regional_answer_only_counts_scoped_services(self):
        from tools.expansion_100 import regional_answer,full_store_name
        row={'status':'確認済み','scope':'store_specific'}
        a={'brand':'例社','name':'南店','services':{'靴修理':{'fee':[row]}}}
        b={'brand':'例社','name':'例社北店','services':{'靴修理':{'fee':[{'status':'確認済み','scope':'chain_policy_for_listed_service'}]}}}
        answer,topics=regional_answer([a,b])
        self.assertIn('掲載2拠点のうち1拠点',answer)
        self.assertIn('靴修理（1拠点）',answer)
        self.assertEqual(topics,'靴修理')
        self.assertEqual(full_store_name(a),'例社 南店')
        self.assertEqual(full_store_name(b),'例社北店')
        self.assertEqual(regional_answer([b])[1],'')
    def test_legacy_reviews_exact_source_notes(self):
        from tools.editorial_fact_rewrite import apply_legacy_detail
        from tools.build_purpose_analysis import read,E
        d=read('data/store-detail-additions-20261226.json');mapping={}
        self.assertEqual(apply_legacy_detail(d,mapping),2)
        self.assertEqual(apply_legacy_detail(d),0)
        source=(ROOT/'facility-store-specific-conditions.html').read_text()
        for old,new in mapping.items():
            self.assertEqual(source.count(E(old)),1)
            self.assertFalse(SOURCE_VOICE.search(new))
            self.assertIn('休業表示',new)
            self.assertIn('取得週',new)
    def test_unchanged_unknown_and_negative(self):
        for v in ('持ち込み不可。','当日受付の可否は未確認。','利用不可','1,000円／30分','予約なしで利用できない。'):
            self.assertEqual(factual_text(v),v)

if __name__=='__main__':unittest.main()

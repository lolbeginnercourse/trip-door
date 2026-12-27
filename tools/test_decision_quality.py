import unittest,gzip,json
from tools.decision_quality import axis,contrast,LegacyComparisons
from tools.expansion100_decisions import decisions
from tools.expansion_100 import load,verified_services
from tools.expansion100_topics import topic_matches

class DecisionQualityTests(unittest.TestCase):
    def test_axis_no_false_comparison(self):
        self.assertEqual(axis('service_hours','掲載休日：毎週水・日曜日。臨時休業は別確認。'),('holiday','毎週水・日曜日'))
        self.assertEqual(axis('service_hours','予約窓口の掲載営業時間：10:00〜19:00。最終受付・空きは別確認。'),('hours','10:00〜19:00'))
        self.assertIsNone(axis('fee','基本料金の目安：1,500円～'))
        self.assertNotEqual(axis('fee','小ルーム・1泊2日：3,740円（税込、掲載された基本区分。）')[0],axis('fee','大ルーム・1泊2日：3,740円（税込、掲載された基本区分。）')[0])
    def test_new_specific_questions(self):
        ids={
            '5ec2d46185a96ee5':'leather-care-free','bc89e18fae937f09':'pc-beginner-demo',
            'f6bfeb0c1e9d72c0':'clinic-appointment','c4ac21cfb225b475':'clinic-appointment',
            '97af06a3f8f6dd7d':'fab-kit-cutoff','b00f903a0259391a':'copy-own-paper',
            'ccad511b4d140774':'tire-storage-only','f579e283dcb6ff4e':'tire-storage-new',
            'd02d10b7260c9d98':'tire-storage-pickup','d5bafeb70ff9209f':'tire-storage-own',
            'abdefe7e98c9290e':'groom-age-limit','d39cbdebd761fd21':'hotel-webcam',
            'ad502df249658baf':'event-owned-setup','2b36d7797bbd964b':'event-initial-id',
            '08da0ef9f4171de6':'event-consult-free','77bf4296b01bc5c5':'luggage-delivery-booking'}
        for st in load()['stores']:
            if st['id'] not in ids:continue
            d=decisions(st,topic_matches(st,verified_services(st)))
            self.assertIn(ids[st['id']],d)
            if st['id'] in ('ccad511b4d140774','d02d10b7260c9d98','d5bafeb70ff9209f','ad502df249658baf','f6bfeb0c1e9d72c0'):
                self.assertTrue(any(x[-1] in ('limit','both') for x in d[ids[st['id']]]))
    def test_focused_comparison_has_local_data(self):
        from tools.expansion100_focus import GROUPS,focus,brand_comparison
        locations={s['id']:s for s in load()['stores']}
        targets={sid:'store-'+sid+'.html#local' for sid in locations}
        refs=lambda r:r['url']
        for group in GROUPS:
            bid=locations[group[1][0]]['brand_id']
            table,axes=brand_comparison(bid,locations,targets,refs)
            self.assertGreater(axes,0)
            for sid in group[1]:
                body,n=focus(locations[sid],locations,targets,refs)
                self.assertGreater(n,0)
                self.assertIn('focused-comparison-',body)
                self.assertIn('https://',body)
                self.assertIn(locations[sid]['name'],table)
        self.assertIn('記載が一致しません',focus(locations['9e4084e27a36abd2'],locations,targets,refs)[0])
    def test_legacy_q_comparison_real_counts(self):
        with gzip.open('data/purpose-analysis.json.gz','rt') as f:p=json.load(f)
        for k in ('hotel_8_nights','hotel_new_online','hotel_first_no_trial','hotel_cat','hotel_large_dog'):
            html,n=contrast(k,p,lambda s:'store-'+s.replace(':','-')+'.html',{})
            self.assertGreater(n,0,k)
            self.assertIn('157店舗',html)
            self.assertNotIn('href="purpose-hotel_',html)
if __name__=='__main__':unittest.main()

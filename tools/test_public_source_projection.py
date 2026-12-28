import unittest,copy,json
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from tools.build_purpose_analysis import read,QUALIFIED
from tools.public_source_projection import project_inputs,make_projection,MEMBER_ID,SOURCE,api_source,PICKUP_WASTE_ID,PICKUP_CYCLE_ID,PICKUP_FAQ_ID
from tools.release_transition import migration_plan,require_migration_review
from tools.prepare_release_review import draft

class SourceProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=read('data/store-detail-additions-20261226.json')
        cls.ev=read('data/purpose-evidence-rules.json')
        cls.snap=read('data/listing-snapshot.json')
        cls.p,cls.detail,cls.outputs,cls.stats=make_projection(cls.snap,cls.ev,cls.raw)
    def test_checked_fact_replacements_not_invented_store_scope(self):
        self.assertEqual(self.stats['membership_observations_rechecked'],334)
        self.assertEqual(self.stats['corporate_facts_narrowed'],212)
        self.assertEqual(self.stats['independent_store_colistings'],65)
        for rec in self.detail['records']:
            for f in rec['fields']:
                if f['source_id']==MEMBER_ID:
                    self.assertEqual(f['scope'],'provider_policy_for_verified_store')
                    self.assertIn('オンライン予約',f['value'])
                    self.assertIn('会員登録',f['value'])
        self.assertTrue(any(s['id']==MEMBER_ID and s['url']==SOURCE['url'] for s in self.detail['sources']))
        self.assertTrue(any(s['id']=='fastgap:k_pet_flow' for s in self.raw['sources']))
    def test_pickup_rechecked_scope_and_provider_vaccine_preserved(self):
        self.assertEqual(self.stats['pickup_observations_rederived'],377)
        self.assertEqual(self.stats['redundant_vaccine_observations_withheld'],25)
        self.assertEqual(self.stats['generic_grooming_observations_withheld'],164)
        from collections import defaultdict
        alternate=defaultdict(list)
        for r in self.detail['records']:
            for f in r['fields']:
                if r['service_id']=='pet_grooming' and f['field']=='bring_items':
                    alternate[r['store_id']].append(f)
                if f['source_id'] in (PICKUP_WASTE_ID,PICKUP_CYCLE_ID,PICKUP_FAQ_ID):
                    self.assertEqual(f['scope'],'chain_policy_for_listed_service')
                    self.assertNotIn('source_line',f)
                    self.assertIn('確認',f['value'])
        original={r['store_id'] for r in self.raw['records'] if r['service_id']=='pet_grooming' and any(f['source_id']=='fastgap:k_pet_flow' and f['field']=='bring_items' for f in r['fields'])}
        reduced={sid for sid in original if not any(f['source_id']=='fastgap:k_pet_flow' for f in alternate[sid])}
        self.assertEqual(len(reduced),25)
        for sid in reduced:
            self.assertTrue(any('ワクチン' in f['value'] and f['scope'].startswith(('store_specific_provider','provider_policy_for_verified_store')) for f in alternate[sid]))
    def test_laser_dated_window_is_explicit_in_public_payload(self):
        windows=self.p['operational_periods']
        self.assertEqual(len(windows),1)
        w=windows[0]
        self.assertEqual(w['store_id'],'kohnan:331')
        self.assertEqual(w['service_id'],'laser_processing')
        self.assertEqual(w['valid_through_jst'],'2026-12-31')
        self.assertEqual(w['scheduled_suspension_from_jst'],'2027-01-01')
        self.assertIsNone(w['resume_date_jst'])
        for mode in ('laser-staff','laser-own-self'):
            r=next(r for r in self.p['results'] if r['store_id']=='kohnan:331' and r['scenario_id']==mode)
            self.assertEqual(r['status'],'documented_fit') # dated historic snapshot
            self.assertEqual(r['routes'][0]['operational_periods'],[w])
    def test_no_api_or_diyclub_dependent_facts(self):
        self.assertEqual(self.stats['api_observations_withheld'],24)
        self.assertEqual(self.stats['api_sources_withheld'],21)
        self.assertEqual(self.stats['dependent_model_observations_withheld'],14)
        self.assertEqual(self.stats['diyclub_observations_withheld'],69)
        self.assertEqual(self.stats['diyclub_sources_withheld'],19)
        for s in self.detail['sources']:
            self.assertFalse(api_source(s))
            self.assertNotIn('dcm-diyclub.com',s['url'])
        for content in self.outputs.values():
            self.assertNotIn('/api/storestock.aspx',content)
        self.assertEqual(len(self.p['stores']),157)
        self.assertEqual(len(self.p['condition_matrix']),1867)
        self.assertEqual(self.detail['camp_pickup_garden_review']['verified_camp_products'],{})
        self.assertEqual(self.detail['special_pickup_receipt_review']['camp_products'],{})
        self.assertEqual(self.detail['farm_model_recycling_review']['farm_products'],{})
        # Historical product-selection grounds must not still generate a fit.
        rows=[x for x in self.p['results'] if x['scenario_id']=='online-pickup']
        for row in rows:
            for route in row['routes']:
                if route['method_id']=='camp-marked':
                    self.assertNotIn(route['status'],QUALIFIED)
        self.assertIn('2027年1月24日',self.detail['camp_pickup_garden_review']['ayagawa_notice']['notice'])
        self.assertNotIn('10商品',self.detail['camp_pickup_garden_review']['ayagawa_notice']['notice'])
    def test_original_unchanged(self):
        self.assertTrue(self.raw['camp_pickup_garden_review']['verified_camp_products'])
        self.assertTrue(any(api_source(r) for r in self.raw['sources']))

class StageMigrationTests(unittest.TestCase):
    def setUp(self):
        self.plan={'baseline':{'paths':['old.html','kept.html'],'sitemap_sha256':'base'},
                   'proposed_paths':['kept.html','new.html'],
                   'staged_retention':{'paths':['old.html','kept.html','new.html'],'temporarily_retained':['old.html']},
                   'withdrawn':[{'path':'old.html','suggested_destination':'new.html#subject'}],'plan_sha256':'plan'}
        self.paths=['old.html','kept.html','new.html']
        today=datetime.now(ZoneInfo('Asia/Tokyo')).date()
        self.review={'mode':'staged_retention','baseline_sha256':'base','plan_sha256':'plan','approved_paths':self.paths,
                     'approved_withdrawals':[],'reviewed_on':today.isoformat(),'review_due':(today+timedelta(days=18)).isoformat(),
                     'withdrawal_decisions':{},'transition_retention_decisions':{'old.html':{'action':'retain_existing_index_temporarily','reason':'Existing search URL; compare activity before permanent migration.'}}}
    def test_stage_keeps_old_without_promoting_new_weak_urls(self):
        require_migration_review(self.plan,self.paths,self.review)
        bad=copy.deepcopy(self.review);bad['transition_retention_decisions']={}
        with self.assertRaises(ValueError):require_migration_review(self.plan,self.paths,bad)
        bad=copy.deepcopy(self.review);bad['review_due']=(datetime.now(ZoneInfo('Asia/Tokyo')).date()+timedelta(days=60)).isoformat()
        with self.assertRaises(ValueError):require_migration_review(self.plan,self.paths,bad)
        bad=copy.deepcopy(self.review);bad['approved_paths']=self.paths+['unreviewed.html']
        with self.assertRaises(ValueError):require_migration_review(self.plan,bad['approved_paths'],bad)
    def test_unsigned_release_packet_is_not_approval(self):
        m={'migration_plan':self.plan,'data_version':'v2','source_rights_inventory':{'source_set_sha256':'s','review_artifact_sha256':'a'}}
        s=draft(m,{'publication_approved':True,'contact_verified':True},'staged_retention')
        self.assertFalse(s['publication_approved'])
        self.assertFalse(s['contact_verified'])
        self.assertIsNone(s['migration_review'])
        self.assertEqual(s['approved_paths'],[])
        self.assertEqual(s['draft_review_packet']['status'],'unsigned_draft')

if __name__=='__main__':unittest.main()

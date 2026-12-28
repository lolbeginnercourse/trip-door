import unittest
from collections import Counter
from tools.expansion_100 import *

class Expansion100Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=load()
        cls.by,cls.ind,cls.reasons,cls.freq,cls.dist,cls.comparisons,cls.review=classify(cls.d)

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

    def test_audit_gate(self):
        self.assertEqual(self.review['S_consolidated'],60)
        self.assertEqual(self.review['A_consolidated'],110)
        self.assertEqual(self.review.get('A_kept',0),0)
        self.assertEqual(self.review['B_kept'],182)
        self.assertEqual(len(self.ind),182)
        for sid,(peer,pairs) in self.comparisons.items():
            for lab,k,a,b,kind in pairs:
                self.assertNotEqual(a['value'],b['value'])
                self.assertIn(k,CONDITION_LABELS)
                self.assertTrue(url_ok(a['url']) and url_ok(b['url']))

    def test_conservative_decision_analysis(self):
        from tools.expansion100_decisions import Analysis,SCENARIOS,stable,wash_estimate,comparable_fee,service_kind
        tm={s['id']:topic_matches(s,verified_services(s)) for s in self.d['stores']}
        a=Analysis(self.d['stores'],tm)
        self.assertGreaterEqual(a.stats['scenario_types'],25)
        self.assertGreater(a.stats['scenario_store_cases'],3000)
        self.assertGreater(a.stats['combination_store_cases'],1500)
        self.assertGreater(a.stats['price_groups'],0)
        for key,rows in a.scenarios.items():
            topic=SCENARIOS[key][0]
            for st,ms in rows:
                for lab,k,r,state in ms:
                    self.assertIn(r,st['services'][lab][k])
                    self.assertTrue(stable(r))
                    self.assertIn(state,('support','limit','both'))
        for pair,ids in a.pairs.items():
            for sid in ids:
                self.assertTrue(any(x!=y for x in tm[sid][pair[0]]['labels'] for y in tm[sid][pair[1]]['labels']))
        for bid,lab,ctx,rows in a.price_groups:
            self.assertTrue(all(a.stores[sid]['brand_id']==bid for sid,r,am in rows))
            self.assertGreater(len({am for sid,r,am in rows}),1)
        self.assertNotEqual(service_kind('pet-groom','セルフウォッシュ'),service_kind('pet-groom','トリミング'))
        self.assertNotEqual(service_kind('tire','タイヤ保管'),service_kind('tire','タイヤ交換'))
        rr=lambda v,**k:dict(value=v,status='確認済み',scope='store_specific',url='https://example.com/source',date='2026-12-28',qualifier='',**k)
        self.assertFalse(comparable_fee(rr('初回30分：495円＋ドリンクバー385円＝880円'),rr('初回30分：880円')))
        self.assertTrue(comparable_fee(rr('1個1日800円（税込）'),rr('1個1日1000円（税込）')))
        self.assertFalse(comparable_fee(rr('1個1日800円（税込）'),rr('1個2日1000円（税込）')))
        self.assertFalse(comparable_fee(rr('1個1日800円（税込）'),rr('1個1日800円（税込）')))
        self.assertEqual(wash_estimate(rr('最初30分550円、延長30分につき330円'))[-1],880)
        self.assertEqual(wash_estimate(rr('基本最初30分550円、会員490円。 以降15分ごと基本220円、会員190円'))[-1],990)
        self.assertIsNone(wash_estimate(rr('最初30分550円、延長料金は別途確認')))
        self.assertTrue(all(stable(r) for st,lab,r,parsed in a.wash))
        # Equal-priority facts must not depend on input/set iteration order:
        # the publication artifact hash must remain reproducible.
        targets={s['id']:'store.html' for s in self.d['stores']}
        tested=0
        for st in self.d['stores']:
            sid=st['id']
            if len({key for key,fact,r in a.facts[sid] if len(a.fact_coverage[fact])==1})<4:
                continue
            expected=a.store_markup(st,targets,lambda r:r['url'])
            a.facts[sid].reverse()
            self.assertEqual(expected,a.store_markup(st,targets,lambda r:r['url']))
            a.facts[sid].reverse()
            tested+=1
            if tested==12:break
        self.assertGreater(tested,0)

    def test_full_parity_profiles_and_independence(self):
        from tools.expansion100_decisions import Analysis,service_kind
        from tools.expansion100_parity import Parity,PET_KEYS
        tm={s['id']:topic_matches(s,verified_services(s)) for s in self.d['stores']}
        a=Analysis(self.d['stores'],tm);p=Parity(self.d['stores'],a)
        self.assertEqual(len(p.profiles),3788)
        self.assertEqual(p.stats['condition_profiles'],2529)
        self.assertEqual(p.stats['direct_profiles'],2530)
        self.assertEqual(p.stats['facility_lead_profiles'],1258)
        self.assertEqual(p.stats['combination_profiles'],577)
        kept,audit=p.independent_gate(self.ind)
        self.assertEqual(len(kept),132)
        self.assertEqual(len(self.ind-kept),50)
        # Editorially structured Komeri Tonami tariff now has two distinct
        # fields but still remains in the dated comparison, not a standalone.
        self.assertEqual(p.stats['dated_topic_consolidated'],22)
        self.assertTrue(all(audit[k]['stable_unique_fields']>=2 or (audit[k]['stable_unique_fields']>=1 and (audit[k]['comparable_price'] or audit[k]['rare_documented_combination'])) for k in kept))
        for sid,prof in p.profiles.items():
            s=p.stores[sid]
            if not prof['direct_labels']:
                self.assertFalse(prof['condition_fields'])
            for lab,n,(q,l) in p.alternatives(s):
                self.assertNotEqual(q['id'],sid)
                self.assertNotEqual(q['address'],s['address'])
                self.assertTrue(area(s['address'])[0] and area(s['address'])[0]==area(q['address'])[0])
                self.assertTrue(l in p.labels[q['id']] and lab in p.labels[sid])
        self.assertEqual(len(PET_KEYS),8)
        self.assertEqual(len(p.legacy['stores']),157)
        self.assertGreaterEqual(len(a.scenarios),70)
        self.assertTrue(a.scenarios['hotel-first-no-trial'])
        self.assertTrue(a.scenarios['hotel-eight-nights'])
        self.assertTrue(a.scenarios['hotel-staff-24h'])
        # Online booking cannot be classified as excluded from ID check-in
        # or an initial in-person identification requirement alone.
        self.assertFalse(a.scenarios['hotel-new-online'])
        self.assertTrue(a.scenarios['hotel-initial-id'])

    def test_precise_pet_search_does_not_mix_plans(self):
        from tools.expansion100_topics import search_conditions
        def row(v,field='eligible_user'):
            return dict(value=v,status='条件付き',scope='store_specific',url='https://example.com',date='2026-12-28',qualifier='対象プラン限定')
        st={'name':'店','services':{'ペットホテル':{'eligible_user':[row('犬・猫の預かり。')],'fee':[row('小型犬1泊2日3000円')]}}}
        c,ev=search_conditions(st,['ペットホテル'])
        self.assertNotEqual(c['catNight'],'yes')
        st['services']['ペットホテル']['fee']=[row('猫用1泊2日3500円')]
        c,ev=search_conditions(st,['ペットホテル'])
        self.assertEqual(c['catNight'],'yes')
        self.assertIn('対象プラン限定',ev['catNight']['value'])
        st['services']['ペットホテル']['procedure']=[row('初回は身分証明書提示。')]
        c,_=search_conditions(st,['ペットホテル'])
        self.assertEqual(c['firstOnline'],'unknown')
        st['services']['ペットホテル']['prohibited']=[row('8泊以上不可。')]
        c,_=search_conditions(st,['ペットホテル'])
        self.assertEqual(c['eightNights'],'no')

    def test_quality_comparisons_and_numeric_scope(self):
        from tools.expansion100_quality import fuel_tariffs,course_records
        from tools.expansion100_topics import numeric_limits,geo
        tariffs=fuel_tariffs(self.d['stores']);courses=course_records(self.d['stores'])
        self.assertEqual(len(tariffs),84);self.assertEqual(len(courses),12)
        self.assertTrue(all(z and date and cans>0 and order>0 for s,r,z,date,cans,order,fixed in tariffs))
        self.assertEqual(set(geo()['city_candidates']['府中市']),{'東京都','広島県'})
        self.assertEqual(set(geo()['city_candidates']['伊達市']),{'北海道','福島県'})
        self.assertNotIn('府中市',geo()['cities'])
        st=next(s for s in self.d['stores'] if any('レンタル期間は7日間まで' in r['value'] for f in s['services'].get('工具・機械レンタル',{}).values() for r in f))
        lim=numeric_limits(st,['工具・機械レンタル'])
        self.assertEqual(lim['toolDays']['max'],7)
        self.assertIn('7日',lim['toolDays']['value'])

    def test_exact_shared_scope(self):
        groups,mapping,removed,unique=common_pool(self.d)
        self.assertGreater(removed,40000)
        self.assertGreater(unique,800)
        byid={s['id']:s for s in self.d['stores']}
        for bid,entries in groups.items():
            for aid,ids,rows in entries:
                self.assertGreaterEqual(len(ids),5)
                for key,r in rows:
                    _,lab,k,*unused=key
                    for sid in ids:
                        s=byid[sid]
                        self.assertEqual(s['brand_id'],bid)
                        self.assertTrue(any(common_key(s,lab,k,q)==key for q in s['services'][lab][k]))
                        self.assertIn((sid,key),mapping)
        self.assertEqual(len(mapping)-unique,removed)

    def test_verified_region_mapping(self):
        from tools.expansion100_topics import area,geo
        self.assertEqual(area('〒144-0041東京都大田区羽田空港3-4-2'),('東京都','大田区'))
        self.assertEqual(area('京都市下京区東塩小路町717-2 JTB京都駅前1階'),('京都府','京都市'))
        self.assertEqual(sum(geo()['counts'].values()),3788)
        self.assertEqual(geo()['counts']['未分類'],18)
        for s in self.d['stores']:
            if s['address'].startswith('東京都') or '東京都' in s['address'][:16]:
                self.assertNotEqual(area(s['address'])[0],'京都府')

    def test_nonlocal_policy_is_not_standalone_source(self):
        d=dict(id='a',name='店',address='住所',services={'x':{'reservation':[dict(status='条件付き',scope='chain_policy_for_listed_service',value='予約可',qualifier='')]}})
        self.assertEqual(useful_traits(d),set())
        self.assertEqual(verified_services(d),set())

if __name__=='__main__':unittest.main()

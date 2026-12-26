import json,re,unittest,subprocess,shutil,contextlib,io
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import defaultdict,deque
from urllib.parse import urljoin,urlsplit
from tools.build_public import build,verify,LinkCheck,DOMAIN,storefile,purposefile
from tools.build_purpose_analysis import QUALIFIED, read
from tools.purpose_artifact import PURPOSE_JSON, PURPOSE_GZIP, purpose_bytes
from tools.supplemental_analysis import hours_review,price_groups
ROOT=Path(__file__).resolve().parents[1]
class PublicBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory();cls.out=Path(cls.temp.name)/'site';cls.manifest=build(cls.out)
        cls.p=read('data/purpose-analysis.json');cls.d=read('data/store-detail-additions-20261226.json')
        cls.rows={(r['scenario_id'],r['store_id']):r for r in cls.p['results']}
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_full_build_link_and_metadata(self):
        with contextlib.redirect_stdout(io.StringIO()):verify(self.out)
        self.assertEqual(len(list(self.out.rglob('*.html'))),340)
        self.assertEqual(len(self.manifest['approved_pages']),0)
        self.assertFalse((self.out/'sitemap.xml').exists())
    def test_meta_description_dedup_and_original_retention(self):
        from tools.build_public import head,meta_descriptions
        sample='<html><head><title>Test</title><meta content="specific &amp; useful" name="description"/><meta name="description" content="duplicate"></head><body></body></html>'
        self.assertEqual([v for _,v in meta_descriptions(head(sample,'test.html'))],['specific & useful'])
        descriptions=[]
        for f in self.out.rglob('*.html'):
            values=meta_descriptions(f.read_text())
            self.assertEqual(len(values),1,f)
            descriptions.append(values[0][1])
        self.assertEqual(len(descriptions),len(set(descriptions)))
        for name in ('index.html','method.html','photo-report.html','topics/wood.html'):
            self.assertEqual(meta_descriptions((self.out/name).read_text())[0][1],meta_descriptions((ROOT/name).read_text())[0][1],name)
    def test_editorial_policy_and_distinct_article_editor(self):
        from tools.build_public import JSONLD,POLICY_URL,OPERATOR_ID
        articles=[]
        for f in self.out.rglob('*.html'):
            text=f.read_text()
            for m in JSONLD.finditer(text):
                data=json.loads(m[2]);nodes=data if isinstance(data,list) else data.get('@graph',[data])
                for n in nodes:
                    if n.get('@type') in ('WebPage','AboutPage','Article','Dataset','WebSite','Person'):
                        self.assertEqual(n['publishingPrinciples'],POLICY_URL,f)
                    if n.get('@type')=='Article':
                        articles.append(f)
                        self.assertEqual(n['editor']['@id'],OPERATOR_ID,f)
                        self.assertNotIn('author',n)
                        self.assertIn('class="editorial-byline"',text)
                        self.assertIn('個別の執筆者・現地調査者を示すものではありません',text)
        self.assertEqual(len(articles),9)
        operator=(self.out/'operator.html').read_text()
        self.assertIn('id="operator"',operator)
        self.assertIn('id="data-use"',operator)
        self.assertIn('新たな利用許諾を付与するものではありません',operator)
    def test_current_and_historical_methods_differentiated(self):
        old=(self.out/'method.html').read_text()
        self.assertIn('12月20日基準の6テーマ・旧版サービス調査',old)
        self.assertIn('href="method-current.html"',old)
        current=(self.out/'method-current.html').read_text()
        self.assertIn('個々の根拠の取得日・適用日は別途記録',current)
        self.assertIn('operator.html#data-use',current)
        operator=(self.out/'operator.html').read_text()
        self.assertIn('href="method-current.html">現在の店舗調査方法',operator)
        self.assertIn('href="method.html#method">12月20日版サービス調査方法',operator)
    def test_operator_transparency_and_contact_status(self):
        from html.parser import HTMLParser
        with open(self.out/'operator.html',encoding='utf-8') as f:body=f.read()
        for token in ('山田亜紀','個人運営の独立系情報メディア','情報の確認状態','AI技術・自動化技術の活用','お問い合わせフォームは準備中です。','現在はこのサイトからお問い合わせを送信できません。'):
            self.assertIn(token,body)
        data=json.loads(re.search(r'<script type="application/ld\+json">\s*(.*?)\s*</script>',body,re.S).group(1))
        graph={x['@type']:x for x in data['@graph']}
        self.assertEqual(graph['Person']['name'],'山田亜紀')
        self.assertEqual(graph['AboutPage']['mainEntity']['@id'],graph['Person']['@id'])
        self.assertEqual(graph['WebSite']['publisher']['@id'],graph['Person']['@id'])
        self.assertNotIn('<form',body)
        for f in self.out.rglob('*.html'):
            if f.name=='operator.html':continue
            page=f.read_text()
            self.assertIn('運営・編集責任者：山田亜紀',page)
            self.assertIn('operator.html#contact',page)
        for f in ('method.html','method-current.html','index.html'):
            self.assertIn('準備中' if f!='method-current.html' else '設定待ち',(self.out/f).read_text())
            self.assertNotIn('運営者情報・訂正窓口は未掲載',(self.out/f).read_text())
        self.assertEqual(read('tools/publication-settings.json')['operator_name'],'山田亜紀')
        self.assertFalse(read('tools/publication-settings.json')['publication_approved'])
        self.assertFalse(read('tools/publication-settings.json')['correction_contact_url'])
    def test_operator_coverage_matches_live_data(self):
        from tools.condition_gap_queue import summarize
        coverage,_=summarize(self.p)
        counts=coverage['scope_counts']
        rendered=(self.out/'operator.html').read_text()
        for number in (len(self.p['stores']),len(self.p['condition_matrix']),coverage['total_cells'],coverage['total_cells']-counts['no_evidence'],counts['individual_scope_evidence'],counts['limited_common_or_other_evidence'],counts['fee_marker_only'],counts['no_evidence']):
            self.assertIn(f'{number:,}',rendered)
        self.assertIn('data/condition-coverage-summary.json',rendered)
        self.assertIn('全店舗を代表する標本ではなく',rendered)
        self.assertIn('データ連動',rendered)
        self.assertNotIn('operator-coverage:start',rendered)
        self.assertEqual(json.loads((self.out/'data/condition-coverage-summary.json').read_text()),coverage)
    def test_all_pages_consistent_publisher_and_real_dates(self):
        from tools.build_public import JSONLD,OPERATOR_ID,WEBSITE_ID
        page_types={'WebPage','AboutPage','ContactPage','ProfilePage'}
        for f in self.out.rglob('*.html'):
            nodes=[]
            for m in JSONLD.finditer(f.read_text()):
                x=json.loads(m[2]);nodes.extend(x if isinstance(x,list) else x.get('@graph',[x]))
            page=[n for n in nodes if n.get('@type') in page_types]
            self.assertEqual(len(page),1,f)
            pub=page[0]['publisher']
            self.assertEqual(pub['@id'],OPERATOR_ID,f)
            self.assertEqual(pub['name'],'山田亜紀',f)
            self.assertEqual(page[0]['isPartOf']['@id'],WEBSITE_ID,f)
            for n in nodes:
                if n.get('@type') in ('Article','Dataset'):
                    self.assertEqual(n['publisher']['@id'],OPERATOR_ID)
                    self.assertNotIn('author',n) # editorial responsibility != authorship
        o=next(n for m in JSONLD.finditer((self.out/'operator.html').read_text()) for n in json.loads(m[2]).get('@graph',[]) if n.get('@type')=='AboutPage')
        self.assertEqual(o['dateCreated'],'2026-12-27')
        self.assertEqual(o['dateModified'],'2026-12-27')
        self.assertNotIn('datePublished',o)
        for f in ('store-dcm-02_4507.html','purpose-tire-carry15.html'):
            web=next(n for m in JSONLD.finditer((self.out/f).read_text()) for n in json.loads(m[2]).get('@graph',[]) if n.get('@type')=='WebPage')
            self.assertEqual(web['dateModified'],'2026-12-26')
    def test_privacy_notice_does_not_claim_approved_contact(self):
        privacy=(self.out/'privacy.html').read_text()
        self.assertIn('正式なポリシーとしての承認',privacy)
        self.assertIn('未設定',privacy)
        self.assertNotIn('<form',privacy)
        self.assertIn('プライバシー・利用者データの取り扱い',privacy)
        self.assertIn('href="privacy.html"',(self.out/'operator.html').read_text())
        self.assertIn('href="../privacy.html"',(self.out/'topics/photo.html').read_text())
        self.assertFalse(read('tools/publication-settings.json')['privacy_policy_url'])
        self.assertFalse(read('tools/publication-settings.json')['publication_approved'])
        self.assertFalse((self.out/'sitemap.xml').exists())
    def test_evidence_slices_preserve_matrix_and_raw_records(self):
        import hashlib
        m=json.loads((self.out/'data/evidence-slices.json').read_text())
        self.assertEqual(m['data_version'],self.p['data_version'])
        self.assertEqual(len(m['records']),221)
        self.assertEqual(sum(x['kind']=='stores' for x in m['records']),157)
        self.assertEqual(sum(x['kind']=='purposes' for x in m['records']),64)
        for r in m['records']:
            data=(self.out/r['path']).read_bytes()
            self.assertEqual(len(data),r['bytes']);self.assertEqual(hashlib.sha256(data).hexdigest(),r['sha256'])
            x=json.loads(data);self.assertEqual(x['data_version'],self.p['data_version'])
        for sid in self.p['stores']:
            name=storefile(sid)
            x=json.loads((self.out/'data/stores'/name.replace('.html','.json')).read_text())
            self.assertEqual(x['condition_matrix'],[r for r in self.p['condition_matrix'] if r['store_id']==sid])
            self.assertEqual(x['raw_detail_records'],[r for r in self.d['records'] if r['store_id']==sid])
            self.assertIn('data/stores/',(self.out/name).read_text())
        for key in self.p['scenarios']:
            x=json.loads((self.out/'data/purposes'/purposefile(key).replace('.html','.json')).read_text())
            self.assertEqual(x['results'],[r for r in self.p['results'] if r['scenario_id']==key])
        self.assertLess((self.out/'store-dcm-03_3006.html').stat().st_size,200000)
    def test_balanced_gap_queue_is_lossless_and_covers_all_stores(self):
        from tools.condition_gap_queue import balanced_queue,summarize
        cov,q=summarize(self.p);balanced=balanced_queue(q)
        key=lambda r:(r['store_id'],r['service_id'],r['field'])
        self.assertEqual(set(map(key,q)),set(map(key,balanced)))
        self.assertEqual(len(balanced),cov['scope_counts']['no_evidence'])
        self.assertEqual([r['priority'] for r in balanced],sorted(r['priority'] for r in balanced))
        first=[r for r in balanced if r['priority']==0]
        active={r['store_id'] for r in first}
        self.assertEqual(len(set(r['store_id'] for r in first[:len(active)])),len(active))
    def test_direct_additional_gift_wrapping(self):
        body=(self.out/purposefile('plant-wrap')).read_text()
        self.assertIn('個店公式の追加サービス（固定集計外）',body)
        self.assertIn('税込300円から',body)
        self.assertIn('電話受付不可',body)
        self.assertIn('https://gardens.hc-kohnan.com/service/',body)
        self.assertIn('data/stores/store-kohnan-804.json',(self.out/storefile('kohnan:804')).read_text())
    def test_public_purpose_json_exact_and_archive_not_exposed(self):
        self.assertEqual((self.out/PURPOSE_JSON).read_bytes(),purpose_bytes(ROOT))
        self.assertFalse((self.out/PURPOSE_GZIP).exists())
        data=json.loads((self.out/PURPOSE_JSON).read_bytes())
        self.assertEqual(data,self.p)
        self.assertEqual(len(data['condition_matrix']),1867)
        self.assertEqual(len(data['results']),8792)
    def test_all_current_pages_reachable(self):
        seen={'index.html'};queue=deque(seen)
        while queue:
            f=queue.popleft();parser=LinkCheck();parser.feed((self.out/f).read_text())
            for link in parser.links:
                u=urlsplit(urljoin(DOMAIN+f,link));target=u.path.lstrip('/') or 'index.html'
                if u.hostname=='mainitiworakunisuru.com' and target.endswith('.html') and target not in seen:
                    seen.add(target);queue.append(target)
        self.assertTrue({storefile(i) for i in self.p['stores']}<=seen)
        self.assertTrue({purposefile(i) for i in [*self.p['scenarios'],*self.p['condition_questions']]}<=seen)
        self.assertTrue({x.relative_to(self.out).as_posix() for x in self.out.glob('facility-analysis-*-service-*.html')}<=seen)
    def test_candidates_are_not_listing_only(self):
        for row in self.rows.values():
            self.assertFalse(row['sole_positive_in_selected_prefecture'] and row['status'] not in QUALIFIED)
            for x in row['same_prefecture_candidates']:self.assertIn(x['status'],QUALIFIED)
            for x in row['same_prefecture_research_leads']:self.assertEqual(x['status'],'listing_only')
        for q in ('own-wood','own-hemming','wood-steel'):
            self.assertFalse(any(r['same_prefecture_candidates'] for (key,_),r in self.rows.items() if key==q))
        r=self.rows['pet-overnight','dcm:12_0487'];self.assertEqual(r['status'],'conditional_candidate')
        self.assertTrue(any('provider-extra:inagi' in x.get('specific_source_ids',[]) for x in r['routes']))
        self.assertEqual(self.rows['bicycle-share','kohnan:831']['status'],'listing_only')
    def test_dates_and_service_scope(self):
        hours=hours_review(self.d);self.assertEqual(len(hours),157)
        self.assertEqual(sum(h['not_recurring'] for h in hours.values()),114)
        for dt in ('2027-01-02','2027-01-03'):
            x=next(x for x in hours['dcm:02_4563']['dated_exceptions'] if x['date']==dt)
            self.assertIn('10:00～18:00',x['store_statement']);self.assertEqual(x['department_note'],'セキュリティーセンター休業')
        camp=hours['kohnan:691'];self.assertIsNone(camp['valid_until']);self.assertIn('翌週へ転用しない',camp['scope']);self.assertFalse(camp['dated_exceptions'])
    def test_honest_supplemental(self):
        d=read('data/supplemental-store-facts-20261226.json');self.assertEqual(len(d['camp_contacts']),8)
        self.assertEqual(len(d['specialty_facilities']),7)
        self.assertEqual(d['sources']['camp-closure-cached']['status'],'historical_search_cache_direct_404')
        text=(self.out/storefile('kohnan:571')).read_text()
        self.assertIn('原ページ直接取得は404',text);self.assertIn('一般修理の候補には含めません',text)
    def test_separate_tenant_desk_discovery(self):
        data=read('data/supplemental-store-facts-20261226.json')
        matrix={(r['store_id'],r['service_id']) for r in self.p['condition_matrix']}
        index=json.loads((self.out/'data/facility-search-index.json').read_text())
        for sid,provider,hours in [('kohnan:279','ミスターミニット','14:00〜16:30'),('kohnan:168','プラスワン','月曜・火曜定休')]:
            self.assertNotIn((sid,'key_making'),matrix)
            r=data['new_provider_leads'][sid]
            self.assertEqual(r['scope'],'separate_provider_verified_listing_not_matrix')
            self.assertIn('合鍵作成',r['listed_services'])
            body=(self.out/storefile(sid)).read_text()
            for token in (provider,hours,'上記17項目集計・比較候補には含めない','受付や作業完了を保証しない','本体店舗の照合根拠'):
                self.assertIn(token,body)
            hit=next(x for x in index if x['path']==storefile(sid))
            self.assertIn('合カギ',hit['keywords'])
            self.assertIn('本体の条件集計外',hit['summary'])
        self.assertNotIn('kohnan:450',data['new_provider_leads'])
        self.assertEqual(data['new_provider_leads']['kohnan:279']['excluded_match_source'],'tenant-host-450')
    def test_specialty_counter_purpose_is_separate_from_host(self):
        data=read('data/supplemental-store-facts-20261226.json')
        self.assertIn('880円〜',data['new_provider_leads']['kohnan:234']['service_evidence']['duplicate-key'][0]['fact'])
        for purpose in ('duplicate-key','shoe','battery'):
            text=(self.out/purposefile(purpose)).read_text()
            self.assertIn('店舗本体とは別の専門窓口',text)
            self.assertIn('既存157店×目的の本体条件集計外',text)
        self.assertIn('880円〜',(self.out/purposefile('duplicate-key')).read_text())
        self.assertIn('平均約5分',(self.out/purposefile('duplicate-key')).read_text())
        self.assertTrue(all(x['status'] not in QUALIFIED for x in self.p['results'] if x['scenario_id']=='duplicate-key'))
        rows=json.loads((self.out/'data/facility-search-index.json').read_text())
        self.assertEqual(next(r for r in rows if r.get('storeId')=='kohnan:234')['tenantOutcomes']['duplicate-key']['status'],'tenant_listing')
    def test_plus_one_owned_specialty_desk_and_online_holidays(self):
        data=read('data/supplemental-store-facts-20261226.json')
        r=data['new_provider_leads']['kohnan:234']
        self.assertEqual(r['scope'],'chain_operated_specialty_desk_not_matrix')
        self.assertNotIn('kohnan:217',data['new_provider_leads'])
        self.assertNotIn('kohnan:156',data['new_provider_leads'])
        text=(self.out/storefile('kohnan:234')).read_text()
        self.assertIn('コーナン商事運営',text)
        self.assertIn('運営主体の公式確認',text)
        self.assertIn('上記17項目集計・比較候補には含めない',text)
        text=(self.out/purposefile('online-pickup')).read_text()
        self.assertIn('2027/1/4休止',text)
        self.assertIn('一律停止する意味ではない',text)
    def test_compact_condition_hub_preserves_legacy_fragments(self):
        source=(ROOT/'facility-store-specific-conditions.html').read_text()
        hub=(self.out/'facility-store-specific-conditions.html').read_text()
        import re
        original=re.findall(r'\bid="([^"]+)"',source)
        actual=set(re.findall(r'\bid="([^"]+)"',hub))
        self.assertTrue(set(original)<=actual)
        self.assertIn('location.replace',hub)
        self.assertIn('document.getElementById(h)',hub)
        self.assertIn('href="store-dcm-01_0208.html"',hub)
        self.assertIn('id="dcm:01_0208--bike_repair"',hub)
        self.assertIn('id="dcm:01_0208--bike_repair"',(self.out/'store-dcm-01_0208.html').read_text())
        self.assertIn('facility-price-label-comparison.html#all-price-examples',hub)
        price=(self.out/'facility-price-label-comparison.html').read_text()
        self.assertIn('id="all-price-examples"',price)
        raw=source.split('<h2>店舗別の公開料金例：ペットホテル・トリミング・一時預かり</h2>',1)[1].split('<h2>店舗ごとの根拠</h2>',1)[0]
        moved=price.split('id="all-price-examples"',1)[1]
        self.assertEqual(raw.count('<tr><td>'),moved.count('<tr><td>'))
        self.assertIn('href="store-dcm-03_3208.html"',moved)

    def test_price_labels_not_total_or_cross_region(self):
        groups=price_groups(self.d,self.p['stores']);self.assertEqual(len(groups),14)
        for g in groups:
            self.assertGreater(g['published_label_difference_yen'],0)
            self.assertTrue(all(self.p['stores'][x['store_id']]['prefecture_code']==g['prefecture_code'] and x['unit']==g['unit'] and x['tax']==g['tax'] and x['label']==g['label'] and not x['lower_bound'] for x in g['entries']))
            self.assertIn('支払総額',g['scope'])
    def test_split_sizes_addresses_canonical_and_archive(self):
        for file,limit in [('facility-purpose-analysis.html',70000),('facility-purpose-store-matrix.html',65000),('facility-store-specific-conditions.html',200000)]:
            self.assertLess((self.out/file).stat().st_size,limit)
        for i,st in self.p['stores'].items():
            text=(self.out/storefile(i)).read_text();self.assertIn(st['address'],text);self.assertIn('application/ld+json',text)
        for chain,expected in [('dcm','33/43'),('kohnan','87/114')]:
            text=(self.out/f'facility-analysis-{chain}-service-pet_hotel.html').read_text();self.assertIn(expected,text);self.assertIn('旧版',text)
    @unittest.skipUnless(shutil.which('node'),'Node unavailable')
    def test_search_examples(self):
        code="""const s=require('./tools/facility-search.js'),rows=require(process.argv[1]);for(const [q,path] of [["コーナン福知山",null],["15インチタイヤ","purpose-tire-carry15.html"],["大阪でペットホテル",null],["DCMなんば","store-dcm-02_4563.html"],["ＣＡＭＰ ＤＥＰＯＴ 大和","store-kohnan-691.html"],["自転車修理",null]]){const r=s.find(rows,q);if(!r.length||path&&!r.some(e=>e.path===path))throw Error(q);}if(s.find(rows,"絶対存在しない施設XYZ").length)throw Error("false positive");"""
        subprocess.run(['node','-e',code,str(self.out/'data/facility-search-index.json')],cwd=ROOT,check=True)
    @unittest.skipUnless(shutil.which('node'),'Node unavailable')
    def test_search_uses_each_purpose_and_exact_geography(self):
        code="""const assert=require('assert'),s=require('./tools/facility-search.js'),rows=require(process.argv[1]);
        const stores=rows.filter(x=>x.type==='店舗');assert.equal(stores.length,157);assert(stores.every(x=>Object.keys(x.outcomes).length===64));
        const a=s.analyze(rows,'木材 持ち込み');assert.equal(a.purposeId,'own-wood');assert.equal(a.positiveCount,0);assert.equal(a.counts.condition_excluded,141);assert(a.hits.filter(x=>x.type==='店舗').every(x=>x.status==='condition_excluded'));
        const b=s.analyze(rows,'大阪市 ペットホテル');assert.equal(b.positiveCount,7);assert(b.hits.filter(x=>x.type==='店舗').every(x=>x.municipality.startsWith('大阪市')));
        const c=s.analyze(rows,'鳥取 木材カット');assert.equal(c.selectedRegionCount,0);assert(!c.hits.some(x=>x.type==='店舗'));
        const d=s.analyze(rows,'東京都内で猫を一泊預けたい');assert.equal(d.purposeId,'hotel_cat');assert(d.hits.filter(x=>x.type==='店舗').every(x=>x.prefecture==='東京都'));assert.equal(d.positiveCount,1);
        const e=s.analyze(rows,'京都府福知山市で木材を持ち込んで切ってもらいたい');assert.equal(e.purposeId,'own-wood');assert.equal(e.selectedRegionCount,1);assert.equal(e.positiveCount,0);
        const f=s.analyze(rows,'京都府のコーナン 福知山');assert.equal(f.hits.length,1);assert(f.hits[0].chain==='kohnan'&&f.hits[0].municipality==='福知山市');
        for(const q of ['大阪 ペットホテル 当日','ペットホテル 予約不要','木材カット 無料','猫を2泊預けたい']){const z=s.analyze(rows,q);assert(!z.hits.some(x=>s.positive.has(x.status)),q);}
        assert(s.find(rows,'千代田区 ペットホテル').length===0);assert(s.find(rows,'東京都千代田区で猫を一泊預けたい').length===0);
        assert(s.find(rows,'鳥取').length===0);assert(s.find(rows,'コーナン').every(x=>x.chain==='kohnan'));assert(s.find(rows,'DCM').every(x=>x.chain==='dcm'));
        assert(s.find(rows,'自転車 パンク修理').some(x=>x.status==='listing_match'));
        const wrap=s.analyze(rows,'大阪市 植物 ラッピング');assert.equal(wrap.purposeId,'plant-wrap');assert(wrap.hits.some(x=>x.status==='direct_additional'&&x.title.includes('うめきた')));
        const key=s.analyze(rows,'合鍵');assert.equal(key.positiveCount,0);assert.equal(key.counts.tenant_listing,3);assert.equal(key.hits.filter(x=>x.status==='tenant_listing').length,3);
        """
        subprocess.run(['node','-e',code,str(self.out/'data/facility-search-index.json')],cwd=ROOT,check=True)
        top=(self.out/'index.html').read_text()
        self.assertIn('action="facility-search.html" method="get"',top)
        self.assertIn('name="q"',top)
        self.assertIn('primary-facility-search',top)
        self.assertIn('facility-search.html#q=',(self.out/'site.js').read_text())
        self.assertIn('URLのフラグメント',(self.out/'privacy.html').read_text())
        self.assertIn('選定店舗',top)
        self.assertNotIn('調査データ / DEMO',top)
        search=(self.out/'facility-search.html').read_text()
        for token in ('facility-result-filter','facility-prev','facility-next','条件不一致'):
            self.assertIn(token,search)
    @unittest.skipUnless(shutil.which('node'),'Node unavailable')
    def test_facility_search_condition_regressions(self):
        subprocess.run(['node','tools/test_facility_search_conditions.js',str(self.out/'data/facility-search-index.json')],cwd=ROOT,check=True)
    def test_benchmark_manual_assertions(self):
        cases=read('tools/facility-answer-benchmark.json')
        self.assertGreaterEqual(len(cases['manual_cases']),16)
        for c in cases['manual_cases']:
            if 'scenario_id' in c:
                self.assertEqual(self.rows[c['scenario_id'],c['store_id']]['status'],c['expected_status'],c['query'])
            if 'required_text' in c:
                body=(self.out/c['page']).read_text()
                for token in c['required_text']:self.assertIn(token,body,c['query'])
if __name__=='__main__':unittest.main()

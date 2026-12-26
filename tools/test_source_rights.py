import json, csv, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.source_rights import inventory, require_review

class SourceRightsTests(unittest.TestCase):
    def test_source_urls_have_exact_csv_cells_and_html_unescaping(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'sample.html').write_text('<a href="https://example.test/info?a=1&amp;b=2#page">根拠</a>')
            with (p/'source.csv').open('w',newline='') as f:
                csv.writer(f).writerows([['url','description'],['https://example.test/a','説明, 2026-12-26']])
            (p/'source.json').write_text(json.dumps({'source_url':'https://example.test/a','other':'https://example.test/b'}))
            inv=inventory(p)
            self.assertEqual(inv['hosts']['example.test']['urls'],['https://example.test/a','https://example.test/b','https://example.test/info?a=1&b=2'])
            self.assertEqual(inv['url_count'],3)
            self.assertEqual(inv['hosts']['example.test']['review_status'],'unreviewed')
            with self.assertRaises(ValueError):require_review(inv,None)
            review={'source_set_sha256':inv['source_set_sha256'],'review_artifact_sha256':inv['review_artifact_sha256'],
                    'hosts':{'example.test':{'url_set_sha256':inv['hosts']['example.test']['url_set_sha256'],
                        'review_status':'approved','reviewed_by':'TEST ONLY','reviewed_on':'TEST ONLY','basis':'TEST ONLY','permitted_scope':'TEST ONLY'}}}
            require_review(inv,review)
            (p/'sample.html').write_text('<a href="https://example.test/info?a=1&amp;b=2#page">異なる内容</a>')
            changed=inventory(p)
            self.assertEqual(changed['source_set_sha256'],inv['source_set_sha256'])
            self.assertNotEqual(changed['review_artifact_sha256'],inv['review_artifact_sha256'])
            with self.assertRaises(ValueError):require_review(changed,review)

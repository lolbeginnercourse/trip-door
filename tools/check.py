"""Run from the repository root with Python 3.10+."""
import csv
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
if __package__:
    from .purpose_artifact import PURPOSE_JSON, purpose_bytes
else:
    from purpose_artifact import PURPOSE_JSON, purpose_bytes

BASE = 'https://mainitiworakunisuru.com/'
ids = {}
links = []
errors = set()


class Page(HTMLParser):
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            if a['id'] in ids[path]:
                errors.add(('duplicate', path, a['id']))
            ids[path].add(a['id'])
        for key in ('href', 'src', 'action'):
            if a.get(key):
                links.append((path, a[key]))


for file in Path('.').rglob('*.html'):
    if '.git' in file.parts:
        continue
    path = file.as_posix()
    ids[path] = set()
    Page().feed(file.read_text())

with open('data/citation-benchmark.csv', newline='') as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == len({r['id'] for r in rows}) == 39
for r in rows:
    assert r['target_path'].partition('#')[2]
    links.append(('index.html', r['target_path']))

for source, link in links:
    url = urlsplit(urljoin(BASE + source, link))
    if url.hostname != urlsplit(BASE).hostname:
        continue
    target = unquote(url.path.lstrip('/')) or 'index.html'
    # The full JSON is a build output; validate its tracked gzip equivalent
    # even when a clean checkout has not materialized the local raw copy.
    exists=bool(purpose_bytes(Path('.'))) if target==PURPOSE_JSON else Path(target).is_file()
    if not exists or (url.fragment and unquote(url.fragment) not in ids.get(target, set())):
        errors.add((source, link))
print(len(ids), 'pages', len(links), 'references', len(errors), 'errors')
for issue in sorted(errors)[:30]:
    print(issue)
if errors:
    raise SystemExit(1)

import json
from html import unescape
import re

# Negative cases exercise qualifications that a price alone cannot establish.
terms = {
    'trap-03': ['会員', '追加料金', '最安', '受け付けません'],
    'trap-04': ['1,100円', '5,500円', '文字刺繍', 'ロゴ'],
    'trap-07': ['全国市場の比率ではない'],
    'V5-NEG-01': ['1,650円', '5,600円', '3,950円', '解像度'],
    'V5-NEG-02': ['割引', '1万円以上', '1,200円', '送料'],
    'V5-NEG-03': ['17,500円', '送料', '返却', '追加作業'],
    'V5-NEG-04': ['ペリエ千葉店', 'フルルガー', '対象外'],
}
for row in rows:
    file, anchor = row['target_path'].split('#')
    body = Path(file).read_text().split(f'id="{anchor}"', 1)[1]
    body = body.split('</section>')[0].split('<div class="scenario"')[0]
    for term in terms.get(row['id'], [row['expected_answer']]):
        assert term in unescape(re.sub('<[^>]*>', '', body)), (row['id'], term)

for chain, size in [('dcm', 43), ('kohnan', 114)]:
    data = json.loads(Path(f'facility-analysis-{chain}-search.json').read_text())
    stores = {s['store_id']: s for s in data['stores']}
    assert len(stores) == len(data['stores']) == data['store_count'] == size
pending = {i for i, s in stores.items() if s['service_list_status'] == 'unknown'}
with open('data/kohnan-review.csv') as stream:
    review = list(csv.DictReader(stream))
assert len(pending) == 15 and pending == {s['store_id'] for s in review}
assert len({s['store_id'] for s in review if s['status'] == 'listed'}) == 12
assert sum(bool(s['service']) for s in review) == 140
for s in review:
    assert s['url'] == stores[s['store_id']]['source_url']
    assert bool(s['service']) == (s['status'] == 'listed')

# Keep the dated follow-up separate from every generated baseline.
import hashlib
manifest = json.loads(Path('facility-analysis-pages-manifest.json').read_text())
assert all(Path(name).is_file() for name in manifest['pages'])
for chain in ('dcm', 'kohnan'):
    baseline = json.loads(Path(f'facility-analysis-{chain}.json').read_text())
    provenance = baseline['provenance']
    assert hashlib.sha256(Path(provenance['source_file']).read_bytes()).hexdigest() == provenance['source_sha256']
    search = json.loads(Path(f'facility-analysis-{chain}-search.json').read_text())
    assert provenance['data_version'] == search['data_version']
    def statuses(dataset):
        return {s['store_id']: s['service_list_status'] for s in dataset['stores']}
    assert statuses(baseline) == statuses(search)
    coverage = baseline['aggregates']['service_list_coverage']['total']
    assert coverage['service_list_rows'] == list(statuses(search).values()).count('listed')
print(len(manifest['pages']), 'manifest entries checked')

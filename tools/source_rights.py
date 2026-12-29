"""Inventory of outbound references, not a finding of ownership or permission.
Never infer a licence from access, URL, robots.txt, or editorial paraphrasing.
Private review artifact: a reviewer must inspect use/terms for the exact source set.
"""
import hashlib, json, re, csv, io
from collections import defaultdict
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit

URL = re.compile(r'https?://[^\s"<>\\,。；、」『』〈〉（）]+')
OWN = {'mainitiworakunisuru.com','www.mainitiworakunisuru.com','schema.org'}
POLICY = {
    'www.dcm-hc.co.jp': ('https://www.dcm-hc.co.jp/terms/', '引用掲載時の連絡・無許可複製等に関する規約。適用範囲要確認。'),
    'www.kohnan-eshop.com': ('https://www.kohnan-eshop.com/shop/pages/kiyaku.aspx','私的利用以外の情報利用に関する制限。適用範囲要確認。'),
    'dcm-diyclub.com': ('https://dcm-diyclub.com/kiyaku','商業目的でのサービス利用に関する禁止条項。適用範囲要確認。'),
    'contents.kohnan-eshop.com': ('https://contents.kohnan-eshop.com/termsofservice/','著作権・サービス利用条件の適用範囲要確認。'),
}

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',',':')).encode()).hexdigest()

class ReferenceParser(HTMLParser):
    def __init__(self):
        super().__init__();self.references=[]
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k in ('href','src','cite','content','action') and v and v.startswith(('http://','https://')):
                self.references.append(v)

def strings(v):
    if isinstance(v,str):yield v
    elif isinstance(v,dict):
        for k,x in v.items():
            yield k
            yield from strings(x)
    elif isinstance(v,list):
        for x in v:yield from strings(x)

def file_references(path):
    text=path.read_text(encoding='utf-8')
    if path.suffix=='.json':
        values=strings(json.loads(text))
    elif path.suffix=='.csv':
        values=(value for row in csv.reader(io.StringIO(text)) for value in row)
    elif path.suffix=='.html':
        parser=ReferenceParser();parser.feed(text)
        # Parsed exact attribute values plus text-only and JSON-LD references.
        yield from parser.references
        yield from (m[0] for m in URL.finditer(unescape(text)))
        return
    else:
        yield from (m[0] for m in URL.finditer(text));return
    for v in values:
        v=v.strip()
        # Structured fields may contain a valid comma in a URL; don't treat CSV commas as contents.
        if v.startswith(('http://','https://')) and not re.search(r'\s|[。；、」『』〈〉（）]', v):
            yield v
        else:
            yield from (m[0] for m in URL.finditer(v))

def inventory(out):
    urls = defaultdict(set)
    for path in sorted(out.rglob('*')):
        if path.suffix not in {'.html','.json','.csv','.js'} or not path.is_file(): continue
        for reference in file_references(path):
            raw=reference.rstrip("',;)]}。")
            try:
                u=urlsplit(raw)
                host=u.hostname
            except ValueError:
                continue
            if not host or host in OWN or '.' not in host: continue
            # Fragments identify a passage, not a new document or licence.
            urls[host].add(urlunsplit((u.scheme,u.netloc,u.path,u.query,'')))
    rows={}
    for host,values in sorted(urls.items()):
        values=sorted(values)
        policy,note=POLICY.get(host,('','要確認。リンクのみの参照と情報の再利用を区別する。'))
        rows[host]={'url_count':len(values),'url_set_sha256':digest(values),'urls':values,
                    'policy_url':policy,'review_note':note,'review_status':'unreviewed'}
    # Bind even a changed page/record using identical sources to a new review.
    files={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
           for p in sorted(out.rglob('*')) if p.is_file()}
    return {'schema':'source-rights-inventory-1','host_count':len(rows),
            'url_count':sum(r['url_count'] for r in rows.values()),
            'source_set_sha256':digest({h:r['url_set_sha256'] for h,r in rows.items()}),
            'review_artifact_sha256':digest(files),'hosts':rows,
            'note':'参照リンクの存在は利用許諾や合法性を証明しない。原文・写真・表・取得方法・利用規約・引用要件・事実のみの独自分析を別々に確認する。'}

def require_review(inventory, review):
    if not inventory or not isinstance(review,dict) or review.get('review_artifact_sha256') != inventory.get('review_artifact_sha256'):
        raise ValueError('Source rights review missing or applies to a different artifact')
    if review.get('source_set_sha256') != inventory.get('source_set_sha256'):
        raise ValueError('Source rights review applies to a different source set')
    records=review.get('hosts',{})
    if set(records)!=set(inventory['hosts']):
        raise ValueError('Source rights review must cover all referenced hosts')
    for host,r in inventory['hosts'].items():
        x=records[host]
        if (x.get('url_set_sha256')!=r['url_set_sha256']
                or x.get('review_status')!='approved'
                or not all(isinstance(x.get(k),str) and x[k].strip() for k in ('reviewed_by','reviewed_on','basis','permitted_scope'))):
            raise ValueError('Source rights review incomplete for '+host)

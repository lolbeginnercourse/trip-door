"""Read-only live verification for an explicitly approved deployment.
No crawler impersonation result establishes actual Google/Bing/OpenAI access.
Run against current sitemap before/after an operator-approved migration.
"""
import argparse, concurrent.futures, hashlib, json, urllib.request, urllib.error
from pathlib import Path
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
from urllib.parse import urlsplit
class Page(HTMLParser):
    def __init__(self):super().__init__();self.robots=[];self.canonical=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='meta' and a.get('name','').lower()=='robots':self.robots.append(a.get('content',''))
        if tag=='link' and a.get('rel')=='canonical':self.canonical.append(a.get('href'))
def request(base,path,ua='Mozilla/5.0'):
    try:
        with urllib.request.urlopen(urllib.request.Request(base+path,headers={'User-Agent':ua}),timeout=15) as r:
            x=r.read();return r.status,x,dict(r.headers)
    except urllib.error.HTTPError as e:return e.code,b'',dict(e.headers)
    except Exception:return 0,b'',{}
def sitemap(base):
    code,b,h=request(base,'sitemap.xml')
    if code!=200:raise ValueError('Sitemap not reachable: '+str(code))
    return {urlsplit(x.text).path.lstrip('/') or 'index.html' for x in ET.fromstring(b).findall('{*}url/{*}loc')}
def verify(base,expected,workers=5):
    actual=sitemap(base);out={'expected':len(expected),'actual':len(actual),'missing_from_sitemap':sorted(expected-actual),'unplanned_in_sitemap':sorted(actual-expected)}
    def check(path):
        url='' if path=='index.html' else path
        code,raw,h=request(base,url);p=Page()
        if code==200:p.feed(raw.decode('utf-8','replace'))
        return {'path':path,'http':code,'robots':p.robots,'canonical':p.canonical,'header_robots':h.get('X-Robots-Tag',''),'ok':code==200 and p.robots==['index,follow'] and p.canonical==[base+url] and 'noindex' not in h.get('X-Robots-Tag','').lower()}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:rows=list(ex.map(check,sorted(expected)))
    out['page_count']=len(rows);out['errors']=[r for r in rows if not r['ok']]
    sample=sorted(expected)[:3]; out['ua_checks']=[]
    for path in sample:
        for ua in ('Mozilla/5.0','Googlebot','Bingbot','OAI-SearchBot'):
            status,b,h=request(base,'' if path=='index.html' else path,ua)
            out['ua_checks'].append({'path':path,'ua':ua,'status':status,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    out['note']='UA-name simulations only. Actual index coverage, crawler logs and AI citations must be independently observed.'
    return out
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--base',default='https://mainitiworakunisuru.com/');a.add_argument('--manifest',required=True);a.add_argument('--baseline',action='store_true');a.add_argument('--output',required=True)
    arg=a.parse_args();m=json.loads(Path(arg.manifest).read_text());expected=set(m['migration_plan']['baseline']['paths'] if arg.baseline else m['approved_pages'])
    if not expected:raise SystemExit('No approved release paths. Do not treat preview as production.')
    result=verify(arg.base.rstrip('/')+'/',expected)
    Path(arg.output).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print({k:v for k,v in result.items() if k not in ('ua_checks','errors')},'errors',len(result['errors']))

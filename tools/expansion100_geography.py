"""Derive administrative region from verified addresses and Japan Post official
postal dataset; do not enrich location or infer service availability."""
import csv,io,zipfile,json,re,unicodedata
from collections import defaultdict,Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FILE='data/expansion100-geography-20261228.json'
SOURCE='https://www.post.japanpost.jp/service/search/zipcode/download/utf-zip.html'
ZIP_SOURCE='https://www.post.japanpost.jp/service/search/zipcode/download/utf/zip/utf_ken_all.zip'
def clean_addr(raw):
 a=unicodedata.normalize('NFKC',raw).strip();a=re.sub('[−‐‑‒–—―ｰー]','-',a)
 m=re.match(r'^〒?\s*(\d{3})[- ]?(\d{4})\s*[/／、,：:]?\s*',a)
 return (m[1]+m[2],a[m.end():].strip()) if m else ('',a)
def make(data,zip_path):
 from tools.expansion100_topics import PREFS,CITY_PREF
 z=zipfile.ZipFile(zip_path);rr=csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]),encoding='utf-8-sig'))
 postal=defaultdict(set);municip=defaultdict(set);by_pref=defaultdict(set)
 for r in rr:
  if len(r)<9:continue
  code,pref,city=r[2],r[6],r[7];postal[code].add((pref,city));municip[city].add(pref);by_pref[pref].add(city)
 map_={};counts=Counter();unmatched=[]
 def base_city(p,c):
  for x,pr in CITY_PREF.items():
   if p==pr and c.startswith(x):return x
  return c
 for s in data['stores']:
  raw=s['address'];code,a=clean_addr(raw);pref=next((p for p in PREFS if a.startswith(p)),'')
  rest=a[len(pref):].strip() if pref else a
  region=None;method=''
  cand=postal.get(code,set())
  if pref:
   matches=sorted((c for c in by_pref[pref] if rest.startswith(c)),key=len,reverse=True)
   if matches:region=(pref,matches[0]);method='住所表記と日本郵便自治体名の一致'
   else:
    # Explicit prefecture remains reliable; do not guess municipality.
    region=(pref,'');method='住所の都道府県表記'
  else:
   good={(p,c) for p,c in cand if rest.startswith(c)}
   if len(good)==1:region=next(iter(good));method='郵便番号と市区町村表記の一致'
   else:
    # A uniquely mapped municipality prefix is safe (e.g. 松戸市).
    matches=[(p,c)for c,ps in municip.items() if rest.startswith(c) and len(ps)==1 for p in ps]
    matches.sort(key=lambda q:-len(q[1]))
    if matches and (len(matches)==1 or len(matches[0][1])>len(matches[1][1])):
     region=matches[0];method='住所の市区町村名と日本郵便一覧の一意一致'
   if not region:
    # Postal number alone maps only if one canonical prefecture, and we still
    # do not infer municipal membership where the address text conflicts.
    if code and len({p for p,c in cand})==1 and len(cand)==1 and not re.match(r'^[^\s\d]{1,15}[市区町村]',rest):
     pref0,city0=next(iter(cand));region=(pref0,'');method='郵便番号の一致（市区町村は特定しない）'
  if region:
   p,c=region;map_[raw]=dict(prefecture=p,city=base_city(p,c),municipality=c,method=method)
   counts[method]+=1
  else:unmatched.append({'id':s['id'],'name':s['name'],'address':raw});counts['未分類']+=1
 # Cities appearing in dataset, only unique prefecture mapping; ward exact
 # names are kept as municipality only if unambiguous.
 cities=defaultdict(set)
 for r in map_.values():
  if r['city']:cities[r['city']].add(r['prefecture'])
  if r['municipality']:cities[r['municipality']].add(r['prefecture'])
 o=dict(source=SOURCE,download=ZIP_SOURCE,dataset_date='2026-11-30',areas=map_,cities={c:next(iter(ps)) for c,ps in cities.items() if len(ps)==1 and len(municip.get(c,ps))==1},city_candidates={c:sorted(ps) for c,ps in municip.items() if len(ps)>1},counts=dict(counts),unmatched=unmatched)
 (ROOT/FILE).write_text(json.dumps(o,ensure_ascii=False,separators=(',',':'))+'\n');print(counts,'unmatched',len(unmatched),'city aliases',len(o['cities']))
if __name__=='__main__':
 import sys
 from tools.expansion_100 import load
 make(load(),sys.argv[1])

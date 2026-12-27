"""Generate a review-only 100-brand directory and independently useful store pages.

Raw research stays outside the repository and deployable output. The projection
contains only selected, sourced factual summaries with explicit scope and date.
No source observation is inferred from absence, and held records are excluded.
"""
from __future__ import annotations
import argparse, gzip, hashlib, json, re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from tools.build_purpose_analysis import E, page, close
from tools.expansion_research import FACILITY_LABELS, CONDITION_LABELS

ROOT=Path(__file__).resolve().parents[1]
DATA='data/expansion-100-public-projection-20261228.json.gz'
HUB='facility-expansion-100.html'
VALID={'確認済み','条件付き','要問い合わせ','利用不可','該当なし'}
SCOPES={
 'store_specific':'個店向け資料',
 'store_specific_official_directory':'公式対象店舗・適用条件',
 'co_located_facility':'併設・別窓口の案内',
 'chain_policy_for_listed_service':'チェーンの対象サービス共通案内',
 'provider_policy_not_store_confirmed':'提供者の共通案内',
 'explicit_non_offering':'明示された非対応',
 'dated_official_announcement':'日付付きの告知（告知時点）',
}
DIRECT={'store_specific','store_specific_official_directory','co_located_facility','explicit_non_offering'}
UNCERTAIN=re.compile(r'根拠不足|未確認|未確定|未調査|未検証|未公表|未特定|不明|確認できな[いか]|推定|推測|要別確認|別途未|記載なし|取得不能|取得不可|未取得|未掲載|未反映')
INTERNAL=re.compile(r'\b(?:HTTP[ ]?[0-9]{3}|pass\d+|store_id|brand_id|source_id|B1|B2|merge|baseline)\b|調査キュー|固定キー|内部監査|根拠ID|旧値|既得|再加算|減算|品質フラグ|検索索引のみ|広告コピー|生HTML|要独立性')
# Do not publish personal names from official registrations/third-party records.
PERSONAL=re.compile(r'代表者名|責任者氏名|動物取扱責任者|従業員氏名|担当者氏名|個人名|生年月日')
DATE_RE=re.compile(r'20\d{2}[年/\-]\d{1,2}[月/\-]\d{1,2}')
BASIC={'formal_name','facility_type','operator','address','official_url','opening_hours','operating_status','service_list','equipment_list','contact'}
DECISION={'carry_in','eligible_user','fee','prohibited','reservation','same_day','purchase_condition','equipment','service_hours','combination','fee_scope','procedure','bring_items','quantities','delivery','worker','provider'}
def url_ok(s):
    try:
        p=urlsplit(s);return p.scheme in ('https','http') and bool(p.hostname) and not p.username and not p.password
    except (ValueError,TypeError):return False

def clean(value):
    """Keep only self-contained affirmative/conditional sentences; no guessing.
    Never remove a subordinate clause to transform its semantics.
    """
    if isinstance(value,list):
        value='、'.join(str(x) for x in value if isinstance(x,(str,int,float)))
    if not isinstance(value,str):return ''
    value=re.sub(r'\s+',' ',value).strip()
    if len(value)>1000 or PERSONAL.search(value):return ''
    result=[]
    for part in re.split(r'(?<=。)|(?<=！)|(?<=？)|\n+',value):
        part=part.strip(' 　')
        if not part or UNCERTAIN.search(part) or INTERNAL.search(part):continue
        if len(part)>350:continue
        result.append(part)
    return ' '.join(result).strip()

def best_observations(cell,sources):
    if cell.get('status') not in VALID:return []
    ret=[]; seen=set()
    for o in cell.get('observations',[]):
        scope=o.get('scope');status=o.get('status'); src=sources.get(o.get('source_id'),{})
        if status not in VALID or scope not in SCOPES or not url_ok(src.get('url')):continue
        v=clean(o.get('value'))
        if not v:continue
        # The source's date and scope remain visible. Retain a clean, bounded
        # qualification as an independent label, not an inferred operational claim.
        rawapp=o.get('applicability','') or ''
        # Never discard a temporal restriction from the only qualifying context.
        app=clean(rawapp)
        temporal=bool(DATE_RE.search(rawapp)) or any(w in rawapp for w in ('期間限定','期間中','日付限定','当日限定','当時','旧告知','年末年始','キャンペーン'))
        if temporal and not app and not DATE_RE.search(v) and not any(w in v for w in ('期間','年末年始','告知時点','キャンペーン')):continue
        # Avoid making internal retrieval notes public. Preserve scope by value,
        # source label and, when meaningful, a usable qualification.
        qualifier=app if app and (temporal or '限定' in app or 'に限' in app or '対象' in app or '別窓口' in app or '併設' in app) and len(app)<=180 else ''
        # A condition-dependent statement cannot become an unconditional answer.
        if temporal and not qualifier and not DATE_RE.search(v) and '期間' not in v:continue
        key=(v,scope,status,src['url'])
        if key in seen:continue
        seen.add(key)
        cov=sources.get(o.get('coverage_source_id'),{}).get('url') or o.get('coverage_url')
        identity=o.get('identity_corroboration_url')
        ret.append(dict(value=v,status=status,scope=scope,url=src['url'],date=o.get('checked_date_jst') or src.get('checked_date_jst'),qualifier=qualifier,
                         coverage=cov if url_ok(cov) and cov!=src['url'] else '',identity=identity if url_ok(identity) and identity!=src['url'] else ''))
    ret.sort(key=lambda r:(r['scope'] not in DIRECT,r['status']=='要問い合わせ',-len(r['date'] or ''),r['date'] or '',len(r['value'])),reverse=False)
    # Same fact from different URLs: retain primary and independently numbered
    # evidence URLs where they differ, while avoiding verbose duplicate text.
    unique={}
    for r in ret:
        k=(r['value'],r['status'],r['scope'],r['qualifier'])
        if k not in unique:unique[k]=r
        elif r['url']!=unique[k]['url']:
            unique[k].setdefault('extra_urls',[])
            if r['url'] not in unique[k]['extra_urls']:unique[k]['extra_urls'].append(r['url'])
    return list(unique.values())

def blocked_fields(s):
    blocked=set()
    for f in s.get('quality_flags',[]):
        t=f.get('type','')
        if t in {'source_conflict_review','conflicting_undated_host_page_provider_priority','price_scope_and_currency_unresolved','service_scope_conflict','source_scope_review','dated_service_status_review'} and f.get('field'):
            blocked.add((f.get('service',''),f['field']))
    return blocked

def name_clean(s):
    raw=s['store_name']
    # Only strip unambiguous promotional decorative prefixes, not official
    # location details, branch IDs, or format names.
    raw=re.sub(r'^【[^】]*(?:セール|お得|キャンペーン|お住まい|宣言|綺麗|評判)[^】]*】\s*','',raw)
    raw=re.sub(r'（+綺麗・清潔・評判の店）+','',raw)
    return raw.strip()

def project(raw):
    sources={r['id']:r for r in raw['sources']}
    records=[]; stats=Counter();brands={}
    for s in raw['stores']:
        bid=s['brand_id'];brands[bid]=dict(brand=s['brand'],group=s['group']);stats['candidates']+=1
        if s['publication_review']['status']!='要独立性判定':
            stats['held_or_duplicate']+=1;continue
        blocked=blocked_fields(s)
        fs={}
        for key,cell in s['fields'].items():
            if key=='evidence' or ('',key) in blocked:continue
            rows=best_observations(cell,sources)
            if rows:fs[key]=rows
        # A named official location or official individual directory is required.
        addr=next((r for r in fs.get('address',[]) if r['scope'] in DIRECT),None)
        official=next((r for r in fs.get('official_url',[]) if r['scope'] in DIRECT and url_ok(r['value'])),None)
        if not addr:stats['no_safe_location']+=1;continue
        loc=official or addr
        if not url_ok(loc['url']):stats['no_safe_location']+=1;continue
        held={f.get('service') for f in s.get('service_publication_flags',[]) if f.get('hold_publication')}
        svc={}
        for label,z in s['services'].items():
            if label in held or INTERNAL.search(label) or UNCERTAIN.search(label) or PERSONAL.search(label):continue
            rows={}
            for k,c in z['conditions'].items():
                if (label,k) in blocked or ('',k) in blocked:continue
                obs=best_observations(c,sources)
                if obs:rows[k]=obs
            # Do not publish a named candidate on the basis of unrelated common
            # policy alone; there must be an applicable individual observation.
            if rows and any(x['scope'] in DIRECT or x['scope']=='dated_official_announcement' for rr in rows.values() for x in rr):svc[label]=rows
        # Don't list unverified service candidates via a broad unfiltered
        # service-list paragraph when the store has a specific suspension hold.
        if held:fs.pop('service_list',None)
        if not svc and not any(k in fs for k in ('service_list','equipment_list','unique_features','facility_type')):
            stats['no_useful_service_evidence']+=1;continue
        rec=dict(id=s['store_id'],brand_id=bid,brand=s['brand'],group=s['group'],name=name_clean(s),
                 address=addr['value'],location_url=loc['value'] if official else loc['url'],location_ref=loc['url'],location_date=loc['date'],
                 reference=bool(s.get('comparison_reference')),fields=fs,services=svc)
        records.append(rec)
        stats['published_locations']+=1
        stats['facility_fields']+=len(fs)
        stats['service_conditions']+=sum(len(r) for r in svc.values())
        stats['service_count']+=len(svc)
        stats['retained_observations']+=sum(len(r) for r in fs.values())+sum(len(v) for rr in svc.values() for v in rr.values())
    return dict(schema='expansion-100-public-projection-v1',research_date=raw['checked_date_jst'],brands=brands,stores=records,stats=dict(stats))

def slug(b):return 'expansion100-brand-'+str(b).zfill(3)+'.html'
def chunk(b,n):return 'expansion100-brand-'+str(b).zfill(3)+'-list-'+str(n).zfill(2)+'.html'
def store_path(s):return 'expansion100-store-'+s['id']+'.html'
def anchor(s):return 'loc-'+s['id']
def verified_services(s):
    return {label for label,fields in s['services'].items() if any(r['status'] in ('確認済み','条件付き') and r['scope'] in DIRECT for rows in fields.values() for r in rows)}
def normalized(v,s):
    v=v.replace(s['name'],'[店]').replace(s['address'],'[住所]')
    v=re.sub(r'https?://[^\s]+','[URL]',v);v=re.sub(r'\d{2,4}[-ー]\d{2,4}[-ー]\d{3,4}','[電話]',v)
    return v
def useful_traits(s):
    traits=set()
    for lab,fields in s['services'].items():
        for k,rs in fields.items():
            if k not in DECISION:continue
            for r in rs:
                if r['status'] not in ('確認済み','条件付き') or r['scope'] not in DIRECT:continue
                if any(x in r['value']+' '+r['qualifier'] for x in ('期間限定','キャンペーン','年末年始','イベント期間','告知時点')):continue
                if len(r['value'])<5:continue
                traits.add((lab,k,normalized(r['value'],s)))
    return traits

def classify(d):
    """Independent pages need multiple substantive local condition differences;
    common menus, names, addresses, and ordinary hours alone do not qualify.
    """
    by=defaultdict(list)
    for s in d['stores']:by[s['brand_id']].append(s)
    selected=set();reasons={}; frequencies={}; distinctions={}
    for bid,stores in by.items():
        freq=Counter(l for s in stores for l in verified_services(s));frequencies[bid]=freq
        ref=next((s for s in stores if s['reference']),None);baseline=verified_services(ref) if ref else set()
        traits={s['id']:useful_traits(s) for s in stores}
        count=Counter(t for ss in traits.values() for t in ss)
        signatures=Counter(tuple(sorted(verified_services(s))) for s in stores)
        for s in stores:
            sid=s['id'];labs=verified_services(s)
            diff=sorted(labs-baseline,key=lambda l:(freq[l],l))
            chosen=(diff or sorted(labs,key=lambda l:(freq[l],l)))[:3]
            rare=[t for t in traits[sid] if count[t]==1]
            distinct_fields={(t[0],t[1]) for t in rare}
            if len(stores)>1 and len(distinct_fields)>=2 and not s['reference'] and len(labs)>0:
                # One unusual service combination or a meaningful local fee,
                # acceptance/appointment, equipment or delivery difference.
                substantive={'fee','carry_in','eligible_user','reservation','prohibited','equipment','quantities','delivery','service_hours','same_day'}
                if (signatures[tuple(sorted(labs))]==1 or any(t[1] in substantive for t in rare)) and any(t[1] in substantive for t in rare):
                    selected.add(sid)
            if s['reference']:r='通常比較の基準店として、他の選定店舗との案内差を比較。'
            elif chosen:
                r='・'.join(f'{l}（選定{len(stores)}店中{freq[l]}店に個別条件の根拠）' for l in chosen)+'の利用条件を比較するため掲載。'
            else:
                labels=[FACILITY_LABELS.get(k,k) for k in ('service_list','equipment_list','unique_features','facility_type') if k in s['fields']]
                r='公式案内の'+('・'.join(labels) or '施設情報')+'を基に、同ブランドの利用先として比較。'
            reasons[sid]=r
            ranked=[]
            for lab,fields in s['services'].items():
                for k,rows in fields.items():
                    for row in rows:
                        key=(lab,k,normalized(row['value'],s))
                        if key in rare and k in {'fee','equipment','carry_in','reservation','prohibited','eligible_user','quantities','delivery','service_hours','same_day'} and len(row['value'])<=200:
                            ranked.append((k not in {'fee','equipment','carry_in','reservation','prohibited'},len(row['value']),lab,k,row))
            if ranked:
                best=min(ranked,key=lambda x:x[:4])
                distinctions[sid]=(best[2],best[3],best[4])
    return by,selected,reasons,frequencies,distinctions

def refs(r):
    result=f'<a href="{E(r["url"])}" rel="nofollow">根拠（{E(r["date"] or "調査時点")}）</a>'
    for u in [r.get('coverage'),r.get('identity'),*(r.get('extra_urls',[]))]:
        if url_ok(u):result+=f' <a href="{E(u)}" rel="nofollow">適用範囲の参照</a>'
    return result

def row_markup(k,rows,labels):
    return '<dt>'+E(labels.get(k,k))+'</dt><dd>'+''.join(f'<p>{E(r["value"])}<br><small>{E(r["status"])}｜{E(SCOPES[r["scope"]])}'+('｜'+E(r['qualifier']) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></p>' for r in rows)+'</dd>'

def distinctive_markup(s,distinctions):
    if s['id'] not in distinctions:return ''
    lab,k,r=distinctions[s['id']]
    return '<p><strong>比較に役立つ店舗別条件：</strong>'+E(lab)+'・'+E(CONDITION_LABELS.get(k,k))+'：'+E(r['value'])+' <small>'+E(SCOPES[r['scope']])+('｜'+E(r['qualifier']) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></p>'

def detail(s,reasons,distinctions,standalone=False):
    rr=s['fields'];out=[f'<section id="{E(anchor(s))}"><h2>{E(s["name"])}</h2><p><strong>選定理由：</strong>{E(reasons[s["id"]])}</p><p>{E(s["address"])}｜<a href="{E(s["location_url"])}" rel="nofollow">個店・所在地の案内</a>（{E(s["location_date"])}）</p>']
    if standalone:out.append(distinctive_markup(s,distinctions))
    for k in ('facility_type','operator','opening_hours','operating_status','contact','service_list','equipment_list','unique_features'):
        if k in rr:out.append('<dl>'+row_markup(k,rr[k],FACILITY_LABELS)+'</dl>')
    extra={k:v for k,v in rr.items() if k not in BASIC|{'unique_features'}}
    if extra:out.append('<details><summary>施設の利用条件・料金など</summary><dl>'+''.join(row_markup(k,v,FACILITY_LABELS) for k,v in extra.items())+'</dl></details>')
    for label,fields in sorted(s['services'].items()):
        aa='svc-'+hashlib.sha256((s['id']+'|'+label).encode()).hexdigest()[:16]
        out.append(f'<details id="{aa}"><summary>{E(label)}：利用条件・根拠</summary><dl>'+''.join(row_markup(k,v,CONDITION_LABELS) for k,v in fields.items())+'</dl></details>')
    out.append('</section>');return ''.join(out)

def load():return json.loads(gzip.decompress((ROOT/DATA).read_bytes()))
def save_projection(input_file):
    raw=json.loads(gzip.decompress(Path(input_file).read_bytes()))
    d=project(raw);(ROOT/DATA).write_bytes(gzip.compress(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode(),mtime=0));print(d['stats'])
    return d

def generate(out,head,write):
    d=load();by,independent,reasons,freqs,distinctions=classify(d)
    targets={};pages={};groups=defaultdict(list);search_records=[]
    css='<link rel="stylesheet" href="expansion100.css">'
    def finish(name,title,parts,description):
        raw=close(page(title)+parts).replace('</head>',css+'</head>',1)
        pages[name]=head(raw,name,description,structured=True)
    for bid,stores in sorted(by.items()):
        label=stores[0]['brand'];g=stores[0]['group'];groups[g].append((bid,label,len(stores)))
        # Consolidate similar stores in bounded comparison pages. Single-store
        # brands use the brand page directly to avoid a redundant store URL.
        pooled=[s for s in stores if s['id'] not in independent]
        # A fixed store-count chunk can exceed 1 MB for data-rich chains.
        # Split on byte budget, always preserving each location anchor.
        rendered={s['id']:detail(s,reasons,distinctions) for s in pooled}
        batches=[];batch=[];used=0
        for s in pooled:
            size=len(rendered[s['id']].encode('utf-8'))
            if batch and (len(batch)>=12 or used+size>220000):
                batches.append(batch);batch=[];used=0
            batch.append(s);used+=size
        if batch:batches.append(batch)
        direct=len(batches)==1 and len(pooled)<=3 and used<150000
        for i,batch in enumerate(batches,1):
            p=slug(bid) if direct else chunk(bid,i)
            for s in batch:targets[s['id']]=p+'#'+anchor(s)
            if not direct:
                body=[f'<p><a href="{HUB}">100ブランド比較</a> / <a href="{slug(bid)}">{E(label)}の比較・店舗一覧</a>。類似する店舗の条件を同じページで確認できます。</p>',
                    '<p>掲載は公開された根拠のある項目のみ。個店の予約成立や全国の提供状況を保証しません。</p>']
                body.extend(rendered[s['id']] for s in batch)
                finish(p,f'{label} 店舗別の利用条件（{i}/{len(batches)}）',body,f'{label}の選定店舗別の条件・根拠。比較一覧の第{i}ページ、掲載対象{len(batch)}拠点。')
        for s in stores:
            if s['id'] in independent:
                p=store_path(s);targets[s['id']]=p+'#'+anchor(s)
                unique=useful_traits(s)
                body=[f'<p><a href="{HUB}">100ブランド比較</a> / <a href="{slug(bid)}">{E(label)}の店舗比較</a></p>',
                      '<p>個店の利用条件・設備・料金等の固有根拠を使い、他の選定店舗と区別して掲載。掲載時点の案内をもとに利用前の確認にお役立てください。</p>',
                      detail(s,reasons,distinctions,True)]
                finish(p,f'{label} {s["name"]}でできること',body,f'{label} {s["name"]}（{s["address"]}）の個店サービス、利用条件と公式根拠。')
        f=freqs[bid]
        part=[f'<p><a href="{HUB}">100ブランド比較</a>。選定{len(stores)}店舗のサービス・利用条件を比較します。全国の全店舗や提供率を表しません。</p>']
        if f:
            part.append('<h2>選定店舗のサービスの比較</h2><ul>'+''.join(f'<li>{E(l)}：{n}/{len(stores)}店舗に個店条件の根拠</li>' for l,n in sorted(f.items(),key=lambda q:(-q[1],q[0])))+'</ul>')
        part.append('<h2>店舗名と選定理由</h2><ul class="exp100-list">'+''.join(f'<li><a href="{E(targets[s["id"]])}"><strong>{E(s["name"])}</strong></a><br>{E(reasons[s["id"]])}<br><small>{E(s["address"])}｜<a href="{E(s["location_ref"])}" rel="nofollow">所在地の根拠（{E(s["location_date"])}）</a></small></li>' for s in stores)+'</ul>')
        if direct:part.extend(rendered[s['id']] for s in pooled)
        for s in stores:
            search_records.append(dict(name=s['name'],brand=label,address=s['address'],path=targets[s['id']],services=sorted(verified_services(s)),reason=reasons[s['id']]))
        finish(slug(bid),f'{label}｜店舗ごとのサービス・利用条件比較',part,f'{label}の選定{len(stores)}店舗を比較。できること、店舗の特徴、利用条件、根拠と確認日。')
    # A brand with no accepted location receives no thin or fabricated page.
    part=['<p>街でできることを、店舗や窓口ごとの根拠から探せる比較一覧です。既存のDCM・コーナン・追加7社の集計とは別の調査範囲です。</p>',
          f'<p>調査候補{d["stats"]["candidates"]:,}件、掲載する選定拠点{len(d["stores"]):,}件、{len(by)}ブランド。個別ページは独立した利用条件の差がある店舗だけに設け、類似店舗は比較ページにまとめました。</p>',
          '<p>一覧の掲載数は調査範囲内の件数です。利用できるという保証や全国の提供率ではありません。</p>']
    part.append('<section id="expansion100-search"><h2>掲載店舗・サービスを探す</h2><p>店舗名・ブランド・所在地・サービス名で一覧を絞り込みます。予約や利用可否を確定する検索ではありません。</p><form id="exp100-search-form" role="search"><label for="exp100-q">店舗・地域・サービス</label> <input id="exp100-q" type="search" required placeholder="例：名古屋 靴修理"><button>検索</button></form><p id="exp100-search-status" role="status" aria-live="polite"></p><ul id="exp100-results"></ul><button id="exp100-prev" type="button" disabled>前の20件</button> <button id="exp100-next" type="button" disabled>次の20件</button><noscript>下のブランド一覧から店舗を探せます。</noscript></section><script src="expansion100-search.js" defer></script>')
    for g,rows in sorted(groups.items()):
        part.append(f'<section id="group-{g}"><h2>調査グループ {g}</h2><ul>'+''.join(f'<li><a href="{slug(bid)}">{E(label)}</a>（選定{n}拠点）</li>' for bid,label,n in rows)+'</ul></section>')
    finish(HUB,'100ブランドの店舗・サービス比較',part,'日本国内の店舗や施設で利用できるサービスを、選定100ブランドの個店条件と公式資料に基づき比較する一覧。')
    write(out,'expansion100.css','.exp100-list li{margin:1rem 0;line-height:1.6}.purpose dt{font-weight:bold;margin:.6rem 0}.purpose dd{margin:0 0 .65rem 0;padding-left:.5rem}.purpose dd p{margin:.25rem 0 .8rem}.purpose details{background:white;padding:.7em;border:1px solid #ddd;border-radius:5px}.purpose summary{cursor:pointer;font-weight:600}.purpose section{scroll-margin-top:1rem}.purpose small{overflow-wrap:anywhere}@media(max-width:600px){.purpose{padding:.75rem}.purpose section{padding:.7rem}.purpose dd{padding-left:0}}')
    write(out,'data/expansion100-search.json',json.dumps(search_records,ensure_ascii=False,separators=(',',':')))
    write(out,'expansion100-search.js',(ROOT/'tools/expansion100-search.js').read_text())
    for p,body in pages.items():write(out,p,body)
    assert set(targets)=={s['id'] for s in d['stores']}
    return dict(d['stats'],brands=len(by),standalone=len(independent),consolidated=len(d['stores'])-len(independent),comparison_pages=len(pages)-len(independent)-1,html_pages=len(pages))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--project',required=True);args=ap.parse_args();d=save_projection(args.project);by,ids,reasons,freqs,distinctions=classify(d)
    print('brands',len(by),'standalone',len(ids),'consolidated',len(d['stores'])-len(ids))

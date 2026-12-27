"""Generate a review-only 100-brand directory and independently useful store pages.

Raw research stays outside the repository and deployable output. The projection
contains only selected, sourced factual summaries with explicit scope and date.
No source observation is inferred from absence, and held records are excluded.
"""
from __future__ import annotations
import argparse, gzip, hashlib, json, re, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from tools.build_purpose_analysis import E, page, close
from tools.expansion_research import FACILITY_LABELS, CONDITION_LABELS
from tools.expansion100_topics import TOPICS,topic_path,area,topic_matches,field_rows,examples,clean_public,slug_label,normalize,PREFS,CITY_PREF,search_conditions,geo,numeric_limits

from tools.expansion100_decisions import Analysis, comparable_fee, extension_interval
from tools.expansion100_parity import Parity, PET_GUIDE, CONDITION_HUB
from tools.expansion100_quality import fuel_tariffs,fuel_markup,course_records,course_markup

ROOT=Path(__file__).resolve().parents[1]
DATA='data/expansion-100-public-projection-20261228.json.gz'
HUB='facility-expansion-100.html'
AUDIT='data/expansion100-editorial-audit-20261228.json'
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

def compare_conditions(s,peer):
    # Compare the same named service and condition only. Each value retains its
    # own evidence/scope; this is a contrast of published examples, not a
    # claim that different service plans or prices are interchangeable.
    useful={'fee','carry_in','reservation','prohibited','eligible_user','equipment','quantities','delivery','service_hours','same_day'}
    pairs=[]
    def stable(r):
        v=r['value']+' '+r.get('qualifier','')
        return (r['status'] in ('確認済み','条件付き','利用不可') and r['scope'] in DIRECT
                and not any(w in v for w in ('期間限定','キャンペーン','年末年始','イベント期間','告知時点','要問い合わせ'))
                and len(r['value'])<=220)
    for lab in set(s['services'])&set(peer['services']):
        for field in useful & set(s['services'][lab]) & set(peer['services'][lab]):
            aa=[r for r in s['services'][lab][field] if stable(r)]
            bb=[r for r in peer['services'][lab][field] if stable(r)]
            for a in aa:
                va=normalized(a['value'],s)
                if not va or len(va)<5:continue
                for b in bb:
                    vb=normalized(b['value'],peer)
                    if va==vb or not vb:continue
                    numerical=(field=='fee' and comparable_fee(a,b))
                    if field=='quantities' and 'セルフウォッシュ' in lab:
                        xa,xb=extension_interval(a),extension_interval(b)
                        numerical=bool(xa and xb and xa!=xb)
                    # Status difference alone may concern different plans/items;
                    # only compare literally equivalent context with explicit
                    # affirmative/negative polarity, not arbitrary wording.
                    def polarity(v):
                        return re.sub(r'利用不可|利用可能|利用可|非対応|対応可能|対応可|不可|可能|可','【可否】',v)
                    opposite=((a['status']=='利用不可')!=(b['status']=='利用不可')
                              and polarity(va)==polarity(vb)
                              and a.get('qualifier','')==b.get('qualifier',''))
                    if numerical or opposite:
                        pairs.append((lab,field,a,b,'同一記載区分の金額・延長単位の差' if numerical else '明示された利用条件の違い'))
                        break
                if pairs and pairs[-1][:2]==(lab,field):break
    unique={}
    for pair in pairs:unique.setdefault(pair[:2],pair)
    return sorted(unique.values(),key=lambda q:(q[1] not in ('fee','eligible_user','carry_in','prohibited','reservation','same_day'),len(q[2]['value'])+len(q[3]['value'])))[:3]

def classify(d):
    """Re-review all 352 former standalone candidates. Similarity is a hold
    signal, not an SEO ranking score. S consolidates; A needs at least two
    substantial explicitly different comparable conditions. B still requires
    original local eligibility checks. No record is deleted."""
    by=defaultdict(list)
    for s in d['stores']:by[s['brand_id']].append(s)
    audit=json.loads((ROOT/AUDIT).read_text())['stores'] if (ROOT/AUDIT).exists() else {}
    selected=set();reasons={};frequencies={};distinctions={};comparisons={};review=Counter()
    for bid,stores in by.items():
        byid={s['id']:s for s in stores}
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
            substantive={'fee','carry_in','eligible_user','reservation','prohibited','equipment','quantities','delivery','service_hours','same_day'}
            original=(len(stores)>1 and len(distinct_fields)>=2 and not s['reference'] and len(labs)>0 and any(t[1] in substantive for t in rare))
            a=audit.get(sid);peer=byid.get(a.get('peer')) if a else None
            p=compare_conditions(s,peer) if peer and original and a['tier']!='S' else []
            if original:
                tier=a['tier'] if a else 'unreviewed'
                allow=tier=='B' or (tier=='A' and len({z[:2] for z in p})>=2)
                if allow:
                    selected.add(sid);review[tier+'_kept']+=1
                    if p:comparisons[sid]=(peer,p)
                    elif peer:comparisons[sid]=(peer,[])
                else:review[tier+'_consolidated']+=1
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
                        if key in rare and k in substantive and len(row['value'])<=200:
                            ranked.append((k not in {'fee','equipment','carry_in','reservation','prohibited'},len(row['value']),lab,k,row))
            if ranked:
                best=min(ranked,key=lambda x:x[:4])
                distinctions[sid]=(best[2],best[3],best[4])
    return by,selected,reasons,frequencies,distinctions,comparisons,dict(review)

def refs(r):
    result=f'<a href="{E(r["url"])}" rel="nofollow">根拠（{E(r["date"] or "調査時点")}）</a>'
    for u in [r.get('coverage'),r.get('identity'),*(r.get('extra_urls',[]))]:
        if url_ok(u):result+=f' <a href="{E(u)}" rel="nofollow">適用範囲の参照</a>'
    return result

def row_markup(k,rows,labels):
    return '<dt>'+E(labels.get(k,k))+'</dt><dd>'+''.join(f'<p>{E(clean_public(r["value"]))}<br><small>{E(r["status"])}｜{E(SCOPES[r["scope"]])}'+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></p>' for r in rows)+'</dd>'

def distinctive_markup(s,distinctions):
    if s['id'] not in distinctions:return ''
    lab,k,r=distinctions[s['id']]
    return '<p><strong>比較に役立つ店舗別条件：</strong>'+E(lab)+'・'+E(CONDITION_LABELS.get(k,k))+'：'+E(clean_public(r['value']))+' <small>'+E(SCOPES[r['scope']])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></p>'

def comparison_markup(s,comparisons,brand_path):
    if s['id'] not in comparisons:return ''
    peer,pairs=comparisons[s['id']]
    out=['<section><h2>同じブランドの選定店舗との比較</h2><p>比較先：'+E(peer['name'])+'｜'+E(peer['address'])+'。<a href="'+brand_path+'">店舗一覧で比較先の全条件を見る</a>。</p>']
    if pairs:
        out.append('<p>各店の根拠がある同一サービスの掲載条件を並べています。対象品・時期・料金範囲が異なる場合があり、単純な安さや優劣は判定しません。</p><div style="overflow-x:auto"><table><thead><tr><th>サービス・条件</th><th>'+E(s['name'])+'</th><th>'+E(peer['name'])+'</th></tr></thead><tbody>')
        for lab,k,a,b,reason in pairs:
            def cell(r):return E(clean_public(r['value']))+'<br><small>'+E(r['status'])+'｜'+E(SCOPES[r['scope']])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small>'
            out.append('<tr><th scope="row">'+E(lab)+'・'+E(CONDITION_LABELS.get(k,k))+'</th><td>'+cell(a)+'</td><td>'+cell(b)+'</td></tr>')
        out.append('</tbody></table></div>')
    else:
        a=verified_services(s);b=verified_services(peer)
        common=sorted(a&b);only=sorted(a-b)
        out.append('<p>両店で個店条件の根拠があるサービス：'+E('、'.join(common) if common else '同一名称のサービスはありません')+'。</p>')
        if only:out.append('<p>この店舗側に個店条件の根拠がある別サービス：'+E('、'.join(only))+'。比較先で利用不可という意味ではありません。</p>')
    out.append('</section>');return ''.join(out)

def common_key(s,lab,k,r):
    return (s['brand_id'],lab,k,r['value'],r['status'],r['scope'],r['url'],r['qualifier'],r['date'])

def common_pool(d):
    pool=defaultdict(dict);groups=defaultdict(list);mapping={}
    for s in d['stores']:
        for lab,fields in s['services'].items():
            for k,rows in fields.items():
                for r in rows:pool[common_key(s,lab,k,r)][s['id']]=r
    eligible={key:rs for key,rs in pool.items() if len(rs)>=5}
    cohorts=defaultdict(list)
    for key,rr in eligible.items():cohorts[(key[0],tuple(sorted(rr)))].append((key,next(iter(rr.values()))))
    for (bid,ids),entries in sorted(cohorts.items()):
        aid='common-'+hashlib.sha256(('|'.join(ids)).encode()).hexdigest()[:16]
        groups[bid].append((aid,ids,entries))
        for key,_ in entries:
            for sid in ids:mapping[(sid,key)]='expansion100-common-'+str(bid).zfill(3)+'.html#'+aid
    return groups,mapping,sum(len(v)-1 for v in eligible.values()),len(eligible)

def service_rows(s,lab,fields,common_map):
    local={};shared=defaultdict(lambda:{'labels':set(),'refs':set()})
    for k,rows in fields.items():
        for r in rows:
            link=common_map.get((s['id'],common_key(s,lab,k,r)))
            if link:
                rec=shared[link];rec['labels'].add(CONDITION_LABELS.get(k,k))
                # Keep individual coverage evidence even when common value is
                # shared on the brand page.
                for u in (r.get('coverage'),r.get('identity'),*(r.get('extra_urls',[]))):
                    if url_ok(u):rec['refs'].add(u)
            else:local.setdefault(k,[]).append(r)
    out='<dl>'+''.join(row_markup(k,v,CONDITION_LABELS) for k,v in local.items())+'</dl>' if local else ''
    for link,rec in shared.items():
        out+='<p><a href="'+E(link)+'">この店舗に根拠がある共通条件：'+E('・'.join(sorted(rec['labels'])))+'</a>'
        for u in sorted(rec['refs']):out+=' <small><a href="'+E(u)+'" rel="nofollow">この店舗の適用根拠</a></small>'
        out+='</p>'
    return out

def full_store_name(s):
    name=s['name'];brand=s['brand']
    if unicodedata.normalize('NFKC',name).strip().startswith(unicodedata.normalize('NFKC',brand).strip()):
        return name
    return brand+' '+name

def regional_answer(batch):
    # Each count is limited to this page's selected records. Listing-only
    # leads are not counted as available services.
    counts=Counter(lab for s in batch for lab in verified_services(s))
    labels=sorted(counts.items(),key=lambda z:(-z[1],z[0]))[:3]
    direct=sum(bool(verified_services(s)) for s in batch)
    if not labels:
        return '掲載'+str(len(batch))+'拠点は施設案内からの比較候補。個店条件の確定とは区別します。',''
    summary='掲載'+str(len(batch))+'拠点のうち'+str(direct)+'拠点に個店サービスの根拠があります。主な対象：'+'、'.join(f'{lab}（{n}拠点）' for lab,n in labels)+'。当日の受付・予約成立は別途確認が必要です。'
    return summary,'・'.join(lab for lab,n in labels[:2])

def detail(s,reasons,distinctions,standalone=False,common_map=None):
    rr=s['fields'];out=[f'<section id="{E(anchor(s))}"><h2>{E(full_store_name(s))}</h2><p><strong>選定理由：</strong>{E(reasons[s["id"]])}</p><p>{E(s["address"])}｜<a href="{E(s["location_url"])}" rel="nofollow">個店・所在地の案内</a>（{E(s["location_date"])}）</p>']
    # Move (not duplicate) the actual special schedule to an answer-first
    # named section for the three locations with reviewed source notices.
    schedule_first=(s['brand']=='アクセア' and 'カフェ' in s['name'] and any(x in s['name'] for x in ('東京駅八重洲','永田町','本町')) and 'opening_hours' in rr)
    if schedule_first:
        out.append('<h3>'+E(full_store_name(s))+'の営業時間・休業予定</h3><dl>'+row_markup('opening_hours',rr['opening_hours'],FACILITY_LABELS)+'</dl>')
    out.append('<!--profile:'+s['id']+'-->')
    if standalone:out.append(distinctive_markup(s,distinctions))
    for k in ('facility_type','operator','opening_hours','operating_status','contact','service_list','equipment_list','unique_features'):
        if k=='opening_hours' and schedule_first:continue
        if k in rr:out.append('<dl>'+row_markup(k,rr[k],FACILITY_LABELS)+'</dl>')
    extra={k:v for k,v in rr.items() if k not in BASIC|{'unique_features'}}
    if extra:out.append('<details><summary>施設の利用条件・料金など</summary><dl>'+''.join(row_markup(k,v,FACILITY_LABELS) for k,v in extra.items())+'</dl></details>')
    for label,fields in sorted(s['services'].items()):
        aa='svc-'+hashlib.sha256((s['id']+'|'+label).encode()).hexdigest()[:16]
        out.append(f'<details id="{aa}"><summary>{E(label)}：利用条件・根拠</summary>'+service_rows(s,label,fields,common_map or {})+'</details>')
    out.append('</section>');return ''.join(out)

def load():
    from tools.editorial_fact_rewrite import apply_projection
    d=json.loads(gzip.decompress((ROOT/DATA).read_bytes()))
    changes=apply_projection(d)
    if changes['changed_values'] or 'editorial_rewrite' not in d:d['editorial_rewrite']=changes
    return d
def save_projection(input_file):
    raw=json.loads(gzip.decompress(Path(input_file).read_bytes()))
    from tools.editorial_fact_rewrite import apply_projection
    d=project(raw);d['editorial_rewrite']=apply_projection(d);(ROOT/DATA).write_bytes(gzip.compress(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode(),mtime=0));print(d['stats'])
    return d

def generate(out,head,write,legacy=None):
    d=load();by,independent,reasons,freqs,distinctions,comparisons,review=classify(d)
    targets={};pages={};search_records=[];release_candidates=set();topic_rows=defaultdict(list)
    common_groups,common_map,shared_removed,shared_unique=common_pool(d);lookup={s["id"]:s for s in d["stores"]}
    css='<link rel="stylesheet" href="expansion100.css">'
    def finish(name,title,parts,description):
        raw=close(page(title)+parts).replace('</head>',css+'</head>',1)
        pages[name]=head(raw,name,description,structured=True)
    def locorder(s):
        pref,city=area(s['address'])
        return (PREFS.index(pref) if pref in PREFS else 47,city,s['name'])
    def area_text(batch):
        names=list(dict.fromkeys(area(s['address'])[0] or '所在地別' for s in batch))
        return '・'.join(names)
    same_addr=defaultdict(list)
    def addr_key(s):
        a=unicodedata.normalize('NFKC',s['address'])
        a=re.sub(r'[\s　]','',a);a=re.sub('[−‐‑‒–—―ｰー]','-',a)
        return s['brand_id'],a
    for s in d['stores']:same_addr[addr_key(s)].append(s)
    same_addr_groups=[v for v in same_addr.values() if len(v)>1]
    def same_address_note(s):
        peers=[q for q in same_addr[addr_key(s)] if q['id']!=s['id']]
        if not peers:return ''
        return '<br><small>同じ所在地表記の別掲載窓口：'+E('、'.join(q['name'] for q in peers))+'（独立した物理施設数とは区別）</small>'
    def location_item(s):
        feature=''
        if s['id'] in distinctions:
            lab,k,r=distinctions[s['id']]
            if len(r['value'])<=130:
                feature='<br><small>比較条件：'+E(lab)+'・'+E(CONDITION_LABELS.get(k,k))+'：'+E(clean_public(r['value']))+'｜'+refs(r)+'</small>'
        if not feature and not verified_services(s):
            choices=[(k,r) for k in ('unique_features','service_list','equipment_list') for r in s['fields'].get(k,[]) if r['scope'] in DIRECT and r['status'] in ('確認済み','条件付き') and 5<=len(r['value'])<=130]
            if choices:
                k,r=choices[0];feature='<br><small>個店案内：'+E(clean_public(r['value']))+'｜'+refs(r)+'</small>'
        return f'<li><a href="{E(targets[s["id"]])}"><strong>{E(s["name"])}</strong></a><br>{E(reasons[s["id"]])}'+feature+f'<br><small>{E(s["address"])}｜<a href="{E(s["location_ref"])}" rel="nofollow">所在地の根拠（{E(s["location_date"])}）</a></small>'+same_address_note(s)+'</li>'
    count_by_topic=Counter();count_by_brand_topic=defaultdict(Counter)
    # Precompute direct and listing-only topics, without using conditions from
    # another store or unnamed service.
    tm={s['id']:topic_matches(s,verified_services(s)) for s in d['stores']}
    analysis=Analysis(d['stores'],tm)
    parity=Parity(d['stores'],analysis,legacy=legacy)
    fuel_examples=fuel_tariffs(d['stores']);course_examples=course_records(d['stores'])
    independent,quality_gate=parity.independent_gate(independent)
    review['parity_gate_consolidated']=parity.stats['independent_consolidated']
    review['parity_gate_kept']=len(independent)
    for bid,stores0 in sorted(by.items()):
        stores=sorted(stores0,key=locorder);label=stores[0]['brand'];f=freqs[bid]
        pooled=[s for s in stores if s['id'] not in independent]
        rendered={s['id']:detail(s,reasons,distinctions,common_map=common_map) for s in pooled}
        batches=[];batch=[];used=0
        for s in pooled:
            size=len(rendered[s['id']].encode('utf-8'))+1800
            if batch and (len(batch)>=12 or used+size>220000):
                batches.append(batch);batch=[];used=0
            batch.append(s);used+=size
        if batch:batches.append(batch)
        direct=len(batches)==1 and len(pooled)<=3 and used<150000
        for i,batch in enumerate(batches,1):
            name=slug(bid) if direct else chunk(bid,i)
            for s in batch:targets[s['id']]=name+'#'+anchor(s)
            if not direct:
                at=area_text(batch);answer,topics=regional_answer(batch);body=[f'<p><a href="{HUB}">100ブランド比較</a> / <a href="{slug(bid)}">{E(label)}の比較・店舗一覧</a>。{E(at)}の選定店舗を、確認できたサービス・設備・条件で比較します。</p>',
                    '<p>'+E(label)+'（'+E(at)+'）：'+E(answer)+'</p>']
                if i>1:body.append('<a href="'+chunk(bid,i-1)+'">前の地域・店舗</a>　')
                if i<len(batches):body.append('<a href="'+chunk(bid,i+1)+'">次の地域・店舗</a>')
                body.extend(rendered[s['id']] for s in batch)
                finish(name,f'{label} {at}の選定店舗・利用条件（{i}/{len(batches)}）',body,f'{label}の{at}、掲載{len(batch)}拠点の利用条件・公式根拠。'+(f'主な比較対象：{topics}。' if topics else '施設案内の比較候補。')+f'第{i}ページ。')
        for s in stores:
            if s['id'] not in independent:continue
            name=store_path(s);targets[s['id']]=name+'#'+anchor(s)
            direct_labels=verified_services(s)
            body=[f'<p><a href="{HUB}">100ブランド比較</a> / <a href="{slug(bid)}">{E(label)}の店舗比較</a></p>',
                  '<section><h2>'+E(full_store_name(s))+'で確認できるサービス</h2><p>'+E(full_store_name(s))+'の個店資料で確認したサービス：'+E('・'.join(sorted(direct_labels)))+'。以下は適用条件の掲載例で、受付・予約の確約ではありません。</p>']
            for lab,k,r in examples(s,sorted(direct_labels),2):
                body.append('<p><strong>'+E(lab)+'・'+E(CONDITION_LABELS[k])+'：</strong>'+E(clean_public(r['value']))+' <small>'+E(r['status'])+'｜'+E(SCOPES[r['scope']])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></p>')
            body.append('</section>')
            body.extend(['<p>'+same_address_note(s)+'</p>' if same_address_note(s) else '',detail(s,reasons,distinctions,True,common_map),comparison_markup(s,comparisons,slug(bid)),'<!--analysis:'+s['id']+'-->'])
            display=s['name'] if unicodedata.normalize('NFKC',s['name']).strip().startswith(unicodedata.normalize('NFKC',label).strip()) else label+' '+s['name']
            finish(name,display+'でできること',body,display+'（'+s['address']+'）の'+('・'.join(sorted(direct_labels)[:2]))+'等の個店条件と他店比較、根拠。')
            # Strict candidate gate: only reviewed standalone selection. Not
            # an approval to publish or index.
            release_candidates.add(name)
        common_name=None
        if bid in common_groups:
            common_name='expansion100-common-'+str(bid).zfill(3)+'.html'
            body=[f'<p><a href="{HUB}">100ブランド比較</a> / <a href="{slug(bid)}">{E(label)}の店舗一覧</a></p>',
                  '<p>複数の選定店舗で、サービス名・条件・値・出典・確認日・適用範囲の記録が完全に同じ場合に限り、条件をここにまとめました。対象一覧にない店舗に転用しません。</p>']
            for aid,ids,entries in common_groups[bid]:
                body.append(f'<section id="{E(aid)}"><h2>同じ条件の根拠がある対象{len(ids)}拠点</h2><details><summary>対象店舗一覧</summary><ul>'+''.join(f'<li><a href="{E(targets[sid])}">{E(lookup[sid]["name"])}</a></li>' for sid in ids)+'</ul></details><dl>')
                for key,r in entries:
                    _,lab,k,*unused=key
                    body.append('<dt>'+E(lab)+'・'+E(CONDITION_LABELS.get(k,k))+'</dt><dd><p>'+E(clean_public(r['value']))+'<br><small>'+E(r['status'])+'｜'+E(SCOPES[r['scope']])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></p></dd>')
                body.append('</dl></section>')
            finish(common_name,f'{label} 対象店舗共通の利用条件と根拠',body,f'{label}の対象店舗に同一の根拠があるサービス条件を、適用店舗の一覧とともに整理。')
        part=[f'<p><a href="{HUB}">100ブランド比較</a>。選定{len(stores)}店舗のサービス・利用条件の案内。全国の全店舗や提供率ではありません。</p>']
        if common_name:part.append('<p><a href="'+common_name+'">選定店舗に共通する利用条件・対象店舗の確認</a></p>')
        if f:
            part.append('<h2>選定店舗におけるサービスの違い</h2><ul>'+''.join(f'<li>{E(l)}：{n}/{len(stores)}店舗に個店条件の根拠</li>' for l,n in sorted(f.items(),key=lambda q:(-q[1],q[0])))+'</ul>')
            # Concrete cross-store conditions make the company hub more than a
            # directory. Show two independent store examples with own citations.
            samples=[];seen=set()
            for s in stores:
                if s['id'] not in distinctions:continue
                lab,k,r=distinctions[s['id']]
                sig=(lab,k,r['value'])
                if sig in seen:continue
                seen.add(sig);samples.append((s,lab,k,r))
                if len(samples)>=4:break
            if len(samples)>=2:
                part.append('<h2>選定店舗ごとの実用的な条件差</h2><p>次の条件は掲載例です。対象サービス・料金範囲や時期が異なるため、単純な優劣を断定しません。</p><div style="overflow-x:auto"><table><thead><tr><th>店舗</th><th>サービス・条件</th><th>公式根拠のある内容</th></tr></thead><tbody>')
                for s,lab,k,r in samples:
                    part.append('<tr><td><a href="'+E(targets[s['id']])+'">'+E(s['name'])+'</a></td><td>'+E(lab)+'・'+E(CONDITION_LABELS.get(k,k))+'</td><td>'+E(clean_public(r['value']))+'<br><small>'+E(r['status'])+'｜'+refs(r)+'</small></td></tr>')
                part.append('</tbody></table></div>')
                direct_count=sum(bool(verified_services(q)) for q in stores)
                if len(stores)>=2 and direct_count*2>=len(stores):release_candidates.add(slug(bid))
                else:analysis.stats['weak_brand_candidates_held']+=1
        # Distinguish the backed locations from directory leads. Large chains
        # use their existing regional chunk links instead of three copies of
        # the same directory (brand, purpose and location section).
        for title,subset in [('個店サービスの根拠がある選定店舗',[q for q in stores if verified_services(q)]),
                             ('施設案内から比較する選定拠点',[q for q in stores if not verified_services(q)])]:
            if not subset:continue
            part.append('<h2>'+E(title)+'（'+str(len(subset))+'拠点）</h2>')
            byarea=defaultdict(list)
            for q in subset:byarea[area(q['address'])[0] or '所在地別'].append(q)
            for pref,ss in byarea.items():
                part.append('<section><h3>'+E(pref)+'（'+str(len(ss))+'拠点）</h3>')
                if len(stores)<=60 or len(ss)<=3:
                    part.append('<ul class="exp100-list">'+''.join(location_item(q) for q in ss)+'</ul>')
                else:
                    # Show all independent pages and a bounded sample of pooled
                    # locations; links to every regional page preserve access.
                    selected=[q for q in ss if q['id'] in independent]
                    for q in ss:
                        if q not in selected and len(selected)<3:selected.append(q)
                    part.append('<ul class="exp100-list">'+''.join(location_item(q) for q in selected)+'</ul>')
                    pages_for=list(dict.fromkeys(targets[q['id']].split('#')[0] for q in ss if q['id'] not in independent))
                    if pages_for:
                        part.append('<p>地域の店舗別・条件根拠一覧：'+' / '.join('<a href="'+E(path)+'">'+str(j+1)+'</a>' for j,path in enumerate(pages_for))+'</p>')
                part.append('</section>')
        if label=='コメリ' and fuel_examples:part.append('<p><a href="expansion100-purpose-kerosene-delivery.html#dated-fuel-comparison">郵便番号別の灯油宅配価格比較</a>。同日・配送方式・注文単位をそろえた価格例。</p>')
        if label=='PARTS CLUB' and course_examples:part.append('<p><a href="expansion100-purpose-accessory-workshop.html#dated-course-comparison">2027年1月の店舗別ビーズ講習会料金比較</a>。開催回の材料費と講習費を区別。</p>')
        if direct:part.extend(rendered[s['id']] for s in pooled)
        for s in stores:
            pref,city=area(s['address']);municipality=geo()['areas'].get(s['address'],{}).get('municipality','');topic_map={}
            for k,obj in tm[s['id']].items():
                labels=obj['labels'];direct_evidence=bool(labels)
                sample=examples(s,labels,1) if labels else []
                if sample:
                    lab,field,r=sample[0];hint=lab+'・'+CONDITION_LABELS.get(field,field)+'：'+clean_public(r['value'])
                    source=r['url'];path=targets[s['id']].split('#')[0]+'#'+slug_label(s,lab)
                elif obj['menu']:
                    field,r=obj['menu'][0];hint=clean_public(r['value']);source=r['url'];path=targets[s['id']]
                else:hint='';source='';path=targets[s['id']]
                conditions,condition_evidence=search_conditions(s,labels)
                options=[]
                for lab in labels:
                    c,ev=search_conditions(s,[lab]);ex=examples(s,[lab],1)
                    opt_hint=lab+'・'+CONDITION_LABELS.get(ex[0][1],ex[0][1])+'：'+clean_public(ex[0][2]['value']) if ex else hint
                    options.append(dict(label=lab,path=targets[s['id']].split('#')[0]+'#'+slug_label(s,lab),conditions=c,conditionEvidence=ev,limits=numeric_limits(s,[lab]),hint=opt_hint,source=ex[0][2]['url'] if ex else source))
                topic_map[k]=dict(direct=direct_evidence,labels=labels,path=path,hint=hint,source=source,conditions=conditions,conditionEvidence=condition_evidence,options=options,menuLead=bool(obj['menu']))
                topic_rows[k].append((s,obj))
                if direct_evidence:count_by_topic[k]+=1
                if direct_evidence:count_by_brand_topic[bid][k]+=1
            menu=[clean_public(r['value']) for k in ('service_list','equipment_list') for r in s['fields'].get(k,[]) if len(r['value'])<=350][:3]
            search_records.append(dict(name=s['name'],brand=label,address=s['address'],prefecture=pref,city=city,municipality=municipality,path=targets[s['id']],services=sorted(verified_services(s)),menu=menu,topics=topic_map,reason=reasons[s['id']]))
        direct_n=sum(bool(verified_services(q)) for q in stores)
        brand_title=f'{label}｜個店根拠のある{direct_n}拠点のサービス比較' if direct_n else f'{label}｜選定施設の案内と所在地'
        finish(slug(bid),brand_title,part,f'{label}の選定{len(stores)}拠点。個店サービスの根拠がある{direct_n}拠点と施設案内の掲載範囲を区別し、地域別の根拠と確認日を整理。')
    # All target anchors are now available, including stores in later brands.
    from tools.near_review import new_focus
    near_records={}
    for sid in sorted(independent):
        s=lookup[sid];path=store_path(s)
        from tools.expansion100_focus import focus,brand_comparison,GROUPS,guide_path,group_anchor
        focused,n=focus(s,lookup,targets,refs)
        if n:
            analysis.stats['focused_comparison_pages']+=1;analysis.stats['focused_comparison_axes']+=n
        priority,records_near=new_focus(s,targets,refs)
        if records_near:
            near_records[path]=records_near
            pages[path]=pages[path].replace('</h1>','</h1>'+priority,1)
        pages[path]=pages[path].replace('<!--analysis:'+sid+'-->',focused+analysis.store_markup(s,targets,refs))
    for path,body in list(pages.items()):
        if '<!--profile:' in body:
            pages[path]=re.sub(r'<!--profile:([a-f0-9]+)-->',lambda m:parity.compact_markup(lookup[m[1]],targets),body)
    assert parity.stats['rendered_profiles']==len(d['stores'])
    # Add genuinely comparable monetary groups to the applicable brand pages.
    for bid in by:
        path=slug(bid)
        focused_brand,brand_axes=brand_comparison(bid,lookup,targets,refs)
        analysis.stats['focused_brand_axes']+=brand_axes
        focused_link=''
        if focused_brand:
            group=next(g for g in GROUPS if lookup[g[1][0]]['brand_id']==bid)
            gp=guide_path(group);title=group[0]
            # Put the actual sourced matrix on one focused primary guide, not
            # copied to each location and also to the generic brand directory.
            part=['<p>'+E(lookup[group[1][0]]['brand'])+'の選定'+str(len(group[1]))+'拠点の比較。公式根拠にある項目を利用目的別に整理しました。予約成立・現在の空き・全店提供を保証しません。<a href="'+path+'">ブランドの地域別一覧</a>。</p>',focused_brand]
            if group[1][0]=='07bc36b43e4c9b58':
                part.append('<p>JUNGLIA OKINAWAの当日配送欄と預かり欄で締切時刻の記載が異なります。遅い方で間に合うと判定しません。<a href="'+E(targets['9e4084e27a36abd2'])+'">当該窓口の根拠を確認</a>。</p>')
            finish(gp,title+'｜選定拠点の個別条件比較',part,title+'。'+E(lookup[group[1][0]]['brand'])+'の対象窓口・公式根拠・制限を比較。')
            release_candidates.add(gp)
            focused_link='<section id="'+group_anchor(group)+'"><h2>'+E(title)+'</h2><p><a href="'+gp+'">具体的な条件と個店根拠を一つの表で比較</a>。</p></section>'
            analysis.stats['focused_primary_guides']+=1
        addition=focused_link+parity.brand_reference_markup(bid,targets)+analysis.brand_markup(bid,targets,refs)
        if addition:pages[path]=pages[path].replace('</main>',addition+'</main>',1)
        groups=[g for g in analysis.price_groups if g[0]==bid]
        if groups:
            path=slug(bid)
            pages[path]=pages[path].replace('</main>','<section><h2>同じ記載区分の公表金額比較</h2>'+analysis.price_markup(groups[:12],targets,refs)+'</section></main>',1)
    # Purpose-first cross-brand answer pages: only documented service or
    # explicit facility menu leads are included, never silently interchangeable.
    purpose_pages={};legacy={'wood':'purpose-own-wood.html','tool-rental':'purpose-drill-2n.html','truck':'purpose-heavy-truck.html','shoe':'purpose-shoe.html','pet-hotel':'purpose-pet-overnight.html','pet-groom':'purpose-pet-groom.html','bike':'purpose-bike-today.html','tire':'purpose-tire-general.html','photo':'purpose-photo-print.html','reform':'purpose-remodel-home.html','embroidery':'embroidery-report.html'}
    for k,(title,pat,aliases) in TOPICS.items():
        rr=topic_rows[k];confirmed=[(s,o)for s,o in rr if o['labels']];leads=[(s,o)for s,o in rr if not o['labels']]
        brands_counter=Counter(s['brand'] for s,o in confirmed)
        if len(confirmed)<2:continue
        p=topic_path(k);purpose_pages[k]=p
        # Select diverse brands and differing conditions, not first ten
        # duplicate instances of a common price. Include explicit citations.
        ex=[];seen_brand=set();seen_fact=set()
        bybrand=defaultdict(list)
        for s,obj in confirmed:
            selected_examples=examples(s,obj['labels'],12 if k in ('shoe','bag') else 3)
            if k in ('shoe','bag'):
                pat=r'靴|かかと|ヒール|ソール|シューズ' if k=='shoe' else r'かばん|鞄|バッグ|傘|革製品|ファスナー'
                selected_examples=[(lab,field,r) for lab,field,r in selected_examples if re.search(pat,r['value'])]
            for lab,field,r in selected_examples:
                if len(r['value'])<=270:bybrand[s['brand']].append((s,lab,field,r))
        for bn,rows in sorted(bybrand.items(),key=lambda x:(-len(x[1]),x[0])):
            if not rows:continue
            entry=min(rows,key=lambda x:(x[2] not in ('eligible_user','carry_in','fee','reservation','prohibited','service_hours'),x[3]['status']=='要問い合わせ',len(x[3]['value'])))
            ex.append(entry);seen_brand.add(bn);seen_fact.add((entry[1],entry[2],entry[3]['value']))
            if len(ex)>=8:break
        if len(ex)<4:
            for s,obj in confirmed:
                fallback=examples(s,obj['labels'],12 if k in ('shoe','bag') else 3)
                if k in ('shoe','bag'):fallback=[(lab,field,r) for lab,field,r in fallback if re.search(r'靴|かかと|ヒール|ソール|シューズ' if k=='shoe' else r'かばん|鞄|バッグ|傘|革製品|ファスナー',r['value'])]
                for lab,field,r in fallback:
                    sig=(lab,field,r['value'])
                    if sig in seen_fact or any(x[0]['id']==s['id'] for x in ex):continue
                    ex.append((s,lab,field,r));seen_fact.add(sig)
                    if len(ex)>=6:break
                if len(ex)>=6:break
        part=[f'<p><a href="{HUB}">100ブランド比較</a>。{E(title)}の提供内容を、個店の公式案内と利用条件の根拠から確認する比較ページです。</p>',
              f'<section><h2>確認できた範囲</h2><p>選定店舗のうち、<strong>{len(brands_counter)}ブランド・{len(confirmed)}拠点</strong>に対象サービスの個店条件の根拠があります。別に施設案内上の候補{len(leads)}拠点を区別しています。全国の件数、個人の特定条件に合う件数、予約成立を意味しません。</p></section>']
        if k in legacy:
            part.append(f'<p>DCM・コーナンの別調査では <a href="{legacy[k]}">関連する利用目的の判定・比較</a> も確認できます。両調査の母集団は別です。</p>')
        if ex:
            part.append('<section><h2>具体的な利用条件の比較</h2><p>個店・サービス・適用条件の掲載例を並べます。単純な優劣や全店舗共通の料金として扱いません。</p><div style="overflow-x:auto"><table><thead><tr><th>店舗</th><th>サービス・条件</th><th>根拠のある条件</th></tr></thead><tbody>')
            for s,lab,field,r in ex:
                link=targets[s['id']].split('#')[0]+'#'+slug_label(s,lab)
                part.append(f'<tr><th scope="row"><a href="{E(link)}">{E(s["brand"])} {E(s["name"])}</a><br><small>{E(s["address"])}</small></th><td>{E(lab)}・{E(CONDITION_LABELS[field])}</td><td>{E(clean_public(r["value"]))}<br><small>{E(r["status"])}｜{E(SCOPES[r["scope"]])}'+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></td></tr>')
            part.append('</tbody></table></div></section>')
        part.append(parity.legacy_topic_markup(k))
        part.append(analysis.scenario_markup(k,targets,refs))
        if k=='truck':
            from tools.near_review import truck_review
            focused_truck,truck_count=truck_review(confirmed,targets,refs)
            if truck_count:part.append(focused_truck);analysis.stats['near_truck_examples']=truck_count
        if k=='kerosene-delivery':part.append(fuel_markup(fuel_examples,targets,refs))
        if k=='accessory-workshop':part.append(course_markup(course_examples,targets,refs))
        if k=='pet-hotel':part.append('<p><a href="'+PET_GUIDE+'">コーナン・DCMと追加ブランドのペットホテル8条件比較</a>。猫、大型犬、年齢、初回予約、連泊、投薬、夜間管理などの根拠を比べます。</p>')
        if k=='pet-groom' and analysis.wash:
            seen=set();wash=[]
            for w in analysis.wash:
                sig=(w[0]['brand_id'],w[3])
                if sig not in seen:seen.add(sig);wash.append(w)
            part.append('<section><h2>セルフウォッシュ60分の掲載料金試算</h2>'+analysis.wash_markup(wash,targets,refs)+'</section>')
        part.append(analysis.combination_markup(k,targets))
        part.append('<h2>ブランドごとの掲載範囲</h2><ul>'+''.join(f'<li><a href="{slug(next(s["brand_id"] for s,o in confirmed if s["brand"]==b))}">{E(b)}</a>：{n}拠点</li>' for b,n in brands_counter.most_common())+'</ul>')
        regions=defaultdict(list)
        for s,obj in sorted(confirmed,key=lambda q:locorder(q[0])):regions[area(s['address'])[0] or '所在地別'].append((s,obj))
        part.append('<h2>都道府県別の店舗・窓口</h2>')
        for pre,locs in regions.items():
            part.append(f'<details><summary>{E(pre)}（{len(locs)}拠点）</summary><ul>'+''.join(f'<li><a href="{E(targets[s["id"]].split("#")[0]+"#"+slug_label(s,obj["labels"][0]))}">{E(s["brand"])} {E(s["name"])}</a>｜{E(area(s["address"])[1] if k in ("shoe","bag") else s["address"])}｜{E("・".join(obj["labels"]))}</li>' for s,obj in locs)+'</ul></details>')
        if leads:
            part.append('<details><summary>施設案内に対象サービスの記載がある候補（個店条件の確定とは別）</summary><ul>'+''.join(f'<li><a href="{E(targets[s["id"]])}">{E(s["brand"])} {E(s["name"])}</a>｜{E(s["address"])}</li>' for s,obj in leads)+'</ul></details>')
        finish(p,title+'が利用できる店舗・窓口の比較',part,f'{title}について、{len(brands_counter)}ブランド、選定{len(confirmed)}拠点の個店の利用条件・根拠・地域別の候補を比較。')
        if len(brands_counter)>=2 and len(ex)>=2:
            # Overlapping repairs need a clearly differentiated, object-specific
            # answer; keep sparse/ambiguous evidence as a linked review page.
            if k in ('shoe','bag') and len({(x[1],x[2],x[3]['value']) for x in ex})<4:analysis.stats['purpose_overlap_held']+=1
            else:release_candidates.add(p)
        elif k=='kerosene-delivery' and len(fuel_examples)>=10:release_candidates.add(p)
    petparts,petstats=parity.pet_guide(targets,refs)
    finish(PET_GUIDE,'ペットホテル8条件の個店比較｜DCM・コーナンと追加ブランド',petparts,'猫・大型犬・年齢・初回予約・事前練習・連泊・投薬・夜間スタッフの条件を、既存157店と追加ブランドの個店根拠から比較。')
    finish(CONDITION_HUB,'具体的な利用条件から店舗を探す',parity.condition_guide(targets,refs),'選定100ブランドの具体的な利用条件・制限を、サービス・地域・個店根拠から比較する利用目的案内。')
    release_candidates.update((PET_GUIDE,CONDITION_HUB))
    part=['<p>街でできることを、店舗や窓口ごとの根拠から探せる比較一覧です。既存のDCM・コーナン・追加7社の集計とは別の調査範囲です。</p>',
          f'<p>調査候補{d["stats"]["candidates"]:,}件、掲載する選定拠点{len(d["stores"]):,}件、{len(by)}ブランド。個別ページは独立した利用条件の差がある店舗だけに設け、類似店舗は比較ページにまとめました。</p>',
          '<p>一覧の掲載数は調査範囲内の件数です。利用できるという保証や全国の提供率ではありません。地域分類は店舗の所在地表記と<a href="https://www.post.japanpost.jp/service/search/zipcode/download/utf-zip.html" rel="nofollow">日本郵便の公式郵便番号一覧</a>（2026年11月30日更新）を照合しています。</p>']
    part.append(f'<p>同ブランドで所在地表記が一致するものは{len(same_addr_groups)}組・{sum(len(v) for v in same_addr_groups)}掲載窓口あります。別区画・別窓口を含むため、物理施設の重複を除いた件数とは異なります。</p>')
    region_options=''.join('<option value="'+E(x)+'">'+E(x)+'</option>' for x in PREFS)
    purpose_options=''.join('<option value="'+E(k)+'">'+E(t[0])+'</option>' for k,t in TOPICS.items() if k in purpose_pages)
    part.append('<section id="expansion100-search"><h2>地域・目的から探す</h2><p>自然な言葉・地域・店舗名で候補を絞り込みます。指定条件は根拠のある範囲のみ表示し、個店の予約成立や実利用は保証しません。</p><form id="exp100-search-form" role="search"><label for="exp100-q">店舗・地域・サービス</label> <input id="exp100-q" type="search" placeholder="例：東京都内で猫を一泊預けたい"><br><label for="exp100-region">都道府県</label> <select id="exp100-region"><option value="">指定なし</option>'+region_options+'</select><br><label for="exp100-purpose">利用目的</label> <select id="exp100-purpose"><option value="">指定なし</option>'+purpose_options+'</select> <button>検索</button></form><p id="exp100-search-status" role="status" aria-live="polite"></p><ul id="exp100-results"></ul><button id="exp100-prev" type="button" disabled>前の20件</button> <button id="exp100-next" type="button" disabled>次の20件</button><noscript>下の目的・ブランド一覧から店舗を探せます。</noscript></section><script src="expansion100-search.js" defer></script>')
    part.append('<section><h2>利用条件を比較する際の判断基準</h2><p>対象サービスと条件の根拠が一致する記録だけを集計し、条件の記載がない拠点を利用不可と扱いません。同じ拠点に複数サービスが掲載されても同時利用は保証せず、料金比較は同一の記載区分または明示された利用時間での試算に限定します。</p></section>')
    part.append('<section><h2>具体的な条件から比較する</h2><p><a href="'+CONDITION_HUB+'">具体条件別の根拠・地域別候補一覧</a>／<a href="'+PET_GUIDE+'">ペットホテルの8条件をDCM・コーナンと比較</a>。選定全拠点の案内に利用目的・条件の比較カードを設けています。</p></section>')
    part.append('<section><h2>利用目的別の比較</h2><ul>'+''.join(f'<li><a href="{p}">{E(TOPICS[k][0])}</a>（{count_by_topic[k]}拠点に個店条件の根拠）</li>' for k,p in purpose_pages.items())+'</ul></section>')
    part.append('<section><h2>ブランド別一覧（100ブランド）</h2><ul>'+''.join(f'<li><a href="{slug(bid)}">{E(stores[0]["brand"])}</a>（選定{len(stores)}拠点）</li>' for bid,stores in sorted(by.items()))+'</ul></section>')
    finish(HUB,'100ブランドの店舗・サービス比較',part,'日本国内の店舗や施設で利用できるサービスを、選定100ブランドの個店条件と公式資料に基づき比較する一覧。')
    release_candidates.add(HUB)
    write(out,'expansion100.css','.exp100-list li{margin:1rem 0;line-height:1.6}.purpose dt{font-weight:bold;margin:.6rem 0}.purpose dd{margin:0 0 .65rem 0;padding-left:.5rem}.purpose dd p{margin:.25rem 0 .8rem}.purpose details{background:white;padding:.7em;border:1px solid #ddd;border-radius:5px}.purpose summary{cursor:pointer;font-weight:600}.purpose section{scroll-margin-top:1rem}.purpose small{overflow-wrap:anywhere}#exp100-search-form input,#exp100-search-form select{max-width:100%;margin:.4rem 0}.purpose table td{overflow-wrap:anywhere}@media(max-width:600px){.purpose{padding:.75rem}.purpose section{padding:.7rem}.purpose dd{padding-left:0}}')
    cfg=dict(schema='expansion100-search-v2',topics={k:dict(title=t[0],aliases=t[2]) for k,t in TOPICS.items()},prefectures=PREFS,cities={**CITY_PREF,**geo()['cities']},cityCandidates=geo().get('city_candidates',{}),brands=[v[0]['brand'] for v in by.values()],records=search_records)
    from tools.search_compact import compact_config
    write(out,'data/expansion100-search.json',json.dumps(cfg,ensure_ascii=False,separators=(',',':')))
    write(out,'data/expansion100-search-compact.json',json.dumps(compact_config(cfg),ensure_ascii=False,separators=(',',':')))
    write(out,'expansion100-search.js',(ROOT/'tools/expansion100-search.js').read_text())
    for p,body in pages.items():write(out,p,body)
    assert set(targets)=={s['id'] for s in d['stores']}
    from tools.expansion100_focus import GROUPS
    focus_support={store_path(lookup[sid]) for group in GROUPS for sid in group[1]}
    release_candidates-=focus_support
    assert release_candidates<=set(pages)
    return dict(d['stats'],editorial_rewrite=d['editorial_rewrite'],near_threshold_review=near_records,brands=len(by),standalone=len(independent),consolidated=len(d['stores'])-len(independent),comparison_pages=len(pages)-len(independent)-len(purpose_pages)-len(common_groups)-3,purpose_pages=len(purpose_pages),html_pages=len(pages),review=review,shared_repeated_observations_omitted=shared_removed,shared_unique_conditions=shared_unique,shared_pages=len(common_groups),region_classification=geo()['counts'],same_address_groups=len(same_addr_groups),same_address_records=sum(len(v) for v in same_addr_groups),release_candidates=sorted(release_candidates),release_candidate_count=len(release_candidates),decision_analysis=dict(analysis.stats),parity_analysis=dict(parity.stats),cross_cohort_pet=petstats,condition_guides=2,dated_fuel_examples=len(fuel_examples),dated_course_examples=len(course_examples))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--project',required=True);args=ap.parse_args();d=save_projection(args.project);by,ids,reasons,freqs,distinctions,comparisons,review=classify(d)
    print('brands',len(by),'standalone',len(ids),'consolidated',len(d['stores'])-len(ids))

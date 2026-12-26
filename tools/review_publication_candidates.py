"""Read-only triage of publication candidates. A reference is NOT permission.

Separates direct outbound links from evidence lineage. Mixed-source cells are
not automatically cleared: other references may support a different fact or
scope. A noindex page is still public if deployed. Shared/downloadable files
must pass rights review before any production release.
"""
import argparse,csv,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from tools.build_purpose_analysis import read
from tools.build_public import verify,DOMAIN,RELEASE_FOUNDATIONS,storefile,purposefile
from tools.source_rights import file_references,POLICY

COMMERCIAL={'www.kohnan-eshop.com','dcm-diyclub.com'}
COPYRIGHT_ONLY={'www.dcm-hc.co.jp','contents.kohnan-eshop.com'}
def host(url):
    try:return urlsplit(url).hostname
    except (ValueError,TypeError):return None

def inspect(out,manifest,p,detail):
    # Technical review only. Existing verify enforces all internal href/anchor
    # reachability, canonical/meta consistency and current noindex.
    verify(out,manifest['approved_pages'])
    if manifest['mode']!='review_noindex' or manifest['approved_pages']:
        raise ValueError('Expected unapproved review build')
    sources={x['id']:x for x in [*p['sources'],*detail['sources']]}
    rules={r['id']:r for r in p['rules']}
    def ref_hosts(ids):return {host(sources[s]['url']) for s in ids if s in sources}-{None}
    def value_hosts(v):
        h=ref_hosts([v.get('source_id')])
        if v.get('source_url'):h.add(host(v['source_url']))
        if v.get('rule_id') in rules:h.update(ref_hosts(rules[v['rule_id']]['evidence_ids']))
        return h-{None}
    def route_hosts(r):
        ids=list(r.get('specific_source_ids',[]))
        if r.get('availability_notice_source_id'):ids.append(r['availability_notice_source_id'])
        for rid in r.get('rule_ids',[]):
            if rid in rules:ids+=rules[rid]['evidence_ids']
        return ref_hosts(ids)
    store_hosts=defaultdict(set);purpose_hosts=defaultdict(set)
    field_queue=[];known_cells=0;no_lineage=[]
    exact_host_counts=Counter()
    for r in p['condition_matrix']:
        for field,values in r['fields'].items():
            known_cells+=1
            hs=set().union(*(value_hosts(v) for v in values))
            store_hosts[r['store_id']].update(hs)
            exact_host_counts.update(hs)
            if not hs:no_lineage.append([r['store_id'],r['service_id'],field])
            if hs&COMMERCIAL:
                field_queue.append({'store_id':r['store_id'],'service_id':r['service_id'],'field':field,
                     'commercial_hosts':sorted(hs&COMMERCIAL),'other_hosts':sorted(hs-COMMERCIAL),
                     'category':'mixed_review' if hs-COMMERCIAL else 'only_commercial_terms_hosts',
                     'source_ids':sorted({str(v['source_id']) for v in values if v.get('source_id')}),
                     'rule_ids':sorted({str(v['rule_id']) for v in values if v.get('rule_id')}),
                     'status':'pending_scope_or_permission_review'})
    route_queue=[]
    for row in p['results']:
        hs=set().union(*(route_hosts(rt) for rt in row['routes']))
        store_hosts[row['store_id']].update(hs)
        purpose_hosts[row['scenario_id']].update(hs)
        if hs&COMMERCIAL:
            route_queue.append({'store_id':row['store_id'],'scenario_id':row['scenario_id'],'existing_status':row['status'],
                                'commercial_hosts':sorted(hs&COMMERCIAL),'status':'pending_review_not_invalid'})
    for q,v in p['condition_questions'].items():
        for row in v['results']:
            hs=ref_hosts([e.get('source_id') for e in row['evidence']])
            store_hosts[row['store_id']].update(hs);purpose_hosts[q].update(hs)
    for sid,v in p['stores'].items():
        store_hosts[sid].add(host(v['source_url']))
    store_by_path={storefile(s):s for s in p['stores']}
    q_by_path={purposefile(q):q for q in [*p['scenarios'],*p['condition_questions']]}
    paths=sorted(set(manifest['candidate_pages'])|RELEASE_FOUNDATIONS)
    page_rows=[]
    for path in paths:
        fp=out/path
        direct={host(u) for u in file_references(fp)}-{None,'mainitiworakunisuru.com','www.mainitiworakunisuru.com','schema.org'}
        if path in store_by_path:
            kind='store';dep=store_hosts[store_by_path[path]]
        elif path in q_by_path:
            kind='purpose';dep=purpose_hosts[q_by_path[path]]
        else:
            kind='foundation' if path in RELEASE_FOUNDATIONS else 'comparative'
            # Global summaries/links/data downloads are not independent approvals.
            dep=set()
        allh=direct|dep
        page_rows.append({'path':path,'kind':kind,'technical_review':'pass_local',
                          'direct_hosts':sorted(direct),'model_evidence_hosts':sorted(dep),
                          'commercial_direct_hosts':sorted(direct&COMMERCIAL),
                          'commercial_evidence_hosts':sorted(dep&COMMERCIAL),
                          'copyright_policy_direct_hosts':sorted(direct&COPYRIGHT_ONLY),
                          'copyright_policy_evidence_hosts':sorted(dep&COPYRIGHT_ONLY),
                          'other_hosts':sorted(allh-COMMERCIAL-COPYRIGHT_ONLY),
                          'triage':'priority_commercial_terms' if allh&COMMERCIAL else 'copyright_or_other_source_scope_review',
                          'release_status':'hold_shared_artifact_rights_review',
                          'sha256':hashlib.sha256(fp.read_bytes()).hexdigest()})
    summary={'candidate_pages':len(paths),'local_technical_pass':len(page_rows),'approved_for_indexing':0,
             'direct_links_to_four_known_policy_hosts':sum(bool((set(r['direct_hosts'])&(COMMERCIAL|COPYRIGHT_ONLY))) for r in page_rows),
             'direct_links_to_commercial_terms_hosts':sum(bool(r['commercial_direct_hosts']) for r in page_rows),
             'model_evidence_commercial_terms_pages':sum(bool(r['commercial_evidence_hosts']) for r in page_rows),
             'direct_or_model_commercial_terms_pages':sum(r['triage']=='priority_commercial_terms' for r in page_rows),
             'known_condition_cells':known_cells,'unresolved_evidence_lineage_cells':len(no_lineage),
             'commercial_flag_cells':len(field_queue),'commercial_only_cells':sum(r['category']=='only_commercial_terms_hosts' for r in field_queue),
             'commercial_mixed_cells':sum(r['category']=='mixed_review' for r in field_queue),
             'commercial_flag_decision_rows':len(route_queue),'commercial_flag_decision_purposes':len({x['scenario_id'] for x in route_queue}),
             'source_hosts':manifest['source_rights_inventory']['host_count'],'source_urls':manifest['source_rights_inventory']['url_count']}
    return {'schema':'publication-candidate-review-1','data_version':p['data_version'],
            'review_artifact_sha256':manifest['source_rights_inventory']['review_artifact_sha256'],
            'summary':summary,'pages':page_rows,'field_review_queue':field_queue,'decision_review_queue':route_queue,
            'evidence_cell_counts_by_host':dict(exact_host_counts.most_common()),
            'unresolved_evidence_lineage':no_lineage,
            'note':'リンク自体とデータの利用を区別。候補行の根拠として参照したことは違反を意味しない。混合根拠を自動承認しない。共通JSON・CSV・旧版を含む実際の配信物の権利審査及び運営方針承認後にのみ公開する。'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--manifest',type=Path,required=True);ap.add_argument('--review-dir',type=Path,required=True);a=ap.parse_args()
    if a.out.resolve()==a.review_dir.resolve() or a.out.resolve() in a.review_dir.resolve().parents:raise ValueError('Review material must not be inside public output')
    m=inspect(a.out,json.loads(a.manifest.read_text()),read('data/purpose-analysis.json'),read('data/store-detail-additions-20261226.json'))
    a.review_dir.mkdir(parents=True,exist_ok=True)
    (a.review_dir/'candidate-review.json').write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
    for key,name in [('pages','candidate-pages.csv'),('field_review_queue','source-field-review.csv'),('decision_review_queue','source-decision-review.csv')]:
        rows=m[key]
        with (a.review_dir/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows({k:';'.join(v) if isinstance(v,list) else v for k,v in r.items()} for r in rows)
    print(json.dumps(m['summary'],ensure_ascii=False,indent=2))
if __name__=='__main__':main()

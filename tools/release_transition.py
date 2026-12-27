"""Review the actual index migration before changing a production sitemap.
The baseline is the observed current sitemap, not a claim of indexed status.
The plan never silently removes a previously listed path.
"""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data/production-index-baseline-20261228.json'
def digest(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def migration_plan(candidate_paths,quality_mapping,legacy_holds,out=None):
    base=json.loads(BASE.read_text());old=set(base['paths']);new=set(candidate_paths)
    drop=sorted(old-new)
    rows=[]
    for path in drop:
        explicit=quality_mapping.get(path)
        legacy=legacy_holds.get(path)
        if explicit:
            target=explicit['target'];reason='統合済みの比較ガイド。個別URLと根拠は保持。'
        elif legacy:
            target=legacy[0];reason='既存の比較先で根拠確認。個別資料は保持。'
        else:
            target=''
            reason='個別の索引維持・比較先・需要を運営者確認。自動除外しない。'
        rows.append({'path':path,'suggested_destination':target,'reason':reason,'destination_in_candidate_set':target.split('#')[0] in new if target else False,
                     'source_page_exists':(out/path).is_file() if out else None,'approval_status':'pending'})
    plan={'baseline':base,'proposed_paths':sorted(new),'retained':sorted(old&new),'new':sorted(new-old),'withdrawn':rows}
    plan['plan_sha256']=digest(plan)
    return plan
def require_migration_review(plan,approved,review):
    if not isinstance(review,dict):raise ValueError('Index migration review missing')
    old=set(plan['baseline']['paths']);target=set(approved)
    removed=sorted(old-target)
    if review.get('baseline_sha256')!=plan['baseline']['sitemap_sha256'] or review.get('plan_sha256')!=plan['plan_sha256'] or sorted(review.get('approved_paths',[]))!=sorted(target) or sorted(review.get('approved_withdrawals',[]))!=removed or not str(review.get('reviewed_on','')).strip():
        raise ValueError('Index migration approval must cover exact existing URL withdrawals and proposed URL set')
    choices=review.get('withdrawal_decisions',{})
    if set(choices)!=set(removed) or any(not isinstance(v,dict) or v.get('action') not in ('retain_detail_noindex','redirect_equivalent','remove_confirmed') or not str(v.get('reason','')).strip() for v in choices.values()):
        raise ValueError('Each old URL withdrawal requires a specific migration decision')
    # This release generator preserves individual URLs, it does not implement
    # redirects or deletion. Do not approve an action the runtime cannot honor.
    if any(v['action']!='retain_detail_noindex' for v in choices.values()):
        raise ValueError('Only retaining detail URLs with noindex is implemented; implement and verify other decisions separately')

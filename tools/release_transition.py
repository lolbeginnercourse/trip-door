"""Review the actual index migration before changing a production sitemap.
The baseline is the observed current sitemap, not a claim of indexed status.
The plan never silently removes a previously listed path.
"""
import hashlib,json
from datetime import date,timedelta,datetime
from zoneinfo import ZoneInfo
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
    # Two distinct modes: the quality-reviewed final candidate set, and
    # a temporary preservation of all *already* listed production URLs.
    # Temporary preservation does not promote them into quality candidates.
    plan={'baseline':base,'proposed_paths':sorted(new),'retained':sorted(old&new),'new':sorted(new-old),'withdrawn':rows,
          'staged_retention':{'paths':sorted(old|new),'temporarily_retained':sorted(old-new),
                              'automatic_withdrawals':0,'maximum_review_days':30,
                              'note':'旧既存URLのみ暫定維持可能。新規の低品質ページは追加不可。個別の運営者承認と再確認期限が必要。自動noindex化しない。'}}
    plan['plan_sha256']=digest(plan)
    return plan
def require_migration_review(plan,approved,review):
    if not isinstance(review,dict):raise ValueError('Index migration review missing')
    old=set(plan['baseline']['paths']);target=set(approved)
    removed=sorted(old-target)
    if review.get('baseline_sha256')!=plan['baseline']['sitemap_sha256'] or review.get('plan_sha256')!=plan['plan_sha256'] or sorted(review.get('approved_paths',[]))!=sorted(target) or sorted(review.get('approved_withdrawals',[]))!=removed or not str(review.get('reviewed_on','')).strip():
        raise ValueError('Index migration approval must cover exact existing URL withdrawals and proposed URL set')
    stage=review.get('mode','final_candidate_set')
    if stage=='staged_retention':
        if not old<=target or not target<=set(plan['staged_retention']['paths']):
            raise ValueError('Staged release must preserve the entire existing sitemap; no new noncandidate paths')
        temp=target-set(plan['proposed_paths'])
        choices=review.get('transition_retention_decisions',{})
        if set(choices)!=temp or any(not isinstance(v,dict) or v.get('action')!='retain_existing_index_temporarily' or not str(v.get('reason','')).strip() for v in choices.values()):
            raise ValueError('Each temporarily retained old URL requires an explicit review decision')
        try:
            reviewed=date.fromisoformat(review['reviewed_on']);due=date.fromisoformat(review['review_due'])
        except (KeyError,ValueError,TypeError):raise ValueError('Staged release requires valid review and follow-up dates')
        today=datetime.now(ZoneInfo('Asia/Tokyo')).date()
        if not reviewed<=today<=due or not reviewed<due<=reviewed+timedelta(days=30):
            raise ValueError('Staged retention requires a follow-up within 30 days; no automatic removal')
    elif stage!='final_candidate_set' or not target<=set(plan['proposed_paths']):
        raise ValueError('Unknown or invalid migration release mode')
    choices=review.get('withdrawal_decisions',{})
    if set(choices)!=set(removed) or any(not isinstance(v,dict) or v.get('action') not in ('retain_detail_noindex','redirect_equivalent','remove_confirmed') or not str(v.get('reason','')).strip() for v in choices.values()):
        raise ValueError('Each old URL withdrawal requires a specific migration decision')
    # This release generator preserves individual URLs, it does not implement
    # redirects or deletion. Do not approve an action the runtime cannot honor.
    if any(v['action']!='retain_detail_noindex' for v in choices.values()):
        raise ValueError('Only retaining detail URLs with noindex is implemented; implement and verify other decisions separately')

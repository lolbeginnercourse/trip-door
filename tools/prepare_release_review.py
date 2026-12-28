"""Create an UNSIGNED publication review packet for this exact preview.
Never toggles approvals, claims legal clearance, or deploys.
"""
import argparse,json,copy
from pathlib import Path
from tools.build_public import ROOT
def draft(manifest,base,mode):
    m=manifest['migration_plan'];inv=manifest['source_rights_inventory']
    paths=m['proposed_paths'] if mode=='final_candidate_set' else m['staged_retention']['paths']
    withdrawals=sorted(set(m['baseline']['paths'])-set(paths))
    d=copy.deepcopy(base)
    d.update(publication_approved=False,contact_verified=False,policies_approved=False,
             source_rights_review_approved=False,source_rights_review=None,contact_delivery_verification=None,
             approved_paths=[],approved_data_version='',migration_review=None,operator_release_decision=None)
    d['draft_review_packet']={
        'status':'unsigned_draft','mode':mode,'candidate_paths':paths,
        'data_version':manifest['data_version'],'source_set_sha256':inv['source_set_sha256'],
        'review_artifact_sha256':inv['review_artifact_sha256'],'baseline_sha256':m['baseline']['sitemap_sha256'],
        'plan_sha256':m['plan_sha256'],'proposed_withdrawals':withdrawals,
        'withdrawal_recommendations':{x['path']:{'destination':x['suggested_destination'],'action':'retain_detail_noindex','status':'owner_review_required'} for x in m['withdrawn'] if x['path'] in withdrawals},
        'temporary_retention_recommendations':{x['path']:{'destination':x['suggested_destination'],'action':'retain_existing_index_temporarily','status':'owner_review_required'} for x in m['withdrawn'] if x['path'] in paths},
        'contact_receipt':'not_confirmed','source_rights':'not_approved',
        'source_projection':manifest.get('public_source_projection',{}),
        'terms_review':manifest.get('terms_review',{}),
        'operator_decisions_required':['実際の問い合わせ受信確認','規約適用範囲・情報利用の根拠の確認','移行方法・対象URLの承認','公開する版と範囲の承認'],
        'note':'承認ではない。未確認の値を事実として設定しない。旧了承は流用しない。段階移行は旧公開URLだけ暫定維持し、30日以内の再確認を要する。'
    }
    return d
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--manifest',required=True,type=Path);a.add_argument('--out',required=True,type=Path);a.add_argument('--mode',choices=['staged_retention','final_candidate_set'],default='staged_retention');a=a.parse_args()
    d=draft(json.loads(a.manifest.read_text()),json.loads((ROOT/'tools/publication-settings.json').read_text()),a.mode)
    a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')

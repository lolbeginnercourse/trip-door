"""Enumerate every service/field missing evidence and distinguish individual from common scope."""
import argparse,csv,json,sys
from collections import Counter,defaultdict
from pathlib import Path
from tools.build_purpose_analysis import DETAIL_SCOPES,FIELDS
from tools.purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
PRIORITY={'carry_in':0,'prohibited':0,'fee':0,'fee_scope':0,'eligible_user':0,'reservation':0,'same_day':0,'service_hours':0,'purchase_condition':0,'provider':1,'bring_items':1,'equipment':1,'quantities':1,'procedure':1,'delivery':1,'worker':1,'combination':1}
def summarize(payload):
    totals=Counter();by_field=defaultdict(Counter);by_store=defaultdict(Counter);by_service=defaultdict(Counter);queue=[]
    for row in payload['condition_matrix']:
        i=row['store_id'];sid=row['service_id'];st=payload['stores'][i]
        for field in FIELDS:
            if field not in row['fields'] and field not in row['unknown_fields']:
                continue  # editorially excluded, not evidence and not an active gap
            vals=row['fields'].get(field,[])
            scopes={v['scope'] for v in vals}
            if not vals:
                status='no_evidence'
                queue.append(dict(store_id=i,official_name=st['official_name'],prefecture=st['prefecture'],chain=row['chain'],service_id=sid,field=field,priority=PRIORITY[field],official_store_url=row['source_url'],review_state='未解決・追加根拠必要'))
            elif scopes&DETAIL_SCOPES:status='individual_scope_evidence'
            elif scopes=={'store_listing_fee_marker_not_total'}:status='fee_marker_only'
            else:status='limited_common_or_other_evidence'
            totals[status]+=1;by_field[field][status]+=1;by_store[i][status]+=1;by_service[row['chain']+'/'+sid][status]+=1
    queue.sort(key=lambda q:(q['priority'],-by_service[q['chain']+'/'+q['service_id']]['no_evidence'],q['chain'],q['service_id'],q['store_id'],q['field']))
    return {'data_version':payload['data_version'],'total_cells':sum(totals.values()),'omitted_field_cells':sum(r.get('omitted_field_count',0) for r in payload['condition_matrix']),'original_field_cells':len(payload['condition_matrix'])*len(FIELDS),'scope_counts':dict(totals),'by_field':{k:dict(v) for k,v in by_field.items()},'by_store':{k:dict(v) for k,v in by_store.items()},'by_chain_service':{k:dict(v) for k,v in by_service.items()},'scope_note':'根拠ありは一部条件の掲載も含む。店舗固有・共通制度・単なる有料無料表示を区別。全条件の利用成立や総額を保証しない。編集上の対象外欄は集計・追加調査対象から除外し、確認済みとは扱わない。'},queue
def balanced_queue(queue):
    """Round-robin each priority level by store, in deterministic store order.
    Keeps the same unresolved keys; does not invent a completion or mark absence.
    """
    from collections import deque
    grouped=defaultdict(lambda:defaultdict(deque))
    for row in queue:grouped[row['priority']][row['store_id']].append(row)
    result=[]
    for priority,stores in sorted(grouped.items()):
        active=deque(sorted(stores))
        while active:
            sid=active.popleft();result.append(stores[sid].popleft())
            if stores[sid]:active.append(sid)
    assert len(result)==len(queue)
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--queue',type=Path);ap.add_argument('--summary',type=Path);ap.add_argument('--balanced',action='store_true',help='rotate store coverage inside each priority');a=ap.parse_args()
    p=read_purpose(ROOT);m,q=summarize(p)
    if a.balanced:q=balanced_queue(q)
    if a.queue:
        with a.queue.open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(q[0]));w.writeheader();w.writerows(q)
    if a.summary:a.summary.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
    print(m['scope_counts'],len(q))

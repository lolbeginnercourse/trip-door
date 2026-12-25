"""Measure distinct listing compositions, NOT market uniqueness or availability.
Writes an internal, reproducible audit from the current snapshot."""
import csv,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
x=json.loads((ROOT/'data/listing-snapshot.json').read_text())
def services(s):return frozenset(k for k,r in s['listings'].items() if r['entity_type']=='service')
out=[]; summary={}
for ch,chain in x['chains'].items():
    ss=[s for s in x['stores'] if s['chain_key']==ch]
    service_signatures=Counter(services(s) for s in ss)
    feature_signatures=Counter(frozenset(s['listings']) for s in ss)
    frequencies={r['id']:r for r in chain['services']}
    profiles={p['store_id']:p for p in chain['store_profiles']}
    for s in ss:
        p=profiles[s['store_id']];sig=services(s)
        out.append(dict(data_version=x['data_version'],store_id=s['store_id'],official_name=s['official_name'],
            chain_key=ch,prefecture=s['prefecture'],service_list_status=s['service_list_status'],
            listed_service_count=len(sig),same_chain_same_service_signature_count=service_signatures[sig],
            same_chain_same_all_feature_signature_count=feature_signatures[frozenset(s['listings'])],
            rare_service_ids_within_selected_cohort=';'.join(sorted(k for k in sig if frequencies[k]['P']<=2)),
            same_prefecture_comparison_candidates=';'.join(r['store_id'] for r in p['regional_candidates']),
            listing_condition_count=sum(any(e.get('condition_summary') for e in r['evidence']) for r in s['listings'].values()),
            source_url=s['source_url']))
    summary[ch]=dict(stores=len(ss),service_signature_count=len(service_signatures),
        unique_nonempty_service_signature_stores=sum(bool(k) and v==1 for k,v in service_signatures.items()),
        all_feature_signature_count=len(feature_signatures),
        unique_all_feature_signature_stores=sum(v==1 for v in feature_signatures.values()),
        no_service_listing_stores=service_signatures[frozenset()],
        stores_with_regional_candidates=sum(bool(p['regional_candidates']) for p in chain['store_profiles']),
        service_ids=len([r for r in chain['services'] if r['entity_type']=='service']))
with (ROOT/'docs/reports/LISTING-UNIQUENESS-BY-STORE.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(out[0]),lineterminator='\n');w.writeheader();w.writerows(out)
print(json.dumps(summary,ensure_ascii=False,indent=2))
assert len(out)==len(set(r['store_id'] for r in out))==157

"""Generate purpose-based comparison of the 157 selected store records.
Conservative: matched public terms are not actual service reservation/availability.
No store is 'unavailable' merely because a listing or condition is missing.
Usage: python tools/build_purpose_analysis.py [--check]
"""
import csv, hashlib, html, io, json, sys, math
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
if __package__:
    from .purpose_artifact import PURPOSE_JSON, PURPOSE_GZIP, read_purpose, save_purpose, verify_purpose
else:
    from purpose_artifact import PURPOSE_JSON, PURPOSE_GZIP, read_purpose, save_purpose, verify_purpose
ROOT=Path(__file__).resolve().parents[1]
DETAIL='data/store-detail-additions-20261226.json'
PUBLICATION_EXCLUSIONS='tools/condition-publication-exclusions-20261227.csv'
PUBLICATION_EXCLUSION_SHA='4b4055b73e6ac40b53c5ea978c8859ade6eed31431bc8818485086e2f94ca57e'
PATHS=['data/listing-snapshot.json','data/purpose-evidence-rules.json','data/purpose-scenarios.json',DETAIL]
FIELDS=['carry_in','eligible_user','fee','prohibited','reservation','same_day','worker','purchase_condition','equipment','service_hours','combination','fee_scope','procedure','bring_items','quantities','delivery','provider']
STATUS={'documented_fit':'店舗固有条件の候補','conditional_candidate':'条件付き候補','listing_only':'掲載のみ・条件未確認（調査先）','condition_excluded':'指定条件と明示規定が不一致','partial_listing':'一部機能のみ掲載確認','brand_policy_only':'ブランド共通制度・個店未確認','unknown':'判定根拠不足'}
RANK={'documented_fit':5,'conditional_candidate':4,'listing_only':3,'condition_excluded':2,'brand_policy_only':1.5,'partial_listing':1,'unknown':0}
QUALIFIED={'documented_fit','conditional_candidate'}
POS=QUALIFIED|{'listing_only'}
SCOPE_LABEL={'chain_policy_for_listed_service':'チェーン共通案内（掲載店舗への個別適用は確認要）',
 'store_specific_supplement':'店舗固有の専用公式案内','store_specific':'店舗固有の公式条件',
 'provider_store_specific':'対象店舗の提供主体別条件','provider_policy_not_store_confirmed':'提供主体共通規約・個店適用未確認',
 'purpose_limited_chain_policy':'目的が限定されたチェーン共通案内','brand_common_store_candidates':'ブランド共通制度（個店確認なし）','national_policy_not_store_confirmed':'国・自治体の制度・公的利用条件（店舗運用未確認）','dated_store_official_reference':'日付付き個店公式の過去案内（現行条件未確認）'}
QUESTION_DEFS={
 'hotel_cat':'猫を1泊預けたい',
 'hotel_large_dog':'大型犬を1泊預けたい',
 'hotel_age_10':'10歳の小型犬を1泊預けたい',
 'hotel_new_online':'初めてホテルを利用する際にネットだけで予約したい',
 'hotel_first_no_trial':'初めて犬を預ける際に事前の試し預かりなしで利用したい',
 'hotel_8_nights':'犬を8泊預けたい',
 'hotel_medication':'宿泊中に投薬が必要な犬を預けたい',
 'hotel_staff_24h':'24時間スタッフ常駐のホテルを利用したい'}
QUESTION_STATUS={'condition_excluded':'指定条件と明示規定が不一致','conditional_restriction':'部分条件に制限・適用範囲確認','listing_candidate':'指定対象の料金・受付案内あり（利用成立未確認）','unknown':'質問固有の根拠不足'}
DETAIL_SCOPES={'store_specific_provider_reviewed','store_specific_provider_pdf_service_reviewed','store_specific_official_directory','direct_store_listing_condition','store_specific_provider','store_specific_provider_pdf','store_specific','store_specific_supplement','provider_store_specific'}
def detail_anchor(i,k):return i+'--'+k
def read(p):return read_purpose(ROOT) if str(p)==PURPOSE_JSON else json.loads((ROOT/p).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def csvout(rows,fields):
    f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore',lineterminator='\n');w.writeheader();w.writerows(rows);return f.getvalue()
def matches_rule(r,s,allow_supp=False):
    if r['chain']!=s['chain_key'] or (r['store_ids'] and s['store_id'] not in r['store_ids']):return False
    service=r['service_id']
    if r['scope']=='purpose_limited_chain_policy' and 'dcm_cycle_department' not in s['listings']:return False
    if r['scope']=='provider_policy_not_store_confirmed':return False
    if service not in s['listings']:
        return allow_supp and bool(r['store_ids']) and r['scope'] in ('store_specific_supplement','provider_store_specific','store_specific','brand_common_store_candidates')
    if r['raw_names'] and not ({e['raw_name'] for e in s['listings'][service]['evidence']}&set(r['raw_names'])):return False
    return True
def evaluate_method(m,s,rules):
    if s['chain_key']!=m['chain'] or (m['store_ids'] and s['store_id'] not in m['store_ids']):return None
    missing=[];matched=[];exact_rules=[]
    # Required capability is checked by canonical ID, with variant-level restrictions.
    for k in m['requires']:
        listing=s['listings'].get(k)
        if listing:
            if k in m['raw_requirements'] and not set(m['raw_requirements'][k])&{e['raw_name'] for e in listing['evidence']}:
                missing.append(k+':variant');continue
            matched.append(k);continue
        if k in m['supplemental_required_ids'] and any(rules[i]['service_id']==k and
                    rules[i]['scope']=='store_specific_supplement' and matches_rule(rules[i],s,True) for i in m['rule_ids']):
            matched.append(k);continue
        missing.append(k)
    if missing:
        ended=[dict(service_id=k,**s['explicit_ended_services'][k]) for k in m['requires'] if k in s['explicit_ended_services']]
        if ended:
            return dict(method_id=m['id'],kind=m['kind'],status='condition_excluded',matched=matched,missing=missing,rule_ids=[],explicit_store_exclusion=ended)
        return dict(method_id=m['id'],kind=m['kind'],status='partial_listing' if matched else 'unknown',matched=matched,missing=missing,rule_ids=[])
    for i in m['rule_ids']:
        r=rules[i]
        if not matches_rule(r,s,allow_supp=True):
            # A rule's store/variant scope is not satisfied: do not share its conditions.
            return dict(method_id=m['id'],kind=m['kind'],status='listing_only' if matched else 'unknown',matched=matched,missing=['rule_scope:'+i],rule_ids=[])
        exact_rules.append(i)
    status=m['decision']
    # Exact published fit can only be supported by one or more named store-specific conditions.
    if status=='documented_fit' and not any(rules[i]['store_ids'] and s['store_id'] in rules[i]['store_ids'] and
                rules[i]['scope'] in ('store_specific','store_specific_supplement') for i in exact_rules):
        raise ValueError('No store-specific condition evidence for '+m['id'])
    if status=='condition_excluded' and not exact_rules:raise ValueError('Negative decision without evidence '+m['id'])
    return dict(method_id=m['id'],kind=m['kind'],status=status,matched=matched,missing=[],rule_ids=exact_rules)
def best(rs):
    return max((r['status'] for r in rs),key=RANK.get,default='unknown')
def dated_price_outcome(spec,standard_yen,base_yen,as_of_jst):
    """Historical, date-qualified reference, not a confirmed store quote.
    The observed start is the evidence date, not an asserted programme start.
    """
    observed=date.fromisoformat(spec['checked_jst'])
    end=date.fromisoformat(spec['valid_through_jst'])
    as_of=date.fromisoformat(as_of_jst)
    percent=spec['base_discount_percent']
    if not (0<=base_yen<=standard_yen and 0<percent<=100 and (base_yen*percent)%100==0 and observed<=end):
        raise ValueError('Invalid dated price benefit')
    extension=standard_yen-base_yen
    discount=base_yen*percent//100
    state='outside_observed_period' if as_of<observed else 'expired' if as_of>end else 'eligible_reference'
    return dict(as_of_jst=as_of_jst,status=state,standard_yen=standard_yen,base_yen=base_yen,
        extension_yen=extension,eligible_reference_yen=standard_yen-discount if state=='eligible_reference' else None,
        discount_yen=discount if state=='eligible_reference' else 0,
        expired_from_jst=(end+timedelta(days=1)).isoformat())

def pickup_to_wood_cut_outcome(fulfilment, services_confirmed, identical_local_stock):
    """Conditional rule from official pickup and wood-cut FAQ, not a live stock check."""
    if fulfilment=='home_delivery':
        return 'condition_excluded'
    if fulfilment!='ordinary_counter' or not services_confirmed:
        return 'unknown'
    if identical_local_stock is False:
        return 'condition_excluded'
    # Even affirmative item stock does not guarantee acceptable material or work slot.
    return 'conditional_candidate'

def independent_farm_reference_total(spec, days, road_km=None, delivery_legs=0):
    """Arithmetic on provider-published values, not a quote or a store condition."""
    if type(days) is not int or days<1 or type(delivery_legs) is not int or delivery_legs not in (0,1,2):
        raise ValueError('Invalid days or transport legs')
    rental=spec['daily_price_yen']*days
    if delivery_legs==0:return dict(status='published_amount_reference',rental_yen=rental,delivery_yen=0,total_yen=rental)
    if type(road_km) not in (int,float) or not math.isfinite(road_km) or road_km<0:raise ValueError('Invalid road distance')
    band=next((b for b in spec['delivery_bands'] if road_km<=b['max_road_km']),None)
    if band is None:return dict(status='delivery_quote_required',rental_yen=rental,delivery_yen=None,total_yen=None)
    delivery=delivery_legs*band['one_way_yen']
    return dict(status='published_amount_reference',rental_yen=rental,delivery_yen=delivery,total_yen=rental+delivery)
def build(evaluation_date=None):
    snap,ev,sc,detail=map(read,PATHS)
    if evaluation_date is not None:
        sc['evaluation_date']=date.fromisoformat(evaluation_date).isoformat()
    pickup_wood=detail.get('pickup_wood_review',{})

    stores={s['store_id']:s for s in snap['stores']}; rules={r['id']:r for r in ev['rules']}; sources={s['id']:s for s in ev['sources']}
    if len(stores)!=157 or len(rules)!=len(ev['rules']) or len(sources)!=len(ev['sources']):raise ValueError('Duplicate or missing base records')
    for r in rules.values():
        if not set(r['evidence_ids'])<=sources.keys() or not set(r['store_ids'])<=stores.keys() or not set(r['fields'])<=set(FIELDS):raise ValueError('Unresolved rule '+r['id'])
        if r['store_ids'] and any(stores[i]['chain_key']!=r['chain'] for i in r['store_ids']):raise ValueError('Rule chain mismatch')
    detail_sources={r['id']:r for r in detail['sources']}
    if len(detail_sources)!=len(detail['sources']) or {r['store_id'] for r in detail['contexts']}!=set(stores):raise ValueError('Unresolved detail source or context')
    detail_by=defaultdict(list)
    for r in detail['records']:
        if r['store_id'] not in stores or any(f['source_id'] not in detail_sources or f['field'] not in FIELDS for f in r['fields']):raise ValueError('Invalid store detail')
        detail_by[(r['store_id'],r['service_id'])].append(r)
    results=[]; scenario_index={}
    for q in sc['scenarios']:
        if q['id'] in scenario_index:raise ValueError('Duplicate scenario')
        if len({m['id'] for m in q['methods']})!=len(q['methods']):raise ValueError('Duplicate method')
        for m in q['methods']:
            if not set(m['rule_ids'])<=rules.keys() or not set(m['store_ids'])<=stores.keys():raise ValueError('Unknown evidence/store')
            if m['kind'] not in ('primary','alternative') or m['decision'] not in STATUS:raise ValueError('Unknown status')
            if m['decision']=='condition_excluded' and not m['rule_ids']:raise ValueError('Unproved exclusion')
            if m['price_example'] and m['price_example']['yen']<0:raise ValueError('Invalid price')
            if m['price_example'] and not m['rule_ids'] and not m['requires']:
                raise ValueError('Price without rule or store listing')
        rows=[]
        for s in stores.values():
            matches=[r for m in q['methods'] if (r:=evaluate_method(m,s,rules)) is not None]
            # Only specifically reviewed, relevant provider evidence can refine a route.
            for route in matches:
                if q['id']=='pet-overnight' and s['store_id']=='dcm:12_0487' and route['status'] in POS:
                    records=detail_by[(s['store_id'],'pet_hotel')]
                    exact=[f for rec in records for f in rec['fields'] if f['source_id']=='provider-extra:inagi' and f['scope']=='store_specific_provider']
                    if {'fee','reservation','eligible_user'}<={f['field'] for f in exact}:
                        route['status']='conditional_candidate'
                        route['specific_source_ids']=['provider-extra:inagi']
                if q['id']=='bicycle-share' and route['status']=='conditional_candidate':
                    if s['store_id'] not in detail['cycle_operator_check']['matched']:
                        route['status']='listing_only'
                    else:
                        route['specific_source_ids']=sorted({f['source_id'] for rec in detail_by[(s['store_id'],'bike_share')] for f in rec['fields'] if f['scope']=='store_specific_official_directory'})
                camp=detail.get('camp_pickup_garden_review',{})
                review=camp.get('verified_camp_products',{}).get(s['store_id'])
                notice=camp.get('ayagawa_notice',{})
                if route['method_id']=='camp-marked' and review and review['api_source_id'] in detail_sources:
                    # Only an item-specific public selection check, not a reservation or live stock promise.
                    route['status']='conditional_candidate'
                    route['matched']=['store_pickup_order']
                    route['specific_source_ids']=[review['directory_source_id'],review['product_source_id'],review['api_source_id']]
                if q['id']=='online-pickup' and route['method_id']=='k-pickup' and route['status'] in QUALIFIED and s['store_id'] in pickup_wood.get('stores',{}):
                    joined=pickup_wood['stores'][s['store_id']]
                    assert {'store_pickup_order','wood_cut'}<=s['listings'].keys()
                    route['pickup_to_wood_cut']=dict(status=pickup_to_wood_cut_outcome('ordinary_counter',True,None),
                        fulfilment='ordinary_counter',related_service_id='wood_cut',identical_local_stock=None,
                        stock_required=True,source_ids=pickup_wood['source_ids']+[joined['counter_source_id'],joined['store_card_source_id']],
                        excluded_fulfilment=['home_delivery'],not_documented_fulfilment=['locker','manufacturer_direct','camp_only'])
                if q['id'] in ('online-pickup','manufacturer-pickup') and notice.get('store_id')==s['store_id']:
                    fallback=pickup_wood.get('ayagawa_fallback')
                    route['availability_notice']=notice['notice']+(' '+fallback['notice'] if fallback else '')
                    route['availability_notice_source_id']=notice['source_id']
                    route['specific_source_ids']=[notice['source_id']]
                    if fallback:
                        route['closure_support_options']=fallback
                        route['specific_source_ids']+=sorted({x for item in fallback['new_order_candidates'] for x in item['source_ids']})
                    route['availability_notice_service_id']='store_pickup_order'
                    # No precise prior cessation date is stated. Do not assert an earlier effective day.
                    if date.fromisoformat(sc['evaluation_date'])>=date.fromisoformat(notice['confirmed_unavailable_from_jst']):
                        route['status']='condition_excluded'
                        route['explicit_store_exclusion']=[dict(service_id='store_pickup_order',effective_date=notice['confirmed_unavailable_from_jst'],source_id=notice['source_id'])]
                    else:
                        route['status']='unknown'
            primary=[r for r in matches if r['kind']=='primary']
            alt=[r for r in matches if r['kind']=='alternative']
            rows.append(dict(scenario_id=q['id'],store_id=s['store_id'],chain=s['chain_key'],
                prefecture_code=s['prefecture_code'],status=best(primary),alternative_status=best(alt),routes=matches))
        # Same purpose and same prefecture only; not geographic distance or confirmed suitability.
        positive=[r for r in rows if r['status'] in QUALIFIED]
        discovery=[r for r in rows if r['status']=='listing_only']
        for row in rows:
            s=stores[row['store_id']]
            other=[r for r in positive if r['store_id']!=s['store_id'] and
                s['region_status']==stores[r['store_id']]['region_status']=='confirmed' and s['prefecture_code'] and
                s['prefecture_code']==r['prefecture_code']]
            other.sort(key=lambda r:(-RANK[r['status']],stores[r['store_id']]['municipality']!=s['municipality'],
                stores[r['store_id']]['chain_key']==s['chain_key'],r['store_id']))
            own={k for rr in row['routes'] if rr['kind']=='primary' for k in rr['matched']}
            def candidate(r):
                rr=[a for a in r['routes'] if a['kind']=='primary' and a['status'] in POS]
                target={k for a in rr for k in a['matched']}
                return dict(store_id=r['store_id'],status=r['status'],method_ids=[a['method_id'] for a in rr],
                    shared_required_ids=sorted(own&target),candidate_additional_required_ids=sorted(target-own))
            row['same_prefecture_candidates']=[candidate(r) for r in other[:3]]
            row['same_prefecture_research_leads']=[candidate(r) for r in discovery if r['store_id']!=s['store_id'] and s['region_status']==stores[r['store_id']]['region_status']=='confirmed' and s['prefecture_code'] and s['prefecture_code']==r['prefecture_code']][:3]
            row['sole_positive_in_selected_prefecture']=bool(row['status'] in QUALIFIED and s['region_status']=='confirmed' and s['prefecture_code'] and not other and any(t['store_id']!=s['store_id'] and t['region_status']=='confirmed' and t['prefecture_code']==s['prefecture_code'] for t in stores.values()))
            # An alternative is a distinct route, not an interchangeable service.
        summary={}
        regions={}
        for row in rows:
            summary.setdefault(row['chain'],Counter())[row['status']]+=1
            key=(row['prefecture_code'],row['chain'])
            regions.setdefault(key,Counter())[row['status']]+=1
        route_counts={}
        for m in q['methods']:
            route_counts[m['id']]=dict(Counter(r['status'] for row in rows for r in row['routes'] if r['method_id']==m['id']))
        price_comparison=None
        if q.get('price_comparison'):
            spec=q['price_comparison'];methods={m['id']:m for m in q['methods']}
            a,b=[methods[k] for k in spec['methods']]
            if not a['price_example'] or not b['price_example'] or a['kind']!='primary' or b['kind']!='primary':raise ValueError('Invalid comparable price pair')
            price_comparison={**spec,'examples':[a['price_example'],b['price_example']],
                'difference_yen':abs(a['price_example']['yen']-b['price_example']['yen'])}
        dated_benefit=None
        if q.get('dated_price_benefit'):
            spec=q['dated_price_benefit']
            methods={m['id']:m for m in q['methods']}
            current=methods[spec['method_id']]
            base_q=next(x for x in sc['scenarios'] if x['id']==spec['base_method_scenario_id'])
            base=next(x for x in base_q['methods'] if x['id']==spec['base_method_id'])
            if (current['chain']!='kohnan' or base['chain']!=current['chain'] or current['kind']!='primary' or base['kind']!='primary' or
                spec['source_id'] not in sources or not any(spec['source_id'] in rules[x]['evidence_ids'] for x in current['rule_ids'])):
                raise ValueError('Invalid benefit scope '+q['id'])
            standard=current['price_example']['yen'];base_yen=base['price_example']['yen']
            window=dated_price_outcome(spec,standard,base_yen,spec['checked_jst'])
            after=dated_price_outcome(spec,standard,base_yen,window['expired_from_jst'])
            dated_benefit=dict(spec=spec,observed_period=window,after_expiry=after,
                at_evaluation_date=dated_price_outcome(spec,standard,base_yen,q.get('scenario_date',sc['evaluation_date'])))
            if price_comparison:
                other=next(m for m in (a,b) if m['id']!=spec['method_id'])
                dated_benefit['comparison_to_other_standard_yen']=other['price_example']['yen']-window['eligible_reference_yen']
        scenario_index[q['id']]=dict(definition=q,price_comparison=price_comparison,dated_price_benefit=dated_benefit,chain_counts={k:dict(v) for k,v in summary.items()},
            regional_counts=[dict(prefecture_code=k[0],chain=k[1],counts=dict(v)) for k,v in sorted(regions.items())],
            route_counts=route_counts)
        results.extend(rows)
    # Field coverage across every listed service/functional workspace, not merely featured scenarios.
    matrix=[]
    for s in stores.values():
        base={k:r for k,r in s['listings'].items() if r['entity_type']=='service' or k=='self_workshop'}
        # Include specifically documented activities on dedicated official pages, separately flagged.
        supplemental={r['service_id'] for r in rules.values() if r['scope']=='store_specific_supplement' and matches_rule(r,s,True)}
        brand={r['service_id'] for r in rules.values() if r['scope']=='brand_common_store_candidates' and matches_rule(r,s,True)}
        for service in sorted(set(base)|supplemental|brand):
            listing=base.get(service)
            relevant=[r for r in rules.values() if r['service_id']==service and matches_rule(r,s,True)]
            fields=defaultdict(list)
            for r in relevant:
                for k,value in r['fields'].items():
                    fields[k].append(dict(value=value,scope=r['scope'],rule_id=r['id']))
            if listing:
                fees=sorted({e.get('fee_display') for e in listing['evidence'] if e.get('fee_display')})
                if fees:fields['fee'].append(dict(value=' / '.join(fees),scope='store_listing_fee_marker_not_total',source_url=s['source_url']))
                # Direct store observations are stronger than generic policy, but only for
                # the exact displayed statement and variant. Do not widen scope.
                for e in listing['evidence']:
                    text=e.get('condition_summary') or ''
                    raw=e['raw_name']
                    direct_fields={}
                    if '整備士の在店' in text:direct_fields['same_day']=text
                    if '準中型免許以上' in text:direct_fields['eligible_user']=text+'（'+raw+'に限定）'
                    if '購入した商品を使うDIYスペース' in text or '購入品を用いる工作スペース' in text:direct_fields['purchase_condition']=text
                    if '申込不要' in text:direct_fields['procedure']=text
                    if '専任スタッフ' in text or '講師による' in text:direct_fields['worker']=text
                    if '犬・猫が対象' in text:direct_fields['eligible_user']=text
                    if service=='truck_rental' and '(90分)' in raw:direct_fields['quantities']='90分表記（'+raw+'に限定）'
                    for field,value in direct_fields.items():
                        fields[field].append(dict(value=value,scope='direct_store_listing_condition',
                            source_url=s['source_url'],source_line=e.get('source_line'),raw_name=raw))
            # Do not coalesce conflicting variants or convert a chain-wide policy to store-confirmed fact.
            detail_ids=set()
            for record in detail_by.get((s['store_id'],service),[]):
                for f in record['fields']:
                    source=detail_sources[f['source_id']]
                    fields[f['field']].append(dict(value=f['value'],scope=f['scope'],source_id=f['source_id'],
                        source_url=source['url'],source_line=f.get('source_line'),source_page=f.get('source_page'),checked_jst=source['checked_jst']))
                    detail_ids.add(f['source_id'])
            capability='direct_listing' if listing else 'dedicated_store_page' if service in supplemental else 'brand_policy_only'
            if service=='store_pickup_order':
                camp=detail.get('camp_pickup_garden_review',{})
                if s['store_id'] in camp.get('verified_camp_products',{}):
                    capability='product_specific_pickup_candidate'
                if s['store_id']==camp.get('ayagawa_notice',{}).get('store_id'):
                    capability='confirmed_closed' if date.fromisoformat(sc['evaluation_date'])>=date.fromisoformat(camp['ayagawa_notice']['confirmed_unavailable_from_jst']) else 'brand_policy_with_closure_notice'
            matrix.append(dict(store_id=s['store_id'],chain=s['chain_key'],service_id=service,
                detail_source_ids=sorted(detail_ids),
                source_url=s['source_url'],source_checked_at=s['source_checked_at'],
                capability_evidence=capability,
                rule_ids=[r['id'] for r in relevant],fields=dict(fields),unknown_fields=[k for k in FIELDS if k not in fields]))
    if set(detail_by)-{(r['store_id'],r['service_id']) for r in matrix}:raise ValueError('Unmapped detail row: '+str(set(detail_by)-{(r['store_id'],r['service_id']) for r in matrix}))
    matrix_index={(r['store_id'],r['service_id']):r for r in matrix}
    detail_index={key:rows for key,rows in detail_by.items()}
    qchecks=defaultdict(list)
    for check in detail.get('condition_checks',[]):
        key=(check['store_id'],check['service_id'])
        if (key not in matrix_index or check['question_id'] not in QUESTION_DEFS or check['status'] not in QUESTION_STATUS or
            check['status']=='unknown' or check['source_id'] not in detail_sources or
            not any(f['source_id']==check['source_id'] and f['scope']==check['scope'] for r in detail_index[key] for f in r['fields'])):
            raise ValueError('Invalid question check '+str(check))
        qchecks[check['question_id'],check['store_id']].append(check)
    questions={}
    for q,title in QUESTION_DEFS.items():
        qr=[]
        for i in stores:
            cs=qchecks[q,i]
            if cs:
                statuses={c['status'] for c in cs}
                # A positive and negative source conflict cannot be treated as availability.
                state=next(iter(statuses)) if len(statuses)==1 else 'conditional_restriction'
            else:state='unknown'
            qr.append(dict(store_id=i,status=state,evidence=cs))
        questions[q]=dict(title=title,service_id='pet_hotel',results=qr,counts=dict(Counter(x['status'] for x in qr)))
    profiles={}
    by_store=defaultdict(list)
    for r in matrix:by_store[r['store_id']].append(r)
    service_sets={i:{k for k,v in s['listings'].items() if v['entity_type']=='service'} for i,s in stores.items()}
    signatures=Counter((s['chain_key'],tuple(sorted(service_sets[i]))) for i,s in stores.items())
    for i,s in stores.items():
        same=[j for j,t in stores.items() if j!=i and s['region_status']==t['region_status']=='confirmed' and s['prefecture_code'] and s['prefecture_code']==t['prefecture_code']]
        regional_unique=sorted(k for k in service_sets[i] if same and not any(k in service_sets[j] for j in same))
        exact=sum(bool({f['scope'] for f in vals}&DETAIL_SCOPES) for r in by_store[i] for vals in r['fields'].values())
        profiles[i]=dict(listed_service_count=len(service_sets[i]),same_prefecture_comparison_count=len(same),
            selected_prefecture_only_service_ids=regional_unique,selected_chain_service_composition_count=signatures[s['chain_key'],tuple(sorted(service_sets[i]))],
            unknown_fields=sum(len(r['unknown_fields']) for r in by_store[i]),field_cells=sum(len(FIELDS) for r in by_store[i]),
            individual_scope_field_cells=exact,additional_detail_service_ids=sorted(k for j,k in detail_index if j==i))
    # Connect actual store/service evidence to each matching primary or
    # alternative route. Keep general status distinct from particular conditions.
    for row in results:
        for route in row['routes']:
            keys=[k for k in route['matched'] if (row['store_id'],k) in detail_index]
            if keys and route['status'] in POS|{'condition_excluded'}:
                route['store_condition_service_ids']=sorted(set(keys))
        row['primary_detail_service_ids']=sorted({k for route in row['routes'] if route['kind']=='primary' for k in route.get('store_condition_service_ids',[])})
        row['alternative_detail_service_ids']=sorted({k for route in row['routes'] if route['kind']=='alternative' for k in route.get('store_condition_service_ids',[])})
    version=sha(enc(dict(inputs={p:sha((ROOT/p).read_bytes()) for p in PATHS+[PUBLICATION_EXCLUSIONS]},builder=sha(Path(__file__).read_bytes()),evaluation_date=sc['evaluation_date'])))
    return dict(schema='purpose-analysis-1',data_version=version,listing_data_version=snap['data_version'],
        evaluation_date=sc['evaluation_date'],status_definitions=STATUS,store_count=len(stores),sources=ev['sources'],rules=ev['rules'],
        scenarios=scenario_index,results=results,condition_matrix=matrix,detail_source_file=DETAIL,detail_source_count=len(detail_sources),condition_questions=questions,store_profiles=profiles,
        pickup_wood_cross_service=dict(conditional_text=pickup_wood.get('conditional_text'),source_ids=pickup_wood.get('source_ids',[]),store_ids=sorted(pickup_wood.get('stores',{}))),
        separate_service_routes=detail.get('benben_aftercare_review',{}),
        reform_product_routes=detail.get('reform_product_route_review',{}),
        soil_photo_equipment_routes=detail.get('soil_photo_equipment_review',{}),
        truck_road_pet_directory_routes=detail.get('truck_road_pet_directory_review',{}),
        bike_registration_support_routes=detail.get('bike_registration_support_review',{}),
        tool_reform_outlet_routes=detail.get('tool_reform_outlet_review',{}),
        pet_specialist_tire_routes=detail.get('pet_specialist_tire_review',{}),
        pet_registry_care_routes=detail.get('pet_registry_care_review',{}),
        tire_delivery_routes=detail.get('tire_delivery_routes',{}),
        nameplate_lead_time=detail.get('nameplate_lead_time_review',{}),
        appliance_reform_routes=detail.get('appliance_reform_review',{}),
        cycle_manufacturer_routes=detail.get('cycle_manufacturer_review',{}),
        dual_format_workshop_routes=detail.get('dual_format_workshop_review',{}),
        farm_model_recycling_routes=detail.get('farm_model_recycling_review',{}),
        welfare_product_trial_routes=detail.get('welfare_product_trial_review',{}),
        pet_window_reference_routes=detail.get('pet_window_reference_review',{}),
        bike_purchase_contact_routes=detail.get('bike_purchase_contact_review',{}),
        dcm_faq_wood_workshop_routes=detail.get('dcm_faq_wood_workshop_review',{}),
        dcm_delivery_repair_pit_routes=detail.get('dcm_delivery_repair_pit_review',{}),
        pro_flyer_union_routes=detail.get('pro_flyer_union_review',{}),
        kowa_groom_trial_routes=detail.get('kowa_groom_trial_review',{}),
        independent_pet_policy_routes=detail.get('independent_pet_policies_review',{}),
        independent_farm_rental_reference=detail.get('independent_farm_rental_reference',{}),
        special_pickup_receipt_routes=detail.get('special_pickup_receipt_review',{}),
        stores={i:{k:s[k] for k in ('official_name','prefecture','prefecture_code','municipality','address','chain_key','source_url','source_checked_at')} for i,s in stores.items()})
E=lambda value:html.escape(str(value),quote=True)
def tr(values):return '<tr>'+''.join('<td>'+E(v)+'</td>' for v in values)+'</tr>'
def table(head,rows):
    return '<div style="overflow-x:auto"><table><thead><tr>'+''.join('<th scope="col">'+E(x)+'</th>' for x in head)+'</tr></thead><tbody>'+''.join(tr(row) for row in rows)+'</tbody></table></div>'
def page(title):
    return ['<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,follow"><title>'+E(title)+'｜できること百科</title><link rel="stylesheet" href="style.css"><style>.purpose{max-width:1060px;margin:auto;padding:1rem}.purpose table{width:100%;border-collapse:collapse}.purpose th,.purpose td{padding:.55em;border-bottom:1px solid #ddd;text-align:left}.purpose details{margin:.5em 0}.purpose section{margin:1.5rem 0;padding:1rem;background:#f6f7f5}.purpose a{overflow-wrap:anywhere}.purpose .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:.5em}.purpose .card{background:white;padding:.8em}.purpose .badge{font-weight:bold}.purpose .muted{color:#555}</style></head><body><main class="purpose"><nav><a href="index.html">ホーム</a> / <a href="facility-analysis.html">店舗分析</a> / <a href="facility-listing-snapshot.html">最新掲載データ</a></nav><h1>'+E(title)+'</h1>']
def close(out):return '\n'.join(out+['</main></body></html>\n'])
def count_text(c):return ' / '.join(f'{STATUS[k]} {c.get(k,0)}店' for k in STATUS)
def compact_purpose_payload(payload):
    """Omit unavailable source locators only; retain every provided coordinate and fact."""
    return dict(payload, provenance_locator_note='source_line/source_page の省略は null と同義（位置不明）。根拠URL・確認日・値・既知位置は保持。',
        condition_matrix=[dict(row, fields={k:[{a:b for a,b in f.items() if not (a in ('source_line','source_page') and b is None)} for f in vals]
            for k,vals in row['fields'].items()}) for row in payload['condition_matrix']])
def publication_scope(payload):
    """Reversible editorial scope, not new evidence or a negative finding.
    The complete model stays in build(); the public artifact excludes only
    specifically approved unknown keys. A later sourced value is never hidden.
    """
    path=ROOT/PUBLICATION_EXCLUSIONS
    if sha(path.read_bytes())!=PUBLICATION_EXCLUSION_SHA:
        raise ValueError('Editorial exclusion list differs from approved snapshot')
    with path.open(encoding='utf-8',newline='') as f:
        rows=list(csv.DictReader(f))
    keys={(r['store_id'],r['service_id'],r['field']) for r in rows}
    if len(rows)!=2572 or len(keys)!=len(rows):
        raise ValueError('Editorial exclusion count or uniqueness mismatch')
    if 'condition_publication_scope' in payload:
        return payload
    matrix=[];per_store=Counter();seen=set()
    for row in payload['condition_matrix']:
        known=set(row['fields']);unknown=set(row['unknown_fields'])
        if known&unknown or known|unknown!=set(FIELDS):
            raise ValueError('Expected complete internal condition matrix')
        pair=(row['store_id'],row['service_id'])
        removed=[k for k in row['unknown_fields'] if (*pair,k) in keys]
        seen.update((*pair,k) for k in FIELDS if (*pair,k) in keys)
        per_store[row['store_id']]+=len(removed)
        matrix.append(dict(row,unknown_fields=[k for k in row['unknown_fields'] if k not in removed],
                           omitted_field_count=len(removed)))
    if seen!=keys:
        raise ValueError('Editorial scope references an unmapped field')
    omitted=sum(per_store.values())
    profiles={i:dict(v,unknown_fields=v['unknown_fields']-per_store[i],
                     field_cells=v['field_cells']-per_store[i],omitted_field_count=per_store[i])
              for i,v in payload['store_profiles'].items()}
    total=len(matrix)*len(FIELDS)
    return dict(payload,condition_matrix=matrix,store_profiles=profiles,
                condition_publication_scope={
                    'original_field_cells':total,'active_field_cells':total-omitted,
                    'omitted_field_cells':omitted,'decision_date_jst':'2026-12-27',
                    'note':'根拠のない一部条件欄は編集上の掲載・調査対象から除外。確認済みの根拠は保持し、非掲載を利用不可・確認済みとはみなさない。'})
def render(payload):
    payload=publication_scope(payload)
    stores=payload['stores']; rules={r['id']:r for r in payload['rules']}; src={r['id']:r for r in payload['sources']}
    details=read(DETAIL);ds={x['id']:x for x in details['sources']}
    dby=defaultdict(list)
    for r in details['records']:dby[r['store_id'],r['service_id']].extend(r['fields'])
    def detail_links(i,service_ids):
        result=[]
        for k in service_ids:
            fs=dby[i,k]
            # Use scoped reviewed values first; never treat a generic provider
            # name, price marker, or store hours as a specific fit.
            preferred=[f for f in fs if f['scope'] in ('store_specific_provider_reviewed','store_specific_provider_pdf_service_reviewed','store_specific_official_directory')]
            picked=sorted(preferred or [f for f in fs if f['scope']=='store_specific_provider' and f['field'] in ('fee','reservation','prohibited','eligible_user','service_hours')],key=lambda f:('eligible_user','prohibited','reservation','service_hours','fee','procedure','quantities','provider','fee_scope','combination','bring_items','equipment','worker','carry_in','delivery','purchase_condition','same_day').index(f['field']))[:2]
            # Each short answer still links to the exact evidence at the service level.
            label='個店条件'+('：'+ '／'.join(x['value'] for x in picked) if picked else '（掲載・提供主体・受付の確認範囲）')
            result.append('<a href="facility-store-specific-conditions.html#'+E(detail_anchor(i,k))+'">'+E(label)+'</a>')
        return '。'+'。'.join(result) if result else ''
    byq=defaultdict(list);bystore=defaultdict(list)
    for row in payload['results']:byq[row['scenario_id']].append(row);bystore[row['store_id']].append(row)
    out=page('利用目的・条件から店舗を比較')
    out+=['<p>選定した157店舗（DCM43・コーナン114）の公式店舗記録と、公式サービス規定を組み合わせて判定。確認日2026年12月26日。チェーン全店を対象とする提供率ではありません。条件が合いそうな候補と受付成立を区別し、根拠不足を不可としません。</p>',
          '<p><a href="facility-purpose-store-matrix.html">157店舗ごとの目的別判定・代替候補</a> ／ <a href="facility-store-specific-conditions.html">個店別の料金・利用条件・営業時間</a> ／ <a href="data/purpose-analysis.json">計算結果JSON</a> ／ <a href="data/purpose-store-matrix.csv">全店舗×目的CSV</a> ／ <a href="data/purpose-condition-matrix.csv">条件根拠CSV</a></p>',
          '<p>データ版 <code>'+E(payload['data_version'])+'</code></p><h2>目的を選ぶ</h2><div class="cards">']
    for qid,info in payload['scenarios'].items():
        q=info['definition'];out.append('<div class="card"><a href="#'+E(qid)+'">'+E(q['title'])+'</a></div>')
    out.append('</div>')
    cp=payload.get('separate_service_routes',{}).get('dated_coupon_context')
    if cp:
        out.append('<div class="card" id="dated-kohnan-coupon"><h3>期間限定のサービス料金と会員クーポンの区別</h3><p>'+E(cp['details'])+''.join(' <a href="'+E(ds[sid]['url'])+'">公式クーポン条件</a>' for sid in cp['source_ids'])+'</p></div>')
    out.append('<h2 id="individual-condition-questions">個店の具体条件で絞り込む</h2><p>157店全体を比較。特定の利用条件に対する根拠のみで判定し、一般的な提供掲載や空欄から利用可否を推定しません。</p>')
    for q,v in payload['condition_questions'].items():
        out.append('<section id="'+E(q)+'"><h3>'+E(v['title'])+'</h3><p>'+E(' / '.join(f"{QUESTION_STATUS[k]} {v['counts'].get(k,0)}店" for k in QUESTION_STATUS))+'。</p><ul>')
        for row in v['results']:
            if row['status']=='unknown':continue
            i=row['store_id'];st=stores[i]
            out.append('<li>'+E(st['official_name'])+'（'+E(st['prefecture'])+'）：'+E(QUESTION_STATUS[row['status']])+'。')
            for item in row['evidence']:
                e=ds[item['source_id']]
                out.append(E(item['reason'])+' <a href="'+E(e['url'])+'">参照根拠</a>'+(' p.'+E(item['source_page']) if item.get('source_page') else ''))
            out.append('<a href="facility-store-specific-conditions.html#'+E(detail_anchor(i,v['service_id']))+'">個店の条件</a></li>')
        out.append('</ul><details><summary>質問固有の根拠不足の店舗</summary><p>'+ '、'.join('<a href="facility-purpose-store-matrix.html#'+E(r['store_id'])+'">'+E(stores[r['store_id']]['official_name'])+'</a>' for r in v['results'] if r['status']=='unknown')+'</p></details></section>')
    out.append('<h2>目的別の比較</h2>')
    for qid,info in payload['scenarios'].items():
        q=info['definition'];rows=byq[qid];out.append('<section id="'+E(qid)+'"><h3>'+E(q['title'])+'</h3>')
        out.append('<p><strong>条件：</strong>'+E(q['condition'])+'。<strong>判定基準日：</strong>'+E(q.get('scenario_date',payload['evaluation_date']))+'（根拠確認日2026年12月26日）</p>')
        out.append('<p>DCM43店：'+E(count_text(info['chain_counts']['dcm']))+'。コーナン114店：'+E(count_text(info['chain_counts']['kohnan']))+'。</p>')
        out.append('<p>'+E(q['limit'])+'</p>')
        if qid=='online-pickup' and payload.get('pickup_wood_cross_service',{}).get('store_ids'):
            cross=payload['pickup_wood_cross_service']
            out.append('<div class="card" id="pickup-wood-cut"><h4>ネット注文した木材を受取店でカットしたい場合</h4><p>'+E(cross['conditional_text'])+'</p><p>選定店舗内で両サービスと受取カウンターを公式照合：'+str(len(cross['store_ids']))+'店。商品の在庫・加工内容・受付枠は未確定。'+''.join(' <a href="'+E(ds[sid]['url'])+'">公式条件</a>' for sid in cross['source_ids'])+'</p></div>')
        spe=payload.get('soil_photo_equipment_routes',{})
        def official_links(ids):
            return ''.join(' <a href="'+E(ds[sid]['url'])+'">'+E(ds[sid]['title'])+'</a>' for sid in ids)
        dfw=payload.get('dual_format_workshop_routes',{})
        if qid=='bought-hemming' and dfw.get('matched_pro'):
            out.append('<div class="card" id="hemming-pro-verified-pairs"><h4>同一所在地のPRO売場で確認できる購入ズボンのすそ上げ条件</h4><p>'+E(dfw['scope'])+'</p><p>PRO共通案内（2022年掲載）：購入ズボン1枚から、商品によって加工不可、注文が多い場合は日数を要する。'+official_links(['sdsk:k_hemming_pro'])+'</p><details><summary>住所・代表電話一致の対象 '+str(len(dfw['matched_pro']))+'店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+E(x['phone'])+official_links([x['source_id'],x['host_source_id']])+'</p>' for i,x in dfw['matched_pro'].items())+'</details><p>同名でも別番地または別電話のPRO店は適用外。ホームセンター側と別の購入品・レシート・受付条件を同一としない。</p></div>')
        if qid=='wood-10' and dfw.get('workshop_examples'):
            out.append('<div class="card" id="wood-staff-dated-examples"><h4>スタッフ加工とセルフ工作を使い分けた具体的な製作例</h4><p>過去の製作例であり現行の機械の最大寸法・加工精度・持込・納期を保証しません。</p>'+''.join('<p>'+E(stores[x['store_id']]['official_name'])+'（'+E(x['year'])+'）：'+E(x['example'])+' <a href="'+E(ds[x['source_id']]['url'])+'">'+('外部取材' if x.get('external') else '公式過去記事')+'</a>'+(' '+official_links([x['address_source_id']]) if x.get('address_source_id') else '')+'</p>' for x in dfw['workshop_examples'])+'</div>')
        fm=payload.get('farm_model_recycling_routes',{})
        if qid in ('repair-brushcutter','farm-rental') and fm.get('farm_products'):
            out.append('<div class="card" id="farm-model-aftercare-'+E(qid)+'"><h4>近江八幡店：購入候補4機種のメーカー別修理相談経路</h4><p>'+E(fm['farm_scope'])+'</p>'+table(['メーカー製品','商品コード','掲載税込価格','指定住所配送の追加送料'],[(x['model'],sku,f"{x['displayed_price_yen']:,}円",f"{x['delivery_surcharge_yen']:,}円") for sku,x in fm['farm_products'].items()])+'<p>購入商品価格と追加送料の内訳であり、貸出料金・修理費用・現在の在庫ではありません。</p><p>購入候補品の保証修理は保証書、相談は型式・製造番号・不具合内容・購入日・販売店名を準備。年1回の有料点検、補修部品供給の原則製造打切り後8年と特殊部品の納期相談はメーカー説明書上の条件です。'+official_links(fm['farm_source_ids'])+'</p><p>'+E(fm['farm_support'])+'</p><details><summary>個別商品・公式受取選択根拠</summary>'+''.join('<p>'+E(x['model'])+official_links([x['source_id'],x['selection_source_id']])+'</p>' for x in fm['farm_products'].values())+'</details></div>')
        if qid=='duplicate-key' and fm.get('key_direct'):
            kd=fm['key_direct']
            out.append('<div class="card" id="key-manufacturer-direct-alternative"><h4>店頭で作製できるか不明なとき：メーカー純正キーの独立経路</h4><p>'+E(kd['note'])+official_links(kd['miwa_source_ids']+kd['goal_source_ids'])+'</p><p>全国の店舗比較には算入せず、店舗での受取・当日作業・作成料金の根拠に転用しません。</p></div>')
        np=payload.get('nameplate_lead_time',{})
        if qid=='nameplate' and np.get('models'):
            out.append('<div class="card" id="nameplate-maker-lead-time"><h4>表札の製作実稼働日とカタログ別の参考価格</h4><p>'+E(np['scope'])+'。メーカー年末年始休業：2026年12月29日〜2027年1月4日。'+official_links(np['source_ids'])+'</p>'+table(['製品記号','区分','メーカー税込掲載価格','製作実稼働日','サイズ・変更条件'],[(x['model'],'・'.join(x['badges']),f"{x['price_yen']:,}円",str(x['days'])+'日',x['size']+'／'+x['detail']) for x in np['models']])+official_links([x['source_id'] for x in np['models']])+'<details><summary>DCMメーカー取扱店区分 '+str(len(np['dcm_dealers']))+'店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+E(x['badge'])+official_links([x['source_id']]+([x['address_source_id']] if x.get('address_source_id') else []))+'</p>' for i,x in np['dcm_dealers'].items())+'</details><details><summary>コーナン・メーカー取扱店一覧照合 '+str(len(np['kohnan_directory_candidates']))+'店（比較表とは別）</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+E(x['badge'])+official_links([x['source_id']])+'</p>' for i,x in np['kohnan_directory_candidates'].items())+'</details><p>製作初日を12/28または1/5と仮定した稼働日計算。土日、年末年始休業、1/11の祝日を除く。完成日や店頭受取の約束ではなく、校正・正式発注・出荷・配送は別。</p>'+table(['製品記号','12/28製作開始例','1/5製作開始例'],[(x['model'],x['example_dec28'],x['example_jan05']) for x in np['models']])+'</div>')
        ip53=payload.get('independent_pet_policy_routes',{})
        if qid in ('pet-groom','pet-overnight') and ip53.get('kitakami'):
            for key,title in (('kitakami','北上藤沢：運営ホテル規約と美容の受付・料金'),('inada','稲田：生体販売の猫専門と犬猫美容・宿泊の区別'),('hasunuma','さいたま蓮沼：実際の提供者と担当業務の確認先'),('onedo','三和こどもの国：運営の美容規約とホテルの世話方針')):
                x=ip53[key]
                out.append('<div class="card" id="independent-pet-'+E(key)+'-'+E(qid)+'"><h4>'+E(title)+'</h4><p>'+E(x['note'])+'</p>'+official_links(x['source_ids'])+'</div>')
        kg52=payload.get('kowa_groom_trial_routes',{})
        if qid=='pet-groom' and kg52.get('groom'):
            out.append('<div class="card" id="kowa-groom-role-options"><h4>トリマーの担当内容と美容オプションの確認先</h4><p>'+E(kg52['groom_note'])+'</p>'+official_links(kg52['groom_sources']+[kg52['promo_source_id']])+'<details><summary>犬美容を掲載する運営照合済みDCM '+str(len(kg52['groom']))+'店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+E(x['phone'])+official_links([x['source_id']])+'</p>' for i,x in kg52['groom'].items())+'</details><p>コーナン鎌倉大船の提供者公式求人も体調確認、シャンプー・ブロー、カット、カルテ記入の職務を掲載。現在のスタッフ配置や予約枠とは別。'+official_links([kg52['job_source_id']])+'</p></div>')
        if qid=='pet-overnight' and kg52.get('trial_stores'):
            out.append('<div class="card" id="kowa-purchase-dog-trial"><h4>ペットホテルとは別：迎入れ前に自宅で犬を1泊2日世話する体験</h4><p>'+E(kg52['trial_note'])+'</p>'+official_links([kg52['trial_source_id']])+'<details><summary>固定店舗内の直接照合 '+str(len(kg52['trial_stores']))+'店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'／'+E(x['provider'])+'：'+E(x['phone'])+official_links([x['source_id']])+'</p>' for i,x in kg52['trial_stores'].items())+'</details></div>')
        pro51=payload.get('pro_flyer_union_routes',{})
        if qid in ('large-transport','wood-transport','furniture-delivery') and pro51.get('delivery'):
            out.append('<div class="card" id="pro-advertisement-delivery-'+E(qid)+'"><h4>PRO限定広告の商品配送と通常配送は別の条件</h4><p>'+E(pro51['delivery_note'])+'</p>'+official_links(pro51['source_ids'])+'<details><summary>所在地・電話一致のPRO売場 '+str(len(pro51['delivery']))+'店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'／'+E(x['pro_name'])+official_links([x['source_id'],x['host_source_id']])+'</p>' for i,x in pro51['delivery'].items())+'</details></div>')
        if qid=='wood-10' and pro51.get('wood'):
            out.append('<div class="card" id="pro-union-product-wood-fee"><h4>組合員優待：材料代と加工料金を分けて計算</h4><p>'+E(pro51['union_note'])+'</p>'+official_links([pro51['union_source_id']])+'<details><summary>提携PRO売場 '+str(len(pro51['wood']))+'店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'／'+E(x['pro_name'])+(official_links([x['source_id'],x['host_source_id']]) if x.get('source_id') else '')+'</p>' for i,x in pro51['wood'].items())+'</details></div>')
        ddrp=payload.get('dcm_delivery_repair_pit_routes',{})
        if qid=='wood-transport' and ddrp.get('delivery_store_ids'):
            out.append('<div class="card" id="dcm-purchase-delivery-conditions"><h4>DCM：購入商品の配送と私物の持込配送を区別</h4><p>'+E(ddrp['delivery_note'])+'</p>'+official_links(ddrp['delivery_sources'])+'</div>')
        if qid=='bike-today' and ddrp.get('repair_store_ids'):
            out.append('<div class="card" id="dcm-other-purchase-repair"><h4>DCM：別の店舗で購入した商品の故障相談</h4><p>'+E(ddrp['repair_note'])+'</p>'+official_links(ddrp['repair_sources']+ddrp['warranty_sources'])+'</div>')
        if qid=='online-pickup' and ddrp.get('pickup_sources'):
            out.append('<div class="card" id="dcm-store-order-pickup"><h4>ネット注文とは別：DCM店頭取り寄せ品の本人確認</h4><p>'+E(ddrp['pickup_note'])+'</p>'+official_links(ddrp['pickup_sources'])+'</div>')
        if qid=='tire-general' and ddrp.get('pit_stores'):
            out.append('<div class="card" id="jca-pit-same-visit"><h4>購入したタイヤを買い物中に交換する予約の確認先</h4><p>'+E(ddrp['pit_note'])+'</p>'+official_links(ddrp['pit_sources'])+''.join('<p>'+E(stores[i]['official_name'])+official_links([v['source_id']])+'</p>' for i,v in ddrp['pit_stores'].items())+'</div>')
        if qid=='diy-lesson' and ddrp.get('ishikawa_source_id'):
            out.append('<div class="card" id="dcm-ishikawa-pinball"><h4>石川店の1月講座：自宅で色を付けるピンボール</h4><p>2027年1月9日の公開講座は木工用接着剤と釘で組立、無塗装で完成後、自宅で着色する例。参加費1,000円の掲載、配送・空き・予約成立は未確認。</p>'+official_links([ddrp['ishikawa_source_id']])+'</div>')
        dfw2=payload.get('dcm_faq_wood_workshop_routes',{})
        if qid in ('wood-10','wood-transport') and dfw2.get('wood_store_ids'):
            out.append('<div class="card" id="dcm-wood-cut-delivery-'+E(qid)+'"><h4>切った木材を自宅に届けてもらいたい場合</h4><p>'+E(dfw2['wood_note'])+'</p>'+official_links(dfw2['wood_source_ids'])+'<details><summary>個店公式で木材カット・商品配達の両掲載 '+str(len(dfw2['wood_store_ids']))+'店</summary>'+''.join('<p><a href="'+E(stores[i]['source_url'])+'">'+E(stores[i]['official_name'])+'</a></p>' for i in dfw2['wood_store_ids'])+'</details></div>')
        if qid=='workroom-purchased' and dfw2.get('external_workroom_stores'):
            out.append('<div class="card" id="dcm-self-workshop-same-visit"><h4>購入後その場で作るセルフ工作室の確認例</h4><p>'+E(dfw2['self_note'])+'</p>'+official_links([dfw2['self_workroom_source_id'],dfw2['taihei_source_id']])+'<details><summary>個店の外部施設紹介 '+str(len(dfw2['external_workroom_stores']))+'店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+' <a href="'+E(ds[x['source_id']]['url'])+'">外部施設紹介（空き・現行時間は未確認）</a></p>' for i,x in dfw2['external_workroom_stores'].items())+'</details></div>')
        if qid=='diy-lesson' and dfw2.get('ebisu_source_ids'):
            out.append('<div class="card" id="dcm-ebisu-lesson-takehome"><h4>恵比寿の1月講座：石鹸作品の持ち帰り</h4><p>2027年1月23日の石鹸ドーナツの講座は完成品をケーキボックスに入れて持ち帰る案内。配送・予約成立・別講座条件は未確認。</p>'+official_links(dfw2['ebisu_source_ids'])+'</div>')
        if qid=='photo-print' and dfw2.get('photo_event'):
            v=dfw2['photo_event']
            out.append('<div class="card" id="dcm-ginan-photo-event"><h4>岐南店の単発犬撮影会（通常写真プリントと別）</h4><p>'+E(v['note'])+'</p>'+official_links(v['source_ids'])+'</div>')
        if qid=='remodel-home' and dfw2.get('cleaning_web'):
            v=dfw2['cleaning_web']
            out.append('<div class="card" id="dcm-web-cleaning-discount"><h4>店頭契約と別のWEB限定清掃サービス：期間・注文額条件</h4><p>'+E(v['note'])+'</p>'+official_links([v['source_id']])+'</div>')
        if dfw2.get('faq_routes'):
            v=dfw2['faq_routes']
            if qid=='duplicate-key':
                out.append('<div class="card" id="dcm-key-faq-direct"><h4>DCM公式FAQの南京錠・合鍵条件</h4><p>一部南京錠は元鍵持参で確認。複製用スペア鍵、変形・破損鍵は公式FAQで不可。個店の専門テナントの独自条件、受付・料金は別確認。</p>'+official_links(v['key_source_ids'])+'</div>')
            if qid=='bike-home':
                out.append('<div class="card" id="dcm-bike-transport-faq"><h4>購入した自転車の配送と貸出車を比較</h4><p>公式FAQでは購入自転車の配送可能・配送料店頭確認。貸出トラックの事前予約は行わず、原則90分まで無料。両サービスの実施、当日枠・車種・費用は個店確認。</p>'+official_links([v['bike_source_id']]+v['truck_source_ids'])+'</div>')
            if qid=='tax-refund':
                out.append('<div class="card" id="dcm-tax-faq-direct"><h4>DCM公式FAQの免税対応店舗</h4><p>公式FAQはなんば店と成田店を掲載（選定対象はなんば店のみ）。現行の免税手続・対応事業者・機器・料金の個店根拠には転用しない。</p>'+official_links([v['tax_source_id']])+'</div>')
        bpc=payload.get('bike_purchase_contact_routes',{})
        if qid=='bike-today' and bpc.get('store_ids'):
            out.append('<div class="card" id="bike-purchase-contact"><h4>購入した自転車の修理相談：購入店とネット注文の窓口を区別</h4><p>公式個店の簡易修理・調整掲載 '+str(len(bpc['store_ids']))+'店を照合。'+E(bpc['note'])+'</p>'+official_links(bpc['source_ids'])+'<p>'+E(bpc['product_note'])+'</p>'+official_links(list(bpc['product_sources'].values()))+'</div>')
        if qid=='tax-refund' and bpc.get('gardens_tax_reference'):
            v=bpc['gardens_tax_reference']
            out.append('<div class="card" id="gardens-mall-tax-reference"><h4>ガーデンズうめきた：商業施設の個店情報</h4><p>'+E(v['note'])+'</p>'+official_links([v['source_id']])+'</div>')
        pwr=payload.get('pet_window_reference_routes',{})
        if qid=='remodel-home' and pwr.get('window'):
            v=pwr['window']
            out.append('<div class="card" id="window-subsidy-2026-2027"><h4>窓の断熱リフォーム：2026年の申請締切と2027年の予定を分けて確認</h4><p>確認日 '+E(v['checked'])+'。'+E(v['note'])+'</p>'+official_links(v['source_ids'])+'</div>')
        if qid in ('pet-overnight','pet-groom') and pwr.get('pet_routes'):
            out.append('<div class="card" id="pet-provider-reference-'+E(qid)+'"><h4>提供者予約案内と外部店舗紹介の確認先</h4><p>宿泊の規約と短時間預かりの規約は別。外部紹介の内容が公式と異なる場合は公式個店案内を優先し、現行の実施・料金・割引は個別確認。予約操作や問い合わせはしていません。</p>'+''.join('<p>'+E(stores[i]['official_name'])+' '+E(x['note'] if 'note' in x else x.get('conflict',''))+official_links([x['provider_source_id']]+([x['hotel_source_id']] if x.get('hotel_source_id') else [])+([x['trimming_source_id']] if x.get('trimming_source_id') else []))+' <a href="'+E(ds[x['external_source_id']]['url'])+'">外部店舗紹介（現在の規約とは限らない）</a></p>' for i,x in pwr['pet_routes'].items())+'</div>')
        ar=payload.get('appliance_reform_routes',{})
        if qid=='furniture-delivery' and ar.get('appliance_prices'):
            out.append('<div class="card" id="appliance-delivery-installation"><h4>家具組立とは別の経路：DCM購入家電の配送・設置・接続</h4><p>'+E(ar['scope'])+'。住まいるヘルパー掲載と商品配送掲載を照合した'+str(len(ar['delivery_store_ids']))+'店についてメーカーではなくDCMの共通工賃情報を追加。</p>'+table(['品目','標準工賃（税込）','作業範囲・追加条件'],[(x['name'],'／'.join(a+' '+f"{b:,}円" for a,b in x['bands']),x['scope']) for x in ar['appliance_prices']])+official_links([x['source_id'] for x in ar['appliance_prices']])+'<p>エレベーターなし3階では税込2,200円、以降1階ごと1,100円追加（冷蔵庫・洗濯機、テレビは45インチ以上に限定）。4階のドラム式洗濯機なら標準工賃10,450円＋階上料3,300円＝13,750円の参考額。製品代、旧品リサイクル、追加作業・搬入条件は別。'+official_links(ar['stair_example']['source_ids'])+'</p></div>')
        if qid=='remodel-home' and ar.get('reform_store_routes'):
            labels={'clean':'ハウスクリーニング','termite':'シロアリ予防・駆除','drain':'排水管クリーニング'}
            out.append('<div class="card" id="reform-specialty-reception"><h4>DCM工種別の受付可能店舗と回答に要する日数</h4><p>公式3工種の地域別受付一覧で'+str(len(ar['reform_store_routes']))+'店の店名・地域を照合。問い合わせへの回答は数日かかる場合があり、工事完了までの日数や即日相談の可否とは別。店頭契約経路とWeb限定提供会社の直接契約は別。'+official_links(list(ar['reform_source_ids'].values()))+'</p><details><summary>各店舗の受付工種</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+E('、'.join(labels[k] for k in v))+official_links(list(v.values()))+'</p>' for i,v in ar['reform_store_routes'].items())+'</details><p>シロアリ予防は1坪（3.3㎡）税込5,980円〜、調査・見積無料。駆除・追加工事は別。</p></div>')
            v=ar['drain_comparison']
            out.append('<div class="card" id="drain-cleaning-scope-comparison"><h4>排水管クリーニングの作業範囲と掲載価格を比較</h4>'+table(['提供者・経路','税込標準価格','作業範囲'],[('DCM専用受付','9,900円','屋外マス・専用10mノズル／約2時間'),('コーナン専用工事','54,780円','屋内器具配管・枝管・屋外マス・本管／約2時間')])+'<p>'+E(v['scope'])+official_links([v['dcm_source_id'],*v['kohnan_source_ids']])+'</p></div>')
            f=ar['fair']
            out.append('<div class="card" id="reform-winter-fair-2026"><h4>2026冬のリフォームフェア：対象店舗と標準価格例</h4><p>'+E(f['through'])+'まで、選定DCMリフォーム掲載店のうち'+str(len(f['store_ids']))+'店を公式開催店一覧で照合。'+E(f['scope'])+official_links(f['source_ids'])+'</p>'+table(['製品・プラン','掲載税込価格'],[(k,f"{v:,}円") for k,v in f['prices']])+'<details><summary>対象店</summary>'+''.join('<p>'+E(stores[i]['official_name'])+' <a href="'+E(x['flyer_url'])+'">公式掲載チラシ</a></p>' for i,x in f['store_ids'].items())+'</details></div>')
        wpt=payload.get('welfare_product_trial_routes',{})
        if qid=='welfare-rental' and wpt.get('voice'):
            out.append('<div class="card" id="welfare-product-trial-routes"><h4>福祉用具を選ぶ前に実物を試す：メーカー別の店舗・確認先</h4><p>'+E(wpt['scope'])+'</p><h5>Active Sleep：ベッドの製品体験</h5>'+table(['店舗','製品体験の予約経路','根拠'],[(stores[i]['official_name'],('電話予約：'+x['phone']) if x['verified_reservation'] else 'メーカー掲載電話が別店舗と一致。DCM専門窓口 '+x['phone']+' に確認',x['note']) for i,x in wpt['sleep'].items()])+''.join('<p>'+E(stores[i]['official_name'])+official_links(x['source_ids'] if x['verified_reservation'] else x['source_ids'][1:])+'</p>' for i,x in wpt['sleep'].items())+'<h5>あゆみシューズ：普段の補装具・靴下に合わせて靴を選ぶ</h5><p>メーカーのサイズ計測案内では補装具や靴下を着用して計測すること、左右別サイズ・片足購入（一部除く）が可能と説明。試着品・採寸対応・在庫は来店前に確認。'+official_links(wpt['shoe_source_ids'])+'</p>'+''.join('<p>'+E(stores[i]['official_name'])+' '+E(x['phone'])+official_links(x['source_ids'][:1])+'</p>' for i,x in wpt['shoe'].items())+'<h5>ユアトーン：購入前に電気式人工喉頭の実機を試す</h5><p>メーカーの取扱店一覧とFAQを照合。給付申請・適用条件は居住市区町村に確認し、見積書は販売店へ相談。1週間デモ貸出はメーカー又は第一医科への問い合わせ経路で、DCMでの貸出や当日利用の約束ではない。オンライン直販では日常生活用具給付の対象にならないと案内。'+official_links(wpt['voice_source_ids'])+'</p>'+''.join('<p>'+E(stores[i]['official_name'])+' '+E(x['phone'])+'</p>' for i,x in wpt['voice'].items())+'</div>')
        if qid=='welfare-rental' and ar.get('welfare_display'):
            v=ar['welfare_display']
            out.append('<div class="card" id="welfare-manufacturer-display"><h4>福祉用具のメーカー常設展示例</h4><p>RTワークス公式に掲載の製品型番。展示現況、試乗、購入・貸与在庫や予約の可否は要確認。石川店はメーカー掲載であり、固定比較の福祉用具サービス行を追加していません。'+official_links([v['source_id']])+'</p>'+table(['店舗','型番'],[(stores[i]['official_name'],x) for i,x in v['store_ids'].items()])+'</div>')
        special=payload.get('special_pickup_receipt_routes',{})
        if qid=='online-pickup' and special.get('camp_products'):
            out.append('<div class="card" id="camp-bbq-takeback"><h4>CAMP DEPOTでBBQコンロを受け取り、古いコンロを引き取り相談したい場合</h4><p>'+E(special['notice'])+'</p>')
            sku='4522831024131';products=special['camp_products'];base=products[sku]
            out.append('<p>'+E(base['name'])+'（JAN '+E(sku)+'）：'+E(base['checked_jst'])+'に7店舗で選択可能、5,038円（税込）表示。別商品は下表のとおり異なる。回収は同等旧品を店舗持込、品目・受付と必要書類を事前確認。'+official_links([special['waste_source_id'],special['receipt_source_id'],base['product_source_id'],base['selection_source_id']])+'</p>')
            rows_camp=[]
            for i in special['camp_stores']:
                b=base['stores'][i];weber=products['0077924148460']['stores'][i]
                rows_camp.append((stores[i]['official_name'],'選択可（取寄せ表示）' if b['displayed_state']=='取り寄せ' else '選択可（数量表示あり）','選択可' if weber['selectable'] else '当該商品の選択対象外'))
            out.append(table(['店舗','KG23-4131 5,038円','Weber 47cm 17,990円'],rows_camp))
            out.append('<p>Weberの47cmは5店が選択可能、鳳東町・大津堅田は当該商品の対象外。選択結果は確認時点で、受付・在庫・予約成立を保証しない。'+official_links([products['0077924148460']['product_source_id'],products['0077924148460']['selection_source_id']])+'</p></div>')
        farm=payload.get('independent_farm_rental_reference',{})
        if qid=='farm-rental' and farm:
            out.append('<div class="card" id="independent-farm-rental-reference"><h4>近江八幡で貸出機種・料金を相談する別事業者</h4><p>'+E(farm['scope'])+'</p>')
            out.append('<p>'+E(farm['provider'])+'（'+E(farm['address'])+'）：'+E(farm['machine'])+'、1日'+E(f"{farm['daily_price_yen']:,}円（税込）")+'の掲載例。作業面積約'+E(farm['reference_plot_area_m2'])+'㎡までの目安、掲載機種・仕様は参考で実物・空きは要確認。</p>')
            farm_rows=[]
            for title,km,legs in [('店頭で引取と返却（運搬費なし）',None,0),('道路距離10km以下、片道1便',10,1),('道路距離10km以下、配達・引取2便',10,2),('道路距離10km超15km以下、配達・引取2便',15,2)]:
                ref=independent_farm_reference_total(farm,1,km,legs)
                farm_rows.append((title,f"{ref['rental_yen']:,}円",f"{ref['delivery_yen']:,}円",f"{ref['total_yen']:,}円"))
            out.append(table(['小型1日参考例','貸出料金','配送掲載額','掲載額の単純合計'],farm_rows))
            out.append('<p>'+E(farm['tax'])+'。'+E(farm['delivery_note'])+'。'+E(farm['process'])+'。1便だけの依頼や最終額は個別確認。'+official_links(farm['source_ids'])+'</p></div>')
        if qid=='online-pickup' and spe.get('dcm_online_closure'):
            v=spe['dcm_online_closure']
            out.append('<div class="card" id="dcm-old-online-closure"><h4>DCM旧オンライン通販の閉店と別経路の区別</h4><p>'+E(v['details'])+official_links([v['source_id']])+'</p></div>')
        if qid=='repot-own' and spe.get('soil_routes'):
            v=spe['soil_routes'];d=v['dcm_soil'];k=v['kohnan_pot'];c=v['cainz_soil']
            out.append('<div class="card" id="used-soil-pot-routes"><h4>植え替えではなく不要な土・鉢を処分する場合：3つの異なる条件</h4><p>植え替え作業の提供とは別の経路であり、157店の条件集計に追加しません。</p>')
            out.append('<p><strong>DCM（指定用土）：</strong>'+E(d['condition'])+'。公式対象一覧'+E(d['directory_total_stores'])+'店舗中、選定157店に含まれる9店の名前・住所・電話を照合。'+official_links(d['source_ids'])+'</p>')
            out.append('<details><summary>対象店9店と対象商品15品のJAN・容量</summary>'+table(['店舗','所在地','電話'],[(x['official_name'],x['address'],x['phone']) for x in d['exact_selected_stores'].values()])+table(['JAN','商品','容量'],[(x['jan'],x['product_name'],x['capacity']) for x in d['products']])+'</details>')
            out.append('<p><strong>コーナン（買替えの鉢）：</strong>'+E(k['condition'])+official_links(k['source_ids'])+'</p><p><strong>カインズ（選定外の期間限定例）：</strong>'+E(c['condition'])+official_links(c['source_ids'])+'</p></div>')
        if qid=='photo-id' and spe.get('dnp_exact_hours'):
            out.append('<div class="card" id="dnp-certificate-photo-hours"><h4>証明写真機の24時間掲載を公式照合した3店</h4><p>ホームセンター本体の営業時間とは別。臨時休止、アクセス、故障時の利用は保証しません。</p>')
            for i,x in spe['dnp_exact_hours'].items():
                out.append('<p>'+E(stores[i]['official_name'])+'：'+E(x['published_service_hours'])+'、'+E(x['location'])+official_links([x['source_id']])+'</p>')
            out.append('<p>ME Group Japanの掲載を確認した11店について、パスポートのオンライン申請で使う写真の加工制限を別途掲載。一般撮影の禁止ではなく、提出先の適合条件です。'+official_links(spe['passport_photo_source_ids'])+'</p></div>')
        road=payload.get('truck_road_pet_directory_routes',{})
        if qid=='large-transport' and road.get('stores'):
            v=road['cainz_comparison']
            out.append('<div class="card" id="truck-public-road-conditions"><h4>購入品を自分で運ぶ場合：貸出の店舗条件と運転の公的条件を分ける</h4><p>コーナンの選定104店にトラック貸出掲載（軽103、1.5t15、1.5t超5、重複あり）。'+E(road['scope_note'])+'。警察庁は従来免許証またはマイナ免許証の携帯を案内。店頭でのマイナ免許証受付、レシート・申込書、追加料金、保険条件は個店確認。'+official_links(road['source_ids'])+'</p>')
            out.append(table(['免許区分の例','車両総重量','最大積載量','乗車定員（上限）'],[(x['licence'],str(x['gross_under_t'])+'t未満',str(x['payload_under_t'])+'t未満',x['seats_max']) for x in road['license_table']]))
            out.append('<p>表は上限の組合せを示し、保有免許と実車の車検証の全条件を照合するためのもの。AT等の個別限定も確認。貸出ラベルだけから普通免許可とは判断しません。積載重量・寸法・積載方法の法定制限も確認してください。</p>')
            out.append('<p><strong>選定外の比較例・カインズ：</strong>最長'+E(v['max_minutes'])+'分、走行'+E(v['max_km'])+'kmまで。閉店'+E(v['last_acceptance_minutes_before_close'])+'分前まで受付。'+E(v['conditions'])+'。延長は前提とせず、遅延時の補償金は'+E('／'.join(z['interval']+' '+f"{z['yen']:,}円" for z in v['late_charge_yen']))+'。'+official_links([v['source_id']])+'。DCM・コーナンの規約や料金には転用しません。</p></div>')
        if qid=='heavy-truck' and road.get('stores'):
            out.append('<div class="card" id="truck-weight-licence-check"><h4>1.5t超の名称だけでは運転できる免許は確定しない</h4><p>個店公式の準中型以上の記載を優先し、車検証の総重量・積載量・定員と免許の限定条件で実車を確認。'+E(road['scope_note'])+official_links(road['source_ids'])+'</p><p><a href="facility-purpose-analysis.html#truck-public-road-conditions">免許区分・制限・他チェーンの別条件</a></p></div>')
        if qid=='pet-groom' and road.get('pet_independent_pages'):
            v=road['pet_independent_pages']
            out.append('<div class="card" id="pet-independent-provider-list"><h4>コーワペッツの現行個店ページ14店を個別に照合</h4><p>店名・所在地・電話を照合。掲載対象動物の違いと部門営業時間を示し、個別サービス最終受付、短時間預かり、予約成立は未確認。掲載のない動物を不可と断定しません。</p>')
            out.append('<details><summary>個別の提供者情報</summary>'+table(['店舗','提供者ページ掲載サービス','提供者店舗営業時間','問い合わせ番号'],[(x['official_name'],'／'.join(x['listed_services']) or '生体部門掲載のみ、対象サービスは別経路確認',x['provider_shop_hours'],'、'.join(x['phones'])) for x in v.values()])+'</details>')
            out.append('<p>東大阪菱江店はコーワペッツ個店ページに小動物・観賞魚のみの掲載で、トリミング・ホテルはサービス欄未掲載。他方、コーナン公式個店とPet Plaza予約には掲載があるため、提供経路を同一視せず、実際の担当・受付を確認。同じ所在地にKEN &amp; ONEの別電話・別保管登録も確認（072-975-5333／大阪府登録第4628-2号）。個々のサービス担当や適用料金は別確認。'+official_links([v['kohnan:76']['source_id'],v['kohnan:76']['separate_registered_operator']['source_id']])+'</p><p>小牧店は犬のトリミング・ホテルについて店頭または電話予約と明記。各店舗への電話案内とPet Plazaオンライン予約経路は別の案内です。'+official_links([v['kohnan:204']['source_id'],road['kowa_hotel_search_source_id'],road['kowa_trim_search_source_id']])+'</p></div>')
        if qid=='welfare-rental' and road.get('welfare_municipal_purchase_documents'):
            out.append('<div class="card" id="welfare-local-purchase-application"><h4>貸与ではなく介護保険の対象福祉用具を購入する場合の自治体申請</h4><p>各市の被保険者で対象福祉用具を指定販売事業者から購入する場合の条件。通常のレンタル・店頭相談の持参物とは別。現行指定、給付決定、個店の受領委任払登録、保険者の市区町村は別確認。</p>')
            for i,x in road['welfare_municipal_purchase_documents'].items():
                out.append('<p>'+E(stores[i]['official_name'])+'（'+E(x['city'])+'）：'+E(x['requirements'])+official_links(x['source_ids'])+'</p>')
            out.append('</div>')
        brs=payload.get('bike_registration_support_routes',{})
        if qid=='bike-today' and brs.get('registration_stores'):
            v=brs['registration_stores'];r=brs['recall'];a=brs['aftercare_details']
            out.append('<div class="card" id="bike-security-registration-directory"><h4>自転車防犯登録の指定店一覧と修理掲載を照合</h4><p>選定店のうち28店の店舗名称・所在地・電話を独立した指定団体一覧で照合（うち通常自転車修理掲載19店）。防犯登録は通常修理・TS点検整備と異なる手続。同時受付、当日完了、他店購入車の修理、現行指定と個店条件の確認は別です。京都の2店は電話が一致せず確定対象から除外しました。</p>')
            out.append('<details><summary>登録所一覧と選定店の一致</summary>'+table(['店舗','都道府県','登録所電話','通常修理掲載'],[(stores[i]['official_name'],x['prefecture'],x['phone'],'あり（受付条件別）' if x['bike_repair_listed'] else '未確認') for i,x in v.items()])+'</details>')
            for name,g in brs['region_guides'].items():
                out.append('<p>'+E(name)+'：防犯登録料'+E(str(g['fee_yen'])+'円（'+g['tax']+'）')+(E('／有効'+str(g['valid_years'])+'年') if g['valid_years'] else '')+'。'+E(g['conditions'])+official_links([g['source_id']]+([g['supporting_source_id']] if g.get('supporting_source_id') else []))+'</p>')
            out.append('<p>登録所一覧：'+official_links(list(dict.fromkeys([x['source_id'] for x in v.values()]+[brs['kanagawa_directory_page_source_id']])))+'。</p></div>')
            out.append('<div class="card" id="bike-repair-membership-exclusions"><h4>コーナンの新車購入当日加入プラン：現地で作業できない場合</h4><p>対象地域の所在地を照合した61店。'+E(a['scope'])+E(a['restriction'])+official_links([a['source_id']])+'</p></div>')
            out.append('<div class="card" id="dcm-electric-cycle-recall"><h4>故障相談の前に：2026年8月公表の対象電動アシスト自転車の回収</h4><p>DCM販売分の対象候補は'+E('・'.join(r['dcm_names']))+'、販売期間'+E(r['dcm_sales_from'])+'〜'+E(r['dcm_sales_through'])+'。大日産業の対象候補型式'+E('、'.join(r['manufacturer_models']))+'（メーカー出荷期間'+E(r['manufacturer_shipping_from'])+'〜'+E(r['manufacturer_shipping_through'])+'）。販売店と製造元の期間は同一ではありません。'+E(r['details'])+official_links(r['source_ids'])+'</p></div>')
        cms=payload.get('cycle_manufacturer_routes',{})
        if qid=='bike-today' and cms.get('dealer_routes'):
            out.append('<div class="card" id="bike-manufacturer-specialty-routes"><h4>自転車の製品・メーカーによって異なる修理相談とタイヤ保証</h4><p>メーカー取扱一覧と現行店舗を照合したDCM'+str(len(cms['dealer_routes']))+'店。武田産業のHEAD・CHACLE製品については購入店または取扱店へ不具合相談し、販売店で修理できない場合は販売店を介してメーカー修理を相談します。通常の他社車両の修理受付、出張修理、即日完了、在庫を保証するものではありません。'+official_links(cms['source_ids'])+'</p><p>CHACLEエアレスタイヤは摩耗した際、購入店や取扱店での交換を推奨。購入後30日以内のW補償登録と3年保証条件、摩耗画像・購入証明をメーカーへ提出。条件成立時の無償はタイヤ代金であり、交換工賃の無料は確認していません。EASYBIKEは補助輪取付不可、専用前かご・泥除け販売なし（他車種に転用しない）。</p><details><summary>公式取扱店・製品区分の照合</summary>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+E('・'.join(v))+official_links([x['source_id'] for x in v.values()])+official_links(list(dict.fromkeys(x['address_source_id'] for x in v.values() if x.get('address_source_id'))))+'</p>' for i,v in cms['dealer_routes'].items())+'</details><p>丸石サイクルの製品別取扱・展示の掲載資料（過去資料を含む）は別。購入先への修理相談、商品車種名・車種記号を事前確認。試乗、現行取り扱い、通常修理受付は未確認。</p>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+E('、'.join(x['model'] for x in v))+official_links([x['source_id'] for x in v])+'</p>' for i,v in cms['maruishi_routes'].items())+'</div>')
            out.append('<div class="card" id="bike-additional-registration"><h4>茨城・山口県の防犯登録指定店と地域の手続き</h4><p>自転車本体、本人確認書類及び購入・譲受を示す書類が必要。茨城県800円、山口県700円（非課税）、有効8年。山口県の指定団体は来店前の連絡を案内。通常の修理予約や即日修理とは別。</p>'+''.join('<p>'+E(stores[i]['official_name'])+'：'+str(x['fee_yen'])+'円・'+str(x['years'])+'年 '+official_links([x['source_id'],x['guide_source_id']])+'</p>' for i,x in cms['registration'].items())+'</div>')
            r=cms['recall'];out.append('<div class="card" id="panasonic-bicycle-battery-recall"><h4>パナソニック：電動アシスト自転車用バッテリーの無償交換と通常回収の違い</h4><p>'+E(r['scope'])+'。メーカー照会窓口 '+E(r['phone'])+'（月〜金9〜17時、祝日・メーカー休日除く）。'+official_links(r['source_ids'])+'</p></div>')
        if qid=='bike-home' and cms.get('recall'):
            out.append('<p><a href="facility-purpose-analysis.html#panasonic-bicycle-battery-recall">電動アシスト自転車の対象電池の無償交換・通常回収との区別</a></p>')
        if qid=='bike-home' and brs.get('registration_stores'):
            out.append('<p><a href="facility-purpose-analysis.html#bike-security-registration-directory">防犯登録指定店の照合・地域料金（修理とは別）</a>／<a href="facility-purpose-analysis.html#dcm-electric-cycle-recall">対象電動アシスト自転車の回収情報</a></p>')
        if qid=='home-help' and brs.get('convenience_support'):
            v=brs['convenience_support'];s=brs['outlet_and_storage']['storage_reform_examples']
            out.append('<div class="card" id="convenience-support-fixture-conditions"><h4>購入した家の設備・収納庫の取付・組立：具体的な作業例</h4><p>コーナンのコンビニサポート掲載47店。一般家庭向け、購入商品限定、基本作業税込。実際の作業・現地エリア・追加費用は個店見積。</p>'+table(['対象','基本作業料の目安','条件'],[(x['name'],str(x['yen'])+'円〜/'+x['unit'],x['condition']) for x in v['fixtures']])+official_links(v['source_ids'])+'</div>')
            out.append('<div class="card" id="furniture-delivery-vs-home-support"><h4>組立配送と自宅施工の別手段を同一店舗で比較できる39店</h4><p>家具組立配送は購入家具の配送＋組立。本ページの自宅施工の基本費用を家具配送込みの料金に転用しません。セット注文可否、対象品・配送/施工料金を店頭で確認。</p><details><summary>両サービスの公式掲載がある39店</summary><p>'+E('、'.join(stores[i]['official_name'] for i in v['both_furniture_delivery_store_ids']))+'</p></details></div>')
            out.append('<div class="card" id="small-shed-product-examples"><h4>コンビニサポートと専用リフォーム工事の小型収納庫例を区別する</h4><p>コンビニサポートの基本組立（8,800円〜）とは別。下表はリフォームの特定商品・組立費、いずれもアンカー工事費別、税込で単純加算した参考値。期限・追加費用・個店受付の確認が必要。</p>'+table(['機種','本体','組立基本','単純合計例','必要ブロック（工事注文サービス）','本体掲載価格期限'],[(x['model'],f"{x['product_taxin_yen']:,}円",f"{x['base_assembly_taxin_yen']:,}円〜",f"{x['simple_sum_reference_yen']:,}円〜",x['blocks'],x['valid_through']) for x in s])+'<p>本体組立約60分、アンカー工事目安コンクリート30分・土60分・アスファルト90分。現場状況で変動し、注文から施工までの日数ではありません。'+official_links([x['source_id'] for x in s])+'</p></div>')
        if qid=='furniture-delivery' and brs.get('convenience_support'):
            out.append('<p><a href="facility-purpose-analysis.html#furniture-delivery-vs-home-support">家具配送組立と購入家具の自宅施工の相違・両方掲載店舗39店</a></p>')
        if qid=='remodel-home' and brs.get('outlet_and_storage'):
            v=brs['outlet_and_storage']['kawanishi'];c=brs['outlet_and_storage']['kamakura'];tt=v['treasia'];ss=v['stedia']
            out.append('<div class="card" id="kohnan-exhibit-price-conflict"><h4>川西久代店の展示処分品の公式価格差</h4><p>展示品トレーシアは商品一覧・詳細とも商品代'+E(f"{tt['detail_taxin_yen']:,}円（税込）")+'、一覧上2027年2月28日まで。STEDIAは一覧と詳細の公開価格が異なります。</p>'+table(['機種','商品一覧（商品代）','個別ページ（商品代）','判定'],[(ss['model'],f"{ss['list_taxin_yen']:,}円",f"{ss['detail_taxin_yen']:,}円",'不一致・店舗確認')])+'<p>'+E(v['details'])+official_links(v['source_ids'])+'</p><p>鎌倉大船店：'+E(c['details'])+official_links(c['source_ids'])+'</p></div>')
        tro=payload.get('tool_reform_outlet_routes',{})
        if qid=='drill-2n' and tro.get('tool_rental'):
            v=tro['tool_rental']
            out.append('<div class="card" id="dcm-rental-before-buying"><h4>工具を購入する前に試したい場合と、購入材料を店内加工する場合</h4><p>DCMの公式レンタル案内は、購入するまでもない作業や購入前の試用が対象。貸出は本体のみで先端工具は別。サービスカウンターまたはDIYリフォームカウンターが申込先。個店の担当窓口・希望機種・受付枠は別確認。'+official_links(v['source_ids'])+'</p><p>下記は工具貸出と工作室の両経路があり、今回別経路の区別を確認した'+str(len(v['dual_workroom_store_ids']))+'店。同時利用・貸出工具の持込を意味しません。</p><details><summary>今回照合した店舗</summary>'+table(['店舗','比較する用途'],[(stores[i]['official_name'],'購入前試用／購入材料の店内加工') for i in v['dual_workroom_store_ids']])+'</details></div>')
        if qid=='workroom-purchased' and tro.get('floor_search'):
            v=tro['floor_search']
            out.append('<div class="card" id="dcm-store-floor-search"><h4>購入材料を探す場合：店舗内売場検索</h4><p>選定DCM43店の公式店舗ページから店舗内検索へのリンクと店舗名を照合。'+E(v['scope'])+official_links([v['source_id']])+'</p><details><summary>個店の店舗内検索</summary>'+''.join('<p>'+E(stores[i]['official_name'])+official_links([x['map_source_id']])+'</p>' for i,x in v['stores'].items())+'</details></div>')
        if qid=='tire-general' and tro.get('pit_photos'):
            v=tro['pit_photos']
            out.append('<div class="card" id="auto-in-pit-photo-evidence"><h4>AUTO INの公式個店写真で確認した作業場</h4><p>公開写真は設備の現在の稼働・対応車種・予約や機種の保証ではありません。南生駒店に同一運営者の条件を転用していません。</p>')
            for i,x in v.items():
                out.append('<p>'+E(stores[i]['official_name'])+'：'+E(x['observation'])+official_links([x['source_id'],x['image_source_id']])+'</p>')
            out.append('</div>')
        if qid=='remodel-home' and tro.get('outlet_products'):
            out.append('<div class="card" id="exhibit-item-price-comparison"><h4>公式展示処分品：個別商品の展示履歴と掲載価格</h4><p>'+E(tro['outlet_scope'])+'</p>')
            for x in tro['outlet_products']:
                vals='／'.join(f"{y['taxin_yen']:,}円"+('（'+y['valid_through_in_list']+'まで）' if y['valid_through_in_list'] else '') for y in x['lists'])
                out.append('<p><strong>'+E(stores[x['store_id']]['official_name'])+'：</strong>'+E(x['title'])+'（展示月 '+E(x['display_month'])+'）。一覧 '+E(vals)+'、個別ページ '+E(f"{x['detail_taxin_yen']:,}円（税込）")+'。'+E('価格不一致・店舗確認。' if x['price_conflict'] else '掲載額一致・現行価格は店舗確認。')+E('現行比較表のリフォーム掲載と照合済。' if x['remodeling_listed'] else '現行比較表のリフォーム掲載行は追加していません。')+official_links([x['source_id']]+[y['source_id'] for y in x['lists']])+'</p>')
            out.append('</div>')
            out.append('<div class="card"><h4>取付相談の対象設備と店頭展示を区別</h4><p>'+E(tro['fixture_scope'])+' 今回'+str(len(tro['fixture_form_store_ids']))+'店の対象工種の仮受付経路を紐付け。</p></div>')
        pst=payload.get('pet_specialist_tire_routes',{})
        if qid in ('pet-groom','pet-overnight','pet-short') and pst.get('pets'):
            out.append('<div class="card" id="specialist-pet-'+E(qid)+'"><h4>DCMの個店を照合した専門事業者の利用条件</h4><p>ホームセンター本体と専門窓口を区別します。料金・予約枠・現在の受付条件は公式窓口に確認してください。</p>')
            for i,v in pst['pets'].items():
                out.append('<p><strong>'+E(stores[i]['official_name'])+'：'+E(v['provider'])+'</strong>（'+E(v['phone'])+'）'+E(v['groom'] if qid=='pet-groom' else v['hotel'])+' '+E(v['scope'])+official_links(v['source_ids'])+'</p>')
                if qid=='pet-short' and v.get('short'):
                    out.append(table(['対象','1時間・税込','1日上限・税込'],[(x['animal'],f"{x['hour_yen']:,}円",f"{x['day_cap_yen']:,}円") for x in v['short']]))
            if qid=='pet-short' and pst.get('petland_routes'):
                out.append('<p>ペットランドは全店に1晩以上・数時間の2経路を公式掲載。個店の対象動物、利用料金、空き、具体の受託主体を確認してください。</p>')
                for i,x in pst['petland_routes'].items():out.append('<p>'+E(stores[i]['official_name'])+'：'+E(x['phone'])+' '+E(x['scope'])+official_links(x['source_ids'])+'</p>')
            if qid=='pet-short':out.append('<p>上記のペットホテル提供者の短時間預かりは独立した経路です。DCM個店の通常一時預かりとして固定比較表の掲載行は追加していません。</p>')
            out.append('</div>')
        if qid in ('tire-general','tire-carry15') and pst.get('tire_comparison'):
            out.append('<div class="card" id="tire-cost-break-even-'+E(qid)+'"><h4>新品純正15インチ4本：店頭購入・ネット購入持込の工賃差</h4><p>国産乗用車・TPMSなしの適合する新品純正サイズについて、同じ組替・バランス調整、廃タイヤ処分、バルブ交換の税込掲載額を比較。タイヤ本体と配送費、現車の追加費用は別。店頭タイヤ4本の見積とネット配送込み4本の見積の差が下表の工賃差を超えた場合のみ、追加費用が同額ならネット購入持込の合計が安くなります。</p>')
            out.append(table(['店舗','店頭購入区分','店頭工賃4本','持込工賃4本','必要なネット購入価格差','17インチ持込掲載額（適用未確定）'],[(stores[i]['official_name'],v['in_store_category'],f"{v['in_store']['four_yen']:,}円",f"{v['bring_15']['four_yen']:,}円",f"{v['break_even_yen']:,}円超",f"{v['published_17_bring_unconfirmed']['four_yen']:,}円・要確認") for i,v in pst['tire_comparison'].items()]))
            out.append('<p>例：豊田店は8,360円対12,320円。ネット配送込みのセット見積が店頭より3,500円安くても工賃差3,960円のため総額で460円高い。4,500円安ければ540円安い（追加費用が同じ場合）。3,960円差なら同額。17インチの料金欄があっても持込共通条件は新品純正16インチまで、17インチの適用は個店確認。中古・輸入車・TPMS装着車、異なる作業範囲・車種にはこの比較を転用しません。南生駒は提供者・料金が未確認のため表に含めません。'+official_links([x['source_id'] for x in pst['tire_comparison'].values()])+'</p></div>')
        tire_delivery=payload.get('tire_delivery_routes',{})
        if qid in ('tire-general','tire-carry15') and tire_delivery.get('stores'):
            out.append('<div class="card" id="tire-delivery-route-'+E(qid)+'"><h4>ネット購入タイヤを店舗へ直送する別予約経路（4店舗）</h4><p>'+E(tire_delivery['scope'])+'</p>')
            def y(n): return f"{n:,}円"
            out.append(table(['店舗','楽天Carの受付時間','タイヤのみ交換4本','バルブ・廃タイヤ各4本の下限','合算参考額','直接持込掲載額','差額（掲載下限比較）'],[(stores[i]['official_name'],v['platform_hours'],y(v['ticket_four_yen']),y(4*(v['valve_each_from_yen']+v['disposal_each_from_yen'])),y(v['minimum_example_four_yen']),y(v['direct_bring_four_yen']),y(v['minimum_example_difference_yen'])) for i,v in tire_delivery['stores'].items()]))
            for i,v in tire_delivery['stores'].items():
                out.append('<p>'+E(stores[i]['official_name'])+'：'+E(f"楽天Car個店掲載は扁平率{v['aspect_ratio_max']}まで、12〜16/17インチ。一般料金表の18インチ以上は個店適用未確認。")+official_links([v['source_id'],v['jca_source_id']])+'</p>')
            out.append('<p>楽天市場対象タイヤと交換チケットを同時購入し、来店日時の通知を受けて車で来店する経路です。通常の持込とは異なりタイヤは店舗へ直送されます。直接持込の工賃と比較すると掲載下限で2,160円高く、配送差額・価格差・追加料金が実際の支払総額を左右します。ホイール付セット脱着のみ4本6,600円は組替・バランス調整を含むタイヤのみの比較とは別。'+official_links([next(iter(tire_delivery['stores'].values()))['guide_source_id']])+'</p><p>'+E(tire_delivery['generic_bring_scope'])+official_links([tire_delivery['generic_bring_source_id']])+'</p></div>')
        pcs=payload.get('pet_registry_care_routes',{})
        if qid in ('pet-overnight','pet-short') and pcs.get('national'):
            n=pcs['national']
            out.append('<div class="card" id="pet-public-care-standards-'+E(qid)+'"><h4>宿泊・短時間預かり：公的飼養管理基準と個店の実設備を区別</h4><p>犬猫の飼養施設では、国の基準が温湿度計の備付け・適切な環境管理を求めます。犬だけの場合は飼養保管従事職員1人当たり20頭、猫だけの場合30頭が上限。犬猫両方は別表、販売員は単純加算せず常勤換算・業種ごと算定。これらは法令上の管理基準であり、店舗の実スタッフ数・ケージ数・宿泊可能数ではありません。</p><p>'+E(n['scope'])+official_links(n['source_ids'])+'</p></div>')
            out.append('<div class="card" id="pet-registered-counts-'+E(qid)+'"><h4>個店の自治体保管登録に記載された動物の種類・数</h4><p>店舗公式の登録番号と自治体の保管業行を照合。登録上主として取り扱う動物の数量は、今日の空き枠・ホテル専用定員・短時間専用定員や、全種類の受付可否ではありません。</p>')
            for i,registry_rows in pcs['registry'].items():
                for x in registry_rows:out.append('<p>'+E(stores[i]['official_name'])+'：'+E(x['register_date'])+'の登録 '+E(x['register_number'])+'、'+E(x['counts'])+official_links([x['source_id']])+'</p>')
            out.append('</div>')
        if qid in ('pet-groom','pet-overnight') and pcs.get('specialist_additions'):
            out.append('<div class="card" id="pet-dated-specialist-'+E(qid)+'"><h4>個店の別資料：日付・登録名義・サービス条件の区別</h4>')
            for i,x in pcs['specialist_additions'].items():
                out.append('<p><strong>'+E(x['title'])+'</strong>。'+E(x['details'])+official_links(x['source_ids'])+'</p>')
            out.append('</div>')
        separate=payload.get('separate_service_routes',{})
        if qid=='bike-today' and separate.get('aftercare'):
            k=separate['aftercare'];d=separate['dcm_aftercare']
            out.append('<div class="card" id="bike-purchase-aftercare"><h4>新車購入時に加入するアフターケア（今日の一般修理とは別）</h4>')
            out.append('<p><strong>コーナン：</strong>通常版1年'+E(f"{k['normal_1y_yen']:,}円")+'・3年'+E(f"{k['normal_3y_yen']:,}円")+'（税込）。ライト版は出張修理なし。搬送と出張修理を合計年'+E(k['annual_combined_call_limit'])+'回まで、無料搬送'+E(k['free_transport_km'])+'kmまで。'+E(k['details'])+'</p>')
            out.append('<p>新車受取と修理案内が照合済みの62店のうち、店舗所在地が出張修理地域一覧に一致するのは'+E(k['matched_store_municipality_rows'])+'店（重複を除く'+E(k['unique_matched_municipalities'])+'市区町村）。防府市は一覧で確認できず、非対応とは断定しません。実際の出張先が対象か確認してください。'+''.join(' <a href="'+E(ds[sid]['url'])+'">公式案内</a>' for sid in k['source_ids'])+'</p>')
            out.append('<details><summary>対象地域を照合した店舗と確認できない所在地</summary>'+table(['店舗','所在地','公式地域一覧との差'],[(stores[i]['official_name'],v['prefecture']+' '+v['municipality'],'市区町村掲載一致（出張先未確認）' if v['status']=='published_municipality_match' else '掲載名未確認（非対応とは限らない）') for i,v in sorted(k['stores'].items())])+'</details>')
            out.append('<p><strong>DCM：</strong>新車購入当日のみ加入。サイクルメンテナンスパックの点検調整・工賃割引は1年。セットは工賃50%引、安心サイクリング単体20%引、安心防犯単体30%引。'+E(d['exclusions'])+'。専門自転車売場を照合した'+E(len(d['store_ids']))+'店の限定案内。'+''.join(' <a href="'+E(ds[sid]['url'])+'">公式条件</a>' for sid in d['source_ids'])+'</p></div>')
        if qid=='photo-print' and separate.get('photo_online_alternative'):
            v=separate['photo_online_alternative'];pr=v['size_price_example']
            out.append('<div class="card" id="photo-online-alternative"><h4>別の手段：オンライン写真プリントを注文して店舗で受け取る</h4><p>提供事業者：'+E(v['provider'])+'。会員登録とログインが必要。'+E(v['payment'])+' '+E(v['image_conditions'])+'</p>')
            out.append('<p>'+E(v['holiday_notice'])+' '+E(v['standard_notice'])+'。同じサイズ（L・カード・DSC・ましかく）1回の注文で1～29枚は掲載税込単価36円、30枚以上は20円。単価×枚数の参考：29枚'+E(f"{pr['example_29_yen']:,}円")+'、30枚'+E(f"{pr['example_30_yen']:,}円")+'。料金の実際の計算は注文画面で確認。</p>')
            out.append('<p>選定2店の通常写真プリントの料金・納期・機種の根拠には採用しません。'+''.join(' <a href="'+E(ds[sid]['url'])+'">公式別経路の根拠</a>' for sid in v['source_ids'])+'</p></div>')
        reform=payload.get('reform_product_routes',{})
        if qid=='remodel-home' and reform.get('dcm_product_forms'):
            out.append('<div class="card" id="reform-exact-product-routes"><h4>DCM：対象製品のWeb仮受付から店頭本受付へ</h4><p>公開製品ごとのフォームに掲載された店舗名・地域の選択肢を照合。発行受付番号を選択店で提示する手続であり、契約成立・当日施工・出張先の適合は未確認。42店舗の対象経路（DIY placeは対象選択肢に未確認）。</p>')
            f=reform['dcm_product_forms'];out.append(table(['工種・対象例','個店選択確認','追加費用例（フォーム上）','根拠・条件'],[(k+' '+v['product_model'],str(len(v['matched_store_ids']))+'店','／'.join(x['label']+' '+f"{x['option_yen']:,}円" for z in v['conditional_priced_options'] for x in z['values']) or '別途確認',v['eligibility_gate']) for k,v in f.items()]))
            out.append('<p>フォーム上の加算額は製品仕様と入力条件に対応する場合のみ適用候補。別用途・機種に転用せず、実際の支払総額・税扱い・適用を保証しません。'+''.join(' <a href="'+E(ds[v['source_id']]['url'])+'">'+E(k)+'の公式製品情報</a>' for k,v in f.items())+'</p>')
            out.append('<details><summary>選定店舗ごとの照合済み工種</summary>'+table(['店舗','選択肢を確認した工種'],[(stores[i]['official_name'],'、'.join(v)) for i,v in sorted(reform['dcm_store_routes'].items())])+'</details></div>')
            out.append('<div class="card" id="reform-kohnan-work-examples"><h4>コーナン：工事時間と費用の具体的な公開商品例</h4><p>工事時間は現場での作業時間目安。受付から工事日までの日数や即日工事を意味しません。表示価格には有効期限があるものがあり、後日利用できるとは限りません。</p>')
            out.append(table(['工種・製品例','掲載税込価格・期限','標準費用の範囲','工事時間目安','単純合計参考額'],[(k+' '+v['product'],f"{v['listed_taxin_yen']:,}円／{v['valid_through']}まで",v['price_scope'],v['work_duration'],f"{v['simple_sum_reference_yen']:,}円（追加工事別）") for k,v in reform['kohnan_product_examples'].items()]))
            out.append('<p>'+''.join(' <a href="'+E(ds[v['source_id']]['url'])+'">'+E(k)+'の公式商品条件</a>' for k,v in reform['kohnan_product_examples'].items())+'</p>')
            out.append('<p>工種別市区町村表8種に21店の所在地（20市区町村）を目視照合。工事する住所の町村・現地条件は別確認であり、個店の取扱や申込成立を保証しません。'+''.join(' <a href="'+E(ds[sid]['url'])+'">'+E(k)+'の施工対応地域表</a>' for k,sid in reform['kohnan_area_sources'].items())+'</p>')
            out.append('<details><summary>所在地・工種照合済みの店舗</summary>'+table(['店舗','所在地','公式表で確認した工種'],[(stores[i]['official_name'],v['prefecture']+' '+v['municipality'],'、'.join(v['visual_menu_matches'])) for i,v in sorted(reform['kohnan_area_store_matches'].items())])+'</details></div>')
            out.append('<div class="card" id="reform-hometech"><h4>部分設備交換と大規模リフォームを同じ店舗で比較できる2店</h4><p>DCM新船橋店・唐木田店にはホームテックのリフォームプライスが併設。設備交換のDCM窓口、間取り変更等の専門窓口を区別しながら、両方に相談可能との公式発表。間取り図や写真は専門窓口で詳しい提案を受けたい場合の参考資料（必須ではない）。</p>')
            for i,v in reform['dcm_specialist_showrooms'].items():
                out.append('<p><a href="facility-store-specific-conditions.html#'+E(detail_anchor(i,'remodeling'))+'">'+E(stores[i]['official_name'])+'</a>：'+E(v['phone'])+'、'+E(v['hours'])+'（専門窓口、本体営業時間と別） <a href="'+E(ds[v['source_id']]['url'])+'">専門店公式</a> <a href="'+E(ds[v['release_source_id']]['url'])+'">DCM公式発表</a></p>')
            out.append('</div>')
        if info['price_comparison']:
            pc=info['price_comparison']
            out.append('<p id="'+E(qid)+'-price"><strong>独自の料金試算：</strong>'+E(pc['comparison_label'])+'は'+E(f"{pc['difference_yen']:,}円")+'。'+E(pc['caveat'])+'</p>')
        if info.get('dated_price_benefit'):
            d=info['dated_price_benefit'];spec=d['spec'];w=d['observed_period'];after=d['after_expiry']
            out.append('<div class="card" id="'+E(qid)+'-pay-benefit"><h4>日付・会員条件で異なる参考料金（標準料金とは別）</h4>')
            out.append('<p><strong>'+E(spec['checked_jst'])+'確認・'+E(spec['valid_through_jst'])+'までのPay会員特典：</strong>'+E(f"{w['eligible_reference_yen']:,}円（税込、本体＋ヘッド）")+ '。'+E(f"基本料金{w['base_yen']:,}円から{w['discount_yen']:,}円を割引し、延長料金{w['extension_yen']:,}円は割引しない。")+'</p>')
            if 'comparison_to_other_standard_yen' in d:
                v=d['comparison_to_other_standard_yen']
                out.append('<p>'+E(f"同じ2泊3日・先端工具別のDCM公式標準例に対し、対象条件を満たすコーナン特典例は{v:,}円低い（対象条件・期間内のみ、機種は同一とは限らない）。")+'</p>')
            out.append('<p><strong>'+E(after['expired_from_jst'])+'以降：</strong>旧Pay特典は終了。'+E(f"割引なし公開標準例{after['standard_yen']:,}円（税込、確認日{spec['checked_jst']}）。")+ '料金改定・別クーポンは別確認。</p>')
            out.append('<p>'+E(spec['eligibility'])+E(spec['caveat'])+' <a href="'+E(src[spec['source_id']]['url'])+'">公式料金表・終了告知</a>。</p></div>')
        for m in q['methods']:
            matches=[(row,r) for row in rows for r in row['routes'] if r['method_id']==m['id'] and (r['status'] in (POS|{'condition_excluded','brand_policy_only'}) or r.get('availability_notice'))]
            c=info['route_counts'][m['id']]
            title=('別手段（条件変更）' if m['kind']=='alternative' else '希望条件の手段')+'：'+m['title']
            out.append('<div class="card"><h4 id="'+E(qid+'-'+m['id'])+'">'+E(title)+'</h4>')
            out.append('<p>'+E(m['reason'])+'。'+E(' / '.join(f'{STATUS[k]} {c.get(k,0)}店' for k in STATUS if c.get(k,0)))+'。</p>')
            if m['price_example']:
                p=m['price_example'];out.append('<p><strong>料金の参考計算：</strong>'+E(f"{p['yen']:,}円（{p['unit']}。{p['formula']}。{p['scope']}）")+'。追加費用・最終支払額の保証なし。</p>')
            for rule_id in m['rule_ids']:
                r=rules[rule_id]
                out.append('<p class="muted">'+E(r['summary'])+'（'+E(SCOPE_LABEL.get(r['scope'],r['scope']))+'） '+', '.join('<a href="'+E(src[i]['url'])+'">'+E(src[i]['title'])+'</a>' for i in r['evidence_ids'])+'</p>')
            if matches:
                out.append('<details><summary>'+str(len(matches))+'店の根拠・比較候補</summary><ul>')
                for row,r in sorted(matches,key=lambda item:(stores[item[0]['store_id']]['prefecture_code'] or '',stores[item[0]['store_id']]['official_name'])):
                    s=stores[row['store_id']]
                    out.append('<li><a href="'+E(s['source_url'])+'">'+E(s['official_name'])+'</a>（'+E(s['prefecture']+' '+s['municipality'])+'）：'+E(STATUS[r['status']])+('（公式終了：'+E('、'.join(v['service_id']+' '+v['effective_date'] for v in r.get('explicit_store_exclusion',[])))+'）' if r.get('explicit_store_exclusion') else '')+'。'+(E(r.get('availability_notice',''))+'。' if r.get('availability_notice') else '')+''.join('<a href="'+E(ds[sid]['url'])+'">個店公式根拠（'+E(ds[sid]['checked_jst'])+'）</a> ' for sid in r.get('specific_source_ids',[]))+'<a href="facility-purpose-store-matrix.html#'+E(row['store_id'])+'">店舗の目的別比較</a>'+detail_links(row['store_id'],r.get('store_condition_service_ids',[]))+('。<a href="#pickup-wood-cut">木材カット連携：同一商品の店頭在庫が必要</a>（<a href="facility-store-specific-conditions.html#'+E(detail_anchor(row['store_id'],'wood_cut'))+'">個店木材カット</a>）' if r.get('pickup_to_wood_cut') else '')+'。</li>')
                out.append('</ul></details>')
            else:out.append('<p>この調査範囲では該当根拠を持つ候補なし。全国で不可という意味ではありません。</p>')
            out.append('</div>')
        reg=defaultdict(dict)
        for r in info['regional_counts']:reg[r['prefecture_code']][r['chain']]=r['counts']
        names={s['prefecture_code']:s['prefecture'] for s in stores.values()}
        def regional(c,ch):
            if ch not in c:return '対象なし'
            v=c[ch]
            return f"条件根拠 {v.get('documented_fit',0)+v.get('conditional_candidate',0)} / 掲載のみ {v.get('listing_only',0)} / 不一致 {v.get('condition_excluded',0)} / 不足 {v.get('unknown',0)+v.get('partial_listing',0)+v.get('brand_policy_only',0)} / 対象 {sum(v.values())}"
        out.append('<details><summary>都道府県別・企業横断比較</summary>'+table(['都道府県','DCM','コーナン'],[(names.get(code,code),regional(c,'dcm'),regional(c,'kohnan')) for code,c in sorted(reg.items())])+'</details></section>')
    index=close(out)
    out=page('157店舗の目的別条件・代替候補')
    out.append('<p>店舗ごとの掲載から目的別に判定し、同都道府県の他店候補を照合。未掲載は非対応ではありません。候補は最寄り順でも、利用成立の保証でもありません。別手段は希望条件変更を伴います。<a href="facility-purpose-analysis.html">目的別の比較・根拠</a></p>')
    for i,s in sorted(stores.items(),key=lambda p:(p[1]['prefecture_code'] or '',p[1]['official_name'])):
        rows=bystore[i];out.append('<section id="'+E(i)+'"><h2>'+E(s['official_name'])+'（'+E(s['prefecture']+' '+s['municipality'])+'）</h2><p><a href="'+E(s['source_url'])+'">公式店舗情報</a>（確認日 '+E(s['source_checked_at'])+'） ／ <a href="facility-store-specific-conditions.html#'+E(i)+'">個店別の料金・利用条件</a></p><ul>')
        for row in rows:
            q=payload['scenarios'][row['scenario_id']]['definition']
            hit=[r for r in row['routes'] if r['status'] in POS|{'condition_excluded','brand_policy_only'}]
            if row['status']=='unknown' and row['alternative_status']=='unknown' and not row['same_prefecture_candidates'] and not any(r.get('availability_notice') for r in row['routes']):continue
            if row['status']=='partial_listing' and not hit and not row['same_prefecture_candidates']:continue
            out.append('<li><a href="facility-purpose-analysis.html#'+E(q['id'])+'">'+E(q['title'])+'</a>：'+E(STATUS[row['status']]))
            if row['sole_positive_in_selected_prefecture']:out.append('。選定した同都道府県の店舗記録内ではこの目的の条件根拠付き候補がこの店舗のみ（地域全店や実利用の唯一性ではない）')
            if row['alternative_status'] in QUALIFIED:out.append('。条件変更の別手段：'+E(STATUS[row['alternative_status']]))
            notices={r['availability_notice']:r['availability_notice_source_id'] for r in row['routes'] if r.get('availability_notice')}
            for msg,sid in notices.items():out.append('。'+E(msg)+' <a href="'+E(ds[sid]['url'])+'">公式終了告知</a>')
            options=next((r['closure_support_options'] for r in row['routes'] if r.get('closure_support_options')),None)
            if options:
                out.append('。通常受取の別注文候補（移管・在庫保証なし）：'+ '／'.join('<a href="'+E(ds[x['source_ids'][0]]['url'])+'">'+E(x['official_name'])+'</a>' for x in options['new_order_candidates']))
            if row['status'] not in ('documented_fit','conditional_candidate') and row['same_prefecture_candidates']:
                out.append('。同都道府県の条件根拠付き比較候補：'+', '.join('<a href="#'+E(c['store_id'])+'">'+E(stores[c['store_id']]['official_name'])+'</a>（'+E(STATUS[c['status']])+'）' for c in row['same_prefecture_candidates']))
            if row['same_prefecture_research_leads']:
                out.append('。掲載のみ・条件未確認の調査先（代替候補ではない）：'+', '.join('<a href="#'+E(c['store_id'])+'">'+E(stores[c['store_id']]['official_name'])+'</a>' for c in row['same_prefecture_research_leads']))
            out.append(detail_links(i,row['primary_detail_service_ids']))
            if any(r.get('pickup_to_wood_cut') for r in row['routes']):
                out.append('。<a href="facility-purpose-analysis.html#pickup-wood-cut">木材カット連携：通常カウンター受取かつ同一商品の店頭在庫が必要</a>')
            if row['alternative_detail_service_ids']:out.append('。別手段の'+detail_links(i,row['alternative_detail_service_ids']).lstrip('。'))
            out.append('。</li>')
        out.append('</ul>')
        profile=payload['store_profiles'][i]
        out.append('<p>選定した同チェーン内で同じ掲載サービス構成：'+str(profile['selected_chain_service_composition_count'])+'店（自店含む）。個店スコープの条件欄 '+str(profile['individual_scope_field_cells'])+'、未確認 '+str(profile['unknown_fields'])+'（掲載対象'+str(profile['field_cells'])+'欄、対象外'+str(profile.get('omitted_field_count',0))+'欄）。共通制度・掲載内容は実際の受付とは異なります。</p>')
        relevant=[(q,x) for q,v in payload['condition_questions'].items() for x in v['results'] if x['store_id']==i and x['status']!='unknown']
        if relevant:
            out.append('<h3>個店の具体条件判定</h3><ul>')
            for q,x in relevant:out.append('<li><a href="facility-purpose-analysis.html#'+E(q)+'">'+E(payload['condition_questions'][q]['title'])+'</a>：'+E(QUESTION_STATUS[x['status']])+'。'+E('／'.join(e['reason'] for e in x['evidence']))+'</li>')
            out.append('</ul>')
        out.append('</section>')
    matrixhtml=close(out)
    matrixrows=[]
    for r in payload['results']:
        matrixrows.append(dict(data_version=payload['data_version'],scenario_id=r['scenario_id'],store_id=r['store_id'],official_name=stores[r['store_id']]['official_name'],
            chain=r['chain'],prefecture_code=r['prefecture_code'],status=r['status'],alternative_status=r['alternative_status'],
            matching_route_ids=';'.join(m['method_id'] for m in r['routes'] if m['status'] in QUALIFIED and m['kind']=='primary'),alternative_route_ids=';'.join(m['method_id'] for m in r['routes'] if m['status'] in QUALIFIED and m['kind']=='alternative'),sole_candidate_in_selected_prefecture=r['sole_positive_in_selected_prefecture'],
            exclusion_route_ids=';'.join(m['method_id'] for m in r['routes'] if m['status']=='condition_excluded'),
            same_prefecture_candidates=';'.join(c['store_id'] for c in r['same_prefecture_candidates']),same_prefecture_research_leads=';'.join(c['store_id'] for c in r['same_prefecture_research_leads']),primary_detail_service_ids=';'.join(r['primary_detail_service_ids']),alternative_detail_service_ids=';'.join(r['alternative_detail_service_ids']),source_url=stores[r['store_id']]['source_url'],pickup_to_wood_cut=('ordinary_counter; identical_local_stock_required; current_stock_unknown' if any(m.get('pickup_to_wood_cut') for m in r['routes']) else ''),availability_notice=' | '.join(sorted({m['availability_notice'] for m in r['routes'] if m.get('availability_notice')}))))
    conditions=[]
    for row in payload['condition_matrix']:
        conditions.append(dict(data_version=payload['data_version'],store_id=row['store_id'],chain=row['chain'],service_id=row['service_id'],
            capability_evidence=row['capability_evidence'],scope_rule_ids=';'.join(row['rule_ids']),detail_source_ids=';'.join(row['detail_source_ids']),
            unknown_fields=';'.join(row['unknown_fields']),omitted_field_count=row.get('omitted_field_count',0),source_url=row['source_url'],
            **{k:' | '.join(x['scope']+': '+x['value'] for x in v) for k,v in row['fields'].items()}))
    return {'facility-purpose-analysis.html':index,'facility-purpose-store-matrix.html':matrixhtml,'facility-store-specific-conditions.html':render_store_detail(payload),
        'data/purpose-analysis.json':json.dumps(compact_purpose_payload(payload),ensure_ascii=False,separators=(',',':'))+'\n',
        'data/purpose-store-matrix.csv':csvout(matrixrows,['data_version','scenario_id','store_id','official_name','chain','prefecture_code','status','alternative_status','matching_route_ids','alternative_route_ids','sole_candidate_in_selected_prefecture','exclusion_route_ids','same_prefecture_candidates','same_prefecture_research_leads','primary_detail_service_ids','alternative_detail_service_ids','source_url','pickup_to_wood_cut','availability_notice']),
        'data/purpose-condition-matrix.csv':csvout(conditions,['data_version','store_id','chain','service_id','capability_evidence','scope_rule_ids','detail_source_ids','unknown_fields','omitted_field_count','source_url']+FIELDS)}
def render_store_detail(payload):
    d=read(DETAIL);src={s['id']:s for s in d['sources']};store=payload['stores']
    by=defaultdict(list);prices=[]
    for r in d['records']:
        by[r['store_id']].append(r)
        for p in r['price_examples']:
            if p['service_id']==r['service_id']:prices.append((r['store_id'],{**p,'detail_status':r['status']}))
    labels={'pet_hotel':'ペットホテル','pet_grooming':'ペットトリミング','pet_temporary_care':'ペット一時預かり',
        'pet_self_wash':'ペットセルフウォッシュ','bike_repair':'自転車修理','truck_rental':'トラック貸出',
        'self_workshop':'工作スペース','hemming':'すそ上げ','watch_battery':'時計電池交換',
        'shoe_repair':'靴修理','nameplate_making':'表札作成','key_making':'合鍵作成','plant_repotting':'植え替え','bike_share':'シェアサイクル','product_delivery':'商品配送','diy_class':'DIY教室','staff_wood_processing_workshop':'スタッフ木材加工','auto_in_car_pit':'車のタイヤ交換（カーピット）','welfare_support_department':'福祉用具レンタル・相談','store_pickup_order':'ネット注文店舗受取'}
    FL=dict(carry_in='持込',eligible_user='利用対象・資格',fee='料金例',prohibited='制限・禁止・取消',
        reservation='予約',same_day='当日受付',worker='作業者',purchase_condition='購入条件',
        equipment='設備',service_hours='営業時間・受付',combination='併用',fee_scope='料金適用範囲',
        procedure='手順',bring_items='持参物',quantities='数量・時間',delivery='受取・配送',provider='提供主体')
    scopes={'dated_local_service_directory_reference':'地域の公的・社協資料の掲載時点・現行個店未確認','store_co_listing_not_combination_confirmed':'個店での別サービス併記・同時利用未確認','third_party_store_reference_not_official':'外部店舗紹介の参考情報・現行公式未確認','national_policy_not_store_confirmed':'国・自治体の制度・公的利用条件（個店の受付・規約は未確認）','dated_store_official_reference':'日付付き個店公式の過去案内（現行条件未確認）','purpose_limited_chain_policy':'利用目的限定の共通制度・通常サービスとは別','chain_policy_for_listed_service':'チェーン共通案内・個店適用確認要','chain_staff_role_example_for_listed_service':'採用業務例・個店の受付確約なし','store_specific_provider':'個店提供者の公開案内','store_specific_provider_pdf':'個店価格表の注意事項',
        'direct_store_listing_condition':'公式店舗の掲載条件','store_registered_business_name_not_service_operator':'登録事業所名・サービス担当主体未確認',
        'provider_policy_for_verified_store':'照合済み提供者の共通案内','provider_page_not_current_directory':'公式予約一覧未掲載の公開ページ',
        'provider_price_pdf_not_current_directory':'予約一覧未掲載の公開料金表','store_specific_provider_reviewed':'個店公式受付条件・精査済み','store_specific_provider_pdf_service_reviewed':'個店PDFの該当サービス区分・精査済み','store_specific_official_directory':'個店公式案内・店舗IDと住所照合'}
    out=page('全157店舗の個店別料金・利用条件')
    out.append('<p>調査対象157店すべてについて公式店舗ページを照合。2026年12月26日確認。店舗営業時間は個別サービス受付時間とは異なります。価格は公式の公開価格例であり、予約成立・実際の支払総額を保証しません。<a href="facility-purpose-analysis.html">目的別判定</a> / <a href="data/store-detail-additions-20261226.json">個店根拠JSON</a></p>')
    out.append('<h2>店舗別の公開料金例：ペットホテル・トリミング・一時預かり</h2><p>犬種、体重、部屋、泊・日・時間の単位、繁忙期条件は店により異なります。1日料金を1泊料金に換算しません。安さの順位をつけず個店の価格表を確認できるようにしています。</p>')
    for svc in ('pet_hotel','pet_grooming','pet_temporary_care'):
        out.append('<details><summary>'+E(labels[svc])+'の料金例</summary><div style="overflow-x:auto"><table><thead><tr><th>店舗・地域</th><th>対象・単位</th><th>料金例</th><th>根拠・条件</th></tr></thead><tbody>')
        for i,p in sorted([x for x in prices if x[1]['service_id']==svc],key=lambda t:(store[t[0]]['prefecture_code'],store[t[0]]['official_name'],t[1]['label'],t[1]['unit'])):
            v=store[i];e=src[p['source_id']]
            amount=f"{p['yen']:,}円"+('〜' if p['lower_bound'] else '')+'（'+p['tax']+'）'
            out.append('<tr><td><a href="#'+E(i)+'">'+E(v['official_name'])+'</a> '+E(v['prefecture'])+'</td><td>'+E(p['label']+' '+p['unit'])+'</td><td>'+E(amount)+'</td><td><a href="'+E(e['url'])+'">公開料金表</a>'+(' p.'+E(p['page']) if p.get('page') else '')+' '+E(p['condition'])+(' 現行予約一覧未掲載。料金表の現行適用は未確認。' if p['detail_status']=='provider_price_source_not_current_booking_list' else '')+'</td></tr>')
        out.append('</tbody></table></div></details>')
    out.append('<h2>店舗ごとの根拠</h2>')
    for c in sorted(d['contexts'],key=lambda c:(store[c['store_id']]['prefecture_code'],c['official_name'])):
        i=c['store_id'];s=store[i];e=src[c['source_id']]
        out.append('<section id="'+E(i)+'"><h3>'+E(c['official_name'])+'（'+E(s['prefecture']+' '+s['municipality'])+'）</h3><p><a href="'+E(e['url'])+'">公式店舗ページ</a>／<a href="facility-purpose-store-matrix.html#'+E(i)+'">目的別比較</a></p>')
        out.append('<p>所在地：'+E(s['address'])+'</p>')
        for h in c['opening_hours']:
            value=h['value'].split(' / ■ 年末年始',1)
            out.append('<p>取得時の店舗営業時間（サービス受付とは別）：'+E(value[0])+'。'+E(h.get('scope','取得時の掲載。最新の営業日は公式で確認。'))+'</p>')
            if len(value)>1:out.append('<p>日付指定の年末年始例外（通常営業と別）：'+E(value[1])+'</p>')
        if c.get('holiday'):out.append('<p>掲載休業日：'+E(c['holiday'])+'</p>')
        if c.get('pet_department_hours'):out.append('<p>ペット部門の掲載時間（個別受付とは別）：'+E(c['pet_department_hours']['value'])+'</p>')
        if i=='kohnan:327':out.append('<p>公式店舗ページにはトリミング掲載なし。検索で見つかった公開予約ページは公式予約一覧に掲載されていないため、トリミング提供の現行確認として採用していません。ホテル・一時預かりの料金は公開参考表のみ。</p>')
        profile=payload['store_profiles'][i]
        out.append('<p>選定内の掲載サービス '+str(profile['listed_service_count'])+'件／同都道府県比較対象 '+str(profile['same_prefecture_comparison_count'])+'店。個店スコープ根拠欄 '+str(profile['individual_scope_field_cells'])+'／未確認 '+str(profile['unknown_fields'])+'（掲載対象'+str(profile['field_cells'])+'欄、対象外'+str(profile.get('omitted_field_count',0))+'欄）。</p>')
        if profile['selected_prefecture_only_service_ids']:
            out.append('<p>この比較対象内で当店だけに掲載確認：'+E('、'.join(labels.get(k,k) for k in profile['selected_prefecture_only_service_ids']))+'。地域全店舗で唯一・実利用可とは意味しません。</p>')
        if not by[i]:
            out.append('<p>追加の個店サービス条件の明示根拠を確認できませんでした。店舗営業時間は上記記録。未確認を利用不可とは扱いません。</p>')
            if 'CAMP DEPOT' in c['official_name']:
                rule=next(r for r in payload['rules'] if r['id']=='k_camp_manufacturer')
                sources={x['id']:x for x in payload['sources']}
                out.append('<p>ブランド共通案内にあるメーカー直送店舗受取対象商品は、指定店で準備完了連絡後の受取候補に限ります。通常の店舗受取、個店の対象品、持込加工・その他受付は未確認。'+', '.join('<a href="'+E(sources[k]['url'])+'">ブランド制度の根拠</a>' for k in rule['evidence_ids'])+'。</p>')
        else:
            grouped=defaultdict(list)
            for r in by[i]:grouped[r['service_id']].extend(r['fields'])
            for k,fs in sorted(grouped.items()):
                out.append('<details id="'+E(detail_anchor(i,k))+'"><summary>'+E(labels.get(k,k))+'：'+str(len(fs))+'件の掲載根拠</summary><ul>')
                for f in fs:
                    source=src[f['source_id']]
                    out.append('<li>'+E(FL[f['field']])+'：'+E(f['value'])+'（'+E(scopes.get(f['scope'],f['scope']))+'） <a href="'+E(source['url']+('#page='+str(f['source_page']) if f.get('source_page') and '#' not in source['url'] else ''))+'">'+('外部参考情報' if f['scope']=='third_party_store_reference_not_official' else '地域資料（掲載時点）' if f['scope']=='dated_local_service_directory_reference' else '参照根拠')+'</a>（確認日 '+E(source['checked_jst'])+'）'+(' p.'+E(f['source_page']) if f.get('source_page') else '（原文行 '+E(f['source_line'])+'）' if f.get('source_line') else '')+'</li>')
                out.append('</ul></details>')
        out.append('</section>')
    return close(out)
def main():
    data=build();outputs=render(data)
    for name,content in outputs.items():
        path=ROOT/name
        if name==PURPOSE_JSON:
            if '--check' in sys.argv:
                try:verify_purpose(content.encode(),ROOT)
                except (OSError,ValueError,EOFError) as e:raise SystemExit('Stale generated artifact: '+PURPOSE_GZIP+' ('+str(e)+')') from e
            else:save_purpose(content.encode(),ROOT)
        elif '--check' in sys.argv:
            if not path.is_file() or path.read_bytes()!=content.encode():raise SystemExit('Stale generated artifact: '+name)
        else:path.write_bytes(content.encode())
    print('version',data['data_version'],'stores',data['store_count'],'purposes',len(data['scenarios']),'rows',len(data['results']))
    print('status totals',dict(Counter(x['status'] for x in data['results'])))
    print('condition rows',len(data['condition_matrix']),'rows with rules',sum(bool(r['rule_ids']) for r in data['condition_matrix']))
    print('known field cells',sum(len(r['fields']) for r in data['condition_matrix']),'unknown cells',sum(len(r['unknown_fields']) for r in data['condition_matrix']))
if __name__=='__main__':main()

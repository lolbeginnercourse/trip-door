"""Public-only source minimization; the historical research remains unchanged.

Only independently re-verified factual scope is substituted. Item-stock API
observations, prices/selection derived from that endpoint, and dependent
store/model associations are withheld from the public view, not relabelled
as unavailable. This reduces exposure; it is not legal permission.
"""
from copy import deepcopy
from contextlib import contextmanager
from urllib.parse import urlsplit
import hashlib,json
from tools import build_purpose_analysis as pa

CORPORATE='https://www.hc-kohnan.com/pet_trimming/'
DISCLAIMER='https://www.hc-kohnan.com/disclaimer/'
MEMBER_ID='editorial20261228:kohnan_corporate_pet_booking'
DATE='2026-12-28'
SERVICE_ID='editorial20261228:kohnan_corporate_services'
SERVICE_SOURCE=dict(id=SERVICE_ID,url='https://www.hc-kohnan.com/service/stores/',title='コーナン商事：店舗サービス（ペット関連）',checked_jst=DATE,retrieval='official_public_web_recheck',source_type='official_public_corporate_information')
SOURCE=dict(id=MEMBER_ID,url=CORPORATE,title='コーナン商事：ペットトリミング・ホテルのオンライン予約案内',
            checked_jst=DATE,retrieval='official_public_web_recheck',source_type='official_public_corporate_information')
PICKUP_WASTE_ID='editorial20261228:kohnan_corporate_waste'
PICKUP_CYCLE_ID='editorial20261228:kohnan_corporate_cycle'
PICKUP_FAQ_ID='editorial20261228:kohnan_corporate_faq'
PICKUP_EXTRA_SOURCES=[
    dict(id=i,url=u,title=t,checked_jst=DATE,retrieval='official_public_web_recheck',source_type='official_public_corporate_information')
    for i,u,t in [
        (PICKUP_WASTE_ID,'https://www.hc-kohnan.com/service/stores/waste_collection/','コーナン商事：購入品に対応する引取り'),
        (PICKUP_CYCLE_ID,'https://www.hc-kohnan.com/service/stores/cycle_supportpack/','コーナン商事：新車購入時の自転車サポート'),
        (PICKUP_FAQ_ID,'https://www.hc-kohnan.com/contact/qanda/','コーナン商事：店頭購入材の加工案内'),
    ]
]
REPLACEMENT_VALUES={
    '公式Pet Plazaのオンライン予約・利用にはコーナンプラス会員登録が必要との案内。電話・店頭の可否や動物の受入条件とは別。':
    'Pet Plazaのオンライン予約はコーナンプラス会員登録が条件。電話予約の案内もあるが、当該窓口の空き・動物の受入条件・店頭予約は個別に確認。',
    '公式Pet Plaza予約窓口はコーナンプラス会員登録が必要。予約枠・成立は未確認。':
    'Pet Plazaのオンライン予約にはコーナンプラス会員登録が必要。予約枠・受付成立は別途確認。',
}
def api_source(source):
    u=urlsplit(source.get('url',''))
    return u.hostname=='www.kohnan-eshop.com' and u.path=='/api/storestock.aspx'

def project_inputs(ev,detail,snap=None):
    ev=deepcopy(ev);detail=deepcopy(detail)
    api_ids={s['id'] for s in detail['sources'] if api_source(s)}
    diy_ids={s['id'] for s in detail['sources'] if urlsplit(s['url']).hostname=='dcm-diyclub.com'}
    replaced=0;removed=0;manual_removed=0;diy_removed=0;narrowed=0;local_rederived=0;pickup_rederived=0;vaccine_deduplicated=0;generic_grooming_held=0
    local={x['store_id']:x for x in (snap or {}).get('stores',[])}
    contexts={x['store_id']:x['source_id'] for x in detail['contexts']}
    sources={x['id']:x for x in detail['sources']}
    # Prefer specific provider documentation over an e-shop chain-wide
    # vaccination generalization, preserving exact exceptions and scope.
    vaccine_specific=set()
    for r in detail['records']:
        if r['service_id']=='pet_grooming':
            if any(f['field']=='bring_items' and 'ワクチン' in f['value'] and
                   f['scope'].startswith(('store_specific_provider','provider_policy_for_verified_store')) and
                   urlsplit(sources[f['source_id']]['url']).hostname not in ('www.kohnan-eshop.com','contents.kohnan-eshop.com') for f in r['fields']):
                vaccine_specific.add(r['store_id'])
    for r in detail['records']:
        new=[]
        for f in r['fields']:
            ident=f['source_id']
            if ident in api_ids:
                removed+=1;continue
            if ident in diy_ids:
                diy_removed+=1;continue
            # Store association came from the withheld product-selection
            # endpoint. The manufacturer manual alone cannot prove that store.
            if r['store_id']=='kohnan:831' and r['service_id']=='farm_engine_repair' and ident in ('fmr:manual_bc','fmr:manual_bk'):
                manual_removed+=1;continue
            if ident=='fastgap:k_pet_flow' and r['service_id'] in ('pet_grooming','pet_hotel') and f['field'] in ('reservation','eligible_user') and f['value'] in REPLACEMENT_VALUES:
                f=dict(f,source_id=MEMBER_ID,value=REPLACEMENT_VALUES[f['value']])
                f.pop('source_line',None);f.pop('source_page',None)
                replaced+=1
            elif ident=='fastgap:k_pet_flow' and r['service_id']=='pet_grooming' and f['field']=='combination' and f['value'].startswith('公式Pet Plazaの標準フローは基本のお手入れ'):
                # Corporate service listing confirms these activities, not
                # the e-shop's detailed course/flow or inclusion in one price.
                f=dict(f,source_id=SERVICE_ID,scope='chain_policy_for_listed_service',
                    value='コーナン商事の一般案内にカット・シャンプー・爪切りの記載あり。同一コースへの含有、リンス・耳の手入れ・追加料金は個店で確認。')
                f.pop('source_line',None);f.pop('source_page',None);narrowed+=1
            elif ident=='licpet:k_pet_flow' and r['service_id']=='pet_temporary_care':
                if f['field']=='fee_scope' and f['value'].startswith('公式ホテル共通案内では短時間'):
                    f=dict(f,source_id=SERVICE_ID,scope='chain_policy_for_listed_service',
                         value='コーナン商事の短時間預かりは有料のサービス区分。個店料金、延長料金、宿泊の料金は別途確認。')
                    f.pop('source_line',None);f.pop('source_page',None);narrowed+=1
                elif f['field']=='procedure' and f['value'].startswith('ペットプラザ公式共通案内は買物中'):
                    # Duration is a factual condition, not a booking procedure.
                    f=dict(f,field='quantities',source_id=SERVICE_ID,scope='chain_policy_for_listed_service',
                         value='一時預かりの一般案内は数時間～半日程度。個店での最短・最長時間や最終受付は別途確認。宿泊とは別のサービス。')
                    f.pop('source_line',None);f.pop('source_page',None);narrowed+=1
                elif f['field']=='combination' and f['value'].startswith('ペットホテルの共通案内は買物中'):
                    sid=r['store_id'];store=local.get(sid,{})
                    src=contexts.get(sid)
                    # Both services actually appear in the independently
                    # researched store listing, not just the chain policy.
                    if src and src in sources and sources[src]['url']==store.get('source_url') and {'pet_hotel','pet_temporary_care'}<=store.get('listings',{}).keys():
                        f=dict(f,source_id=src,scope='store_co_listing_not_combination_confirmed',
                             value='この店舗の公式サービス一覧にはペットホテルとペット一時預かりを別々に掲載。料金・条件の共通適用や同時利用は未確認。')
                        f.pop('source_line',None);f.pop('source_page',None);local_rederived+=1
            # The generic check-in sequence and ordinary dryer use do not
            # establish a particular branch's acceptance conditions, equipment
            # model, availability or distinct service. Retain individual
            # provider steps and equipment, verified booking/fee/conditions,
            # and all historical research. Do not infer negative capability.
            if (r['service_id']=='pet_grooming' and ident=='fastgap:k_pet_flow' and
                    f['field'] in ('procedure','equipment')):
                generic_grooming_held+=1
                continue
            if (r['service_id']=='pet_grooming' and ident=='fastgap:k_pet_flow' and
                    f['field']=='bring_items' and r['store_id'] in vaccine_specific):
                vaccine_deduplicated+=1
                continue
            if r['service_id']=='store_pickup_order':
                replacement=None
                if ident in ('ptd:k_eshop_order','spr:order') and f['field'] in ('carry_in','combination'):
                    replacement=(PICKUP_WASTE_ID,'対象となるオンライン購入品は、原則購入1点につき同等の旧品1点を店舗持参で無料引取り。品目・必要書類・受付店は事前確認。商品受取と同時に引き取れるとは限らない。')
                    if 'ホームストック' in f['value']:
                        replacement=(PICKUP_WASTE_ID,replacement[1]+' ホームストックは自転車引取り対象外。')
                elif ident=='cdel:k_bike_pickup' and f['field']=='provider':
                    replacement=(SERVICE_ID,'コーナン商事の案内ではネット注文した自転車の店舗受取が可能で、配送料は無料。個店の対象商品、組立・点検の方法、引渡し日はそれぞれ確認。')
                elif ident=='cdel:k_bike_pickup' and f['field']=='combination':
                    replacement=(PICKUP_CYCLE_ID,'新車購入当日限定の有料あんしんプランと、有料防犯登録のみの選択肢あり。ネット注文品の受取時に加入・登録できるか、対象地域や金額は店舗へ確認。')
                elif ident=='pwcu:k_order' and f['field']=='combination':
                    replacement=(PICKUP_FAQ_ID,'店頭購入の木材を対象とする有料直線カットの一般案内あり。オンライン注文品の店舗受取と同時に加工できるかは別条件で、受取店舗への事前確認が必要。')
                if replacement:
                    f=dict(f,source_id=replacement[0],value=replacement[1],scope='chain_policy_for_listed_service')
                    f.pop('source_line',None);f.pop('source_page',None)
                    pickup_rederived+=1
            new.append(f)
        r['fields']=new
    detail['records']=[r for r in detail['records'] if r['fields'] or r.get('price_examples')]
    # No derivative product-selection assertions survive in the public view.
    c=detail['camp_pickup_garden_review'];camp_count=len(c['verified_camp_products']);c['verified_camp_products']={}
    c['ayagawa_notice'].pop('tested_sample_source_ids',None)
    c['ayagawa_notice']['notice']='2026年12月24日の公式告知では2027年1月24日閉店、店舗受取は先行終了予定。具体的な停止日は未公表。新規受付は個別確認。閉店後の問い合わせ先は上天神中央通店。'
    s=detail['special_pickup_receipt_review'];bbq_count=len(s['camp_products']);s['camp_products']={}
    s['camp_stores']={k:{a:b for a,b in x.items() if a!='prior_product_source_id'} for k,x in s['camp_stores'].items()}
    s['notice']='商品・店舗ごとの受取選択、在庫・価格・同時引取は公式注文・店舗窓口で個別確認。店舗受取と旧品引取は別手続。'
    fm=detail['farm_model_recycling_review'];farm_count=len(fm['farm_products']);fm['farm_products']={}
    fm['farm_scope']='商品別の購入候補・価格・配送額はこの比較の対象外。農機の修理受付・貸出と、メーカーの一般相談窓口は別。'
    # DIY Club terms explicitly restrict commercial service use. Withhold
    # source-only event and workshop examples. Separately sourced corporate
    # listings, providers and plain navigational links remain distinct.
    detail['pickup_takeback_diy_review']['historic_kiba_source_ids']=[]
    z=detail['dual_format_workshop_review']
    z['workshop_examples']=[r for r in z['workshop_examples'] if r['source_id'] not in diy_ids]
    detail['dcm_faq_wood_workshop_review']['ebisu_source_ids']=[]
    detail['dcm_delivery_repair_pit_review']['ishikawa_source_id']=None
    for sid in diy_ids:detail['photo_reprint_wood_review']['verified'].pop(sid,None)
    detail['sources']=[s for s in detail['sources'] if s['id'] not in api_ids|diy_ids]+[deepcopy(SOURCE),deepcopy(SERVICE_SOURCE)]+deepcopy(PICKUP_EXTRA_SOURCES)
    # This general rule was from the distinct e-shop page. The corporate
    # page substantiates membership, not the vaccine evidence.
    ev['sources'].append(deepcopy(SOURCE))
    for r in ev['rules']:
        if r['id']=='k_petplaza':
            r['evidence_ids']=[MEMBER_ID]
            r['summary']='Pet Plazaのトリミング・ホテルのオンライン予約はコーナンプラス会員登録が条件。個店の受付・対象動物・持参物は個別確認。'
            r['fields']={'eligible_user':'オンライン予約にコーナンプラス会員登録','reservation':'トリミング・ホテルのオンライン予約案内'}
    # Detect unexpected dependency instead of silently dropping sources.
    def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
    all_data=compact(detail)
    leftovers=[i for i in api_ids|diy_ids if i in all_data]
    if leftovers:raise ValueError('Unresolved stock endpoint dependencies: '+str(leftovers))
    if '/api/storestock.aspx' in all_data:raise ValueError('Restricted API link left in projection')
    summary={'membership_observations_rechecked':replaced,'pickup_observations_rederived':pickup_rederived,'redundant_vaccine_observations_withheld':vaccine_deduplicated,'generic_grooming_observations_withheld':generic_grooming_held,'corporate_facts_narrowed':narrowed,'independent_store_colistings':local_rederived,'api_observations_withheld':removed,
             'api_sources_withheld':len(api_ids),'dependent_model_observations_withheld':manual_removed,
             'diyclub_observations_withheld':diy_removed,'diyclub_sources_withheld':len(diy_ids),
             'camp_store_selection_records_withheld':camp_count,'bbq_product_selection_records_withheld':bbq_count,
             'farm_product_selection_records_withheld':farm_count,'new_fact_source':CORPORATE,
             'new_source_policy':DISCLAIMER,'review_date':DATE,
             'note':'旧取得記録を変更しない。商用利用の許諾・全出典審査の完了を意味しない。'}
    return ev,detail,summary

@contextmanager
def input_override(inputs):
    # The old analysis generator is intentionally version-frozen. Override
    # only its input reader in this synchronous call; restore on all exits.
    original=pa.read
    def read(p):
        return deepcopy(inputs[str(p)]) if str(p) in inputs else original(p)
    pa.read=read
    try:yield
    finally:pa.read=original

def mark_dated_suspensions(p,snap):
    """Public snapshots retain historical facts and expose explicit validity.
    A scheduled pause is not permanent closure; no reopening date is inferred.
    """
    from datetime import date,timedelta
    notices={x['store_id']:x for x in snap['stores']}
    periods={}
    for st in notices.values():
        for n in st.get('notice_review',[]):
            if n.get('kind')!='scheduled_suspension' or not n.get('effective_month'):continue
            start=date.fromisoformat(n['effective_month']+'-01')
            period={'store_id':st['store_id'],'service_id':n['service_id'],
                    'valid_through_jst':(start-timedelta(days=1)).isoformat(),
                    'scheduled_suspension_from_jst':start.isoformat(),
                    'resume_date_jst':None,'status_from_suspension':'condition_excluded',
                    'source_url':st['source_url'],'source_checked_jst':st['source_checked_at'],
                    'note':'休止開始月から再開時期未確認。休止前の条件は当時の参考情報。'}
            periods[(st['store_id'],n['service_id'])]=period
    p['operational_periods']=list(periods.values())
    for row in p['results']:
        for route in row['routes']:
            relevant=[periods[(row['store_id'],s)] for s in route['matched'] if (row['store_id'],s) in periods]
            if relevant:
                route['operational_periods']=relevant
    return len(periods)

def make_projection(snap,ev,detail):
    ev2,d2,stats=project_inputs(ev,detail,snap)
    sc=pa.read('data/purpose-scenarios.json')
    inputs={'data/listing-snapshot.json':snap,'data/purpose-evidence-rules.json':ev2,
            'data/purpose-scenarios.json':sc,pa.DETAIL:d2}
    with input_override(inputs):
        p=pa.build()
        stats['dated_suspension_windows']=mark_dated_suspensions(p,snap)
        original_version=p['data_version']
        p['data_version']=hashlib.sha256(pa.enc({'base':original_version,'public_evidence':ev2,'public_detail':d2,'projection':stats})).hexdigest()
        p['editorial_source_projection']=stats
        outputs=pa.render(p)
    # The renderer applies the existing approved unknown-field omission.
    public=json.loads(outputs[pa.PURPOSE_JSON])
    return public,d2,outputs,stats

def terms_review(p,detail,inventory):
    """Count actual remaining dependencies, not merely external hyperlinks.
    A source policy observation is not a legal or permission determination."""
    from collections import Counter,defaultdict
    from tools.source_rights import POLICY
    counts=Counter();unique=defaultdict(set);rules=defaultdict(set)
    sources={s['id']:s for s in p['sources']+detail['sources']}
    for row in p['condition_matrix']:
        for field,values in row['fields'].items():
            for v in values:
                url=v.get('source_url','');h=urlsplit(url).hostname
                if h in POLICY:
                    counts[h]+=1;unique[h].add((row['service_id'],field,v['value'],url))
    for r in p['rules']:
        for sid in r['evidence_ids']:
            h=urlsplit(sources.get(sid,{}).get('url','')).hostname
            if h in POLICY:rules[h].add(r['id'])
    result={}
    for h,(url,note) in POLICY.items():
        result[h]={'policy_url':url,'review_note':note,'direct_observations':counts[h],
                   'distinct_service_field_value_source':len(unique[h]),'associated_rules':sorted(rules[h]),
                   'referenced_urls':inventory['hosts'].get(h,{}).get('url_count',0),
                   'status':'review_required_not_permission'}
    return {'known_policy_scopes':result,'corporate_alternative_policy':DISCLAIMER,
            'note':'個別の直接根拠件数。共通規則に依存する派生判定は別。出典URL・外部リンクのみを直接利用の件数に混ぜない。許諾・適法性の保証ではない。'}

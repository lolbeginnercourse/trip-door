"""Practical use-case answers derived entirely from the existing reviewed data.

No new observations, permissions, future opening guarantees, price quotes,
or compound availability are inferred. Claim identifiers are stable per
store/question and field; changes in evidence remain versioned.
"""
from collections import Counter, defaultdict
import re
from tools.build_purpose_analysis import STATUS, QUESTION_STATUS, QUALIFIED, DETAIL_SCOPES, SCOPE_LABEL, E
from tools.decision_insights import purpose_path, store_path

HUB='facility-practical-insights.html'
HOURS='facility-holiday-hours-2026-2027.html'
DATA='data/practical-insights.json'
PLANS=(
 ('wood-10','drill-2n','workroom-purchased','木材加工・工具貸出・工作室'),
 ('wood-10','drill-2n','large-transport','木材加工・工具貸出・大型商品の車両貸出'),
 ('wood-10','workroom-purchased','large-transport','木材加工・工作室・大型商品の車両貸出'),
 ('pet-groom','pet-overnight','pet-short','美容・宿泊・短時間預かり'),
 ('pet-groom','pet-wash','pet-short','スタッフ美容・セルフ洗浄・短時間預かり'),
 ('wood-10','drill-2n','workroom-purchased','large-transport','木材加工・工具・工作室・大型商品の車両貸出'),
)
PRICE_SERVICE={'pet_grooming':'トリミング','pet_hotel':'ペットホテル','pet_temporary_care':'一時預かり','pet_self_wash':'セルフ洗浄'}
CHAIN={'dcm':'DCM','kohnan':'コーナン'}
SCOPE='選定店舗の既存公開情報から整理。現在の受付・同時利用・同日利用・最終料金・全国での提供を保証しない。'
def claim_anchor(q):return 'claim-'+q.replace('_','-')
def claim_path(sid,q):return store_path(sid)+'#'+claim_anchor(q)
def field_anchor(service,field):return 'field-'+service.replace('_','-')+'--'+field.replace('_','-')
def title_link(q,model):return '<a href="'+E(purpose_path(q))+'">'+E(model['titles'][q])+'</a>'
def store_link(sid,model,q=None):return '<a href="'+E(claim_path(sid,q) if q else store_path(sid))+'">'+E(model['stores'][sid]['official_name'])+'</a>'
def normalize_source(x):
    return {k:x[k] for k in ('id','url','title','checked_jst','retrieval') if k in x}
def source_link(x):
    return '<a href="'+E(x['url'])+'">参照根拠 '+E(x.get('checked_jst',''))+'</a>'

def build_practical(p,detail,hours):
    stores=p['stores'];sc=p['scenarios'];qs=p['condition_questions']
    rows={(r['scenario_id'],r['store_id']):r for r in p['results']}
    if len(rows)!=len(stores)*len(sc):raise ValueError('Incomplete purpose result matrix')
    rules={r['id']:r for r in p['rules']}
    sources={x['id']:normalize_source(x) for x in [*p['sources'],*detail['sources']]}
    methods={q:{m['id']:m for m in s['definition']['methods']} for q,s in sc.items()}
    titles={**{q:s['definition']['title'] for q,s in sc.items()},**{q:s['title'] for q,s in qs.items()}}
    def refids(route):
        ids=list(route.get('specific_source_ids',[]))
        for rid in route.get('rule_ids',[]):
            ids.extend(rules[rid]['evidence_ids'])
        return list(dict.fromkeys(i for i in ids if i in sources))
    alternatives={}
    for q in sc:
        found=[]
        for sid in stores:
            r=rows[q,sid]
            if r['status'] in QUALIFIED or r.get('alternative_status') not in QUALIFIED:continue
            rr=[]
            for route in r['routes']:
                if route['kind']!='alternative' or route['status'] not in QUALIFIED:continue
                m=methods[q][route['method_id']]
                rr.append({'method_id':m['id'],'title':m['title'],'reason':m['reason'],'status':route['status'],
                           'source_ids':refids(route),'rule_ids':route.get('rule_ids',[]),'service_ids':route.get('store_condition_service_ids',[])})
            if not rr:raise ValueError('Alternative status without qualifying alternate route')
            found.append({'store_id':sid,'primary_status':r['status'],'alternative_status':r['alternative_status'],'routes':rr,'claim_url':claim_path(sid,q)})
        if found:
            alternatives[q]={'title':titles[q],'original_condition':sc[q]['definition']['condition'],'count':len(found),
                              'primary_status_counts':dict(Counter(r['primary_status'] for r in found)),'rows':found,
                              'scope':'別手段。元の目的への適合、同じ作業・費用・受付を保証しない。'}
    qualified={q:{sid for sid in stores if rows[q,sid]['status'] in QUALIFIED} for q in sc}
    plans=[]
    for n,item in enumerate(PLANS,1):
        *ids,label=item
        match=sorted(set.intersection(*(qualified[q] for q in ids)))
        plans.append({'id':'plan-'+str(n),'label':label,'purpose_ids':ids,'sample_count':len(stores),
                      'candidate_store_ids':match,'count':len(match),
                      'by_prefecture':dict(sorted(Counter(stores[s]['prefecture'] for s in match).items())),
                      'scope':'各目的の個別条件候補の共通店舗。同じ日時・一連の作業としての利用は未確認。'})
    crosschain={}
    for q in sc:
        if {stores[s]['chain_key'] for s in qualified[q]}!={'dcm','kohnan'}:continue
        def group(ids):
            out={}
            for chain in CHAIN:
                selected=[s for s in ids if stores[s]['chain_key']==chain]
                st=Counter(rows[q,s]['status'] for s in selected)
                out[chain]={'selected':len(selected),'counts':{k:st[k] for k in STATUS},
                            'candidate_store_ids':[s for s in selected if s in qualified[q]]}
            return out
        regions=[]
        for code in sorted({v['prefecture_code'] for v in stores.values()}):
            ids=[s for s,v in stores.items() if v['prefecture_code']==code]
            g=group(ids)
            if all(g[x]['candidate_store_ids'] for x in CHAIN):
                regions.append({'prefecture_code':code,'prefecture':stores[ids[0]]['prefecture'],'chains':g})
        crosschain[q]={'title':titles[q],'condition':sc[q]['definition']['condition'],'chains':group(list(stores)),
                       'regions':regions,'scope':'選定店舗の比較。両社の全店舗の提供率・優劣・最安を示さない。'}
    # Date only: no ordinary-hours fallback, no assumption of service reception.
    dates=defaultdict(list)
    for sid,record in hours.items():
        for x in record['dated_exceptions']:
            dates[x['date']].append({'store_id':sid,'statement':x['store_statement'],'department_note':x.get('department_note'),
                                     'observed_on':record['observed_on'],'source_id':record['source_id']})
    dated={}
    for date,items in sorted(dates.items()):
        if len(items)!=len({x['store_id'] for x in items}):raise ValueError('Duplicate store/day record')
        closed=[x for x in items if x['statement'].strip()=='休業']
        regular=[x for x in items if x['statement'].strip()=='通常営業']
        other=[x for x in items if x not in closed and x not in regular]
        dated[date]={'sample_count':len(stores),'record_count':len(items),'closed_count':len(closed),'ordinary_label_count':len(regular),
                     'other_label_count':len(other),'no_dated_record_count':len(stores)-len(items),
                     'rows':items,'scope':'指定日についての店舗・部門の掲載営業情報。サービス受付や現地の状況は別途確認。'}
    prices=[]
    for r in detail['records']:
        for x in r.get('price_examples',[]):
            if x['source_id'] not in sources:raise ValueError('Missing price source')
            prices.append({'store_id':r['store_id'],**x})
    # Only the explicitly stated straight-cut per-cut examples may be scaled.
    # No generic scaling of lodging/hourly tiers, tires, or tool rental packages.
    rate_examples=[]
    for m in sc['wood-10']['definition']['methods']:
        if not m.get('price_example') or m['kind']!='primary':continue
        ex=m['price_example'];match=re.fullmatch(r'(\d+)円\s*×\s*10',ex['formula'])
        if not match or int(match[1])*10!=ex['yen']:raise ValueError('Wood price not an explicit per-cut example')
        rate_examples.append({'method_id':m['id'],'title':m['title'],'chain':m['chain'],'yen_per_cut':int(match[1]),
                              'scope':ex['scope'],'source_ids':refids({'rule_ids':m['rule_ids']}),
                              'scope_store_ids':m['store_ids'],'example_count':10,'example_yen':ex['yen']})
    fixed=[]
    for q in ('drill-2n','tire-carry15'):
        for m in sc[q]['definition']['methods']:
            if m['kind']!='primary' or not m.get('price_example'):continue
            fixed.append({'purpose_id':q,'method_id':m['id'],'title':m['title'],'price':m['price_example'],
                          'source_ids':refids({'rule_ids':m['rule_ids']})})
    used=set(i for v in alternatives.values() for r in v['rows'] for route in r['routes'] for i in route['source_ids'])
    used.update(r['source_id'] for d in dated.values() for r in d['rows'])
    used.update(r['source_id'] for r in prices)
    used.update(i for x in rate_examples+fixed for i in x['source_ids'])
    if not used<=set(sources):raise ValueError('Missing citation')
    return {'schema':'dekiru-practical-insights-1','data_version':p['data_version'],'evaluation_date':p['evaluation_date'],
            'scope':SCOPE,'titles':titles,'stores':{sid:{k:v[k] for k in ('official_name','prefecture','prefecture_code','municipality','chain_key','source_url','source_checked_at')} for sid,v in stores.items()},
            'alternatives':alternatives,'plans':plans,'crosschain':crosschain,'dated_hours':dated,
            'price_examples':prices,'wood_rate_examples':rate_examples,'fixed_price_examples':fixed,
            'sources':{i:sources[i] for i in sorted(used)},
            'stats':{'alternative_rows':sum(v['count'] for v in alternatives.values()),'alternative_purposes':len(alternatives),
                     'plan_count':len(plans),'crosschain_purposes':len(crosschain),'crosschain_regions':sum(len(v['regions']) for v in crosschain.values()),
                     'dated_rows':sum(d['record_count'] for d in dated.values()),'dated_stores':len({r['store_id'] for d in dated.values() for r in d['rows']}),
                     'price_examples':len(prices),'price_stores':len({r['store_id'] for r in prices}),'variable_rate_examples':len(rate_examples),'fixed_price_examples':len(fixed)}}

def route_proof(route,methods,rules,sources):
    if not route:return ''
    method=methods[route['method_id']]
    ids=list(route.get('specific_source_ids',[]))
    for rid in route.get('rule_ids',[]):ids.extend(rules[rid]['evidence_ids'])
    links=[source_link(sources[k]) for k in dict.fromkeys(ids) if k in sources]
    # Refer to one source on the result line, while complete source lineage stays
    # accessible via the linked purpose page and public structured data.
    return '（判定理由：'+E(method['reason'])+'。'+('参照根拠例：'+links[0]+'。' if links else '')+'）'

def primary_reason_records(p,rows,source_by_id):
    rules={r['id']:r for r in p['rules']}
    out={}
    for r in rows:
        q=r['scenario_id']
        if r['status'] not in QUALIFIED|{'condition_excluded'}:continue
        route=next((x for x in r['routes'] if x['kind']=='primary' and x['status']==r['status'] and x.get('rule_ids')),None)
        if not route:continue
        m=next(x for x in p['scenarios'][q]['definition']['methods'] if x['id']==route['method_id'])
        refs=list(route.get('specific_source_ids',[]))
        for rid in route['rule_ids']:refs.extend(rules[rid]['evidence_ids'])
        ids=list(dict.fromkeys(s for s in refs if s in source_by_id))
        out[q]={'status':r['status'],'reason':m['reason'],'method_id':m['id'],
                'rule_ids':route['rule_ids'],'source_ids':ids,
                'rule_scopes':[rules[rid]['scope'] for rid in route['rule_ids']]}
    return out

def decorate_store_claims(body,sid,p,rows,questions,source_by_id):
    sc=p['scenarios'];rules={r['id']:r for r in p['rules']};seen=set()
    methods={q:{m['id']:m for m in v['definition']['methods']} for q,v in sc.items()}
    qrows={r['scenario_id']:r for r in rows}
    # Match existing generated per-purpose list items once. Do not inject into unrelated anchors.
    pattern=re.compile(r'<li>(<a href="facility-purpose-analysis\.html#([^"]+)">[^<]*</a>：)')
    def change(m):
        q=m.group(2)
        if q not in qrows and q not in questions:return m[0]
        if q in seen:raise ValueError('Duplicate claim '+sid+' '+q)
        seen.add(q)
        return '<li id="'+E(claim_anchor(q))+'">'+m[1]
    body=pattern.sub(change,body)
    # Insert a compact reason for primary candidate/excluded results only. More detail is
    # on purpose and per-service pages; don't assert a positive for an alternative route.
    # Keep a bounded number of readable inline proof examples per store. All
    # reasons and references remain in the versioned store JSON and purpose links.
    proof_ids=sorted((q for q in seen if q in qrows and qrows[q]['status'] in QUALIFIED|{'condition_excluded'}),
                     key=lambda q:(qrows[q]['status']!='documented_fit',qrows[q]['status']!='condition_excluded',list(sc).index(q)))[:6]
    for q in proof_ids:
        if q not in qrows:continue
        r=qrows[q]
        if r['status'] not in QUALIFIED|{'condition_excluded'}:continue
        route=next((x for x in r['routes'] if x['kind']=='primary' and x['status']==r['status'] and x.get('rule_ids')),None)
        if not route:continue
        # Stable claim ID and exact status text identify the intended list item.
        rule_link=route_proof(route,methods[q],rules,source_by_id)
        needle=re.compile(r'(<li id="'+re.escape(E(claim_anchor(q)))+r'"><a[^>]+>[^<]*</a>：'+re.escape(E(STATUS[r['status']]))+r')')
        body,n=needle.subn(lambda m:m[0]+rule_link,body,count=1)
        if n!=1:raise ValueError('Claim state mismatch '+sid+' '+q)
    # The exact full service fact is already in its cited service section.
    # Keep all link destinations, claim IDs and statuses; replace repeating
    # long link labels by a short citation label on later appearances.
    seen_service=set()
    def compact_service(match):
        u,label=match.group(1),match.group(2)
        if label.startswith('個店条件（掲載・提供主体・受付の確認範囲）'):
            return '<a href="'+u+'">個店根拠</a>'
        if u in seen_service:
            return '<a href="'+u+'">個店根拠</a>'
        seen_service.add(u)
        return match[0]
    body=re.sub(r'<a href="([^"]+--[^"]+)">(個店条件[^<]*)</a>',compact_service,body)
    notshown=[];unresolved_anchors=[]
    for q in [*sc,*questions]:
        if q in seen:continue
        rawstatus=qrows[q]['status'] if q in sc else questions[q]['status']
        if rawstatus=='unknown':
            unresolved_anchors.append('<span id="'+E(claim_anchor(q))+'"></span>')
            continue
        if q in sc:
            label=sc[q]['definition']['title'];status=STATUS[qrows[q]['status']]
        else:
            label=p['condition_questions'][q]['title'];status=QUESTION_STATUS[questions[q]['status']]
        notshown.append('<li id="'+E(claim_anchor(q))+'"><a href="'+E(purpose_path(q))+'">'+E(label)+'</a>：'+E(status)+'</li>')
    body+='<p>判定理由の例を本文に表示。その他の根拠付き判定理由と出典は店舗別JSONと各目的の詳細を確認してください。</p>'
    if notshown:
        body+='<details><summary>その他の目的・質問の判定（'+str(len(notshown))+'件）</summary><p>店舗：'+E(p['stores'][sid]['official_name'])+'。評価基準日 '+E(p['evaluation_date'])+'。根拠不足は利用不可ではありません。</p><ul>'+''.join(notshown)+'</ul></details>'
    if unresolved_anchors:
        body+='<p>その他の指定条件の調査記録は店舗別JSONに収録しています。<a href="data/stores/'+E(store_path(sid).removesuffix('.html'))+'.json">条件と出典の全記録</a>。'+''.join(unresolved_anchors)+'</p>'
    return body

def alt_html(q,m):
    if q not in m['alternatives']:return ''
    a=m['alternatives'][q];groups=defaultdict(list)
    for r in a['rows']:
        for route in r['routes']:groups[route['method_id']].append((r,route))
    out=['<section id="alternative-methods"><h2>元の条件が合わない・未確認の場合の別手段</h2><p>'+E(a['title'])+'（'+E(a['original_condition'])+'）：元の目的の条件根拠付き候補ではない一方、別手段の条件根拠がある選定店舗 '+str(a['count'])+'店。'+E(a['scope'])+'</p>']
    for key,g in groups.items():
        r,rt=g[0];out.append('<h3>'+E(rt['title'])+'（'+str(len(g))+'店）</h3><p>'+E(rt['reason'])+'。'+(' / '.join(source_link(m['sources'][s]) for s in rt['source_ids']))+'</p><details><summary>候補店舗と元の判定</summary><ul>'+''.join('<li>'+store_link(x['store_id'],m,q)+'：元の目的 '+E(STATUS[x['primary_status']])+'／別手段 '+E(STATUS[y['status']])+'</li>' for x,y in g)+'</ul></details>')
    out.append('<p><a href="'+HUB+'#alternatives">他の目的の代替手段</a>。別手段を元の条件の候補数に含めていません。</p></section>')
    return ''.join(out)

def crosschain_html(q,m):
    if q not in m['crosschain']:return ''
    v=m['crosschain'][q]
    def text(g):
        c=g['counts'];return '選定 '+str(g['selected'])+'店、個店条件候補 '+str(c['documented_fit'])+'店、条件付き候補 '+str(c['conditional_candidate'])+'店、明示不一致 '+str(c['condition_excluded'])+'店、掲載等 '+str(c['listing_only']+c['partial_listing']+c['brand_policy_only'])+'店、根拠不足 '+str(c['unknown'])+'店'
    return '<section id="crosschain"><h2>DCM・コーナンの条件別比較</h2><p>'+E(v['title']+'。'+v['condition']+'。'+v['scope'])+'</p><ul>'+''.join('<li>'+E(CHAIN[ch])+'：'+E(text(g))+'</li>' for ch,g in v['chains'].items())+'</ul><details><summary>両社に候補がある同一都道府県（'+str(len(v['regions']))+'組）</summary><div class="decision-scroll"><table><caption>'+E(v['title'])+'：地域別・選定店舗の企業横断比較</caption><thead><tr><th>地域</th><th>DCM</th><th>コーナン</th></tr></thead><tbody>'+''.join('<tr><th scope="row">'+E(r['prefecture'])+'</th>'+''.join('<td>'+E(text(r['chains'][ch]))+'。'+ ' / '.join(store_link(s,m,q) for s in r['chains'][ch]['candidate_store_ids'])+'</td>' for ch in CHAIN)+'</tr>' for r in v['regions'])+'</tbody></table></div></details></section>'

def store_practical_html(sid,m):
    alt=[q for q,v in m['alternatives'].items() if any(r['store_id']==sid for r in v['rows'])]
    plans=[r for r in m['plans'] if sid in r['candidate_store_ids']]
    out=['<h2>別手段・複数目的・日付別の確認先</h2><p><a href="'+HUB+'">条件に合わせた利用方法・料金例</a>。']
    if alt:out.append('別手段の根拠がある目的：'+ ' / '.join('<a href="'+E(purpose_path(q)+'#alternative-methods')+'">'+E(m['titles'][q])+'</a>' for q in alt)+'。')
    if plans:out.append('個別候補の重なる計画：'+ ' / '.join('<a href="'+E(HUB+'#'+r['id'])+'">'+E(r['label'])+'</a>' for r in plans[:3])+'。同時利用は未確認。')
    if any(any(r['store_id']==sid for r in v['rows']) for v in m['dated_hours'].values()):out.append('<a href="'+HOURS+'">2026年末・2027年始の掲載営業時間</a>（サービス受付とは別）。')
    out.append('</p>')
    return ''.join(out)

def holiday_html(m,page,close):
    out=page('2026年末・2027年始の店舗営業時間（指定日・調査対象内）')+['<p>2026年12月26日確認の指定日情報。DCMの選定42店舗分の掲載記録を日付ごとに比較します。調査対象157店舗のうち、日付別情報がない店舗は営業・休業を推定しません。店舗の営業時間とサービスの受付は別です。過去日については当時の掲載記録として扱います。</p><p><a href="'+DATA+'">日付別の整理データ・出典</a> ／ <a href="'+HUB+'">利用方法と費用の比較</a></p><ul>'+''.join('<li><a href="#date-'+date+'">'+date+'</a></li>' for date in m['dated_hours'])+'</ul>']
    for date,r in m['dated_hours'].items():
        out.append('<section id="date-'+date+'"><h2>'+date+' の店舗営業予定・掲載記録</h2><p>選定 '+str(r['sample_count'])+'店中、指定日記録 '+str(r['record_count'])+'店、休業の明示 '+str(r['closed_count'])+'店、通常営業の掲載 '+str(r['ordinary_label_count'])+'店、その他の時間表記 '+str(r['other_label_count'])+'店、指定日情報未確認 '+str(r['no_dated_record_count'])+'店。店舗営業予定であって、サービス個別受付の保証ではありません。</p><details open><summary>指定日記録のある店舗と確認先</summary><ul>'+''.join('<li>'+store_link(x['store_id'],m)+'：'+E(x['statement'])+('／部門：'+E(x['department_note']) if x.get('department_note') else '')+'。観測日 '+E(x['observed_on'])+'。'+source_link(m['sources'][x['source_id']])+'</li>' for x in r['rows'])+'</ul></details></section>')
    return close(out)

def hub_html(m,insights,page,close):
    s=m['stats']
    out=page('店舗利用の代替手段・複数目的・料金の判断ガイド')+['<p>選定157店舗・既存の公開情報から作った独自分析。評価基準日 '+E(m['evaluation_date'])+'。'+E(SCOPE)+'</p><p><a href="'+DATA+'">独自分析データ（出典・条件付き）</a> ／ <a href="facility-decision-insights.html">2目的・条件変更比較</a> ／ <a href="'+HOURS+'">指定日の営業予定</a></p>',
    '<section id="alternatives"><h2>元の条件に合わない・未確認の場合の代替手段</h2><p>'+str(s['alternative_purposes'])+'目的・'+str(s['alternative_rows'])+'判定。別手段であり、元の目的を満たすという意味ではありません。</p><ul>'+''.join('<li><a href="'+E(purpose_path(q)+'#alternative-methods')+'">'+E(v['title'])+'</a>：別手段のみの根拠付き候補 '+str(v['count'])+'店</li>' for q,v in m['alternatives'].items())+'</ul></section>',
    '<section id="plans"><h2>3〜4目的の共通候補を探す</h2><p>各目的について個別に根拠がある候補の共通店舗を表示します。同時・同日・順番通りに利用できるかは別途確認してください。</p><form id="plan-form">'+''.join('<label for="plan-input-'+str(n)+'">目的 '+str(n)+'</label> <select id="plan-input-'+str(n)+'">'+('<option value="">指定なし</option>' if n==4 else '')+''.join('<option value="'+E(q)+'"'+(' selected' if q==['wood-10','drill-2n','workroom-purchased','large-transport'][n-1] and n<4 else '')+'>'+E(m['titles'][q])+'</option>' for q in insights['purpose_ids'])+'</select> ' for n in range(1,5))+'<label for="plan-pref">地域</label><select id="plan-pref"><option value="">全選定店舗</option>'+''.join('<option value="'+E(code)+'">'+E(name)+'</option>' for code,name in sorted({(v['prefecture_code'],v['prefecture']) for v in m['stores'].values()}))+'</select> <button>共通候補を比較</button></form><div id="plan-result" aria-live="polite"></div><noscript>下記の固定比較はJavaScriptなしで確認できます。</noscript></section>']
    for r in m['plans']:
        out.append('<section id="'+E(r['id'])+'"><h3>'+E(r['label'])+'</h3><ul>'+''.join('<li>'+title_link(q,m)+'</li>' for q in r['purpose_ids'])+'</ul><p>選定 '+str(r['sample_count'])+'店舗中、各目的に個別根拠がある共通候補 '+str(r['count'])+'店。'+E(r['scope'])+'。'+E('、'.join(f'{k} {v}店' for k,v in r['by_prefecture'].items()) or '候補の共通店舗は未確認')+'</p><details><summary>候補例と個別の根拠</summary><ul>'+''.join('<li>'+store_link(sid,m)+'：'+ ' / '.join('<a href="'+E(claim_path(sid,q))+'">'+E(m['titles'][q])+'</a>' for q in r['purpose_ids'])+'</li>' for sid in r['candidate_store_ids'][:8])+'</ul><p>全候補は比較フォームまたは<a href="'+DATA+'">判定データ</a>で確認できます。</p></details></section>')
    out.append('<section id="chains"><h2>DCM・コーナンの企業横断比較</h2><p>両社の個別条件候補がある '+str(s['crosschain_purposes'])+'目的、同都道府県 '+str(s['crosschain_regions'])+'組。選定対象の比較であり、全国の提供率・優劣ではありません。</p><ul>'+''.join('<li><a href="'+E(purpose_path(q)+'#crosschain')+'">'+E(v['title'])+'</a>：同一地域 '+str(len(v['regions']))+'組</li>' for q,v in m['crosschain'].items())+'</ul></section>')
    out.append('<section id="fees"><h2>購入木材の直線カット：加工料の算術参考額</h2><p>公開された1カット当たりの単価例から回数を掛けた参考計算だけを行います。対応寸法・購入条件・税・クーポン・受付の個店差を確認してください。実際の見積額ではありません。</p><form id="wood-price-form"><label for="wood-rate">単価例</label><select id="wood-rate">'+''.join('<option value="'+E(r['method_id'])+'">'+E(CHAIN[r['chain']]+' '+r['title']+'・'+str(r['yen_per_cut'])+'円/カット')+'</option>' for r in m['wood_rate_examples'])+'</select><label for="wood-count">回数（参考計算1〜100）</label><input id="wood-count" type="number" min="1" max="100" step="1" value="10" required><button>参考額を計算</button></form><div id="wood-price-result" aria-live="polite"></div><ul>'+''.join('<li>'+E(CHAIN[r['chain']]+' '+r['title'])+'：10カット '+str(r['example_yen'])+'円。'+E(r['scope'])+'。'+ ' / '.join(source_link(m['sources'][x]) for x in r['source_ids'])+'</li>' for r in m['wood_rate_examples'])+'</ul><h3>固定条件の料金例</h3><p>工具は2泊3日、タイヤは指定4本の公開例に限定し、別の日数・本数へ自動換算しません。</p><ul>'+''.join('<li>'+title_link(r['purpose_id'],m)+'：'+E(r['title']+' '+str(r['price']['yen'])+'円・'+r['price']['unit']+'。'+r['price']['scope'])+'。'+ ' / '.join(source_link(m['sources'][x]) for x in r['source_ids'])+'</li>' for r in m['fixed_price_examples'])+'</ul><h3>公開ペット料金例の条件別絞り込み</h3><p>'+str(s['price_stores'])+'店舗・'+str(s['price_examples'])+'件の既存公開料金例。時間単位・犬種・宿泊単位が異なる額を換算・順位付けしません。</p><form id="fee-form"><label for="fee-service">サービス</label><select id="fee-service"><option value="">全サービス</option>'+''.join('<option value="'+k+'">'+v+'</option>' for k,v in PRICE_SERVICE.items())+'</select><label for="fee-pref">地域</label><select id="fee-pref"><option value="">全地域</option>'+''.join('<option value="'+E(code)+'">'+E(name)+'</option>' for code,name in sorted({(m['stores'][r['store_id']]['prefecture_code'],m['stores'][r['store_id']]['prefecture']) for r in m['price_examples']}))+'</select><button>料金例を確認</button></form><div id="fee-result" aria-live="polite"></div><p><a href="facility-price-label-comparison.html">全料金例と同じ公開料金区分の比較（静的ページ）</a></p></section><script defer src="facility-practical.js"></script>')
    return close(out)

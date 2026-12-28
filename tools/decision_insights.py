"""Derive citable, scope-preserving comparisons from existing purpose decisions.

This module never promotes a listing, missing result, alternative method, or
individual-question listing to primary fit. Co-location is not simultaneous
availability, and geographic groups describe the selected records only.
"""
from collections import Counter, defaultdict
from tools.build_purpose_analysis import STATUS, QUESTION_STATUS, QUALIFIED, SCOPE_LABEL, DETAIL_SCOPES, E

HUB='facility-decision-insights.html'
DATA='data/decision-insights.json'
# Deliberately curated semantic relations. A comparison uses the exact registered
# conditions; it does not imply that only one variable differs between them.
CONTRASTS=(
 ('wood-10','own-wood','購入する木材と持参材のスタッフ加工'),
 ('workroom-purchased','workroom-own','店内購入材料と持参材料のセルフ工作'),
 ('drill-2n','drill-4n','工具の貸出期間・2泊3日と4泊5日'),
 ('bought-hemming','own-hemming','購入する衣類と手持ち衣類のすそ上げ'),
 ('repot-purchased','repot-own','購入する植物と手持ちの植物の植替え'),
 ('laser-staff','laser-own-self','スタッフ加工と持参素材のセルフレーザー加工'),
 ('laser-staff','laser-jan','通常条件と指定時期のレーザー加工'),
 ('laser-staff','laser-metal','木材・アクリルと金属のレーザー加工'),
 ('laser-staff','laser-no-data','レーザー加工とデータを持たない場合'),
 ('pet-short','pet-overnight','短時間預かりと宿泊'),
 ('pet-groom','pet-wash','スタッフ美容とセルフ洗浄'),
 ('tire-carry15','tire-used','指定の新品持込と中古タイヤ持込'),
 ('large-transport','heavy-truck','軽トラックと1.5t超車両'),
 ('wood-10','staff-custom','直線カットと特殊・オーダー加工'),
 ('online-pickup','manufacturer-pickup','通常のネット注文受取とメーカー直送受取'),
)
COMBINATIONS=(
 ('wood-10','drill-2n','木材加工と工具貸出'),
 ('wood-10','workroom-purchased','木材加工と購入材料のセルフ工作'),
 ('wood-10','large-transport','木材加工と購入大型商品用の車両貸出'),
 ('workroom-purchased','drill-2n','セルフ工作と工具の持帰り貸出'),
 ('wood-10','steel-cut','木材と鋼材の加工相談'),
 ('pet-groom','pet-overnight','トリミングとペットホテル'),
 ('pet-groom','pet-short','トリミングと短時間預かり'),
 ('pet-overnight','pet-short','宿泊と短時間預かり'),
 ('pet-groom','pet-wash','スタッフ美容とセルフ洗浄'),
 ('bike-today','bike-home','自転車の修理と購入車両の運搬'),
 ('online-pickup','large-transport','ネット注文受取と大型商品の車両貸出'),
 ('diy-lesson','workroom-purchased','DIY教室と購入材料のセルフ工作'),
 ('repot-purchased','plant-wrap','植物の植替えと贈答包装'),
)
GROUPS=('candidate','excluded','lead','unknown')
GROUP_LABEL={'candidate':'条件根拠付き候補','excluded':'指定条件と明示規定が不一致',
             'lead':'掲載のみ・一部掲載・ブランド共通制度','unknown':'判定根拠不足'}
SCOPE_TEXT='選定157店舗の公開情報に基づく判定。実際の受付・同時利用・総額・全国の提供率を保証しない。'
COMBO_TEXT='両目的について個別に条件根拠がある候補の交差。同時利用、同一窓口、同じ日時の受付、組合せの可否を保証しない。'
HUB_LABEL='利用目的の条件差・組み合わせ比較'

def purpose_path(q):return 'purpose-'+q.replace('_','-')+'.html'
def store_path(s):return 'store-'+s.replace(':','-')+'.html'
def coarse(status):
    if status in QUALIFIED:return 'candidate'
    if status=='condition_excluded':return 'excluded'
    if status in ('listing_only','partial_listing','brand_policy_only'):return 'lead'
    if status=='unknown':return 'unknown'
    raise ValueError('Not a primary purpose status: '+str(status))

def counts(rows,states):
    c=Counter(r['status'] for r in rows)
    if set(c)-set(states):raise ValueError('Unexpected states')
    return {k:c[k] for k in states}

def build_insights(p):
    stores=p['stores'];sc=p['scenarios'];questions=p['condition_questions']
    qrows=defaultdict(dict)
    for row in p['results']:
        sid,q=row['store_id'],row['scenario_id']
        if q not in sc or sid not in stores or sid in qrows[q]:raise ValueError('Bad purpose matrix identity')
        qrows[q][sid]=row
    if set(qrows)!=set(sc) or any(set(v)!=set(stores) for v in qrows.values()):
        raise ValueError('Purpose matrix missing stores')
    by_q={q:{'title':v['definition']['title'],'condition':v['definition']['condition'],
              'category':v['definition']['category'],'limit':v['definition']['limit'],
              'counts':counts(qrows[q].values(),STATUS),
              'statuses':{sid:r['status'] for sid,r in qrows[q].items()}} for q,v in sc.items()}
    # Predicate-specific, individual questions have their own statuses and never enter the compound model.
    for q,v in questions.items():
        rows=v['results']
        if len(rows)!=len(stores) or {r['store_id'] for r in rows}!=set(stores):raise ValueError('Incomplete individual question')
        by_q[q]={'title':v['title'],'condition':v['title'],'category':'個別条件','limit':'質問固有の根拠のみ。料金・受付案内は実利用の保証ではない。',
                 'counts':counts(rows,QUESTION_STATUS),'statuses':{r['store_id']:r['status'] for r in rows}}
    # Group every selected store, including zero-positive regions. A prefecture or municipality
    # with no sampled store is deliberately outside the comparison rather than unavailable.
    pref=defaultdict(list);cities=defaultdict(list)
    for sid,st in stores.items():
        pref[st['prefecture_code']].append(sid)
        cities[(st['prefecture_code'],st['municipality'])].append(sid)
    def group(q,ids,name,pcode,level):
        stat=by_q[q]['statuses'];valid=STATUS if q in sc else QUESTION_STATUS
        c=Counter(stat[sid] for sid in ids)
        pos=[sid for sid in ids if stat[sid] in (QUALIFIED if q in sc else {'listing_candidate'})]
        return {'region':name,'prefecture_code':pcode,'level':level,'sample_count':len(ids),
                'counts':{x:c[x] for x in valid},'positive_store_ids':pos}
    for q,content in by_q.items():
        content['prefectures']=[group(q,ids,stores[ids[0]]['prefecture'],code,'prefecture') for code,ids in sorted(pref.items())]
        # Only city groups with at least two appropriate results get a comparative section.
        groups=[group(q,ids,stores[ids[0]]['prefecture']+' '+municipality,code,'municipality')
                for (code,municipality),ids in sorted(cities.items())]
        content['municipalities']=[r for r in groups if len(r['positive_store_ids'])>=2]
    def compare(a,b,label,kind):
        sa=by_q[a]['statuses'];sb=by_q[b]['statuses']
        transitions={f'{x}:{y}':[] for x in GROUPS for y in GROUPS}
        for sid in stores:transitions[coarse(sa[sid])+':'+coarse(sb[sid])].append(sid)
        n=Counter({k:len(v) for k,v in transitions.items()})
        both=transitions['candidate:candidate']
        a_only=sum(n['candidate:'+k] for k in GROUPS if k!='candidate')
        b_only=sum(n[k+':candidate'] for k in GROUPS if k!='candidate')
        rcounts=Counter(stores[sid]['prefecture'] for sid in both)
        return {'id':kind+'-'+a+'--'+b,'kind':kind,'a':a,'b':b,'label':label,
                'sample_count':len(stores),'transition_counts':dict(n),'transition_store_ids':transitions,
                'both_candidate':len(both),'a_only_candidate':a_only,'b_only_candidate':b_only,
                'neither_candidate':len(stores)-len(both)-a_only-b_only,
                'both_candidate_by_prefecture':dict(sorted(rcounts.items())),
                'scope':SCOPE_TEXT if kind=='contrast' else COMBO_TEXT}
    comparisons=[compare(*x,'contrast') for x in CONTRASTS]+[compare(*x,'combination') for x in COMBINATIONS]
    # Curated edges first, then same-category related questions (not equivalence).
    related=defaultdict(list)
    for c in comparisons:
        for a,b in [(c['a'],c['b']),(c['b'],c['a'])]:
            if b not in related[a]:related[a].append(b)
    for q,v in by_q.items():
        if q in questions:
            related[q].insert(0,'pet-overnight')
        if q=='pet-overnight':
            related[q].extend(k for k in questions if k not in related[q])
        if q in sc:
            services={s for m in sc[q]['definition']['methods'] if m['kind']=='primary' for s in m['requires']}
            same_service=[]
            for k,w in sc.items():
                if k==q or k in related[q]:continue
                other={s for m in w['definition']['methods'] if m['kind']=='primary' for s in m['requires']}
                if services & other:same_service.append((len(services & other),k))
            related[q].extend(k for _,k in sorted(same_service,key=lambda x:(-x[0],x[1])))
        for k,w in by_q.items():
            if k!=q and w['category']==v['category'] and k not in related[q]:related[q].append(k)
        v['related_ids']=related[q][:8]
    store_summaries={}
    for sid in stores:
        positive=[q for q in sc if qrows[q][sid]['status'] in QUALIFIED]
        contrasts=[c['id'] for c in comparisons if c['kind']=='contrast' and (
            sid in c['transition_store_ids']['candidate:excluded'] or sid in c['transition_store_ids']['excluded:candidate'])]
        combos=[c['id'] for c in comparisons if c['kind']=='combination' and sid in c['transition_store_ids']['candidate:candidate']]
        store_summaries[sid]={'qualified_purpose_ids':positive,'explicit_condition_difference_ids':contrasts,'co_location_ids':combos,
                              'individual_scope_field_cells':p['store_profiles'][sid]['individual_scope_field_cells']}
    return {'schema':'dekiru-decision-insights-1','data_version':p['data_version'],'evaluation_date':p['evaluation_date'],
            'scope':SCOPE_TEXT,'stores':{sid:{k:v[k] for k in ('official_name','prefecture','prefecture_code','municipality','chain_key')} for sid,v in stores.items()},
            'purpose_ids':list(sc),'individual_question_ids':list(questions),'questions':by_q,
            'comparisons':comparisons,'store_summaries':store_summaries,
            'stats':{'stores':len(stores),'purpose_count':len(sc),'individual_question_count':len(questions),
                     'contrast_count':len(CONTRASTS),'combination_count':len(COMBINATIONS),
                     'prefecture_positive_groups':sum(bool(r['positive_store_ids']) for q in sc for r in by_q[q]['prefectures']),
                     'prefecture_comparable_groups':sum(len(r['positive_store_ids'])>=2 for q in sc for r in by_q[q]['prefectures']),
                     'municipality_comparable_groups':sum(len(by_q[q]['municipalities']) for q in sc)}}

def link(q,title):return '<a href="'+E(purpose_path(q))+'">'+E(title)+'</a>'
def slink(sid,stores,q=None):return '<a href="'+E(store_path(sid)+('#claim-'+q.replace('_','-') if q else ''))+'">'+E(stores[sid]['official_name'])+'</a>'
def status_counts(c,states):
    return '、'.join(states[k]+' '+str(c.get(k,0))+'店' for k in states)

def regional_html(q,model):
    d=model['questions'][q];is_primary=q in model['purpose_ids']
    states=STATUS if is_primary else QUESTION_STATUS
    rows=[]
    for reg in d['prefectures']:
        c=reg['counts'];pos=reg['positive_store_ids']
        # Regions with no question-specific evidence are retained in JSON,
        # not repeated as empty search answers on every purpose page.
        if not any(n for k,n in c.items() if k!='unknown'):continue
        # Exact status denominations in the text so excerpts retain their meaning.
        links=' / '.join(slink(s,model['stores'],q) for s in pos) if pos else '該当する候補を確認できず'
        rows.append('<tr><th scope="row">'+E(reg['region'])+'</th><td>'+str(reg['sample_count'])+'店</td><td>'+
                    E('、'.join(states[k]+' '+str(c.get(k,0))+'店' for k in states if c.get(k,0)))+'</td><td>'+links+'</td></tr>')
    caveat='候補は個別条件の根拠がある店舗であり利用保証なし。' if is_primary else '料金・受付の掲載候補は実利用の確認済み店舗ではありません。'
    out='<details><summary>都道府県別の判定内訳・根拠確認先（'+str(len(rows))+'地域）</summary><p>'+E(d['title']+'。'+caveat+'調査対象外地域は判定していません。')+'</p><div class="decision-scroll"><table><caption>'+E(d['title']+'：選定店舗の地域比較')+'</caption><thead><tr><th scope="col">地域</th><th scope="col">選定数</th><th scope="col">判定内訳</th><th scope="col">根拠確認先</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div></details>'
    if not rows:out='<p>地域別の根拠がある事例は上記の調査範囲と判定データを参照してください。</p>'
    if d['municipalities']:
        out+='<details><summary>同じ市区町村の複数候補（'+str(len(d['municipalities']))+'組）</summary><ul>'+''.join(
          '<li>'+E(r['region'])+'：選定 '+str(r['sample_count'])+'店中 '+str(len(r['positive_store_ids']))+' '+('条件根拠付き候補' if is_primary else '料金・受付案内候補')+'。'+ ' / '.join(slink(s,model['stores'],q) for s in r['positive_store_ids'])+'</li>' for r in d['municipalities'])+'</ul><p>距離・最寄り・同時利用は判定していません。</p></details>'
    return out

def answer_html(q,model,p,detail_sources):
    d=model['questions'][q];primary=q in model['purpose_ids'];states=STATUS if primary else QUESTION_STATUS
    # A single evaluable answer keeps question, count, date, denominator, scope and links together.
    out=['<section id="answer-summary"><h2>結論：'+E(d['title'])+'</h2><p><strong>'+E(status_counts(d['counts'],states))+'</strong>。選定'+str(len(model['stores']))+'店舗・評価基準日 <time datetime="'+E(model['evaluation_date'][:10])+'">'+E(model['evaluation_date'][:10])+'</time>。'+E(d['condition'])+'。'+E(d['limit'])+'。根拠不足は利用不可ではありません。</p>']
    if primary:
        methods={x['id']:x for x in p['scenarios'][q]['definition']['methods']}
        rules={r['id']:r for r in p['rules']};sources={x['id']:x for x in p['sources']}
        selected=set();examples=[]
        # Examples by status and chain: only PRIMARY routes of the reported status.
        rows=[r for r in p['results'] if r['scenario_id']==q]
        for status in ('documented_fit','conditional_candidate','condition_excluded','listing_only','partial_listing','brand_policy_only'):
            for row in rows:
                key=(status,row['chain'])
                if row['status']!=status or key in selected:continue
                route=next((r for r in row['routes'] if r['kind']=='primary' and r['status']==status and r.get('rule_ids')),None)
                if not route:continue
                refs=[]
                for rid in route['rule_ids']:
                    rule=rules[rid]
                    for eid in rule['evidence_ids']:
                        source=sources[eid]
                        refs.append('<a href="'+E(source['url'])+'">参照根拠 '+E(source.get('checked_jst',''))+'</a>（'+E(SCOPE_LABEL.get(rule['scope'],'根拠の適用範囲は店舗ページ参照'))+'）')
                if not refs:continue
                selected.add(key)
                examples.append('<li>'+slink(row['store_id'],model['stores'],q)+'：'+E(states[status])+'／'+E(methods[route['method_id']]['title'])+'。'+ ' / '.join(dict.fromkeys(refs))+'</li>')
        if examples:out.append('<h3>根拠確認先の例（状態・チェーン別、順位付けではない）</h3><ul>'+''.join(examples)+'</ul>')
        alt=[r['store_id'] for r in rows if r.get('alternative_status') in QUALIFIED and r['status'] not in QUALIFIED]
        if alt:out.append('<p>別手段に限る条件根拠付き候補 '+str(len(alt))+'店。元の利用目的の適合候補数には含めません。<a href="#'+E(q)+'">目的別の全判定・根拠</a>。</p>')
    else:
        distinct=set();examples=[]
        for row in p['condition_questions'][q]['results']:
            if row['status']=='unknown' or row['status'] in distinct:continue
            ev=next((e for e in row['evidence'] if e.get('source_id') in detail_sources),None)
            if not ev:continue
            src=detail_sources[ev['source_id']];distinct.add(row['status'])
            examples.append('<li>'+slink(row['store_id'],model['stores'],q)+'：'+E(states[row['status']])+'。<a href="'+E(src['url'])+'">参照根拠 '+E(src.get('checked_jst',''))+'</a>（'+E(SCOPE_LABEL.get(ev.get('scope'),'個店範囲' if ev.get('scope') in DETAIL_SCOPES else '根拠の適用範囲は店舗ページ参照'))+'）</li>')
        if examples:out.append('<h3>質問固有の根拠例</h3><ul>'+''.join(examples)+'</ul>')
    out.append('<p><a href="'+E(DATA)+'">独自集計のデータ・判定状態</a> ／ <a href="method-current.html">評価方法と範囲</a></p></section>')
    return ''.join(out)

def comparisons_for(q,model):
    found=[c for c in model['comparisons'] if q in (c['a'],c['b'])]
    rel=model['questions'][q]['related_ids']
    out=[]
    if found:out.append('<h2>条件を変えた場合・複数目的の比較</h2><ul>'+''.join(
       '<li><a href="'+E(HUB+'#'+c['id'])+'">'+E(c['label'])+'</a>：両方の個別条件に根拠がある候補 '+str(c['both_candidate'])+
       '店（一方のみ：'+str(c['a_only_candidate'])+'／'+str(c['b_only_candidate'])+'店）。'+E('同時利用・受付を保証しません。' if c['kind']=='combination' else '一方の候補外は明示不一致とは限りません。')+'</li>' for c in found)+'</ul>')
    if rel:out.append('<h2>関連する利用目的・条件</h2><ul>'+''.join('<li>'+link(k,model['questions'][k]['title'])+'</li>' for k in rel)+'</ul><p>関連する別の条件です。条件を混同せず個別に確認してください。</p>')
    return ''.join(out)

def store_insights_html(sid,model):
    d=model['store_summaries'][sid];comp={c['id']:c for c in model['comparisons']}
    differences=d['explicit_condition_difference_ids'];combos=d['co_location_ids']
    out=['<section id="decision-insights"><h2>利用目的の条件差と組み合わせ</h2><p>この店舗の条件根拠付き目的 '+str(len(d['qualified_purpose_ids']))+'件、個店範囲の根拠 '+str(d['individual_scope_field_cells'])+'欄。サービス品質の評価ではありません。</p>']
    if differences:
        out.append('<h3>指定条件を変えると明示不一致になる例</h3><ul>'+''.join('<li><a href="'+E(HUB+'#'+k)+'">'+E(comp[k]['label'])+'</a>：'+
          E(model['questions'][comp[k]['a']]['title'])+'＝'+E(STATUS[model['questions'][comp[k]['a']]['statuses'][sid]])+'／'+
          E(model['questions'][comp[k]['b']]['title'])+'＝'+E(STATUS[model['questions'][comp[k]['b']]['statuses'][sid]])+'</li>' for k in differences[:2])+'</ul>')
    if combos:out.append('<h3>個別条件の候補が同じ店に重なる組み合わせ</h3><ul>'+''.join('<li><a href="'+E(HUB+'#'+k)+'">'+E(comp[k]['label'])+'</a></li>' for k in combos[:3])+'</ul><p>同時利用・同じ日時の受付は未確認です。</p>')
    if not differences and not combos:out.append('<p>この比較範囲では上記の差・重なりは確認できていません。利用不可とは限りません。</p>')
    out.append('<p><a href="'+E(HUB)+'">全目的の条件差・組み合わせを比較</a></p></section>')
    return ''.join(out)

def hub_html(model,p,price_groups,page,close):
    qs=model['questions'];s=model['stats'];stores=model['stores']
    content=page(HUB_LABEL)+['<p>選定'+str(s['stores'])+'店舗の'+str(s['purpose_count'])+'目的を条件別に比較。評価基準日 '+E(model['evaluation_date'])+'。'+E(SCOPE_TEXT)+'</p>',
       '<p><a href="'+DATA+'">条件差・地域別の独自集計（JSON）</a> ／ <a href="facility-search.html">店舗・目的検索</a> ／ <a href="method-current.html">判定方法</a></p>',
       '<h2>任意の2目的を比較</h2><p>2つの目的の判定を同じ選定店舗について比較します。同時利用可否の判定ではありません。</p><form id="decision-form"><label for="decision-a">目的A</label> <select id="decision-a">'+''.join('<option value="'+E(q)+'">'+E(qs[q]['title'])+'</option>' for q in model['purpose_ids'])+'</select> <label for="decision-b">目的B</label> <select id="decision-b">'+''.join('<option value="'+E(q)+'"'+(' selected' if q=='own-wood' else '')+'>'+E(qs[q]['title'])+'</option>' for q in model['purpose_ids'])+'</select> <label for="decision-pref">調査対象地域</label> <select id="decision-pref"><option value="">全選定店舗</option>'+''.join('<option value="'+E(code)+'">'+E(name)+'</option>' for code,name in sorted({(v['prefecture_code'],v['prefecture']) for v in stores.values()}))+'</select> <button>比較する</button></form><div id="decision-result" aria-live="polite"></div><noscript>JavaScriptが無効でも、下の比較結果をご覧いただけます。</noscript><script defer src="facility-decision.js"></script>',
       '<h2>地域別の比較候補</h2><p>都道府県×目的のうち2店以上の条件根拠付き候補がある組 '+str(s['prefecture_comparable_groups'])+'、市区町村×目的で2店以上の組 '+str(s['municipality_comparable_groups'])+'。全店舗を網羅した地域統計ではありません。</p><ul>'+''.join('<li>'+link(q,qs[q]['title'])+'：複数候補地域 '+str(sum(len(r['positive_store_ids'])>=2 for r in qs[q]['prefectures']))+'組</li>' for q in model['purpose_ids'] if any(len(r['positive_store_ids'])>=2 for r in qs[q]['prefectures']))+'</ul>']
    # Source-level examples for the aggregate guide. Link exact rules and
    # affected locations, so a machine reader need not infer a condition from
    # a count or directory link. Do not extend shared policy to an entire chain.
    from tools.quality_consolidation import source_rules
    from tools.practical_insights import claim_anchor
    rules={r['id']:r for r in p['rules']}
    sources={r['id']:r for r in p['sources']}
    out=['<section id="decision-source-examples"><h2>条件変更の根拠を確認する例</h2><p>同じ選定店舗に対し、登録目的ごとの一次手段の判定と根拠を示します。掲載時の条件を現在の受付と同一視しません。</p><ul>']
    for q in ('wood-10','own-wood','drill-2n','drill-4n','workroom-purchased','workroom-own'):
        rows=[r for r in p['results'] if r['scenario_id']==q and r['status'] in QUALIFIED|{'condition_excluded'}]
        hit=next((r for r in rows if any(v['kind']=='primary' and v['status']==r['status'] and v.get('rule_ids') for v in r['routes'])),None)
        if not hit:continue
        route=next(v for v in hit['routes'] if v['kind']=='primary' and v['status']==hit['status'] and v.get('rule_ids'))
        sid=hit['store_id'];name=stores[sid]['official_name']
        out.append('<li><strong>'+E(qs[q]['title'])+'</strong>：<a href="store-'+E(sid.replace(':','-'))+'.html#'+claim_anchor(q)+'">'+E(name)+'</a>、'+E(STATUS[hit['status']])+'。'+source_rules(route,rules,sources)+'</li>')
    out.append('</ul></section>');content.append(''.join(out))
    categories=defaultdict(list)
    for q,v in qs.items():categories[v['category']].append(q)
    content.append('<h2>利用目的の選択ガイド</h2><p>目的を選ぶと、判定内訳・根拠・地域差・関連する別条件を確認できます。</p><div class="cards">'+''.join(
        '<div class="card"><h3>'+E(category)+'</h3><ul>'+''.join('<li>'+link(q,qs[q]['title'])+'</li>' for q in ids)+'</ul></div>' for category,ids in categories.items())+'</div>')
    for kind,title in [('contrast','条件変更による比較'),('combination','複数目的の個別条件が重なる比較')]:
        content.append('<h2>'+title+'</h2>')
        for c in model['comparisons']:
            if c['kind']!=kind:continue
            a,b=c['a'],c['b']
            content.append('<section id="'+E(c['id'])+'"><h3>'+E(c['label'])+'</h3><p>A：'+link(a,qs[a]['title'])+'（'+E(qs[a]['condition'])+'）<br>B：'+link(b,qs[b]['title'])+'（'+E(qs[b]['condition'])+'）</p><p>選定'+str(c['sample_count'])+'店舗中、両方の個別条件に根拠がある候補 '+str(c['both_candidate'])+'店、Aのみ '+str(c['a_only_candidate'])+'店、Bのみ '+str(c['b_only_candidate'])+'店、両方とも条件根拠付き候補ではない '+str(c['neither_candidate'])+'店。'+E(c['scope'])+' 一方のみ・両方候補外は利用不可を意味しません。</p>')
            content.append('<div class="decision-scroll"><table><caption>'+E(c['label'])+'：Aの判定（行）×Bの判定（列）</caption><thead><tr><th scope="col">A＼B</th>'+''.join('<th scope="col">'+E(GROUP_LABEL[y])+'</th>' for y in GROUPS)+'</tr></thead><tbody>'+''.join('<tr><th scope="row">'+E(GROUP_LABEL[x])+'</th>'+''.join('<td>'+str(c['transition_counts'][x+':'+y])+'店</td>' for y in GROUPS)+'</tr>' for x in GROUPS)+'</tbody></table></div>')
            # Browse the meaningful transitions, with exact per-store results linked.
            for x,y in [('candidate','candidate'),('candidate','excluded'),('excluded','candidate'),('candidate','lead'),('candidate','unknown'),('unknown','candidate'),('lead','candidate')]:
                ids=c['transition_store_ids'][x+':'+y]
                if not ids:continue
                content.append('<details><summary>A：'+E(GROUP_LABEL[x])+'／B：'+E(GROUP_LABEL[y])+'（'+str(len(ids))+'店・例）</summary><ul>'+''.join('<li>'+slink(sid,stores)+'：A '+E(STATUS[qs[a]['statuses'][sid]])+'／B '+E(STATUS[qs[b]['statuses'][sid]])+'</li>' for sid in ids[:6])+'</ul>'+('<p>全'+str(len(ids))+'店は上の比較フォームまたは<a href="'+E(DATA)+'">判定データ</a>で確認できます。</p>' if len(ids)>6 else '')+'</details>')
            content.append('</section>')
    content.append('<h2>条件を揃えた料金比較</h2><p>同一の公開条件・料金単位に限った参考例。実際の支払総額や最安店を保証しません。</p><ul>')
    for q,info in p['scenarios'].items():
        pc=info.get('price_comparison')
        if pc:content.append('<li>'+link(q,qs[q]['title'])+'：'+E(pc['comparison_label'])+' '+str(pc['difference_yen'])+'円。'+E(pc['caveat'])+'</li>')
    content.append('</ul><p><a href="facility-price-label-comparison.html">地域別の公開料金区分比較（'+str(len(price_groups))+'組）・料金例と根拠</a>。単位・追加費用が異なる料金を混ぜません。</p>')
    return close(content)

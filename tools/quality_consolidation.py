"""Editorial consolidation of the 59 remaining similar search landing pages.

Individual source pages and every existing anchor remain available. Primary
comparison destinations actually contain the scoped records and are linked
before the individual detail. This is not a canonical redirect or a change
to the source data, and does not imply search-engine indexing approval.
"""
from collections import Counter,defaultdict
from tools.build_purpose_analysis import E,QUALIFIED,DETAIL_SCOPES
from tools.decision_quality import LABELS,FIELDS,axis,normalize
from tools.legacy_quality import src_link
from tools.practical_insights import field_anchor

KOHNAN_IDS='100 124 144 147 149 151 152 154 158 168 169 180 201 204 215 286 289 341 345 353 36 361 389 48 52 75 76 78 806 807 85'.split()
DCM_IDS='01_0281 01_0305 03_0137 03_3003 03_3004'.split()
STORE_GROUPS={
 'facility-kohnan-local-choice.html':('コーナン31選定店舗のペット窓口・設備・受付条件比較',['kohnan:'+i for i in KOHNAN_IDS]),
 'facility-dcm-local-choice.html':('DCM5選定店舗の証明写真・DIY講座・ペット窓口の使い分け',['dcm:'+i for i in DCM_IDS]),
}
PURPOSE_GROUPS={
 'facility-workshop-plan.html':('木材加工・工具レンタル・工作室の使い分け',['wood-10','drill-2n','workroom-purchased']),
 'facility-laser-choice.html':('レーザー加工の持参材・時間貸し・スタッフ依頼の違い',['laser-own-self','laser-staff']),
 'facility-tire-choice.html':('タイヤ交換と新品持込15インチ4本の料金・受付条件',['tire-carry15']),
}
PET_IDS=['hotel_8_nights','hotel_cat','hotel_first_no_trial','hotel_large_dog','hotel_new_online']

# Prefer material operational facts, not provider names or phone numbers.
# Store identity/body are not used as a proxy for a differentiating claim.
RELEVANT={'pet_grooming','pet_hotel','pet_temporary_care','pet_self_wash','bike_share','truck_rental','online_order_pickup','online_reservation','certificate_photo','diy_class','welfare_support_department','wood_cut','self_workshop'}
DISPLAY={**LABELS,'pet_self_wash':'セルフウォッシュ','online_order_pickup':'ネット注文・店舗受取','welfare_support_department':'福祉用具窓口','wood_cut':'木材カット','self_workshop':'工作室','online_reservation':'ネット注文・店舗受取'}
FIELD_ORDER=('fee','service_hours','eligible_user','reservation','quantities','equipment','carry_in','prohibited','purchase_condition')
def hlink(path,label):return '<a href="'+E(path)+'">'+E(label)+'</a>'
def refs(v,sources):
    return src_link(v,sources)
def table_start(headers):
    return '<div style="overflow-x:auto"><table><thead><tr>'+''.join('<th scope="col">'+E(x)+'</th>' for x in headers)+'</tr></thead><tbody>'
def row(cells):return '<tr>'+''.join('<td>'+x+'</td>' for x in cells)+'</tr>'
END='</tbody></table></div>'
def local_facts(sid,matrices):
    result=[]
    for r in matrices[sid]:
        svc=r['service_id']
        if svc not in RELEVANT:continue
        for f in FIELD_ORDER:
            vs=[v for v in r['fields'].get(f,[]) if v['scope'] in DETAIL_SCOPES and v.get('source_url') and len(v['value'])<=300]
            for v in vs:
                text=v['value']
                if len(text)<8 or text in ('有料との店舗公式案内。個店の具体額は未確認。','有料','無料'):continue
                if f=='service_hours' and '電話' in text and not any(x in text for x in ('掲載休日','定休日','受付','営業時間')):continue
                result.append((svc,f,v))
    return result

def store_guide(ids,matrices,stores,sdata,storefile,sources,annotation):
    # One shared decision table, scoped to these selected locations only.
    # Preserve detailed citations and link to the exact local evidence anchor.
    facts={i:local_facts(i,matrices) for i in ids}
    freq=Counter()
    for sid,values in facts.items():
        freq.update(set((svc,f,normalize(v['value']).replace(normalize(stores[sid]['official_name']),'')) for svc,f,v in values))
    out=['<p>ここでは、選定'+str(len(ids))+'店舗の公開資料にある具体的な利用条件を、地域と目的ごとに比較します。条件の記載範囲は個店・特定窓口に限定。全国の提供状況、品質の優劣、空き・予約成立を示しません。</p>',
         '<p>ペットの宿泊料金と美容料金、施設本体と専門窓口の営業時間、シェアサイクルの設定収容枠と現在の空車は異なる指標です。同じ条件区分の値を選んで比較してください。</p>']
    by=defaultdict(list)
    for sid in ids:by[stores[sid]['prefecture']].append(sid)
    n=0
    for pref,sids in sorted(by.items()):
        out.append('<section><h2>'+E(pref)+'の選定店舗</h2>'+table_start(['店舗・所在地','目的・比較条件','個店資料の内容と出典']))
        for sid in sorted(sids,key=lambda i:stores[i]['municipality']):
            st=stores[sid]
            ranked=sorted(facts[sid],key=lambda x:(freq[(x[0],x[1],normalize(x[2]['value']).replace(normalize(st['official_name']),''))],x[1] not in ('fee','service_hours','eligible_user','reservation','quantities'), FIELD_ORDER.index(x[1]),len(x[2]['value'])))
            picked=[];seen=set()
            for svc,f,v in ranked:
                if (svc,f) in seen:continue
                seen.add((svc,f));picked.append((svc,f,v))
                if len(picked)>=4:break
            if not picked:raise ValueError('No actual local facts for '+sid)
            n+=len(picked)
            out.append('<tr id="compare-'+E(sid.replace(':','-'))+'"><th scope="row">'+hlink(storefile(sid),st['official_name'])+'<br><small>'+E(st['municipality'])+'</small></th><td colspan="2"><dl>')
            for svc,f,v in picked:
                label=sdata[sid]['listings'].get(svc,{}).get('label',DISPLAY.get(svc,svc))
                record=next(r for r in matrices[sid] if r['service_id']==svc)
                out.append('<dt>'+E(label+'・'+FIELDS[f])+'</dt><dd>'+E(v['value'])+' '+ ' / '.join(annotation(record,[v]))+' ｜ '+hlink(storefile(sid)+'#'+field_anchor(svc,f),'個店根拠')+'</dd>')
            out.append('</dl></td></tr>')
        out.append(END+'</section>')
    # Add directly comparable same-axis ranges using only unequivocal values.
    same=defaultdict(dict)
    for sid,values in facts.items():
        for svc,f,v in values:
            a=axis(f,v['value'])
            if not a:continue
            key=(svc,f,a[0]);same[key].setdefault(sid,{}).setdefault(a[1],v)
    out.append('<section><h2>同じ比較区分で記載が異なる例</h2><p>以下は同じサービス・条件区分の掲載値の違いです。全条件が一致したサービスや支払総額の順位ではありません。</p>')
    groups=0
    for (svc,f,typ),records in sorted(same.items()):
        clean={sid:next(iter(v.items())) for sid,v in records.items() if len(v)==1}
        if len(clean)<2 or len({value for value,v in clean.values()})<2:continue
        groups+=1
        label=DISPLAY.get(svc,svc)+'・'+({'holiday':'公開休日','hours':'掲載窓口時間','capacity':'収容枠','vehicle-duration':'貸出時間','photo-hours':'写真機時間'}.get(typ,typ.removeprefix('fee:')))
        out.append('<h3>'+E(label)+'</h3><ul>')
        for sid,(value,v) in sorted(clean.items(),key=lambda x:(stores[x[0]]['prefecture'],stores[x[0]]['official_name'])):
            out.append('<li>'+hlink('#compare-'+sid.replace(':','-'),stores[sid]['official_name'])+'：'+E(value)+' '+refs(v,sources)+'</li>')
        out.append('</ul>')
    if not groups:out.append('<p>上記の異なる目的・設備例を比較できます。統一できる料金・時間区分の差を断定しません。</p>')
    out.append('</section>')
    return out,{'locations':len(ids),'local_examples':n,'comparable_groups':groups}

def source_rules(method,rules,sources):
    ret=[]
    for k in method.get('rule_ids',[]):
        r=rules[k]
        urls=' '.join(src_link({'source_id':u},sources) for u in r['evidence_ids'])
        scope='個店限定' if r['scope']=='store_specific' else '該当する掲載サービス・制度の範囲'
        ret.append(E(r['summary'])+'（'+scope+'） '+urls)
    return '<br>'.join(ret)

def scenario_guide(p,ids,expanded,storefile,sources,detail):
    rules={r['id']:r for r in p['rules']};sc=p['scenarios']
    results=defaultdict(dict)
    for r in p['results']:
        if r['scenario_id'] in expanded:results[r['scenario_id']][r['store_id']]=r
    out=['<p>選定157店舗の2026年12月26日時点の目的別判定・公開根拠に基づき、異なる方法と条件を一つの比較表で整理。掲載のみ・共通制度・根拠不足と条件根拠付きの候補を混同しません。</p>']
    if 'laser-own-self' in expanded:
        out.append('<p><strong>2027年1月以降は当面休止：</strong> ドイト西新井店の時間貸し・スタッフ加工の再開時期は別確認。以下は2026年12月時点の案内に限定します。</p>')
    elif 'tire-carry15' in expanded:
        out.append('<p>新品15インチの持込4本は一般タイヤ交換・他のサイズ・中古タイヤとは別条件です。対象条件に合う公開料金例を同じ単位で比較し、作業予約や追加費用を保証しません。</p>')
    else:
        out.append('<p>購入した材料をスタッフに切ってもらう、店内で自分で加工する、工具を持ち帰って使う、加工済み材料を運ぶという別々の方法です。候補の重なりは同時・同日利用の保証ではありません。</p>')
    out.append(table_start(['利用方法・条件','条件根拠付き候補','明示不一致','詳細判定']))
    for q in expanded:
        ct=Counter(r['status'] for r in results[q].values())
        out.append(row([E(sc[q]['definition']['title']),str(sum(ct[k] for k in QUALIFIED))+'店',str(ct['condition_excluded'])+'店',hlink('purpose-'+q+'.html','根拠と店舗別判定')]))
    out.append(END)
    for q in expanded:
        d=sc[q]['definition']
        out.append('<section id="'+E(q)+'"><h2>'+E(d['title'])+'</h2><p>'+E(d['condition'])+'</p>')
        for method in d['methods']:
            if method['kind']!='primary':continue
            out.append('<h3>'+E(method['title'])+'</h3><p>'+E(method['reason'])+'。'+source_rules(method,rules,sources)+'</p>')
            pe=method.get('price_example')
            if pe:out.append('<p>掲載料金例：'+E(str(pe['yen'])+'円・'+pe['unit']+'。'+pe['formula']+'。'+pe['scope'])+'</p>')
        # Actual named examples from the same evaluated condition / primary
        # route. No substitute, unsupported listing, or other region is silently
        # promoted to a confirmed result.
        from tools.practical_insights import claim_anchor
        examples=[]
        for chain in ('dcm','kohnan'):
            for wanted in (QUALIFIED,{'condition_excluded'}):
                hit=next((r for r in results[q].values() if r['chain']==chain and r['status'] in wanted and any(route['kind']=='primary' and route['status']==r['status'] and route.get('rule_ids') for route in r['routes'])),None)
                if not hit:continue
                rt=next(v for v in hit['routes'] if v['kind']=='primary' and v['status']==hit['status'] and v.get('rule_ids'))
                examples.append((hit,rt))
        if examples:
            out.append('<h3>この条件の個店判定例</h3><ul>')
            from tools.build_purpose_analysis import STATUS
            for hit,rt in examples:
                sid=hit['store_id'];st=p['stores'][sid]
                out.append('<li>'+hlink(storefile(sid)+'#'+claim_anchor(q),st['official_name'])+'（'+E(st['prefecture'])+'）：'+E(STATUS[hit['status']])+'。'+source_rules(rt,rules,sources)+'</li>')
            out.append('</ul><p>判定例であり最寄り・最安・予約確約ではありません。</p>')
        out.append('<p>'+hlink('purpose-'+q+'.html','個別の判定・全対象店舗・根拠')+'</p></section>')
    if 'tire-carry15' in expanded:
        out.append('<section><h2>新品持込・純正15インチ4本の実在公開料金例</h2>'+table_start(['対象店舗','4本の掲載料金','料金範囲・出典']))
        for r in sorted(detail['tire_price_examples'],key=lambda r:r['yen']):
            out.append(row([hlink(storefile(r['store_id']),p['stores'][r['store_id']]['official_name']),E(str(r['yen'])+'円（税込）'),E(r['included']+'。'+r['limitations'])+' '+refs(r,sources)]))
        out.append(END+'</section>')
    return out

def apply(out,candidates,p,detail,matrices,stores,sdata,sources,annotation,storefile,page,close,head,write,include_expansion100):
    mapping={};stats={};new=[]
    def emit(path,title,parts):
        write(out,path,head(close(page(title)+parts),path,title+'。選定店舗・具体条件・根拠を区別して比較。',True))
        new.append(path)
    for path,(title,ids) in STORE_GROUPS.items():
        parts,st=store_guide(ids,matrices,stores,sdata,storefile,sources,annotation)
        emit(path,title,parts);stats[path]=st
        for sid in ids:mapping[storefile(sid)]=(path+'#compare-'+sid.replace(':','-'),title)
    ex={
     'facility-workshop-plan.html':['wood-10','own-wood','workroom-purchased','workroom-own','drill-2n','drill-4n','wood-transport'],
     'facility-laser-choice.html':['laser-own-self','laser-staff'],
     'facility-tire-choice.html':['tire-general','tire-carry15','tire-used'],
    }
    for path,(title,ids) in PURPOSE_GROUPS.items():
        emit(path,title,scenario_guide(p,ids,ex[path],storefile,sources,detail))
        for q in ids:mapping['purpose-'+q+'.html']=(path+'#'+q,title)
    pet='expansion100-pet-hotel-conditions.html'
    if not include_expansion100:
        pet='facility-pet-hotel-choice.html';parts=['<p>DCM・コーナンの選定157店舗について、動物の対象、初回予約、連泊、管理条件を別々に判定します。根拠不足は不適合ではありません。</p>']
        for q in PET_IDS:
            question=p['condition_questions'][q];parts.append('<section id="'+q+'"><h2>'+E(question['title'])+'</h2><ul>')
            for r in question['results']:
                if not r['evidence']:continue
                for v in r['evidence']:
                    parts.append('<li>'+hlink(storefile(r['store_id']),stores[r['store_id']]['official_name'])+'：'+E(v['reason'])+' '+refs(v,sources)+'</li>')
            parts.append('</ul><p>'+hlink('purpose-'+q.replace('_','-')+'.html','判定・対象範囲')+'</p></section>')
        emit(pet,'ペットホテルの動物・予約・宿泊条件の違い',parts)
    for q in PET_IDS:mapping['purpose-'+q.replace('_','-')+'.html']=(pet+'#'+q,'ペットホテルの動物・予約・宿泊条件比較')
    # Expanded comparison guides are produced by the existing focused tables.
    if include_expansion100:
        from tools.expansion100_focus import GROUPS,guide_path,group_anchor
        for group in GROUPS:
            title,ids,_,_=group
            path=guide_path(group)
            for sid in ids:mapping['expansion100-store-'+sid+'.html']=(path+'#'+group_anchor(group),title)
    # No speculative hold: a concrete destination with the referenced anchor
    # is required. Keep all old URLs and anchors and add a primary route.
    for origin,(target,title) in mapping.items():
        f=out/origin;dest,_,anchor=target.partition('#')
        if not f.is_file() or not (out/dest).is_file():raise ValueError((origin,target))
        if anchor and ('id="'+E(anchor)+'"') not in (out/dest).read_text():raise ValueError((origin,target,'anchor missing'))
        body=f.read_text()
        card='<section class="comparison-overview" id="primary-comparison"><h2>条件の比較一覧</h2><p>'+hlink(target,title)+'。個別の根拠・対象条件はこのページで引き続き参照できます。</p></section>'
        write(out,origin,body.replace('</h1>','</h1>'+card,1))
    # Top-level discoverability. These are primary comparisons, not duplicate
    # thin landing variants. New guides remain noindex in preview.
    guidepaths=list(dict.fromkeys(new+[v[0].split('#')[0] for v in mapping.values()]))
    cards='<section><h2>目的・条件の比較ガイド</h2><ul>'+''.join('<li>'+hlink(path,next((v[1] for v in mapping.values() if v[0].split('#')[0]==path),path))+'</li>' for path in guidepaths)+'</ul></section>'
    for path in ('index.html','facility-search.html'):
        write(out,path,(out/path).read_text().replace('</h1>','</h1>'+cards,1))
    return sorted((set(candidates)-set(mapping))|set(new)),mapping,stats,new

"""Decision-first comparative summaries for previously similar legacy pages."""
from collections import Counter,defaultdict
from tools.build_purpose_analysis import E,QUALIFIED,DETAIL_SCOPES

def src_link(v,source_by_id):
    r=source_by_id.get(v.get('source_id'),{})
    u=v.get('source_url') or r.get('url','')
    if not u:return ''
    return '<a href="'+E(u)+'" rel="nofollow">参照根拠 '+E(v.get('checked_jst') or r.get('checked_jst',''))+'</a>'

def duration_table(p,source_by_id,storefile):
    rs=defaultdict(dict)
    for r in p['results']:
        if r['scenario_id'] in ('drill-2n','drill-4n'):rs[r['store_id']][r['scenario_id']]=r
    both=short_only=explicit=0;by=defaultdict(Counter)
    for sid,a in rs.items():
        short=a['drill-2n']['status'];long=a['drill-4n']['status']
        both+=short in QUALIFIED and long in QUALIFIED
        short_only+=short in QUALIFIED and long not in QUALIFIED
        explicit+=short in QUALIFIED and long=='condition_excluded'
        by[p['stores'][sid]['chain_key']][(short,long)]+=1
    out=['<section id="duration-comparison"><h2>2泊3日と4泊5日では何が変わるか</h2><p>同じ選定157店舗・同じ評価基準日に、二つの期間を別々に判定。両方に条件根拠 '+str(both)+'店、短期だけに条件根拠 '+str(short_only)+'店（うち長期に明示不一致 '+str(explicit)+'店）。長期側の根拠なしを利用不可とは扱いません。</p><table><thead><tr><th>企業</th><th>両期間条件根拠</th><th>短期候補・長期明示不一致</th><th>短期候補・長期その他</th></tr></thead><tbody>']
    for chain,ct in sorted(by.items()):
        n1=sum(n for (x,y),n in ct.items() if x in QUALIFIED and y in QUALIFIED)
        n2=sum(n for (x,y),n in ct.items() if x in QUALIFIED and y=='condition_excluded')
        n3=sum(n for (x,y),n in ct.items() if x in QUALIFIED and y not in QUALIFIED and y!='condition_excluded')
        out.append('<tr><th scope="row">'+('DCM' if chain=='dcm' else 'コーナン')+'</th><td>'+str(n1)+'</td><td>'+str(n2)+'</td><td>'+str(n3)+'</td></tr>')
    out.append('</tbody></table><h3>期間を延ばす場合の根拠</h3><ul>')
    rules={r['id']:r for r in p['rules']};seen=set()
    for sid,a in rs.items():
        long=a['drill-4n']
        if long['status'] not in QUALIFIED|{'condition_excluded'}:continue
        key=(long['chain'],long['status'])
        if key in seen:continue
        seen.add(key)
        for route in long['routes']:
            if route['kind']!='primary' or route['status']!=long['status']:continue
            for rid in route['rule_ids']:
                rule=rules[rid]
                out.append('<li><a href="'+E(storefile(sid))+'">'+E(p['stores'][sid]['official_name'])+'</a>：'+E(rule['summary'])+' '+ ' / '.join(src_link({'source_id':x},source_by_id) for x in rule['evidence_ids'])+'</li>')
    out.append('</ul><p><a href="purpose-drill-4n.html">4泊5日だけの詳しい根拠</a>。料金例は本体・ヘッドの条件により異なり、機種・在庫・延長の確約ではありません。</p></section>')
    return ''.join(out)

def course_table(matrices,stores,source_by_id,storefile):
    rows=[]
    for sid,ms in matrices.items():
        for row in ms:
            if row['service_id']!='diy_class':continue
            fees=[v for v in row['fields'].get('fee',[]) if v['scope'] in DETAIL_SCOPES and '2027年1月' in v['value']]
            for v in fees:
                rows.append((sid,v))
    if not rows:return ''
    out=['<section><h2>2027年1月の公開DIY講座例・店舗別比較</h2><p>講座ごとに開催日・制作物・材料・料金が異なります。同じ講座の価格差ではなく、参加したい制作物と予定に合わせた比較です。開催枠・変更は個店公式の案内をご確認ください。</p><ul>']
    for sid,v in rows:
        out.append('<li><a href="'+E(storefile(sid))+'#'+E(sid+'--diy_class')+'">'+E(stores[sid]['official_name'])+'</a>：'+E(v['value'])+' '+src_link(v,source_by_id)+'</li>')
    out.append('</ul></section>')
    return ''.join(out)

def pit_table(p,source_by_id,storefile,sid=None):
    routes=p.get('tire_delivery_routes',{}).get('stores',{})
    if not routes or sid is not None and sid not in routes:return ''
    out=['<section><h2>楽天Car直送・交換経路の個店受付条件</h2><p>楽天市場の対象タイヤ直送と交換予約に限る掲載条件。一般の持込作業・AUTO IN通常の受付とは区別します。表示する扁平率・サイズ・受付枠は個店経路の登録情報です。</p>']
    if sid:
        r=routes[sid]
        out.append('<p><strong>当店の掲載条件：</strong>扁平率'+str(r['aspect_ratio_max'])+'まで、'+E('・'.join(r['listed_sizes']))+'インチ、受付 '+E(r['platform_hours'])+'。'+src_link(r,source_by_id)+'。<a href="purpose-tire-general.html#pit-route-comparison">同経路の他店比較</a></p></section>')
        return ''.join(out)
    out.append('<div id="pit-route-comparison" style="overflow-x:auto"><table><thead><tr><th>個店</th><th>扁平率上限</th><th>サイズ</th><th>掲載受付時間</th><th>公開下限例</th><th>出典</th></tr></thead><tbody>')
    for key,r in routes.items():
        out.append('<tr><th scope="row"><a href="'+E(storefile(key))+'">'+E(p['stores'][key]['official_name'])+'</a></th><td>'+str(r['aspect_ratio_max'])+'</td><td>'+E('・'.join(r['listed_sizes']))+'インチ</td><td>'+E(r['platform_hours'])+'</td><td>'+str(r['minimum_example_four_yen'])+'円（4本の例）</td><td>'+src_link(r,source_by_id)+'</td></tr>')
    out.append('</tbody></table></div><p>タイヤ本体・送料、車種追加費用は別。バルブ・廃タイヤ各4本の掲載下限の仮算定で、総額や予約成立を保証しません。</p></section>');return ''.join(out)

def port_table(detail,matrices,stores,source_by_id,storefile,sid=None):
    ports=detail.get('port_workshop_review',{}).get('ports',{})
    records=[]
    for k,r in ports.items():
        operator,storeid=k.split(':',1)
        if sid is not None and storeid!=sid:continue
        if storeid not in stores:continue
        op='ドコモ・バイクシェア／NOLL' if operator=='noll' else 'HELLO CYCLING' if operator=='hello' else None
        if not op:continue
        evidence=next((v for row in matrices[storeid] if row['service_id']=='bike_share' for v in row['fields'].get('quantities',[]) if v['scope'] in DETAIL_SCOPES and str(r['port_id']) in v['value'] and v.get('source_url')),None)
        if evidence:records.append((storeid,op,r,evidence))
    if not records:return ''
    out=['<section'+(' id="port-capacity-comparison"' if sid is None else '')+'><h2>自転車シェアの公開ポート収容枠</h2><p>公開時点の設定上限であり、空車や返却可能台数・貸出料金・現在営業を示すものではありません。運営サービスごとに区別します。</p><ul>']
    for st,op,r,v in records:
        out.append('<li><a href="'+E(storefile(st))+'">'+E(stores[st]['official_name'])+'</a>｜'+E(op)+'、収容'+str(r['capacity'])+'台（'+E(r['dataset_time'])+'）。'+src_link(v,source_by_id)+'</li>')
    out.append('</ul>')
    if sid is not None:out.append('<p><a href="purpose-bicycle-share.html#port-capacity-comparison">公開収容枠の運営者別・店舗比較</a></p>')
    out.append('</section>');return ''.join(out)

# Exact audit follow-up: individual pages remain reachable with all condition
# data, but the highly repetitive search landing variants do not qualify for
# a fresh indexability approval. Their specialized comparison destination
# now contains the actual source-backed differences.
REVIEW_HOLD={
 'dcm:03_3011':('purpose-culture-class.html#culture-class-comparison','カルチャー教室の開催内容・参加条件比較'),
 'dcm:03_3012':('purpose-culture-class.html#culture-class-comparison','カルチャー教室の開催内容・参加条件比較'),
 'dcm:02_4028':('purpose-tire-general.html#pit-route-comparison','楽天Car経路の扁平率・受付時間の比較'),
 'dcm:02_4063':('purpose-tire-general.html#pit-route-comparison','楽天Car経路の扁平率・受付時間の比較'),
 'dcm:02_4562':('purpose-tire-general.html#pit-route-comparison','楽天Car経路の扁平率・受付時間の比較'),
 'kohnan:101':('purpose-bicycle-share.html#port-capacity-comparison','同一運営者の自転車シェア収容枠比較'),
 'kohnan:166':('purpose-bicycle-share.html#port-capacity-comparison','同一運営者の自転車シェア収容枠比較'),
 'kohnan:234':('purpose-pet-overnight.html','ペットホテルの個店条件・他店比較'),
 'kohnan:310':('purpose-pet-short.html','短時間預かりの個店条件・他店比較'),
}

def compact_method_lists(section,stores):
    """Replace repeated generic per-store prose with precise status links.

    Only the generated long comparison lists are shortened. Distinct method
    conditions and distinct specific evidence examples remain. Every store's
    full claim and service evidence stays linked; no location is discarded.
    """
    import re
    pattern=re.compile(r'(<details><summary>)(\d+)店の根拠・比較候補(</summary><ul>)(.*?)(</ul></details>)',re.S)
    stats=Counter()
    def transform(m):
        if int(m[2])<12:return m[0]
        items=re.findall(r'<li>.*?</li>',m[4],re.S)
        if not items:return m[0]
        new=[];seen=set();grouped=defaultdict(list)
        for item in items:
            # Never remove or break an existing named anchor.
            if re.search(r'\bid=',item):new.append(item);continue
            match=re.search(r'<a href="facility-purpose-store-matrix\.html#([^"]+)">店舗の目的別比較</a>',item)
            if not match or match[1] not in stores:new.append(item);continue
            sid=match[1];st=stores[sid]
            prefix=item[:match.start()]
            sm=re.search(r'：([^<]{1,70})。[^<]*$',prefix)
            service=re.search(r'<a href="(facility-store-specific-conditions\.html#[^"]+)">([^<]*)</a>',item)
            if not sm:new.append(item);continue
            status=sm[1]
            detail=service[2] if service else ''
            # A new specific factual text gets one complete example; generic
            # boilerplate and its repetitions use a concise local link.
            specific=detail.startswith('個店条件：') and len(detail)>15
            if specific and detail not in seen:
                seen.add(detail);new.append(item);continue
            link='<a href="facility-purpose-store-matrix.html#'+E(sid)+'">'+E(st['official_name'])+'</a>（'+E(st['municipality'])+'）'
            if service:link+=' <a href="'+E(service[1])+'">根拠</a>'
            grouped[(st['prefecture'],status)].append(link)
            stats['compacted_rows']+=1
        for (pre,status),ls in sorted(grouped.items()):
            new.append('<li><strong>'+E(pre)+'・'+E(status)+'</strong>：'+' ／ '.join(ls)+'</li>')
        stats['compacted_method_lists']+=1
        return m[1]+m[2]+'店の判定・個店根拠'+m[3]+''.join(new)+m[5]
    return pattern.sub(transform,section),stats

def culture_table(matrices,stores,source_by_id,storefile):
    rows=[]
    for sid,ms in matrices.items():
        for row in ms:
            if row['service_id']!='culture_class':continue
            # Distinguish the actual classes/medium rather than equating
            # different ceramic, glass and balloon course fees.
            selected=[]
            for field in ('fee','service_hours','quantities','eligible_user'):
                vals=[v for v in row['fields'].get(field,[]) if v['scope'] in DETAIL_SCOPES and v.get('source_url') and len(v['value'])<=180]
                if vals:selected.append((field,vals[0]))
            if selected:rows.append((sid,selected))
    if not rows:return ''
    label={'fee':'料金例','service_hours':'開催枠','quantities':'時間・人数','eligible_user':'参加条件'}
    out=['<section id="culture-class-comparison"><h2>カルチャー教室の個店別利用条件</h2><p>教室の内容・対象・開催枠の異なる事例です。同じ講座の優劣や価格差は断定しません。</p><ul>']
    for sid,vals in rows:
        out.append('<li><a href="'+E(storefile(sid))+'#'+E(sid+'--culture_class')+'">'+E(stores[sid]['official_name'])+'</a><ul>')
        for field,v in vals:
            out.append('<li>'+E(label[field])+'：'+E(v['value'])+' '+src_link(v,source_by_id)+'</li>')
        out.append('</ul></li>')
    out.append('</ul></section>')
    return ''.join(out)

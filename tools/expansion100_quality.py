"""Purpose-level analysis for source-specific dated price and class records.
Regional tariff examples and scheduled courses are compared together rather
than generating many near-identical evergreen store pages.
"""
from collections import defaultdict,Counter
import re
from tools.build_purpose_analysis import E
from tools.expansion100_topics import area,slug_label,clean_public,normalize
from tools.expansion100_decisions import DIRECT,POS

def service_link(targets,st,lab):return targets[st['id']].split('#')[0]+'#'+slug_label(st,lab)

def fuel_tariffs(stores):
    records=[]
    for s in stores:
        if s['brand']!='コメリ':continue
        for r in s['services'].get('灯油宅配受付',{}).get('fee',[]):
            if r['scope'] not in DIRECT or r['status'] not in POS:continue
            v=normalize(r['value'])
            z=re.search(r'郵便番号\s*(\d{3})-?(\d{4})',v)
            date=re.search(r'(20\d{2}/\d{1,2}/\d{1,2})からの価格',v)
            order=re.search(r'注文宅配\s*税込\s*(\d+)円\s*/\s*リットル',v)
            fixed=re.search(r'定期宅配\s*税込\s*(\d+)円\s*/\s*リットル',v)
            cans=re.search(r'ポリ缶\s*(\d+)缶',v)
            if not (z and date and order and cans):continue
            if not fixed and '定期宅配対象外' not in v:continue
            # Every comparison retains sampled postal code, date, tax, order
            # method and minimum amount. Never infer a municipality-wide value.
            records.append((s,r,z[1]+'-'+z[2],date[1],int(cans[1]),int(order[1]),int(fixed[1]) if fixed else None))
    # Reject conflicting rows for same store+sample+date+cans.
    by=defaultdict(list)
    for x in records:by[(x[0]['id'],x[2],x[3],x[4])].append(x)
    return [xs[0] for xs in by.values() if len({(x[5],x[6]) for x in xs})==1]

def fuel_markup(records,targets,refs):
    if not records:return ''
    out=['<section id="dated-fuel-comparison"><h2>灯油宅配の郵便番号別・同一掲載日料金比較</h2><p>公式エリア検索の郵便番号別価格表示だけを抽出しました。価格の適用日は掲載例ごとに明記し、注文宅配と定期宅配、注文単位の異なる例は別に比較します。給油日・地域・給油方法により実際の料金は変わります。</p>']
    groups=defaultdict(list)
    for x in records:groups[(x[3],x[4])].append(x)
    for (date,cans),xs in sorted(groups.items()):
        vals=[x[5] for x in xs];fix=[x[6] for x in xs if x[6] is not None]
        out.append('<h3>'+E(date)+'からの表示・ポリ缶'+str(cans)+'缶の掲載条件（'+str(len(xs))+'拠点・郵便番号例）</h3><p>注文宅配の公表税込単価 '+str(min(vals))+'〜'+str(max(vals))+'円/L（差 '+str(max(vals)-min(vals))+'円/L）。')
        if fix:out.append('定期宅配 '+str(min(fix))+'〜'+str(max(fix))+'円/L（定期宅配の表示がある'+str(len(fix))+'例のみ）。')
        out.append('各地域の給油日・申込条件を確認してください。</p><div style="overflow-x:auto"><table><thead><tr><th>申込店舗・対象郵便番号</th><th>注文宅配 円/L</th><th>定期宅配 円/L</th><th>根拠</th></tr></thead><tbody>')
        for s,r,zip_,_,_,o,f in sorted(xs,key=lambda x:(area(x[0]['address'])[0],x[2])):
            out.append('<tr><th scope="row"><a href="'+E(service_link(targets,s,'灯油宅配受付'))+'">'+E(s['name'])+'</a>｜'+E(zip_)+'</th><td>'+str(o)+'</td><td>'+('対象外と掲載' if f is None else str(f))+'</td><td>'+refs(r)+'</td></tr>')
        out.append('</tbody></table></div>')
    out.append('</section>')
    return ''.join(out)

def course_records(stores):
    res=[]
    for s in stores:
        if s['brand']!='PARTS CLUB':continue
        lab='ビーズ作家による講習会'
        for r in s['services'].get(lab,{}).get('fee',[]):
            if r['scope'] in DIRECT and r['status'] in POS and re.search(r'2027年1月の講習費',r['value']):
                res.append((s,lab,r));break
    return res

def course_markup(records,targets,refs):
    if not records:return ''
    out=['<section id="dated-course-comparison"><h2>2027年1月のビーズ講習会・店舗別掲載料金例</h2><p>同じ開催月の講習費と作品別材料費を比較します。作品、材料、講師、開催回が異なるので、材料費の差は同じ講習内容の価格差ではありません。開催回と空き枠は各店舗の公式案内で確認してください。</p><div style="overflow-x:auto"><table><thead><tr><th>開催店舗</th><th>当該月の料金例</th><th>根拠</th></tr></thead><tbody>']
    for s,lab,r in records:
        out.append('<tr><th scope="row"><a href="'+E(service_link(targets,s,lab))+'">'+E(s['name'])+'</a></th><td>'+E(clean_public(r['value']))+'</td><td>'+refs(r)+'</td></tr>')
    out.append('</tbody></table></div></section>');return ''.join(out)

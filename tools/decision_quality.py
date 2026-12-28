"""Decision-oriented comparisons using only cited, same-field observations."""
from collections import defaultdict, Counter
import re, unicodedata
from tools.build_purpose_analysis import E, QUALIFIED, DETAIL_SCOPES
from tools.legacy_quality import src_link
from tools.practical_insights import field_anchor

LABELS={'pet_grooming':'トリミング','pet_hotel':'ペットホテル','pet_temporary_care':'一時預かり','certificate_photo':'証明写真機','diy_class':'DIY教室','culture_class':'カルチャー教室','bike_share':'自転車シェア','truck_rental':'トラック貸出','online_order_pickup':'ネット注文・店舗受取'}
FIELDS={'fee':'料金区分','service_hours':'窓口時間・休日','quantities':'数量・時間','equipment':'設備','reservation':'予約方法','eligible_user':'対象・利用資格','carry_in':'持参条件','purchase_condition':'購入条件','prohibited':'制限'}
def normalize(v):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',v)).replace('～','〜').replace('~','〜')

def axis(field,v):
    """Comparable subtypes only: don't treat different tariff units as peers."""
    t=normalize(v)
    if field=='service_hours':
        m=re.search(r'掲載休日[:：]([^。]+)',t)
        if m:return ('holiday',m[1].strip('。'))
        m=re.search(r'(?:営業時間|窓口通常時間|店舗窓口|専門窓口営業時間)[:：]?(\d{1,2}:\d\d)(?:〜|-)(\d{1,2}:\d\d)',t)
        if m:return ('hours',m[1]+'〜'+m[2])
        if '証明写真機の営業時間24時間' in t:return ('photo-hours','24時間')
    if field=='fee':
        m=re.search(r'^([^：:]{2,35})[:：](\d[\d,]*)円\(税込、掲載された基本区分',t)
        if m:return ('fee:'+m[1],m[2]+'円')
    if field=='quantities':
        m=re.search(r'収容(?:枠|台数)?[：:]?(\d+)台',t)
        if m:return ('capacity',m[1]+'台')
        m=re.search(r'^(\d+)分表記',t)
        if m:return ('vehicle-duration',m[1]+'分')
    return None

class LegacyComparisons:
    def __init__(self,matrices,stores):
        self.stores=stores; self.index=defaultdict(dict); self.local=defaultdict(list)
        for sid,rows in matrices.items():
            for r in rows:
                for field in FIELDS:
                    for v in r['fields'].get(field,[]):
                        if v['scope'] not in DETAIL_SCOPES or not v.get('source_url'):continue
                        a=axis(field,v['value'])
                        if not a:continue
                        typ,value=a; key=(r['chain'],r['service_id'],field,typ)
                        self.index[key].setdefault(sid,{}).setdefault(value,v)
        for key,ss in self.index.items():
            for sid,values in ss.items():
                if len(values)==1:self.local[sid].append((key,next(iter(values.items()))))
    def markup(self,sid,storefile,source_by_id):
        st=self.stores[sid];result=[]
        for key,(val,v) in self.local[sid]:
            sides=[]
            for peer,values in self.index[key].items():
                if peer==sid or len(values)!=1:continue
                pv,p=next(iter(values.items()))
                if pv==val:continue
                same=self.stores[peer]['prefecture']==st['prefecture']
                sides.append((not same, self.stores[peer]['official_name'],peer,pv,p))
            if not sides:continue
            sides.sort();_,_,peer,pv,p=sides[0]
            result.append((sides[0][0],key,val,v,peer,pv,p))
        # Same prefecture first, then concrete comparable decision axis.
        result.sort(key=lambda x:(x[0],x[1][3] not in ('holiday','hours'),x[1]))
        if not result:return '',0
        out=['<section id="local-condition-contrast"><h2>利用予定を決めるための個店条件の比較</h2><p>同チェーンの選定店舗について同じ条件区分を対照。掲載時の窓口営業時間・休日と実際の最終受付は区別します。表示金額は同じ掲載区分の例であり総額ではありません。</p><table><thead><tr><th>用途・条件区分</th><th>当店の記載</th><th>比較先の記載</th></tr></thead><tbody>']
        for _,key,val,v,peer,pv,p in result[:5]:
            _,svc,f,typ=key
            title=LABELS.get(svc,svc)+'・'+({'holiday':'掲載休日','hours':'掲載窓口時間','photo-hours':'写真機の時間','capacity':'公開収容枠','vehicle-duration':'貸出時間'}.get(typ,typ.removeprefix('fee:')))
            out.append('<tr><th scope="row">'+E(title)+'</th><td>'+E(v['value'])+' '+src_link(v,source_by_id)+'</td><td><a href="'+E(storefile(peer))+'#'+E(field_anchor(svc,f))+'">'+E(self.stores[peer]['official_name'])+'</a>：'+E(p['value'])+' '+src_link(p,source_by_id)+'</td></tr>')
        out.append('</tbody></table></section>')
        return ''.join(out),len(result[:5])

PAIR={
 'drill-2n':('drill-4n','レンタル期間を延ばす前に見る条件'),
 'laser-own-self':('laser-staff','自分で操作する場合とスタッフへの依頼'),
 'laser-staff':('laser-own-self','店頭依頼と自分で加工する条件'),
 'wood-10':('wood-transport','加工依頼と運搬を別々に判断'),
 'tire-carry15':('tire-general','一般交換と新品15インチ4本の持込条件'),
 'workroom-purchased':('workroom-own','購入材と持参材の工作スペース'),
 'hotel-8-nights':('hotel-first-no-trial','連泊制限と初回利用条件'),
 'hotel-new-online':('hotel-first-no-trial','オンライン予約と事前預かり練習'),
 'hotel-first-no-trial':('hotel-new-online','初回練習と初回予約の別条件'),
 'hotel-cat':('hotel-large-dog','猫と大型犬を別々に判定'),
 'hotel-large-dog':('hotel-cat','大型犬と猫を別々に判定'),
}
def contrast(q,p,storefile,source_by_id):
    key=q.replace('_','-')
    if key not in PAIR:return '',0
    other,title=PAIR[key]
    if q in p['condition_questions']:other=other.replace('-','_')
    sc=p['scenarios'];qs=p['condition_questions']
    if q in sc and other in sc:
        rr=defaultdict(dict)
        for r in p['results']:
            if r['scenario_id'] in (q,other):rr[r['store_id']][r['scenario_id']]=r
        texts={k:sc[k]['definition']['title'] for k in (q,other)}
        labels={'condition_excluded':'明示不一致','documented_fit':'個店条件候補','conditional_candidate':'条件付き候補','unknown':'根拠不足','listing_only':'掲載のみ','partial_listing':'部分掲載','brand_policy_only':'共通制度'}
    elif q in qs and other in qs:
        rr=defaultdict(dict)
        for k in (q,other):
            for r in qs[k]['results']:rr[r['store_id']][k]=r
        texts={k:qs[k]['title'] for k in (q,other)}
        labels={'condition_excluded':'明示不一致','listing_candidate':'対象料金・受付案内','conditional_restriction':'制限・適用確認','unknown':'質問固有の根拠不足'}
    else:return '',0
    if not rr or not all(q in a and other in a for a in rr.values()):return '',0
    ct=Counter((a[q]['status'],a[other]['status']) for a in rr.values())
    # Show only distinctions where at least one evidence-backed condition exists.
    pairs=[(x,y,n) for (x,y),n in ct.items() if x!=y and (x in QUALIFIED|{'condition_excluded','listing_candidate','conditional_restriction'} or y in QUALIFIED|{'condition_excluded','listing_candidate','conditional_restriction'})]
    if not pairs:return '',0
    out=['<section id="condition-contrast"><h2>'+E(title)+'</h2><p>'+E(texts[q])+'／<a href="purpose-'+E(other.replace('_','-'))+'.html">'+E(texts[other])+'</a>。同じ選定'+str(len(rr))+'店舗で各条件を別々に判定した結果です。片方の根拠不足は、他方の条件から補いません。</p><table><thead><tr><th>この質問</th><th>比較質問</th><th>店舗数</th><th>根拠の確認先（例）</th></tr></thead><tbody>']
    from tools.practical_insights import claim_anchor
    for x,y,n in sorted(pairs,key=lambda a:-a[2]):
        sid=next(i for i,a in rr.items() if a[q]['status']==x and a[other]['status']==y)
        st=p['stores'][sid]
        out.append('<tr><td>'+E(labels.get(x,x))+'</td><td>'+E(labels.get(y,y))+'</td><td>'+str(n)+'</td><td>'+E(st['official_name'])+'：<a href="'+E(storefile(sid))+'#'+E(claim_anchor(q))+'">当条件</a> ／ <a href="'+E(storefile(sid))+'#'+E(claim_anchor(other))+'">比較条件</a></td></tr>')
    out.append('</tbody></table></section>')
    return ''.join(out),len(pairs)

def laser_answer(q,p,source_by_id):
    methods={r['id']:r for r in p['rules']}
    rule=methods['k_laser_self' if q=='laser-own-self' else 'k_laser_staff']
    pause=methods['k_laser_pause']
    fields=rule['fields']; title='加工機を自分で操作する場合の準備' if q=='laser-own-self' else 'スタッフへ加工依頼する際の準備'
    labels={'worker':'作業者','carry_in':'持参する素材','purchase_condition':'素材の購入条件','reservation':'予約','bring_items':'データ・操作','fee':'掲載料金','equipment':'加工設備','prohibited':'対象外・制限','fee_scope':'料金の対象'}
    out=['<section id="laser-method-answer"><h2>'+title+'</h2><p><strong>'+E(pause['summary'])+'</strong> '+ ' / '.join(src_link({'source_id':i},source_by_id) for i in pause['evidence_ids'])+'。2026年12月時点の案内であり、再開後の条件を保証しません。</p><dl>']
    for k,v in fields.items():
        out.append('<dt>'+E(labels.get(k,k))+'</dt><dd>'+E(v)+' '+ ' / '.join(src_link({'source_id':i},source_by_id) for i in rule['evidence_ids'])+'</dd>')
    other='laser-staff' if q=='laser-own-self' else 'laser-own-self'
    out.append('</dl><p><a href="purpose-'+other+'.html">別の加工方式の条件</a>。素材・作業者・料金の単位が異なるため同じ加工料金として換算しません。</p></section>')
    return ''.join(out)

# Explicit local decision cards for the four residual DCM examples. Dated
# workshops are clearly limited to the named session, not evergreen service.
DCM_FOCUS={
 'dcm:01_0281':('ホームセンター閉店後の証明写真機の利用条件','certificate_photo',('service_hours','equipment'),'purpose-photo-id.html'),
 'dcm:03_0137':('2027年1月9日のゴロゴロ迷路教室を申し込む','diy_class',('fee','service_hours','quantities','reservation'),'purpose-diy-lesson.html'),
 'dcm:03_3003':('2027年1月16日の4段ディスプレイラック教室と福祉窓口','diy_class',('fee','service_hours','quantities'),'purpose-diy-lesson.html'),
 'dcm:03_3004':('2027年1月9日のピンボール教室と参加条件','diy_class',('fee','service_hours','quantities','eligible_user'),'purpose-diy-lesson.html'),
 'dcm:03_3005':('札幌市の家庭で出た食用油を回収に出す','cooking_oil_recycling',('eligible_user','quantities','service_hours'),'purpose-oil-recycling.html'),
 'dcm:03_3014':('ペットの預け入れ窓口と年始の休業案内','pet_hotel',('service_hours',),'purpose-pet-overnight.html'),
 'dcm:03_3108':('手びねりと電動ろくろの予約プラン','culture_class',('fee','reservation','eligible_user','quantities'),'purpose-culture-class.html'),
 'dcm:03_3208':('猫・小型犬・中型犬の1泊2日料金区分','pet_hotel',('fee','eligible_user','service_hours'),'purpose-pet-overnight.html'),
}
def dcm_focus(sid,matrices,source_by_id):
    if sid not in DCM_FOCUS:return ''
    title,svc,fields,dest=DCM_FOCUS[sid]
    out=['<section id="local-use-focus"><h2>'+E(title)+'</h2>']
    for row in matrices[sid]:
        if row['service_id']!=svc:continue
        for field in fields:
            vals=[v for v in row['fields'].get(field,[]) if v['scope'] in DETAIL_SCOPES and v.get('source_url')]
            if not vals:continue
            # Prefer the specific named session over the broad teaching policy.
            v=next((r for r in vals if any(x in r['value'] for x in ('ゴロゴロ迷路','4段ディスプレイラック','ピンボール','24時間','DNP公式の個別機','手びねり','電動ろくろ','猫・小型犬'))),vals[0])
            out.append('<p>'+E(v['value'])+' '+src_link(v,source_by_id)+'</p>')
    if sid=='dcm:03_3108':
        for row in matrices[sid]:
            if row['service_id']!='culture_class':continue
            for field in ('fee','eligible_user'):
                for v in row['fields'].get(field,[]):
                    if v['scope'] in DETAIL_SCOPES and v.get('source_url') and ('手びねり' in v['value'] or '電動ろくろ' in v['value']):
                        out.append('<p>'+E(v['value'])+' '+src_link(v,source_by_id)+'</p>')
        out.append('<p>電動ろくろの対象年齢は小学3年生以上と12歳以上の二つの掲載があります。予約プランの違いを確認する必要があり、年齢の下限を一つに統合しません。</p>')
    if sid=='dcm:03_3003':
        for row in matrices[sid]:
            if row['service_id']=='welfare_support_department':
                vals=[v for v in row['fields'].get('service_hours',[]) if v['scope'] in DETAIL_SCOPES and v.get('source_url')]
                out.extend('<p>'+E(v['value'])+' '+src_link(v,source_by_id)+'</p>' for v in vals[:3])
    out.append('<p><a href="'+dest+'">他の選定店舗で確認した同じ利用目的・条件</a>。掲載日・対象講座・個別機の条件に限定します。</p></section>')
    return ''.join(out)

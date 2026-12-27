"""Material evidence review of 24 near-threshold candidates, not a ranking metric."""
from tools.build_purpose_analysis import E,DETAIL_SCOPES
from tools.expansion100_decisions import stable
from tools.expansion100_topics import slug_label,clean_public
import re
LEGACY_NEAR={
 'dcm:03_3005':'dcm:03_3014','dcm:03_3006':'dcm:03_3011','dcm:03_3014':'dcm:03_3005','dcm:03_3108':'dcm:03_3011','dcm:03_3208':'dcm:03_3101',
 'kohnan:211':'kohnan:234','kohnan:219':'kohnan:310','kohnan:229':'kohnan:235','kohnan:235':'kohnan:76','kohnan:265':'kohnan:147','kohnan:282':'kohnan:805','kohnan:313':'kohnan:169','kohnan:335':'kohnan:337','kohnan:337':'kohnan:335','kohnan:378':'kohnan:382','kohnan:41':'kohnan:321','kohnan:504':'kohnan:519','kohnan:805':'kohnan:282','kohnan:89':'kohnan:52'}
NEW_NEAR={
 '194de4700f3257af':('松戸で購入資材を加工する場合の受付時間と持込条件','資材加工',['service_hours','carry_in','eligible_user'],'7f5fd24ca79295a1'),
 '7f5fd24ca79295a1':('習志野の犬のしつけ・デイキャンプ条件','しつけ教室',['carry_in','service_hours','eligible_user'],'194de4700f3257af'),
 'aa9658ac113fef75':('田町の貸しスペースと時間帯の利用資格','アクセアカフェ利用',['equipment','eligible_user'],'fe464a835346350a'),
 'fe464a835346350a':('神田の1人用個室と深夜利用条件','アクセアカフェ（時間貸しコワーキング）',['equipment','service_hours','eligible_user'],'aa9658ac113fef75'),
}
def legacy_material_sort(key,row,v):
    f=key[2];x=v['value']
    # Favor a concrete action boundary rather than generic provider identity,
    # phone number or superficially unique wording.
    useful=f in ('fee','eligible_user','reservation','prohibited','carry_in','quantities','equipment','service_hours','purchase_condition')
    meaningful=bool(re.search(r'\d+(?:円|歳|分|泊|台|人|日|cm)|予約制|予約不要|持込不可|持参|専用|対象|条件|休業|休日|受付',x))
    return (not useful,not meaningful,f not in ('fee','eligible_user','prohibited','quantities','reservation','carry_in'),len(x))

def new_focus(s,targets,refs):
    item=NEW_NEAR.get(s['id'])
    if item is None:return '',[]
    title,lab,fields,peer=item;out=['<section id="local-decision-focus"><h2>'+E(title)+'</h2>'];chosen=[]
    for field in fields:
        for r in s['services'].get(lab,{}).get(field,[]):
            if not stable(r):continue
            chosen.append({'service':lab,'field':field,'url':r['url'],'value':r['value'],'date':r['date']})
            out.append('<p>'+E(clean_public(r['value']))+' <small>'+E(r['status'])+'｜'+E(clean_public(r.get('qualifier','')))+'｜'+refs(r)+'</small></p>');break
    out.append('<p><a href="#'+slug_label(s,lab)+'">当店の全条件と根拠</a> ／ <a href="'+E(targets[peer])+'">同ブランドの別拠点に掲載された条件</a>。両店の空きや未掲載設備の有無は断定しません。</p></section>')
    return ''.join(out),chosen

def harbor_focus(sid,matrices,source_by_id):
    if sid!='kohnan:89':return ''
    from tools.legacy_quality import src_link
    from tools.practical_insights import field_anchor
    peer='kohnan:52'
    own=next(r for r in matrices[sid] if r['service_id']=='pet_hotel')
    other=next(r for r in matrices[peer] if r['service_id']=='pet_hotel')
    limit=next(v for v in own['fields']['prohibited'] if '猫は最長3日' in v['value'] and v['scope'] in DETAIL_SCOPES)
    carry=next(v for v in own['fields']['carry_in'] if '食器2個' in v['value'] and v['scope'] in DETAIL_SCOPES)
    large=next(v for v in other['fields']['eligible_user'] if '大型犬は宿泊料金欄に取扱なし' in v['value'] and v['scope'] in DETAIL_SCOPES)
    return '<section><h2>ハーバーランド店で猫を連泊、犬の体格を確認する場合</h2><p>'+E(limit['value'])+' '+src_link(limit,source_by_id)+'。猫の3日は掲載上限で、空室・受付成立を保証しません。</p><p>宿泊時の持参物：'+E(carry['value'])+' '+src_link(carry,source_by_id)+'</p><p>同じ神戸市の比較先：<a href="store-kohnan-52.html#'+E(field_anchor('pet_hotel','eligible_user'))+'">灘大石川店の宿泊対象</a>は'+E(large['value'])+' '+src_link(large,source_by_id)+'。対象・体格の表記を同じ条件とは扱いません。</p></section>'

def truck_review(stores,targets,refs):
    # Distinguish purchase-linked vehicle loans from other rental services.
    groups={};examples=[]
    for s,obj in stores:
        for lab in obj['labels']:
            for f in ('fee','eligible_user','purchase_condition','reservation','carry_in','quantities'):
                for r in s['services'][lab].get(f,[]):
                    if not stable(r):continue
                    v=r['value']
                    if not re.search(r'購入|会員|免許|予約|分|時間|持込|持ち込',v):continue
                    key=(s['brand_id'],f,v)
                    if key in groups:continue
                    groups[key]=True;examples.append((s,lab,f,r))
    fields={'fee':'料金の対象','eligible_user':'資格・免許','purchase_condition':'購入条件','reservation':'予約','carry_in':'運搬対象','quantities':'貸出時間・数量'}
    out=['<section><h2>購入商品の運搬と一般レンタルは同じ条件ではない</h2><p>同じ「トラック貸出」の名称でも、対象購入商品・会員資格・免許・時間枠で条件が変わります。掲載されている同一条件だけを比べ、他店購入品・車両在庫・すべての免許区分を推定しません。</p><ul>']
    seen=set();count=0
    for st,lab,f,r in sorted(examples,key=lambda x:(x[2]!='purchase_condition',x[0]['brand_id'],x[2])):
        if (st['brand_id'],f) in seen:continue
        seen.add((st['brand_id'],f));out.append('<li><a href="'+E(targets[st['id']].split('#')[0]+'#'+slug_label(st,lab))+'">'+E(st['name'])+'</a>｜'+E(fields[f])+'：'+E(clean_public(r['value']))+' '+refs(r)+'</li>')
        count+=1
        if count>=12:break
    out.append('</ul></section>');return ''.join(out),count

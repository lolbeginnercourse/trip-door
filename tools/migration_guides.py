"""Add source-backed regional comparison destinations for previously indexed
URLs without an approved equivalent candidate. No redirect or index change
is enacted here; existing named store pages remain available.
"""
from collections import defaultdict,Counter
from urllib.parse import urlsplit
from tools.build_purpose_analysis import E,DETAIL_SCOPES
from tools.decision_quality import LABELS,FIELDS,normalize
from tools.practical_insights import field_anchor
from tools.release_transition import BASE
import json

# Explicitly restricted or source-reuse-sensitive hosts are not used as
# evidence in these *new* comparison cards. This is a review precaution,
# not a statement that all other sources license commercial reuse.
LIMITED={'www.kohnan-eshop.com','dcm-diyclub.com','contents.kohnan-eshop.com'}
ORDER=('fee','quantities','service_hours','prohibited','carry_in','eligible_user','reservation','equipment','purchase_condition','fee_scope','procedure','bring_items','provider','combination','worker')
REGIONS=((1,7,'north','北海道・東北'),(8,24,'east-central','関東・中部'),(25,30,'kinki','近畿'),(31,47,'west','中国・四国・九州'))

def get_facts(sid,matrices):
    facts=[]
    for r in matrices[sid]:
        for field in ORDER:
            for v in r['fields'].get(field,[]):
                if not v.get('source_url') or urlsplit(v['source_url']).hostname in LIMITED or v['scope'] not in DETAIL_SCOPES:continue
                if not 8<=len(v['value'])<=300 or v['value'] in ('有料','無料','有料との店舗公式案内。個店の具体額は未確認。'):continue
                facts.append((r,field,v))
    return facts

def apply(out,candidates,mapping,holds,p,matrices,stores,sdata,storefile,annotation,page,close,head,write):
    """Build destinations only for the baseline's missing/noncandidate paths.
    Prior existing redirect proposals are not approvals; new page rows contain
    actual named-store evidence and link to the retained local details."""
    baseline=set(json.loads(BASE.read_text())['paths'])
    candidate=set(candidates);review=baseline-(candidate|{'index.html','facility-search.html','operator.html','privacy.html','method-current.html'})
    pending=[]
    for path in sorted(review):
        proposed=mapping.get(path) or holds.get(path)
        if proposed and proposed[0].split('#')[0] in candidate:continue
        pending.append(path)
    groups=defaultdict(list);new={};extra={}
    for path in pending:
        if path=='purpose-drill-4n.html':
            target='facility-workshop-plan.html#drill-4n'
            if 'id="drill-4n"' not in (out/target.split('#')[0]).read_text():raise ValueError('Missing equivalent drill duration comparison')
            extra[path]=(target,'電動ドリルの2泊・4泊・工作室の利用条件比較')
            continue
        if not path.startswith('store-'):raise ValueError('Review remaining purpose '+path)
        sid=path.removeprefix('store-').removesuffix('.html').replace('-',':',1)
        st=stores[sid];code=int(st['prefecture_code'])
        region=next((slug,label) for low,high,slug,label in REGIONS if low<=code<=high)
        groups[region].append(sid)
    for (slug,label),ids in sorted(groups.items()):
        fn='facility-migration-'+slug+'.html'
        title=label+'の選定ホームセンター｜個店サービス・受付・料金比較'
        # Each page is a geographic comparison, not a list of search keywords.
        entries={sid:get_facts(sid,matrices) for sid in ids}
        missing=[sid for sid,z in entries.items() if not z]
        if missing:raise ValueError('No independently scoped published fact for '+str(missing))
        freq=Counter((r['service_id'],f,normalize(v['value'])) for sid,vs in entries.items() for r,f,v in vs)
        parts=['<p>'+E(label)+'の選定'+str(len(ids))+'店舗を、購入条件・受付時間・料金・利用制限など、店舗別の資料に基づき比較します。全店舗の提供率や予約成立を保証しません。</p>']
        topics=Counter()
        for sid,vs in entries.items():topics.update(set(r['service_id'] for r,f,v in vs))
        parts.append('<h2>この地域で比較する主な利用目的</h2><ul>'+''.join('<li>'+E(LABELS.get(svc,svc))+'：'+str(n)+'選定店舗に個店条件の根拠</li>' for svc,n in sorted(topics.items(),key=lambda x:(-x[1],x[0]))[:8])+'</ul>')
        total=0
        for pref in sorted(set(stores[sid]['prefecture'] for sid in ids)):
            parts.append('<section><h2>'+E(pref)+'の選定店舗</h2>')
            for sid in sorted((i for i in ids if stores[i]['prefecture']==pref),key=lambda i:stores[i]['official_name']):
                st=stores[sid];old=storefile(sid);aid='migration-'+sid.replace(':','-')
                parts.append('<section id="'+E(aid)+'"><h3>'+E(st['official_name'])+'（'+E(st['municipality'])+'）</h3><dl>')
                ranked=sorted(entries[sid],key=lambda x:(freq[(x[0]['service_id'],x[1],normalize(x[2]['value']))],ORDER.index(x[1]),len(x[2]['value'])))
                used=set()
                for r,k,v in ranked:
                    pos=(r['service_id'],k)
                    if pos in used:continue
                    used.add(pos)
                    lab=sdata[sid]['listings'].get(r['service_id'],{}).get('label',LABELS.get(r['service_id'],r['service_id']))
                    parts.append('<dt>'+E(lab+'・'+FIELDS.get(k,{'provider':'提供主体','combination':'併用条件','worker':'作業担当','procedure':'手順','bring_items':'持参物','fee_scope':'料金対象'}.get(k,k)))+'</dt><dd>'+E(v['value'])+' '+' / '.join(annotation(r,[v]))+'</dd>')
                    total+=1
                    if len(used)>=4:break
                parts.append('</dl><p><a href="'+E(old)+'">この店舗の個別ページ、その他の掲載条件と根拠</a></p></section>')
                extra[old]=(fn+'#'+aid,title)
            parts.append('</section>')
        write(out,fn,head(close(page(title)+parts),fn,title+'。選定'+str(len(ids))+'店舗の異なる利用条件、出典、対象範囲を比較。',True))
        new[fn]={'stores':len(ids),'facts':total}
    # All new targets must exist and have the exact subject anchor before
    # adding them to the migration table.
    for old,(link,title) in extra.items():
        file,anchor=link.split('#',1)
        if not (out/old).is_file() or 'id="'+E(anchor)+'"' not in (out/file).read_text():raise ValueError((old,link))
        b=(out/old).read_text()
        note='<section class="migration-choice" id="migration-comparison"><h2>地域・利用条件の比較</h2><p><a href="'+E(link)+'">'+E(title)+'</a>に、このページの対象店舗または利用目的の該当する根拠を掲載しています。個別URLの詳細も引き続き参照できます。</p></section>'
        write(out,old,b.replace('</h1>','</h1>'+note,1))
    if new:
        cards='<section><h2>地域別の店舗・サービス比較</h2><ul>'+''.join('<li><a href="'+E(fn)+'">'+E(next(t for p,(u,t) in extra.items() if u.split('#')[0]==fn))+'</a></li>' for fn in new)+'</ul></section>'
        for pth in ('index.html','facility-search.html'):
            b=(out/pth).read_text();write(out,pth,b.replace('</h1>','</h1>'+cards,1))
    return sorted(candidate|set(new)),dict(mapping,**extra),new

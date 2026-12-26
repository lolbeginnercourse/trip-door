"""Create a deterministic, allowlisted static deployment. Drafts never become indexable automatically."""
import argparse, html, json, re, shutil, hashlib
from pathlib import Path
from collections import defaultdict, Counter
from urllib.parse import urlsplit, urljoin, unquote
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
from tools.supplemental_analysis import hours_review, price_groups
from tools.condition_gap_queue import summarize
from tools.build_purpose_analysis import SCOPE_LABEL, FIELDS, DETAIL_SCOPES
from tools.build_purpose_analysis import STATUS, QUALIFIED, E, page, close, read
from tools.purpose_artifact import PURPOSE_JSON, purpose_bytes

ROOT=Path(__file__).resolve().parents[1]
DOMAIN='https://mainitiworakunisuru.com/'
OPERATOR_ID=DOMAIN+'operator.html#operator'
WEBSITE_ID=DOMAIN+'#website'
EDITOR_NAME='山田亜紀'
POLICY_URL=DOMAIN+'operator.html'
META_TAG=re.compile(r"""<meta\b(?:[^>"']|"[^"]*"|'[^']*')*>""",re.I)
JSONLD=re.compile(r'(<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>)(.*?)(</script>)',re.I|re.S)
PUBLIC_DATA=set('claims.json verified-facts.json decision-examples.json embroidery-calculations.csv knowledge.json kohnan-review.csv laminate-prices.csv laminate-prices.json listing-snapshot-changes.csv listing-snapshot-search.json listing-snapshot.csv listing-snapshot.json photo-cd-calculations.csv photo-comparisons.json photo-delivery-calculations.csv purpose-analysis.json purpose-condition-matrix.csv purpose-store-matrix.csv services.csv services.json source-audit.csv store-detail-additions-20261226.json'.split())
ARCHIVE_JSON={f'facility-analysis-{ch}{suffix}.json' for ch in ('dcm','kohnan') for suffix in ('','-cooccurrence','-search')}
SECTION=re.compile(r'<section id="([^"]+)">(.*?)</section>',re.S)
IDS=re.compile(r'\bid="([^"]+)"')
def storefile(i):return 'store-'+i.replace(':','-')+'.html'
def purposefile(i):return 'purpose-'+i.replace('_','-')+'.html'
def strip_tags(x):return html.unescape(re.sub('<[^>]+>','',x)).strip()
def write(out,name,value):
    p=out/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value,encoding='utf-8')
class MetaAttributes(HTMLParser):
    def __init__(self):
        super().__init__();self.attrs={}
    def handle_starttag(self,tag,attrs):
        if tag=='meta':self.attrs=dict(attrs)
def meta_descriptions(body):
    found=[]
    for match in META_TAG.finditer(body):
        parser=MetaAttributes();parser.feed(match[0])
        if parser.attrs.get('name','').lower()=='description':
            found.append((match,parser.attrs.get('content','')))
    return found
def head(body,name,desc=None,structured=None,archive=False):
    if '</head>' not in body:
        body=re.sub(r'(<html[^>]*>)',r'\1<head>',body,count=1)
        body=re.sub(r'(<main\b)',r'</head><body>\1',body,count=1)
        if '</body>' not in body:body=body.replace('</html>','</body></html>')
    title=strip_tags(re.search(r'<title>(.*?)</title>',body,re.S).group(1))
    if archive:
        body=re.sub(r'<title>(.*?)</title>',r'<title>旧版・履歴｜\1</title>',body,count=1,flags=re.S)
    # Preserve the original specific description regardless of attribute order.
    descriptions=meta_descriptions(body)
    desc=next((value for _,value in descriptions if value.strip()),None) or desc or title+'。選定店舗と公開情報に基づく比較・根拠・制限。'
    for match,_ in reversed(descriptions):
        body=body[:match.start()]+body[match.end():]
    body=body.replace('</head>','<meta name="description" content="'+E(desc)+'"></head>',1)
    body=re.sub(r'<link\s+rel="canonical"[^>]*>','',body,flags=re.I)
    canon=DOMAIN+('' if name=='index.html' else name)
    extra='<link rel="canonical" href="'+E(canon)+'">'
    if structured:
        graph={'@context':'https://schema.org','@graph':[{'@type':'WebPage','name':title,'url':canon,'inLanguage':'ja','description':desc,'dateModified':'2026-12-26'}, {'@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'ホーム','item':DOMAIN},{'@type':'ListItem','position':2,'name':'店舗比較','item':DOMAIN+'facility-purpose-analysis.html'},{'@type':'ListItem','position':3,'name':title,'item':canon}]}]}
        extra+='<script type="application/ld+json">'+json.dumps(graph,ensure_ascii=False).replace('<','\\u003c')+'</script>'
    return body.replace('</head>',extra+'</head>',1)
def publisher():
    # The user supplied the operator identity. Editorial responsibility is not
    # a claim that this person authored every original source or performed fieldwork.
    return {'@type':'Person','@id':OPERATOR_ID,'name':EDITOR_NAME,'url':DOMAIN+'operator.html'}
def link_editorial_entities(body,relative):
    """Connect each *own* page to the same site/publisher; retain existing article
    author, historical dates, dataset metadata and breadcrumb information."""
    canon=DOMAIN+('' if relative=='index.html' else relative)
    page_id=canon+'#webpage'
    page_types={'WebPage','AboutPage','ProfilePage','ContactPage'}
    own_types=page_types|{'Article','NewsArticle','BlogPosting','Dataset','WebSite'}
    has_page=False;has_article=False
    def edit(m):
        nonlocal has_page,has_article
        data=json.loads(m[2])
        nodes=data if isinstance(data,list) else data.get('@graph',[data])
        for node in nodes:
            if not isinstance(node,dict):continue
            if node.get('@type')=='Person' and node.get('@id')==OPERATOR_ID:
                node['publishingPrinciples']=POLICY_URL
            if node.get('@type') not in own_types:continue
            typ=node['@type']
            old=node.get('publisher')
            # Existing publisher is the website label or the verified editorial
            # entity, not a third-party source. Never rewrite an unrelated publisher.
            if old and (not isinstance(old,dict) or not (old.get('@id')==OPERATOR_ID or old.get('name') in (EDITOR_NAME,'できること百科'))):
                raise ValueError('Unrecognized publisher on '+relative)
            node['publisher']=publisher()
            node['publishingPrinciples']=POLICY_URL
            if typ in page_types:
                has_page=True
                node.setdefault('@id',page_id);node.setdefault('url',canon)
                node['isPartOf']={'@id':WEBSITE_ID}
            elif typ in {'Article','NewsArticle','BlogPosting'}:
                has_article=True
                # Editorial responsibility is not inferred authorship or review.
                node.setdefault('editor',publisher())
                node.setdefault('@id',canon+'#article');node.setdefault('url',canon)
                node.setdefault('mainEntityOfPage',{'@id':page_id})
                node.setdefault('isPartOf',{'@id':WEBSITE_ID})
            elif typ=='Dataset':
                node.setdefault('@id',canon+'#dataset')
                node.setdefault('isPartOf',{'@id':WEBSITE_ID})
        return m[1]+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+m[3]
    body=JSONLD.sub(edit,body)
    if not has_page:
        title=strip_tags(re.search(r'<title>(.*?)</title>',body,re.S).group(1))
        meta={'@context':'https://schema.org','@type':'WebPage','@id':page_id,'url':canon,'name':title,'inLanguage':'ja','publisher':publisher(),'publishingPrinciples':POLICY_URL,'isPartOf':{'@id':WEBSITE_ID}}
        script='<script type="application/ld+json">'+json.dumps(meta,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+'</script>'
        assert '</head>' in body,relative
        body=body.replace('</head>',script+'</head>',1)
    if has_article:
        prefix='../'*len(Path(relative).parts[:-1])
        byline='<p class="editorial-byline">運営・編集責任者：<a href="'+prefix+'operator.html#operator">'+E(EDITOR_NAME)+'</a>（個別の執筆者・現地調査者を示すものではありません）｜<a href="'+prefix+'operator.html">編集方針</a></p>'
        body,n=re.subn(r'(</h1>)',lambda m:m[0]+byline,body,count=1,flags=re.I)
        assert n==1,relative
    return body
def operator_coverage(p,coverage):
    """Generate visible statistics from exactly the same summary served as JSON."""
    c=coverage['scope_counts'];n=len(p['stores']);rows=len(p['condition_matrix'])
    total=coverage['total_cells'];unknown=c.get('no_evidence',0);individual=c.get('individual_scope_evidence',0)
    common=c.get('limited_common_or_other_evidence',0);fee=c.get('fee_marker_only',0);known=total-unknown
    assert rows*len(FIELDS)==total and known==individual+common+fee
    assert coverage['data_version']==p['data_version']
    date=p['evaluation_date'];day=date.split('-');label=f'{int(day[0])}年{int(day[1])}月{int(day[2])}日'
    counts=Counter(x['chain_key'] for x in p['stores'].values());chain='・'.join(f'{name}{counts.get(k,0):,}店' for k,name in [('dcm','DCM'),('kohnan','コーナン')] if counts.get(k))
    return (
        f'<p>評価基準日：<time datetime="{E(date)}">{E(label)}</time>。現在掲載・分析している選定店舗は<strong>{n:,}店</strong>（{E(chain)}）、<strong>{rows:,}の店舗×サービス行、各{len(FIELDS)}条件、合計{total:,}欄</strong>です。全店舗を代表する標本ではなく、店舗の全数・全国の利用可能数・現在の予約成立を示しません。</p>'
        '<table class="operator-table" aria-label="根拠の範囲別の調査集計"><thead><tr><th scope="col">根拠の範囲</th><th scope="col">条件欄数</th></tr></thead><tbody>'
        f'<tr><th scope="row">根拠あり（限定情報・料金表示を含む）</th><td>{known:,}欄</td></tr>'
        f'<tr><th scope="row">うち個店範囲の根拠</th><td>{individual:,}欄</td></tr>'
        f'<tr><th scope="row">うち共通・限定等の根拠</th><td>{common:,}欄</td></tr>'
        f'<tr><th scope="row">うち有料／無料の表示のみ</th><td>{fee:,}欄</td></tr>'
        f'<tr><th scope="row">根拠不足</th><td>{unknown:,}欄</td></tr></tbody></table>'
        '<p>個店範囲の根拠、共通・限定的な根拠、単なる料金表示を分けて集計しています。根拠ありの欄も利用可否や料金総額を無条件に保証するものではなく、根拠不足を利用不可とは判断しません。確認日や適用条件は個々の根拠をご確認ください。</p>'
        '<p><a href="data/condition-coverage-summary.json">根拠範囲の集計（JSON）</a> ／ <a href="facility-purpose-analysis.html">利用目的別の比較</a> ／ <a href="facility-store-specific-conditions.html">店舗固有の条件</a> ／ <a href="method-current.html">調査方法と限界</a></p>')
def nav_stub(match,filename,title):
    ident,body=match.groups()
    allids=IDS.findall(body)
    # Preserve every historic fragment without repeating large stale bodies.
    return '<section id="'+E(ident)+'"><h2><a href="'+E(filename)+'">'+E(title)+'</a></h2>'+''.join('<a id="'+E(a)+'" href="'+E(filename)+'#'+E(a)+'">条件</a> ' for a in allids)+'</section>'
def compact_condition_stub(match,filename,title):
    # The source hub grows as evidence is added. Preserve legacy IDs without
    # repeating the full destination URL for every condition, and retain one
    # explicit store link for no-JS readers.
    ident,body=match.groups()
    # Empty named anchors preserve fragment navigation without a visible
    # label or repeated URI and save six bytes per alias versus spans.
    aliases=''.join('<a id="'+E(a)+'"></a>' for a in IDS.findall(body))
    return '<section id="'+E(ident)+'"><h2><a href="'+E(filename)+'">'+E(title)+'</a></h2>'+aliases+'</section>'
CONDITION_REDIRECT="""<script>(function(){function follow(){var h;try{h=decodeURIComponent(location.hash.slice(1));}catch(e){return;}var m=/^(dcm|kohnan):([0-9_]+)--[a-z0-9_]+$/.exec(h);if(!m||!document.getElementById(h))return;location.replace('store-'+m[1]+'-'+m[2]+'.html#'+encodeURIComponent(h));}addEventListener('hashchange',follow);follow();})();</script>"""
def archive_banner(body,name,snap):
    m=re.fullmatch(r'facility-analysis-(dcm|kohnan)-service-(.+)\.html',name)
    change=''
    if m:
        chain,key=m.groups();new=next((r for r in snap['chains'][chain]['services'] if r['id']==key),None)
        if new:change=f' 最新版では名称掲載 {new["P"]}/{new["N"]}店（2026-12-26）。'
        else:change=' 最新版の分類と一致しない履歴IDです。'
    notice='<aside class="fa-card"><p><strong>旧版（2026-12-24）・現在の利用判定には使わないでください。</strong>'+E(change)+' <a href="facility-listing-snapshot.html">最新掲載観測</a> ／ <a href="facility-purpose-analysis.html">最新目的別比較</a> ／ <a href="facility-history.html">履歴一覧</a>。掲載数は実利用数ではありません。</p></aside>'
    if '<!-- listing-snapshot-notice:start -->' in body:
        return re.sub(r'<!-- listing-snapshot-notice:start -->.*?<!-- listing-snapshot-notice:end -->',lambda _:notice,body,flags=re.S)
    return re.sub(r'(<main[^>]*>)',lambda m:m[1]+notice,body,count=1)
def build(out):
    if out.resolve()==ROOT or ROOT in out.resolve().parents and out.name!='dist':raise ValueError('output must be outside source or dist')
    if out.exists():shutil.rmtree(out)
    out.mkdir(parents=True)
    p=read('data/purpose-analysis.json');snap=read('data/listing-snapshot.json');detail=read('data/store-detail-additions-20261226.json')
    stores=p['stores'];profiles=p['store_profiles'];sc=p['scenarios'];qs=p['condition_questions']
    srcs={x['id']:x for x in detail['sources']}
    sdata={x['store_id']:x for x in snap['stores']}
    rec=defaultdict(list)
    for r in detail['records']:rec[r['store_id']].append(r)
    sr=defaultdict(list);qr=defaultdict(list)
    for r in p['results']:sr[r['store_id']].append(r);qr[r['scenario_id']].append(r)
    originals={n:(ROOT/n).read_text() for n in ('facility-purpose-analysis.html','facility-purpose-store-matrix.html','facility-store-specific-conditions.html')}
    sections={n:{m[1]:m[0] for m in SECTION.finditer(b)} for n,b in originals.items()}
    a,b,c=sections.values()
    supplemental=read('data/supplemental-store-facts-20261226.json')
    hours=hours_review(detail);prices=price_groups(detail,stores)
    write(out,'data/store-hours-review.json',json.dumps(hours,ensure_ascii=False,separators=(',',':')))
    write(out,'data/price-label-comparison.json',json.dumps(prices,ensure_ascii=False,separators=(',',':')))
    write(out,'data/supplemental-store-facts-20261226.json',json.dumps(supplemental,ensure_ascii=False,separators=(',',':')))
    coverage,queue=summarize(p);write(out,'data/condition-coverage-summary.json',json.dumps(coverage,ensure_ascii=False,separators=(',',':')))
    rules={r['id']:r for r in p['rules']};rule_sources={x['id']:x for x in p['sources']}
    matrices=defaultdict(list)
    for row in p['condition_matrix']:matrices[row['store_id']].append(row)
    field_labels=dict(carry_in='持込',eligible_user='対象・資格',fee='料金例',prohibited='制限・禁止',reservation='予約',same_day='当日',worker='作業者',purchase_condition='購入条件',equipment='設備',service_hours='受付時間',combination='併用',fee_scope='料金範囲',procedure='手順',bring_items='持参物',quantities='数量・時間',delivery='受取・配送',provider='提供主体')
    # Small, independently retrievable records for users and machine readers.
    # Keep original bulk data and exact source/record lineage; no new availability claims.
    source_by_id={**{x['id']:x for x in detail['sources']},**rule_sources}
    slice_records=[]
    def evidence_refs(obj):
        found=set();rule_ids=set()
        def walk(x):
            if isinstance(x,dict):
                for key,value in x.items():
                    if key.endswith('source_id') and isinstance(value,str):found.add(value)
                    elif (key.endswith('source_ids') or key=='evidence_ids') and isinstance(value,list):found.update(v for v in value if isinstance(v,str))
                    elif key=='rule_id' and isinstance(value,str):rule_ids.add(value)
                    elif key=='rule_ids' and isinstance(value,list):rule_ids.update(value)
                    walk(value)
            elif isinstance(x,list):
                for v in x:walk(v)
        walk(obj)
        selected_rules={k:rules[k] for k in sorted(rule_ids) if k in rules}
        for r in selected_rules.values():found.update(r['evidence_ids'])
        selected_sources={k:source_by_id[k] for k in sorted(found) if k in source_by_id}
        return {'rules':selected_rules,'sources':selected_sources}
    def data_slice(kind,key,content):
        path='data/'+kind+'/'+key+'.json'
        payload={'schema':'dekiru-evidence-slice-1','data_version':p['data_version'],'evaluation_date':p['evaluation_date'],
                 'scope':'選定店舗の公開根拠と条件判定を区別。受付・総額・現行稼働を保証しない。',**content,**evidence_refs(content)}
        value=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
        write(out,path,value)
        slice_records.append({'path':path,'kind':kind,'id':key,'bytes':len(value.encode()),'sha256':hashlib.sha256(value.encode()).hexdigest()})
        return path
    records=[];candidate_pages=[];archive=[]
    tenant_purpose_ids={'合鍵作成':'duplicate-key','靴修理':'shoe','時計電池交換':'battery','時計修理・電池交換':'battery'}
    tenant_purposes=defaultdict(dict)
    for sid,tenant in supplemental.get('new_provider_leads',{}).items():
        for service in tenant['listed_services']:
            qid=tenant_purpose_ids.get(service)
            if qid:
                tenant_purposes[sid][qid]={'provider':tenant['provider'],'status':'tenant_listing','reason':tenant['fact'],'serviceEvidence':[{**e,'url':supplemental['sources'][e['source']]['url'],'checked_jst':supplemental['sources'][e['source']]['checked_jst']} for e in tenant.get('service_evidence',{}).get(qid,[])]}
    for sid,purposes in supplemental.get('direct_purpose_leads',{}).items():
        for qid,route in purposes.items():
            tenant_purposes[sid][qid]={**route,'serviceEvidence':[{**e,'url':supplemental['sources'][e['source']]['url'],'checked_jst':supplemental['sources'][e['source']]['checked_jst']} for e in route['service_evidence']]}
    question_results=defaultdict(dict)
    for qid,q in qs.items():
        for row in q['results']:
            question_results[row['store_id']][qid]={'status':row['status'],'reason':' / '.join(dict.fromkeys(e['reason'] for e in row['evidence'] if e.get('reason')))}

    for i,st in stores.items():
        name=storefile(i);title=st['official_name']+'の利用条件・サービス比較'
        pr=profiles[i];qrows=sr[i]
        qualified=[r for r in qrows if r['status'] in QUALIFIED]
        leads=[r for r in qrows if r['status']=='listing_only']
        # Store-specific synthetic comparison is limited to exact predicates, not signature rarity.
        local=[r for r in qualified if r['sole_positive_in_selected_prefecture']]
        summary=f'{st["official_name"]}（{st["address"]}）は選定157店中の1店。条件根拠付き目的{len(qualified)}件、掲載のみ{len(leads)}件、個店スコープ条件{pr["individual_scope_field_cells"]}欄。'
        out_html=page(title)+['<p>'+E(summary)+'</p><p>公式確認日 <time datetime="2026-12-26">2026年12月26日</time>。店の営業とサービス受付は別。実利用保証・全国唯一の意味ではありません。<a href="'+E(st['source_url'])+'">公式店舗</a></p>']
        if local:
            out_html.append('<h2>この調査範囲で条件根拠のある候補が当店だけの目的</h2><ul>'+''.join('<li><a href="'+purposefile(r['scenario_id'])+'">'+E(sc[r['scenario_id']]['definition']['title'])+'</a>：'+E(STATUS[r['status']])+'</li>' for r in local)+'</ul><p>対象地域全店舗の唯一性ではありません。掲載だけの調査先は除外。</p>')
        store_slice=data_slice('stores',name.removesuffix('.html'),{'store_id':i,'store':st,'condition_matrix':matrices[i],'results':qrows,'individual_questions':question_results[i],
            'question_evidence':[{'question_id':qid,**r} for qid,q in qs.items() for r in q['results'] if r['store_id']==i],
            'raw_detail_records':rec[i],'coverage':coverage['by_store'][i],'supplemental_purposes':tenant_purposes[i],'supplemental_sources':supplemental['sources'] if tenant_purposes[i] else {}})
        out_html.append('<p><a href="'+store_slice+'">店舗別の根拠データ（JSON・元の記録と出典を収録）</a> ／ <a href="#purpose-'+E(i)+'">全目的別の判定</a></p>')
        if qualified:
            out_html.append('<h2>根拠付き・条件付きの利用目的</h2><ul>'+''.join('<li><a href="'+purposefile(r['scenario_id'])+'">'+E(sc[r['scenario_id']]['definition']['title'])+'</a>：'+E(STATUS[r['status']])+'</li>' for r in qualified)+'</ul><p>個店範囲の確定とは限りません。具体的な条件と料金は目的別根拠を確認してください。</p>')
        # Keep basic historical store context once; old service anchors now lead to the canonical evidence list.
        context=re.sub(r'<details\b[^>]*>.*?</details>','',c[i],flags=re.S)
        out_html.append(context)
        # List every known condition and every unresolved field. Chain rules are never individual facts.
        coverage_row=coverage['by_store'][i]
        out_html.append('<h2>サービス別・17項目根拠と未確認欄</h2><p>個店範囲 '+str(coverage_row.get('individual_scope_evidence',0))+'欄、共通・限定情報 '+str(coverage_row.get('limited_common_or_other_evidence',0))+'欄、料金表示のみ '+str(coverage_row.get('fee_marker_only',0))+'欄、根拠なし '+str(coverage_row.get('no_evidence',0))+'欄。<a href="data/condition-coverage-summary.json">全店舗の根拠範囲集計</a>。予約成立・総額と区別する。</p>')
        for row in matrices[i]:
            svc=row['service_id'];label=sdata[i]['listings'].get(svc,{}).get('label',svc)
            out_html.append('<details id="'+E(i+'--'+svc)+'"><summary>'+E(label)+'（'+str(len(row['fields']))+'/17欄に限定根拠）</summary><ul>')
            for field,values in row['fields'].items():
                # Identical facts are one visible statement, with every distinct source + scope attached.
                grouped=defaultdict(list)
                for v in values:grouped[v['value']].append(v)
                for fact,items in grouped.items():
                    annotations=[]
                    for v in items:
                        scope=v['scope']
                        if v.get('rule_id'):
                            rule=rules[v['rule_id']];links=' '.join('<a href="'+E(rule_sources[x]['url'])+'">公式根拠 '+E(rule_sources[x].get('checked_jst',''))+'</a>' for x in rule['evidence_ids'])
                            variant='（対象掲載名：'+E('、'.join(rule['raw_names']))+'）' if rule['raw_names'] else ''
                        else:
                            link=v.get('source_url','');page_num=v.get('source_page')
                            links='<a href="'+E(link+('#page='+str(page_num) if page_num and '#' not in link else ''))+'">'+('外部参考情報 ' if scope=='third_party_store_reference_not_official' else '地域資料（掲載時点） ' if scope=='dated_local_service_directory_reference' else '公式根拠 ')+E(v.get('checked_jst',row['source_checked_at']))+'</a>' if link else ''
                            variant=' PDF p.'+E(page_num) if page_num else ''
                        label_scope='地域資料（掲載時点・現行個店未確認）' if scope=='dated_local_service_directory_reference' else '個店の別サービス併記（同時利用未確認）' if scope=='store_co_listing_not_combination_confirmed' else '外部参考情報（現行個店公式未確認）' if scope=='third_party_store_reference_not_official' else '個店範囲' if scope in DETAIL_SCOPES else '共通・限定情報（実際の個店適用は確認要）' if scope!='store_listing_fee_marker_not_total' else '有料・無料の掲載表示のみ'
                        annotations.append('〔'+E(label_scope)+'〕'+variant+' '+links)
                    out_html.append('<li>'+E(field_labels[field])+'：'+E(fact)+' '+' / '.join(dict.fromkeys(annotations))+'</li>')
            out_html.append('</ul><p>根拠不足：'+E('、'.join(field_labels[x] for x in row['unknown_fields']) or 'なし（利用成立の保証ではない）')+'</p></details>')
        # Raw records are retained in the linked store slice; avoid repeating a second full evidence list.
        out_html.append(b[i].replace('id="'+i+'"','id="purpose-'+i+'"',1))
        if hours[i]['dated_exceptions']:
            out_html.append('<h2>日付指定の特別営業（店舗と部門を区別）</h2><ul>'+''.join('<li><time datetime="'+x['date']+'">'+x['date']+'</time>：'+E(x['store_statement'])+'。<a href="'+E(st['source_url'])+'">公式店舗情報</a></li>' for x in hours[i]['dated_exceptions'])+'</ul>')
        if i in supplemental['camp_contacts']:
            r=supplemental['camp_contacts'][i];source=supplemental['sources'][r['source']]
            out_html.append('<h2>ブランド公式で照合した店舗窓口</h2><p>店舗電話：'+E(r['phone'])+'。通常時間の掲載：'+E(r['ordinary_hours'])+'（特別営業時間・個別サービス受付とは別）。<a href="'+E(source['url'])+'">ブランド店舗一覧</a>（確認日2026-12-26）</p>')
        if i in supplemental['specialty_facilities']:
            r=supplemental['specialty_facilities'][i];source=supplemental['sources'][r['source']]
            out_html.append('<h2>メーカー公式確認の専門売場</h2><p>'+E(r['name'])+'。専門売場の掲載のみ。修理・レンタル・試用・在庫は未確認。'+E(r.get('note',''))+' <a href="'+E(source['url'])+'">メーカー店舗一覧</a>（確認日2026-12-26）</p>')
        if i in supplemental.get('new_provider_leads',{}):
            r=supplemental['new_provider_leads'][i];source=supplemental['sources'][r['source']]
            out_html.append('<h2>専門窓口の公式店舗案内（本体サービス一覧とは別）</h2><p>'+E(r['fact'])+' <a href="'+E(source['url'])+'">専門店公式根拠</a>（確認日2026-12-26）'+(' <a href="'+E(supplemental['sources'][r['ownership_source']]['url'])+'">運営主体の公式確認</a>' if r.get('ownership_source') else '')+'</p>')
            if r.get('listed_services'):
                host=supplemental['sources'][r['host_source']]
                out_html.append('<p>専門窓口：'+E(r['provider'])+'。掲載サービス：'+E('、'.join(r['listed_services']))+'。<a href="'+E(host['url'])+'">本体店舗の照合根拠</a>。上記17項目集計・比較候補には含めない。店本体の営業とは別で、当日の受付や作業完了を保証しない。</p>')
                for qid,evidence in r.get('service_evidence',{}).items():
                    out_html.append('<h3>'+E(sc[qid]['definition']['title'])+'：専門窓口の追加根拠</h3><ul>'+''.join('<li>'+E(e['fact'])+'（'+E(e['scope'])+'）<a href="'+E(supplemental['sources'][e['source']]['url'])+'">公式根拠 '+E(supplemental['sources'][e['source']]['checked_jst'])+'</a></li>' for e in evidence)+'</ul>')
        if i in supplemental.get('direct_purpose_leads',{}):
            for qid,route in tenant_purposes[i].items():
                if route['status']=='direct_additional':
                    out_html.append('<h2>個店公式の追加サービス（固定17項目集計外）</h2><p>'+E(route['reason'])+'</p><ul>'+''.join('<li>'+E(e['fact'])+' <a href="'+E(e['url'])+'">個店公式根拠 '+E(e['checked_jst'])+'</a></li>' for e in route['serviceEvidence'])+'</ul>')
        if i in supplemental.get('municipal_programs',{}):
            r=supplemental['municipal_programs'][i];g=supplemental['sources'][r['source']];l=supplemental['sources'][r['directory_source']]
            out_html.append('<h2>'+E(r['title'])+'</h2><p>'+E(r['fact'])+' <a href="'+E(g['url'])+'">市の制度案内</a> <a href="'+E(l['url'])+'#page=1">市の協力店一覧（2026-11-11、1ページ）</a>。条件集計外。</p>')
        if i in supplemental['historical_leads']:
            r=supplemental['historical_leads'][i];source=supplemental['sources'][r['source']]
            out_html.append('<h2>閉店後の相談先に関する過去の案内（現在未確認）</h2><p>'+E(r['fact'])+' 2025-04-25の公式告知を検索キャッシュで確認、原ページ直接取得は404。<a href="'+E(supplemental['sources']['camp-directory']['url'])+'">現在の店舗窓口</a>へ確認が必要です。一般修理の候補には含めません。</p>')
        related=[(n,g) for n,g in enumerate(prices,1) if any(e['store_id']==i for e in g['entries'])]
        if related:
            out_html.append('<h2>同都道府県の公開料金区分比較</h2><ul>'+ ''.join('<li><a href="facility-price-label-comparison.html#group-'+str(n)+'">'+E(g['label']+' '+g['unit'])+'</a>：掲載料金区分の差 '+E(g['published_label_difference_yen'])+'円。条件・追加費用は同一と限りません。</li>' for n,g in related)+'</ul>')
        write(out,name,head(close(out_html),name,summary,True))
        tenant=supplemental.get('new_provider_leads',{}).get(i,{})
        tenant_keywords=(' '+tenant.get('provider','')+' '+' '.join(tenant.get('listed_services',[]))+' 合カギ') if tenant.get('listed_services') else ''
        tenant_summary=' 専門窓口の掲載：'+ '、'.join(tenant['listed_services'])+'（本体の条件集計外、受付未確認）。' if tenant.get('listed_services') else ''
        if i in supplemental.get('municipal_programs',{}):
            tenant_keywords+=' 豊田市 シルバーカー 購入費助成 歩行補助車'
            tenant_summary+=' 自治体制度の協力店（条件集計外）。'
        records.append({'title':st['official_name'],'path':name,'keywords':st['address']+' '+ ' '.join(v['label'] for v in sdata[i]['listings'].values())+' '+ ' '.join(sc[r['scenario_id']]['definition']['title'] for r in qualified+leads)+tenant_keywords,'summary':summary+tenant_summary,'type':'店舗','storeId':i,'chain':st['chain_key'],'prefecture':st['prefecture'],'prefectureCode':st['prefecture_code'],'municipality':st['municipality'],'listings':[{'id':k,'label':v['label']} for k,v in sdata[i]['listings'].items()],'outcomes':{**{r['scenario_id']:{'status':r['status']} for r in qrows},**question_results[i]},'tenantOutcomes':tenant_purposes[i]})
        if pr['individual_scope_field_cells']>=4 and len(qualified)>=2:candidate_pages.append(name)
    for i,info in {**sc,**qs}.items():
        name=purposefile(i);title=info['definition']['title'] if i in sc else info['title']
        if i in sc:
            rows=qr[i];counts=Counter(r['status'] for r in rows)
            summary=f'選定157店舗の比較：条件根拠付き{sum(counts[k] for k in QUALIFIED)}店、掲載のみ{counts["listing_only"]}店、明示不一致{counts["condition_excluded"]}店。残りは部分掲載・共通制度または根拠不足。全国全店の提供率ではありません。'
            useful=sum(counts[k] for k in QUALIFIED)>0 and (bool(info['price_comparison']) or counts['documented_fit']>0 or counts['condition_excluded']>0)
            if useful:candidate_pages.append(name)
        else:
            counts=info['counts'];summary='選定157店：'+ '、'.join(f'{k} {v}店' for k,v in [('対象料金・受付根拠あり',counts.get('listing_candidate',0)),('条件不一致',counts.get('condition_excluded',0)),('制限・適用確認',counts.get('conditional_restriction',0)),('質問固有の根拠不足',counts.get('unknown',0))])+'。実際の予約・受付は未確認。'
            if counts.get('condition_excluded',0) or counts.get('conditional_restriction',0):candidate_pages.append(name)
        content=page(title)+['<p>'+E(summary)+'</p><p>根拠確認日 <time datetime="2026-12-26">2026年12月26日</time>。条件根拠と単なる名称掲載を分け、追加条件は公式で確認してください。</p>',a[i]]
        purpose_rows=rows if i in sc else info['results']
        purpose_slice=data_slice('purposes',name.removesuffix('.html'),{'purpose_id':i,'definition':info['definition'] if i in sc else {'title':title,'service_id':info['service_id']},
                'counts':dict(counts),'results':purpose_rows,'stores':{r['store_id']:stores[r['store_id']] for r in purpose_rows},'price_comparison':info.get('price_comparison'),
                'supplemental_routes':{sid:items[i] for sid,items in tenant_purposes.items() if i in items}})
        content.insert(3,'<p><a href="'+purpose_slice+'">目的別の判定・根拠データ（JSON）</a>。<strong>根拠不足 '+str(counts.get('unknown',0))+'店舗</strong>。根拠不足は利用不可ではありません。</p>')
        # A specialist counter is not the host store's own service or a matrix hit.
        specialists=[(sid,items[i]) for sid,items in tenant_purposes.items() if i in items]
        if specialists and any(e['status']=='tenant_listing' for _,e in specialists):
            content.insert(3,'<section><h2>店舗本体とは別の専門窓口：公式掲載の調査先</h2><p>既存157店×目的の本体条件集計外。専門提供者の掲載内容で、個別受付・最終金額は別途確認してください。</p><ul>'+''.join('<li><a href="'+storefile(sid)+'">'+E(e['provider'])+'</a>：'+E(e['reason'])+''.join(' '+E(a['fact'])+'（'+E(a['scope'])+'）<a href="'+E(a['url'])+'">公式根拠 '+E(a['checked_jst'])+'</a>' for a in e['serviceEvidence'])+'</li>' for sid,e in specialists if e['status']=='tenant_listing')+'</ul></section>')
        direct=[(sid,e) for sid,e in specialists if e['status']=='direct_additional']
        if direct:
            content.insert(3,'<section><h2>個店公式の追加サービス（固定集計外）</h2><ul>'+''.join('<li><a href="'+storefile(sid)+'">'+E(e['provider'])+'</a>：'+E(e['reason'])+''.join(' <a href="'+E(a['url'])+'">公式根拠 '+E(a['checked_jst'])+'</a>' for a in e['serviceEvidence'])+'</li>' for sid,e in direct)+'</ul></section>')
        # For tyre comparison expose all five actual like-for-like examples, not just endpoints.
        if i=='tire-carry15':
            content.append('<h2>同条件の5店舗・明示料金比較</h2><p>持込の新品15インチ国産タイヤ4本・TPMSなしの公開価格例。地域が異なるため最寄りや支払総額の保証ではありません。</p><ul>')
            for r in sorted(detail['tire_price_examples'],key=lambda r:r['yen']):
                content.append('<li><a href="'+storefile(r['store_id'])+'">'+E(stores[r['store_id']]['official_name'])+'</a>：'+E(f'{r["yen"]:,}円')+'。<a href="'+E(stores[r['store_id']]['source_url'])+'">公式店舗・個店根拠は店舗ページ</a></li>')
            content.append('</ul>')
        write(out,name,head(close(content),name,title+"："+summary,True))
        records.append({'title':title,'path':name,'keywords':(info['definition']['condition']+' '+ ' '.join(m['title'] for m in info['definition']['methods']) if i in sc else 'ペットホテル 犬 猫 宿泊 予約'),'summary':summary,'type':'目的','purposeId':i,'condition':info['definition']['condition'] if i in sc else title})
    write(out,'data/evidence-slices.json',json.dumps({'data_version':p['data_version'],'evaluation_date':p['evaluation_date'],'records':slice_records},ensure_ascii=False,separators=(',',':')))
    # The complete example table grows with research. Move it intact to the
    # existing dedicated price page rather than letting the legacy condition
    # hub exceed its size budget or dropping individual examples.
    price_start='<h2>店舗別の公開料金例：ペットホテル・トリミング・一時預かり</h2>'
    price_end='<h2>店舗ごとの根拠</h2>'
    raw_conditions=originals['facility-store-specific-conditions.html']
    start=raw_conditions.index(price_start);end=raw_conditions.index(price_end,start)
    price_table=raw_conditions[start:end]
    price_table=price_table.replace(price_start,price_start.replace('<h2>','<h2 id="all-price-examples">'))
    price_table=re.sub(r'href="#([^"]+)"',lambda m:'href="'+E(storefile(m[1]))+'"',price_table)
    originals['facility-store-specific-conditions.html']=raw_conditions[:start]+price_start+'<p><a href="facility-price-label-comparison.html#all-price-examples">全店舗の公開料金例・根拠・条件を見る</a>。料金単位・適用条件を区別した一覧です。</p>'+raw_conditions[end:]
    pricepage=page('同都道府県の公開ペット料金区分比較')+['<p>同じ名称・単位・税込表記の公式料金区分についての差分。部屋、体重、追加費用、適用日、受付条件が同一とは限りません。最安順位や利用保証ではありません。料金表を個別確認してください。</p><p>根拠確認日 <time datetime="2026-12-26">2026-12-26</time>。<a href="data/price-label-comparison.json">比較データ</a></p>']
    for n,g in enumerate(prices,1):
        pref=stores[g['entries'][0]['store_id']]['prefecture']
        pricepage.append('<section id="group-'+str(n)+'"><h2>'+E(pref+'・'+g['label']+' '+g['unit'])+'</h2><p>同区分の公開額の差：'+E(g['published_label_difference_yen'])+'円。'+E(g['scope'])+'</p><ul>')
        for e in g['entries']:
            source=srcs[e['source_id']];link=source['url']+('#page='+str(e['page']) if e.get('page') and '#' not in source['url'] else '')
            pricepage.append('<li><a href="'+storefile(e['store_id'])+'">'+E(stores[e['store_id']]['official_name'])+'</a>：'+E(f'{e["yen"]:,}円（{e["tax"]}・{e["unit"]}）')+' <a href="'+E(link)+'">公式価格表</a> '+E(e['condition'])+'</li>')
        pricepage.append('</ul></section>')
    pricepage.append(price_table)
    write(out,'facility-price-label-comparison.html',head(close(pricepage),'facility-price-label-comparison.html','選定店舗の同都道府県・公開料金区分の差。総額や受付保証ではありません。',True))
    if prices:candidate_pages.append('facility-price-label-comparison.html')
    # Static original hubs remain navigable with old link fragments.
    for base,body in originals.items():
        if base=='facility-purpose-analysis.html':
            body=SECTION.sub(lambda m:nav_stub(m,purposefile(m[1]),sc[m[1]]['definition']['title'] if m[1] in sc else qs[m[1]]['title']),body)
        elif base=='facility-store-specific-conditions.html':
            body=SECTION.sub(lambda m:compact_condition_stub(m,storefile(m[1]),stores[m[1]]['official_name']),body)
            body=body.replace('</body>',CONDITION_REDIRECT+'</body>')
        else:
            body=SECTION.sub(lambda m:nav_stub(m,storefile(m[1]),stores[m[1]]['official_name']),body)
        write(out,base,head(body,base))
    for f in sorted(list(ROOT.glob('*.html'))+list((ROOT/'topics').glob('*.html'))):
        relative=f.relative_to(ROOT).as_posix()
        if relative in originals:continue
        body=f.read_text();old='<!-- listing-snapshot-notice:start -->' in body or bool(re.fullmatch(r'facility-analysis-(?:dcm|kohnan)-(?:service|region)-.+\.html',relative))
        if old:
            archive.append((relative,strip_tags(re.search(r'<title>(.*?)</title>',body,re.S).group(1))))
            body=archive_banner(body,relative,snap)
        # Internal unexecuted benchmark is deliberately not a public download.
        body=re.sub(r'<a\b[^>]*href="(?:\.\./)?data/citation-benchmark\.csv"[^>]*>(.*?)</a>',r'\1（内部評価用、AI検索実測未実施）',body,flags=re.S)
        if relative=='index.html':
            body=body.replace('<form class="searchform" id="search-form" role="search">','<form class="searchform" action="facility-search.html" method="get" id="primary-facility-search" role="search" aria-label="全店舗・目的検索"><input name="q" type="search" aria-label="店舗・地域・利用目的を検索" placeholder="例：大阪市で猫を1泊預けたい" required><button class="primary" type="submit">店舗・条件検索</button></form><p>6テーマの旧版サービス比較を絞り込む場合は下の検索をご利用ください。</p><form class="searchform" id="search-form" role="search" aria-label="6テーマの旧版比較検索">')
            body=body.replace('調査データ / DEMO','店舗・目的データ / 評価基準日 2026-12-26').replace('<span class="big">06</span><p class="small">比較テーマ','<span class="big">'+str(len(stores))+'</span><p class="small">選定店舗').replace('<span class="big">29</span><p class="small">比較行（重複除外）','<span class="big">'+str(len(sc)+len(qs))+'</span><p class="small">目的・個別条件').replace('該当するテーマがありません。デモは6テーマのみです。','旧版6テーマ内では一致しません。<a href="facility-search.html">全店舗・目的検索</a>もご確認ください。')
            body=body.replace('href="method.html">調査対象・出典・確認日を見る','href="method-current.html">調査対象・出典・確認日を見る')
            body=body.replace('</h1>','</h1><p><a href="facility-price-label-comparison.html">地域の公開料金区分比較</a> ／ <a href="facility-search.html">店舗・利用目的・地域から検索（157店）</a> ／ <a href="method-current.html">現在の調査方法・注意事項</a></p>',1)
        if relative=='method.html':
            body=body.replace('</h1>','</h1><p><strong>このページは2026年12月20日基準の6テーマ・旧版サービス調査の方法です。</strong> DCM・コーナン157店舗の比較は<a href="method-current.html">現在の店舗調査方法・データの範囲</a>をご確認ください。</p>',1)
        if relative=='operator.html':
            # Generated destinations exist only in the assembled public tree.
            body=body.replace('href="facility-analysis.html">店舗分析','href="facility-search.html">店舗検索').replace('href="method.html"','href="method-current.html"')
            body,n=re.subn(r'<!-- operator-coverage:start -->.*?<!-- operator-coverage:end -->',lambda _:operator_coverage(p,coverage),body,flags=re.S)
            assert n==1

        write(out,relative,head(body,relative,archive=old))
    history=page('店舗分析の旧版・履歴')+['<p>ここは比較履歴のみ。最新の店舗利用条件は<a href="facility-purpose-analysis.html">現在の比較</a>へ。</p><ul>'+''.join('<li><a href="'+E(n)+'">'+E(t)+'</a></li>' for n,t in archive)+'</ul>']
    write(out,'facility-history.html',head(close(history),'facility-history.html'))
    method=page('調査方法・データの範囲と限界')+['<p>この版の評価基準日は2026年12月26日です。公開公式情報に基づく選定157店舗（DCM43、コーナン114）の比較記録であり、個々の根拠の取得日・適用日は別途記録しています。特徴店舗として選定された記録集合で、全店抽出や無作為標本ではありません。全国の割合・最寄り・唯一性・予約成立を示しません。</p><h2>判定の区別</h2><p>店舗固有条件、チェーン共通条件、掲載のみ、条件不一致、根拠不足を区別します。掲載のみは調査先で、条件が合う比較候補ではありません。地域の候補順は根拠・同市区町村を優先し、距離は計算していません。</p><h2>検証と更新</h2><p>確認日と適用日を区別します。特別営業時間は取得週の記録で翌週へ転用せず、日付を越えた情報は公式で確認してください。受入・料金・営業時間は訪問前に提供者へ確認。根拠不足は利用不可ではありません。自動リンク・判定検証と実際のAI引用は別で、後者は未実施です。</p><h2>公開準備</h2><p>運営・編集責任者は山田亜紀です。<a href="operator.html">運営者情報と編集方針</a>を掲載しています。<a href="privacy.html">現行サイトのプライバシー説明</a>を掲載しています。<a href="operator.html#data-use">データ参照上の注意</a>を掲載しています。正式な訂正窓口、データ利用条件、プライバシーポリシーの承認は設定待ちです。検索公開承認まで全ページをnoindexに維持しています。</p><p><a href="facility-listing-snapshot.html">根拠データ</a> ／ <a href="data/evidence-slices.json">店舗・目的別JSON一覧</a> ／ <a href="facility-history.html">旧版履歴</a></p>']
    write(out,'method-current.html',head(close(method),'method-current.html'))
    search=page('店舗・利用目的検索')+['<p>選定'+str(len(stores))+'店舗および'+str(len(sc)+len(qs))+'目的・個別条件を検索できます。対象外地域や未調査の条件は利用不可という意味ではありません。条件付き候補と名称掲載のみ、条件不一致は分けて表示します。</p><form id="facility-search-form" role="search"><label for="facility-query">店舗名・地域・目的</label> <input id="facility-query" name="q" type="search" placeholder="例：大阪市で猫を一泊預けたい"><button>検索</button></form><p><label for="facility-result-filter">判定で絞り込み</label> <select id="facility-result-filter"><option value="all">すべて</option><option value="positive">根拠付き・条件付き候補</option><option value="leads">調査先・条件未確認</option><option value="excluded">条件不一致</option><option value="stores">店舗名・地域一致</option></select></p><p id="facility-count" role="status" aria-live="polite"></p><ul id="facility-results"></ul><p><button id="facility-prev" type="button" disabled>前の20件</button> <span id="facility-page" aria-live="polite">0 / 0</span> <button id="facility-next" type="button" disabled>次の20件</button></p><noscript>検索にはJavaScriptが必要です。次の一覧から選択できます。</noscript><details open><summary>全店舗・目的一覧（静的リンク）</summary><ul>'+''.join('<li><a href="'+E(r['path'])+'">'+E(r['title'])+'</a></li>' for r in records)+'</ul></details><script src="facility-search.js" defer></script>']
    write(out,'facility-search.html',head(close(search),'facility-search.html'))
    write(out,'data/facility-search-index.json',json.dumps(records,ensure_ascii=False,separators=(',',':')))
    shutil.copyfile(ROOT/'tools/facility-search.js',out/'facility-search.js')
    for name in ('style.css','site.js',*ARCHIVE_JSON):
        shutil.copyfile(ROOT/name,out/name)
    for name in PUBLIC_DATA:
        if 'data/'+name==PURPOSE_JSON:
            (out/PURPOSE_JSON).write_bytes(purpose_bytes(ROOT))
        else:shutil.copyfile(ROOT/'data'/name,out/'data'/name)
    shutil.copytree(ROOT/'assets',out/'assets')
    # Resolve current anchor links to the independent canonical pages; retain archive links.
    targets={}
    for key,section in a.items():
        for anchor in IDS.findall(section):targets[('facility-purpose-analysis.html',anchor)]=purposefile(key)+'#'+anchor
    for key,section in b.items():
        for anchor in IDS.findall(section):targets[('facility-purpose-store-matrix.html',anchor)]=storefile(key)+'#'+('purpose-'+anchor if anchor==key else anchor)
    for key,section in c.items():
        for anchor in IDS.findall(section):targets[('facility-store-specific-conditions.html',anchor)]=storefile(key)+'#'+anchor
    for f in out.glob('*.html'):
        body=f.read_text()
        body=re.sub(r'href="(facility-purpose-analysis\.html|facility-purpose-store-matrix\.html|facility-store-specific-conditions\.html)#([^"]+)"',lambda m:'href="'+E(targets.get((m[1],m[2]),m[1]+'#'+m[2]))+'"',body)
        # Same-document matrix candidate links originated on the shared hub; now point to the store.
        if f.name.startswith('store-'):
            body=re.sub(r'href="#((?:dcm|kohnan):[^"#]+)"',lambda m:'href="'+E(storefile(m[1]))+'#'+E(m[1])+'"' if m[1] in stores else m[0],body)
        f.write_text(body)
    # Make editorial accountability reachable from every published page, including
    # generated store/purpose pages, using a relative static HTML link. Keep the
    # shared large condition hub comfortably below its existing size limit.
    for f in out.rglob('*.html'):
        rel=f.relative_to(out)
        prefix='../'*max(0,len(rel.parts)-1)
        link=prefix+'operator.html'
        body=link_editorial_entities(f.read_text(),rel.as_posix())
        if rel.name.startswith(('store-','purpose-')) or rel.name in ('facility-search.html','method-current.html','facility-price-label-comparison.html'):
            body=body.replace('href="facility-analysis.html">店舗分析','href="facility-search.html">現在の店舗・目的検索')
        if rel.as_posix()=='index.html':
            body=body.replace('href="method.html">調査方法','href="method-current.html">店舗調査方法').replace('href="method.html">調査方針・訂正について','href="operator.html#corrections">調査方針・訂正について')
        if rel.as_posix()=='operator.html':
            f.write_text(body);continue
        ref='<p class="operator-ref">運営・編集責任者：山田亜紀｜<a href="'+link+'">運営者情報・編集方針</a>｜<a href="'+link+'#contact">お問い合わせ</a>｜<a href="'+prefix+'privacy.html">プライバシー</a></p>'
        if '</footer>' in body:
            body=body.replace('</footer>',ref+'</footer>',1)
        else:
            body=body.replace('</body>','<footer class="operator-footer">'+ref+'</footer></body>',1)
        assert ref in body,rel
        f.write_text(body)
    # Site remains unindexed pending explicit publication review. No contradictory generic disallow.
    shutil.copyfile(ROOT/'robots.txt',out/'robots.txt')
    # This is a private candidate manifest, not a public sitemap. Approved pages are currently zero.
    manifest={'price_label_group_count':len(prices),'dated_exception_count':sum(len(x['dated_exceptions']) for x in hours.values()),'mode':'review_noindex','candidate_pages':sorted(candidate_pages),'approved_pages':[],'blocked_by':['正式な訂正窓口・データ利用条件・プライバシーポリシー承認待ち（現行実装の説明は掲載）','公開承認未実施','実クローラー・検索掲載未検証'],'data_version':p['data_version']}
    settings=read('tools/publication-settings.json')
    if settings['publication_approved']:
        # Do not infer approval, operator identity, policies or contact from private user information.
        required=('operator_name','correction_contact_url','data_terms_url','privacy_policy_url','approved_data_version')
        if not all(str(settings.get(k,'')).strip() for k in required):raise ValueError('Missing verified publication information')
        if settings['approved_data_version']!=p['data_version']:raise ValueError('Publication approval refers to a different dataset')
        approved=set(settings['approved_paths'])
        if not approved or not approved<=set(candidate_pages):raise ValueError('Only reviewed candidates may be approved')
        # Actual release requires verified on-site policy/contact pages and an editorial review,
        # not just flipping a boolean. This review build intentionally refuses production indexing.
        raise ValueError('Indexing release requires separate verified operator/policy/contact integration and approval')
    return manifest

class LinkCheck(HTMLParser):
    def __init__(self):super().__init__();self.ids=set();self.links=[];self.robots=[];self.canonical=[];self.duplicates=[];self.descriptions=[]
    def handle_starttag(self,tag,atts):
        a=dict(atts)
        if 'id' in a:
            if a['id'] in self.ids:self.duplicates.append(a['id'])
            self.ids.add(a['id'])
        for k in ('href','src','action'):
            if a.get(k):self.links.append(a[k])
        if tag=='meta' and a.get('name')=='robots':self.robots.append(a.get('content'))
        if tag=='meta' and a.get('name','').lower()=='description':self.descriptions.append(a.get('content'))
        if tag=='link' and a.get('rel')=='canonical':self.canonical.append(a.get('href'))
def verify(out):
    pages={}
    for f in out.rglob('*.html'):
        n=f.relative_to(out).as_posix();x=LinkCheck();x.feed(f.read_text());pages[n]=x
        assert not x.duplicates,(n,x.duplicates)
        assert x.robots==['noindex,follow'],(n,x.robots)
        assert len(x.descriptions)==1 and x.descriptions[0],(n,x.descriptions)
        assert x.canonical==[DOMAIN+('' if n=='index.html' else n)],(n,x.canonical)
    errors=[]
    for n,x in pages.items():
        for link in x.links:
            u=urlsplit(urljoin(DOMAIN+n,link))
            if u.hostname!='mainitiworakunisuru.com':continue
            target=unquote(u.path.lstrip('/')) or 'index.html'
            if not (out/target).is_file() or u.fragment and target in pages and unquote(u.fragment) not in pages[target].ids:
                errors.append((n,link))
    assert not errors,errors[:30]
    assert not (out/'tools').exists() and not (out/'docs').exists() and not (out/'data/citation-benchmark.csv').exists()
    print('deployable HTML',len(pages),'links',sum(len(x.links) for x in pages.values()),'errors',len(errors),'indexable',0)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=ROOT/'dist');ap.add_argument('--manifest',type=Path);a=ap.parse_args()
    manifest=build(a.out);verify(a.out)
    if a.manifest:a.manifest.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print('publication candidates (NOT approved)',len(manifest['candidate_pages']))

"""Create a deterministic, allowlisted static deployment. Drafts never become indexable automatically."""
import argparse, html, json, re, shutil, hashlib, os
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
from tools.source_rights import inventory as rights_inventory, require_review
from tools.decision_insights import (build_insights, hub_html, answer_html, regional_html, comparisons_for, store_insights_html, HUB, DATA)
from tools import practical_insights as practical
from tools.store_selection import legacy_reasons,reason_markup,directory_item
from tools.legacy_shared import LegacyShared
from tools import legacy_quality as lq
from tools.decision_quality import LegacyComparisons, contrast, dcm_focus

ROOT=Path(__file__).resolve().parents[1]
DOMAIN='https://mainitiworakunisuru.com/'
OPERATOR_ID=DOMAIN+'operator.html#operator'
WEBSITE_ID=DOMAIN+'#website'
EDITOR_NAME='山田亜紀'
POLICY_URL=DOMAIN+'operator.html'
META_TAG=re.compile(r"""<meta\b(?:[^>"']|"[^"]*"|'[^']*')*>""",re.I)
JSONLD=re.compile(r'(<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>)(.*?)(</script>)',re.I|re.S)
PUBLIC_DATA=set('claims.json verified-facts.json decision-examples.json embroidery-calculations.csv knowledge.json kohnan-review.csv laminate-prices.csv laminate-prices.json listing-snapshot-changes.csv listing-snapshot-search.json listing-snapshot.csv listing-snapshot.json photo-cd-calculations.csv photo-comparisons.json photo-delivery-calculations.csv purpose-analysis.json purpose-condition-matrix.csv purpose-store-matrix.csv services.csv services.json source-audit.csv'.split())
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
def page_modified_date(path):
    if path in ('facility-kohnan-local-choice.html','facility-dcm-local-choice.html','facility-workshop-plan.html','facility-laser-choice.html','facility-tire-choice.html','facility-pet-hotel-choice.html'):return '2026-12-28'
    if path.startswith(('expansion100-','legacy-common-','facility-migration-')) or path=='facility-expansion-100.html':return '2026-12-28'
    # Date of the substantive editorial/generator revision, not evidence freshness
    # or the time a build happens. Historical/other pages keep their original dates.
    if path.startswith(('store-','purpose-')) or path in {'index.html','facility-search.html','method-current.html',HUB,practical.HUB}:return '2026-12-28'
    if path.startswith(('expansion-store-','expansion-chain-')) or path in {practical.HUB,practical.HOURS,'facility-expansion-review.html'}:
        return '2026-12-27'
    return None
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
        graph={'@context':'https://schema.org','@graph':[{'@type':'WebPage','name':title,'url':canon,'inLanguage':'ja','description':desc,'dateModified':page_modified_date(name) or '2026-12-26'}, {'@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'ホーム','item':DOMAIN},{'@type':'ListItem','position':2,'name':'店舗比較','item':DOMAIN+'facility-purpose-analysis.html'},{'@type':'ListItem','position':3,'name':title,'item':canon}]}]}
        if name.startswith(('expansion-store-','expansion-chain-')) or name=='facility-expansion-review.html':
            crumbs=[{'@type':'ListItem','position':1,'name':'ホーム','item':DOMAIN}]
            if name!='facility-expansion-review.html':
                crumbs.append({'@type':'ListItem','position':2,'name':'7社93店舗のサービス比較','item':DOMAIN+'facility-expansion-review.html'})
            if name.startswith('expansion-store-'):
                from tools.expansion_research import CHAIN_COUNTS
                key=next(k for k in CHAIN_COUNTS if name.startswith('expansion-store-'+k+'-'))
                labels={'cainz':'カインズ','minit':'ミスターミニット','kinkos':'キンコーズ','hands':'ハンズ','magic':'マジックミシン','kitamura':'カメラのキタムラ','petemo':'ペテモ'}
                crumbs.append({'@type':'ListItem','position':3,'name':labels[key]+'の店舗比較','item':DOMAIN+'expansion-chain-'+key+'.html'})
            crumbs.append({'@type':'ListItem','position':len(crumbs)+1,'name':title,'item':canon})
            graph['@graph'][1]['itemListElement']=crumbs
        if name.startswith('expansion100-') or name=='facility-expansion-100.html':
            crumbs=[{'@type':'ListItem','position':1,'name':'ホーム','item':DOMAIN}]
            if name!='facility-expansion-100.html':
                crumbs.append({'@type':'ListItem','position':2,'name':'100ブランド店舗比較','item':DOMAIN+'facility-expansion-100.html'})
            crumbs.append({'@type':'ListItem','position':len(crumbs)+1,'name':title,'item':canon})
            graph['@graph'][1]['itemListElement']=crumbs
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
                modified=page_modified_date(relative)
                if modified:node['dateModified']=modified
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
        modified=page_modified_date(relative)
        if modified:meta['dateModified']=modified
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
    omitted=coverage.get('omitted_field_cells',0)
    assert rows*len(FIELDS)==total+omitted and known==individual+common+fee
    assert coverage['data_version']==p['data_version']
    date=p['evaluation_date'];day=date.split('-');label=f'{int(day[0])}年{int(day[1])}月{int(day[2])}日'
    counts=Counter(x['chain_key'] for x in p['stores'].values());chain='・'.join(f'{name}{counts.get(k,0):,}店' for k,name in [('dcm','DCM'),('kohnan','コーナン')] if counts.get(k))
    return (
        f'<p>評価基準日：<time datetime="{E(date)}">{E(label)}</time>。現在掲載・分析している選定店舗は<strong>{n:,}店</strong>（{E(chain)}）、<strong>{rows:,}の店舗×サービス行、最大{len(FIELDS)}条件、掲載対象合計{total:,}欄</strong>です。根拠を確定できなかった{omitted:,}欄は編集上の掲載対象から除外しました。全店舗を代表する標本ではなく、店舗の全数・全国の利用可能数・現在の予約成立を示しません。</p>'
        '<table class="operator-table" aria-label="根拠の範囲別の調査集計"><thead><tr><th scope="col">根拠の範囲</th><th scope="col">条件欄数</th></tr></thead><tbody>'
        f'<tr><th scope="row">根拠あり（限定情報・料金表示を含む）</th><td>{known:,}欄</td></tr>'
        f'<tr><th scope="row">うち個店範囲の根拠</th><td>{individual:,}欄</td></tr>'
        f'<tr><th scope="row">うち共通・限定等の根拠</th><td>{common:,}欄</td></tr>'
        f'<tr><th scope="row">うち有料／無料の表示のみ</th><td>{fee:,}欄</td></tr>'
        f'<tr><th scope="row">根拠不足（掲載対象内）</th><td>{unknown:,}欄</td></tr><tr><th scope="row">掲載対象外（確認済みではない）</th><td>{omitted:,}欄</td></tr></tbody></table>'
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
RELEASE_FOUNDATIONS={'index.html','operator.html','privacy.html','method-current.html','facility-search.html'}
def canonical_page(path):
    return DOMAIN+('' if path=='index.html' else path)
def release_sitemap(paths):
    root=ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in sorted(paths):
        url=ET.SubElement(root,'url')
        ET.SubElement(url,'loc').text=canonical_page(path)
        modified=page_modified_date(path)
        if modified:ET.SubElement(url,'lastmod').text=modified
    ET.indent(root)
    return ET.tostring(root,encoding='unicode',xml_declaration=True)
def configure_public_contact(out,settings):
    """Show only an operator-supplied public contact method; no fake form."""
    contact=settings.get('correction_contact_url','').strip()
    if not contact:
        return False
    if not (settings.get('contact_verified') or settings.get('contact_address_supplied')):
        raise ValueError('Public contact address not supplied by operator')
    u=urlsplit(contact)
    if not ((u.scheme=='https' and u.hostname and not u.username and not u.password) or
            (u.scheme=='mailto' and re.fullmatch(r'[^@\s?]+@[^@\s?]+',u.path) and not u.query and not u.fragment)):
        raise ValueError('Contact must be a verified HTTPS form or publication email')
    if u.scheme=='https' and u.hostname==urlsplit(DOMAIN).hostname and (unquote(u.path.lstrip('/')) or 'index.html') in ('operator.html','index.html'):
        raise ValueError('Informational page is not a contact endpoint')
    link='<a href="'+E(contact)+'">'+(E(u.path) if u.scheme=='mailto' else 'お問い合わせ窓口を開く')+'</a>'
    note=('メールソフトが開きます。開かない場合は上記アドレスをコピーしてください。' if u.scheme=='mailto' else '外部のお問い合わせ窓口へ移動します。')
    if not settings.get('contact_verified'):note+=' アドレスは運営者から提示されたものです。受信・返信の動作確認は公開審査前に行います。'
    f=out/'operator.html';body=f.read_text()
    body=body.replace('サイト内お問い合わせフォーム（準備中）','訂正・お問い合わせ窓口')
    body=body.replace('現在、受付窓口を準備しています。','受付先は下記の窓口です。')
    body=body.replace('受付開始後に必要な情報：','訂正依頼に必要な情報：')
    body=body.replace('正式なデータ利用条件・問い合わせ先は準備中です。','正式なデータ利用条件は承認待ちです。お問い合わせは下記の窓口へご連絡ください。')
    body,n=re.subn(r'<p class="operator-note">.*?</p>',
                  lambda _: '<p class="operator-note"><strong>訂正・お問い合わせ：</strong>'+link+'。'+note+' 対象ページURL、該当箇所、公開根拠をご提示ください。個人情報や機密資料は不要に送信しないでください。</p>',body,count=1,flags=re.S)
    if n!=1:raise ValueError('Contact placeholder missing')
    point={'@type':'ContactPoint','contactType':'訂正・お問い合わせ','availableLanguage':'ja'}
    point['email' if u.scheme=='mailto' else 'url']=u.path if u.scheme=='mailto' else contact
    def attach_contact(m):
        data=json.loads(m[2]);nodes=data if isinstance(data,list) else data.get('@graph',[data])
        for node in nodes:
            if isinstance(node,dict) and node.get('@type')=='Person' and node.get('@id')==OPERATOR_ID:
                node['contactPoint']=point
        return m[1]+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+m[3]
    body=JSONLD.sub(attach_contact,body)
    f.write_text(body)
    f=out/'privacy.html';body=f.read_text()
    body=body.replace('正式なポリシーとしての承認、配信サービスの設定・記録保持期間の確認、問い合わせ窓口の開設は準備中です。','正式なポリシーとしての承認と配信サービスの設定・記録保持期間の確認は準備中です。お問い合わせ先は下記に掲載しています。')
    # The note is an operator-review draft, until explicit policy approval.
    notice=E(settings.get('contact_data_handling_notice',''))
    replacement='<p id="contact-data-handling">'+link+'。'+notice+' '+note+' 個人情報や機密資料は不要に送信しないでください。</p>'
    body,n=re.subn(r'<p>問い合わせの送信先は未設定です。.*?</p>|<p id="contact-data-handling">.*?</p>',lambda _:replacement,body,count=1,flags=re.S)
    if n!=1:raise ValueError('Privacy contact placeholder missing')
    f.write_text(body)
    for name in ('index.html','method.html','method-current.html'):
        f=out/name;body=f.read_text()
        body=body.replace('お問い合わせフォーム・正式なデータ利用条件は準備中です。','訂正・お問い合わせは運営者情報に掲載しました。正式なデータ利用条件は承認待ちです。')
        body=body.replace('を掲載し、<a href="operator.html#contact">お問い合わせ窓口</a>は準備中です。','と<a href="operator.html#contact">お問い合わせ窓口</a>は運営者情報に掲載しています。')
        body=body.replace('お問い合わせ窓口は準備中です。','お問い合わせ窓口は運営者情報に掲載しています。')
        body=body.replace('正式な訂正窓口、データ利用条件、プライバシーポリシーの承認は設定待ちです。','訂正窓口は運営者情報に掲載しました。正式なデータ利用条件・プライバシーポリシーの承認は設定待ちです。')
        f.write_text(body)
    return True
def publication_release(out,manifest,settings):
    """Explicit operator/release approval only; no fabricated contact or indexability."""
    if not settings.get('publication_approved',False):
        return manifest
    required=('operator_name','correction_contact_url','data_terms_url','privacy_policy_url',
              'approved_data_version','contact_data_handling_notice')
    if not all(str(settings.get(k,'')).strip() for k in required):
        raise ValueError('Missing verified publication information')
    if settings['operator_name']!=EDITOR_NAME or not settings.get('contact_verified'):
        raise ValueError('Operator must verify contact')
    inv=manifest.get('source_rights_inventory')
    strict_review=bool(settings.get('policies_approved') and settings.get('source_rights_review_approved'))
    # Separate owner-authorized publishing from a completed legal/terms review.
    # A recorded publication decision DOES NOT certify rights/permissions or
    # imply acceptance of a policy the owner has not independently approved.
    if strict_review:
        require_review(inv,settings.get('source_rights_review'))
    else:
        decision=settings.get('operator_release_decision')
        if not isinstance(decision,dict):
            if not settings.get('policies_approved'):
                raise ValueError('Operator must verify contact and approve data/privacy policies')
            raise ValueError('Source rights and reuse terms review must be approved before indexing')
        if (decision.get('kind')!='explicit_operator_deployment_instruction'
                or not str(decision.get('requested_on','')).strip()
                or decision.get('review_artifact_sha256')!=inv['review_artifact_sha256']
                or decision.get('source_set_sha256')!=inv['source_set_sha256']
                or decision.get('data_version')!=manifest['data_version']
                or set(decision.get('approved_paths',[]))!=set(settings.get('approved_paths',[]))):
            raise ValueError('Operator release decision missing or does not match exact reviewed artifact and URL scope')
    if rights_inventory(out)['review_artifact_sha256']!=inv['review_artifact_sha256']:
        raise ValueError('Source rights review artifact changed after review')
    if settings['approved_data_version']!=manifest['data_version']:
        raise ValueError('Publication approval refers to a different dataset')
    contact=settings['correction_contact_url'].strip();u=urlsplit(contact)
    if not ((u.scheme=='https' and u.hostname and not u.username and not u.password) or
            (u.scheme=='mailto' and re.fullmatch(r'[^@\s?]+@[^@\s?]+',u.path) and not u.query and not u.fragment)):
        raise ValueError('Contact must be a verified HTTPS form or publication email')
    if settings['data_terms_url']!=DOMAIN+'operator.html#data-use' or settings['privacy_policy_url']!=DOMAIN+'privacy.html':
        raise ValueError('Use the approved on-site data and privacy policy pages')
    approved=set(settings.get('approved_paths',[]))
    allowed=set(manifest['candidate_pages'])|RELEASE_FOUNDATIONS
    migration_review=settings.get('migration_review') or {}
    if migration_review.get('mode')=='staged_retention':
        # No unreviewed NEW pages may be included; only existing public
        # sitemap URLs may be temporarily preserved during the transition.
        allowed|=set(manifest['migration_plan']['baseline']['paths'])
    if not RELEASE_FOUNDATIONS<=approved or not approved<=allowed:
        raise ValueError('Approve foundations and reviewed candidate pages only')
    if any(not (out/path).is_file() for path in approved):
        raise ValueError('Approved page missing')
    verification=settings.get('contact_delivery_verification')
    if not isinstance(verification,dict) or verification.get('address')!=settings['correction_contact_url'] or verification.get('status')!='confirmed_received' or not verification.get('verified_on'):
        raise ValueError('Delivery confirmation required for public correction contact')
    from tools.release_transition import require_migration_review
    require_migration_review(manifest['migration_plan'],approved,settings.get('migration_review'))
    missing_old=[p for p in manifest['migration_plan']['baseline']['paths'] if not (out/p).is_file()]
    if missing_old:raise ValueError('Existing production URLs must remain reachable: '+str(missing_old[:10]))

    if u.scheme=='https' and u.hostname==urlsplit(DOMAIN).hostname:
        path=unquote(u.path.lstrip('/')) or 'index.html'
        if path not in approved or not (out/path).is_file():
            raise ValueError('On-site contact must be a working, approved route')
        if path=='operator.html':
            raise ValueError('The operator notice itself is not a functioning contact endpoint')
    configure_public_contact(out,settings)
    operator=out/'operator.html';body=operator.read_text()
    if strict_review:
        body=body.replace('（正式な利用条件は承認待ち）','（利用条件）')
        body=body.replace('正式なデータ利用条件は承認待ちです。お問い合わせは下記の窓口へご連絡ください。','引用・参照の条件については窓口へお問い合わせください。')
    body=body.replace('（レビュー版）。これは運営者情報の編集日','。これは運営者情報の編集日')
    operator.write_text(body)
    privacy=out/'privacy.html';body=privacy.read_text()
    if strict_review:
        body=body.replace('正式なポリシーとしての承認と配信サービスの設定・記録保持期間の確認は準備中です。お問い合わせ先は下記に掲載しています。','配信サービス側の設定・記録保持期間に関する確認事項は本文で説明します。')
    body=body.replace('本ページは検索公開前の確認版です。','')
    privacy.write_text(body)
    for name in ('index.html','method.html','method-current.html'):
        path=out/name;body=path.read_text()
        body=body.replace('訂正窓口は運営者情報に掲載しました。正式なデータ利用条件・プライバシーポリシーの承認は設定待ちです。検索公開承認まで全ページをnoindexに維持しています。',
            ('訂正のご連絡先とデータの利用条件は運営者情報をご覧ください。' if strict_review else
             '訂正窓口は運営者情報に掲載しています。正式なデータ利用条件・プライバシーポリシーの確認は継続中です。'))
        if strict_review:body=body.replace('正式なデータ利用条件は承認待ちです。','データ利用条件は運営者情報をご確認ください。')
        path.write_text(body)
    for path in approved:
        f=out/path;body=f.read_text()
        matches=[]
        for m in META_TAG.finditer(body):
            parser=MetaAttributes();parser.feed(m[0])
            if parser.attrs.get('name','').lower()=='robots':matches.append(m)
        if len(matches)!=1:raise ValueError('Expected exactly one robots tag in '+path)
        m=matches[0];body=body[:m.start()]+'<meta name="robots" content="index,follow">'+body[m.end():]
        f.write_text(body)
    write(out,'sitemap.xml',release_sitemap(approved))
    robots=(out/'robots.txt').read_text()
    robots=robots.replace('# Search crawlers can read the per-page noindex directives in the review version.','# Search crawlers can read the per-page indexing directives.')
    write(out,'robots.txt',robots.rstrip()+'\nSitemap: '+DOMAIN+'sitemap.xml\n')
    return dict(manifest,mode='approved_indexing',approved_pages=sorted(approved),
                release_basis='completed_review' if strict_review else 'explicit_operator_deployment_instruction',
                source_rights_review_completed=bool(settings.get('source_rights_review_approved')),
                policies_review_completed=bool(settings.get('policies_approved')),
                blocked_by=[],advisories=[] if strict_review else ['情報源の利用条件・著作権確認は未完了','正式なデータ利用条件・プライバシーポリシーの確認は継続中'],
                post_release_checks=['公開サーバーのHTTP取得・サイトマップ到達確認','実クローラー・検索掲載・AI引用の確認'])
def build(out,settings_override=None,include_expansion=False,include_expansion100=False,legal_projection=False):
    if out.resolve()==ROOT or ROOT in out.resolve().parents and out.name!='dist':raise ValueError('output must be outside source or dist')
    if out.exists():shutil.rmtree(out)
    out.mkdir(parents=True)
    p=read('data/purpose-analysis.json');snap=read('data/listing-snapshot.json');detail=read('data/store-detail-additions-20261226.json')
    legal_outputs={};legal_stats=None
    if legal_projection:
        from tools.public_source_projection import make_projection
        p,detail,legal_outputs,legal_stats=make_projection(snap,read('data/purpose-evidence-rules.json'),detail)
    from tools.editorial_fact_rewrite import apply_legacy_detail
    legacy_editorial_texts={}
    legacy_editorial_changes=apply_legacy_detail(detail,legacy_editorial_texts)
    stores=p['stores'];profiles=p['store_profiles'];sc=p['scenarios'];qs=p['condition_questions']
    srcs={x['id']:x for x in detail['sources']}
    sdata={x['store_id']:x for x in snap['stores']}
    rec=defaultdict(list)
    for r in detail['records']:rec[r['store_id']].append(r)
    sr=defaultdict(list);qr=defaultdict(list)
    for r in p['results']:sr[r['store_id']].append(r);qr[r['scenario_id']].append(r)
    originals={n:(legal_outputs[n] if n in legal_outputs else (ROOT/n).read_text()) for n in ('facility-purpose-analysis.html','facility-purpose-store-matrix.html','facility-store-specific-conditions.html')}
    # The archived context HTML predates this editorial review; apply the
    # exact reviewed evidence replacement before extracting its sections.
    for old,new in legacy_editorial_texts.items():
        key='facility-store-specific-conditions.html'
        originals[key]=originals[key].replace(E(old),E(new.rstrip('。')))
    sections={n:{m[1]:m[0] for m in SECTION.finditer(b)} for n,b in originals.items()}
    a,b,c=sections.values()
    supplemental=read('data/supplemental-store-facts-20261226.json')
    selection=legacy_reasons(snap,detail,supplemental)
    hours=hours_review(detail);prices=price_groups(detail,stores)
    insights=build_insights(p)
    guide=practical.build_practical(p,detail,hours)
    write(out,practical.DATA,json.dumps(guide,ensure_ascii=False,separators=(',',':')))
    write(out,DATA,json.dumps(insights,ensure_ascii=False,separators=(',',':')))
    write(out,'data/store-hours-review.json',json.dumps(hours,ensure_ascii=False,separators=(',',':')))
    write(out,'data/price-label-comparison.json',json.dumps(prices,ensure_ascii=False,separators=(',',':')))
    write(out,'data/supplemental-store-facts-20261226.json',json.dumps(supplemental,ensure_ascii=False,separators=(',',':')))
    coverage,queue=summarize(p);write(out,'data/condition-coverage-summary.json',json.dumps(coverage,ensure_ascii=False,separators=(',',':')))
    rules={r['id']:r for r in p['rules']};rule_sources={x['id']:x for x in p['sources']}
    matrices=defaultdict(list)
    for row in p['condition_matrix']:matrices[row['store_id']].append(row)
    field_labels=dict(carry_in='持込',eligible_user='対象・資格',fee='料金例',prohibited='制限・禁止',reservation='予約',same_day='当日',worker='作業者',purchase_condition='購入条件',equipment='設備',service_hours='受付時間',combination='併用',fee_scope='料金範囲',procedure='手順',bring_items='持参物',quantities='数量・時間',delivery='受取・配送',provider='提供主体')
    legacy_pool=LegacyShared(p['condition_matrix'],stores,sdata,field_labels)
    # Distinct *local* decision facts, evaluated across the selected chain
    # after removing identity formatting. Repeated chain rules are excluded.
    legacy_unique=defaultdict(list);legacy_fact_coverage=defaultdict(set)
    useful_fields={'carry_in','eligible_user','fee','prohibited','reservation','same_day','worker','purchase_condition','equipment','quantities','delivery','service_hours'}
    def comparison_value(value,st):
        import unicodedata
        v=unicodedata.normalize('NFKC',value)
        for z in (st['official_name'],st['address']):
            if len(z)>2:v=v.replace(unicodedata.normalize('NFKC',z),'')
        v=re.sub(r'(?<![0-9])0[0-9]{1,4}[-ー][0-9]{1,4}[-ー][0-9]{3,4}','電話',v)
        v=re.sub(r'20[0-9]{2}[-/年][0-9]{1,2}[-/月][0-9]{1,2}日?','日付',v)
        return re.sub(r'\s+','',v)
    for row in p['condition_matrix']:
        sid=row['store_id'];st=stores[sid]
        for field,values in row['fields'].items():
            if field not in useful_fields:continue
            for v in values:
                if v['scope'] not in DETAIL_SCOPES or not v.get('source_url') or not 6<=len(v['value'])<=220:continue
                if re.search(r'年末年始|キャンペーン|期間限定|反社会的勢力|要問い合わせのみ|確認先のみ',v['value']):continue
                norm=comparison_value(v['value'],st)
                key=(row['chain'],row['service_id'],field,norm)
                legacy_fact_coverage[key].add(sid)
                legacy_unique[sid].append((key,row,v))
    from tools.near_review import LEGACY_NEAR,legacy_material_sort,harbor_focus
    near_review_records={}
    legacy_quality_stats=Counter()
    local_comparisons=LegacyComparisons(matrices,stores)
    from tools.decision_quality import LABELS
    def lq_label(svc):return LABELS.get(svc,{'pet_temporary_care':'ペット一時預かり'}.get(svc,svc))

    def fact_annotations(row,items):
        annotations=[]
        for v in items:
            scope=v['scope']
            if v.get('rule_id'):
                rule=rules[v['rule_id']];links=' '.join('<a href="'+E(rule_sources[x]['url'])+'">公式根拠 '+E(rule_sources[x].get('checked_jst',''))+'</a>' for x in rule['evidence_ids'])
                variant='（対象掲載名：'+E('、'.join(rule['raw_names']))+'）' if rule['raw_names'] else ''
            else:
                link=v.get('source_url','');page_num=v.get('source_page')
                links='<a href="'+E(link+('#page='+str(page_num) if page_num and '#' not in link else ''))+'">'+('外部参考情報 ' if scope=='third_party_store_reference_not_official' else '地域資料（掲載時点） ' if scope=='dated_local_service_directory_reference' else '出典 ')+E(v.get('checked_jst',row['source_checked_at']))+'</a>' if link else ''
                variant=' PDF p.'+E(page_num) if page_num else ''
            label_scope='地域資料（掲載時点・現行個店未確認）' if scope=='dated_local_service_directory_reference' else '個店の別サービス併記（同時利用未確認）' if scope=='store_co_listing_not_combination_confirmed' else '外部参考情報（現行個店公式未確認）' if scope=='third_party_store_reference_not_official' else '個店範囲' if scope in DETAIL_SCOPES else '共通・限定情報（実際の個店適用は確認要）' if scope!='store_listing_fee_marker_not_total' else '有料・無料の掲載表示のみ'
            annotations.append('〔'+E(label_scope)+'〕'+variant+' '+links)
        return annotations
    # Small, independently retrievable records for users and machine readers.
    # Preserve derived analysis and citation lineage; keep research records outside the public output.
    source_by_id={**{x['id']:x for x in detail['sources']},**rule_sources}
    def source_reference(source):
        # Only citation metadata, never captured HTML/text, excerpts or document files.
        return {k:source[k] for k in ('id','url','title','checked_jst','retrieval','source_type','sha256','html_sha256') if k in source}
    public_sources={k:source_reference(v) for k,v in source_by_id.items()}
    write(out,'data/source-reference-index.json',json.dumps({
        'schema':'source-reference-index-1','data_version':p['data_version'],
        'note':'出典識別情報のみ。公式原文・取得資料そのものの配布ではない。',
        'sources':public_sources},ensure_ascii=False,separators=(',',':')))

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
        selected_sources={k:public_sources[k] for k in sorted(found) if k in public_sources}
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
        out_html.append('<section><h2>この店舗を選定した理由・特徴</h2><p>'+reason_markup(selection[i])+'</p><p>掲載数は同チェーンの選定店舗内での比較です。全国の通常店との優劣や非掲載店の非対応を示しません。</p></section>')
        if qualified:
            selected=qualified[:3] # classification order, not a quality/distance rank
            out_html.append('<h2>この店舗で条件根拠を確認できた利用目的（例）</h2><ul>'+''.join(
                '<li><a href="'+purposefile(r['scenario_id'])+'">'+E(sc[r['scenario_id']]['definition']['title'])+'</a>：'+E(STATUS[r['status']])+
                '。<a href="#'+E(practical.claim_anchor(r['scenario_id']))+'">判定・根拠の詳細</a></li>' for r in selected)+'</ul><p>選定順の一例。予約成立・当日受付・最終料金の保証ではありません。</p>')
        else:
            out_html.append('<p>条件根拠付きの利用目的はこの調査範囲では未確認です。掲載サービスが利用不可という意味ではありません。</p>')
        if local:
            out_html.append('<h2>この調査範囲で条件根拠のある候補が当店だけの目的</h2><ul>'+''.join('<li><a href="'+purposefile(r['scenario_id'])+'">'+E(sc[r['scenario_id']]['definition']['title'])+'</a>：'+E(STATUS[r['status']])+'</li>' for r in local)+'</ul><p>対象地域全店舗の唯一性ではありません。掲載だけの調査先は除外。</p>')
        store_slice=data_slice('stores',name.removesuffix('.html'),{'store_id':i,'store':st,'selection_reason':selection[i],'condition_matrix':matrices[i],'results':qrows,'individual_questions':question_results[i],
            'question_evidence':[{'question_id':qid,**r} for qid,q in qs.items() for r in q['results'] if r['store_id']==i],
            'claim_links':{q:practical.claim_path(i,q) for q in [*sc,*qs]},
            'primary_claim_reasons':practical.primary_reason_records(p,qrows,source_by_id),
            'price_examples':[price for record in rec[i] for price in record.get('price_examples',[])],'coverage':coverage['by_store'][i],'supplemental_purposes':tenant_purposes[i],'supplemental_sources':{k:source_reference(v) for k,v in supplemental['sources'].items() if k in {e.get('source') for route in tenant_purposes[i].values() for e in route.get('serviceEvidence',[])}}})
        out_html.append('<p><a href="'+store_slice+'">店舗別の判定・根拠データ（JSON・条件と出典を収録）</a> ／ <a href="#purpose-'+E(i)+'">全目的別の判定</a></p>')
        out_html.append(store_insights_html(i,insights))
        out_html.append(practical.store_practical_html(i,guide))
        if qualified:
            out_html.append('<p>条件根拠付き '+str(len(qualified))+'目的の<a href="#purpose-'+E(i)+'">全判定・別手段と根拠一覧</a>。個店範囲の確定とは限りません。</p>')
        # Front-load actual site-specific distinguishing evidence before the
        # shared service policies. Rarity refers to documentation, not service
        # exclusivity or a claim of nationwide coverage.
        selected_local=[];seen_local=set()
        for key,row,v in sorted(legacy_unique[i],key=lambda z:(len(legacy_fact_coverage[z[0]]),legacy_material_sort(*z) if i in LEGACY_NEAR else (z[0][2] not in ('fee','carry_in','eligible_user','reservation','prohibited','quantities'),len(z[2]['value'])))):
            if len(legacy_fact_coverage[key])!=1 or key[:3] in seen_local:continue
            seen_local.add(key[:3]);selected_local.append((key,row,v))
        stable_local=[z for z in selected_local if not re.search(r'(?:202[67]年\d{1,2}月|202[67]/\d{1,2}/\d{1,2}).{0,30}(?:講座|教室|講習|開催|告知|価格)|講座.{0,30}202[67]年|2027年1月',z[2]['value'])]
        if i in LEGACY_NEAR:
            near_review_records[storefile(i)]={'peer':storefile(LEGACY_NEAR[i]),'visible_facts':[{'service':key[1],'field':key[2],'value':v['value'],'source_url':v.get('source_url'),'checked_jst':v.get('checked_jst')} for key,row,v in selected_local[:3]],'review':'material source examples prioritized; no claim of exclusivity'}
        if selected_local:
            legacy_quality_stats['stores_with_unique_local_conditions']+=1
            out_html.append('<section><h2>この店舗の個別条件から選ぶ</h2><p>同チェーンの選定店舗の個店根拠を照合し、当店の記載が異なる具体的な条件を抜粋しています。表記の差をサービス独占とは扱いません。</p><ul>')
            for key,row,v in selected_local[:3]:
                _,svc,field,_=key;label=sdata[i]['listings'].get(svc,{}).get('label',svc)
                out_html.append('<li><strong>'+E(label+'・'+field_labels[field])+'</strong>：'+E(v['value'])+' '+ ' / '.join(fact_annotations(row,[v]))+'｜<a href="#'+E(practical.field_anchor(svc,field))+'">個店根拠の詳細</a></li>')
            out_html.append('</ul></section>')
            legacy_quality_stats['visible_unique_examples']+=min(3,len(selected_local))
        harbor=harbor_focus(i,matrices,source_by_id)
        if harbor:out_html.insert(3,harbor)
        focused_local=dcm_focus(i,matrices,source_by_id)
        if focused_local:
            out_html.insert(3,focused_local);legacy_quality_stats['dcm_focused_pages']+=1
        local_html,n_local=local_comparisons.markup(i,storefile,source_by_id)
        if n_local:
            out_html.insert(4,local_html)
            legacy_quality_stats['new_local_comparison_rows']+=n_local
            legacy_quality_stats['new_local_comparison_pages']+=1
        out_html.append(lq.pit_table(p,source_by_id,storefile,i))
        out_html.append(lq.port_table(detail,matrices,stores,source_by_id,storefile,i))
        # Surface store-specific factual distinctions rather than repeated listing prose.
        proof=[]
        wanted={sid for r in qualified for sid in r.get('primary_detail_service_ids',[])}
        for row in matrices[i]:
            if row['service_id'] not in wanted:continue
            for field in ('carry_in','purchase_condition','reservation','same_day','fee_scope','service_hours','fee'):
                choice=next((v for v in row['fields'].get(field,[]) if v['scope'] in DETAIL_SCOPES and v.get('source_url') and 0<len(v['value'])<=120),None)
                if choice:
                    label=sdata[i]['listings'].get(row['service_id'],{}).get('label',row['service_id'])
                    proof.append((row['service_id'],label,field,choice))
                    break
            if len(proof)>=2:break
        if proof:
            out_html.append('<h2>個店根拠がある利用条件（抜粋）</h2><ul>'+''.join(
              '<li>'+E(label)+'・'+E(field_labels[field])+'：'+E(v['value'])+
              '。<a href="'+E(v['source_url'])+'">参照根拠 '+E(v.get('checked_jst',''))+'</a> ／ <a href="#'+E(practical.field_anchor(sid,field))+'">適用範囲・根拠詳細</a></li>'
              for sid,label,field,v in proof)+'</ul><p>公開資料から整理した個店条件。ほかのサービスや店舗への適用、現在の受付・総額を保証しません。</p>')
        # Keep basic historical store context once; old service anchors now lead to the canonical evidence list.
        context=re.sub(r'<details\b[^>]*>.*?</details>','',c[i],flags=re.S)
        context=re.sub(r'／未確認 [0-9]+（掲載対象[0-9]+欄、対象外[0-9]+欄）','',context)
        out_html.append(context)
        # List every known condition and every unresolved field. Chain rules are never individual facts.
        coverage_row=coverage['by_store'][i]
        out_html.append('<h2>サービス別の利用条件・根拠</h2><p>個店範囲 '+str(coverage_row.get('individual_scope_evidence',0))+'欄、共通・限定情報 '+str(coverage_row.get('limited_common_or_other_evidence',0))+'欄、料金表示のみ '+str(coverage_row.get('fee_marker_only',0))+'欄。<a href="data/condition-coverage-summary.json">全店舗の根拠範囲集計</a>。予約成立・総額と区別する。</p>')
        for row in matrices[i]:
            svc=row['service_id'];label=sdata[i]['listings'].get(svc,{}).get('label',svc)
            out_html.append('<details id="'+E(i+'--'+svc)+'"><summary>'+E(label)+'（'+str(len(row['fields']))+'条件項目の掲載根拠）</summary><ul>')
            pooled_links=defaultdict(set)
            for field,values in row['fields'].items():
                # Identical facts are one visible statement, with every distinct source + scope attached.
                grouped=defaultdict(list)
                for v in values:grouped[v['value']].append(v)
                anchored=False
                for fact,items in grouped.items():
                    shared=legacy_pool.target(row,field,fact,items)
                    if shared:
                        pooled_links[shared].add(field_labels[field]);continue
                    local_shared=legacy_pool.local_target(row,field,fact,items)
                    if local_shared:
                        field_id=''
                        if not anchored:
                            field_id=' id="'+E(practical.field_anchor(svc,field))+'"';anchored=True
                        out_html.append('<li'+field_id+'>'+E(field_labels[field])+'：<a href="'+E('#'.join(local_shared))+'">同一条件文・当店の個別出典</a> '+ ' / '.join(dict.fromkeys(fact_annotations(row,items)))+'</li>')
                        continue
                    annotations=fact_annotations(row,items)
                    field_id=''
                    if not anchored and any(v['scope'] in DETAIL_SCOPES for v in items):
                        field_id=' id="'+E(practical.field_anchor(svc,field))+'"';anchored=True
                    out_html.append('<li'+field_id+'>'+E(field_labels[field])+'：'+E(fact)+' '+' / '.join(dict.fromkeys(annotations))+'</li>')
            for (ppath,pid),fs in sorted(pooled_links.items()):
                out_html.append('<li><a href="'+E(ppath+'#'+pid)+'">対象店舗を照合した共通・限定条件</a>：'+E('・'.join(sorted(fs)))+'。サービス受付や現地条件は個店案内を参照。</li>')
            if not row['fields']:
                # Preserve stable service anchors for existing citation links,
                # but expose no list of empty fields or fabricated conditions.
                out_html.append('<li><a href="'+store_slice+'">サービスの調査記録・出典</a></li>')
            out_html.append('</ul></details>')
        # Normalized conditions and source IDs are retained in the linked store slice; raw source records stay internal.
        out_html.append(practical.decorate_store_claims(b[i].replace('id="'+i+'"','id="purpose-'+i+'"',1),i,p,qrows,question_results[i],source_by_id))
        if hours[i]['dated_exceptions']:
            out_html.append('<h2>日付指定の特別営業（店舗と部門を区別）</h2><ul>'+''.join('<li id="hours-'+x['date']+'"><time datetime="'+x['date']+'">'+x['date']+'</time>：'+E(x['store_statement'])+'。<a href="'+E(st['source_url'])+'">公式店舗情報</a></li>' for x in hours[i]['dated_exceptions'])+'</ul>')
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
        if i in lq.REVIEW_HOLD:
            dest,why=lq.REVIEW_HOLD[i]
            out_html.append('<section><h2>条件が近い店舗との比較</h2><p>根拠が重なる店舗は一つの条件比較に整理しています。<a href="'+E(dest)+'">'+E(why)+'</a>。個店の資料と適用範囲はこのページと店舗別データを参照できます。</p></section>')
        if selected_local:
            labs=list(dict.fromkeys(sdata[i]['listings'].get(k[1],{}).get('label',lq_label(k[1])) for k,row,v in selected_local[:3]))
            if labs:
                precise_title=st['official_name']+'｜'+'・'.join(labs[:2])+'の個店条件と比較'
                if i=='kohnan:89':precise_title=st['official_name']+'｜猫の宿泊上限と犬30kg以上の相談条件'
                original=close(out_html)
                original=re.sub(r'<title>.*?</title>','<title>'+E(precise_title)+'｜できること百科</title>',original,count=1,flags=re.S)
                original=re.sub(r'<h1>.*?</h1>','<h1>'+E(precise_title)+'</h1>',original,count=1,flags=re.S)
                summary=st['official_name']+'（'+st['municipality']+'）の'+ '・'.join(labs[:2])+'。'+(selected_local[0][2]['value'] if len(selected_local[0][2]['value'])<=90 else '個店の条件根拠を比較。')+' 対象範囲・出典・確認日を掲載。'
                write(out,name,head(original,name,summary,True))
            else:write(out,name,head(close(out_html),name,summary,True))
        else:write(out,name,head(close(out_html),name,summary,True))
        tenant=supplemental.get('new_provider_leads',{}).get(i,{})
        tenant_keywords=(' '+tenant.get('provider','')+' '+' '.join(tenant.get('listed_services',[]))+' 合カギ') if tenant.get('listed_services') else ''
        tenant_summary=' 専門窓口の掲載：'+ '、'.join(tenant['listed_services'])+'（本体の条件集計外、受付未確認）。' if tenant.get('listed_services') else ''
        if i in supplemental.get('municipal_programs',{}):
            tenant_keywords+=' 豊田市 シルバーカー 購入費助成 歩行補助車'
            tenant_summary+=' 自治体制度の協力店（条件集計外）。'
        records.append({'title':st['official_name'],'path':name,'selectionReason':selection[i]['reason'],'selection':selection[i],'address':st['address'],'keywords':st['address']+' '+ ' '.join(v['label'] for v in sdata[i]['listings'].values())+' '+ ' '.join(sc[r['scenario_id']]['definition']['title'] for r in qualified+leads)+tenant_keywords,'summary':summary+tenant_summary,'type':'店舗','storeId':i,'chain':st['chain_key'],'prefecture':st['prefecture'],'prefectureCode':st['prefecture_code'],'municipality':st['municipality'],'listings':[{'id':k,'label':v['label']} for k,v in sdata[i]['listings'].items()],'outcomes':{**{r['scenario_id']:{'status':r['status']} for r in qrows},**question_results[i]},'tenantOutcomes':tenant_purposes[i]})
        if legal_projection:
            periods=[v for v in p.get('operational_periods',[]) if v['store_id']==i]
            if periods:
                records[-1]['operationalPeriods']=periods
                for row in qrows:
                    windows=[v for route in row['routes'] if route['kind']=='primary' and route['status'] in QUALIFIED for v in route.get('operational_periods',[])]
                    if windows and all(route.get('operational_periods') for route in row['routes'] if route['kind']=='primary' and route['status'] in QUALIFIED):
                        records[-1]['outcomes'][row['scenario_id']]['operationalPeriods']=windows
        if pr['individual_scope_field_cells']>=4 and len(qualified)>=2:
            if len(stable_local)>=2 and i not in lq.REVIEW_HOLD:candidate_pages.append(name);legacy_quality_stats['retained_independent_candidates']+=1
            else:legacy_quality_stats['held_independent_candidates']+=1
            if i in lq.REVIEW_HOLD:legacy_quality_stats['similarity_review_holds']+=1
    for pname,ptitle,pcontent in legacy_pool.render(fact_annotations,storefile):
        write(out,pname,head(close(page(ptitle)+pcontent),pname,ptitle+'。適用対象店舗・公式根拠を明示。',True))
    for i,info in {**sc,**qs}.items():
        name=purposefile(i);title=info['definition']['title'] if i in sc else info['title']
        if i in sc:
            rows=qr[i];counts=Counter(r['status'] for r in rows)
            summary=f'選定157店舗の比較：条件根拠付き{sum(counts[k] for k in QUALIFIED)}店、掲載のみ{counts["listing_only"]}店、明示不一致{counts["condition_excluded"]}店。残りは部分掲載・共通制度または根拠不足。全国全店の提供率ではありません。'
            useful=sum(counts[k] for k in QUALIFIED)>0 and (bool(info['price_comparison']) or counts['documented_fit']>0 or counts['condition_excluded']>0)
            if useful and i!='drill-4n':candidate_pages.append(name)
        else:
            counts=info['counts'];summary='選定157店：'+ '、'.join(f'{k} {v}店' for k,v in [('対象料金・受付根拠あり',counts.get('listing_candidate',0)),('条件不一致',counts.get('condition_excluded',0)),('制限・適用確認',counts.get('conditional_restriction',0)),('質問固有の根拠不足',counts.get('unknown',0))])+'。実際の予約・受付は未確認。'
            if counts.get('condition_excluded',0) or counts.get('conditional_restriction',0):candidate_pages.append(name)
        if legal_projection and i in ('laser-staff','laser-own-self'):
            summary='2026年12月時点の条件比較。2027年1月からドイト西新井店のセルフ時間貸し・スタッフ加工はともに休止（再開時期未確認）。以下は休止前の条件・料金例。'+summary
        section=a[i]
        if i in sc:
            section,compressed=lq.compact_method_lists(section,stores)
            legacy_quality_stats.update(compressed)
        if i in qs:
            section=re.sub(r'<details><summary>質問固有の根拠不足の店舗</summary>.*?</details>','',section,flags=re.S)
        content=page(title)+['<p>'+E(summary)+'</p><p>根拠確認日 <time datetime="2026-12-26">2026年12月26日</time>。条件根拠と単なる名称掲載を分け、追加条件は公式で確認してください。</p>',section]
        # Independent geographic aggregation; no copied marketing/service prose.
        if i in sc:
            pref=Counter(stores[r['store_id']]['prefecture'] for r in rows if r['status'] in QUALIFIED)
            if pref:
                region='<h2>条件根拠付き候補がある地域（調査対象内）</h2><p>'+E('、'.join(f'{k} {v}店' for k,v in sorted(pref.items())))+'。地域全店舗の提供状況や利用保証ではありません。</p>'
            else:
                region='<h2>条件根拠付き候補の有無</h2><p>選定157店では条件根拠付き候補を確認できていません。根拠不足や名称掲載のみは利用不可と同一ではありません。</p>'
            content.insert(3,region)
        content.insert(2,answer_html(i,insights,p,srcs))
        content.insert(-1,regional_html(i,insights)+comparisons_for(i,insights))
        content.insert(-1,practical.alt_html(i,guide)+practical.crosschain_html(i,guide))
        purpose_rows=rows if i in sc else info['results']
        purpose_slice=data_slice('purposes',name.removesuffix('.html'),{'purpose_id':i,'definition':info['definition'] if i in sc else {'title':title,'service_id':info['service_id']},
                'counts':dict(counts),'results':purpose_rows,'stores':{r['store_id']:stores[r['store_id']] for r in purpose_rows},'price_comparison':info.get('price_comparison'),
                'supplemental_routes':{sid:items[i] for sid,items in tenant_purposes.items() if i in items},'claim_links':{r['store_id']:practical.claim_path(r['store_id'],i) for r in purpose_rows}})
        content.insert(3,'<p><a href="'+purpose_slice+'">目的別の判定・根拠データ（JSON）</a>。<strong>根拠不足 '+str(counts.get('unknown',0))+'店舗</strong>。根拠不足は利用不可ではありません。</p>')
        # A specialist counter is not the host store's own service or a matrix hit.
        specialists=[(sid,items[i]) for sid,items in tenant_purposes.items() if i in items]
        if specialists and any(e['status']=='tenant_listing' for _,e in specialists):
            content.insert(3,'<section><h2>店舗本体とは別の専門窓口：公式掲載の調査先</h2><p>既存157店×目的の本体条件集計外。専門提供者の掲載内容で、個別受付・最終金額は別途確認してください。</p><ul>'+''.join('<li><a href="'+storefile(sid)+'">'+E(e['provider'])+'</a>：'+E(e['reason'])+''.join(' '+E(a['fact'])+'（'+E(a['scope'])+'）<a href="'+E(a['url'])+'">公式根拠 '+E(a['checked_jst'])+'</a>' for a in e['serviceEvidence'])+'</li>' for sid,e in specialists if e['status']=='tenant_listing')+'</ul></section>')
        direct=[(sid,e) for sid,e in specialists if e['status']=='direct_additional']
        if direct:
            content.insert(3,'<section><h2>個店公式の追加サービス（固定集計外）</h2><ul>'+''.join('<li><a href="'+storefile(sid)+'">'+E(e['provider'])+'</a>：'+E(e['reason'])+''.join(' <a href="'+E(a['url'])+'">公式根拠 '+E(a['checked_jst'])+'</a>' for a in e['serviceEvidence'])+'</li>' for sid,e in direct)+'</ul></section>')
        pet_price_service={'pet-groom':'pet_grooming','pet-overnight':'pet_hotel','pet-short':'pet_temporary_care'}
        if i in pet_price_service:
            groups=[(n,g) for n,g in enumerate(prices,1) if g['service']==pet_price_service[i]]
            if groups:
                content.append('<h2>同じ公開料金区分の地域比較</h2><ul>'+''.join(
                  '<li><a href="facility-price-label-comparison.html#group-'+str(n)+'">'+E(stores[g['entries'][0]['store_id']]['prefecture']+' '+g['label']+'・'+g['unit'])+'</a>：掲載料金区分の差 '+str(g['published_label_difference_yen'])+'円（'+str(len(g['entries']))+'店）。'+E(g['scope'])+'</li>' for n,g in groups)+'</ul>')
        # For tyre comparison expose all five actual like-for-like examples, not just endpoints.
        if i=='tire-carry15':
            content.append('<h2>同条件の5店舗・明示料金比較</h2><p>持込の新品15インチ国産タイヤ4本・TPMSなしの公開価格例。地域が異なるため最寄りや支払総額の保証ではありません。</p><ul>')
            for r in sorted(detail['tire_price_examples'],key=lambda r:r['yen']):
                content.append('<li><a href="'+storefile(r['store_id'])+'">'+E(stores[r['store_id']]['official_name'])+'</a>：'+E(f'{r["yen"]:,}円')+'。<a href="'+E(stores[r['store_id']]['source_url'])+'">公式店舗・個店根拠は店舗ページ</a></li>')
            content.append('</ul>')
        contrast_html,contrast_n=contrast(i,p,storefile,source_by_id)
        if contrast_n:
            content.insert(2,contrast_html)
            legacy_quality_stats['new_purpose_contrasts']+=1
        if i in ('laser-own-self','laser-staff'):
            from tools.decision_quality import laser_answer
            content.insert(2,laser_answer(i,p,source_by_id))
        if i=='drill-2n':
            content.insert(2,lq.duration_table(p,source_by_id,storefile))
        if i=='drill-4n':
            content.insert(2,'<p><a href="purpose-drill-2n.html#duration-comparison">2泊3日との同一店舗比較</a>。期間変更で明示不一致となる店舗を別に整理しています。</p>')
        if i=='diy-lesson':content.insert(2,lq.course_table(matrices,stores,source_by_id,storefile))
        if i=='culture-class':content.insert(2,lq.culture_table(matrices,stores,source_by_id,storefile))
        if i=='tire-general':content.insert(2,lq.pit_table(p,source_by_id,storefile))
        if i=='bicycle-share':content.insert(2,lq.port_table(detail,matrices,stores,source_by_id,storefile))
        write(out,name,head(close(content),name,title+"："+summary,True))
        records.append({'title':title,'path':name,'keywords':(info['definition']['condition']+' '+ ' '.join(m['title'] for m in info['definition']['methods']) if i in sc else 'ペットホテル 犬 猫 宿泊 予約'),'summary':summary,'type':'目的','purposeId':i,'condition':info['definition']['condition'] if i in sc else title})
    write(out,HUB,head(hub_html(insights,p,prices,page,close),HUB,'木材加工・工具貸出・ペットホテルなど選定157店舗の条件変更、複数目的、地域差を根拠付きで比較。',True))
    candidate_pages.append(HUB)
    guide_body=practical.hub_html(guide,insights,page,close)
    dataset={'@context':'https://schema.org','@type':'Dataset','@id':DOMAIN+practical.HUB+'#dataset',
        'name':'選定店舗の利用目的・代替手段・料金・指定日情報の独自分析データ',
        'description':'選定157店舗の既存公開情報から独自に整理した代替手段・複数目的・企業横断比較、料金例、指定日営業時間。実利用・全国の提供率を示さない。',
        'url':DOMAIN+practical.HUB,'version':p['data_version'],
        'creator':{'@id':OPERATOR_ID},'distribution':{'@type':'DataDownload','encodingFormat':'application/json','contentUrl':DOMAIN+practical.DATA}}
    guide_body=guide_body.replace('</head>','<script type="application/ld+json">'+json.dumps(dataset,ensure_ascii=False).replace('<','\\u003c')+'</script></head>',1)
    guide_body=guide_body.replace('</main>','<p>独自分析データの版：<code>'+E(p['data_version'])+'</code>。<a href="operator.html#data-use">参照・利用上の注意</a>（第三者の資料への利用許諾ではありません）。</p></main>',1)
    write(out,practical.HUB,head(guide_body,practical.HUB,'選定店舗の別手段、3〜4目的の共通候補、企業横断比較、木材加工料の参考計算、公開ペット料金例。',True))
    write(out,practical.HOURS,head(practical.holiday_html(guide,page,close),practical.HOURS,'2026年12月30日から2027年1月4日の指定日について、2026年12月26日に確認したDCM選定42店舗分の店舗営業記録。',True))
    candidate_pages.extend((practical.HUB,practical.HOURS))
    shutil.copyfile(ROOT/'tools/facility-practical.js',out/'facility-practical.js')

    shutil.copyfile(ROOT/'tools/facility-decision.js',out/'facility-decision.js')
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
        body=re.sub(r'<a\b[^>]*href="(?:\.\./)?data/citation-benchmark\.csv"[^>]*>(.*?)</a>','',body,flags=re.S)
        body=body.replace('href="facility-listing-snapshot.html">店舗掲載情報の再集計','href="facility-listing-snapshot.html">店舗別のサービス掲載状況').replace('href="kohnan-review.html">コーナン追加調査','href="kohnan-review.html">コーナンの店舗別サービス')
        if relative=='index.html':
            body=body.replace('<form class="searchform" id="search-form" role="search">','<form class="searchform" action="facility-search.html" method="get" id="primary-facility-search" role="search" aria-label="全店舗・目的検索"><input name="q" type="search" aria-label="店舗・地域・利用目的を検索" placeholder="例：大阪市で猫を1泊預けたい" required><button class="primary" type="submit">店舗・条件検索</button></form><p>下の検索では、加工・制作・データ化の6テーマを絞り込めます（2026年12月20日時点）。</p><form class="searchform" id="search-form" role="search" aria-label="加工・制作・データ化の6テーマを検索">')
            body=body.replace('調査データ / DEMO','店舗・目的データ / 評価基準日 2026-12-26').replace('<span class="big">06</span><p class="small">比較テーマ','<span class="big">'+str(len(stores))+'</span><p class="small">選定店舗').replace('<span class="big">29</span><p class="small">比較行（重複除外）','<span class="big">'+str(len(sc)+len(qs))+'</span><p class="small">目的・個別条件').replace('該当するテーマがありません。デモは6テーマのみです。','6テーマの中に該当するものがありません。<a href="facility-search.html">全店舗・目的検索</a>もご確認ください。')
            body=body.replace('href="method.html">調査対象・出典・確認日を見る','href="method-current.html">調査対象・出典・確認日を見る')
            body=body.replace('</h1>','</h1><p><a href="facility-decision-insights.html">条件変更・複数目的比較</a> ／ <a href="facility-practical-insights.html">代替手段・3目的以上・料金の判断ガイド</a> ／ <a href="facility-holiday-hours-2026-2027.html">年末年始の掲載営業時間（指定日）</a> ／ <a href="facility-price-label-comparison.html">地域の公開料金区分比較</a> ／ <a href="facility-search.html">店舗・利用目的・地域から検索（157店）</a> ／ <a href="facility-search.html#store-tree">店舗の特徴・選定理由一覧</a> ／ <a href="method-current.html">現在の調査方法・注意事項</a></p>',1)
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
    method=page('調査方法・データの範囲と限界')+['<p>この版の評価基準日は2026年12月26日です。公開公式情報に基づく選定157店舗（DCM43、コーナン114）の比較記録であり、個々の根拠の取得日・適用日は別途記録しています。特徴店舗として選定された記録集合で、全店抽出や無作為標本ではありません。全国の割合・最寄り・唯一性・予約成立を示しません。</p><h2>判定の区別</h2><p>店舗固有条件、チェーン共通条件、掲載のみ、条件不一致、根拠不足を区別します。掲載のみは調査先で、条件が合う比較候補ではありません。根拠を確定できなかった一部条件は編集上の掲載対象から除外し、確認済み・利用不可とはみなしません。掲載対象外の欄数は店舗別と運営者情報の集計に明示しています。地域の候補順は根拠・同市区町村を優先し、距離は計算していません。</p><h2>検証と更新</h2><p>確認日と適用日を区別します。特別営業時間は取得週の記録で翌週へ転用せず、日付を越えた情報は公式で確認してください。受入・料金・営業時間は訪問前に提供者へ確認。根拠不足は利用不可ではありません。</p><h2>運営者とお問い合わせ</h2><p>運営・編集責任者は山田亜紀です。<a href="operator.html">運営者情報と編集方針</a>を掲載しています。<a href="privacy.html">現行サイトのプライバシー説明</a>を掲載しています。<a href="operator.html#data-use">データ参照上の注意</a>を掲載しています。正式な訂正窓口、データ利用条件、プライバシーポリシーの承認は設定待ちです。検索公開承認まで全ページをnoindexに維持しています。</p><p><a href="facility-listing-snapshot.html">根拠データ</a> ／ <a href="data/evidence-slices.json">店舗・目的別JSON一覧</a> ／ <a href="facility-history.html">旧版履歴</a></p>']
    method.append('<h2>独自分析と出典の区別</h2><p>当サイトは公式URL、確認日、対象範囲を根拠に独自の利用条件・地域別比較を整理します。公式資料の全文・画像・原表・調査用取得記録を再配布する方針ではありません。必要な引用は引用部分と独自分析を区別し、出所・必要性・利用条件を確認します。情報源の規約と法令上の引用要件は別々に確認します。</p>')
    method.append('<h2>条件差と複数目的の独自分析</h2><p>同じ選定店舗の目的別判定を比較し、明示不一致と根拠不足・掲載のみを区別します。複数目的の候補の交差は、同日・同時利用や同一窓口での受付を意味しません。地域別は選定範囲に限定します。<a href="facility-decision-insights.html">比較ページ</a>。</p>')
    method.append('<h2>各判定・個店条件の参照リンク</h2><p>店舗ごとに目的・質問別の判定リンクと個店範囲の根拠欄へのリンクを用意しています。判定・出典・確認日・適用範囲を一緒に参照してください。<a href="facility-practical-insights.html">別手段・複数目的・料金の判断ガイド</a>も同一の既存記録に基づきます。</p>')
    write(out,'method-current.html',head(close(method),'method-current.html'))
    search=page('店舗・利用目的検索')+['<p>選定'+str(len(stores))+'店舗および'+str(len(sc)+len(qs))+'目的・個別条件を検索できます。対象外地域や未調査の条件は利用不可という意味ではありません。条件付き候補と名称掲載のみ、条件不一致は分けて表示します。</p><form id="facility-search-form" role="search"><label for="facility-query">店舗名・地域・目的</label> <input id="facility-query" name="q" type="search" placeholder="例：大阪市で猫を一泊預けたい"><button>検索</button></form><p><label for="facility-result-filter">判定で絞り込み</label> <select id="facility-result-filter"><option value="all">すべて</option><option value="positive">根拠付き・条件付き候補</option><option value="leads">調査先・条件未確認</option><option value="excluded">条件不一致</option><option value="stores">店舗名・地域一致</option></select></p><p id="facility-count" role="status" aria-live="polite"></p><ul id="facility-results"></ul><p><button id="facility-prev" type="button" disabled>前の20件</button> <span id="facility-page" aria-live="polite">0 / 0</span> <button id="facility-next" type="button" disabled>次の20件</button></p><noscript>検索にはJavaScriptが必要です。次の一覧から選択できます。</noscript><section id="store-tree"><h2>店舗一覧と選定理由</h2><p>企業名を開くと、各店舗名の横に公式案内で確認した特徴と選定理由を表示します。数はこの調査範囲の店舗だけで、全国の全店舗や提供率を表しません。</p>'+''.join('<details><summary>'+E(label)+'（'+str(sum(r.get('chain')==ch for r in records))+'店舗）</summary><ul>'+''.join(directory_item(r['title'],r['path'],r['address'],r['selection']) for r in records if r.get('chain')==ch)+'</ul></details>' for ch,label in [('dcm','DCM'),('kohnan','コーナン')])+'<!-- expansion tree -->'+'</section><details><summary>利用目的一覧（静的リンク）</summary><ul>'+''.join('<li><a href="'+E(r['path'])+'">'+E(r['title'])+'</a></li>' for r in records if r['type']=='目的')+'</ul></details><script src="facility-search.js" defer></script>']
    search.insert(1,'<p><a href="facility-decision-insights.html">2つの目的を条件別・地域別に比較</a></p>')
    search.insert(2,'<p><a href="facility-practical-insights.html">別手段・複数目的の共通候補・料金例</a> ／ <a href="facility-holiday-hours-2026-2027.html">指定日の店舗営業時間</a></p>')
    write(out,'facility-search.html',head(close(search),'facility-search.html'))
    write(out,'data/facility-search-index.json',json.dumps(records,ensure_ascii=False,separators=(',',':')))
    shutil.copyfile(ROOT/'tools/facility-search.js',out/'facility-search.js')
    for name in ('style.css','site.js',*ARCHIVE_JSON):
        shutil.copyfile(ROOT/name,out/name)
    for name in PUBLIC_DATA:
        if 'data/'+name==PURPOSE_JSON:
            write(out,PURPOSE_JSON,json.dumps(dict(p,detail_source_file='data/source-reference-index.json',publication_note='独自の条件判定・比較と出典識別情報。取得記録原本は公開しない。'),ensure_ascii=False,separators=(',',':')))
        elif 'data/'+name in legal_outputs:write(out,'data/'+name,legal_outputs['data/'+name])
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
        body=f.read_text().replace('data/store-detail-additions-20261226.json','data/source-reference-index.json').replace('個店根拠JSON','出典識別情報（JSON）')
        body=re.sub(r'href="(facility-purpose-analysis\.html|facility-purpose-store-matrix\.html|facility-store-specific-conditions\.html)#([^"]+)"',lambda m:'href="'+E(targets.get((m[1],m[2]),m[1]+'#'+m[2]))+'"',body)
        # Same-document matrix candidate links originated on the shared hub; now point to the store.
        if f.name.startswith('store-'):
            body=re.sub(r'href="#((?:dcm|kohnan):[^"#]+)"',lambda m:'href="'+E(storefile(m[1]))+'#'+E(m[1])+'"' if m[1] in stores else m[0],body)
        f.write_text(body)
    # Make editorial accountability reachable from every published page, including
    # generated store/purpose pages, using a relative static HTML link. Keep the
    # shared large condition hub comfortably below its existing size limit.
    expansion_stats=None
    if include_expansion:
        from tools.expansion_research import generate,HUB as expansion_hub,load as expansion_load,expansion_tree
        expansion_stats=generate(out,head,write)
        search_body=(out/'facility-search.html').read_text()
        search_body=search_body.replace('<!-- expansion tree -->','<p>追加7社は通常比較店との掲載差で選定しています。<a href="'+expansion_hub+'">企業別の詳細比較</a>。</p>'+expansion_tree(expansion_load()))
        write(out,'facility-search.html',search_body)
        for n in ('index.html','facility-search.html','method-current.html'):
            body=(out/n).read_text()
            body=body.replace('</h1>','</h1><p><a href="'+expansion_hub+'">追加7社93店舗のサービス・利用条件比較</a>。既存157店舗の比較集計とは別です。</p>',1)
            write(out,n,body)
    expansion100_stats=None
    if include_expansion100:
        from tools.expansion_100 import generate as generate_100,HUB as expansion100_hub
        expansion100_stats=generate_100(out,head,write,legacy=(p,detail) if legal_projection else None)
        # Editorial review candidates only; the existing publication gate,
        # source-rights hashes, and explicit approval remain mandatory.
        candidate_pages.extend(expansion100_stats['release_candidates'])
        from tools.expansion100_parity import LEGACY_TOPICS, PET_KEYS, PET_GUIDE, CONDITION_HUB
        from tools.expansion100_topics import TOPICS, topic_path
        for topic,legacy_keys in LEGACY_TOPICS.items():
            newpath=topic_path(topic)
            if not (out/newpath).exists():continue
            for key in legacy_keys:
                oldpath=purposefile(key)
                if (out/oldpath).exists():
                    body=(out/oldpath).read_text()
                    link='<p><a href="'+E(newpath)+'">追加ブランドの'+E(TOPICS[topic][0])+'比較</a>。指定条件の既存判定と、追加ブランドの個店根拠を別に比較できます。</p>'
                    write(out,oldpath,body.replace('</h1>','</h1>'+link,1))
        for key in PET_KEYS:
            oldpath=purposefile(key)
            if (out/oldpath).exists():
                body=(out/oldpath).read_text()
                write(out,oldpath,body.replace('</h1>','</h1><p><a href="'+PET_GUIDE+'#'+E(key)+'">追加ブランドも含むペットホテルの同じ質問の比較</a>。根拠の評価区分は別に示します。</p>',1))

        op=(out/'operator.html').read_text()
        new_coverage=('<section id="expansion100-coverage"><h2>追加100ブランドの調査範囲</h2>'
            +f'<p>別の調査として3,815候補から{expansion100_stats["published_locations"]:,}拠点・{expansion100_stats["brands"]}ブランドを選定しました。'
            +f'根拠のある個店ページ{expansion100_stats["standalone"]}件、目的別比較{expansion100_stats["purpose_pages"]}件を作成し、類似する店舗の情報は企業・地域別比較にまとめています。'
            +f'確認対象の施設情報{expansion100_stats["facility_fields"]:,}欄、サービス条件{expansion100_stats["service_conditions"]:,}欄。'
            +f'選定全拠点に利用目的別の確認案内を設け、個店条件の根拠がある{expansion100_stats["parity_analysis"]["condition_profiles"]:,}拠点と施設案内の候補を明確に区別しています。'
            +'未確定や公開保留の調査記録は本文から除外し、該当サービス・対象店舗・期間の範囲を限定して記載しています。掲載数は提供率・予約成立・全国の店舗数ではありません。既存DCM・コーナンの母集団と合算していません。</p>'
            +'<p><a href="facility-expansion-100.html">追加100ブランドの比較・目的別検索</a></p></section>')
        op=op.replace('</main>',new_coverage+'</main>',1)
        write(out,'operator.html',op)
        for n in ('index.html','facility-search.html','method-current.html','facility-expansion-review.html'):
            if not (out/n).exists():continue
            body=(out/n).read_text()
            link='<p><a href="'+expansion100_hub+'">追加100ブランドの店舗・サービス比較</a>。根拠のある個店条件・選定理由を企業別に確認できます。既存の集計とは別の調査範囲です。</p>'
            body=body.replace('</h1>','</h1>'+link,1)
            write(out,n,body)
    from tools.quality_consolidation import apply as consolidate_quality
    candidate_pages,quality_mapping,quality_stats,quality_guides=consolidate_quality(out,candidate_pages,p,detail,matrices,stores,sdata,source_by_id,fact_annotations,storefile,page,close,head,write,include_expansion100)
    migration_guides={}
    if legal_projection:
        from tools.migration_guides import apply as add_migration_guides
        holds={storefile(k):v for k,v in lq.REVIEW_HOLD.items()}
        candidate_pages,quality_mapping,migration_guides=add_migration_guides(out,candidate_pages,quality_mapping,holds,p,matrices,stores,sdata,storefile,fact_annotations,page,close,head,write)
    # Related comparisons are discoverable in both search cohorts. Keep the
    # underlying store and purpose links intact, add the primary guide route.
    guide_map={k:{'target':v[0],'title':v[1]} for k,v in quality_mapping.items()}
    write(out,'data/quality-guide-map.json',json.dumps(guide_map,ensure_ascii=False,separators=(',',':')))
    if include_expansion100:
        from tools.search_compact import compact_config
        cfg=json.loads((out/'data/expansion100-search.json').read_text())
        cfg['guideMap']=guide_map
        write(out,'data/expansion100-search.json',json.dumps(cfg,ensure_ascii=False,separators=(',',':')))
        write(out,'data/expansion100-search-compact.json',json.dumps(compact_config(cfg),ensure_ascii=False,separators=(',',':')))
        # Same query executes both engines. Cohort results are never merged into
        # a single denominator or a common 'confirmed' ranking.
        expanded=(out/'facility-expansion-100.html').read_text()
        form=re.search(r'<section id="expansion100-search">.*?</section>',expanded,re.S)
        if not form:raise ValueError('Expansion search form missing')
        panel=form[0].replace('<h2>地域・目的から探す</h2>','<h2>追加100ブランド・3,788選定拠点の検索結果</h2><p>上のDCM・コーナン検索と同じ入力で、別の調査範囲を検索します。件数は合算しません。個別の地域・目的絞り込みも利用できます。</p>',1)
        panel+='<script src="expansion100-search.js" defer></script>'
        search_page=out/'facility-search.html';body=search_page.read_text()
        body=body.replace('<section id="store-tree">',panel+'<section id="store-tree">',1)
        body=body.replace('<h1>店舗・利用目的検索</h1>','<h1>店舗・利用目的検索</h1><p>DCM・コーナン157店と追加100ブランド3,788選定拠点を同じ質問で検索します。別調査のため結果は別々に表示します。追加7社は店舗一覧から選択できます。</p><h2>DCM・コーナンの条件判定</h2>',1)
        write(out,'facility-search.html',body)
    for f in out.rglob('*.html'):
        rel=f.relative_to(out)
        prefix='../'*max(0,len(rel.parts)-1)
        link=prefix+'operator.html'
        body=link_editorial_entities(f.read_text(),rel.as_posix())
        if rel.name.startswith(('store-','purpose-')) or rel.name in ('facility-search.html','method-current.html','facility-price-label-comparison.html',HUB,practical.HUB,practical.HOURS):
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
        if rel.name in ('facility-analysis-dcm.html','facility-analysis-kohnan.html'):
            body=body.replace('</h1>','</h1>'+ref,1)
        assert ref in body,rel
        f.write_text(body)
    # Site remains unindexed pending explicit publication review. No contradictory generic disallow.
    shutil.copyfile(ROOT/'robots.txt',out/'robots.txt')
    # This is a private candidate manifest, not a public sitemap. Approved pages are currently zero.
    manifest={'price_label_group_count':len(prices),'dated_exception_count':sum(len(x['dated_exceptions']) for x in hours.values()),'mode':'review_noindex','candidate_pages':sorted(candidate_pages),'approved_pages':[],'blocked_by':['正式な訂正窓口・データ利用条件・プライバシーポリシー承認待ち（現行実装の説明は掲載）','情報源の利用条件・著作権確認待ち','公開承認未実施','実クローラー・検索掲載未検証'],'data_version':p['data_version']}
    manifest['release_foundations']=sorted(RELEASE_FOUNDATIONS)
    manifest['quality_consolidations']={k:{'target':v[0],'title':v[1]} for k,v in quality_mapping.items()}
    manifest['quality_comparison_guides']=quality_guides
    manifest['migration_comparison_guides']=migration_guides
    if legal_stats:manifest['public_source_projection']=legal_stats
    manifest['quality_comparison_stats']=quality_stats
    manifest['near_threshold_review']=near_review_records
    manifest['legacy_shared_stats']=dict(legacy_pool.stats)
    manifest['legacy_quality_stats']=dict(legacy_quality_stats)
    manifest['legacy_similarity_review_holds']={storefile(k):v for k,v in lq.REVIEW_HOLD.items()}
    manifest['condition_publication_scope']=p['condition_publication_scope']
    manifest['decision_insights_stats']=insights['stats']
    manifest['practical_insights_stats']=guide['stats']
    settings=read('tools/publication-settings.json') if settings_override is None else settings_override
    if settings.get('correction_contact_url'):
        configure_public_contact(out,settings)
        manifest['blocked_by']=['正式なデータ利用条件・プライバシーポリシーの承認待ち','情報源の利用条件・著作権確認待ち','公開承認未実施','実クローラー・検索掲載未検証']
        manifest['contact_method']='operator_supplied_public_contact'
    if expansion_stats is not None:manifest['expansion_research_stats']=expansion_stats
    if expansion100_stats is not None:manifest['expansion100_research_stats']=expansion100_stats
    from tools.editorial_fact_rewrite import audit_public_voices
    manifest['editorial_legacy_rewrites']=legacy_editorial_changes
    manifest['editorial_voice_audit']=audit_public_voices(out)
    from tools.page_sources import collect_sources
    for path in out.rglob('*.html'):
        collect_sources(path)
    manifest['source_rights_inventory']=rights_inventory(out)
    if legal_projection:
        from tools.public_source_projection import terms_review
        manifest['terms_review']=terms_review(p,detail,manifest['source_rights_inventory'])
    if legal_projection and any('/api/storestock.aspx' in u for v in manifest['source_rights_inventory']['hosts'].values() for u in v['urls']):raise ValueError('Restricted stock endpoint leaked into public projection')
    from tools.release_transition import migration_plan
    manifest['migration_plan']=migration_plan(set(manifest['candidate_pages'])|RELEASE_FOUNDATIONS,manifest['quality_consolidations'],manifest['legacy_similarity_review_holds'],out)
    manifest['post_release_verification_plan']={
        'status':'pending_publication',
        'technical':'tools/check_public_readiness.py checks exact approved sitemap, HTTP, canonical and robots; UA simulation only',
        'search_console':'submit approved sitemap; inspect representative old retained and new guides, record indexed/snippet eligibility and actual Googlebot fetch',
        'bing':'verify sitemap/index coverage and AI Performance citations by URL and prompt when available',
        'oai':'verify actual OAI-SearchBot request logs/IP allow rules; run citation tests for exact condition questions',
        'citation_evaluation':'compare returned citation URL, source scope, conditions, freshness and whether answer is supported; never count a local UA test as citation',
        'review_period':'recheck after release and after search engine processing; do not promise ranking or inclusion'
    }
    manifest['blocked_by'] += ['既存サイトマップとの差分・撤回URLごとの移行判断待ち']
    if not settings.get('contact_verified'):manifest['blocked_by'] += ['訂正メールの受信確認待ち']
    return publication_release(out,manifest,settings)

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
def verify(out,approved_pages=()):
    approved=set(approved_pages)
    pages={}
    for f in out.rglob('*.html'):
        n=f.relative_to(out).as_posix();x=LinkCheck();x.feed(f.read_text());pages[n]=x
        assert not x.duplicates,(n,x.duplicates)
        assert x.robots==(['index,follow'] if n in approved else ['noindex,follow']),(n,x.robots)
        assert len(x.descriptions)==1 and x.descriptions[0],(n,x.descriptions)
        assert x.canonical==[DOMAIN+('' if n=='index.html' else n)],(n,x.canonical)
    assert approved<=set(pages)
    if approved:
        tree=ET.parse(out/'sitemap.xml');locs={n.text for n in tree.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')}
        assert locs=={canonical_page(n) for n in approved}
        assert 'Sitemap: '+DOMAIN+'sitemap.xml' in (out/'robots.txt').read_text()
    else:
        assert not (out/'sitemap.xml').exists()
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
    print('deployable HTML',len(pages),'links',sum(len(x.links) for x in pages.values()),'errors',len(errors),'indexable',len(approved))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=ROOT/'dist');ap.add_argument('--manifest',type=Path);ap.add_argument('--expansion',action='store_true');ap.add_argument('--expansion100',action='store_true');ap.add_argument('--legal-projection',action='store_true');a=ap.parse_args()
    production=os.environ.get('VERCEL_ENV')=='production'
    release_path=ROOT/('tools/production-release-next.json' if a.legal_projection else 'tools/production-release-20261227.json')
    override=json.loads(release_path.read_text()) if production and release_path.exists() else None
    if production and a.legal_projection and (not override or not override.get('publication_approved')):
        raise SystemExit('Production deployment blocked: current release approval, contact receipt and index migration decision required. Historical approval is not reusable.')
    manifest=build(a.out,override,include_expansion=a.expansion,include_expansion100=a.expansion100,legal_projection=a.legal_projection);verify(a.out,manifest['approved_pages'])
    if os.environ.get('VERCEL_ENV')=='production' and manifest['mode']!='approved_indexing':
        raise SystemExit('Production deployment blocked: source rights, policies and release are not approved.')
    if a.manifest:a.manifest.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print('publication candidates',len(manifest['candidate_pages']),'approved',len(manifest['approved_pages']))

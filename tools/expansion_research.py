"""Review-only expansion cohort. Keeps existing 157-store purpose engine unchanged.
The same 17 condition keys have source and applicability scope; absence is unknown.
Only independent factual summaries and links are rendered, not captured source HTML.
"""
from collections import Counter, defaultdict
from pathlib import Path
import gzip, json, re
from urllib.parse import urlsplit
from tools.build_purpose_analysis import FIELDS, E, page, close
ROOT=Path(__file__).resolve().parents[1]
DATA='data/expansion-research-20261227.json.gz'
HUB='facility-expansion-review.html'
CHAIN_COUNTS={'cainz':7,'minit':44,'kinkos':13,'hands':4,'magic':8,'kitamura':8,'petemo':9}
FACILITY_LABELS=dict(zip(
 'formal_name facility_type operator address official_url operating_status opening_hours service_list equipment_list eligible_user membership reservation same_day restrictions carry_in prohibited self_service staff_service fee payment service_hours duration quantity delivery combination unique_features contact evidence'.split(),
 '正式名称 施設種類 運営主体 所在地 公式ページ 営業状況 営業時間・休業日 サービス一覧 設備一覧 利用対象 会員登録 予約 当日利用 制限 持込 持込禁止 セルフ作業 スタッフ作業 料金 支払 受付時間 所要時間 数量 受取・配送 併用 特徴 問い合わせ 根拠'.split()))
CONDITION_LABELS=dict(zip(FIELDS,'持込 対象・資格 料金例 制限・禁止 予約 当日 作業者 購入条件 設備 受付時間 併用 料金範囲 手順 持参物 数量・時間 受取・配送 提供主体'.split()))
SCOPE={'store_specific':'個店公式','store_specific_official_directory':'公式対象店一覧・指定店舗向けサービス条件','chain_policy_for_listed_service':'チェーン共通案内・個店の実適用要確認','provider_policy_not_store_confirmed':'提供者共通条件・個店適用未確認','brand_common_not_service_provider':'ブランド運営主体（提供窓口は別確認）','editorial_classification':'当サイトの分類','brand_common':'企業共通','co_located_facility':'併設施設・別窓口','dated_official_announcement':'日付付きの公式告知・現在の運用要確認','store_menu_recheck_needed':'掲載候補・表示条件再確認','per_service_source':'サービスごとの根拠を参照','explicit_non_offering':'明示非対応'}
STATES={'確認済み','条件付き','根拠不足','利用不可','該当なし','掲載確認','掲載候補'}
def load():
    return json.loads(gzip.decompress((ROOT/DATA).read_bytes()))
def path(s):
    return 'expansion-store-'+s['store_id'].replace(':','-')+'.html'
def validate(d):
    assert d['schema']=='expansion-research-v1'
    assert d['facility_fields']==list(FACILITY_LABELS)
    assert d['service_fields']==FIELDS
    sources={s['id']:s for s in d['sources']}
    assert len(sources)==len(d['sources'])
    for source in sources.values():
        assert urlsplit(source['url']).scheme=='https' and urlsplit(source['url']).hostname
        assert source['checked_jst']==d['checked_jst']
    assert Counter(s['chain_key'] for s in d['stores'])==CHAIN_COUNTS
    assert Counter(s['chain_key'] for s in d['stores'] if s['selection']=='ordinary_reference')=={k:1 for k in CHAIN_COUNTS}
    assert len(set(x['store_id'] for x in d['stores']))==len(d['stores'])
    def check(c):
        assert c['status'] in STATES,c
        if c['status']=='根拠不足':
            assert c['value'] is None and c['source_id'] is None,c
        else:
            assert c['source_id'] in sources and c['scope'] in SCOPE,c
            if c['status']!='該当なし':assert c['value'] is not None,c
        if isinstance(c['value'],list):
            for v in c['value']:
                if isinstance(v,dict):assert v['source_id'] in sources and v['scope'] in SCOPE,v
    for s in d['stores']:
        assert re.fullmatch(r'[a-z]+:[a-z0-9-]+',s['store_id'])
        assert set(s['fields'])==set(FACILITY_LABELS)
        assert s['fields']['formal_name']['value']==s['official_name']
        assert s['fields']['address']['value'],s['store_id']
        for c in s['fields'].values():check(c)
        for id,z in s['services'].items():
            assert id==z['service_id']
            check(z['listing'])
            assert set(z['conditions'])==set(FIELDS)
            for c in z['conditions'].values():check(c)
            if z['listing']['status']=='利用不可':
                assert all(c['status']=='該当なし' for c in z['conditions'].values()) and not z['price_examples']
            for p in z['price_examples']:
                assert isinstance(p['yen'],int) and p['yen']>=0 and p['source_id'] in sources and p['scope'] in SCOPE
    return sources
def stats(d):
    facility=Counter(c['status'] for s in d['stores'] for c in s['fields'].values())
    listings=Counter(z['listing']['status'] for s in d['stores'] for z in s['services'].values())
    conditions=Counter(c['status'] for s in d['stores'] for z in s['services'].values() for c in z['conditions'].values())
    scopes=Counter(c['scope'] for s in d['stores'] for z in s['services'].values() for c in z['conditions'].values() if c['status'] in ('確認済み','条件付き'))
    return dict(stores=len(d['stores']),chains=dict(Counter(s['chain'] for s in d['stores'])),facility=dict(facility),listings=dict(listings),conditions=dict(conditions),condition_scopes=dict(scopes),sources=len(d['sources']),price_examples=sum(len(z['price_examples']) for s in d['stores'] for z in s['services'].values()))
# Editorial projection: the audit source retains all unknowns, but public-facing
# pages show only sourced facts, applicable conditions and explicit non-offers.
UNKNOWN_COPY=re.compile(r'未確認|根拠不足|未確定|未公表|不明|確認できな|未特定|未調査')
PUBLIC_SCOPE={**SCOPE,'provider_policy_not_store_confirmed':'提供者共通案内（個店の条件とは別）','chain_policy_for_listed_service':'チェーン共通案内（店舗での運用は要確認）','dated_official_announcement':'日付付き公式告知（現在の運用は要確認）'}
def clean_fact(x):
    if not isinstance(x,str):return x
    # Drop an explicitly uncertain parenthetical or independent clause, never
    # replace it with a positive assertion. Preserve actual eligibility limits.
    x=re.sub(r'（[^（）]*）',lambda m:'' if UNKNOWN_COPY.search(m[0]) else m[0],x)
    parts=re.split(r'(。)',x)
    kept=[]
    for k in range(0,len(parts),2):
        v=parts[k].strip()
        if UNKNOWN_COPY.search(v):
            chunks=v.split('、')
            if len(chunks)>1 and UNKNOWN_COPY.search(chunks[-1]) and not any(UNKNOWN_COPY.search(a) for a in chunks[:-1]):
                v='、'.join(chunks[:-1])
            else:continue
        if v and v!='当日利用可とは判断しない':kept.append(v)
    return '。'.join(kept).strip('、。 ・')
def visible(c):
    return c['status'] not in ('根拠不足','掲載候補') and c['value'] is not None and bool(clean_fact(c['value']))
def chain_path(key):return 'expansion-chain-'+key+'.html'
def generate(out,head,write):
    d=load();src=validate(d);summary=stats(d)
    def cite(k):
        s=src[k]
        return '<a href="'+E(s['url'])+'">公式情報（'+E(s['checked_jst'])+'確認）</a>'
    def val(c,labels):
        x=c['value']
        if isinstance(x,list):
            if any(isinstance(v,dict) for v in x):
                return '<ul>'+''.join('<li>'+E(labels.get(v['service_id'],v['service_id']))+'：'+E(clean_fact(v['value']))+'（'+E(PUBLIC_SCOPE[v['scope']])+ '） '+cite(v['source_id'])+'</li>' for v in x if clean_fact(v['value']))+'</ul>'
            return E('、'.join(str(clean_fact(v)) for v in x if clean_fact(v)))
        return E(clean_fact(x))
    def row(label,c,labels):
        return '<tr><th scope="row">'+E(label)+'</th><td>'+val(c,labels)+'</td><td>'+E(c['status'])+'</td><td>'+E(PUBLIC_SCOPE.get(c['scope'],''))+'</td><td>'+cite(c['source_id'])+'</td></tr>'
    def table(rows):
        rows=list(rows)
        return '<div style="overflow-x:auto"><table><thead><tr><th>項目</th><th>内容</th><th>確認状態</th><th>適用範囲</th><th>出典</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>' if rows else ''
    def listed(s):
        return [(i,z) for i,z in sorted(s['services'].items()) if z['listing']['status']=='掲載確認']
    def current(s):
        return [(i,z) for i,z in listed(s) if z['listing']['scope']!='dated_official_announcement']
    def highlighted(s):
        return [z['label'] for i,z in current(s) if i not in ordinary[s['chain_key']]]
    groups=defaultdict(list)
    ordinary={s['chain_key']:set(i for i,z in current(s)) for s in d['stores'] if s['selection']=='ordinary_reference'}
    for s in d['stores']:
        groups[s['chain_key']].append(s)
        items=current(s);different=highlighted(s);labels={i:z['label'] for i,z in s['services'].items()}
        result=page(s['official_name']+'｜サービス・利用条件・料金')
        result.append('<p><a href="'+HUB+'">7社93店舗の一覧</a> / <a href="'+chain_path(s['chain_key'])+'">'+E(s['chain'])+'の店舗比較</a></p>')
        result.append('<section><h2>この店舗で案内されているサービス</h2><p>'+E(s['official_name'])+'（'+E(s['fields']['address']['value'])+'）の公式案内で確認したサービスは'+str(len(items))+'件です。受付・空き・料金は利用前に公式窓口でご確認ください。</p>')
        if different:
            result.append('<p>同じチェーンの通常比較店の掲載一覧に見られないサービス：'+E('、'.join(different))+'。掲載内容の比較であり、他店にサービスがないことを示すものではありません。</p>')
        result.append('<ul>'+''.join('<li><a href="#'+E(i)+'">'+E(z['label'])+'</a></li>' for i,z in items)+'</ul></section>')
        result.append('<section><h2>店舗基本情報</h2>'+table(row(FACILITY_LABELS[f],c,labels) for f,c in s['fields'].items() if visible(c) and f not in ('service_list','fee','same_day','reservation','carry_in','prohibited','service_hours','duration','quantity','delivery','combination','eligible_user','membership','staff_service','self_service','unique_features'))+'</section>')
        result.append('<section><h2>各サービスの利用条件・料金</h2><p>個店の公式案内と、チェーン・提供者共通の案内を区別しています。日付付き告知は恒常サービスと同じ扱いにしません。</p>')
        for i,z in items:
            result.append('<article id="'+E(i)+'"><h3>'+E(z['label'])+'</h3><p>'+E(PUBLIC_SCOPE[z['listing']['scope']])+' '+cite(z['listing']['source_id'])+'</p>')
            result.append(table(row(CONDITION_LABELS[f],c,labels) for f,c in z['conditions'].items() if visible(c)))
            prices=[p for p in z['price_examples'] if clean_fact(p['condition'])]
            if prices:
                result.append('<h4>公式案内の料金例</h4><ul>'+''.join('<li>'+E(f'{p["yen"]:,}円／{p["unit"]}（{p["tax"]}） {clean_fact(p["condition"])}')+'（'+E(PUBLIC_SCOPE[p['scope']])+'） '+cite(p['source_id'])+'</li>' for p in prices)+'</ul>')
            result.append('</article>')
        result.append('</section>')
        dated=[z for i,z in listed(s) if z['listing']['scope']=='dated_official_announcement']
        if dated:
            result.append('<section><h2>日付付きの公式告知</h2><ul>'+''.join('<li>'+E(z['label'])+'（現在の運用は要確認） '+cite(z['listing']['source_id'])+'</li>' for z in dated)+'</ul></section>')
        no=[z for z in s['services'].values() if z['listing']['status']=='利用不可']
        if no:result.append('<details><summary>公式案内で非対応と示されているサービス（'+str(len(no))+'件）</summary><ul>'+''.join('<li>'+E(z['label'])+' '+cite(z['listing']['source_id'])+'</li>' for z in sorted(no,key=lambda z:z['label']))+'</ul></details>')
        result.append('<h2>情報の読み方</h2><p>公開されている公式資料に基づく比較です。サービス一覧は全機能の網羅を保証するものではありません。個店の条件・空き・最終料金は訪問前に確認してください。<a href="method-current.html">調査方法</a>。</p>')
        desc=s['official_name']+'で案内されている'+ '、'.join(z['label'] for i,z in items[:5])+'などの利用条件・料金・店舗情報を公式根拠とともに整理。'
        write(out,path(s),head(close(result),path(s),desc,True))
    hub=page('7社93店舗のサービス・利用条件比較')
    hub.append('<p>通常比較店7店と特徴店舗86店を、公式案内に基づき整理しました。既存DCM・コーナン157店の目的別比較とは別の選定店舗群です。'+E(d['checked_jst'])+'確認。</p>')
    hub.append('<p>掲載されているサービスの利用条件、料金、設備、条件の出典を店舗別に確認できます。</p>')
    hub.append('<label for="expansion-query">店舗・サービス検索</label> <input id="expansion-query" type="search" placeholder="例：刺繍、スーツケース、ドッグラン"><p id="expansion-count" aria-live="polite"></p>')
    for brand,stores in groups.items():
        name=stores[0]['chain']
        hub.append('<section><h2><a href="'+chain_path(brand)+'">'+E(name)+'（'+str(len(stores))+'店舗）</a></h2><ul>')
        chain=page(name+'｜'+str(len(stores))+'店舗のサービス比較')
        chain.append('<p><a href="'+HUB+'">7社93店舗の比較一覧</a>。選定した通常比較店1店舗と特徴店舗の公式掲載情報を比較します。全国全店の集計ではありません。</p>')
        chain.append('<section><h2>店舗ごとの掲載サービス</h2><ul>')
        services=defaultdict(list)
        for st in sorted(stores,key=lambda x:(x['selection']!='ordinary_reference',x['official_name'])):
            labels=' '.join(z['label'] for i,z in current(st)); dif=highlighted(st)
            selection='通常比較店' if st['selection']=='ordinary_reference' else '特徴店舗'
            summary_text='・'.join(dif[:5]) if dif else '・'.join(z['label'] for i,z in current(st)[:5])
            line='<a href="'+path(st)+'">'+E(st['official_name'])+'</a>｜'+E(selection)+'｜'+E(st['fields']['address']['value'])+'｜'+E(summary_text)
            hub.append('<li class="expansion-result" data-search="'+E(labels)+'">'+line+'</li>')
            chain.append('<li>'+line+'</li>')
            for i,z in current(st):services[i].append((st,z))
        hub.append('</ul></section>')
        chain.append('</ul></section><section><h2>サービスから店舗を比較</h2><p>選定店舗の公式掲載件数。掲載されていないことは非対応を意味しません。個別条件は各店舗のサービス欄で確認してください。</p>')
        for i,group in sorted(services.items(),key=lambda item:(-len(item[1]),item[1][0][1]['label'])):
            chain.append('<h3>'+E(group[0][1]['label'])+'（'+str(len(group))+'店舗）</h3><ul>'+''.join('<li><a href="'+path(st)+'#'+E(i)+'">'+E(st['official_name'])+'</a></li>' for st,z in group)+'</ul>')
        chain.append('</section>')
        write(out,chain_path(brand),head(close(chain),chain_path(brand),name+'の選定'+str(len(stores))+'店舗を、通常比較店と特徴店舗のサービス掲載・利用条件へのリンクで比較。',True))
    hub.append('<p><a href="facility-search.html">DCM・コーナン157店の目的別検索</a></p>')
    hub.append('<script>const q=document.getElementById("expansion-query"),r=[...document.querySelectorAll(".expansion-result")],c=document.getElementById("expansion-count");function filter(){const terms=q.value.normalize("NFKC").toLowerCase().trim().split(/\\s+/).filter(Boolean);let n=0;for(const x of r){const text=(x.textContent+" "+x.dataset.search).normalize("NFKC").toLowerCase();x.hidden=!terms.every(t=>text.includes(t));if(!x.hidden)n++}c.textContent=n+"店舗（公式掲載サービスの検索結果）"}q.addEventListener("input",filter);filter();</script>')
    write(out,HUB,head(close(hub),HUB,'7社93店舗のサービス・設備・利用条件を公式根拠とともに比較。通常比較店と特徴店舗の違いを確認できます。',True))
    return summary
if __name__=='__main__':
    d=load();validate(d);print(json.dumps(stats(d),ensure_ascii=False,indent=2))

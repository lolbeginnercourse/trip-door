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
def generate(out,head,write):
    d=load();src=validate(d);summary=stats(d)
    def cite(k):
        s=src[k]
        return '<a href="'+E(s['url'])+'">公式根拠 '+E(s['checked_jst'])+'</a>'
    def value(c):
        x=c['value']
        if x is None:return E(c['status'])
        if isinstance(x,list):
            if any(isinstance(v,dict) for v in x):
                return '<ul>'+''.join('<li>'+E(v['service_id'])+'：'+E(v['value'])+'（'+E(SCOPE[v['scope']])+ '） '+cite(v['source_id'])+'</li>' for v in x)+'</ul>'
            return E('、'.join(map(str,x)))
        return E(x)
    def row(label,c):
        return '<tr><th scope="row">'+E(label)+'</th><td>'+value(c)+'</td><td>'+E(c['status'])+'</td><td>'+E(SCOPE.get(c['scope'],''))+'</td><td>'+(cite(c['source_id']) if c['source_id'] else '')+'</td></tr>'
    def table(rows):
        return '<div style="overflow-x:auto"><table><thead><tr><th>項目</th><th>内容</th><th>確認状態</th><th>範囲</th><th>根拠</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
    groups=defaultdict(list)
    for s in d['stores']:
        groups[s['chain']].append(s)
        result=page(s['official_name']+'｜追加店舗調査')
        result.append('<p><a href="'+HUB+'">7社93店舗の追加調査一覧</a>。確認版・既存DCM/コーナン157店の利用目的判定とは別。掲載は受付成立を意味しません。通常店は比較基準として選んだ店舗で、非掲載の機能が存在しないとは断定しません。</p>')
        result.append('<section><h2>店舗基本情報と確認状態</h2>'+table(row(FACILITY_LABELS[f],c) for f,c in s['fields'].items() if f not in ('service_list','fee','same_day','reservation','carry_in','prohibited','service_hours','duration','quantity','delivery','combination','eligible_user','membership','staff_service','self_service'))+'</section>')
        result.append('<section><h2>利用できるサービスの掲載と条件</h2><p>料金例の適用条件、個店固有の確認、共通規定、根拠不足を区別しています。表示は調査記録であり、現地利用を保証しません。</p>')
        for id,z in sorted(s['services'].items()):
            result.append('<details id="'+E(id)+'"><summary>'+E(z['label'])+'｜'+E(z['listing']['status'])+'</summary><p>'+E(SCOPE[z['listing']['scope']])+' '+cite(z['listing']['source_id'])+'</p>')
            if z['listing']['status']!='利用不可':
                result.append(table(row(CONDITION_LABELS[f],c) for f,c in z['conditions'].items()))
                if z['price_examples']:
                    result.append('<ul>'+''.join('<li>'+E(f'{p["yen"]:,}円／{p["unit"]}（{p["tax"]}） {p["condition"]}')+' '+cite(p['source_id'])+'</li>' for p in z['price_examples'])+'</ul>')
            result.append('</details>')
        result.append('</section><h2>調査上の注意</h2><ul>'+''.join('<li>'+E(n)+'</li>' for n in s['notes'])+'<li>根拠不足は利用不可ではありません。個店の条件・空き・最終料金は訪問前に確認してください。</li></ul>')
        write(out,path(s),head(close(result),path(s),s['official_name']+'のサービス掲載・利用条件・料金例・設備・根拠を分けた確認版。'+s['store_id'],True))
    hub=page('7社93店舗の追加調査・比較候補')
    hub.append('<p>通常比較店7店と特徴店舗86店。既存157店の目的・条件集計にはまだ混ぜていません。追加データは調査・確認版です。'+E(d['checked_jst'])+'。</p>')
    hub.append('<p>店舗基本項目28・サービス別条件17。公式の根拠が確認できたものと未確認・明示的非対応を区別します。</p>')
    hub.append('<label for="expansion-query">追加店舗・サービス検索</label> <input id="expansion-query" type="search" placeholder="例：刺繍、スーツケース、ドッグラン"><p id="expansion-count" aria-live="polite"></p>')
    for brand,stores in groups.items():
        hub.append('<section><h2>'+E(brand)+'（'+str(len(stores))+'店舗）</h2><ul>')
        for s in sorted(stores,key=lambda x:(x['selection']!='ordinary_reference',x['official_name'])):
            feature=s['fields']['unique_features']['value'] or '通常比較店'
            labels=' '.join(z['label'] for z in s['services'].values() if z['listing']['status']!='利用不可')
            hub.append('<li class="expansion-result" data-search="'+E(labels)+'"><a href="'+path(s)+'">'+E(s['official_name'])+'</a>｜'+E(feature)+'｜'+E(s['fields']['address']['value'])+'</li>')
        hub.append('</ul></section>')
    hub.append('<p>掲載確認 '+str(summary['listings'].get('掲載確認',0))+'件・掲載候補 '+str(summary['listings'].get('掲載候補',0))+'件・明示非対応 '+str(summary['listings'].get('利用不可',0))+'件。<a href="facility-search.html">既存157店の目的別検索</a></p>')
    hub.append('<script>const q=document.getElementById("expansion-query"),r=[...document.querySelectorAll(".expansion-result")],c=document.getElementById("expansion-count");function filter(){const terms=q.value.normalize("NFKC").toLowerCase().trim().split(/\\s+/).filter(Boolean);let n=0;for(const x of r){const text=(x.textContent+" "+x.dataset.search).normalize("NFKC").toLowerCase();x.hidden=!terms.every(t=>text.includes(t));if(!x.hidden)n++}c.textContent=n+"店舗（調査候補・条件適合を保証しない）"}q.addEventListener("input",filter);filter();</script>')
    write(out,HUB,head(close(hub),HUB,'7社93店舗の追加比較調査。通常店舗と特別なサービスを持つ候補を公式根拠・確認状態別に整理。',True))
    return summary
if __name__=='__main__':
    d=load();validate(d);print(json.dumps(stats(d),ensure_ascii=False,indent=2))

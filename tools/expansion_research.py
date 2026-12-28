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
UNKNOWN_COPY=re.compile(r'未確認|根拠不足|未確定|未公表|不明|確認できな|未特定|未調査|未検証')
PUBLIC_SCOPE={**SCOPE,'provider_policy_not_store_confirmed':'提供者共通案内（個店の条件とは別）','chain_policy_for_listed_service':'チェーン共通案内（店舗での運用は要確認）','dated_official_announcement':'日付付き公式告知（現在の運用は要確認）'}
def clean_fact(x):
    if not isinstance(x,str):return x
    # Drop an explicitly uncertain parenthetical or independent clause, never
    # replace it with a positive assertion. Preserve actual eligibility limits.
    x=x.replace("素材は指定適合品に限り購入先の条件は未確認","素材は指定適合品に限る")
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
    from tools.editorial_fact_rewrite import factual_text
    return factual_text('。'.join(kept).strip('、。 ・'))
def visible(c):
    return c['status'] not in ('根拠不足','掲載候補') and c['value'] is not None and bool(clean_fact(c['value']))
def chain_path(key):return 'expansion-chain-'+key+'.html'
# Local pages are preserved only where a defensible distinct decision can be
# made. The other specialist counters remain in a consolidated directory, not
# independently generated URLs. All source records stay in the audit dataset.
DEDUP_CHAINS={'minit','kinkos','magic'}
SPECIALIST_KEEP={'minit:1184','minit:2004','minit:2021','minit:2035','minit:2044'}
def standalone(s):
    return not (s['chain_key']=='minit' and s['selection']!='ordinary_reference' and s['store_id'] not in SPECIALIST_KEEP)
def loc_anchor(s):return 'location-'+s['store_id'].replace(':','-')
def target(s,service=None):
    if standalone(s):return path(s)+('#'+service if service else '')
    return chain_path(s['chain_key'])+'#'+loc_anchor(s)
def current_services(s):
    return [(i,z) for i,z in sorted(s['services'].items()) if z['listing']['status']=='掲載確認' and z['listing']['scope']!='dated_official_announcement']
def fingerprint(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def raw_service_metrics(s):
    return {(i,f,str(clean_fact(v['value']))) for i,z in current_services(s) for f,v in z['conditions'].items() if visible(v)} | {(i,'price',p['yen'],p['unit'],p['tax'],str(clean_fact(p['condition']))) for i,z in current_services(s) for p in z['price_examples'] if clean_fact(p['condition'])}
def comparison_peer(s,stores):
    a=raw_service_metrics(s)
    others=[t for t in stores if t['chain_key']==s['chain_key'] and t['store_id']!=s['store_id']]
    return max(others,key=lambda t:(len(a&raw_service_metrics(t))/max(1,len(a|raw_service_metrics(t))),t['store_id']))
def shared_conditions(d):
    # Only identical scope, source, value, label kind and service ID can move
    # together. Never transfer a store-specific condition to another store.
    shared_scopes={'chain_policy_for_listed_service','provider_policy_not_store_confirmed','brand_common','brand_common_not_service_provider'}
    pool=defaultdict(dict)
    for s in d['stores']:
        if s['chain_key'] not in DEDUP_CHAINS:continue
        for i,z in current_services(s):
            for f,c in z['conditions'].items():
                if visible(c) and c['scope'] in shared_scopes:
                    pool[(s['chain_key'],i,'condition',f,fingerprint(c))][s['store_id']]=c
            for p in z['price_examples']:
                if clean_fact(p['condition']) and p['scope'] in shared_scopes:
                    pool[(s['chain_key'],i,'price','',fingerprint(p))][s['store_id']]=p
    by=defaultdict(list)
    for (ch,i,kind,f,fp),records in pool.items():
        if len(records)>=2:by[(ch,i,tuple(sorted(records)))].append((kind,f,fp,next(iter(records.values()))))
    groups=defaultdict(list);mapping={};refs=defaultdict(set)
    for (ch,i,ids),rows in sorted(by.items()):
        anchor='common-'+i+'-'+str(len(groups[ch])+1)
        groups[ch].append((anchor,i,ids,rows))
        for sid in ids:
            refs[(sid,i)].add(anchor)
            for kind,f,fp,_ in rows:mapping[(sid,i,kind,f,fp)]=anchor
    return groups,mapping,refs
# Direct sources for the focused editorial distinctions. They are independent
# factual paraphrases; underlying evidence is retained, not copied wholesale.
LOCAL_ADDITIONS={
 'kinkos:n002':('平日は21:30、土曜は19:30までが受付の目安。日曜・祝日は休業。閉店30分前の受付締切を踏まえた比較。','https://www.kinkos.co.jp/store/aichi/n002/'),
 'kinkos:ky001':('平日の受付締切は19:30、土日祝は18:30（閉店30分前）。','https://www.kinkos.co.jp/store/kyoto/ky001/'),
 'kinkos:o014':('大判白黒コピーのセルフ利用を案内。平日21:30、土日祝19:30で受付終了（閉店30分前）。','https://www.kinkos.co.jp/store/osaka/o014/'),
 'kinkos:o001':('大判白黒コピーのセルフ利用を案内。平日21:30、土日祝18:30で受付終了（閉店30分前）。','https://www.kinkos.co.jp/store/osaka/o001/'),
 'kinkos:kb001':('土日祝は12:30〜13:30の休業を挟み、最終受付は18:00。平日の閉店30分前とは別条件。','https://www.kinkos.co.jp/store/hyogo/kb001/'),
 'magic:makuhari':('新規の品物受付と後払い利用者の来店は20:00まで。20:00以降は隣接するリアット！で受取りのみ。Alipay・WeChat Payはリアット！側だけの案内。','https://makuharishintoshin.aeonmall.jp/shop/9802e466-62f9-442b-9a9a-a16ccf3b1557'),
 'magic:obihiro':('帯広店は毎日19:00に閉店。駐車場と受け渡しボックスを公式案内で確認できる。','https://shop.magicmachine-rs.com/detail/619/'),
 'minit:2004':('東京駅グランスタ地下1階の改札内窓口。改札への入場条件は鉄道事業者の規則を確認する必要がある。','https://www.minit.co.jp/shopsearch/detail/2004/'),
 'minit:2021':('JR新横浜駅2階の北口改札内。平日も休憩による中断があり、土日祝の終了は19:00。','https://www.minit.co.jp/shopsearch/detail/2021/'),
}
def expansion_reasons(d):
    from tools.store_selection import reason_markup
    sources={x['id']:x for x in d['sources']}
    ordinary={s['chain_key']:s for s in d['stores'] if s['selection']=='ordinary_reference'}
    counts=Counter((s['chain_key'],i) for s in d['stores'] for i,z in current_services(s))
    preferred={
      'cainz:yoshikawa':['cashierless_shop','co_located_vet','dog_nursery'],
      'hands:map-shinjuku':['jewelry_repair','laser_engraving','other_daccebda8a9f'],
      'hands:map-shinsaibashi':['other_2354ad2f193a','other_9bb8219a5757','seal_order'],
      'hands:map-hakata':['other_0f9f4ffb0d99','other_daccebda8a9f','other_7ac914d03cd1'],
      'kitamura:4937':['photo_gallery','self_photo_studio','studio_mario'],
      'kitamura:8436':['merci_studio','self_photo_studio','photo_gallery'],
      'kitamura:4994':['paper_select_print','self_photo_studio','photo_gallery'],
      'kitamura:4125':['photo_gallery','camera_trial','custom_frame'],
      'kitamura:4012':['portrait_studio','self_photo_studio','photo_gallery'],
      'kitamura:shinjuku':['other_sh_reversal','photo_gallery','self_photo_studio'],
      'kitamura:hiroshima':['film_development','camera_appraisal','camera_coating'],
      'petemo:makuhari':['dog_pool','dog_run_indoor','dog_run_outdoor'],
      'petemo:kaihin':['groom_model'],
      'petemo:hinode-shop':['dog_nursery','dog_training_overnight','dog_run'],
      'petemo:nagoyanishi':['pet_emergency','dog_training'],
      'petemo:takamatsu':['dog_run'],
      'petemo:niihama':['dog_run'],
      'petemo:hiroshima':['dog_run_indoor','dog_run_outdoor'],
      'petemo:inage':['pet_adoption','pet_interaction'],
    }
    result={}
    for s in d['stores']:
        sid=s['store_id'];ch=s['chain_key'];items=dict(current_services(s));base=ordinary[ch]
        baseitems=dict(current_services(base));diff=[i for i in items if i not in baseitems]
        source=sources[s['fields']['official_url']['source_id']]
        r=dict(source_url=s['fields']['official_url']['value'],checked=source['checked_jst'],basis='',reason='',features=[],detail=None,cohort_size=CHAIN_COUNTS[ch])
        if s['selection']=='ordinary_reference':
            r.update(reason='通常比較店。チェーン共通サービスと特徴店舗の掲載・受付条件の違いを比較するため基準店に選定。',basis='通常比較店1店舗')
            result[sid]=r;continue
        # Preserve the originally recorded distinguishing feature when it is
        # backed by a listed specific service; prefer concrete features over
        # broad adjectives and arbitrary alphabetic order.
        keys=preferred.get(sid,[])
        if ch=='cainz' and sid!='cainz:yoshikawa':keys=['laser_self','diy_space_rental']
        if ch=='minit':keys=['suitcase_specialist']
        if ch=='magic':keys=['onepoint_embroidery','name_embroidery']
        ids=[i for i in keys if i in diff]
        more=sorted((i for i in diff if i not in ids),key=lambda i:(counts[ch,i],i))
        ids=(ids+more)[:3] if ch!='minit' else ids[:1]
        r['features']=[dict(id=i,label=items[i]['label'],listed_count=counts[ch,i],source_url=sources[items[i]['listing']['source_id']]['url']) for i in ids]
        if ch=='minit':
            r.update(reason='スーツケース修理専門窓口。通常比較店の総合修理窓口と提供サービス・受付経路が異なるため選定。',basis='通常比較店との業態・掲載の比較')
            c=s['fields']['restrictions']
            if visible(c):r['detail']={'text':clean_fact(c['value']),'url':sources[c['source_id']]['url'],'checked':sources[c['source_id']]['checked_jst']}
            if sid in ('minit:2035','minit:2044'):
                r['detail']={'text':('通常月曜は21:30閉店。選定専門窓口中で遅い閉店時間。' if sid=='minit:2035' else '通常月曜は8:00開店。選定専門窓口中で早い開店時間。'),'url':source['url'],'checked':source['checked_jst']}
        elif sid=='kinkos:pacifico':
            r.update(reason='パシフィコ横浜の展示ホール・会議センター等に拠点を置く会場内型店舗。通常の街中店舗とは利用場面が異なるため選定。',basis='個店公式所在地')
        elif ids:
            labels='・'.join(items[i]['label'] for i in ids)
            r.update(reason=labels+'の公式掲載があり、'+base['official_name']+'の掲載一覧と異なるサービスを比較できるため選定。',basis='通常比較店1店舗との掲載差')
        else:
            r.update(reason='公式案内に基づき、個店の受付条件・施設の違いを比較するため選定。',basis='公式店舗案内')
        if sid in LOCAL_ADDITIONS:
            note,url=LOCAL_ADDITIONS[sid];r['detail']={'text':note,'url':url,'checked':d['checked_jst']}
        elif sid=='minit:1184':
            c=items['suitcase_wheel']['conditions']['same_day'];r['detail']={'text':'キャスター交換：'+clean_fact(c['value']),'url':sources[c['source_id']]['url'],'checked':sources[c['source_id']]['checked_jst']}
        elif r['detail'] is None:
            choices=[]
            for i in ids:
                for f in ['equipment','carry_in','reservation','same_day','quantities','service_hours','fee','delivery','prohibited']:
                    c=items[i]['conditions'][f];v=clean_fact(c['value'])
                    if visible(c) and c['scope'] in ('store_specific','store_specific_official_directory','co_located_facility') and isinstance(v,str) and 5<=len(v)<=120 and not UNKNOWN_COPY.search(v):
                        choices.append((i,f,v,c));break
            if choices:
                i,f,v,c=choices[0];ss=sources[c['source_id']];r['detail']={'text':items[i]['label']+'：'+v,'url':ss['url'],'checked':ss['checked_jst']}
        result[sid]=r
    return result

def expansion_tree(d):
    from tools.store_selection import directory_item
    reasons=expansion_reasons(d);groups=defaultdict(list)
    for s in d['stores']:groups[s['chain_key']].append(s)
    return ''.join('<details><summary>'+E(stores[0]['chain'])+'（'+str(len(stores))+'店舗）</summary><p><a href="'+chain_path(key)+'">企業別比較へ</a></p><ul>'+''.join(directory_item(s['official_name'],target(s),s['fields']['address']['value'],reasons[s['store_id']]) for s in sorted(stores,key=lambda x:(x['selection']!='ordinary_reference',x['official_name'])))+'</ul></details>' for key,stores in groups.items())

def generate(out,head,write):
    d=load();src=validate(d);summary=stats(d)
    shared,shared_map,shared_refs=shared_conditions(d)
    all_stores={s["store_id"]:s for s in d["stores"]}
    from tools.store_selection import reason_markup,directory_item
    reasons=expansion_reasons(d)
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
    def current(s):return current_services(s)
    def highlighted(s):
        return [z['label'] for i,z in current(s) if i not in ordinary[s['chain_key']]]
    groups=defaultdict(list)
    ordinary={s['chain_key']:set(i for i,z in current(s)) for s in d['stores'] if s['selection']=='ordinary_reference'}
    for s in d['stores']:
        groups[s['chain_key']].append(s)
        if not standalone(s):continue
        items=current(s);different=highlighted(s);labels={i:z['label'] for i,z in s['services'].items()}
        result=page(s['official_name']+'｜サービス・利用条件・料金')
        result.append('<p><a href="'+HUB+'">7社93店舗の一覧</a> / <a href="'+chain_path(s['chain_key'])+'">'+E(s['chain'])+'の店舗比較</a></p>')
        result.append('<section><h2>この店舗を選定した理由・特徴</h2><p>'+reason_markup(reasons[s['store_id']])+'</p></section>')
        result.append('<section><h2>この店舗で案内されているサービス</h2><p>'+E(s['official_name'])+'（'+E(s['fields']['address']['value'])+'）の公式案内で確認したサービスは'+str(len(items))+'件です。受付・空き・料金は利用前に公式窓口でご確認ください。</p>')
        if different:
            result.append('<p>同じチェーンの通常比較店の掲載一覧に見られないサービス：'+E('、'.join(different))+'。掲載内容の比較であり、他店にサービスがないことを示すものではありません。</p>')
        result.append('<ul>'+''.join('<li><a href="#'+E(i)+'">'+E(z['label'])+'</a></li>' for i,z in items)+'</ul></section>')
        if s['chain_key'] in DEDUP_CHAINS:
            peer=comparison_peer(s,d['stores']);this=dict(current(s));other=dict(current(peer));extra=sorted(this.keys()-other.keys());alternative=sorted(other.keys()-this.keys())
            result.append('<section><h2>他の選定店舗と比べた利用上の違い</h2><p>サービス掲載・条件が近い比較先：<a href="'+target(peer)+'">'+E(peer['official_name'])+'</a>。店舗の営業時間や設備、提供窓口は別々に確認しています。</p>')
            if extra:result.append('<p>この店舗の公式掲載差：'+E('、'.join(this[i]['label'] for i in extra))+'。比較先の一覧にないという意味で、非対応とは断定しません。</p>')
            if alternative:result.append('<p>比較先で掲載されている追加サービス：'+E('、'.join(other[i]['label'] for i in alternative))+'。</p>')
            for field in ('opening_hours','restrictions','equipment_list','payment'):
                x=s['fields'][field];y=peer['fields'][field]
                # Only display differences when both values are independently
                # sourced and genuinely different. Avoid turning absence into no.
                if visible(x) and visible(y) and x['scope']=='store_specific' and y['scope']=='store_specific' and x['value']!=y['value']:
                    result.append('<h3>'+E(FACILITY_LABELS[field])+'の違い</h3><ul><li>'+E(s['official_name'])+'：'+val(x,labels)+' '+cite(x['source_id'])+'</li><li>'+E(peer['official_name'])+'：'+val(y,{i:z['label'] for i,z in peer['services'].items()})+' '+cite(y['source_id'])+'</li></ul>')
            if s['store_id'] in LOCAL_ADDITIONS:
                note,url=LOCAL_ADDITIONS[s['store_id']]
                result.append('<p><strong>'+E(note)+'</strong> <a href="'+E(url)+'">公式店舗案内（2026-12-27確認）</a></p>')
            if s['store_id'] in ('minit:2035','minit:2044'):
                cohort=[x for x in d['stores'] if x['chain_key']=='minit' and x['selection']!='ordinary_reference']
                times=[(re.findall(r'\d{1,2}:\d{2}',x['fields']['opening_hours']['value'].split(' / ')[0]),x) for x in cohort]
                if s['store_id']=='minit:2044' and all(t and tuple(map(int,t[0].split(':'))) >= (8,0) for t,x in times):
                    result.append('<p>選定した43専門窓口の通常月曜の開店時刻を比較すると、8:00開店の川崎は最も早いグループです。<a href="'+chain_path('minit')+'#location-comparison">比較表</a>。</p>')
                if s['store_id']=='minit:2035' and all(t and tuple(map(int,t[-1].split(':'))) <= (21,30) for t,x in times):
                    result.append('<p>選定した43専門窓口の通常月曜の閉店時刻を比較すると、21:30閉店の新宿は最も遅いグループです。<a href="'+chain_path('minit')+'#location-comparison">比較表</a>。修理完了時刻の保証ではありません。</p>')
            result.append('</section>')
        result.append('<section><h2>店舗基本情報</h2>'+table(row(FACILITY_LABELS[f],c,labels) for f,c in s['fields'].items() if visible(c) and f not in ('service_list','fee','same_day','reservation','carry_in','prohibited','service_hours','duration','quantity','delivery','combination','eligible_user','membership','staff_service','self_service','unique_features'))+'</section>')
        result.append('<section><h2>各サービスの利用条件・料金</h2><p>個店の公式案内と、チェーン・提供者共通の案内を区別しています。日付付き告知は恒常サービスと同じ扱いにしません。</p>')
        for i,z in items:
            result.append('<article id="'+E(i)+'"><h3>'+E(z['label'])+'</h3><p>'+E(PUBLIC_SCOPE[z['listing']['scope']])+' '+cite(z['listing']['source_id'])+'</p>')
            result.append(table(row(CONDITION_LABELS[f],c,labels) for f,c in z['conditions'].items() if visible(c) and (s['store_id'],i,'condition',f,fingerprint(c)) not in shared_map))
            refs=sorted(shared_refs.get((s['store_id'],i),()))
            if refs:result.append('<p>共通案内：'+ ' / '.join('<a href="'+chain_path(s['chain_key'])+'#'+a+'">'+E(z['label'])+'の共通条件・料金</a>' for a in refs)+'</p>')
            prices=[p for p in z['price_examples'] if clean_fact(p['condition']) and (s['store_id'],i,'price','',fingerprint(p)) not in shared_map]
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
    hub.append('<p>通常比較店7店と特徴店舗86店を、公式案内に基づき整理しました。サービス条件が共通する専門窓口は店舗比較表にまとめ、店舗固有の違いがある店舗は個別ページに掲載しています。既存DCM・コーナン157店の目的別比較とは別の選定店舗群です。'+E(d['checked_jst'])+'確認。</p>')
    hub.append('<p>各店舗名の横に、選定理由と通常比較店との公式掲載差を記載します。通常比較店は各社1店舗であり、他の全店舗にサービスがない意味ではありません。</p>')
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
            hub.append(directory_item(st['official_name'],target(st),st['fields']['address']['value'],reasons[st['store_id']],cls='expansion-result',search=labels+' '+reasons[st['store_id']]['reason']))
            chain.append(directory_item(st['official_name'],target(st),st['fields']['address']['value'],reasons[st['store_id']]))
            for i,z in current(st):services[i].append((st,z))
        hub.append('</ul></section>')
        chain.append('</ul></section><section><h2>サービスから店舗を比較</h2><p>選定店舗の公式掲載件数。掲載されていないことは非対応を意味しません。個別条件は各店舗のサービス欄で確認してください。</p>')
        for i,group in sorted(services.items(),key=lambda item:(-len(item[1]),item[1][0][1]['label'])):
            chain.append('<h3>'+E(group[0][1]['label'])+'（'+str(len(group))+'店舗）</h3><ul>'+''.join('<li><a href="'+target(st,i)+'">'+E(st['official_name'])+'</a></li>' for st,z in group)+'</ul>')
        chain.append('</section>')
        if brand in DEDUP_CHAINS:
            chain.append('<section id="location-comparison"><h2>店舗別の受付・支払い・設備の比較</h2><p>各店舗の公式情報を横断比較。営業時間と実際の受付締切は異なる場合があります。</p>')
            for st in stores:
                chain.append('<h3 id="'+loc_anchor(st)+'">'+E(st['official_name'])+'</h3>')
                ls={i:z['label'] for i,z in st['services'].items()}
                chain.append(table(row(FACILITY_LABELS[f],st['fields'][f],ls) for f in ('opening_hours','restrictions','payment','equipment_list','contact') if visible(st['fields'][f]) and st['fields'][f]['scope'] in ('store_specific','store_specific_official_directory','co_located_facility')))
                if st['store_id'] in LOCAL_ADDITIONS:
                    v,u=LOCAL_ADDITIONS[st['store_id']];chain.append('<p>'+E(v)+' <a href="'+E(u)+'">公式店舗案内（2026-12-27確認）</a></p>')
                # Every contracted page retains all sourced, non-shared rows
                # and price examples in its directory rather than dropping facts.
                if not standalone(st):
                    for i,z in current(st):
                        rr=[row(CONDITION_LABELS[f],c,ls) for f,c in z['conditions'].items() if visible(c) and (st['store_id'],i,'condition',f,fingerprint(c)) not in shared_map]
                        pp=[p for p in z['price_examples'] if clean_fact(p['condition']) and (st['store_id'],i,'price','',fingerprint(p)) not in shared_map]
                        refs=sorted(shared_refs.get((st['store_id'],i),()))
                        if rr or pp or refs:chain.append('<h4>'+E(z['label'])+'</h4><p>'+cite(z['listing']['source_id'])+' '+ ' / '.join('<a href="#'+a+'">共通条件・料金</a>' for a in refs)+'</p>'+table(rr)+''.join('<p>'+E(f'{p["yen"]:,}円／{p["unit"]}（{p["tax"]}） {clean_fact(p["condition"])}')+'（'+E(PUBLIC_SCOPE[p['scope']])+'） '+cite(p['source_id'])+'</p>' for p in pp))
                    no=[z for z in st['services'].values() if z['listing']['status']=='利用不可']
                    if no:chain.append('<details><summary>公式案内で非対応のサービス</summary><p>'+'、'.join(E(z['label'])+' '+cite(z['listing']['source_id']) for z in no)+'</p></details>')
            chain.append('</section><section><h2>サービス別の共通の利用条件・料金例</h2><p>同じ根拠・値・適用範囲を持つ案内をまとめています。以下に列挙した対象店舗の掲載サービスに対応する共通案内で、個店の実際の受付や価格と同一とは限りません。</p>')
            for anchor,i,ids,rr in shared[brand]:
                st=all_stores[ids[0]];label=st['services'][i]['label']
                chain.append('<article id="'+E(anchor)+'"><h3>'+E(label)+'｜共通案内</h3><p>対象掲載店（'+str(len(ids))+'店）：'+'、'.join('<a href="'+target(all_stores[sid])+'">'+E(all_stores[sid]['official_name'])+'</a>' for sid in ids)+'</p>')
                chain.append(table(row(CONDITION_LABELS[f],obj,{i:label}) for kind,f,fp,obj in rr if kind=='condition'))
                for kind,f,fp,p in rr:
                    if kind=='price':chain.append('<p>'+E(f'{p["yen"]:,}円／{p["unit"]}（{p["tax"]}） {clean_fact(p["condition"])}')+'（'+E(PUBLIC_SCOPE[p['scope']])+'） '+cite(p['source_id'])+'</p>')
                chain.append('</article>')
            chain.append('</section>')
        write(out,chain_path(brand),head(close(chain),chain_path(brand),name+'の選定'+str(len(stores))+'店舗を、通常比較店と特徴店舗のサービス掲載・利用条件へのリンクで比較。',True))
    hub.append('<p><a href="facility-search.html">DCM・コーナン157店の目的別検索</a></p>')
    hub.append('<script>const q=document.getElementById("expansion-query"),r=[...document.querySelectorAll(".expansion-result")],c=document.getElementById("expansion-count");function filter(){const terms=q.value.normalize("NFKC").toLowerCase().trim().split(/\\s+/).filter(Boolean);let n=0;for(const x of r){const text=(x.textContent+" "+x.dataset.search).normalize("NFKC").toLowerCase();x.hidden=!terms.every(t=>text.includes(t));if(!x.hidden)n++}c.textContent=n+"店舗（公式掲載サービスの検索結果）"}q.addEventListener("input",filter);filter();</script>')
    write(out,HUB,head(close(hub),HUB,'7社93店舗のサービス・設備・利用条件を公式根拠とともに比較。通常比較店と特徴店舗の違いを確認できます。',True))
    summary["standalone_pages"]=sum(standalone(s) for s in d["stores"])
    summary["consolidated_locations"]=sum(not standalone(s) for s in d["stores"])
    summary["shared_condition_groups"]=sum(len(x) for x in shared.values())
    summary["shared_fact_instances"]=len(shared_map)
    return summary
if __name__=='__main__':
    d=load();validate(d);print(json.dumps(stats(d),ensure_ascii=False,indent=2))

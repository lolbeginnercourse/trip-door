"""Build a separate, reproducible listing snapshot from the published 3.1.0
records and dated observations. This is NOT the unavailable v89 generator.
No current-service acceptance or price totals are inferred from a listing.
Run from any directory: python tools/build_listing_snapshot.py [--check].
"""
from pathlib import Path
from collections import Counter, defaultdict
import csv, hashlib, html, io, json, re, sys, unicodedata

ROOT = Path(__file__).resolve().parents[1]
INPUTS = [
    'facility-analysis-dcm.json', 'facility-analysis-kohnan.json',
    'data/kohnan-v89-followup-84-store-observations.json',
    'data/kohnan-remaining-10-store-observations.json',
    'data/kohnan-review-integration-candidates.csv',
    'data/camp-depot-v89-current-recheck.json',
    'data/dcm-v89-condition-followup-20261226.json',
]
POLICY = 'listing-snapshot-20261226.1'
def read(p): return json.loads((ROOT / p).read_text(encoding='utf-8'))
def norm(s): return ' '.join(unicodedata.normalize('NFKC', s).split())
def digest(b): return hashlib.sha256(b).hexdigest()
def enc(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def jsontext(x): return json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n'
def pct(p,n): return round(100*p/n,1) if n else None

# New labels are deliberately narrower than old concepts where needed.
ALIASES = {
    'DIY LABO': ('self_workshop','セルフ工房','equipment'),
    'コイン精米': ('rice_polishing_machine','コイン精米機','equipment'),
    '自転車 シェアサービス': ('bike_share','自転車シェア','service'),
    'AED': ('aed','AED','equipment'),
    'ペット コーナー（生体）': ('pet_live_animal_department','ペット生体コーナー','specialty_department'),
    '100円SHOP': ('hundred_yen_shop','100円ショップ','co_located_facility'),
    '授乳室': ('nursing_room','授乳室','amenity'),
    '薬店': ('pharmacy_department','薬店','specialty_department'),
    'EV充電器スタンド': ('ev_charging_station','EV充電器','equipment'),
    '銀行ATM': ('bank_atm','銀行ATM','equipment'),
    'ペットしつけ教室': ('pet_training_unspecified','ペットしつけ教室','program'),
    '産直館': ('local_produce_market','産直館','product_sales'),
    'レーザー加工 サービス': ('laser_processing','レーザー加工','service'),
    'ネットで注文・店舗 で受取ロッカー': ('pickup_locker','ネット注文受取ロッカー','equipment'),
    'ファーマーズカウンター': ('farmers_counter','ファーマーズカウンター','facility'),
}

def create_snapshot():
    inputs={p:digest((ROOT/p).read_bytes()) for p in INPUTS}
    old={ch:read(f'facility-analysis-{ch}.json') for ch in ('dcm','kohnan')}
    # Canonical IDs only; source raw names and variant IDs stay as evidence.
    catalog={}
    rawmap=defaultdict(set)
    for ch,d in old.items():
        for c in d['aggregates']['service_catalog']:
            key=(ch,c['canonical_service_id'])
            if c['id']==c['canonical_service_id']:
                catalog[key]=(c['label'],c['entity_type'])
        for s in d['stores']:
            for z in s['services']:
                k=z['canonical_service_id']; key=(ch,k)
                catalog.setdefault(key,(z['label'],z['entity_type']))
                if catalog[key][1]!=z['entity_type']:
                    raise ValueError(f'entity conflict {key}')
                if ch=='kohnan':
                    for raw in z['raw_names']:rawmap[norm(raw)].add(k)
    for raw,(k,label,typ) in ALIASES.items():
        catalog.setdefault(('kohnan',k),(label,typ))
        rawmap[norm(raw)].add(k)
    if any(len(v)!=1 for v in rawmap.values()):
        raise ValueError('Ambiguous Kohnan raw mapping: '+str({k:v for k,v in rawmap.items() if len(v)!=1}))
    def base_records(ch,s):
        rows=[]
        for z in s['services']:
            if z['status']!='present' or z['entity_type']=='unclassified':continue
            for raw in z['raw_names']:
                rows.append(dict(canonical_id=z['canonical_service_id'],raw_name=raw,source_section='legacy_unspecified',
                    fee_display=None,source_url=s['source_url'],checked_jst=s['source_checked_at'],
                    source_kind='legacy_store_record',variant_ids=z.get('variant_ids',[]),
                    evidence_ids=z.get('evidence_ids',[])))
        return rows
    store_inputs={}
    def add(s,kind):
        i=s['store_id']
        if i in store_inputs:raise ValueError('Duplicate store observation '+i)
        store_inputs[i]=(s,kind)
    for p in INPUTS[2:4]:
        for s in read(p)['stores']:add(s,p)
    # The 12 reviewed stores have classified evidence; normalize at canonical level.
    candidates=defaultdict(list)
    with (ROOT/INPUTS[4]).open(encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f):candidates[r['store_id']].append(r)
    for i,rs in candidates.items():
        items=[]
        for r in rs:
            k=r['canonical_service_id']
            # Same-purpose canonical IDs in reviewed rows retain raw variant and mapping basis.
            # Preserve the candidate's narrower source item ID, not a fabricated variant.
            catalog.setdefault(('kohnan',k),(r['normalized_label'],r['entity_type']))
            items.append(dict(raw_name=r['raw_service_name'],canonical_id=k,source_section='service',
                fee_display=None if r['fee_as_written']=='未確認' else r['fee_as_written'],
                condition_summary=r['condition_as_written'] or None,
                source_item_id=r['source_item_id'],mapping_basis=r['mapping_basis'],
                additional_evidence_url=r['additional_evidence_url'] or None))
        add(dict(store_id=i,official_name=rs[0]['store_name'],source_url=rs[0]['source_url'],
            checked_jst=rs[0]['source_checked_at'],index_snapshot_age='not_recorded',
            service_list_status='listed',observations=items),INPUTS[4])
    for s in read(INPUTS[5])['stores']:
        add(dict(store_id=s['store_id'],source_url=s['source_url'],checked_jst=read(INPUTS[5])['checked_jst'],
            index_snapshot_age=s['index_snapshot_age'],service_list_status='section_not_observed',
            observations=[dict(raw_name=r['label'],source_section='facility',fee_display=None) for r in s['facilities']]),INPUTS[5])
    stores=[]; changes=[]; uncatalogued=[]
    for ch,d in old.items():
        for s in d['stores']:
            i=s['store_id']; baseline=base_records(ch,s)
            previous={r['canonical_id'] for r in baseline}
            rec={k:s[k] for k in ('store_id','official_name','chain_id','prefecture','prefecture_code','region_status','municipality','address','source_url')}
            rec['chain_key']=ch
            rec['legacy_service_list_status']=s['service_list_status']
            if ch=='dcm':
                rows=baseline; rec['service_list_status']='legacy_listed' if s['service_list_status']=='listed' else 'unknown'
                rec['source_kind']='legacy_store_record'; rec['source_checked_at']=s['source_checked_at']
                absent={}
            else:
                o,kind=store_inputs.pop(i)
                if o['source_url']!=s['source_url']:raise ValueError('URL/store ID mismatch '+i)
                if 'prefecture' in o and o['prefecture']!=s['prefecture']:raise ValueError('Prefecture mismatch '+i)
                rec['source_kind']=kind; rec['source_checked_at']=o['checked_jst'];rec['index_snapshot_age']=o.get('index_snapshot_age')
                rec['service_list_status']=o['service_list_status']
                rows=[]
                for a in o['observations']:
                    raw=a['raw_name']; matches=rawmap.get(norm(raw),set())
                    k=a.get('canonical_id') or (next(iter(matches)) if len(matches)==1 else None)
                    if not k:
                        uncatalogued.append(dict(store_id=i,raw_name=raw,source_section=a['source_section'],source_url=s['source_url']))
                        continue
                    row={**a,'canonical_id':k,'source_url':s['source_url'],'checked_jst':o['checked_jst'],'source_kind':kind}
                    rows.append(row)
                absent={a['canonical_service_id']:{**a,'source_url':s['source_url'],'checked_jst':o['checked_jst']}
                        for a in o.get('explicit_ended_services',[])}
            grouped=defaultdict(list)
            for r in rows: grouped[r['canonical_id']].append(r)
            rec['listings']={}
            for k,rs in sorted(grouped.items()):
                label,typ=catalog[(ch,k)]
                if k in absent:raise ValueError('Conflicting positive and negative '+i+' '+k)
                rec['listings'][k]=dict(label=label,entity_type=typ,status='listed',availability_status='unknown',evidence=rs)
            rec['explicit_ended_services']=absent
            now=set(grouped)
            if previous!=now or absent or (ch=='kohnan' and s['service_list_status']!=rec['service_list_status']):
                changes.append(dict(store_id=i,official_name=s['official_name'],
                    previous_service_list_status=s['service_list_status'],new_service_list_status=rec['service_list_status'],
                    added_listing_ids=sorted(now-previous),not_reobserved_ids=sorted(previous-now-set(absent)),
                    explicit_ended_ids=sorted(absent),source_url=s['source_url'],checked_at=rec['source_checked_at']))
            stores.append(rec)
    if store_inputs:raise ValueError('Unknown store IDs '+str(store_inputs))
    if uncatalogued:raise ValueError('Unmapped source labels: '+str(uncatalogued))
    if len(stores)!=157 or len({s['store_id'] for s in stores})!=157:raise ValueError('Cohort mismatch')
    stores.sort(key=lambda s:(s['chain_key'],s['store_id']))
    summaries={}
    for ch in ('dcm','kohnan'):
        cohort=[s for s in stores if s['chain_key']==ch]
        ids=sorted({k for s in cohort for k in (set(s['listings'])|set(s['explicit_ended_services']))})
        def frequencies(sub):
            result=[]
            for k in ids:
                p=[s['store_id'] for s in sub if k in s['listings']]
                a=[s['store_id'] for s in sub if k in s['explicit_ended_services']]
                if not p and not a:continue
                label,typ=catalog[(ch,k)]
                result.append(dict(id=k,label=label,entity_type=typ,N=len(sub),P=len(p),A=len(a),U=len(sub)-len(p)-len(a),
                    listing_rate_percent=pct(len(p),len(sub)),listed_store_ids=p,explicit_ended_store_ids=a))
            return sorted(result,key=lambda x:(-x['P'],x['id']))
        def summary(sub):
            return dict(N=len(sub),section_status_counts=dict(Counter(s['service_list_status'] for s in sub)),services=frequencies(sub))
        total=summary(cohort)
        regions=[]
        groups=defaultdict(list)
        for s in cohort:
            if s['region_status']=='confirmed' and s['prefecture_code']:groups[s['prefecture_code']].append(s)
        for code,sub in sorted(groups.items()):
            names={s['prefecture'] for s in sub}
            if len(names)!=1:raise ValueError('Conflicting prefecture code '+code)
            regions.append(dict(prefecture_code=code,prefecture=next(iter(names)),store_ids=[s['store_id'] for s in sub],**summary(sub)))
        total['regions']=regions
        total['unresolved_region_store_ids']=[s['store_id'] for s in cohort if s['region_status']!='confirmed' or not s['prefecture_code']]
        total['store_profiles']=[]
        for s in cohort:
            candidates=[]
            for t in cohort:
                if s['store_id']==t['store_id']:continue
                row=compare(s,t)
                if row['listing_jaccard_percent'] is not None:candidates.append(row)
            candidates.sort(key=lambda r:(-r['listing_jaccard_percent'],-r['common_listed_count'],r['store_id']))
            same_region=[r for r in candidates if r['same_prefecture']]
            total['store_profiles'].append(dict(store_id=s['store_id'],similar_candidates=candidates[:5],regional_candidates=same_region[:5]))
        summaries[ch]=total
    payload=dict(schema='listing-snapshot-1',policy=POLICY,
        scope='157 selected store records only; Kohnan current indexed observations, DCM legacy records and separate dated condition evidence; no actual availability guarantee',
        inputs_sha256=inputs,builder_sha256=digest(Path(__file__).read_bytes()),stores=stores,chains=summaries,changes=changes,
        dcm_condition_evidence=read(INPUTS[-1]),camp_depot_brand_common_evidence=read(INPUTS[5])['brand_common_evidence'])
    payload['data_version']=digest(enc(payload))
    return payload

def compare(s,t):
    # Service composition only, exclude sales, facilities, equipment, amenities etc.
    def positives(x):return {k for k,r in x['listings'].items() if r['entity_type']=='service'}
    a,b=positives(s),positives(t); ea=set(s['explicit_ended_services']); eb=set(t['explicit_ended_services'])
    common=a&b; union=a|b; comparable=(a|ea)&(b|eb); pos_union=comparable&union
    both_confirmed_score=pct(len(common),len(pos_union)) if comparable and pos_union else None
    # Listing Jaccard without two positive inventories is undefined, not zero/100.
    listing_score=pct(len(common),len(union)) if a and b and union and comparable else None
    return dict(store_id=t['store_id'],same_prefecture=bool(s['region_status']==t['region_status']=='confirmed' and
        s['prefecture_code'] and s['prefecture_code']==t['prefecture_code']),
        target_prefecture_code=t['prefecture_code'],common_listed_ids=sorted(common),
        common_listed_count=len(common),listing_union_count=len(union),
        listing_jaccard_percent=listing_score,comparable_item_count=len(comparable),
        comparable_positive_union_count=len(pos_union),confirmed_state_similarity_percent=both_confirmed_score,
        a_only_listed_ids=sorted(a-b),b_only_listed_ids=sorted(b-a),
        interpretation='掲載構成のみ。未掲載は利用不可ではない。双方確認済み比較も利用条件の一致を示さない。比較割合は共通掲載数÷双方確認済みの正状態和。')

def csvtext(rows,fields):
    f=io.StringIO(newline=''); w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore',lineterminator='\n')
    w.writeheader();w.writerows(rows);return f.getvalue()

def render(payload):
    v=payload['data_version']; E=lambda x:html.escape(str(x),quote=True)
    def row(vals):return '<tr>'+''.join('<td>'+E(x)+'</td>' for x in vals)+'</tr>'
    def table(headers,rows):
        return '<div style="overflow-x:auto"><table><thead><tr>'+''.join('<th>'+E(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join(row(r) for r in rows)+'</tbody></table></div>'
    out=['<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,follow"><title>店舗別掲載情報・再集計｜できること百科</title><link rel="stylesheet" href="style.css"></head><body><main class="wrap">',
         '<nav><a href="index.html">ホーム</a> / <a href="facility-analysis.html">店舗機能分析</a></nav><h1>店舗別掲載情報・再集計</h1>',
         '<p>調査対象157店舗（DCM 43、コーナン114）。全国全店舗の提供率ではありません。コーナンは2026年12月26日時点のウェブ索引による観測（索引の鮮度は店舗ごとに異なる）。DCMは12月22〜23日の旧店舗記録および別途追加条件根拠。実際の受付・稼働、料金総額、禁止事項は未確認です。</p>',
         '<p>旧111件はサービス欄確認12件追加と、販売情報のみだったCAMP DEPOT 5件を混在させた集計です。未掲載は非対応ではありません。明示的に終了したサービスだけ別に集計します。</p>',
         '<p>データ版 <code style="overflow-wrap:anywhere">'+v+'</code> / <a href="data/listing-snapshot.json">JSON</a> / <a href="data/listing-snapshot.csv">CSV</a> / <a href="data/listing-snapshot-search.json">検索データ</a> / <a href="data/listing-snapshot-changes.csv">更新履歴</a></p>']
    for ch,t in payload['chains'].items():
        name='DCM' if ch=='dcm' else 'コーナン'
        out.append(f'<section id="{ch}"><h2>{name}：{t["N"]}店舗の掲載状況</h2>')
        status_labels={'listed':'独立したサービス欄あり','combined_section':'サービス・施設混合欄','section_not_observed':'サービス欄未確認','legacy_listed':'旧資料に掲載欄あり','unknown':'未確認'}
        out.append('<p>'+E(' / '.join(f'{status_labels[k]} {n}店舗' for k,n in sorted(t['section_status_counts'].items())))+'</p>')
        out.append('<h3>都道府県別</h3>'+table(['都道府県','対象店舗数','サービス欄あり・混合欄','欄未確認'],[(r['prefecture'],r['N'],sum(r['section_status_counts'].get(k,0) for k in ('listed','combined_section','legacy_listed')),r['N']-sum(r['section_status_counts'].get(k,0) for k in ('listed','combined_section','legacy_listed'))) for r in t['regions']]))
        for r in t['regions']:
            out.append('<details><summary>'+E(r['prefecture'])+'の機能別内訳</summary>'+table(['機能','掲載 P','明示終了 A','未確認 U','対象 N'],[(f['label'],f['P'],f['A'],f['U'],f['N']) for f in r['services']])+'</details>')
        out.append('<h3>機能別掲載集計</h3>'+table(['機能','種別','掲載あり P','明示終了 A','未確認 U','対象 N','掲載率 %'],[(r['label'],r['entity_type'],r['P'],r['A'],r['U'],r['N'],r['listing_rate_percent']) for r in t['services']]))
        out.append('<h3>店舗別の掲載構成と同都道府県の比較候補</h3>')
        profiles={p['store_id']:p for p in t['store_profiles']}; names={s['store_id']:s['official_name'] for s in payload['stores']}
        for s in payload['stores']:
            if s['chain_key']!=ch:continue
            i=s['store_id']; candidates=profiles[i]['regional_candidates']
            out.append('<details id="'+E(i)+'"><summary>'+E(s['official_name']+'（'+s['prefecture']+'・'+s['municipality']+'）')+'</summary><p><a href="'+E(s['source_url'])+'">公式店舗ページ</a> / '+E(status_labels[s['service_list_status']])+' / '+E(s['source_checked_at'])+'</p>')
            out.append('<p>掲載機能：'+E('、'.join(r['label'] for r in s['listings'].values()) or '確認なし')+'</p>')
            if s['listings']:out.append(table(['機能','掲載名称','費用表示（総額ではない）'],[(r['label'],' / '.join(sorted({e['raw_name'] for e in r['evidence']})),' / '.join(sorted({e.get('fee_display') or '未確認' for e in r['evidence']}))) for r in s['listings'].values()]))
            if s['explicit_ended_services']:out.append('<p>公式に終了を明示：'+E('、'.join(s['explicit_ended_services']))+'</p>')
            out.append(table(['同都道府県の候補','共通掲載数','掲載集合の和','掲載Jaccard %','双方確認比較項目数','双方確認・正状態和','双方確認比較 %'],[(names[r['store_id']],r['common_listed_count'],r['listing_union_count'],r['listing_jaccard_percent'],r['comparable_item_count'],r['comparable_positive_union_count'],r['confirmed_state_similarity_percent'] if r['confirmed_state_similarity_percent'] is not None else '算出なし') for r in candidates]) if candidates else '<p>比較可能な候補なし。類似度は算出しません。</p>')
            out.append('</details>')
        out.append('</section>')
    out.append('</main></body></html>\n')
    csvrows=[]; search=[]
    for s in payload['stores']:
        common={k:s[k] for k in ('store_id','official_name','chain_key','prefecture','prefecture_code','municipality','source_url','source_checked_at','service_list_status')}
        search.append({**common,'listed_ids':sorted(s['listings']),'listing_labels':{k:r['label'] for k,r in s['listings'].items()},'raw_names':sorted({e['raw_name'] for r in s['listings'].values() for e in r['evidence']}),'explicit_ended_ids':sorted(s['explicit_ended_services'])})
        for k,r in s['listings'].items():
            csvrows.append({**common,'canonical_id':k,'label':r['label'],'entity_type':r['entity_type'],'status':'listed','availability_status':'unknown','raw_names':' | '.join(sorted({e['raw_name'] for e in r['evidence']})),'fee_display':' | '.join(sorted({e.get('fee_display') or '未確認' for e in r['evidence']}))})
        for k in s['explicit_ended_services']:
            csvrows.append({**common,'canonical_id':k,'status':'explicit_ended','availability_status':'not_available_as_of_stated_date'})
        if not s['listings'] and not s['explicit_ended_services']:csvrows.append({**common,'status':'unknown'})
    for r in csvrows:r['data_version']=v
    changes=[{**r,'data_version':v,**{k:';'.join(r[k]) for k in ('added_listing_ids','not_reobserved_ids','explicit_ended_ids')}} for r in payload['changes']]
    return {'facility-listing-snapshot.html':'\n'.join(out),
        'data/listing-snapshot.json':jsontext(payload),
        'data/listing-snapshot-search.json':jsontext(dict(data_version=v,store_count=len(search),stores=search)),
        'data/listing-snapshot.csv':csvtext(csvrows,['data_version','store_id','official_name','chain_key','prefecture','prefecture_code','municipality','source_url','source_checked_at','service_list_status','canonical_id','label','entity_type','status','availability_status','raw_names','fee_display']),
        'data/listing-snapshot-changes.csv':csvtext(changes,['data_version','store_id','official_name','previous_service_list_status','new_service_list_status','added_listing_ids','not_reobserved_ids','explicit_ended_ids','source_url','checked_at'])}

def historical_notices(payload):
    """Leave old analysis data and anchors intact; conspicuously link to current snapshot."""
    counts=payload['chains']['kohnan']['section_status_counts']
    notice=('<!-- listing-snapshot-notice:start -->\n'
        '<aside class="fa-card" aria-label="データ更新のお知らせ"><p><strong>掲載情報の更新</strong></p>'
        '<p>ここから下は2026年12月24日生成の旧分析版（3.1.0）です。'
        f'コーナンの最新掲載観測は対象114店中、独立サービス欄{counts.get("listed",0)}店、'
        f'混合欄{counts.get("combined_section",0)}店、サービス欄未確認{counts.get("section_not_observed",0)}店。'
        '実利用の確認数ではありません。地域・サービス集計・掲載構成の比較は'
        '<a href="facility-listing-snapshot.html">最新の店舗別掲載情報・再集計</a>を参照してください。'
        '旧目的別・組み合わせ分析は履歴として保持し、最新の判定結果とは扱いません。</p></aside>\n'
        '<!-- listing-snapshot-notice:end -->')
    names=set(read('facility-analysis-pages-manifest.json')['pages'])|{'facility-analysis.html','facility-analysis-dcm.html','facility-analysis-kohnan.html'}
    files={}
    for name in sorted(names):
        file=ROOT/name
        if file.suffix!='.html':continue
        body=file.read_text(encoding='utf-8')
        body=re.sub(r'<!-- listing-snapshot-notice:start -->.*?<!-- listing-snapshot-notice:end -->','',body,flags=re.S)
        if not re.search(r'<main[^>]*>',body):raise ValueError('Missing main: '+name)
        body=re.sub(r'(<main[^>]*>)',lambda m:m.group(1)+notice,body,count=1)
        files[name]=body
    return files

def main():
    payload=create_snapshot(); items=render(payload);items.update(historical_notices(payload))
    for path,content in items.items():
        target=ROOT/path
        if '--check' in sys.argv:
            if not target.is_file() or target.read_bytes()!=content.encode():raise SystemExit('stale generated output: '+path)
        else:target.write_bytes(content.encode())
    print('data_version',payload['data_version'])
    print('stores',len(payload['stores']),'changes',len(payload['changes']))
    for ch,r in payload['chains'].items():print(ch,r['N'],r['section_status_counts'],len(r['services']),'IDs',len(r['regions']),'regions')
if __name__=='__main__':main()

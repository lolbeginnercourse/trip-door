"""Evidence-scoped selection profiles for every expansion location.

The legacy cohort and expansion cohort have different research denominators.
Do not combine a listing-only lead with a documented conditional candidate,
and do not infer service absence from a missing record.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from pathlib import Path
import gzip, json, re
from tools.build_purpose_analysis import E
from tools.expansion100_topics import TOPICS, area, slug_label, clean_public, topic_path
from tools.expansion100_decisions import SCENARIOS, service_kind, stable, POS, DIRECT
from tools.expansion_research import CONDITION_LABELS

PET_GUIDE='expansion100-pet-hotel-conditions.html'
CONDITION_HUB='expansion100-condition-guide.html'
ROOT=Path(__file__).resolve().parents[1]

# These compare the *question* side by side, not a joint status/rate.
PET_KEYS={
 'hotel_cat':'hotel-cat-night',
 'hotel_large_dog':'hotel-large-dog',
 'hotel_age_10':'hotel-age-10',
 'hotel_new_online':'hotel-new-online',
 'hotel_first_no_trial':'hotel-first-no-trial',
 'hotel_8_nights':'hotel-eight-nights',
 'hotel_medication':'hotel-medication',
 'hotel_staff_24h':'hotel-staff-24h',
}
# Links are related questions, not equivalence mappings. The old exact
# scenario is displayed verbatim and its decision state is preserved.
LEGACY_TOPICS={
 'wood':('own-wood','wood-10'),'tool-rental':('drill-2n','drill-4n'),
 'truck':('large-transport','heavy-truck'),'shoe':('shoe',),
 'pet-hotel':('pet-overnight','pet-short'),'pet-groom':('pet-groom','pet-wash'),
 'bike':('bike-today','bike-home'),'tire':('tire-general','tire-carry15'),
 'photo':('photo-print',),'reform':('remodel-home',),'id-photo':('photo-id',),
 'key-making':('duplicate-key',),'online-pickup':('online-pickup',),
 'kerosene-delivery':('kerosene-delivery',),'clothes-repair':('own-hemming','bought-hemming'),
 'fabrication':('laser-own-self','laser-staff')
}
LEGACY_POS={'documented_fit':'個店条件の候補','conditional_candidate':'条件付き候補'}
OLD_LABELS={'listing_candidate':'条件の根拠がある候補','conditional_restriction':'個別条件の制限記載','condition_excluded':'指定条件に明示不一致'}
STATE_LABELS={'support':'肯定的な記載','limit':'制限・対象範囲の記載','both':'肯定と制限の併記'}

def state(ms):
    st={m[-1] for m in ms}
    return 'both' if 'both' in st or len(st)>1 else next(iter(st))

def service_link(targets,s,lab):
    return targets[s['id']].split('#')[0]+'#'+slug_label(s,lab)

def label_set(s):
    return {lab for lab,fields in s['services'].items() if any(r['scope'] in DIRECT and r['status'] in POS for rs in fields.values() for r in rs)}

def old_store_path(sid):
    return 'store-'+sid.replace(':','-')+'.html'

class Parity:
    def __init__(self,stores,analysis,legacy=None):
        self.analysis=analysis
        self.legacy=legacy[0] if legacy else json.loads(gzip.decompress((ROOT/'data/purpose-analysis.json.gz').read_bytes()))
        self.legacy_detail=legacy[1] if legacy else None
        self.legacy_by=defaultdict(list);self.legacy_region=defaultdict(list)
        for r in self.legacy['results']:
            self.legacy_by[r['scenario_id']].append(r)
            if r['status'] in LEGACY_POS:
                st=self.legacy['stores'][r['store_id']]
                self.legacy_region[(r['scenario_id'],st['prefecture'])].append(r)

        self.stores=analysis.stores
        self.labels={s['id']:label_set(s) for s in stores}
        self.by=defaultdict(list);self.same_service=defaultdict(list);self.topic_kind=defaultdict(list)
        self.combos=defaultdict(list);self.stats=Counter()
        for s in stores:
            sid=s['id'];self.by[s['brand_id']].append(s)
            pre,city=area(s['address'])
            if pre:
                for l in self.labels[sid]:self.same_service[(pre,l)].append(sid)
                for k,ob in analysis.tm[sid].items():
                    for l in ob['labels']:self.topic_kind[(pre,k,service_kind(k,l))].append((sid,l))
        for pair,ids in analysis.pairs.items():
            for sid in ids:self.combos[sid].append(pair)
        self.ref={bid:[s for s in ss if s['reference']] for bid,ss in self.by.items()}
        self.service_counts=Counter((s['brand_id'],l) for s in stores for l in self.labels[s['id']])
        self.profiles={}
        for s in stores:
            sid=s['id'];labs=self.labels[sid]
            fields=defaultdict(set)
            for key,fact,r in analysis.facts[sid]:
                if r['status'] in POS|{'利用不可'}:fields[key[1]].add(key[2])
            # A "direct" service may only have a service listing or provider
            # identity, not stable operational fields. Keep these distinct.
            effective={lab:sorted(ks) for lab,ks in fields.items() if ks and lab in labs}
            pre,city=area(s['address'])
            prof={'id':sid,'direct_labels':sorted(labs),'condition_fields':effective,
                  'direct_topics':sorted(k for k,o in analysis.tm[sid].items() if o['labels']),
                  'scenario_keys':sorted(analysis.dec[sid]),'combination_count':len(self.combos[sid]),
                  'reference_store':bool(s['reference']),'prefecture':pre,
                  'selection_scope':'個店条件' if effective else '個店サービス案内' if labs else '施設案内'}
            self.profiles[sid]=prof
        self.stats.update(profiles=len(self.profiles),condition_profiles=sum(bool(p['condition_fields']) for p in self.profiles.values()),direct_profiles=sum(bool(p['direct_labels']) for p in self.profiles.values()),facility_lead_profiles=sum(not p['direct_labels'] for p in self.profiles.values()),combination_profiles=sum(bool(p['combination_count']) for p in self.profiles.values()))

    def independent_gate(self,candidates):
        # Same minimum test for all candidates: direct stable decision facts
        # and at least two differentiating condition fields, OR a concrete
        # local distinction plus a genuinely independent comparable tariff or
        # rare cross-purpose combination within the selected brand. Repeated
        # chain policies and singular location labels alone cannot pass.
        allowed={'fee','carry_in','eligible_user','reservation','prohibited','equipment','quantities','delivery','service_hours','same_day','purchase_condition'}
        combos=Counter((self.stores[i]['brand_id'],pair) for pair,ids in self.analysis.pairs.items() for i in ids)
        kept=set();audit={}
        for sid in sorted(candidates):
            st=self.stores[sid]
            fields={(key[1],key[2]) for key,fact,r in self.analysis.facts[sid] if len(self.analysis.fact_coverage[fact])==1 and key[2] in allowed}
            rarecombo=any(combos[(st['brand_id'],pair)]==1 for pair in self.combos[sid])
            price=bool(self.analysis.fee_by_store.get(sid))
            # A 60-minute estimate alone may be a uniform chain price, so only
            # count it if the same brand has a different listed basic estimate.
            washes=[w for w in self.analysis.wash if w[0]['id']==sid]
            if washes:
                v=washes[0][3]
                price=price or any(w[0]['brand_id']==st['brand_id'] and w[3][4:6]==v[4:6] and w[3][-1]!=v[-1] for w in self.analysis.wash)
            ok=len(fields)>=2 or (len(fields)>=1 and (rarecombo or price))
            # A dated price or a particular class schedule is a useful
            # comparison record, not sufficient reason for nearly identical
            # evergreen store pages. Consolidate with the dated comparison.
            subject_labs={lab for lab,field in fields}
            dated_only=(st['brand']=='コメリ' and subject_labs=={'灯油宅配受付'}) or (st['brand']=='PARTS CLUB' and subject_labs=={'ビーズ作家による講習会'})
            if ok and dated_only:
                ok=False;self.stats['dated_topic_consolidated']+=1
            audit[sid]={'stable_unique_fields':len(fields),'rare_documented_combination':rarecombo,'comparable_price':price,'dated_topic_consolidation':dated_only,'independent':ok}
            if ok:kept.add(sid)
        self.stats['independent_candidates_reviewed']=len(candidates)
        self.stats['independent_retained']=len(kept)
        self.stats['independent_consolidated']=len(candidates-kept)
        return kept,audit

    def alternatives(self,s):
        """Same region and service kind, never arbitrary topic neighbors."""
        sid=s['id'];pre,city=area(s['address'])
        if not pre:return []
        choices=[]
        for lab in sorted(self.labels[sid],key=lambda l:(self.service_counts[(s['brand_id'],l)],l)):
            matches={i:lab for i in self.same_service[(pre,lab)]}
            for topic,obj in self.analysis.tm[sid].items():
                if lab not in obj['labels']:continue
                for i,l in self.topic_kind[(pre,topic,service_kind(topic,lab))]:
                    matches.setdefault(i,l)
            candidates=[(self.stores[i],l) for i,l in matches.items() if i!=sid and self.stores[i]['address']!=s['address']]
            if not candidates:continue
            candidates.sort(key=lambda x:(area(x[0]['address'])[1]!=city,x[0]['brand_id']==s['brand_id'],x[0]['name']))
            choices.append((lab,len(candidates),candidates[0]))
        return choices

    def compact_markup(self,s,targets):
        """One navigational analysis card inside every existing store section.
        Raw conditions are not copied a second time: links point to the existing
        scoped service records, including common evidence pages.
        """
        sid=s['id'];p=self.profiles[sid];labs=p['direct_labels']
        out=['<div class="exp100-profile" id="profile-'+E(sid)+'">']
        if p['condition_fields']:
            out.append('<h3>利用目的・条件から選ぶ</h3><p>個店のサービス条件に根拠がある項目を、利用目的ごとに整理しました。以下は利用前に確認する具体的な条件です。</p><ul>')
            ranked=sorted(p['condition_fields'].items(),key=lambda q:(-len(q[1]),self.service_counts[(s['brand_id'],q[0])],q[0]))
            for lab,fields in ranked[:3]:
                out.append('<li><a href="#'+slug_label(s,lab)+'">'+E(lab)+'</a>：'+E('・'.join(CONDITION_LABELS.get(f,f) for f in fields[:6]))+'（根拠項目'+str(len(fields))+'種類）</li>')
            out.append('</ul>');self.stats['render_condition_profiles']+=1
        elif labs:
            out.append('<h3>個店の案内にある利用サービス</h3><ul>')
            for lab in labs[:4]:out.append('<li><a href="#'+slug_label(s,lab)+'">'+E(lab)+'</a></li>')
            out.append('</ul>');self.stats['render_service_profiles']+=1
        else:
            # A location lead remains an actual listed location, not a
            # verified service result. Show the documented menu categories and
            # source in the existing facility details below.
            kinds=[TOPICS[k][0] for k,o in self.analysis.tm[sid].items() if o['menu']]
            out.append('<h3>施設案内から比較する利用目的</h3>')
            if kinds:out.append('<p>'+E('・'.join(kinds[:4]))+'に関する施設案内。具体的な利用先は下記の公式施設案内を参照してください。</p>')
            else:out.append('<p>所在地と公式の施設・設備案内を基に比較する拠点です。下記の案内から目的に合う窓口を選べます。</p>')
            self.stats['render_facility_profiles']+=1
        # Strong question to same service evidence, not cross-service inference.
        if p['scenario_keys']:
            out.append('<p><strong>具体条件を確認：</strong> ')
            links=[]
            for k in p['scenario_keys'][:3]:
                # Pick a positive or limiting statement; the actual scope is in
                # the linked source record, not a new broad yes/no claim.
                lab,_,_,_=self.analysis.dec[sid][k][0]
                links.append('<a href="#'+slug_label(s,lab)+'">'+E(SCENARIOS[k][1])+'</a>')
            out.append('／'.join(links)+'</p>');self.stats['render_scenario_profiles']+=1
        if self.combos[sid]:
            a,b=self.combos[sid][0]
            aa,bb=next((x,y) for x in self.analysis.tm[sid][a]['labels'] for y in self.analysis.tm[sid][b]['labels'] if x!=y)
            out.append('<p><strong>同拠点の別サービス：</strong><a href="#'+slug_label(s,aa)+'">'+E(aa)+'</a>＋<a href="#'+slug_label(s,bb)+'">'+E(bb)+'</a>（同時利用の確約ではない）</p>')
            self.stats['render_combination_profiles']+=1
        alt=self.alternatives(s)
        if alt:
            lab,n,(q,l)=alt[0]
            out.append('<p><strong>同都道府県で比較できる別拠点：</strong>'+E(lab)+'に対応する根拠 '+str(n)+'候補。例：<a href="'+E(service_link(targets,q,l))+'">'+E(q['brand']+' '+q['name'])+'</a>。掲載条件・所在地を個別に確認。</p>')
            self.stats['render_alternative_profiles']+=1
        # Offer old-cohort alternatives only where the exact older scenario
        # has a documented or conditional candidate in the same prefecture.
        # We never reuse its conditions as findings for the new location.
        if labs and p['prefecture']:
            match=None
            for topic in p['direct_topics']:
                for old in LEGACY_TOPICS.get(topic,()):
                    rr=self.legacy_region.get((old,p['prefecture']),[])
                    if rr:
                        match=(old,rr[0]);break
                if match:break
            if match:
                old,r=match;st=self.legacy['stores'][r['store_id']]
                title=self.legacy['scenarios'][old]['definition']['title']
                out.append('<p><strong>同都道府県の既存DCM・コーナン調査：</strong><a href="'+E(old_store_path(r['store_id']))+'">'+E(st['official_name'])+'</a>（'+E(LEGACY_POS[r['status']])+'）。別の指定目的「<a href="purpose-'+E(old)+'.html">'+E(title)+'</a>」の判定で、当店の利用条件とは区別します。</p>')
                self.stats['legacy_alternative_profiles']+=1
        out.append('</div>')
        self.stats['rendered_profiles']+=1
        return ''.join(out)

    def brand_reference_markup(self,bid,targets):
        ss=self.by[bid];reference=self.ref[bid]
        direct=[s for s in ss if self.labels[s['id']]]
        if not direct:
            return ''
        self.stats['brand_profile_comparisons']+=1
        out=['<section><h2>基準店と選定店舗の利用条件・掲載範囲</h2><p>選定母集団'+str(len(ss))+'拠点のうち個店サービスの根拠がある'+str(len(direct))+'拠点について、サービス名称ごとの掲載根拠を比較。全国の店舗網羅率やサービスの有無を示すものではありません。</p>']
        if reference:
            out.append('<p>基準店：'+'、'.join('<a href="'+E(targets[s['id']])+'">'+E(s['name'])+'</a>' for s in reference[:3])+'。選定店舗間の差は各店の確認できた案内の範囲です。</p>')
        labs=Counter(l for s in direct for l in self.labels[s['id']])
        out.append('<ul>')
        # Show rare actionable features as well as ubiquitous ones. Never write
        # "ordinary stores cannot" unless a specific explicit source says so.
        for lab,n in sorted(labs.items(),key=lambda q:(q[1],q[0]))[:12]:
            eligible=[s for s in direct if lab in self.labels[s['id']]]
            ref_hit=[s for s in reference if lab in self.labels[s['id']]]
            ex=next((s for s in eligible if not s['reference']),eligible[0])
            out.append('<li><strong>'+E(lab)+'</strong>：選定'+str(n)+'拠点に個店根拠。例 <a href="'+E(service_link(targets,ex,lab))+'">'+E(ex['name'])+'</a>')
            if ref_hit:out.append('／基準店にも根拠あり：<a href="'+E(service_link(targets,ref_hit[0],lab))+'">'+E(ref_hit[0]['name'])+'</a>')
            out.append('。</li>')
        out.append('</ul></section>')
        return ''.join(out)

    def legacy_topic_markup(self,topic):
        keys=LEGACY_TOPICS.get(topic,())
        if not keys:return ''
        out=['<section><h2>DCM・コーナンと比較するときの指定目的</h2><p>追加ブランドのサービス案内と、既存157店への具体的な条件判定は別の調査です。既存側の質問・条件・結果をそのまま示し、件数を合算しません。</p>']
        for key in keys:
            case=self.legacy['scenarios'][key]['definition'];rows=self.legacy_by[key]
            counts=Counter(r['status'] for r in rows if r['status'] in LEGACY_POS or r['status']=='condition_excluded')
            label={**LEGACY_POS,'condition_excluded':'指定条件に明示不一致'}
            out.append('<h3><a href="purpose-'+E(key)+'.html">'+E(case['title'])+'</a></h3><p>指定条件：'+E(case['condition'])+'。')
            if counts:out.append(E('、'.join(label[k]+' '+str(n)+'店' for k,n in counts.items()))+'（既存調査内）。')
            out.append('</p>')
            pos=[r for r in rows if r['status'] in LEGACY_POS]
            if pos:
                out.append('<ul>')
                # Diverse brands / areas first, keep exact status.
                chosen=[];chains=set()
                for r in pos:
                    if r['chain'] in chains:continue
                    chains.add(r['chain']);chosen.append(r)
                for r in chosen[:2]:
                    st=self.legacy['stores'][r['store_id']]
                    out.append('<li><a href="'+E(old_store_path(r['store_id']))+'">'+E(st['official_name'])+'</a>｜'+E(st['prefecture']+' '+st['municipality'])+'｜'+E(LEGACY_POS[r['status']])+'</li>')
                out.append('</ul>')
        out.append('</section>');self.stats['cross_cohort_topic_comparisons']+=1
        self.stats['cross_cohort_legacy_scenarios']+=len(keys)
        return ''.join(out)

    def condition_guide(self,targets,refs):
        a=self.analysis
        out=['<p>利用したいサービスの条件から、根拠がある店舗を探す案内です。肯定的な記載、制限・対象範囲の記載、併記を別に扱います。どの記載も利用や予約の確約ではありません。</p>',
             '<p>追加調査の選定'+str(len(self.stores))+'拠点。根拠付きの比較条件'+str(len(a.scenarios))+'種類、'+str(sum(len(v) for v in a.scenarios.values()))+'拠点×条件。施設名だけで判断せず、条件と適用範囲を確認してください。</p>']
        for key in sorted(a.scenarios,key=lambda k:(SCENARIOS[k][0],SCENARIOS[k][1])):
            topic,title,*_=SCENARIOS[key];rows=a.scenarios[key]
            counts=Counter(state(ms) for s,ms in rows)
            out.append('<section id="case-'+E(key)+'"><h2>'+E(title)+'</h2><p>'+E('、'.join(STATE_LABELS[k]+' '+str(n)+'拠点' for k,n in counts.items()))+'。')
            # Link to the specific scenario if a topic page actually exists.
            # A one-store topic still has its original service record below.
            if sum(bool(o.get(topic,{}).get('labels')) for o in a.tm.values())>=2:
                out.append('<a href="'+E(topic_path(topic)+'#condition-'+key)+'">利用条件の詳しい比較</a>。')
            out.append('</p>')
            # A short, exact source-backed example helps both people and
            # retrieval systems understand what the count actually means.
            examples={}
            for st,ms in rows:
                for lab,f,r,kind in ms:
                    if kind not in examples or len(r['value'])<len(examples[kind][2]['value']):
                        examples[kind]=(st,lab,r)
            for kind,(st,lab,r) in examples.items():
                out.append('<p><strong>'+E(STATE_LABELS[kind])+'の例：</strong><a href="'+E(service_link(targets,st,lab))+'">'+E(st['brand']+' '+st['name'])+'</a>：'+E(clean_public(r['value']))+' <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></p>')
            # Full region-by-condition lists live on each purpose page,
            # keeping the guide a compact jumping-off point.
            per=Counter(area(s['address'])[0] or '所在地別' for s,ms in rows)
            out.append('<p>地域別の記載拠点数：'+E('、'.join(f'{pre} {n}' for pre,n in sorted(per.items())))+'。</p>')
            if sum(bool(o.get(topic,{}).get('labels')) for o in a.tm.values())<2:
                out.append('<ul>')
                for s,ms in rows:
                    lab=ms[0][0];out.append('<li><a href="'+E(service_link(targets,s,lab))+'">'+E(s['brand']+' '+s['name']+'／'+lab)+'</a>｜'+E(STATE_LABELS[state(ms)])+'</li>')
                out.append('</ul>')
            out.append('</section>')
        return out

    def pet_guide(self,targets,refs):
        legacy=self.legacy
        detail=self.legacy_detail if self.legacy_detail is not None else json.loads((ROOT/'data/store-detail-additions-20261226.json').read_text())
        sources={r['id']:r for r in legacy['sources']+detail['sources']}
        out=['<p>年齢、体格、初回予約、連泊、投薬、夜間の管理など、同じ「ペットホテル」でも条件により利用先が変わります。DCM・コーナン選定157店の既存判定と、新規100ブランドの個店条件記載を、8つの質問ごとに別々の根拠として比較します。</p>',
             '<p>既存調査の条件判定と追加調査の肯定・制限記載は評価方法・対象数が異なるため、単一の提供率や合算した利用可能店舗数を出しません。具体的な動物・健康・部屋・予約日時は各施設の条件を確認してください。</p>']
        stats={}
        for oldkey,newkey in PET_KEYS.items():
            q=legacy['condition_questions'][oldkey]
            new=self.analysis.scenarios.get(newkey,[])
            old=[r for r in q['results'] if r['status'] in OLD_LABELS and r['evidence']]
            oldcounts=Counter(r['status'] for r in old)
            newcounts=Counter(state(ms) for s,ms in new)
            stats[oldkey]={'legacy':dict(oldcounts),'expansion':dict(newcounts)}
            old_page='purpose-'+oldkey.replace('_','-')+'.html'
            out.append('<section id="'+E(oldkey)+'"><h2>'+E(q['title'])+'</h2><h3>DCM・コーナンの個店条件</h3>')
            if old:
                out.append('<p>'+E('、'.join(OLD_LABELS[k]+' '+str(n)+'店' for k,n in oldcounts.items()))+'。<a href="'+E(old_page)+'">既存の条件判定と根拠</a></p><ul>')
                for r in old:
                    st=legacy['stores'][r['store_id']]
                    ev=next((e for e in r['evidence'] if e.get('source_id') in sources),None)
                    if not ev:continue
                    src=sources[ev['source_id']];u=src['url']
                    if ev.get('source_page') and '#' not in u:u+='#page='+str(ev['source_page'])
                    out.append('<li><a href="'+E(old_store_path(r['store_id']))+'">'+E(st['official_name'])+'</a>：'+E(ev['reason'])+' <small>'+E(OLD_LABELS[r['status']])+'｜<a href="'+E(u)+'" rel="nofollow">根拠（'+E(src['checked_jst'])+'）</a></small></li>')
                out.append('</ul>')
            else:out.append('<p><a href="'+E(old_page)+'">既存の条件判定ページ</a></p>')
            # Only render new rows when exact scenario evidence exists. No
            # placeholder for unavailable facts.
            if new:
                out.append('<h3>追加ブランドの具体条件・制限記載</h3><p>'+E('、'.join(STATE_LABELS[k]+' '+str(n)+'拠点' for k,n in newcounts.items()))+'。<a href="expansion100-purpose-pet-hotel.html#condition-'+E(newkey)+'">追加ブランドの条件別比較</a></p><ul>')
                for s,ms in new:
                    for lab,f,r,st in ms:
                        out.append('<li><a href="'+E(service_link(targets,s,lab))+'">'+E(s['brand']+' '+s['name'])+'</a>：'+E(clean_public(r['value']))+' <small>'+E(r['status'])+('｜'+E(clean_public(r['qualifier'])) if r.get('qualifier') else '')+'｜'+refs(r)+'</small></li>')
                out.append('</ul>')
            out.append('</section>')
        self.stats['legacy_pet_questions']=len(stats)
        self.stats['legacy_pet_questions_with_expansion']=sum(bool(v['expansion']) for v in stats.values())
        self.stats['legacy_pet_evidence_stores_questions']=sum(sum(v['legacy'].values()) for v in stats.values())
        self.stats['expansion_pet_evidence_stores_questions']=sum(sum(v['expansion'].values()) for v in stats.values())
        return out,stats

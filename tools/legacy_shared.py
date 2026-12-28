"""Pool exact repeated legacy service evidence without broadening scope.

Individual conditions remain on the individual page. Identical limited/common
statements are displayed once with the precise applicable selected-store set.
The raw per-store citation records and all field/claim anchors remain available.
"""
from collections import defaultdict,Counter
import hashlib,json
from tools.build_purpose_analysis import E,DETAIL_SCOPES

def shared_key(row,field,fact,items):
    if not items or any(v['scope'] in DETAIL_SCOPES for v in items):return None
    annotations=tuple(sorted((v['scope'],v.get('rule_id') or '',v.get('source_url') or '',
                              str(v.get('source_page') or ''),v.get('checked_jst') or '',
                              str(v.get('source_line') or ''),v.get('source_id') or '')
                             for v in items))
    return row['chain'],row['service_id'],field,fact,annotations

def stable_id(key):
    return hashlib.sha256(json.dumps(key,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:18]

class LegacyShared:
    def __init__(self,rows,stores,sdata,field_labels):
        self.stores=stores;self.sdata=sdata;self.labels=field_labels
        groups=defaultdict(set);evidence={}
        for row in rows:
            for f,vs in row['fields'].items():
                by=defaultdict(list)
                for v in vs:by[v['value']].append(v)
                for fact,items in by.items():
                    k=shared_key(row,f,fact,items)
                    if k is not None:
                        groups[k].add(row['store_id']);evidence.setdefault(k,(row,items))
        targetsets=defaultdict(list)
        for k,ids in groups.items():
            if len(ids)>=3:targetsets[(k[0],tuple(sorted(ids)))].append(k)
        self.lookup={};self.page_parts=defaultdict(list);self.evidence=evidence
        self.stats=Counter(groups=sum(len(v) for v in targetsets.values()),target_sets=len(targetsets),
                           repeated_observations_omitted=sum((len(ids)-1)*len(ks) for (ch,ids),ks in targetsets.items()))
        chunks=Counter();estimated=Counter()
        for (chain,ids),keys in sorted(targetsets.items(),key=lambda x:(x[0][0],-len(x[0][1]),x[0][1])):
            # Bind each fact to a target list. Split exceptionally large sets
            # rather than producing a megabyte-scale common-evidence page.
            for start in range(0,len(keys),35):
                batch=sorted(keys[start:start+35],key=lambda k:(k[1],k[2],k[3]))
                est=sum(len(k[3].encode())+400 for k in batch)+len(ids)*150
                if not chunks[chain] or estimated[chain]+est>145000:
                    chunks[chain]+=1;estimated[chain]=0
                path=f'legacy-common-{chain}-{chunks[chain]:02d}.html'
                ident='common-'+stable_id((chain,ids,batch))
                self.page_parts[path].append((chain,ids,ident,batch));estimated[chain]+=est
                for k in batch:
                    for sid in ids:self.lookup[(sid,k)]=(path,ident)
        # Store-local evidence may have the same complete wording, but different
        # individual sources. Pool the prose only: retain each store's own
        # complete source metadata and scope, never substitute another source.
        local=defaultdict(dict)
        for row in rows:
            for f,vs in row['fields'].items():
                by=defaultdict(list)
                for v in vs:by[v['value']].append(v)
                for fact,items in by.items():
                    if len(fact)<35 or not items or not all(v['scope'] in DETAIL_SCOPES and v.get('source_url') for v in items):continue
                    k=(row['chain'],row['service_id'],f,fact,tuple(sorted(set(v['scope'] for v in items))))
                    local[k][row['store_id']]=(row,items)
        self.local_lookup={};self.local_parts=defaultdict(list)
        lc=Counter();size=Counter()
        for k,records in sorted(local.items(),key=lambda x:(x[0][0],x[0][1],x[0][2],x[0][3])):
            if len(records)<3:continue
            ch,svc,f,fact,_=k
            # Record each local URL, date and qualifiers under that store.
            est=len(fact.encode())+sum(300+len(str(x[1]).encode()) for x in records.values())
            if not lc[ch] or size[ch]+est>150000:lc[ch]+=1;size[ch]=0
            path=f'legacy-common-{ch}-local-{lc[ch]:02d}.html'
            ident='local-'+stable_id(k)
            self.local_parts[path].append((k,records,ident));size[ch]+=est
            for sid in records:self.local_lookup[(sid,k)]=(path,ident+'-'+stable_id(sid))
            self.stats['local_repeated_observations']+=len(records)-1
            self.stats['local_statement_groups']+=1
        self.stats['pages']=len(self.page_parts)+len(self.local_parts)

    def target(self,row,f,fact,items):
        k=shared_key(row,f,fact,items)
        return self.lookup.get((row['store_id'],k))

    def local_target(self,row,f,fact,items):
        if not items or not all(v['scope'] in DETAIL_SCOPES and v.get('source_url') for v in items):return None
        k=(row['chain'],row['service_id'],f,fact,tuple(sorted(set(v['scope'] for v in items))))
        return self.local_lookup.get((row['store_id'],k))

    def render(self,annotations,storefile):
        for path,parts in self.page_parts.items():
            chain=parts[0][0]
            label='DCM' if chain=='dcm' else 'コーナン'
            content=['<p><a href="facility-search.html">店舗・利用目的比較</a>。選定店舗の公開資料を整理した共通・限定情報です。対象一覧に含まれない店舗への適用や、記載店舗の個別利用成立は保証しません。</p>']
            for ch,ids,ident,keys in parts:
                content.append('<section id="'+E(ident)+'"><h2>同一根拠が記録された選定'+str(len(ids))+'店</h2><details><summary>対象店舗一覧</summary><ul>')
                content.extend('<li><a href="'+E(storefile(sid))+'">'+E(self.stores[sid]['official_name'])+'</a>（'+E(self.stores[sid]['prefecture'])+'）</li>' for sid in ids)
                content.append('</ul></details><dl>')
                for k in keys:
                    _,svc,f,fact,_=k;row,items=self.evidence[k]
                    sl=self.sdata[ids[0]]['listings'].get(svc,{}).get('label',svc)
                    content.append('<dt>'+E(sl)+'・'+E(self.labels[f])+'</dt><dd>'+E(fact)+' '+' / '.join(dict.fromkeys(annotations(row,items)))+'</dd>')
                content.append('</dl></section>')
            yield path,label+' 選定店舗の共通利用条件・根拠 '+path.split('-')[-1].split('.')[0],content

        for path,parts in self.local_parts.items():
            ch=parts[0][0][0];label='DCM' if ch=='dcm' else 'コーナン'
            content=['<p>同じ条件文が複数の個店資料に記録された場合の照合表です。条件文の重複をまとめ、各店舗に対応する根拠は個別に表示します。記載のない店に適用しません。</p>']
            for k,records,ident in parts:
                _,svc,f,fact,_=k;first=next(iter(records))
                sl=self.sdata[first]['listings'].get(svc,{}).get('label',svc)
                content.append('<section id="'+E(ident)+'"><h2>'+E(sl)+'・'+E(self.labels[f])+'</h2><p>'+E(fact)+'</p><ul>')
                for sid,(row,items) in sorted(records.items()):
                    content.append('<li id="'+E(ident+'-'+stable_id(sid))+'"><a href="'+E(storefile(sid))+'">'+E(self.stores[sid]['official_name'])+'</a>：'+' / '.join(dict.fromkeys(annotations(row,items)))+'</li>')
                content.append('</ul></section>')
            yield path,label+' 個店別出典の照合 '+path.split('-')[-1].split('.')[0],content

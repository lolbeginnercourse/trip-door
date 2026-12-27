"""Lossless compact search transport; full public records remain available.

Store repeated service evidence as dictionary entries. The renderer restores
the original structure, including unknown states, from integers. No source
statement is altered or omitted.
"""
import json

def compact_config(cfg):
    pool=[];lookup={}
    def intern(v):
        k=json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True)
        if k not in lookup:
            lookup[k]=len(pool);pool.append(v)
        return lookup[k]
    def option(o):
        return [intern(o['label']),intern(o['path']),intern({k:v for k,v in o['conditions'].items() if v!='unknown'}),intern({k:intern(v) for k,v in o['conditionEvidence'].items()}),intern(o['limits']),intern(o['hint']),intern(o['source'])]
    keys=sorted({k for r in cfg['records'] for t in r['topics'].values() for k in t['conditions']})
    records=[]
    for r in cfg['records']:
        fields=[intern(r.get(k,'')) for k in ('name','brand','address','prefecture','city','municipality','path','services','menu','reason')]
        topics=[]
        for name,t in r['topics'].items():
            topics.append([intern(name),int(t['direct']),intern(t['labels']),intern(t['path']),intern(t['hint']),intern(t['source']),intern({k:v for k,v in t['conditions'].items() if v!='unknown'}),intern({k:intern(v) for k,v in t['conditionEvidence'].items()}),[option(o) for o in t['options']],int(t['menuLead'])])
        records.append(fields+[topics])
    return {**{k:v for k,v in cfg.items() if k!='records'},'schema':'expansion100-compact-1','originalSchema':cfg['schema'],'pool':pool,'conditionKeys':keys,'records':records}

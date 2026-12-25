"""Separate date-specific notices and price-label comparisons from availability judgments."""
import re
from collections import defaultdict
from datetime import date,timedelta
def hours_review(detail):
    by={}
    for c in detail['contexts']:
        h=c['opening_hours'][0];v=h['value'];split=v.split(' / ■ 年末年始',1)
        exceptions=[]
        if len(split)>1:
            for part in split[1].split(' / '):
                m=re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日（[^）]+）：(.+)',part)
                if not m:continue
                y,mo,d,statement=m.groups();dt=date(int(y),int(mo),int(d)).isoformat()
                # Retain named department exceptions separately, without broadening to all services.
                department='セキュリティーセンター休業' if 'セキュリティーセンター休業' in statement else None
                exceptions.append({'date':dt,'store_statement':statement,'department_note':department})
        rolling=c['store_id'].startswith('kohnan:')
        by[c['store_id']]={'source_id':c['source_id'],'observed_on':'2026-12-26','kind':'rolling_week_snapshot' if rolling else 'ordinary_hours_as_posted','posted_hours':split[0],'scope':h.get('scope','店舗・部門の掲載時間であり、個別受付ではない。'),'valid_until':None,'dated_exceptions':exceptions,'not_recurring':rolling,'holiday':c.get('holiday')}
    return by
def price_groups(detail,stores):
    """Group identical published labels/units/tax/conditions within a prefecture.
    Labels are not identical specifications; never present as cheapest or total.
    """
    groups=defaultdict(dict)
    for r in detail['records']:
        if r['status']!='verified_provider_public_page':continue
        for x in r['price_examples']:
            if x['service_id']!=r['service_id'] or x['lower_bound'] or x['tax']!='税込':continue
            i=r['store_id'];key=(stores[i]['prefecture_code'],x['service_id'],x['label'],x['unit'],x['tax'],x['condition'])
            groups[key].setdefault(i,[]).append(x)
    result=[]
    for k,items in sorted(groups.items()):
        # Conflicting same-store values cannot enter a price-range group.
        valid={i:xs[0] for i,xs in items.items() if len({x['yen'] for x in xs})==1}
        if len(valid)<2 or len({x['yen'] for x in valid.values()})<2:continue
        pref,service,label,unit,tax,condition=k
        result.append({'prefecture_code':pref,'service':service,'label':label,'unit':unit,'tax':tax,'condition':condition,'entries':[dict(store_id=i,**x) for i,x in sorted(valid.items())],'published_label_difference_yen':max(x['yen'] for x in valid.values())-min(x['yen'] for x in valid.values()),'scope':'同一の公開料金区分名・単位・税込表記の差。体重上限、部屋、付帯費用、適用日、受付条件は同一とは限らない。最安・支払総額・実利用の比較ではない。'})
    return result

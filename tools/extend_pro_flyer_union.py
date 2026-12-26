"""Dated PRO advertisement restrictions and separately verified partner-union terms."""
import json, hashlib, sys, unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
PREFIX='pro51:'; STATUS='pro_flyer_union_20261226'; LIMIT='purpose_limited_chain_policy'
def main(base):
    d=json.loads(FILE.read_text())
    old={tuple(x) for x in d.get('pro_flyer_union_review',{}).get('new_keys',[])}
    d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
    d['sources']=[s for s in d['sources'] if not s['id'].startswith(PREFIX)]
    p=read_purpose(ROOT); m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
    new=set(); known=set()
    def txt(k): return (base/(k+'.txt')).read_text()
    def src(k,extension='html',retrieval='direct_official_public_page_reviewed'):
        md=json.loads((base/(k+'.json')).read_text())
        assert md['status']==200 and hashlib.sha256((base/(k+'.'+extension)).read_bytes()).hexdigest()==md['sha256']
        sid=PREFIX+k
        d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval))
        return sid
    def add(i,svc,field,value,source,page=None):
        r=m[i,svc]; key=(i,svc,field)
        (new if field in r['unknown_fields'] or key in old else known).add(key)
        d['records'].append(dict(store_id=i,service_id=svc,source_id=source,fields=[dict(field=field,value=value,scope=LIMIT,source_id=source,source_page=page)],price_examples=[],status=STATUS))
    event=src('pro_6401'); assert all(s in txt('pro_6401') for s in ('下記３店舗は対象外','寝屋川南インター店','南千里店','岸和田競輪場前店','PRO豊見城豊崎店、PROうるま店'))
    # PDF page 1 manually visually inspected: campaign date range and bottom printed restrictions.
    flyer=src('pro_flyer','pdf','direct_official_pdf_visual_review_page_1')
    assert json.loads((base/'pro_flyer.json').read_text())['sha256']=='492666cb93b96c0bf3cddd2d365e02c0eead5e9a1b0cfd19f19d621e9e8065e8'
    union=src('pro_union'); norm=lambda x:unicodedata.normalize('NFKC',x).replace(' ','').replace('-','ー')
    ut=norm(txt('pro_union'))
    assert all(t in ut for t in ('優待3%割引','木材カット','重複利用','ご精算後の割引'))
    matches=p['dual_format_workshop_routes']['matched_pro']; delivery={}; wood={}
    for i,v in matches.items():
        n=i.split(':')[1]
        assert not any(z in v['pro_name'] for z in ('寝屋川南インター','南千里','岸和田競輪場前','豊見城豊崎','うるま'))
        for k in ('pro_'+n,'hostk_'+n):
            assert '商品配送サービス' in (Path('/tmp/gap44')/(k+'.txt')).read_text()
        add(i,'product_delivery','prohibited','同一所在地・代表電話のPRO売場限定。2026年11月10日〜2027年1月6日の当該広告掲載商品について電話注文・配達は対象外（PDF1ページ下部）。通常のホームセンター購入品配送や他の広告・商品の配送、店舗受取の可否には転用しない。当該商品の在庫・価格も個店確認。',flyer,1)
        delivery[i]=dict(v)
        if norm(v['pro_name']) in ut:
            for k in ('pro_'+n,'hostk_'+n):
                assert '木材カット' in (Path('/tmp/gap44')/(k+'.txt')).read_text()
            wood[i]=dict(v)
    assert len(delivery)==12
    r=m['kohnan:644','wood_cut']
    assert r['capability_evidence']=='direct_listing'
    # Direct PRO branch; no fixed product-delivery row.
    s=next(x for x in p['stores'] if x['store_id']=='kohnan:644') if isinstance(p['stores'],list) else p['stores']['kohnan:644']
    if norm(s['official_name']) in ut:
        wood['kohnan:644']=dict(pro_name=s['official_name'])
    for i,v in wood.items():
        add(i,'wood_cut','fee_scope','PRO公式の提携建設・土建労働組合優待では組合証等をレジで提示する場合の対象商品3%割引を案内する一方、木材カット等のサービス料金は対象外。提携店舗一覧と当該PRO売場を照合。割引併用・精算後の適用不可。通常加工単価や他のHC売場・他の会員割引とは別。',union)
    d['pro_flyer_union_review']=dict(new_keys=sorted(new),known_field_updates=len(known-new),delivery=delivery,wood=wood,source_ids=[event,flyer],union_source_id=union,
        delivery_note='公式PRO広告（2026年11月10日〜2027年1月6日）掲載商品の電話注文・配達は対象外。同一住所・代表電話のHC/PRO両方で商品配送掲載を照合した12店のPRO売場に限定。通常の購入品配送と広告商品は別であり、在庫や通常配送の可否は個店に確認。期間終了後に一般配送禁止と読み替えない。',
        union_note='提携建設・土建労働組合の組合員は指定証明書等を会計時に提示し、対象商品は3%優待。木材カット等のサービス料金、一部商品は対象外。他割引と重複不可、精算後は適用不可。対象商品10,000円なら割引300円、9,700円の計算例（加工料金・配送費は別、実際の割引対象商品・端数処理は店頭確認）。公式提携店舗一覧で照合したPRO売場のみ。')
    FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    print('new',len(new),'known',len(known-new),'wood',sorted(wood))
if __name__=='__main__':main(Path(sys.argv[1]))

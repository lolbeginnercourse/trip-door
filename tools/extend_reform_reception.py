"""Add scoped DCM central reception and item-level installation conditions."""
import hashlib,json,sys
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='reform_reception_20261226'
COMMON='chain_policy_for_listed_service'
HOST='direct_store_listing_condition'

def main(src,host):
    d=json.loads(FILE.read_text())
    d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
    d['sources']=[s for s in d['sources'] if not s['id'].startswith('reformreception:')]
    sources={s['id']:s for s in d['sources']}
    stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
    def source(k):
        m=json.loads((src/(k+'.json')).read_text())
        assert m['status']==200 and hashlib.sha256((src/(k+'.html')).read_bytes()).hexdigest()==m['sha256']
        sid='reformreception:'+k
        s=dict(id=sid,url=m['url'],title=m['title'].strip(),checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_public_page_reviewed')
        sources[sid]=s;d['sources'].append(s);return sid
    def add(i,svc,sid,fields,scope=COMMON,line=None):
        assert svc in stores[i]['listings'] and sid in sources
        d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=line,source_page=None) for k,v in fields.items()],price_examples=[],status=STATUS))
    def content(k):return (src/(k+'.txt')).read_text()
    rf=source('reform');ns=source('new_service');sc=source('screen')
    for k in ('reform','new_service','screen'):
        assert '0120-178-053' in content(k) and '受付時間9：00～18：00' in content(k) and '※1月1日・2日を除く' in content(k)
    assert '工事契約にはご来店が必要' in content('new_service') and '発行された受付番号' in content('new_service')
    for token in ('小：丈６００㎜未満×幅１３５０㎜未満','2,000円','5,000円','3,000円','戸当たりゴムや隙間モヘア交換、網戸枠の修理等はお受けできません'):
        assert token in content('screen')
    reception='DCM公式の共通電話相談窓口0120-178-053は9:00〜18:00（1月1日・2日を除く）。個店窓口や作業員の稼働・最終受付時間は未確認。'
    living=[];remodel=[];security=[]
    for i,s in stores.items():
        if not i.startswith('dcm:'):continue
        if 'living_support' in s['listings']:
            add(i,'living_support',ns,{'service_hours':reception,'bring_items':'対象7工種の事前チェックシートを送信した場合は発行受付番号を店頭で提示。番号は事前手続きを選んだ場合に限り、すべての相談の必須物とは断定しない。','procedure':'温水洗浄便座・水栓・シャワーヘッド等・洗濯機用吐水口・ガステーブル・換気扇・テレビドアホンの7工種は事前チェックシート送信後、受付番号を店頭提示する方式。工事契約には来店が必要。対応地域・個別日程は確認。'})
            add(i,'living_support',sc,{'fee':'網戸張替えの詳細表は幅1,350mm未満の場合、丈別に税込2,000円・3,000円・4,000円・5,000円。メニュー一覧の3,000円〜表示とは異なるため、見積で確認。出張料3,000円、脱着1か所1,000円は別。','fee_scope':'網戸張替えの工賃と網・部材代は別。出張玄関受渡しは枚数によらず3,000円、脱着が必要なら1か所1,000円（税込）。現場により追加費用あり。','quantities':'網戸張替えの工賃区分は幅1,350mm未満・丈600mm未満、600〜1,200mm未満、1,200〜1,850mm未満、1,850mm以上。幅1,350mm以上の扱いは詳細表に明示されず、個店見積。','prohibited':'網戸の戸当たりゴム・隙間モヘア交換や枠修理は受付不可。プラスチック網押さえはメーカーにより張替不可の場合がある。'})
            living.append(i)
        if 'remodeling' in s['listings']:
            add(i,'remodeling',rf,{'service_hours':reception});remodel.append(i)
    for i,hrs in [('dcm:02_4507','9:00～20:00'),('dcm:02_4563','10:00～21:00')]:
        p=host/(i.replace(':','-')+'.html');sid='direct:'+i
        assert hashlib.sha256(p.read_bytes()).hexdigest()==sources[sid]['sha256']
        root=html.parse(str(p));e=root.xpath('//h3[normalize-space(.)="セキュリティセンター"]')[0]
        assert hrs in e.getparent().text_content()
        add(i,'key_making',sid,{'service_hours':'個店公式セキュリティセンターの通常掲載時間'+hrs+'。合鍵の最終受付・年末年始など臨時営業は個別確認。'},HOST,e.sourceline);security.append(i)
    assert len(living)==42 and len(remodel)==34
    d['reform_reception_review']={'living_support':living,'remodeling':remodel,'security_hours':security,'screen_price_conflict':'menu 3000円〜 vs detailed size-based 2000円〜; keep both scoped and require quote'}
    FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

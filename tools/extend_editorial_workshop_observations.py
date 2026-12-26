"""Independent, date-limited workshop visits. Do not treat visits as current reservations."""
import hashlib,json,sys,unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
P='ewo54:'; STATUS='editorial_workshop_observations_20261226'
EXT='third_party_store_reference_not_official'
def main(base):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('editorial_workshop_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
 d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 stores={r['store_id']:r for r in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 new=set();known=set()
 def src(k,*terms,kind):
  t=unicodedata.normalize('NFKC',(base/(k+'.txt')).read_text())
  assert all(unicodedata.normalize('NFKC',a) in t for a in terms),(k,terms)
  md=json.loads((base/(k+'.json')).read_text());assert md['status']==200 and hashlib.sha256((base/(k+'.html')).read_bytes()).hexdigest()==md['sha256']
  sid=P+k;d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=kind));return sid
 def add(i,s,source,fields):
  r=matrix[i,s];assert s in stores[i]['listings']
  for f in fields:
   k=(i,s,f);(new if f in r['unknown_fields'] or k in old else known).add(k)
  d['records'].append(dict(store_id=i,service_id=s,source_id=source,fields=[dict(field=f,value=v,scope=EXT,source_id=source) for f,v in fields.items()],price_examples=[],status=STATUS))
 e=src('bepal','2026.02.28','コーナン 京葉船橋インター店','海神町三丁目124番地3','時間制限は特にない','所要時間約60分','DCM唐木田店','当日購入した商品に限り、２時間無料','卓上ボール盤',kind='direct_publisher_dated_firsthand_store_feature_reviewed')
 h=src('harbor_blog','2022年2月24日','今回お邪魔したのはコーナンハーバーランド店','受付が無事に終わったのでDIY','購入した杉板は事前に木材カットサービスで切ってもらっています','買ったその場ですぐにDIY',kind='direct_personal_blog_dated_firsthand_store_visit_reviewed')
 add('kohnan:803','self_workshop',e,{'same_day':'小学館BE-PAL 2026/2/28公開の京葉船橋インター店実地取材は、店頭購入に続いて工房で踏み台を製作し約60分で完成した例。現在の当日利用枠、待ち時間、予約要否は未確認。','quantities':'同2026年2月号の取材では工作スペースに特段の時間制限なしと紹介。実例は約60分。現在の時間上限・人数・機材数は店舗確認。','equipment':'同取材の実作業・写真で差し金、メジャー、ノコギリ、ドリルドライバー、ハンマー、サンダー等を確認。現在の設置・貸出可能機種、刃や消耗品は個店確認。','bring_items':'同取材ではサンドペーパーやドリルビット等の消耗品を利用者が用意と説明。現在の貸出工具と必要部材は店舗確認。','combination':'同店取材は有料木材カットと店内セルフ工作、追加部材購入を組み合わせた踏み台製作例。現在の加工寸法、同時利用枠、費用は未確認。'})
 add('kohnan:89','self_workshop',h,{'same_day':'2022/2/24公開の同店個人利用記録では、購入材のカット、店頭工房受付後その場でテーブルを組み立てた利用例。2026年現在の当日受付・予約条件・作業枠は未確認。','procedure':'2022/2/24のハーバーランド店利用記録にはカウンターで受付用紙・身分証提示と工具等申込の例。現在の必要書類と受付手順を個店で確認。','equipment':'同2022年の利用記録には2階奥に作業机3台、電動工具・エプロンの貸出、清掃用の掃除機の例。現在の配置・数量・機材は未確認。'})
 add('dcm:13_0304','self_workshop',e,{'equipment':'小学館BE-PAL 2026年2月号の唐木田店実地取材ではインパクト・ドリル・ジグソー・丸のこ・卓上ボール盤・卓上糸ノコ盤・手工具を掲載。現行機種・稼働状況・利用資格、料金は2026年11月改定の公式規定と個店を確認。','procedure':'同取材は当日購入品のみ、店頭申し込み、2時間無料枠と紹介。現行公式通常工作室の11月改定規定を優先。事前予約可否・空きは確認できず。','bring_items':'同店取材は電動工具、卓上機械等の先端工具を利用者準備と説明。現在の必要部材と店舗対応は要確認。'})
 d['editorial_workshop_review']=dict(new_keys=sorted(new),known_field_updates=len(known-new),source_ids=[e,h],notes='二次資料の現地取材・体験記に限定。店頭営業時間を工房営業時間に転用せず、他店・他チェーンの予約不要条件も適用しない。')
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(new),'known',len(known-new))
if __name__=='__main__':main(Path(sys.argv[1]))

"""Explicit rates and conditions read from SHA-pinned branch-linked raster documents."""
import csv,hashlib,json,sys
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='image_verified_tariffs_20261227'
PDF='store_specific_provider_pdf_service_reviewed'
LIMIT='provider_policy_for_verified_store'
EXACT='store_specific_provider_reviewed'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(base,raw,hosts,baseline):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('image_verified_tariff_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
 d['sources']=[s for s in d['sources'] if not s['id'].startswith('ivt61:')]
 src={s['id']:s for s in d['sources']}
 m={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 assert sha(baseline)=='234cd927504649b54cf6df91355abcb81d424289c4ecd939db1d6325d0e1d951'
 with baseline.open(encoding='utf-8-sig') as f:priority={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
 new=set();precise=set();verified={};seen={(r['store_id'],r['service_id'],p['label'],p['unit'],p['yen']) for r in d['records'] for p in r['price_examples']}
 def add(i,svc,sid,fields,scope,page=None,prices=(),upgrade=()):
  r=m[i,svc];fs=[];pp=[]
  for k,v in fields.items():
   key=(i,svc,k);missing=k in r['unknown_fields'] or key in old
   if missing or k in upgrade:
    fs.append(dict(field=k,value=v,scope=scope,source_id=sid,source_page=page))
    (new if missing else precise).add(key)
  for label,unit,yen,condition in prices:
   key=(i,svc,label,unit,yen)
   if key not in seen:
    pp.append(dict(service_id=svc,label=label,unit=unit,yen=yen,lower_bound=False,tax='税込',page=page,condition=condition,source_id=sid));seen.add(key)
  if fs or pp:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=pp,status=STATUS))
 # Human visual review transcriptions are pinned to the exact PDF and
 # original booking captures; the PDFs contain raster images, not text.
 for n,name,phone,page in [(378,'上天神中央通店','087-814-6655',2),(41,'今宿店','079-294-1126',1)]:
  i='kohnan:'+str(n);sid=f'booking:{i}:hotel:pdf0';meta=json.loads((raw/f'kohnan-{n}-hotel.json').read_text());h=raw/f'kohnan-{n}-hotel.html';pdf=raw/f'kohnan-{n}-hotel-0.pdf'
  assert meta['http_status']==200 and sha(h)==meta['sha256'] and meta['pdfs'][0]['sha256']==sha(pdf)==src[sid]['sha256'] and meta['pdfs'][0]['source_url']==src[sid]['url'] and Path(src[sid]['url']).name in h.read_text()
  hm=json.loads((hosts/f'host{n}.json').read_text());assert hm['status']==200 and sha(hosts/f'host{n}.html')==hm['sha256'] and name in (hosts/f'host{n}.txt').read_text() and phone in (hosts/f'host{n}.txt').read_text()
  hid=f'ivt61:host{n}';d['sources'].append(dict(id=hid,url=hm['url'],title=hm['title'],checked_jst=hm['checked_jst'],sha256=hm['sha256'],retrieval='direct_official_public_page_reviewed'))
  verified[i]=dict(pdf_source_id=sid,identity_source_id=hid,pdf_sha256=sha(pdf),pdf_retrieved_jst=meta['retrieved_jst'],page=page,visual_name=name,visual_phone=phone,identity_checked_jst=hm['checked_jst'])
  add(i,'pet_hotel',hid,{'provider':f'個店公式ペット窓口電話{phone}と12月26日予約サイトリンク先の画像PDF p.{page}に印刷された店名「{name}」・電話が一致。PDF再取得は未成立。'},EXACT,upgrade=('provider',))
 i='kohnan:378';sid=f'booking:{i}:hotel:pdf0'
 rows=[('小型犬（DXルーム）',5500,880),('中型犬',5500,880),('小型犬',4400,550),('猫',5500,880)]
 add(i,'pet_hotel',sid,{'fee_scope':'個店画像の1泊税込：小型犬4,400円、DXルーム小型犬5,500円、中型犬・猫5,500円。1時間預かりの列は別料金。繁忙期・延長・空きは要確認。','equipment':'個店料金表に小型犬DXルームと通常小型犬の区別あり。具体的設備、広さ、部屋数、空き未確認。','prohibited':'ワクチン・狂犬病未接種は不可。仔犬仔猫は最終ワクチン終了後2週間以上経過が必要。大型犬の料金欄は無く、受付可否は未確認。','worker':'体調急変時は緊急連絡先に連絡し獣医治療、連絡がつかない場合は獣医の指示（費用は飼い主負担）。夜間常駐は未確認。','bring_items':'ワクチン接種証明書、狂犬病予防注射接種証明書、飼い主の身分証明書を持参。','eligible_user':'料金表掲載対象は小型犬（通常・DX）、中型犬、猫。大型犬の受付可否は未確認。'},PDF,2,[(l,'1泊',y,'個店画像の税込料金、追加費・実際の受付は要確認。') for l,y,_ in rows],upgrade=('eligible_user',))
 # 378 short-care rates are visible but the fixed population has no separate
 # temporary-care row. Do not fabricate a fixed row or merge the distinct rates.
 assert (i,'pet_temporary_care') not in m
 i='kohnan:41';sid=f'booking:{i}:hotel:pdf0'
 rows=[('小型犬',3850,7260,10120,3080,495,1760),('中型犬',4400,8580,12100,3960,715,1980)]
 add(i,'pet_hotel',sid,{'carry_in':'宿泊時は犬が普段食べているごはんを持参する案内。その他持込物・外部用品の可否は未確認。','bring_items':'普段の食事、混合ワクチン・狂犬病の証明書（預け入れ1週間前までに接種済）、初回は飼い主の身分証明書。','prohibited':'犬以外のホテル利用不可。噛み癖、高齢、持病などがある場合はホテル利用を断る場合。年齢の具体閾値・大型犬受入は未確認。','worker':'犬の安全上散歩は一切行わない。管理時間はホームセンター今宿店営業時間内に限り、営業時間外はスタッフ不在と明示。','combination':'ホテル利用時のトリミングは予約状況により断る場合あり。同時利用の成立・当日空きは未確認。','fee_scope':'税込累計の1泊2日／2泊3日／3泊4日：小型犬3,850／7,260／10,120円、中型犬4,400／8,580／12,100円。4泊目以降の1泊加算は小型犬3,080円、中型犬3,960円。日帰り列とは別。','eligible_user':'犬のみ。料金表は小型犬・中型犬を掲載。大型犬受付・体重区分は未確認。'},PDF,1,[(l,u,y,'個店画像の税込表示。4泊目以降は追加1泊単価、総額・空きは要確認。') for l,a,b,c,e,_,_ in rows for u,y in [('1泊2日',a),('2泊3日',b),('3泊4日',c),('4泊目以降の1泊',e)]],upgrade=('eligible_user',))
 add(i,'pet_temporary_care',sid,{'eligible_user':'個店の「お預かり」料金欄には小型犬と中型犬の掲載あり。他種・大型犬について短時間預かりの明示なし。','bring_items':'宿泊・お預かり料金を併記する個店画像は混合ワクチン・狂犬病の証明書（預かり1週間前までに接種済）、初回身分証明書を持参と案内。短時間での追加条件は確認要。','fee_scope':'税込小型犬1時間495円・4時間以上日帰り1,760円、中型犬1時間715円・4時間以上日帰り1,980円。最終引き取り時刻・延長料は要確認。','quantities':'日帰りの料金区分は4時間以上。上限時間・空きは未確認。'},PDF,1,[(l,u,y,'個店画像の税込表示。日帰りは4時間以上。最長時間・空きは要確認。') for l,_,_,_,_,a,b in rows for u,y in [('1時間',a),('日帰り（4時間以上）',b)]],upgrade=('fee_scope','quantities'))
 # The actual KDC membership graphic is a public resource linked by its official
 # hospital site. KDC is independently verified at DCM Namba (separate service).
 kdc='dcm:02_4563'
 image_url='https://kdc2000.co.jp/kdc_hospital/_assets/img/kdc_kaiin/kdc_main.webp'
 image_sha='b9fcefa2fc2763a2325e0a0b0cd4d8d0cdd9f01255d734e3656713fb683d6b9a'
 meta=json.loads((base/'kdc_member.json').read_text())
 assert meta['status']==200 and sha(base/'kdc_member.html')==meta['sha256'] and 'kdc_kaiin/kdc_main.webp' in (base/'kdc_member.html').read_text()
 assert sha(base/'kdc_main.webp')==image_sha
 sid='ivt61:kdc_member_image';mid='ivt61:kdc_member_page'
 d['sources'].extend([dict(id=sid,url=image_url,title='KDCペット会員トータルサポート公式特典画像',checked_jst='2026-12-27',sha256=image_sha,retrieval='direct_official_linked_image_reviewed'),dict(id=mid,url=meta['url'],title='KDC動物病院 ペット会員案内',checked_jst='2026-12-27',sha256=meta['sha256'],retrieval='direct_official_public_page_reviewed')])
 for k,s in [('kdc_salon','sdsk:kdc_salon_common'),('kdc_branch','sdsk:kdc_salon_branch')]:
  md=json.loads((base/(k+'.json')).read_text());assert md['status']==200 and sha(base/(k+'.html'))==md['sha256']==src[s]['sha256']
 assert '大阪府大阪市浪速区湊町1-2-3' in (base/'kdc_branch.txt').read_text() and '06-6633-7728' in (base/'kdc_branch.txt').read_text()
 for svc in ['pet_hotel','pet_grooming']:
  assert any('KDC' in f['value'] or '空港ドッグセンター' in f['value'] for f in m[kdc,svc]['fields']['provider'])
  add(kdc,svc,sid,{'purchase_condition':'KDC共通ペット会員案内は誰でも入会可能で、トータルサポート通常入会1,100円・年会費2,200円。当店生体購入時入会は入会0円・初回年会費1,100円。トータルビューティー会員は入会550円・年1,100円（ホテル・美容のみ）。全て税込。生体購入を通常サービス利用の必須条件とはしていない。なんば個店での現在取扱・適用は要確認。'},LIMIT)
 add(kdc,'pet_hotel',sid,{'fee_scope':'KDC公式共通会員特典はホテル5%引、一般早期予約（利用2週間前まで）5%引、3泊4日以上5%引・6泊7日以上10%引。会員割引と一般割引は併用可の表示。なんばの現行適用、一般割引相互の併用、割引計算順序・空きは要確認。'},LIMIT,upgrade=('fee_scope',))
 add(kdc,'pet_grooming',sid,{'fee_scope':'KDC共通会員美容5%引、一般の定期来店（1〜2週間、通常20%・前回シャンプーの場合15%）と美容当日の次回予約（1か月以内10%・2か月以内5%・3か月以内3%）を掲載。会員割引との併用可。なんばの現行適用と一般割引相互の併用、総額は要確認。'},LIMIT,upgrade=('fee_scope',))
 common=(base/'kdc_salon.txt').read_text()
 assert '飼い主様が６５歳以上対象です' in common and '身分証明書のご提示が必要です' in common
 add(kdc,'pet_grooming','sdsk:kdc_salon_common',{'bring_items':'KDC DOG SALON共通の65歳以上の飼い主対象割引は身分証明書提示が必要。通常美容の本人確認書類・他の持参物は未確認。'},LIMIT)
 assert '炭酸泉' in (base/'kdc_branch.txt').read_text()
 add(kdc,'pet_grooming','sdsk:kdc_salon_branch',{'equipment':'なんば店の個店サロン案内は炭酸泉を明示。機器型番・台数・対象コース・当日利用は未確認。'},EXACT)
 d['image_verified_tariff_review']=dict(new_keys=sorted(new),priority_new_keys=sorted(new&priority),precise_keys=sorted(precise),verified=verified,kdc_member_image_source=sid,kdc_parent_source=mid,excluded=['378の短時間預かりは固定行なし','41ホテルの犬以外不可を短時間に転用しない','会員入会当日利用可を予約当日成立に転用しない','KDC美容専用割引を独立マイクロバブルに転用しない','旧南津守78の別店PDFは不採用'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new),'priority',len(new&priority),'precise',len(precise))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

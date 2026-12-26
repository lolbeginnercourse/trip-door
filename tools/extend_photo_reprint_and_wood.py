"""Narrow evidence for compatible photo reprinting and dated workshop routes."""
import csv,hashlib,json,sys
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='photo_reprint_wood_20261227'; PREFIX='prw64:'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(base,baseline):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('photo_reprint_wood_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(PREFIX)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 assert sha(baseline)=='234cd927504649b54cf6df91355abcb81d424289c4ecd939db1d6325d0e1d951'
 with baseline.open(encoding='utf-8-sig') as f:priority={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
 new=set();verified={}
 def source(name,h,phrases,date=None):
  meta=json.loads((base/(name+'.json')).read_text());t=(base/(name+'.txt')).read_text()
  assert meta['status']==200 and sha(base/(name+'.html'))==meta['sha256']==h and all(x in t for x in phrases)
  sid=PREFIX+name
  s=dict(id=sid,url=meta['url'],title=meta['title'],sha256=h,checked_jst=meta['checked_jst'],retrieval='direct_official_public_page_reviewed')
  if date:s['publication_date']=date
  d['sources'].append(s);verified[sid]=dict(hash=h,scope='direct_html',publication_date=date);return sid
 def add(i,s,k,sid,v,scope):
  key=(i,s,k);assert key in priority and (k in m[i,s]['unknown_fields'] or key in old)
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None)],price_examples=[],status=STATUS));new.add(key)
 withsmart=source('dnp_with','91c7cda8f05c09cc458eea85cb239b8b56f02694f572cf46195b1e21f2a84926',['Withスマホ対応の証明写真機Ki-Re-iならどこでも再プリント可能です!','再プリントコード（8桁）','ダウンロード期限は7日間'])
 faq=source('dnp_withfaq','fedd599cb81baa0ac41d52ef74b445351c23d4707d7044e2bfe8cc907a8c9fd3',['証明写真機Ki-Re-iでWithスマホサービス（画像データ付）を利用して撮影された撮影データ','予約後24時間以内に対応装置で再プリントが可能です。'])
 for n in ['0281','0305','0308']:
  i='dcm:01_'+n;s='certificate_photo'
  assert any('Withスマホ' in f['value'] and f['scope']=='store_specific_official_directory' for f in m[i,s]['fields']['equipment'])
  add(i,s,'carry_in',withsmart,'当店の公式機種情報はKi-Re-i Withスマホ対応。対応機で以前撮影し専用アプリに保存した撮影データを、QRまたは8桁再プリントコードで再印刷できる。任意のJPEGやスマホカメラ画像の持込印刷を意味しない。再印刷の当店料金は未確認。','provider_policy_for_verified_store')
  # Corroborating source is separately recorded for the same field without counting twice.
  d['records'][-1]['fields'].append(dict(field='carry_in',value='専用アプリに取り込んだ撮影データの再プリント予約後24時間以内に対応機で再印刷可能。撮影データの保存とJPEG保存は別機能。',scope='provider_policy_for_verified_store',source_id=faq,source_page=None))
 ageo=source('ageo_wood','75062637ea84e1dd5e0dbc5fab5e7e58d2d15c313478d1cae055f4bd84e20b9a',['2018.01.15','DCMホーマック 上尾店','大字壱丁目字上原397','スタッフがカット＆加工を行ってくれるマイスター工房','マイスター工房でカットの加工を依頼すれば'],'2018-01-15')
 mina=source('minamino_diyer','96074c23015d3a4d1e755ff062be90b246d1592d5ee0e5357833d9c8ad90dfec',['2018/03/02','DCMホーマック 八王子みなみ野店','東京都八王子市みなみ野1-3-1','こちらでは購入した木材のカットを依頼可能です。'],'2018-03-02')
 for i in ('dcm:03_3206','dcm:03_3207'):
  assert any('マイスター工房' in f['value'] and f['scope']=='store_specific_official_directory' for f in m[i,'staff_wood_processing_workshop']['fields']['provider'])
 add('dcm:03_3207','wood_cut','provider',ageo,'2018年1月15日付DCM公式取材記事に旧ホーマック上尾店で店内マイスター工房スタッフが木材のカット・加工を担当する案内。現行公式店舗一覧にも同工房掲載。現在の作業時間・料金・担当者在店は未確認。','dated_store_official_reference')
 add('dcm:03_3207','wood_cut','procedure',ageo,'2018年1月15日付DCM公式記事では店内購入木材を隣接するマイスター工房にカット依頼する方法を紹介。現在の受付手順・寸法制限・料金・曲線加工の可否は店舗確認。','dated_store_official_reference')
 add('dcm:03_3206','wood_cut','provider',mina,'2018年3月2日付DCM DIY倶楽部公式記事は八王子みなみ野店（みなみ野1-3-1）の店内マイスター工房で購入木材のカットを依頼する案内。現行店舗一覧にも同工房があり、2018年公式フロア図にはスタッフ加工の記載。現在の担当者在店・加工範囲・料金は未確認。','dated_store_official_reference')
 d['photo_reprint_wood_review']=dict(new_keys=sorted(new),priority_new_keys=sorted(new&priority),verified=verified,excluded=['ME画像データダウンロードと再印刷対応は異なるため再印刷を推定しない','DCM求人は掲載終了のため採用しない','旧記事に記載の加工機能を現在の確約としない','木材加工から機器型番・設備数を推定しない','花専門店一覧未掲載店へ条件を転用しない','店舗を特定できない貸出車記事は採用しない'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

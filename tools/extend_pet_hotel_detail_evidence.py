"""Extra branch-linked hotel/pet grooming conditions from reviewed booking resources."""
import hashlib,json,re,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='pet_hotel_details_20261226'
RAW=Path('/tmp/pet-conditions')
SRC=Path('/tmp/gap18')
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
def main():
 d=json.loads(FILE.read_text());previous={(r['store_id'],r['service_id'],f['field']) for r in d['records'] if r.get('status')==STATUS for f in r['fields']};d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[r for r in d['sources'] if not r['id'].startswith('phd:')]
 sources={s['id']:s for s in d['sources']}
 p=read_purpose(ROOT);matrix={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 counts={}
 def verified(sid,path):
  assert hashlib.sha256(path.read_bytes()).hexdigest()==sources[sid]['sha256'],sid
 def add(i,svc,sid,values,scope,page=None):
  i='kohnan:'+str(i);r=matrix[(i,svc)]
  fields=[{'field':k,'value':v,'scope':scope,'source_id':sid,'source_line':None,'source_page':page} for k,v in values.items() if k in r['unknown_fields'] or (i,svc,k) in previous]
  if fields:
   d['records'].append({'store_id':i,'service_id':svc,'source_id':sid,'fields':fields,'price_examples':[],'status':STATUS})
   for f in fields: counts[f['field']]=counts.get(f['field'],0)+1
 def pdf(i,assertion,values,svc='pet_hotel',kind='hotel'):
  sid=f'booking:kohnan:{i}:{kind}:pdf0';base=f'kohnan-{i}-{kind}-0'
  verified(sid,RAW/(base+'.pdf'))
  pages=(SRC/'pdftext'/(base+'.txt')).read_text().split('\f')
  hits=[n+1 for n,t in enumerate(pages) if norm(assertion) in norm(t)]
  assert len(hits)==1,(i,assertion,hits)
  add(i,svc,sid,values,'store_specific_provider_pdf_service_reviewed',hits[0])
 for i in (121,124,127,147,151,153,158,168,169,180,183,201,204,205,207,215,219,222,227,229,230,235,239,248,253,258,264,265,279,282,286,289,309,310,313,321,338,341,344,347,348,355,356,36,361,38,383,41,75,78,802,803,805,85,89):
  sid=f'booking:kohnan:{i}:trimming';path=RAW/f'kohnan-{i}-trimming.html'
  verified(sid,path);t=norm(html.parse(str(path),parser=html.HTMLParser(encoding='utf-8')).getroot().text_content())
  if 'ネット予約サービスが開始されていないか' in t or '一時的に中断' in t:continue
  assert 'ご予約は一頭ずつお願いします' in t,i
  add(i,'pet_grooming',sid,{'quantities':'公式オンライン予約は1頭ごとに手続き。複数頭の同時施術可否・店頭受付の頭数上限は別途確認。'},'store_specific_provider_reviewed')
 for i,anchor,value in [
 (121,'食事は普段食べている物','食べ慣れた食事を1回分ずつ小分けして持参。'),
 (802,'食事は普段食べている物','食べ慣れた食事を1回分ずつ小分けして持参。'),
 (152,'お食事(食べ慣れているもの)','食べ慣れた食事を持参。'),
 (205,'普段使われているフード','普段のフード、食事・水用の皿各1枚、リード、ベッドまたはタオルを持参。'),
 (248,'普段使われているフード','普段のフードと用品類を持参。'),
 (253,'普段使われているフード','犬猫の預かりでは普段のフード、おもちゃ、ベッドまたはタオルを持参。'),
 (227,'お泊りの際は、ご飯をご持参','宿泊時は普段のフード・食器を持参。一時預かりの食事・散歩は対象外。'),
 (282,'フード（1食ずつ小分けにしたもの）','食事を1食ずつ小分けし、食事用と水用の食器を持参。給水器可、陶器は控える。'),
 (313,'普段使われているフード','普段のフード・リード・ベッドまたはタオルを持参。'),
 (356,'普段食べているフード','食事を1回分ずつ小分けして持参。リード・首輪か胴輪・おもちゃを持参、食器は任意。'),
 (383,'普段使われているフード','普段のフード・リード・ベッドまたはタオルを持参。'),
 (75,'フード及び食器は、日ごろお使いのもの','普段のフードと食器を持参。'),
 (803,'普段使われているフード','普段のフード・リード・ベッドまたはタオルを持参。貸出なし。'),
 (89,'ホテル⽇数分のフード','宿泊日数分の食事・おやつ・食器2個・おもちゃ。犬は散歩用リードと首輪、猫はトイレ砂の記載。')]:
  pdf(i,anchor,{'carry_in':value})
 for i in (258,279,348,36):
  pdf(i,'ご自宅にてご使用のフード、',{'carry_in':'普段のフード・おやつ・毛布・おもちゃは持参推奨（必須とは記載されていない）。'})
 for i in (310,344,361):
  pdf(i,'宿泊中のごはん（普段食べているもの）',{'carry_in':'普段の食事を小分け、散歩用首輪または胴輪・リードを準備。毛布・玩具・ベッド持参可、誤飲のおそれがあるものは避ける。','worker':'急変時は連絡の上、指定獣医で治療する案内。スタッフの24時間常駐は確認できない。','purchase_condition':'当店出身以外の生後4カ月未満犬猫は年齢制限対象と記載。当店購入が全利用に必要とは記載されていない。'})
 for i in (121,802):
  pdf(i,'投薬などがある場合は詳細をメモ',{'worker':'投薬等がある場合は内容をメモ等でスタッフへ伝える案内（投薬の実施可否は別途確認）。'})
 for i in (289,321,341,44,85):
  pdf(i,'営業時間外はスタッフ不在',{'worker':'管理はホームセンター営業時間内。営業時間外はスタッフ不在。'})
 for i in (289,321,341,44,85):
  pdf(i,'営業時間外はスタッフ不在',{'service_hours':'管理はホームセンターコーナン営業時間内。営業時間外はスタッフ不在。'})
 pdf(803,'24時間スタッフ完備ではありません',{'worker':'24時間スタッフ完備ではないと明記。'})
 pdf(219,'ペットホテルは宿泊ケージ数',{'equipment':'宿泊ケージ数に限りあり、予約先着順。','quantities':'宿泊は14日以内。犬猫2匹を同一ケージに入れる場合の料金規定あり、同居可否は個別確認。','worker':'威嚇・噛みつきで世話が困難な場合は途中引渡しあり。体調不良時は連絡し指定獣医にて治療する。','fee_scope':'税込、繁忙期は1日550円加算、同一ケージ2匹は1.5倍。前払い制・早期迎えの差額返金なし。','procedure':'預け・迎えは営業時間内。緊急連絡先3か所以上、前払い。','prohibited':'4カ月未満、犬は小型13歳・中型10歳・大型8歳以上、猫8歳以上、指定ワクチン未接種、体調不良・負傷・持病・障害・必要な投薬・発情・ノミダニ等は不可。'})
 pdf(313,'一時預かり：お預',{'carry_in':'普段のフード・リード・ベッドまたはタオルを持参する預かり共通案内。','eligible_user':'犬猫は1～7歳、8歳以上は事前相談。犬は1年以内の5種以上混合ワクチン・狂犬病、猫は3種混合ワクチン証明を持参。','bring_items':'身分証、1年以内のワクチン証明、普段のフード・リード・ベッドまたはタオル。','prohibited':'ノミダニ未駆除は預かり不可、未接種の場合も対象外のペットあり、事前相談。'},'pet_temporary_care')
 pdf(356,'お部屋は2部屋のみ',{'equipment':'ホテル2部屋のみ、先着順。','quantities':'ホテル2部屋のみで先着順。','service_hours':'受付時間10:00～19:00。','fee_scope':'繁忙期は1泊500円追加料金。','procedure':'予約制、受付10:00～19:00、2部屋先着順。'})
 def govt(k):
  meta=json.loads((SRC/(k+'.json')).read_text());raw=(SRC/(k+'.pdf')).read_bytes();assert meta['status']==200 and meta['sha256']==hashlib.sha256(raw).hexdigest()
  sid='phd:'+k;d['sources'].append({'id':sid,'url':meta['url'],'title':('愛知県2026年10月第一種動物取扱業登録簿' if k.startswith('aichi') else '千葉県2026年9月末第一種動物取扱業登録簿'),'sha256':meta['sha256'],'checked_jst':'2026-12-26','retrieval':'direct_official_pdf_reviewed'})
  return sid,(SRC/(k+'.txt')).read_text().split('\f')
 sid,pages=govt('aichi_register')
 h=[i+1 for i,t in enumerate(pages) if '動本第1790号' in norm(t)];assert len(h)==1
 add(254,'pet_temporary_care',sid,{'provider':'愛知県登録簿で同一店舗住所に株式会社ケン＆1の保管登録（動本第1790号、2026年9月16日）を確認。旧株式会社mahaloの保管登録も掲載され、実際の現担当・一時預かり受付は店舗確認。'},'store_specific_official_directory',h[0])
 sid,pages=govt('chiba_register')
 h=[i+1 for i,t in enumerate(pages) if '14-松健福' in norm(t) and '267-7' in norm(t) and '有限会社ニューサン' in norm(t)];assert len(h)==1
 add(282,'pet_temporary_care',sid,{'provider':'千葉県第一種動物取扱業登録簿で有限会社ニューサンドッグ、ペットプラザ南流山店、保管登録14-松健福267-7（コーナン南流山店内）を確認。現在の実際の受付は個別確認。'},'store_specific_official_directory',h[0])

 for i in (289,321,341,44,85):
  pdf(i,'ホテル料金は前払い',{'prohibited':'噛み癖がある場合は預かり不可と明記。','equipment':'ホテル料金表には大・中・小ルームの区分あり。部屋寸法・空きは要確認。','quantities':'1泊2日、2泊3日、4泊目以降の1日当たり料金を掲載。最大泊数は不明。','combination':'ホテル利用中のトリミングは予約状況により対応不可の場合あり。','procedure':'ホテル料金は前払い。'})
 def webpage(k):
  meta=json.loads((SRC/(k+'.json')).read_text());raw=(SRC/(k+'.html')).read_bytes();assert meta['status']==200 and meta['sha256']==hashlib.sha256(raw).hexdigest()
  sid='phd:'+k
  if not any(x['id']==sid for x in d['sources']):
   d['sources'].append({'id':sid,'url':meta['url'],'title':meta['title'],'sha256':meta['sha256'],'checked_jst':'2026-12-26','retrieval':'direct_official_public_page_reviewed'})
  return sid,(SRC/(k+'.txt')).read_text()
 sid,t=webpage('ken_hyogo')
 assert '兵庫県神戸市兵庫区明和通3-2-16' in t and 'コーナン兵庫松原通店生活館' in t and '078-682-1066' in t
 for kind in ('hotel','trim'):
  sid2,t2=webpage('ken_'+kind+'_dir_current')
  assert any('hyogo-mutsubara' in (a.get('href') or '') for a in html.parse(str(SRC/('ken_'+kind+'_dir_current.html'))).xpath('//a[@href]'))
  for svc in (('pet_hotel','pet_temporary_care') if kind=='hotel' else ('pet_grooming',)):
   add(265,svc,sid,{'provider':'ケン＆ワン公式店舗案内、コーナン兵庫松原通店生活館ペットプラザ、住所と電話078-682-1066一致。','service_hours':'ペット窓口10:00～19:00、コーナン休館日を除く。個別サービス最終受付は要確認。','procedure':'ケン＆ワン公式個店電話078-682-1066にて相談。'},'store_specific_official_directory')
 sid,t=webpage('ken_hotel_guide')
 assert 'お泊りはもちろん、一時預かりにも対応' in t and '別途予約' in t
 for svc in ('pet_hotel','pet_temporary_care'):
  add(265,svc,sid,{'eligible_user':'提供者共通案内は犬猫、混合ワクチン・狂犬病接種を確認。個店の年齢・体格など要確認。','combination':'提供者共通案内は預かり中トリミング可、別途予約。個店の予約状況による。','quantities':'提供者共通案内で宿泊と一時預かりを区別。個店の時間・泊数上限は未確認。'},'provider_policy_for_verified_store')
 sid,t=webpage('ken_trim_guide')
 assert '駆虫完了後、再度ご予約' in t
 add(265,'pet_grooming',sid,{'prohibited':'提供者共通案内ではノミ・ダニ寄生確認時は施術中断の場合あり。動物病院で駆虫完了後、再予約。'},'provider_policy_for_verified_store')
 sid,t=webpage('newsun_store')
 assert 'コーナン南流山店内' in t and '04-7199-7321' in t
 for kind in ('hotel','trimming'):
  raw=RAW/f'kohnan-282-{kind}.html';verified(f'booking:kohnan:282:{kind}',raw);assert '04-7199-7321' in norm(html.parse(str(raw),parser=html.HTMLParser(encoding='utf-8')).getroot().text_content())
 sid,t=webpage('newsun_qa')
 assert '基本的には予約制' in t and 'キャンセル等で空き' in t
 for svc in ('pet_grooming','pet_hotel'):
  add(282,svc,sid,{'reservation':'提供者共通Q&Aは原則予約制。キャンセル等で空きがある場合は店舗へ確認。','same_day':'提供者共通Q&Aでは日によってキャンセル等で空きがある場合あり。店舗に問い合わせ。','fee_scope':'提供者共通Q&Aでは料金は犬種・大きさ、シャンプー・カットコースおよび店舗で異なる。ホテル実額は店舗価格表を優先。'} if svc=='pet_grooming' else {'reservation':'提供者共通Q&Aは原則予約制。キャンセル等による空きは店舗確認。','same_day':'提供者共通Q&Aでは日によってキャンセル等で空きの場合あり。店舗へ確認。'},'provider_policy_for_verified_store')
 d['pet_hotel_detail_review']={'field_additions':counts}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');print(counts)
if __name__=='__main__':main()

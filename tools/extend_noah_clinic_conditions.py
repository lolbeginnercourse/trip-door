"""Explicit Noah's Ark conditions and independent clinic co-location routes."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
P='nac58:';STATUS='noah_clinic_conditions_20261227'
LIMIT='provider_policy_for_verified_store';EXACT='store_specific_provider_reviewed'
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(k) for k in d.get('noah_clinic_conditions_review',{}).get('new_keys',[])}
 d['records']=[x for x in d['records'] if x.get('status')!=STATUS];d['sources']=[x for x in d['sources'] if not x['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']};new=set();known=set()
 def source(k,terms):
  md=json.loads((base/(k+'.json')).read_text());t=(base/(k+'.txt')).read_text();b=(base/(k+'.html')).read_bytes()
  assert md['status']==200 and hashlib.sha256(b).hexdigest()==md['sha256'],k
  assert all(norm(x) in norm(t) for x in terms),(k,terms)
  sid=P+k
  d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval='direct_official_public_page_reviewed'));return sid
 def add(i,s,sid,fields,scope=LIMIT):
  r=m[i,s]
  for f in fields:
   key=(i,s,f);(new if f in r['unknown_fields'] or key in prior else known).add(key)
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=f,value=v,scope=scope,source_id=sid,source_page=None) for f,v in fields.items()],price_examples=[],status=STATUS))
 q=source('noah_qa',('当社で販売した仔犬はワクチン未接種でも美容室をご利用いただけます','当社販売以外はワクチン３回以上接種済で獣医師よりお散歩の許可があればお受けします','時間預かりでもご予約頂いた方が確実','営業時間内のみの受け渡し','門真店と草津店に限り小動物部分トリミングサービス'))
 h=source('noah_hotel',('ワンちゃんの扱いに慣れたプロのスタッフがお世話','短時間でも「時間預かり」','当日の営業時間内でお預かりし、お返しする場合は１時間あたりの料金','時間預かりの場合のお散歩は別料金'))
 shops={
  'kohnan:207':source('noah_kusatsu',('滋賀県草津市木川町389','077-565-6116','時間預かり','予約の無い場合お預かり出来ない場合があります','初回のみ、免許書等の本人確認書類','ご希望の場合。普段食べているフード')),
  'kohnan:229':source('noah_minoh',('大阪府箕面市萱野5-5-8','072-727-0002','時間預かり受付時間','予約の無い場合お預かり出来ない場合があります','初回のみ、免許書等の本人確認書類','ご希望の場合。普段食べているフード','混合ワクチン未接種、噛み癖がある、老犬、病犬')),
  'kohnan:235':source('noah_toyonaka',('大阪府豊中市島江町1-3-22','06-6332-3911','コーナン豊中島江店内','ペットホテル'))
 }
 for i in shops:
  assert any('petnoah.co.jp' in x.get('source_url','') for x in m[i,'pet_grooming']['fields']['provider'])
  add(i,'pet_grooming',q,{'purchase_condition':'ノアズアーク共通FAQの仔犬の美容条件：同社販売の仔犬はワクチン未接種でも受付案内あり、他社で迎えた仔犬は3回以上接種済かつ獣医師のお散歩許可が条件。通常の美容利用に購入必須との意味ではなく、個店での施術・年齢等は確認。'})
 add('kohnan:207','pet_grooming',q,{'prohibited':'提供者共通FAQでは猫は店舗により受付なし・触れない場合は受入れ不可の場合あり。初回の犬は混合ワクチン証明書等が必要で、最終接種から1年以上なら再接種後1週間より受付と案内。個店で確認。','eligible_user':'提供者FAQは草津店と門真店に限り小動物の部分美容（鳥の風切羽、うさぎの爪切り）を案内し、草津の電話077-565-6116を明記。種・状態・個店料金・受付は相談。'})
 add('kohnan:207','pet_hotel',q,{'eligible_user':'ノアズアーク公式FAQでは草津店・門真店に限って小動物ホテル（対象外の生体もあり）を案内し、草津店電話077-565-6116を明記。個店犬料金表とは別。種・条件・料金の確定は必要。'})
 # Only the two stores with the actual fixed time-care rows; do not add new rows for other stores.
 for i in ('kohnan:207','kohnan:229'):
  assert any('petnoah.co.jp' in x.get('source_url','') for x in m[i,'pet_temporary_care']['fields']['provider'])
  add(i,'pet_temporary_care',q,{'same_day':'提供者FAQはホテルの当日予約なし来店で受付できない場合を案内し、時間預かりでも予約推奨。短時間利用の当日枠・予約不要・受付成立は保証しない。'})
  add(i,'pet_temporary_care',shops[i],{'bring_items':'個店の時間預かり料金を併記する利用案内は初回に本人確認書類を提示し、緊急連絡先を確認する方式。短時間の個別例外は店舗確認。','carry_in':'個店のホテル・時間預かり併記利用案内に任意の普段のフード（小分け）、玩具・毛布等の持参案内あり。短時間での給餌の有無や個別持込制限は未確認。'},LIMIT)
 add('kohnan:207','pet_temporary_care',h,{'worker':'ノアズアーク共通案内は犬の扱いに慣れたスタッフによる世話と、短時間預かりも同じ案内に掲載。具体的担当・常駐・人数は未確認。','service_hours':'ノアズアーク共通の時間預かりは当日の営業時間内に預けて返却する方式。草津店ページの売場時間は平日9:30～20:00、土日祝9:00～20:00だが、ホテル受付・短時間の最終預入/返却時刻と同一とは限らない。'})
 add('kohnan:229','pet_temporary_care',shops['kohnan:229'],{'prohibited':'時間預かりとその受付時間を併記する個店利用案内では混合ワクチン未接種、噛み癖、老犬、病犬（皮膚病を含む）は受付不可。個々の状態・短時間の扱いは提供者確認。','reservation':'時間預かり受付時間を併記する箕面店の利用案内では電話または来店で事前予約、予約なしの場合は受入れ不可の場合あり。時間預かりに限る当日枠は未確認。'})
 # Distinct veterinary business, independent booking: co-location only, no hotel clinical care claim.
 for i,k,store,address in [('kohnan:180','clinic180','鎌倉大船','鎌倉市岡本1188-1'),('kohnan:803','clinic803','京葉船橋インター','船橋市海神町3-124-3')]:
  s=source(k,('コーナン'+store+'どうぶつ病院',address,'ペットプラザ'+store+'店','トリミング、ホテル','予約優先制'))
  s2=source(k+'_open',('ペットプラザ'+store+'店','併設','トリミングやペットホテル',address))
  add(i,'pet_hotel',s,{'combination':'併設のコーナン'+store+'どうぶつ病院公式に同住所・ペットプラザのホテル・美容掲載。別の診療窓口で予防医療や診察の相談も可能。ホテルの予約、接種当日の宿泊、診療と宿泊の一体提供・診療費は別確認。'})
  add(i,'pet_hotel',s2,{'combination':'病院開設の公式発表でもペットプラザとホテル・美容の併設を確認。共同契約や宿泊中の獣医常駐を意味しない。'})
 u=source('clinic75',('コーナン平野瓜破店の敷地内','大阪市平野区瓜破4-2-26','各種混合ワクチン接種'))
 s=source('host75',('コーナン 平野瓜破店','大阪府大阪市平野区瓜破四丁目2番8号','動物病院','ペットホテル'))
 add('kohnan:75','pet_hotel',u,{'combination':'病院公式はコーナン平野瓜破店敷地内の別診療窓口（瓜破4-2-26）を明記。コーナン店舗案内（4-2-8）も動物病院とホテルを掲載。所在地表記差を残し、予防接種等と宿泊の個別予約・費用・ホテル受入条件は別確認。'})
 add('kohnan:75','pet_hotel',s,{'combination':'コーナンの当該店舗案内にホテルと動物病院の別窓口を掲載。医療・宿泊を一体契約する制度や緊急診療保証は未確認。'})
 d['noah_clinic_conditions_review']=dict(new_keys=sorted(new),known_field_updates=len(known-new),source_ids=[s['id'] for s in d['sources'] if s['id'].startswith(P)],not_transferred=['小動物ホテルを短時間預かりへ転用','個別美容の購入義務','通常営業時間と最終受付の同一視','動物病院の当日予約可を宿泊へ転用','東雁来公式詳細直接503','厚別東求人直接取得失敗','木場教室開催予定なし'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(new),'known',len(known-new),sorted(new))
if __name__=='__main__':main(Path(sys.argv[1]))

"""Direct branch booking and Noah's Ark terms; limited rental and LABO routes."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='diy_pet_provider_20261226';EXACT='store_specific';PROVIDER='store_specific_provider_reviewed';COMMON='chain_policy_for_listed_service'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('dpp:')]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html'):
  m=json.loads((src/(k+'.json')).read_text());p=src/(k+'.'+ext)
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
  sid='dpp:'+k
  if sid not in sources:
   s=dict(id=sid,url=m['url'],title=m['title'],checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_pdf_reviewed' if ext=='pdf' else 'direct_official_public_page_reviewed');sources[sid]=s;d['sources'].append(s)
  return sid
 def add(i,svc,sid,fields,scope=COMMON,prices=(),page=None):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  pp=[dict(service_id=svc,label=label,unit=unit,yen=yen,lower_bound=False,tax='税込',page=page,condition=condition,source_id=sid) for label,unit,yen,condition in prices]
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=None,source_page=page) for k,v in fields.items()],price_examples=pp,status=STATUS))
 # Official separate body/head rental and current directory.
 k=source('k_tool');assert '「本体は持っているからヘッドだけ」' in txt('k_tool') and 'サービスカウンターにお申し付けください' in txt('k_tool')
 rental=[]
 for i,s in stores.items():
  if s['chain_key']=='kohnan' and 'tool_rental' in s['listings']:
   if 'PRO' in s['official_name'] or 'ビーバー' in s['official_name']:continue
   add(i,'tool_rental',k,{'carry_in':'公式レンタル案内では自分の対応マルチツール本体がある利用者のヘッド単独借用可。機種の互換性と店舗在庫は事前確認。持参品加工とは別。','provider':'コーナン店頭サービスカウンターで申込を案内。個店の機種・貸出状況は別確認。'})
   rental.append(i)
 lab=source('k_labo');labos=[]
 root=html.parse(str(src/'k_labo.html'))
 for a in root.xpath('//a[@href]'):
  m=re.search(r'map\.hc-kohnan\.com/shop/(\d+)$',a.get('href'))
  if not m:continue
  i='kohnan:'+m.group(1)
  if i in stores and (i,'self_workshop') in matrix and norm(a.text_content()) in norm(stores[i]['official_name']):
   add(i,'self_workshop',lab,{'provider':'公式D.I.Y LABO店舗一覧で当店名・店舗ID一致。店頭のD.I.Y LABO/セルフ工房。利用方法・受付は当該店舗で確認。'},'store_specific_official_directory')
   labos.append(i)
 # DCM actual class reserve pages; no appointment actions and no availability claim.
 classes=[('dcm:03_3004','event_ishikawa','2027/01/09(土)','ピンボール',1000,'無塗装で釘・木工用接着剤を使う','10:00'),('dcm:03_3206','event_hachioji','2027/01/06(水)','オリジナルおみくじ',500,'木工用接着剤・ステンシル・カラーペン。電動工具を使わない','10:00'),('dcm:03_6101','lesson_place_event','2026/12/28(月)','NewYear絵馬',1000,'手形と色選択で制作。説明本文は4歳以上（年齢欄は指定なしと不一致、確認要）','14:00')]
 for i,key,date,name,yen,equip,start in classes:
  sid=source(key);t=txt(key);assert date in t and name in t and f'1名{yen:,}円' in t and '開始時間10分前' in t and '定員\n4名' in t
  assert norm(stores[i]['official_name']).replace('DCM','').replace('ＤＣＭ','') in norm(t)
  desc=f'{date} {start}開催の掲載「{name}」'
  add(i,'diy_class',sid,{'provider':desc+'はDCM DIY倶楽部公式予約ページに当該店舗名を掲載。','reservation':'掲載講座のウェブ予約はログイン必須。空きは変動、予約成立未確認。','fee':f'{desc}は参加費1名{yen:,}円（税区分記載なし）。','fee_scope':'上記開催日・講座1名の参加費。その他講座・追加材料費・税区分は個別確認。','service_hours':desc+'、所要60分。教室の通常営業時間とは別。','quantities':'当該講座は定員4名・所要60分。空席数は変動。','equipment':equip+'。記載講座に限定。','eligible_user':'当該講座は小学生以下は保護者付添。'+('本文4歳以上、年齢欄指定なしの相違は店舗確認。' if i=='dcm:03_6101' else '年齢欄指定なし。'),'prohibited':'開始時間を過ぎた場合は参加を断る場合あり。','procedure':'開始10分前までに来店、取消はマイページまたは店舗連絡。','bring_items':'汚れてもよい服装で来店。'},EXACT)
 sid=source('class_kiba');assert '現在、開催予定の講座はありません。' in txt('class_kiba') and '0154-37-1496' in txt('class_kiba')
 add('dcm:03_3002','diy_class',sid,{'provider':'DCM DIY倶楽部木場店の公式個別教室ページ。電話0154-37-1496。','procedure':'個別教室ページ確認時は今後の開催予定なし。開催実績は掲載あり。次回開催は木場店へ確認。'},EXACT)
 h=source('class_hachioji');assert 'ワークショップ開催日以外も相談を受け付け' in txt('class_hachioji')
 add('dcm:03_3206','diy_class',h,{'combination':'八王子みなみ野店の教室案内ではセルフみんなの工作室・マイスター工房併設、開催日以外も相談受付。それぞれの利用条件は別。'},EXACT)
 p=source('diy_place');pt=norm(txt('diy_place'));assert '当⽇1,000円(税込)以上' in txt('diy_place') and '最⼤利⽤時間' in txt('diy_place')
 add('dcm:03_6101','self_workshop',p,{'provider':'恵比寿のDCM DIY place Studio2。総合受付で利用申込書。','equipment':'Studio2内の塗料・工具全アイテムを条件達成時に無料使用可。具体機種・持込は未確認。','eligible_user':'当日税込1,000円以上購入者が対象。','combination':'Studio2の自由制作、Studio1の予約教室、Studio3の購入材加工は別の利用制度。'},EXACT)
 add('dcm:03_6101','wood_cut',p,{'provider':'恵比寿のDCM DIY place Studio3加工サービス受付。','prohibited':'加工は当該DIY place購入商品に限定。','quantities':'1カット税込50円、木材の穴あけは100mmまでの掲載。','procedure':'Studio3の加工受付は通常10～20時（受付19時まで）。加工内容と持込前に購入条件確認。'},EXACT)
 add('dcm:03_6101','tool_rental',p,{'combination':'当日税込1,000円以上購入時に最大4時間無料のStudio2室内工具貸出あり。店外持出の通常有料工具レンタルと区別、別枠の受付条件は未確認。'},EXACT)
 # Three provider-owned current branch pages: exact address, branch-specific rates and differences.
 nstores=[('kohnan:207','kusatsu','木川町389','077-565-6116','月～金9:30～19:30、土日祝9:00～19:30',False),('kohnan:229','noah_minoh','萱野5-5-8','072-727-0002','月～金9:30～19:30、土日祝9:00～19:30',False),('kohnan:235','toyonaka','島江町1-3-22','06-6332-3911','10:00～19:00',True)]
 for i,key,addr,tel,hours,cat in nstores:
  sid=source(key);t=txt(key);nt=norm(t)
  assert addr in nt and tel in nt and '美容最終受付時間=午後4:00まで' in nt and '予約制です。' in t
  assert all(x in nt for x in ('4,250','5,450','7,250','本人確認書類','混合ワクチン未接種'))
  assert ('当店ではお預かりしておりません' in t) if not cat else '4,850' in nt
  name='ノアズアーク '+stores[i]['official_name'].replace('コーナン ','')
  add(i,'pet_grooming',sid,{'provider':name+'の個別美容案内、電話'+tel+'。','service_hours':'美容最終受付16:00。','reservation':'美容予約直通電話'+tel+'の掲載。','procedure':'美容予約は店舗直通電話へ相談。'},PROVIDER)
  hotelprices=[(label,'1泊2日',yen,'運営者公開料金表。追加費用・受付・繁忙期条件は店舗確認。') for label,yen in [('小型犬',4250),('中型犬',5450)]+([('猫',4850)] if cat else [('大型犬',7250)])]
  add(i,'pet_hotel',sid,{'provider':name+'の個別ホテル案内、電話'+tel+'。','carry_in':'普段のフード（1回分小分け）・少量のおもちゃ・毛布等持参可。','equipment':'個室預かり、冷暖房完備、室内温度20～25℃を目安。','worker':'スタッフによる朝夕2回の散歩。室内遊び選択可。','eligible_user':('小中型犬・猫の料金区分。大型犬は提供者料金表7,250円掲載と現行予約案内の受付不可が矛盾し、利用可否は断定しない' if cat else '犬。ノアズアーク個店料金表では猫を預からないと明記。別の事業者については未確認')+'。初回本人確認書類必須。','prohibited':'未接種・噛み癖・老犬・病犬等は断る。初回本人確認書類無しは預かり不可。','reservation':'事前に電話か来店予約。無予約は預かれない場合あり。繁忙期は1週間以上前を案内。','service_hours':'当店チェックイン・アウト時間'+hours+'。','procedure':'電話/来店予約→初回本人確認→緊急連絡先提示→預かり。','bring_items':'初回身分証、緊急連絡先。希望により小分けフード、玩具・毛布少量。','combination':'最終日のシャンプーセレクト以上は美容料金10%引き（正月除く）。体調で美容不可の場合あり。','quantities':'個室預かり。小型犬のみ同一飼主なら同室2頭以上可。10泊以上（頭数の合算可）のホテル代10%引き。','fee_scope':'税込1泊2日料金表。宿泊と時間預かりは別料金。宿泊取消は時期により20/50/80/100%の規定。'},PROVIDER,hotelprices)
  if (i,'pet_temporary_care') in matrix:
   shortprices=[(label,'1時間',yen,'時間預かりの料金。宿泊時には適用されない。') for label,yen in [('小型犬',370),('中型犬',610),('大型犬',850)]]
   fields={'provider':name+'の個別時間預かり料金表、電話'+tel+'。','eligible_user':'ノアズアーク料金表は小中大型犬。猫は同事業者で預かり不可との記載。別事業者の可否は未確認。','fee_scope':'時間預かり料金は宿泊時適用外。掲載の上限は小型犬2,220円、中型犬3,660円、大型犬5,100円（税込）。','quantities':'1時間単位の公開料金。サイズ別上限額は料金表参照。'}
   if i=='kohnan:229':fields.update(service_hours='時間預かり受付9:30～19:00。',combination='時間預かりは無料散歩対象外、希望時1回約15分税込550円。',worker='短時間は希望時スタッフによる有料散歩。')
   add(i,'pet_temporary_care',sid,fields,PROVIDER,shortprices)
 sid=source('noah_minoh');t=norm(txt('noah_minoh'));assert all(x in t for x in ['基本30分:550円','延長15分:275円','電話でのご予約は出来ません','最終受付は18:30'])
 add('kohnan:229','pet_self_wash',sid,{'provider':'ノアズアーク箕面店セルフウォッシュ。電話072-727-0002（電話予約不可）。','carry_in':'タオル・シャンプー・リンス・ブラシ持込可。','eligible_user':'犬用シンク・小型犬用テーブルの案内。個別サイズ適合は確認。','prohibited':'ハサミ・バリカン等刃物持込不可。シャンプー容器持帰り不可。','reservation':'電話予約不可、来店申込順。','same_day':'来店申込順、混雑時に携帯連絡後10分以内に戻らない場合は次の人へ。','service_hours':'セルフウォッシュ最終受付18:30。','equipment':'シャワー付シンク、水・湯、スタンドドライヤー、小型犬用トリミングテーブル。','fee_scope':'税込基本30分550円、延長15分275円。タオル220円/枚、シャンプー・リンス各50ml220円、セット385円。','procedure':'来店順申込、混雑時は終了後携帯連絡。10分以内に戻る。','bring_items':'タオル・シャンプー・リンス等は非付属。持参かレンタル・販売品利用。','quantities':'料金表は基本30分、延長15分。冒頭の1時間単位説明とは異なるため実際の枠は確認。'},PROVIDER,[('基本','30分',550,'セルフウォッシュ料金表。'),('延長','15分',275,'基本料に追加。')])
 pdf=source('minamijuban','pdf'); orig=sources['booking:kohnan:222:trimming:pdf0'];assert sources[pdf]['sha256']==orig['sha256'];assert '30分' in txt('minamijuban') and '660円' in txt('minamijuban') and '330円' in txt('minamijuban')
 add('kohnan:222','pet_self_wash',pdf,{'provider':'当店トリミング公式リンク価格表にセルフウォッシュ欄。電話052-653-5151。','fee_scope':'セルフウォッシュ税込30分660円、延長15分330円。用品レンタル各220円、シャンプー330円。','quantities':'30分基本、15分延長の公開料金区分。','bring_items':'料金表に用品レンタル・シャンプー別料金。持込可否は未確認。'},'store_specific_provider_pdf_service_reviewed',[('基本','30分',660,'税込、セルフウォッシュ欄。'),('延長','15分',330,'基本料に追加。')],1)
 d['diy_pet_provider_review']={'rental_route_ids':rental,'labo_directory_ids':labos,'current_class_ids':[x[0] for x in classes],'no_current_class_id':'dcm:03_3002','noah_branch_ids':[x[0] for x in nstores],'selfwash_price_ids':['kohnan:229','kohnan:222']}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');print({k:len(v) if isinstance(v,list) else v for k,v in d['diy_pet_provider_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]))

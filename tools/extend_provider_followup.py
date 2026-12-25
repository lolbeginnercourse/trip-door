import json,re,hashlib,unicodedata,sys
from pathlib import Path
from lxml import html
R=Path(__file__).resolve().parents[1];P=Path(sys.argv[1]);D=R/'data/store-detail-additions-20261226.json'
d=json.loads(D.read_text());d['records']=[r for r in d['records'] if r.get('status')!='provider_followup_20261226'];d['sources']=[s for s in d['sources'] if not s['id'].startswith('gap2:')];d['condition_checks']=[x for x in d['condition_checks'] if not x.get('source_id','').startswith('gap2:')]
stores={s['store_id']:s for s in json.loads((R/'data/listing-snapshot.json').read_text())['stores']}
ss=set();count=[]
def src(k):
 j=json.loads((P/(k+'.json')).read_text());p=next(x for x in [P/(k+'.html'),P/(k+'.jpg'),P/(k+'.png')] if x.exists());assert hashlib.sha256(p.read_bytes()).hexdigest()==j['sha256'];assert j['status']==200
 sid='gap2:'+k
 if sid not in ss:d['sources'].append(dict(id=sid,url=j['final_url'],title=j['title'].strip(),checked_jst='2026-12-26',retrieval='official_provider_followup_direct',sha256=j['sha256']));ss.add(sid)
 return sid
def add(i,svc,k,values,scope='store_specific_official_directory',prices=None,questions=None):
 if svc not in stores[i]['listings']:return
 sid=src(k)
 d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=f,value=v,scope=scope,source_id=sid) for f,v in values.items()],price_examples=[dict(p,source_id=sid,service_id=svc) for p in prices or []],status='provider_followup_20261226'))
 for q,st,reason in questions or []:d['condition_checks'].append(dict(store_id=i,service_id=svc,question_id=q,status=st,reason=reason,scope=scope,source_id=sid))
 count.append((i,svc,k))
# Kowa individual store directory; two address variants verified against the exact DCM pet department phone and register.
maps={'kowa_seto':('dcm:01_0208','西原町2丁目68',''), 'kowa_toyohashi':('dcm:01_0251','扇田21番3',''), 'kowa_hamamatsu':('dcm:01_0268','中田町503番地','DCM本体は800番地だがペット事業所は503番地、犬猫窓口電話053-468-6686一致。提供者ページの登録更新表記は古いため資格現況は断定しない。'), 'kowa_atsuta':('dcm:01_0281','花表町2103番1',''), 'kowa_inazawa':('dcm:01_0300','陸田宮前1丁目1番1',''), 'kowa_johoku':('dcm:01_0301','浪打町1丁目51番地',''), 'kowa_mizuho':('dcm:01_0302','穂積字タリ3110番１',''), 'kowa_ginan':('dcm:01_0214','八剣8丁目65番地','本体103番地とは別のペット館65番地。DCM公式犬猫窓口058-259-3375の一致で照合。'), 'kowa_toyokawa':('dcm:01_0323','正岡町池田706-1','')}
kowa_store_ids=sorted(v[0] for v in maps.values())
for k,(i,addr,note) in maps.items():
 t=(P/(k+'.txt')).read_text();assert addr in t
 name=re.search(r'(?m)^(ペット(?:エキスポ|コート).+店)$',t).group(1)
 phone=re.search(r'(?m)^(?:犬・猫：)?(0\d+-\d+-\d+)$',t).group(1)
 # ginan first matches fish if no dog marker: explicit dog phone.
 if k=='kowa_ginan':phone='058-259-3375'
 for svc,label in [('pet_hotel','ワンちゃんペットホテル'),('pet_grooming','ワンちゃんトリミング')]:
  assert label in t.split('当店のペット情報')[0]
  add(i,svc,k,{'provider':name+'。提供者の店舗公式ページに当該サービスを掲載。'+note,'service_hours':'提供者店舗窓口10:00〜19:00、1/1・DCM店休日。サービス別最終受付・空きは未確認。','eligible_user':'犬向け'+('ホテル' if svc=='pet_hotel' else 'トリミング')+'の掲載。猫やその他の動物、年齢・大きさは別確認。','procedure':'店舗窓口電話 '+phone+'。サービスの受付条件は店頭・電話で確認。'})
  if svc=='pet_grooming' and '新規トリミングのご予約随時受付中' in t:add(i,svc,k,{'reservation':'新規トリミング予約の受付案内あり。空きは電話・店頭で確認。'})
# Petland exact individual pages, no new service inferred from general offering.
for k,i,addr,explicit in [('land_kiba','dcm:03_3002','木場2丁目2-3',True),('land_miyamae','dcm:03_3009','南7条通19丁目2182-83',True),('land_atsubetsu','dcm:03_3012','厚別東5条1丁目2-10',False)]:
 t=(P/(k+'.txt')).read_text();assert addr in t
 for svc in ('pet_hotel','pet_grooming'):
  if not explicit and svc=='pet_grooming':continue
  add(i,svc,k,{'service_hours':'ペットランドの窓口10:00〜19:00（平日・土日祝）。個別受付の最終時刻、臨時変更は別確認。','procedure':'提供者の同一住所の公式店舗案内を確認。電話は公式店舗案内参照。',**({'reservation':'店別案内で予約制を明示。'} if explicit else {})})
  if svc=='pet_hotel':add(i,svc,'land_hotel',{'worker':'照合済み提供者共通案内では専門ドッグトレーナーが預かり。','quantities':'照合済み提供者共通案内は一晩以上と数時間の一時預かり。個店料金・システム差あり。'},'provider_policy_for_verified_store')
  else:add(i,svc,'land_trim',{'worker':'提供者共通案内では担当トリマーが施術。','procedure':'共通案内は施術前健康状態・希望を確認、施術後は状態をカルテで説明。','fee_scope':'共通コースの含有項目はシャンプー＆カット、爪切り、耳掃除、肛門腺しぼり。個店価格は別。'},'provider_policy_for_verified_store')
# Ken One verified individual store pages + actual filtered hotel/trim directory membership.
maps=json.loads((P/'ken_matches.json').read_text());hotel_urls={x.get('href') for x in html.parse(str(P/'ken_hotel_dir.html')).xpath('//a[@href]')};trim_urls={x.get('href') for x in html.parse(str(P/'ken_trim_dir.html')).xpath('//a[@href]')}
def norm(s):
 s=unicodedata.normalize('NFKC',s).replace('一丁目','1丁目').replace('二丁目','2丁目').replace('三丁目','3丁目').replace('三丁','3丁').replace('−','-').replace('‐','-')
 return re.sub(r'[\s]+','',s).replace('番地の','-').replace('番地','-').replace('丁目','-').replace('丁','-').replace('番','-').replace('号','').replace('字向井畑','').strip('-')
seen=set(); matched=[]; excluded=[]
for r in maps:
 i=r['id'];k='ken_'+i.replace(':','-')+('_fixed' if i in ('kohnan:234','kohnan:327') else '')
 j=json.loads((P/(k+'.json')).read_text())
 if j['url']!=r['url'] or i in seen:continue
 t=(P/(k+'.txt')).read_text();section=t.split('店舗情報\nSHOP INFO')[-1];lines=section.splitlines()
 if '住所' not in lines or '営業時間' not in lines or '定休日' not in lines:excluded.append(i);continue
 a=lines[lines.index('住所')+2];identity=lines[lines.index('住所')+3]
 if norm(a)!=norm(r['address']) or ('コーナン' not in identity and 'DCM恵庭店内' not in identity):
  excluded.append([i,a,identity]);continue
 seen.add(i);matched.append(i)
 hrs=lines[lines.index('営業時間')+1];hol=lines[lines.index('定休日')+1];phone=lines[lines.index('電話番号')+1]
 for svc in r['services']:
  # Same store identity and explicit service directory membership. No unlisted trimming or excluded hotel.
  if svc=='pet_grooming' and r['url'] not in trim_urls:continue
  if svc!='pet_grooming' and r['url'] not in hotel_urls:continue
  add(i,svc,k,{'provider':'ケン＆ワン公式の'+identity+'、住所照合済み。'+('公式トリミング対応店舗一覧にも掲載。' if svc=='pet_grooming' else '公式ホテル対応店舗一覧にも掲載。短時間預かりはコーナン個店掲載との照合。' if svc=='pet_temporary_care' else '公式ホテル対応店舗一覧にも掲載。'),'service_hours':'ペット窓口 '+hrs+'、定休日 '+hol+'（サービス別の最終受付・臨時変更は別確認）。','procedure':'提供者公式の個店電話 '+phone+'。予約・持参条件の相談先。'})
  directory_id='ken_trim_dir' if svc=='pet_grooming' else 'ken_hotel_dir'
  add(i,svc,directory_id,{'provider':'提供者公式の'+('トリミング' if svc=='pet_grooming' else 'ペットホテル')+'対応店舗一覧に、住所を照合した個店ページへのリンクあり。'+('一時預かりは本体店舗の掲載・提供者共通案内と併せて判定。' if svc=='pet_temporary_care' else '')})
  # Scope policy to actual provider and listing, not to every animal/slot.
  if svc in ('pet_hotel','pet_temporary_care'):
   add(i,svc,'ken_hotel',{'eligible_user':'提供者共通案内は混合ワクチン・狂犬病接種を確認。対象動物種・年齢等の個店例外が優先。','quantities':'共通案内は宿泊と一時預かりを区別。個店料金・利用上限は別確認。'},'provider_policy_for_verified_store')
   if svc=='pet_hotel' and r['url'] in trim_urls and 'pet_grooming' in r['services']:
    add(i,svc,'ken_hotel',{'combination':'提供者共通案内では宿泊中のトリミングも可能（別予約）。個店で受付を確認。'},'provider_policy_for_verified_store')
  else:add(i,svc,'ken_trim',{'prohibited':'提供者共通案内でノミ・ダニ寄生確認時、施術中断の場合あり。動物病院で駆虫完了後、再予約。'},'provider_policy_for_verified_store')
# KDC nanba: store-specific linked image, read visually. Price is accommodation, not grooming despite HTML title.
i='dcm:02_4563';t=(P/'kdc_price.txt').read_text();assert '浪速区湊町1-2-3' in t
add(i,'pet_hotel','kdc_price',{'provider':'空港ドッグセンターなんば店（大阪市浪速区湊町1-2-3、DCMなんば店内）。店舗別ホテル料金案内から画像料金表にリンク。'})
add(i,'pet_hotel','kdc_price_image',{'fee':'犬1泊2日4,400円、猫5,500円、小動物・鳥3,300円（税込）。','fee_scope':'画像価格は1泊2日、犬猫の体長・体高制限。2週間以上前予約5%引き、3〜5泊5%引き、犬6泊以上は利用不可と画像掲載。会員・宿泊中トリミング割引は併用条件確認。','eligible_user':'犬：体長45cm・体高35cm以内、猫：体長38cm・体高30cm以内。サイズ超過は不可。犬猫は各種予防をしていること。','prohibited':'犬は6泊以上不可と明示。新規高齢犬猫・持病・噛み癖等は断る場合あり。営業時間外は無人。','bring_items':'本人確認書類、年1回ワクチン証明。普段の餌を持参、小動物・鳥はかご・餌等持参。','reservation':'予約制。予約なしは断る場合あり、部屋空きによる。','quantities':'犬1泊2日から、犬は6泊以上不可。一時預かりは1時間単位の別料金。','worker':'営業時間外は無人。24時間スタッフ常駐ではない。','procedure':'受付時身分証提示。スタッフが体サイズ測定する場合あり、料金前払い。','combination':'ホテル中のトリミング5%引きの案内。予約・適用条件確認。'},'store_specific_provider_reviewed',
 prices=[dict(label=l,unit='1泊2日',yen=y,lower_bound=False,tax='税込',page=None,condition='なんば店リンク先画像の宿泊料金。犬猫サイズ・健康・予約条件あり') for l,y in [('犬（規定サイズ以内）',4400),('猫（規定サイズ以内）',5500),('小動物・鳥',3300)]],
 questions=[('hotel_cat','listing_candidate','猫の1泊2日料金5,500円、サイズ条件・健康管理・予約条件を要確認。'),('hotel_8_nights','condition_excluded','犬の6泊以上は受付しない旨の案内。'),('hotel_staff_24h','condition_excluded','営業時間外は無人と明記。'),('hotel_large_dog','conditional_restriction','犬の体長45cm、体高35cm以下に限定。体格条件を満たさない場合は不可。')])
d['provider_followup_20261226']={'matched_ken_stores':sorted(matched),'unmatched_ken':excluded,'kowa_stores':kowa_store_ids,'records':len(count),'sources':len(ss),'scope_note':'実際に照合できた提供者の個店ページと対応ディレクトリ。サービス別受付時間ではない窓口営業時間は明確に区別。共通条件は適用確認が必要。'}
D.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
print('records',len(count),'sources',len(ss),'ken matched',len(matched),'excluded',excluded)

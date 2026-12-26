"""Exact checkout-counter evidence, conditional pickup-to-cut, plan-level pottery terms."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1];FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='pickup_wood_culture_20261226';P='pwcu:';DIR='store_specific_official_directory';COMMON='chain_policy_for_listed_service';EXACT='store_specific';PLAN='store_specific_provider_reviewed'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or '')).replace('ヶ','ケ')
 def addressnorm(s):return re.sub(r'(番地の|番地|丁目|丁|番|号|[-−ー‐]|の|大字|字|\s)','',norm(s).translate(str.maketrans('一二三四五六七八九','123456789')))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,kind='direct_official_public_page_reviewed'):
  sid=P+k
  if sid not in sources:
   m=json.loads((src/(k+'.json')).read_text());raw=(src/(k+'.html')).read_bytes();assert m['status']==200 and m['sha256']==hashlib.sha256(raw).hexdigest(),k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,svc,sid,fields,scope=EXACT):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 wood=source('k_wood');order=source('k_order');pickup=source('k_pickup')
 assert '受け取り店舗に同商品の在庫がある場合に限り' in txt('k_wood') and '商品受け取り時にサービスカウンターのスタッフまで' in txt('k_wood')
 assert '当eショップでは木材カットを承っておりません' in txt('k_order') and 'オンライン注文・配送をご希望の場合' in txt('k_order')
 assert '受取方法選択画面で「店外ロッカー（QR決済）」または「ロッカー」を選択' in txt('k_pickup')
 conditional='通常の店舗受取で木材カット実施店のサービスカウンターを選び、その受取店に同じ商品（同一品）の店頭在庫がある場合に限り、商品受取時に加工を相談できます。店舗受取が選択可能という表示は同一商品の店頭在庫を保証しません。対象材・寸法・作業枠は個店確認。通販自宅配送の加工注文は不可。ロッカー、メーカー直送、CAMP専用受取にこの手順を転用しません。'
 rows={};counter={};exceptions=[]
 for (i,svc),r in matrix.items():
  if svc!='store_pickup_order' or r['chain']!='kohnan' or 'k_pickup' not in r['rule_ids']:continue
  j=i.split(':')[1];st=stores[i];host=source('k_'+j);ec=source('ec_'+j)
  assert sources[host]['url']==st['source_url'] and sources[ec]['url'].rstrip('/').endswith('/o'+j),(i,sources[ec]['url'])
  tree=html.parse(str(src/('k_'+j+'.html')))
  assert norm(st['official_name']) in {norm(x.text_content()) for x in tree.xpath('//h1|//h2')},i
  cards={norm(x.text_content()) for x in tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," details-call ")]//span[contains(@class,"font-weight-bold")]')}
  assert 'ネットで注文、店舗で受取サービス' in cards,i
  lines=txt('ec_'+j).splitlines();loc=lines[lines.index('住所')+2];tel=lines[lines.index('電話番号')+1];name=lines[lines.index('住所')-2];assert 'カウンター' in loc and re.fullmatch(r'[0-9-]+',tel),i
  host_tel=tree.xpath('//a[starts-with(@href,"tel:")]/@href')[0][4:]
  same_addr=addressnorm(st['address']) in addressnorm(loc)
  if not same_addr:
   assert j in ('347','381','383','804') and tel==host_tel,(i,loc,st['address'],tel,host_tel)
   exceptions.append(i)
  # Exact ID, shop, address; variants with extra building/floor or omitted lot separately disclosed.
  expected=norm(st['official_name']).replace('コーナン','').replace('ホームストック','HS').replace('店','')
  assert norm(name).replace('店','') in expected or j=='804' and 'gardensumekita' in norm(name).lower(),(i,name)
  place=loc+'。' if same_addr else loc+'（eショップの住所表記は個店公式と一部異なるが、店舗ID・店名・電話一致）。'
  phone_note='eショップ掲載電話 '+tel+'。' if tel==host_tel else 'eショップ受取案内の掲載電話 '+tel+'、本体店舗ページの案内電話 '+host_tel+' は別番号。'
  add(i,svc,ec,{'equipment':'公式eショップ個店受取場所：'+place+phone_note+'通常受取場所の案内であり、専用機材・個別商品・準備完了を保証しない。ロッカーや自転車専用受取は選択した方法の案内に従う。'},DIR)
  counter[i]={'source_id':ec,'card_source_id':host,'location':loc,'eshop_phone':tel,'host_phone':host_tel,'address_partial_phone_confirmed':not same_addr}
  if (i,'wood_cut') in matrix:
   assert '木材カット' in cards,i
   add(i,'store_pickup_order',wood,{'combination':conditional},COMMON)
   add(i,'store_pickup_order',order,{'combination':'公式通販の注文案内では木材カットを受け付けない。通常のカウンター店舗受取時の店頭加工相談は別手続である。'},COMMON)
   add(i,'wood_cut',wood,{'combination':conditional+' カット後の店頭商品配送を希望する場合は別サービスの対象品・個店区域・料金を確認。'},COMMON)
   rows[i]={'counter_source_id':ec,'store_card_source_id':host}
 assert len(rows)==97 and len(counter)==102, (len(rows),len(counter))
 close=source('ayagawa_close');closed_card=source('k_573');near=source('k_238');near_ec=source('ec_238');support=source('k_378');support_ec=source('ec_378')
 assert '先行して終了' in txt('ayagawa_close') and '閉店後のお問い合わせは、ホームセンター上天神中央通店' in txt('ayagawa_close')
 assert '萱原' in txt('k_238') and '539' in norm(txt('k_238')) and '萱原' in txt('k_573') and '店舗で受取サービス' in txt('k_238') and '店舗で受取サービス' in txt('k_378')
 assert 'サービスカウンター' in txt('ec_238') and 'サービスカウンター' in txt('ec_378')
 d['pickup_wood_review']={'stores':rows,'counters':counter,'source_ids':[wood,order,pickup],'conditional_text':conditional,'address_partial_phone_confirmed':exceptions}
 d['pickup_wood_review']['ayagawa_fallback']={'closure_source_id':close,'closed_store_card_source_id':closed_card,'support_store_id':'kohnan:378','support_source_ids':[support,support_ec],'new_order_candidates':[{'official_name':'コーナン綾川店','external_store_id':'238','source_ids':[near,near_ec],'outside_fixed_matrix':True},{'official_name':'コーナン上天神中央通店','store_id':'kohnan:378','source_ids':[support,support_ec]}],'notice':'閉店後の既存注文等は公式指定の上天神中央通店窓口へ確認。新規の通常店舗受取なら、別店舗のコーナン綾川店（萱原539-2）または上天神中央通店で同一商品を注文画面から選択できる場合のみ別注文候補。既存注文の移管・同一商品の在庫・メーカー直送品の受取は未確認。'}
 # Provider-authored plan listings, linked by named operator and exact DCM branch address. Individual plan rules only.
 plans=[
 ('dcm:03_3206','asoview_min','手びねり','みなみ野1-3-1','2日前の18:00まで','3,000円','約1時間30分','5歳','18歳未満の方は保護者の同伴が必要です。'),
 ('dcm:03_3206','asoview_min_rokuro','電動ろくろ','みなみ野1-3-1','2日前の18:00まで','3,500円','約2時間','12歳','スカート'),
 ('dcm:03_3207','aso_age_te','手びねり','壱丁目北29番地16','1日前の18:00まで','2,800円','約1時間30分','5歳',''),
 ('dcm:03_3207','aso_age_roku','電動ろくろ','壱丁目北29番地16','1日前の18:00まで','3,400円','約1時間30分','8歳','スカート'),
 ('dcm:03_3207','aso_age_petit','未就学児限定プチ体験','壱丁目北29番地16','1日前の18:00まで','1,800円','約40分','4歳',''),
 ('dcm:03_3006','aso_nishi_te','手びねり','西岡1条8丁目8-1','1日前の12:00まで','2,300円','約1時間30分','5歳',''),
 ('dcm:03_3006','aso_nishi_roku','電動ろくろ','西岡1条8丁目8-1','1日前の12:00まで','2,800円','約1時間30分','8歳','ヒールのある靴'),
 ('dcm:03_3011','aso_hasa_te','手びねり','発寒9条14丁目516-210','1日前の18:00まで','2,300円','約1時間30分','5歳',''),
 ('dcm:03_3011','aso_hasa_roku','電動ろくろ','発寒9条14丁目516-210','1日前の18:00まで','2,800円','約1時間30分','8歳','スカート'),
 ('dcm:03_3012','aso_atsu_te','手びねり','厚別東5条1丁目2-10','1日前の18:00まで','2,300円','約1時間30分','5歳',''),
 ('dcm:03_3012','aso_atsu_roku','電動ろくろ','厚別東5条1丁目2-10','1日前の18:00まで','2,800円','約1時間30分','8歳','スカート'),
 ('dcm:03_3108','aso_sei_te','手びねり','向中野7丁目16-77','1日前の20:00まで','2,300円','約1時間','4歳',''),
 ('dcm:03_3108','aso_sei_roku','電動ろくろ','向中野7丁目16-77','1日前の20:00まで','2,800円','約1時間','8歳','')]
 culture=[]
 for i,k,name,addr,deadline,fee,duration,age,extra in plans:
  t=txt(k);sid=source(k,'direct_provider_authored_marketplace_plan_reviewed')
  assert addr in norm(t) and 'クレイスペース' in t and deadline in t and fee in t and '材料費' in t and 'エプロン' in t,(i,k)
  # Verify exact text of age & duration from the actual plan, not guessed across stores.
  lines=t.splitlines();agepos=lines.index('対象年齢',lines.index('参加資格について')) if '参加資格について' in lines else lines.index('対象年齢')
  actual_age=lines[agepos+1]; durpos=lines.index('所要時間（集合〜解散）');actual_dur=lines[durpos+1]
  fields={'purchase_condition':name+'の公開体験料金に材料費・焼成費・体験料を含む。ホームセンターの購入品加工とは別料金、追加材料・送料は別条件。','same_day':name+'の当該予約サイトの締切は'+deadline+'。この予約経路では当日の新規受付はできない。電話・直接来店での当日枠は未確認。','bring_items':name+'の公開持参物はエプロン。'+('汚れてもよい肌の露出の少ない服も指定。' if '汚れてもよい服・肌の露出の少ない服' in t else ''),'fee_scope':name+'の当該予約サイト価格例'+fee+'〜、材料・焼成費等を含む。通常会員コース料金、当日キャンセル・追加粘土・郵送料を区別。','eligible_user':name+'の当該プラン対象年齢 '+actual_age+'。'+('保護者同伴等の参加条件はプランを確認。'), 'quantities':name+'の当該公開プラン所要時間 '+actual_dur+'。作品数は形状やコースにより異なる。'}
  if '直接教室まで取りに来ていただくか' in t or '郵送' in t or '宅急便' in t:
   fields['delivery']=name+'の完成作品は焼成後に教室で引取または郵送（送料別）の案内。当日持帰り不可。焼成日程はプラン確認。'
  if 'スカート' in t and '参加の際、下記服装は避けてください' in t:
   fields['prohibited']=name+'の公開服装注意事項：スカート'+('・ヒールのある靴' if 'ヒールのある靴' in t else '')+'は避けるよう指定。'
  add(i,'culture_class',sid,fields,PLAN);culture.append({'store_id':i,'source_id':sid,'plan':name,'age':actual_age,'duration':actual_dur,'online_deadline':deadline})
 d['pickup_wood_review']['culture_plans']=culture
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('counter',len(counter),'wood_join',len(rows),'partial_address',exceptions,'culture',len(culture))
if __name__=='__main__':main(Path(sys.argv[1]))

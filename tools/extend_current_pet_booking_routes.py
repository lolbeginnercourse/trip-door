"""Current official booking routes and strictly scoped purchase-linked offers."""
import csv,hashlib,json,re,sys,unicodedata
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='current_pet_booking_routes_20261227'; PREFIX='cpbr65:'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
def digits(s):return re.sub(r'\D','',unicodedata.normalize('NFKC',s))
def main(base,baseline):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('current_pet_booking_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(PREFIX)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 assert sha(baseline)=='234cd927504649b54cf6df91355abcb81d424289c4ecd939db1d6325d0e1d951'
 with baseline.open(encoding='utf-8-sig') as f:priority={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
 new=set();verified={};seen={}
 def source(name,phrases):
  meta=json.loads((base/(name+'.json')).read_text());t=(base/(name+'.txt')).read_text()
  assert meta['status']==200 and sha(base/(name+'.html'))==meta['sha256'] and all(norm(x) in norm(t) for x in phrases),(name,phrases)
  sid=PREFIX+name
  if sid not in seen:
   s=dict(id=sid,url=meta['url'],title=meta['title'],sha256=meta['sha256'],checked_jst=meta['checked_jst'],retrieval='direct_official_public_page_reviewed')
   d['sources'].append(s);seen[sid]=s;verified[sid]=dict(hash=meta['sha256'],scope='direct_html')
  return sid,t
 def add(i,s,k,sid,v,scope):
  key=(i,s,k);assert key in priority and (k in m[i,s]['unknown_fields'] or key in old),key
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=None)],price_examples=[],status=STATUS));new.add(key)
 directory=base/'petreservelist.json'
 dj=json.loads(directory.read_text(encoding='utf-8-sig'));mapping={int(s['store']):s for area in dj.values() for stores in area.values() for s in stores}
 sid=PREFIX+'booking_directory';d['sources'].append(dict(id=sid,url='https://www.kohnan-eshop.com/js/sys/petreservelist.json',title='コーナン公式予約店舗照会データ',sha256=sha(directory),checked_jst='2026-12-27',retrieval='direct_public_json_from_official_booking_page'))
 verified[sid]=dict(hash=sha(directory),scope='direct_json')
 source('service_directory',['トリミング、ペットホテルご利用規約はこちら','選択店舗の情報へ進む'])
 assert '/js/sys/petreservelist.json' in (base/'service_directory.html').read_text()
 hosts={127:('八幡一ノ坪店','075-983-6670','proc127'),169:('三津浜店','089-946-8880','proc169'),183:('西宮今津店','0798-38-7170','proc183'),222:('南十番町店','052-653-5151','proc222'),254:('知立店','0566-81-0555','dr254hotel'),313:('岐阜店','058-201-2239','proc313'),355:('ノブレスパルク袋井店','0538-31-3338','proc355'),383:('明石二見店','078-969-6333','proc383'),389:('須磨インター店','078-754-6260','proc389'),831:('近江八幡店','0748-36-2239','proc831')}
 for n,(name,phone,key) in hosts.items():
  host,t=source('host'+str(n),[name,phone]);assert '有料' in t and 'ペットホテル' in t
  sid,t=source(key,['南十番店' if n==222 else name,phone,'コーナンプラス登録/ログイン','ホテル宿泊を予約するペットを選択','予約するホテルの部屋プランを選択','カレンダーから、予約可能なお日にちを選択','内容をご確認いただき','予約完了'])
  assert mapping[n]['name']==name and mapping[n]['hotel_reserve_url'].rstrip('/')==seen[sid]['url'].rstrip('/')
  assert '中断されています' not in t and '開始されていない' not in t
  verified[sid].update(store_id='kohnan:'+str(n),host_source=host,phone=phone,official_mapping_url=mapping[n]['hotel_reserve_url'])
  add('kohnan:'+str(n),'pet_hotel','procedure',sid,'店舗公式予約窓口の宿泊予約案内：コーナンプラスでログインし、預けるペットと部屋プランを選択、カレンダーで預け日・迎え日を選び、内容確認後に予約手続き。公開画面上の操作案内で、実際の受付枠・予約完了・現地持参物は未確認。短時間預かりの予約とは区別。','store_specific_official_directory')
 sid,t=source('dr254trim',['知立店','0566-81-0555','ご予約は一頭ずつお願いします'])
 assert mapping[254]['trimming_reserve_url']==seen[sid]['url'] and '中断されています' not in t
 add('kohnan:254','pet_grooming','quantities',sid,'現行公式トリミング予約ページは予約手続き1回につき1頭と明示。複数頭の同時施術・1日の受付上限・実際の空き枠は未確認。','store_specific_official_directory')
 # Employer's public posting read via web extraction. Hash is not original HTML.
 f=base/'webjob254.txt';t=norm(f.read_text());u='https://jp.indeed.com/viewjob?jk=51203b74348b7011'
 assert all(norm(x) in t for x in [u,'知立店','長篠町大山18番地26','株式会社ケン＆1','ホテルのお世話','おやつや食事対応','遊び補助','他スタッフとの預かりペットの共有'])
 job=PREFIX+'job254';d['sources'].append(dict(id=job,url=u,title='株式会社ケン＆1名義 知立店 店舗スタッフ募集',sha256=sha(f),sha256_scope='retrieved_web_page_text_excerpts_not_original_html',checked_jst='2026-12-27',retrieval='public_employer_authored_posting_reviewed_via_web_extraction'))
 verified[job]=dict(hash=sha(f),scope='web_page_text_excerpts_not_original_html',matched_store_address='愛知県知立市長篠町大山18番地26')
 add('kohnan:254','pet_hotel','worker',job,'同住所の株式会社ケン＆1名義店舗求人はホテル預かりペットの食事・遊び支援、スタッフ間申し送り、飼い主への様子報告を担当業務として案内。求人記載で、現在の在店人数・夜間常駐・個別報告を確約しない。','provider_policy_for_verified_store')
 loc={154:('宇品店','広島県広島市南区宇品西6丁目5-3','082-250-6411'),254:('知立店','愛知県知立市長篠町大山18番地の26','0566-81-0555'),371:('日根野店','大阪府泉佐野市日根野4434番地3','072-489-5857'),389:('須磨インター店','兵庫県神戸市須磨区高倉台1丁目1-1','078-754-6260'),806:('大垣北店','岐阜県大垣市室村町1-1-1','0584-71-9739')}
 for n,(name,address,phone) in loc.items():
  host,t=source('host'+str(n),[name,phone]);assert 'トリミング' in t
  sid,t=source('kenproduct'+str(n),['取扱店舗',name,address,phone,'トリミング割引チケット','あんしんサポートの料金は生体代金に含まれておりません'])
  assert '成約済' not in t and norm(name) in norm(t.split('取扱店舗',1)[1])
  i='kohnan:'+str(n)
  if n!=254:assert any('保管登録事業者として株式会社ケン&1' in x['value'] for x in m[i,'pet_grooming']['fields']['provider'])
  else:assert any('株式会社ケン＆1の保管登録' in x['value'] for x in m[i,'pet_temporary_care']['fields']['provider'])
  verified[sid].update(store_id=i,host_source=host,verified_address=address,phone=phone)
  add(i,'pet_grooming','purchase_condition',sid,'当該店舗名・住所・窓口電話が一致するケン＆ワンの生体販売個別ページに、別料金の購入サポートパックのトリミング割引チケット掲載。購入特典の案内に限定し、通常の美容利用に生体購入必須とはしない。個店でのチケット利用対象・額・期限・受付・施術担当の同一性は未確認。','provider_policy_for_verified_store')
 hotel,t=source('ken_hotel',['お預かり中のトリミングも可能です。(別途予約)'])
 hd,_=source('ken_dir',['りんくう羽倉崎店','大阪府泉南郡田尻町嘉祥寺605-1','072-490-1539'])
 td,_=source('ken_trim_current',['りんくう羽倉崎店','大阪府泉南郡田尻町嘉祥寺605-1','072-490-1539'])
 assert any('保管登録事業者として株式会社ケン&1' in x['value'] for x in m['kohnan:100','pet_hotel']['fields']['provider'])
 verified[hotel].update(store_id='kohnan:100',hotel_directory=hd,trimming_directory=td)
 add('kohnan:100','pet_hotel','combination',hotel,'住所・ペット窓口電話が一致する提供者公式の宿泊・美容対応店舗両一覧に掲載。ケン＆ワンの共通ホテル案内は預かり中のトリミングも別途予約で対応。個店の同日受付・空き・料金は未確認。','provider_policy_for_verified_store')
 d['current_pet_booking_review']=dict(new_keys=sorted(new),priority_new_keys=sorted(new&priority),verified=verified,excluded=['旧mahalo系知立予約ページは中断・現行公式ディレクトリ外。2025年価格表は旧運営期のため現条件へ転用しない','東大阪菱江の生体販売電話が公式ペット窓口と不一致','明石二見・近江八幡の購入パックは現行保管登録Lovelyとの関係未確定','ホテル予約中断の258/279/282/348に通常オンライン手順を適用しない','短時間預かりへの宿泊予約フロー転用なし','予約数量から同時利用・収容能力を推定しない','登録事業者不一致の洲本・新居浜・上天神への共通併用転用なし'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

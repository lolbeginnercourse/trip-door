"""Individually identified reservation notes and shared day/overnight tariff conditions."""
import csv,hashlib,json,re,sys,unicodedata
from urllib.parse import urljoin
from pathlib import Path
from lxml import html
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='store_note_conditions_20261227'; PREFIX='snc66:'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
def main(base,baseline,directory):
 d=json.loads(FILE.read_text());old={tuple(k) for k in d.get('store_note_conditions_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(PREFIX)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 assert sha(baseline)=='234cd927504649b54cf6df91355abcb81d424289c4ecd939db1d6325d0e1d951'
 with baseline.open(encoding='utf-8-sig') as f:priority={(r['store_id'],r['service_id'],r['field']) for r in csv.DictReader(f)}
 dj=json.loads(directory.read_text(encoding='utf-8-sig'));mapping={int(s['store']):s for a in dj.values() for ss in a.values() for s in ss}
 new=set();verified={};seen={}
 def source(name,phrases):
  meta=json.loads((base/(name+'.json')).read_text());t=(base/(name+'.txt')).read_text()
  assert meta['status']==200 and sha(base/(name+'.html'))==meta['sha256'] and all(norm(x) in norm(t) for x in phrases),(name,phrases)
  sid=PREFIX+name
  if sid not in seen:
   s=dict(id=sid,url=meta['url'],title=meta['title'],sha256=meta['sha256'],checked_jst=meta['checked_jst'],retrieval='direct_official_public_page_reviewed')
   d['sources'].append(s);seen[sid]=s;verified[sid]=dict(hash=meta['sha256'],scope='direct_html')
  return sid,t
 def add(n,s,k,sid,v,scope):
  i='kohnan:'+str(n);key=(i,s,k);assert key in priority and (k in m[i,s]['unknown_fields'] or key in old),key
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=2 if sid.endswith('pdf') else None)],price_examples=[],status=STATUS));new.add(key)
 loc={338:('足立扇店','03-5691-5500','扇'),805:('松戸五香店','047-710-3377','五香'),807:('八王子高尾','042-669-0062','東浅川町'),239:('福知山店','0773-23-8123','駅前町'),389:('須磨インター店','078-754-6260','高倉台'),211:('小束山店','078-797-6788','多聞町'),309:('広島皆実町店','082-254-6800','皆実町')}
 def reconcile(n,phrases):
  name,phone,address=loc[n]
  host,t=source('host'+str(n),[name,phone,address,'ペットホテル'])
  sid,t=source('hotel'+str(n),[name,phone,address]+phrases)
  assert mapping[n]['hotel_reserve_url'].rstrip('/')==seen[sid]['url'].rstrip('/')
  verified[sid].update(store_id='kohnan:'+str(n),host_source=host,phone=phone,official_mapping_url=mapping[n]['hotel_reserve_url'])
  return sid,t
 scope='store_specific_provider_reviewed';hotel='pet_hotel';short='pet_temporary_care'
 sid,t=reconcile(338,['ご飯を日にち分（朝・夜）小分けにしてご持参ください','おやつ、おもちゃ、ベッドなどもお持ち込みいただけます','一時的に中断されています'])
 add(338,hotel,'carry_in',sid,'個店公式予約窓口の掲載条件では食事を日数分（朝・夜）小分けして持参し、おやつ・おもちゃ・ベッド等も任意持込可。オンライン予約は中断表示中で現行の店頭受付・食事管理は電話確認が必要。短時間預かりには適用を断定しない。',scope)
 sid,t=reconcile(805,['小動物、鳥類、爬虫類','中型大型犬（8キロ以上）の子は受け付けておりません'])
 add(805,hotel,'prohibited',sid,'当該個店のホテル予約窓口は小動物・鳥類・爬虫類、中型・大型犬（8kg以上）の受入不可を明記。猫、8kg未満の犬の全個体受入を保証しない。短時間預かりへの適用は別確認。',scope)
 sid,t=reconcile(807,['普段食べているごはん','マナーベルト(男の子)','お持ちいただくもの'])
 add(807,hotel,'carry_in',sid,'当該個店の宿泊案内で普段食べているごはんと男の子用マナーベルトを持参物に列挙。持参量・おもちゃや寝具の持込可否は未確認。短時間預かりに無条件転用しない。',scope)
 sid,t=reconcile(239,['営業時間外はスタッフは不在となります','小動物・アクアコーナーとは別会社'])
 add(239,hotel,'worker',sid,'犬猫部門の宿泊案内は営業時間外スタッフ不在と明記し、別会社である小動物・アクア部門と区別。営業時間内の人数や夜間の監視設備・緊急時の対応は別確認。',scope)
 sid,t=reconcile(389,['ホテル中のトリミング希望については、直接お電話にてお問い合わせ下さい'])
 add(389,hotel,'combination',sid,'個店のホテル予約窓口は預かり中のトリミング希望を直接電話で確認するよう案内。宿泊との併用を問い合わせる経路であり、同日施術・空き枠・料金は確約されない。',scope)
 def pdf(n,phrases):
  hs,_=reconcile(n,['ホテル価格表はこちら']);f=base/('hotel'+str(n)+'.pdf');t=(base/('hotel'+str(n)+'pdf.txt')).read_text()
  doc=html.fromstring((base/('hotel'+str(n)+'.html')).read_bytes());links=[urljoin(seen[hs]['url'],a.get('href')) for a in doc.xpath('//a[@href]') if '.pdf' in a.get('href','')]
  assert len(links)==1
  name,phone,_=loc[n];pages=t.split('\f');assert len(pages)>=2 and norm(phone) in norm(pages[0]) and norm(phone) in norm(pages[1]) and all(norm(x) in norm(pages[1]) for x in phrases)
  assert sha(f)==sha(Path('/tmp/pet-conditions')/('kohnan-'+str(n)+'-hotel-0.pdf'))
  sid=PREFIX+'hotel'+str(n)+'pdf';d['sources'].append(dict(id=sid,url=links[0],title=f'{name} 公式ホテル料金表',sha256=sha(f),checked_jst='2026-12-27',retrieval='direct_official_linked_pdf_reviewed'))
  verified[sid]=dict(hash=sha(f),scope='direct_linked_pdf',store_id='kohnan:'+str(n),phone=phone,linked_page=hs,source_page=2)
  return sid
 sid=pdf(239,['福知山店','トリミングをご希望のお客様はご予約時にお申し付けください','7泊8日以上ご利用の場合は10％OFF'])
 add(239,hotel,'combination',sid,'公式個店料金表はトリミングを希望する場合に宿泊予約時の申し出を案内。実際の施術予約・料金・同日実施は個別確認。',scope)
 add(239,hotel,'quantities',sid,'個店公式料金表は2日以降も1泊分と同額、7泊8日以上で10%割引の利用区分を掲載。最大連泊数・長期の空室・繁忙期に割引適用されるかは未確認。',scope)
 sid=pdf(211,['小束山店','1日料金(税込)','1時間預かり(税込)','最終ワクチン終了後2週間以上経過していなければお預かりすることはできません'])
 add(211,short,'prohibited',sid,'時間預かりと日帰りの両料金を同一ページに示す公式個店案内では、仔犬・子猫は最終ワクチン後2週間以上経過していない場合は預かり不可。短時間料金欄で大型犬・猫は取扱なしと明示。その他の個別条件・適用は店舗確認。',scope)
 sid=pdf(309,['1泊2日（税込）','1時間預かり（税込）','お預かり時、下記の理由によりお断りする場合がございます','生後120日以内','生後10歳以上','投薬中'])
 add(309,short,'prohibited',sid,'宿泊と1時間預かりを同一表に掲載した個店案内の預かり共通注意事項では、生後120日以内・ワクチン未接種、10歳以上、持病・治療・投薬中、凶暴・極端に怖がる場合等は断られる場合あり。絶対の一律禁止や短時間での例外なしとは断定しない。',scope)
 d['store_note_conditions_review']=dict(new_keys=sorted(new),priority_new_keys=sorted(new&priority),verified=verified,excluded=['宿泊専用の食事・散歩・寝具条件を短時間預かりへ転用しない','受付終了の2013年上尾陶房募集は現在持込可の根拠にしない','円山陶房本店の持込焼成をクレイスペース各店に転用しない','写真機のグレイスアイ公開MAP228地点・ID VOX一覧・周辺写真機を同一店舗と誤認しない','一般表札・時計・古紙・工作室の共通案内と他店の実例を個店に転用しない'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

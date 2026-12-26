"""Recheck individual official service cards; identify actual branch offerings, not vehicle guarantees."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='vehicle_branch_20261226';EXACT='store_specific';COMMON='chain_policy_for_listed_service';PROVIDER='store_specific_provider_reviewed'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('vbranch:')]
 sources={s['id']:s for s in d['sources']}
 stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or ''))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k):
  m=json.loads((src/(k+'.json')).read_text());p=src/(k+'.html')
  assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256'],k
  sid='vbranch:'+k
  if sid not in sources:
   sources[sid]=dict(id=sid,url=m['url'],title=m['title'],checked_jst=m['checked_jst'][:10],sha256=m['sha256'],retrieval='direct_official_public_page_reviewed');d['sources'].append(sources[sid])
  return sid
 def add(i,svc,sid,fields,scope=EXACT):
  assert (i,svc) in matrix and sid in sources,(i,svc)
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=None,source_page=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 guide=source('k_service');wood=source('k_wood')
 assert 'ホームセンターコーナンやコーナンPROでは' in txt('k_service') and 'ご提供しているサービスは店舗によって異なります' in txt('k_service')
 assert '配送区域、配送料金については、各店舗へお問い合わせください' in txt('k_service') and '店舗でご購入の家具をご自宅まで配送し、お客様に代わって組み立てます' in txt('k_service')
 assert 'レジのスタッフに木材カットサービスを利用することを伝えておくとスムーズ' in txt('k_wood')
 rules={'truck_rental':None,'wood_cut':'木材カット','steel_cut':'鋼材カット','product_delivery':'商品配送サービス','furniture_assembly_delivery':'家具組立配送'}
 review={k:[] for k in rules};cards={}
 for (i,svc),r in matrix.items():
  if not i.startswith('kohnan:') or svc not in rules:continue
  st=stores[i]; k='k_'+i.split(':')[-1]
  if k not in cards:
   sid=source(k);m=sources[sid];assert m['url']==st['source_url'],(i,m['url'],st['source_url'])
   tree=html.parse(str(src/(k+'.html')))
   assert norm(st['official_name']) in {norm(el.text_content()) for el in tree.xpath('//h1|//h2')},(i,st['official_name'])
   phones=tree.xpath('//a[starts-with(@href,"tel:")]/@href');assert len(phones)>=1,i
   tel=phones[0][4:];assert re.fullmatch(r'[0-9-]+',tel),tel
   entries={norm(el.text_content()):el.text_content().strip() for el in tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," details-call ")]//span[contains(@class,"font-weight-bold")]')}
   cards[k]=(sid,tel,entries)
  sid,tel,entries=cards[k]
  expected={norm(e['raw_name']) for e in st['listings'][svc]['evidence']}
  if svc=='truck_rental':
   current={label for label in entries if 'トラック貸出' in label}
   assert current==expected,(i,current,expected)
   raw='・'.join(entries[n] for n in sorted(current))
   if 'equipment' in r['unknown_fields']:
    add(i,svc,sid,{'equipment':'当店公式サービス欄の車種表示：'+raw+'。個別車両の最大積載量・荷台寸法・AT/MT・保有台数・当日の空きは未確認。'})
   scope_note='。1.5t貸出は隣接PRO店依頼時のみ（公式個店注記）' if i=='kohnan:100' else ''
   if 'provider' in r['unknown_fields']:
    add(i,svc,sid,{'provider':st['official_name']+'の公式貸出サービス掲載（'+raw+'）。店舗問い合わせ '+tel+scope_note+'。車両所有者・貸出契約主体の詳細・担当者は未確認。'})
  else:
   assert norm(rules[svc]) in entries and norm(rules[svc]) in expected,(i,svc,entries)
   if 'provider' in r['unknown_fields']:
    if svc=='wood_cut':
     add(i,svc,sid,{'provider':st['official_name']+'の公式木材カットサービス掲載。店舗問い合わせ '+tel+'。'})
     add(i,svc,wood,{'provider':'コーナン公式木材カット案内では購入後レジスタッフ、店頭受取の場合はサービスカウンタースタッフが受付し、加工室のスタッフが切断。個店の担当者・外部委託は未確認。'},COMMON)
    elif svc=='steel_cut':
     add(i,svc,sid,{'provider':st['official_name']+'の公式鋼材カットサービス掲載。店舗問い合わせ '+tel+'。実際の加工担当者・委託先・使用機材は未確認。'})
    elif svc=='product_delivery':
     add(i,svc,sid,{'provider':st['official_name']+'の公式商品配送サービス掲載。店舗問い合わせ '+tel+'。実際の配送会社・運送契約主体は未確認。'})
     add(i,svc,guide,{'provider':'コーナン公式案内では配送区域・配送料金は各提供店舗への問い合わせと明示。'},COMMON)
    elif svc=='furniture_assembly_delivery':
     add(i,svc,sid,{'provider':st['official_name']+'の公式家具組立配送サービス掲載。店舗問い合わせ '+tel+'。個別の配送業者・組立担当者・委託契約は未確認。'})
  review[svc].append(i)
 # Independent official pet provider confirms this individual location, exact service and phone.
 pet=source('pet227');host=source('k_227')
 assert '〇サービス内容：トリミング・ペットホテル・セルフウォッシュ' in txt('pet227')
 assert '茅ヶ崎中央53-1' in norm(txt('pet227')) and '045-947-0919' in txt('pet227') and '045-947-0919' in txt('k_227')
 assert '10:00～20:00' in txt('pet227') and '床を歩かせずに' in txt('pet227')
 add('kohnan:227','pet_self_wash',pet,{'provider':'ペットショッププチマリア横浜港北センター南店（コーナン店内ペットプラザ）。個店公式にセルフウォッシュを明記。045-947-0919。','service_hours':'提供者公式店舗営業時間10:00～20:00。コーナン公式は月～土10:00～20:00、日祝9:00～20:00と掲載。日祝の9時台およびセルフウォッシュ最終受付は未確認。','procedure':'個店の犬猫窓口045-947-0919へ受付方法・料金・利用枠を確認。電話予約が必須かは未確認。','prohibited':'コーナン店内で犬猫を床に歩かせず、専用カートまたは抱っこで来店するよう提供者が案内。洗浄室固有の禁止事項は未確認。'},PROVIDER)
 assert [len(review[k]) for k in rules]==[104,98,14,103,55],{k:len(v) for k,v in review.items()}
 d['vehicle_branch_review']={'exact_store_cards':len(cards),'service_rows':review,'pet_provider_id':'kohnan:227'}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('review',len(cards),{k:len(v) for k,v in review.items()})
if __name__=='__main__':main(Path(sys.argv[1]))

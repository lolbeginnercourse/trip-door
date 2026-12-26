"""Evidence for helper/installation offerings and verified DIY-reform rental route."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='installation_diy_20261226'
DIRECT='store_specific_official_directory'
LIMITED='chain_policy_for_listed_service'
PROVIDER='provider_policy_for_verified_store'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[r for r in d['sources'] if not r['id'].startswith('inst:')]
 p=read_purpose(ROOT);matrix={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
 stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 sources=set()
 def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s or ''))
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,ext='html',title=None):
  sid='inst:'+k
  if sid in sources:return sid
  meta=json.loads((src/(k+'.json')).read_text());raw=(src/(k+'.'+ext)).read_bytes()
  assert meta['status']==200 and meta['sha256']==hashlib.sha256(raw).hexdigest()
  d['sources'].append({'id':sid,'url':meta['url'],'title':title or meta.get('title',k),'sha256':meta['sha256'],'checked_jst':meta['checked_jst'][:10],'retrieval':'direct_official_pdf_reviewed' if ext=='pdf' else 'direct_official_public_page_reviewed'})
  sources.add(sid);return sid
 def add(i,svc,sid,fields,scope=LIMITED,page=None):
  assert (i,svc) in matrix
  d['records'].append({'store_id':i,'service_id':svc,'source_id':sid,'fields':[{'field':k,'value':v,'scope':scope,'source_id':sid,'source_line':None,'source_page':page} for k,v in fields.items()],'price_examples':[],'status':STATUS})
 def directory(tag,i):
  s=stores[i]
  for path in sorted(src.glob(tag+'_dir_'+s['prefecture_code']+'*.html')):
   h=html.parse(str(path))
   if any(a.get('href')=='/shop/detail/'+i.split(':')[1]+'.html' and norm(a.text_content())==norm(s['official_name']) for a in h.xpath('//a[@href]')):
    text=txt(path.stem)
    assert ('住まいるヘルパー' if tag=='helper' else 'DIYリフォーム') in text
    return source(path.stem,title='DCM公式'+('住まいるヘルパー' if tag=='helper' else 'DIYリフォーム')+'対象店舗検索')
  raise AssertionError((tag,i))
 # Exact directory plus current official service business/limited appliance menu.
 menu=source('helper_menu')
 appliance=source('helper_appliance')
 ir=source('d_ir','pdf','DCMホールディングス統合報告書2026 成長ドライバーの強化')
 partner=source('helper_partner')
 assert 'DCMでご購入いただいた商品の取付・交換工事を承っています' in txt('helper_menu')
 assert '対応可能かの返答は担当者より2～3日かかります' in txt('helper_appliance')
 assert all(x in txt('helper_appliance') for x in ('テレビの配送・設置','冷蔵庫の配送・設置','洗濯機の配送・設置','電子レンジの配送・設置'))
 assert '住まいるヘルパー事業の社内職人を育成・増員' in txt('d_ir') and 'ＤＣＭ各店舗から依頼のあった各種工事' in txt('helper_partner')
 helper_ids=[];delivery_ids=[]
 for i,s in stores.items():
  if (i,'living_support') not in matrix:continue
  sid=directory('helper',i);helper_ids.append(i)
  add(i,'living_support',sid,{'provider':'DCM公式住まいるヘルパー対象店舗検索で当店名・店舗コードを照合。購入商品の取付交換の相談窓口。実際の訪問施工者・担当企業は工種・地域別に確認。'},DIRECT)
  add(i,'living_support',ir,{'provider':'2026統合報告書では住まいるヘルパー事業の社内職人を育成・増員し、簡易施工や軽作業の内製を順次拡大と記載。個店の配置人数や内製/外注は未確定。'},LIMITED,page=5)
  add(i,'living_support',appliance,{'same_day':'住まいるヘルパーの家電製品メニューには対応可否の返答に担当者より2～3日かかると記載。工事完了日ではなく回答の目安で、店頭の当日施工可否は未確認。'},LIMITED)
  if (i,'product_delivery') in matrix:
   delivery_ids.append(i)
   add(i,'product_delivery',appliance,{'provider':'当店で別途掲載のある住まいるヘルパーに、テレビ・冷蔵庫・洗濯機・電子レンジの配送設置メニューがある。一般商品配送とは別の限定的な配送設置経路であり、配送担当企業・個店実施条件は未確認。','same_day':'住まいるヘルパーの家電配送設置メニューの共通案内では対応可否の返答に2～3日。一般配送の日程・同日配達、家電の作業完了時刻を意味しない。'},LIMITED)
 assert len(helper_ids)==42 and len(delivery_ids)==41
 # The specialized rental is for people who received DIY reform consultation, not all rental.
 diy=source('helper_diy')
 dt=txt('helper_diy')
 assert 'DIYリフォーム相談を受けられた方へのサービスとしてお試しになりたい電動工具をレンタル' in dt and 'ご購入前にご自身で使用できるか確認' in dt and '2泊3日 600円' in dt
 diy_ids=[]
 for i,s in stores.items():
  if (i,'tool_rental') not in matrix or s['chain_key']!='dcm' or not any('DIYリフォーム' in str(e) for e in s['listings'].values()):continue
  sid=directory('diy',i);diy_ids.append(i)
  add(i,'tool_rental',sid,{'provider':'DCM公式DIYリフォーム対象店舗検索で当店・店舗コード一致。DIYリフォーム相談者の試用目的レンタル窓口（一般工具レンタルとは対象条件を区別）。'},DIRECT)
  add(i,'tool_rental',diy,{'purchase_condition':'DIYリフォーム相談を受けた方向けの電動工具レンタルは購入前の試用にも利用する案内。一般レンタルに事前購入不要と一律断定しない。','combination':'DIYリフォーム相談→試用目的の電動工具レンタル（掲載2泊3日600円、税区分の明示なし）。工具種・予約枠・一般レンタルとの適用を店頭確認。'},LIMITED)
 assert len(diy_ids)==16
 # The furniture delivery/assembly and convenience support are separate store programs.
 k=source('k_service');c=source('k_conven')
 assert '店舗でご購入の家具をご自宅まで配送し、お客様に代わって組み立てます' in txt('k_service')
 assert '担当エリアのスタッフより施工日のご確認' in txt('k_conven') and '受け付けは店内サービスカウンターにて' in txt('k_conven')
 furniture=[];convenience=[]
 for i,s in stores.items():
  if (i,'furniture_assembly_delivery') in matrix:
   furniture.append(i)
   add(i,'furniture_assembly_delivery',k,{'carry_in':'公式家具組立配送は店舗で購入した家具を自宅に届けて組み立てるサービス。持込のみ・他店購入家具の組立可否は案内範囲外で未確認。コンビニサポートの料金・受付ルールは転用しない。'},LIMITED)
  if (i,'convenience_support') in matrix:
   convenience.append(i)
   add(i,'convenience_support',c,{'provider':'コーナン公式コンビニサポートは当店サービスカウンターで受注、担当エリアのスタッフから施工日の電話確認。実際の施工担当法人・訪問区域は個別問い合わせ。家具組立配送・一般リフォームとは別。'},LIMITED)
 assert len(furniture)==55 and len(convenience)==47
 # Municipality specifically confirms the Miyamae provider, not all welfare shops.
 wa=source('welfare_asahikawa','pdf','旭川市 令和8年12月 福祉用具購入費受領委任払制度取扱い登録事業者一覧')
 wg=source('asahikawa_care')
 guide=source('welfare_asahikawa_guide','pdf','旭川市 福祉用具購入費受領委任払制度取扱いの説明書')
 assert '0172908022' in txt('welfare_asahikawa') and 'ＤＣＭ宮前店' in txt('welfare_asahikawa') and '0166-39-1727' in txt('welfare_asahikawa')
 assert '(R8.12)福祉用具購入費受領委任払制度取扱い登録事業者一覧' in txt('asahikawa_care')
 assert '委任状' in txt('welfare_asahikawa_guide') and '被保険者との合意のもと' in txt('welfare_asahikawa_guide')
 assert '購入前に担当の介護支援専門員' in txt('asahikawa_care')
 i='dcm:03_3009'
 add(i,'welfare_support_department',wa,{'provider':'旭川市令和8年12月の受領委任払取扱い登録事業者一覧2ページ（事業所番号0172908022、住所・電話0166-39-1727一致、令和3年3月1日登録、介護予防○）。市制度としての取扱い確認で、個人の給付決定は別。'},DIRECT,page=2)
 add(i,'welfare_support_department',wg,{'purchase_condition':'旭川市の福祉用具購入費受領委任払は要介護等認定の在宅利用者・対象品目・登録事業者購入が条件。購入前に担当ケアマネジャーまたは市へ相談。個々の対象・上限は市・店舗確認。一般販売の制限ではない。','fee_scope':'旭川市受領委任払では自己負担1～3割を事業者へ支払い、市が残りを事業者に給付。上限等により負担が増える場合。'},PROVIDER)
 add(i,'welfare_support_department',guide,{'bring_items':'旭川市の受領委任払を選ぶ場合、被保険者と販売事業者が合意し委任状で受領権を委任。市提出には本人名義の領収証、商品カタログ等と申請書が必要。通常購入・初回相談の必須持参物ではない。'},PROVIDER,page=1)
 d['installation_diy_review']={'helper_ids':helper_ids,'appliance_delivery_ids':delivery_ids,'diy_rental_ids':diy_ids,'k_furniture_ids':furniture,'k_convenience_ids':convenience,'municipal_pay_store':'dcm:03_3009'}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print({k:len(v) if isinstance(v,list) else v for k,v in d['installation_diy_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]))

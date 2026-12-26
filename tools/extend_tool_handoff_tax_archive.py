"""Explicit tool handoff routes, dated DIY field interviews and local tax-free history.

Do not treat general shop hours as service hours or historical conditions as current.
"""
import hashlib,json,sys,re,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
P='tha:'; STATUS='tool_handoff_tax_archive_20261226'
COMMON='chain_policy_for_listed_service'; HIST='dated_store_official_reference'; EXT='third_party_store_reference_not_official'; GOV='national_policy_not_store_confirmed'
def main(src):
 d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 sources={s['id']:s for s in d['sources']};stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
 matrix={(r['store_id'],r['service_id']):r for r in read_purpose(ROOT)['condition_matrix']}
 def txt(k):return (src/(k+'.txt')).read_text()
 def source(k,kind='direct_official_public_page_reviewed',ext='html'):
  sid=P+k
  if sid not in sources:
   m=json.loads((src/(k+'.json')).read_text());raw=(src/(k+'.'+ext)).read_bytes();assert m['status']==200 and hashlib.sha256(raw).hexdigest()==m['sha256'],k
   v={'id':sid,'url':m['url'],'title':m['title'],'sha256':m['sha256'],'checked_jst':m['checked_jst'][:10],'retrieval':kind};d['sources'].append(v);sources[sid]=v
  return sid
 def add(i,svc,sid,fields,scope,page=None):
  assert (i,svc) in matrix and sid in sources
  d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_page=page,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
 assert '家で作業したい場合は有料での貸し出し' in txt('k_wood')
 assert 'サービスカウンターにお申し付けください' in txt('k_rental') and '返却時に追加料金' in txt('k_rental')
 assert 'お店のサービスカウンターまたはDIYリフォームカウンターにお申し付けください' in txt('d_rental') and '貸し出し期間は2泊3日' in txt('d_rental')
 kwood=source('k_wood');kr=source('k_rental');dr=source('d_rental')
 tool_ids={'kohnan':[],'dcm':[]}
 for (i,svc),r in matrix.items():
  if svc!='tool_rental':continue
  assert 'tool_rental' in stores[i]['listings']
  if r['chain']=='kohnan':
   assert stores[i]['official_name'].startswith('コーナン '),i
   add(i,svc,kwood,{'delivery':'公式DIY案内では、自宅作業用に有料貸出を用意。店頭で工具を借りる経路で、店内無料工具とは別。配送・他店返却は明示なし。'},COMMON)
  else:
   assert r['chain']=='dcm'
   add(i,svc,dr,{'delivery':'公式の店頭カウンター申込による電動工具本体の2泊3日貸出。自宅への配送・返却場所・郵送返却は公表案内で未確認。'},COMMON)
  tool_ids[r['chain']].append(i)
 assert len(tool_ids['kohnan'])==99 and len(tool_ids['dcm'])==43
 # Historical first-hand railway media article: only four explicitly named stores,
 # and current listed workrooms. It is not current operating policy.
 t=txt('enkachi')
 assert '22.02.04' in t and 'コーナン本山店の店長さん・主任さんにOKをいただき、取材しました' in t
 assert '基本的に各店舗の営業時間内であれば、時間制限なく使用できます' in t and 'レンタル軽トラック＝1時間半まで無料' in t
 e=source('enkachi',kind='direct_railway_media_dated_store_interview_reviewed')
 four={'kohnan:89':'ハーバーランド店','kohnan:52':'灘大石川店','kohnan:345':'本山店','kohnan:183':'西宮今津店'}
 for i,n in four.items():
  assert '・'+n in t and n in stores[i]['official_name']
  assert 'self_workshop' in stores[i]['listings'] and 'truck_rental' in stores[i]['listings']
  add(i,'self_workshop',e,{'service_hours':'2022/2/4阪神沿線取材では掲載4店の工作室は通常営業時間内と紹介。現行の工作室受付時刻・休止日・利用枠は個店確認。','quantities':'2022/2/4外部取材の案内例では原則時間制限なし。現在の時間上限・同時利用人数・台数は未確認。'},EXT)
  add(i,'truck_rental',e,{'combination':'2022/2/4の沿線4店紹介では、工作用購入材や制作物の持帰り手段として90分の軽トラックと有料配送を比較。現行の同時利用・自作品の積載・受付は未確認。'},EXT)
 add('kohnan:345','self_workshop',e,{'procedure':'2022/2/4本山店取材で免責事項の確認、インフォメーションカウンターで住所・氏名・電話・借りたい工具を申告する手順を紹介。現在の書類・受付とは限らない。'},EXT)
 # Historical press release under exact local service; corroborate by corporate history and IR.
 assert '消費税免税サービスを開始（「コーナンハーバーランド店」）' in txt('k_history')
 assert '銀聯カード対応レジ、免税カウンターを導入' in txt('harbor_press') and '兵庫県神戸市中央区弁天町 1 番 3 号' in txt('harbor_press')
 assert 'ハーバーランド店' in txt('harbor_ir') and '消費税免税サービスを開始致しました' in txt('harbor_ir')
 press=source('harbor_press','direct_issuer_disclosure_pdf_archived_reviewed','pdf')
 his=source('k_history'); ir=source('harbor_ir','direct_official_ir_pdf_reviewed','pdf')
 add('kohnan:89','tax_free_service',press,{'equipment':'2015/9/1発表でハーバーランド店に免税カウンター・銀聯カード対応レジを導入と記載。2026年11月の新制度対応設備、現存・受付場所・返金手段は未確認。','provider':'2015年9月の提供開始はコーナン商事株式会社が発表（当該店名・住所一致）。現行リファンドの委託業者・返金主体の具体運用は未確認。'},HIST,1)
 add('kohnan:89','tax_free_service',his,{'provider':'コーナン商事の公式沿革にも2015年度のハーバーランド店での免税サービス開始を掲載。現在の委託先は未確認。'},HIST)
 add('kohnan:89','tax_free_service',ir,{'provider':'第39期中間報告書の2015年9月開始記録を照合。税制改正以前の記録。'},HIST,4)
 # Country-wide departure workflow, not store-level kiosk hardware.
 t=txt('tax_travel')
 assert '免税手続用の端末' in t and 'Visit Japan Web' in t and '日本人は利用することができません' in t and '成田、羽田、関西、中部、福岡、新千歳、那覇' in t
 tax=source('tax_travel')
 taxids=[]
 for (i,svc),r in matrix.items():
  if svc!='tax_free_service':continue
  add(i,svc,tax,{'procedure':'出国時の国制度：購入90日以内、手荷物預入前に最終出国空海港で旅券提示・税関確認。成田等7空港では専用無線LAN内、短期滞在・外交・公用の在留資格に限りVisit Japan Webによる代替可（日本人不可）。店舗内の端末・返金方法とは別。'},GOV)
  taxids.append(i)
 assert len(taxids)==14
 assert '電動工具は、ご自宅でご使用いただけるレンタルサ' in txt('ebisu_rental')
 eb=source('ebisu_rental','direct_official_store_release_pdf_reviewed','pdf')
 add('dcm:03_6101','tool_rental',eb,{'delivery':'2024/7/24の公式恵比寿店発表は電動工具（ドリル・インパクト・ジグソー・サンダー）を自宅で使用する貸出を明示。現行の具体機種・受渡/返却窓口・宅配は未確認。'},HIST,2)
 # Hand-reviewed historical floor guide, PDF metadata creation date 2018-10-17. It depicts roles, not current exact machines.
 assert 'みなみ野1-3-1' in txt('minamino_live') and '042-632-6868' in txt('minamino_live') and '木材カット' in txt('minamino_live')
 src_floor=source('minamino_floor','direct_official_map_pdf_visually_reviewed','pdf');live=source('minamino_live')
 add('dcm:03_3206','wood_cut',src_floor,{'procedure':'2018年10月作成の旧DCMホーマック八王子みなみ野店公式フロア図（八王子市みなみ野1-3-1、042-632-6868、現行公式と住所・電話照合）に、マイスター工房でスタッフが木材を希望の長さに切る案内。現在の加工寸法・受付手順・配置は未確認。'},HIST,1)
 d['tool_handoff_tax_archive_review']={'tool_store_ids':tool_ids,'tool_policy_source_ids':[kwood,kr,dr],'historic_railway_stores':four,'tax_store_ids':taxids,'harbor_archive_sources':[press,his,ir],'minamino_map_source_id':src_floor,'minamino_current_store_source_id':live,'ebisu_home_rental_source_id':eb}
 FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
 print('tool handoff', {k:len(v) for k,v in tool_ids.items()},'historical four',len(four),'tax',len(taxids))
if __name__=='__main__':main(Path(sys.argv[1]))

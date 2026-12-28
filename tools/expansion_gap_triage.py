"""Triage unresolved expansion records without altering their confirmation state.
Priority is a research planning estimate, not a statement of actual availability.
A: identifiable official store/tenant/category lead likely to contain this field.
B1: common official service or tariff/terms lead, scope-limited.
B2: new source search needed; likelihood uncertain.
C: individual operational or not normally published; defer, do not mark verified.
"""
from collections import Counter,defaultdict
import argparse,csv,json
from pathlib import Path
from tools.expansion_research import load,validate,stats
PRIORITIES=('A','B1','B2','C')
CSV_FIELDS=('kind','chain','store_id','store','service_id','service','field','priority','reason','official_store_url','listing_source_id')
def write_csv(path, rows):
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=CSV_FIELDS);w.writeheader();w.writerows(rows)
# Known source routes, not claims about what these sources will say.
DETAIL_LABELS={
 'kinkos':{'パネル印刷','チラシ・フライヤー印刷','名刺印刷・名刺コピー','製本と本文プリント','コピー＆プリント（フルサービス）','作業台・お打合せスペース','ブック型図面のデータ化','「宅配受付サービス」','Tシャツプリント','セルフポスター印刷（セルフ大判出力）','データ復旧','【一部店舗限定】耐水紙ポスター印刷','【一部店舗限定】ファブリックポスター印刷'},
 'cainz':{'工具レンタル','セルフレーザー加工','セルフウォッシュ','トリミング','ペットホテル','ドッグラン','スマートドッグラン（オンライン予約）','ワークショップ','カルチャー教室','TSマーク発行','リフォーム相談（来店予約）','スマイルサービス（くらしの『お困りごと』解決）'},
 'magic':{'制服リメイク','きものリメイクセット','ネーム刺繍','ワンポイント刺繍','オーダー（着物）','ランドセルリメイク','バッグ修理','バッグクレンジング＆ケア','洋服のお直し','ペット服'},
 'kitamura':{'写真プリント','カメラ修理受付','写真のデータ化','カメラセンサークリーニング','オーダーメイド額縁','フォトギャラリー','セルフ写真館','スタジオマリオ','ポートレートスタジオ','北村写真スタジオ by MERCI','写真展ギャラリー','写真スタジオ','写真プリント加工'},
 'petemo':{'動物病院','動物医療センター','犬用リハビリ・運動プール','犬のしつけ教室','屋内ドッグラン','屋外ドッグラン','保護猫譲渡窓口','しつけ教室','ドッグラン','犬の保育園','お泊まりトレーニング','夜間救急医療','保護犬・猫の譲渡','ふれあい教室'},
 'minit':{'靴底の修理','靴上部の修理','靴のフィッティング','靴のカラーリング','スニーカー靴底の修理','スニーカー上部の修理','スニーカーのカラーリング','プレミアム靴磨き','ブーツ磨き','おまかせ靴磨き','鏡面磨き（オプション）','クイック泡クレンジング','ハンドル・持ち手の修理','金具・破れの修理','バッグ表面の修理','バッグ内側の修理','腕時計の電池交換','腕時計のベルト','金属製ベルトのコマ詰め','時計のクイック磨き','折りたたみ傘','長傘','住居・事務所・店舗の合鍵','自転車の合鍵','車・バイクの合鍵','認印','法人印','ゴム印','シャチハタ浸透印','杖先の修理','杖の販売','印鑑作製'}
}
PRIORITY_FIELDS={'fee','fee_scope','quantities','carry_in','bring_items','prohibited','eligible_user','reservation','procedure','purchase_condition','delivery','worker'}
A_FIELDS={'fee','fee_scope','quantities','carry_in','bring_items','prohibited','reservation','procedure','service_hours','same_day'}
HARD_GENERAL={'combination'}
def classify_service(s,z,f):
 chain=s['chain_key'];label=z['label'];id=z['service_id']
 if f in HARD_GENERAL:return 'C','複数サービスの同日併用・割引の適用等は公開条件が少なく、個別確認が必要になりやすい'
 if chain=='minit' and (id.startswith('suitcase_') or id in {'siffler_wheel','insurance_estimate'}):
  if f in {'equipment','service_hours','purchase_condition','provider','eligible_user','reservation','combination'}:
   return 'C','既に確認した専門窓口・メーカー案内に個店機材、サービス専用時間、受付資格・購入条件等の明示が不足。項目自体が不適用の可能性もある'
  if f in {'same_day','fee','fee_scope','quantities','delivery','bring_items','procedure','worker','prohibited','carry_in'}:
   return 'B2','メーカー・部品別の追加資料を探せるが、既に共通修理FAQ・料金表を確認済み。個別修理の可否と価格は現物確認が必要'
 if chain=='hands' and f in A_FIELDS:
  return 'A','店舗のサービスカテゴリ個別ページから受付窓口・料金・納期・加工条件を抽出できる可能性'
 if chain=='petemo':
  if label=='グルーミング' and s['store_id'] in {'petemo:takamatsu','petemo:niihama'} and f in A_FIELDS:
   return 'A','店舗専用料金表が直営URLにないため、個店のテナント提供者・予約ページを特定して適用条件を調べる'
  if label in DETAIL_LABELS[chain] and f in A_FIELDS:
   return 'A','店舗・施設固有のしつけ・医療・ドッグラン・譲渡案内、予約規約を調べる'
  if label in {'グルーミング','ペットホテル'}:
   if f in {'same_day','equipment','purchase_condition','combination','provider','service_hours'}:return 'C','既に個店料金・予約案内あり。空き、機器、特定日、受付窓口の詳細は現地確認が必要になりやすい'
   return 'B2','直営・テナントや対象動物で異なる。店舗規約や申込案内の追加検索が必要'
 if chain=='cainz':
  if label in DETAIL_LABELS[chain] and f in A_FIELDS:
   return 'A','個店予約ページ、工具の機種別枠・PETS ONE・工房・提供者詳細の公式案内が調査先'
  if f in PRIORITY_FIELDS: return 'B1','ブランドのサービス固有FAQ・利用規約に条件が記載される可能性。個店適用は区別'
 if chain=='kinkos':
  if label.startswith('【') and f in A_FIELDS:return 'A','個店お知らせの現行案内・料金表を調査'
  if label in DETAIL_LABELS[chain] and f in PRIORITY_FIELDS:return 'B1','公式サービスの料金・データ形式・納期等の共通案内を先に確認'
  if f in PRIORITY_FIELDS and label not in {'セルフPCレンタル','セルフコピー','セルフUSBプリント','セルフラミネート（パウチ）加工','PDF化・スキャニング','ポスター印刷','セルフ大判白黒コピー'}:
   return 'B1','公式印刷・加工メニュー別FAQ・料金・データ形式を調査'
 if chain=='kitamura':
  if label in DETAIL_LABELS[chain] and f in A_FIELDS:return 'A','個店サービス欄・新コンセプト限定機能に対応する料金・申込ページを調査'
 if chain=='magic':
  if label in DETAIL_LABELS[chain] and f in PRIORITY_FIELDS:return 'B1','サービス固有の公式料金・加工例・2026年12月改定後の条件・個店告知を探す'
  if f in {'service_hours','same_day','equipment','provider','reservation'}:return 'C','現物を見ての見積り・店舗/加工センター対応など、個店の受付・加工実施時間・設備等は公開しない場合が多い'
 if label in DETAIL_LABELS.get(chain,set()) and f in PRIORITY_FIELDS:return 'B1','公式サービス詳細または提供者の料金・利用条件・規約を追加確認'
 if f in {'provider','equipment','service_hours','combination'}:
  return 'C','実作業提供者・個別機器・サービス受付時刻の固有情報が公開されていない可能性が高く、店舗照会が必要になりやすい'
 if f=='same_day':return 'C','個別サービスの当日可否は在庫・混雑・状態・予約枠で変動。一般営業時間からは推測不可'
 if f in {'purchase_condition','delivery','reservation'} and chain=='minit':return 'C','該当性も含めて個別受付条件の根拠が不足。推測による該当なしや可否設定はしない'
 return 'B2','追加の公式FAQ・規約・提供者情報の探索が必要。公開情報で確認できるかは未確定'
def classify_facility(s,f,byfield):
 if f in {'contact','opening_hours','payment','equipment_list','restrictions'}:
  return 'A','個別店舗公式・商業施設のページで基本情報や設備、営業条件を照合'
 if f=='combination':return 'C','サービスの同時利用や割引の併用は個々の条件確認が必要'
 mapping={'eligible_user':'eligible_user','membership':'eligible_user','reservation':'reservation','same_day':'same_day','carry_in':'carry_in','prohibited':'prohibited','self_service':'worker','staff_service':'worker','fee':'fee','service_hours':'service_hours','duration':'quantities','quantity':'quantities','delivery':'delivery'}
 ff=mapping.get(f)
 if ff:
  ps=byfield.get(ff,[])
  if ps:
   p=min(ps,key=PRIORITIES.index)
   return p,'サービス別の根拠を優先し、同一店舗の集約項目には根拠の適用範囲を保持する'
 return 'B2','個店公式・提供者情報を探索。項目に該当するサービスの有無を確認'
def triage(d):
 validate(d);rows=[]
 for s in d['stores']:
  byfield=defaultdict(list)
  official=s['fields']['official_url']['value']
  for z in s['services'].values():
   for f,v in z['conditions'].items():
    if v['status']!='根拠不足':continue
    p,r=classify_service(s,z,f);byfield[f].append(p)
    rows.append(dict(kind='service',chain=s['chain_key'],store_id=s['store_id'],store=s['official_name'],service_id=z['service_id'],service=z['label'],field=f,priority=p,reason=r,official_store_url=official,listing_source_id=z['listing']['source_id']))
  for f,v in s['fields'].items():
   if v['status']!='根拠不足':continue
   p,r=classify_facility(s,f,byfield)
   rows.append(dict(kind='facility',chain=s['chain_key'],store_id=s['store_id'],store=s['official_name'],service_id='',service='',field=f,priority=p,reason=r,official_store_url=official,listing_source_id=''))
 assert len(set((r['kind'],r['store_id'],r['service_id'],r['field']) for r in rows))==len(rows)
 counts=stats(d)
 assert sum(r['kind']=='service' for r in rows)==counts['conditions']['根拠不足']
 assert sum(r['kind']=='facility' for r in rows)==counts['facility']['根拠不足']
 return sorted(rows,key=lambda r:(PRIORITIES.index(r['priority']),r['chain'],r['store_id'],r['service_id'],r['field']))
def summaries(rows):
 result={}
 for kind in ('service','facility'):
  group=[r for r in rows if r['kind']==kind];bychain=defaultdict(Counter);byfield=defaultdict(Counter)
  for r in group:bychain[r['chain']][r['priority']]+=1;byfield[r['field']][r['priority']]+=1
  result[kind]={'total':len(group),'priority':dict(Counter(r['priority'] for r in group)),'chain':{k:dict(v) for k,v in bychain.items()},'field':{k:dict(v) for k,v in byfield.items()}}
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--csv',type=Path);p.add_argument('--json',type=Path);a=p.parse_args();rows=triage(load());summary=summaries(rows)
 if a.csv:write_csv(a.csv,rows)
 if a.json:a.json.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(summary,ensure_ascii=False,indent=2))

"""Legacy retail names, precise municipality lookup and bounded dated observations."""
import hashlib,json,re,sys,unicodedata as ud
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
P='lpn56:';STATUS='legacy_photo_nishio_20261226'
EXACT='store_specific_official_directory';LIMIT='provider_policy_for_verified_store';REF='third_party_store_reference_not_official'
def norm(s):return re.sub(r'\s+','',ud.normalize('NFKC',s))
def main(base):
 d=json.loads(FILE.read_text());prior={tuple(x) for x in d.get('legacy_photo_nishio_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}; sources={s['id']:s for s in d['sources']};new=set();known=set()
 def source(k,ext='html',title=None,kind='direct_official_public_page_reviewed',terms=()):
  md=json.loads((base/(k+('.meta.json' if ext=='data.json' else '.pdf.json' if ext=='pdf' else '.json'))).read_text())
  b=(base/(k+'.'+ext)).read_bytes();assert md['status']==200 and hashlib.sha256(b).hexdigest()==md['sha256'],k
  if terms:assert all(norm(a) in norm((base/(k+'.txt')).read_text()) for a in terms),(k,terms)
  sid=P+k;d['sources'].append(dict(id=sid,url=md['url'],title=title or md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=kind));sources[sid]=d['sources'][-1];return sid
 def add(i,s,sid,fields,scope=LIMIT,page=None):
  r=m[i,s];assert sid in sources
  for f in fields:
   key=(i,s,f);(new if f in r['unknown_fields'] or key in prior else known).add(key)
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=[dict(field=f,value=v,scope=scope,source_id=sid,source_page=page) for f,v in fields.items()],price_examples=[],status=STATUS))
 # An older Latin DAIKI EX name is not returned by a DCM or kana-only search.
 i='dcm:02_4507';s='certificate_photo'
 h=source('host_okayama',terms=('DCM岡山店','南区藤田560-236','086-296-0303','証明写真'))
 a=source('daiki_alt','data.json','ME Group Japan公式設置名検索 ＤＡＩＫＩ','direct_official_public_locator_data')
 b=source('okayama_city','data.json','ME Group Japan公式設置場所 岡山市南区','direct_official_public_locator_data')
 c=source('okayama_pref','data.json','ME Group Japan公式設置場所 岡山県','direct_official_public_locator_data')
 rows=[]
 for k in ('daiki_alt','okayama_city','okayama_pref'):
  rr=[x for x in json.loads((base/(k+'.data.json')).read_text()) if norm(x['LocNmKanji'])=='DAIKIEX岡山店']
  assert len(rr)==1 and norm(rr[0]['Address'])=='岡山市南区藤田560-236' and rr[0]['TelNo']=='086-296-0303' and rr[0]['MachineType']=='S' and rr[0]['MachServ']=='美肌'
  rows+=rr
 assert rows[0]==rows[1]==rows[2]
 add(i,s,a,{'provider':'ME Group Japan公式設置検索の旧屋号DAIKI EX岡山店と現DCM岡山店は岡山市南区藤田560-236・電話086-296-0303一致。','equipment':'自動証明写真機Photo ME、公式設置データの機能表示「美肌」。具体機種・現時点の稼働、クラウド・マイナンバー直接申請の対応は未確認。'},EXACT)
 add(i,s,b,{'provider':'提供者の岡山市南区の設置一覧でも同名・同住所・電話・機能を照合。'},EXACT)
 add(i,s,c,{'provider':'提供者の岡山県の全255件の設置一覧でも当該旧屋号レコードと住所・電話を照合。'},EXACT)
 y=source('yahoo_okayama',terms=('Photo-Me DAIKI EX 岡山店','岡山市南区藤田560-236','086-296-0303','2025年9月12日','外の宝くじ売り場のすぐ横'),kind='direct_dated_user_observation_not_official')
 add(i,s,y,{'equipment':'2025/9/12の利用者投稿に屋外の宝くじ売場横・屋根付きの設置記述。現行の配置・屋根・24時間稼働は未確認。'},REF)
 pol=sources['notephoto:photo_policy']['id'];lic=sources['tdpc:me_license']['id']
 assert '自動証明写真機' in Path('/tmp/gap7/photo_policy.txt').read_text() and '40 mm x 30mm / 6枚' in Path('/tmp/gap7/photo_policy.txt').read_text()
 assert '撮影チャンスは３回' in Path('/tmp/gap37/me_license.txt').read_text() and '気軽に立ち寄って' in Path('/tmp/gap37/me_license.txt').read_text()
 add(i,s,pol,{'worker':'Photo ME共通の自動証明写真機は利用者自身で撮影する方式。','quantities':'公式参考サイズは履歴書40×30mm 6枚・運転免許30×25mm 3枚・パスポート45×35mm 4枚など。モデルによって異なるため当該機のメニューは要確認。'},LIMIT)
 add(i,s,lic,{'same_day':'提供者の一般案内では外出時に立ち寄って撮影できる。機器稼働・待ち時間・当日完了の確約はない。'},LIMIT)
 # Previously established provider identity only: an explicit intended-use example and
 # shot selection are not proof of age, accessibility, purchase restrictions or booking.
 ids=[r['store_id'] for r in m.values() if r['service_id']==s and (r['store_id']==i or any('ME Group Japan' in x['value'] for x in r['fields'].get('provider',[])))]
 for j in ids:
  if 'eligible_user' in m[j,s]['unknown_fields'] or (j,s,'eligible_user') in prior:
   add(j,s,lic,{'eligible_user':'ME Group Japanの利用者向け公式案内では運転免許証の申請用写真の撮影用途を紹介。年齢、車いすでの入室、保護者同伴や通常写真の機種別制約は確認が必要。'},LIMIT)
  if 'procedure' in m[j,s]['unknown_fields'] or (j,s,'procedure') in prior:
   add(j,s,lic,{'procedure':'Photo ME共通案内では撮影機で3回の撮影機会から写真を選ぶ方式。モデル・メニューごとの回数や決済方法は個別確認。'},LIMIT)
 # A one-character locality discrepancy is explicitly retained. Independent police
 # list corroborates the unique host name, municipality, postcode and lot 28.
 n='dcm:01_0305';nsvc='nameplate_making'
 nh=source('nishio',terms=('DCM西尾店','445-0062','丁田町杢左28番地','表札作成'))
 nd=source('nishio_dealer',terms=('DCM 西尾店','GRAND','445-0062 愛知県西尾市丁田町杢座28番地'))
 np=source('nishio_police','pdf','愛知県警掲載 スガキヤ愛知県内店舗一覧',terms=('ＤＣＭカーマ西尾','445-0062','西尾市','丁田町杢左２８','DCMカーマ西尾店'))
 note='メーカー名簿は同名・郵便番号・地番28一致、字名が杢座/杢左の1字差。県警掲載資料も現DCM所在地を支持。個店の取扱・現行受付は確認要。'
 add(n,nsvc,nd,{'provider':'丸三タカギのGRAND取扱店名簿にDCM西尾店を掲載。'+note},LIMIT)
 add(n,nsvc,np,{'provider':'愛知県警掲載の同店併設先一覧p.1で旧DCMカーマ西尾店と445-0062 丁田町杢左28を照合。メーカー名簿の字名差は残る。'},LIMIT,1)
 # Official chain links the manufacturer's simulator; the matching candidate
 # supports scoped manufacturer terms, not a conclusively reconciled exact address.
 faq='nameplate:mhs_faq';assert faq in sources
 template=next(r for r in d['records'] if r['source_id']==faq and r['store_id']=='dcm:01_0208')
 add(n,nsvc,faq,{x['field']:x['value']+' '+note for x in template['fields'] if x['field'] in ('fee','fee_scope','quantities','purchase_condition')},LIMIT)
 article=sources['nplt:nameplate_article']['id']; models=d['nameplate_lead_time_review']['models']
 v=next(x for x in models if x['model']=='NSMD-S-')
 add(n,nsvc,v['source_id'],{'same_day':'メーカーGRAND掲載例NSMD-S-は製作5実稼働日（2色以上7日・別寸10日）。店頭の即日受取・製作開始・店着日は保証なし。'+note},LIMIT)
 add(n,nsvc,article,{'delivery':'メーカーのホームセンター注文案内は完成連絡後に店頭受取または自宅直送を選ぶ例。送料・店の対象品・確約日は未確認。'+note},LIMIT)
 # Dated direct-user account from an explicitly named store. Do not treat 2018
 # historical fee, tool stock or unlimited use as current.
 k='kohnan:152';ks='self_workshop'
 hs=source('iwata_labo',terms=('2018年11月6日','ここは高槻城西店','時間制限なし','早速、作業。','作業用のエプロンも貸してくれる'),kind='direct_dated_user_observation_not_official')
 assert any(x.get('source_id')=='dpp:k_labo' for x in m[k,ks]['fields']['provider'])
 add(k,ks,hs,{'same_day':'2018/11/6の利用者記録は高槻城西店で材料購入後、木材カットを依頼し、そのまま店内で工作を開始した例。現在も公式D.I.Y LABO掲載はあるが当日利用枠・予約不要の確約はない。','equipment':'2018/11/6の同店利用記録では電動工具・大工道具とエプロン貸出の観察。現行工具台数・在庫・使用可否は未確認。'},REF)
 d['legacy_photo_nishio_review']=dict(new_keys=sorted(new),known_field_updates=len(known-new),photo_old_name='DAIKI EX岡山店',photo_verified_ids=sorted(ids),nishio_address_note=note,source_ids=[h,a,b,c,y,nh,nd,np,hs],not_transferred=['下関のメーカー住所差（2-14-1は別店）','玉野・宇和島北・なんばの写真機提供者','2018年の料金・工作室時間制限なし','店舗名を伏せたトラック貸出票'])
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print('new',len(new),'known',len(known-new),sorted(new))
if __name__=='__main__':main(Path(sys.argv[1]))

"""Independent operator hotel terms, exact operator match and dated bank/role evidence."""
import hashlib,json,sys
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]; FILE=ROOT/'data/store-detail-additions-20261226.json'
P='ip53:'; STATUS='independent_pet_policies_20261226'
LIMIT='provider_policy_for_verified_store'; EXACT='store_specific_provider_reviewed'; REF='third_party_store_reference_not_official'
def main(base):
 d=json.loads(FILE.read_text()); prior={tuple(x) for x in d.get('independent_pet_policies_review',{}).get('new_keys',[])}
 d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
 p=read_purpose(ROOT); m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}; new=set();known=set()
 def txt(k):return (base/(k+'.txt')).read_text()
 def src(k,*terms,retrieval='direct_official_public_page_reviewed',ext='html',textkey=None):
  if terms: assert all(t in txt(textkey or k) for t in terms),(k,terms)
  md=json.loads((base/(k+'.json')).read_text());assert md['status']==200 and hashlib.sha256((base/(k+'.'+ext)).read_bytes()).hexdigest()==md['sha256']
  sid=P+k;d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval));return sid
 def add(i,s,sid,vals,scope=LIMIT,page=None,prices=None):
  r=m[i,s]; fs=[]
  for f,v in vals.items():
   k=(i,s,f);(new if f in r['unknown_fields'] or k in prior else known).add(k)
   fs.append(dict(field=f,value=v,scope=scope,source_id=sid,source_page=page))
  d['records'].append(dict(store_id=i,service_id=s,source_id=sid,fields=fs,price_examples=prices or [],status=STATUS))
 # Provider website found via its public sitemap; exact current individual store and documented host listing.
 c='dcm:03_3103'
 club_current=src('club_current','ペットコミュニティプラザ北上藤沢店','藤沢20地割36番地1','0197-61-4620','北総保第93-30号')
 club=src('club_service','プロのトリマー達','ペットホテルに関する規約','冷暖房完備・お散歩付き','一年以上に接種した混合ワクチン','宿泊料金のご精算は前金','持ち物は首輪、リード、フード、オモチャ','いつでも当店とご連絡')
 ext=src('kitakami_trimtrim','0197614620','藤沢20地割36番地１','当店のスタッフが大切にお世話','一年以内に接種した混合ワクチン証明書','宿泊料金のご精算は前金',retrieval='direct_external_store_authored_profile_scope_limited')
 assert any('0197-61-4620' in x['value'] for x in m[c,'pet_hotel']['fields']['service_hours'])
 add(c,'pet_grooming',club,{'worker':'北上藤沢店は現行個店公式掲載のS&R/PET CLUB。運営公式共通案内ではプロのトリマーが犬猫を施術、飼い主の注文に合わせる。人数、資格・担当指名、当日枠は未確認。','fee_scope':'運営公式共通案内では毛量・サイズ・状態によって追加料金の可能性、部分お手入れのみ・薬用シャンプー等のオプションも案内。個店料金表を優先、別のマイクロバブルの個店実施・金額未確認。'})
 add(c,'pet_hotel',club,{'eligible_user':'PET CLUB運営公式ホテル規約は混合ワクチン証明書を求める。接種時期の原文は「一年以上」と記載する一方、外部店紹介は一年以内、個店美容料金表も初回一年以内と記載。ホテルの正確な期限、犬猫・その他動物・年齢制限は必ず個店確認。','bring_items':'運営公式ホテル規約：混合ワクチン証明書、首輪、リード、フード、おもちゃ等を用意。証明書の時期は公式共通と外部店紹介で表記不一致、ホテル受付時に確認。','carry_in':'PET CLUBホテルの公式持ち物一覧ではフード、おもちゃ、首輪・リードの持参を案内。個別フード管理、投薬、他の用品可否は未確認。','procedure':'PET CLUB公式ホテル規約：宿泊料金は前払い、預け・迎えは各店営業時間内、飼い主と常に連絡が取れること。DCM個店のペットサービス18時までを優先。予約・当日空き・個別迎え時刻は確認。','combination':'運営ホテル案内には散歩付きの宿泊と別の一時預かりの提供を掲載。散歩の回数、預かり中の美容・その他同時利用は未確認。個店の短時間預かり固定行は追加しない。','fee_scope':'宿泊前金、緊急時に延泊料金や病院治療費を利用者負担とする運営案内。具体的な通常料金・追加額、契約上の扱いは利用前に個店確認。','equipment':'PET CLUB共通ホテル案内は冷暖房完備、同店名・住所・電話の外部店舗紹介も空調を記載。夜間監視、具体的機種、ケージ寸法や現在の設備運用は未確認。'})
 add(c,'pet_hotel',ext,{'worker':'同一住所・電話の店紹介ページで、当店スタッフが預かった犬を世話し散歩も行う旨を記載。運営公式ホテルの散歩付き説明と照合。外部紹介の更新日不明、現在の人員・夜間常駐・散歩時刻は未確認。'},REF)
 # Existing visually verified official tariff: new exact examples only, without classifying price marker as total.
 price_sid='pst:kitakami_fee'
 assert hashlib.sha256((Path('/tmp/gap31')/'kitakami_fee.png').read_bytes()).hexdigest()==next(x['sha256'] for x in d['sources'] if x['id']==price_sid)
 examples=[]
 for label,yen in [('長毛猫（シャンプー）',9000),('長毛猫（シャンプー・カット）',13000),('短毛猫（シャンプー・カット）',10000),('ゴールデンレトリバー（シャンプー）',10000),('ゴールデンレトリバー（シャンプー・カット）',14000),('猫・小型犬（薬用シャンプー）',1100),('中型犬（薬用シャンプー）',1650),('大型犬（薬用シャンプー）',2200)]:
  examples.append(dict(service_id='pet_grooming',label=label,unit='1頭',yen=yen,lower_bound=True,tax='税込',page=None,condition='公式個店掲載料金表の下限例。オプションは通常コースと別、体格・毛玉等および現行価格は個店確認。',source_id=price_sid))
 add(c,'pet_grooming',price_sid,{'fee':'同じ個店公式料金表の追加例：長毛猫シャンプー9,000円〜/カット13,000円〜、ゴールデン10,000円〜/14,000円〜。薬用シャンプーは猫小型1,100円〜・中型1,650円〜・大型2,200円〜のオプション。税込、実額は個店確認。'},EXACT,prices=examples)
 # Current independent Smile provider. A general inquiry channel is not a salon or hotel booking guarantee.
 i='dcm:03_3003'
 sm=src('smile_map','北海道帯広市稲田町南9線西9-1','DCM稲田店ディスワン内','0155-65-5717','122520344','猫（生体）トリミング・ペットホテル')
 sh=src('smile_hp','各店舗へのお問い合わせもInstagramのDMから可能','稲田店：子猫情報')
 sd=src('inada_dcm','0155-65-5717','トリミング、ペットホテルは犬・猫実施','122520344','Smile Share')
 sj=src('smile_inada_job','猫専門店でのペットショップスタッフ','猫の健康管理と環境整備','定期的なブラッシングや爪切り','DCM稲田店ディスワン店内')
 for s in ('pet_hotel','pet_grooming'):
  add(i,s,sm,{'provider':'現在の提供者Smile Share公式店舗案内とDCM個店の稲田店住所、電話0155-65-5717、保管登録122520344の一致。旧フランチャイズ一覧電話との差は現行窓口を優先。生体販売の猫専門という表記を犬美容・犬宿泊の不可に転用しない。'},EXACT)
  add(i,s,sh,{'procedure':'Smile Shareの公式サイトは各店舗への質問窓口としてInstagram DMを案内、稲田店の個店電話も公式掲載。美容・ホテルの予約成立、受付時間・DM予約の可否は別途個店確認。'})
 # Hasunuma current operator corroboration, dated work duties distinct from customer-facing promise.
 h='dcm:03_4203'
 hd=src('hasunuma_dcm','トロピカルファーム　べべのしっぽ','保管961','蓮沼1406番地1')
 sa=src('salon_association','トロピカルファームべべのしっぽ','蓮沼1406-1DCMさいたま蓮沼店',retrieval='direct_professional_association_member_directory')
 city=src('city_reg','トロピカルファーム','べべのしっぽ','販売・保管','蓮沼１４０６－１',ext='pdf',textkey='city_reg_p36',retrieval='direct_municipal_registration_pdf')
 j=src('hasunuma_job','この求人はすでに終了しております','ペットホテルの子のお世話','蓮沼1406-1','移動型トリミング',retrieval='direct_employer_authored_expired_recruitment_listing')
 j2=src('hasunuma_new','犬のトリミング','受付、カウンセリング','カルテ入力','移動トリミング','蓮沼1406-1','掲載元：トロピカルファーム べべのしっぽ',retrieval='direct_employer_attributed_job_directory_current_publication_date_unverified')
 for s in ('pet_grooming','pet_hotel'):
  add(h,s,hd,{'provider':'DCM個店の現行犬猫サービス欄と保管961にトロピカルファームべべのしっぽ（さいたま蓮沼店）を掲載、業界協会の同住所会員情報とも整合。担当者数・現行受付条件は別確認。'},EXACT)
 add(h,'pet_hotel',j,{'worker':'提供者が掲載した同住所の終了済求人はトリマー職の兼務にホテル動物の世話・清掃等を明記。現行DCM個店・協会のサービス掲載に照合した過去のスタッフ担当例。現在の担当人数・夜間常駐・資格・世話時間は未確認。'},REF)
 add(h,'pet_grooming',j2,{'worker':'同所在地・同提供者名の求人掲載では犬の施術、受付・カウンセリング、カルテ入力を職務とする。掲載日・現行の人員/資格/担当指名は未確認。','eligible_user':'提供者名・所在地の一致した求人に犬のトリミングを具体的に掲載。現行DCMの美容掲載との限定照合。猫や大型犬、年齢・接種等個別受付基準は未確認。','procedure':'求人上の担当業務には受付、カウンセリング、カルテ記入がある。現在の実際の受付順序・予約成立は個店に確認。'},REF)
 # OneDo actual group-wide service rules; independent financial evaluation describes dated operational facts after company interview.
 o='kohnan:356'
 os=src('onedo_store','ペットプラザ三和こどもの国店','奈良1丁目2-1','045-507-6639','保管：82-0376','トリミング、ペットホテル')
 assert '■ペットプラザ三和こどもの国店 045-507-6639' in txt('onedo_host')
 assert any('82-0376' in x['value'] for x in m[o,'pet_hotel']['fields']['provider'])
 ot=src('onedo_trim','必ず事前に各店舗にご予約','ワクチン証明書、狂犬病予防接種証明書','ひどい咬み癖','店舗によってサービス内容、料金')
 oj=src('onedo_job','更新日:2026年12月21日','シャンプーやカット等のトリミング、ペットの健康状態の管理','ペットプラザ三和こどもの国店',retrieval='direct_official_provider_recruitment_location_matched')
 bh=src('onedo_hotel','Bulu Bulu 犬の牧場までお電話でご予約ください','送迎代は＋500円')
 bank=src('onedo_bank',ext='pdf',retrieval='direct_bank_published_company_interview_based_dated_evaluation')
 assert '同社へのヒアリングに基づき足利銀行作成' in txt('onedo_bank_p14') and '接種証明書のない' in txt('onedo_bank_p14')
 assert all(x in txt('onedo_bank_p15') for x in ('散歩は原則させていない','犬の牧場','従業員にペットの様子を常に観察','飼い主から預かったペットフード'))
 assert '2025 年 4 月 1 日' in txt('onedo_bank_early')
 add(o,'pet_grooming',ot,{'prohibited':'OneDo公式共通美容案内では病気・怪我による体調不良やひどい咬み癖の場合に受付を断る場合あり。ワクチン・狂犬病証明提示を案内。個店の受入例外と現在の可否は別確認。','fee_scope':'OneDo公式共通美容料金は犬種・成長・大きさ等で差があり、提供内容・料金も店舗別。シャンプー／全身カットのコース内容は別であり、当店の基本額・追加額は未確認。','reservation':'OneDo公式共通案内は事前予約・予約優先、希望日の空きは未確定。当店の公式予約画面・当日相談と合わせて確認。'})
 add(o,'pet_grooming',oj,{'worker':'2026年12月21日更新のOneDo公式採用ページは三和こどもの国店のシャンプー・カットと健康状態の管理を担当するトリマー職。資格者優遇の求人であり実際の全スタッフ資格、人数、当日枠は不明。'},EXACT)
 add(o,'pet_grooming',bank,{'prohibited':'2025年3月の足利銀行によるOneDoへのヒアリング評価書では接種証明がない犬猫へのトリミング受入を行わないとの説明。現行OneDo公式の証明提示条件に符合。接種時期・個店例外は要確認。','combination':'同評価書の全国店舗案内では商業施設の買物中の施術利用例とオゾンバブリング風呂の取扱例。個店での機器導入、組合せ料金、当日施術・完了を確約しない。'},REF,14)
 add(o,'pet_hotel',bank,{'worker':'2025年3月のOneDo企業ヒアリング評価書では預かる際に癖や特徴を聞き取り、従業員に犬猫の様子の観察を指導するホテル運営を説明。現行の当店の人数・夜間常駐・見守り間隔は未確認。','combination':'同評価書では大型犬受付が難しい店舗は別施設「犬の牧場」と連携する運営例、通常店舗の散歩は原則行わず、犬の牧場はドッグラン利用例。現在の三和こどもの国の個別紹介・移送・大型犬受入は未確認、別施設の料金・サービスを当店に転用しない。','prohibited':'2025年3月の企業ヒアリング評価では店舗型ホテルは安全配慮により散歩を原則実施しないと説明。犬の牧場のドッグランは別。現行個店の散歩例外・追加対応は要確認。','carry_in':'銀行評価の運営例では持参の普段のフード・毛布等を利用。個店料金表の持ち物を優先し、投薬や他用品の受入は要確認。','procedure':'企業ヒアリング評価により癖や特徴の聞取り、異変を観察する指導等を確認。個店の予約成立・実際の個別対応は要確認。'},REF,15)
 # Prove exact scope of independent alternative, never apply its published transfer fee to the shopping center branch.
 d['independent_pet_policies_review']=dict(new_keys=sorted(new),known_field_updates=len(known-new),kitakami=dict(store_id=c,source_ids=[club_current,club,ext,price_sid],note='運営公式ホテル規約は混合ワクチン証明を求め、前金、首輪/リード/フード/おもちゃ、緊急時連絡、受付は各店営業時間内。公式共通の接種時期表記「一年以上」と外部店紹介「一年以内」が相違、現行個店美容表は一年以内（ホテルに自動転用しない）。18時までのDCM個店窓口案内を優先し詳細は確認。共通案内の散歩付き/冷暖房、外部店紹介のスタッフ世話は個店実施・人員未確定。緊急時の追加宿泊や治療費の条件・金額は相談。美容料金表の猫・大型犬・薬用シャンプーの追加下限例8件はホテル料金ではない。'),
   inada=dict(store_id=i,source_ids=[sm,sh,sd,sj],note='Smile Share現行個店住所・電話・保管登録番号一致。猫専門の生体販売と、DCM公式が明記する犬猫の美容・宿泊は別。運営公式の個店電話と公式サイトのInstagram DMは質問の経路であり予約受付を保証しない。求人の販売動物のお世話は宿泊中の業務へ転用しない。'),
   hasunuma=dict(store_id=h,source_ids=[hd,sa,city,j,j2],note='現行DCMの保管961と業界協会登録、2026年7月市登録簿の名称・所在地一致。提供者掲載の終了済求人では美容担当が宿泊動物の世話もする職務例、別求人掲載に犬の美容・受付・カルテ等。現在の人員や送迎・移動美容のサービス条件は未確認。'),
   onedo=dict(store_id=o,source_ids=[os,ot,oj,bank,bh],note='OneDo公式店・保管登録82-0376を確認。美容の体調不良や咬み癖、証明書、体格別追加料金を共通案内から確認。2025年3月の銀行企業ヒアリング評価書14/15ページによる店舗型ホテルは原則散歩なし・特徴聞取と観察指導、大型犬が難しい場合は別施設犬の牧場との連携例。現在の個店の散歩・大型犬紹介は未確認。犬の牧場の送迎料金500円〜は別施設公式の料金で当店へ適用しない。'))
 FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 print('new',len(new),'known',len(known-new))
if __name__=='__main__':main(Path(sys.argv[1]))

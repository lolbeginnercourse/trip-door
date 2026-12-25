"""Add provider evidence from identity-verified grooming price PDFs and official service pages.
Review only unambiguous first-page grooming material; skip ambiguous and mixed pages.
Usage: python -m tools.extend_fast_gap_evidence /path/to/pet-conditions /path/to/gap4
"""
import hashlib,json,re,subprocess,sys,unicodedata
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
DETAIL=ROOT/'data/store-detail-additions-20261226.json'
RULES=ROOT/'data/purpose-evidence-rules.json'
SCOPE='store_specific_provider_pdf_service_reviewed'
STATUS='fast_gap_20261226'
def norm(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t))
def grooming_notes(pg):
    text=norm(pg)
    if 'トリミング料金一覧' not in norm(pg[:200]) or 'ホテル料金一覧' in text or 'ホテル料金表' in text:return {}
    f=defaultdict(list)
    def add(k,v):f[k].append(v)
    # Exact page-specific clauses; never infer non-acceptance from an omitted breed.
    for n in ('7','8','10'):
        if n+'歳以上は、トリマーと要相談' in text or n+'歳以上は、トリマーに別途ご相談' in text:add('eligible_user',n+'歳以上はトリマーに相談。')
    if '10歳以上の新規トリミングはお受けできません' in text:add('eligible_user','新規の10歳以上は受付不可。')
    if 'ご新規の7歳を過ぎている子のトリミングは、お断り' in text:add('eligible_user','新規の7歳を過ぎた犬は受付不可。')
    if '8歳以上のワンちゃんはトリミングをお断りさせて頂く場合' in text:add('eligible_user','8歳以上の犬は受付を断る場合あり。')
    if '高齢や幼犬等の年齢及び体調によっては、お断り' in text:add('eligible_user','高齢・幼犬・体調により受付不可の場合あり。')
    if 'ニャンちゃんのトリミングは基本、お受けしておりません' in text:add('eligible_user','猫のトリミングは原則受付なし。')
    if 'シャンプーコースで約2時間、カットコースで約3時間' in text:add('quantities','施術時間目安：シャンプー約2時間、カット約3時間。サイズ・内容で延長の場合あり。')
    elif 'シャンプーコースで1~2時間、カットコースで約3時間' in text:add('quantities','施術時間目安：シャンプー1〜2時間、カット約3時間。')
    if '完全予約制となっておりますので必ずご予約' in text or '当店は完全予約制となります' in text:add('reservation','完全予約制。')
    elif '当店は予約優先となっております' in text:add('reservation','予約優先。事前に電話または来店で確認。')
    if 'プチトリミング(予約必要)' in text:add('reservation','プチトリミングは予約必要。')
    if '単品メニューとお得なセットメニューはご予約不要' in text:add('reservation','単品と指定セットメニューは予約不要（一般コースは別）。')
    if '接種済ワクチンの証明書を確認' in text:add('bring_items','接種済ワクチン証明書。')
    if '1年以内の混合ワクチン、狂犬病ワクチンの証明書を確認' in text:add('bring_items','1年以内の混合・狂犬病ワクチン証明書。疾患により接種不能の場合は相談。')
    if '1年以内のワクチン証明書をご持参' in text:add('bring_items','1年以内のワクチン証明書。')
    if '狂犬病予防接種証明書の確認' in text and '初回利用時' in text:add('bring_items','狂犬病証明書を初回・以後毎年接種時に提示。接種できない場合は猶予証明書。')
    if '闘犬や闘犬MIXは安全上お受けできません' in text:add('prohibited','安全上、闘犬・闘犬MIXは受付不可。')
    if '極度に暴れたり' in text and 'お断りする場合' in text:add('prohibited','強く暴れる・嫌がる場合は受付不可の場合あり。')
    if '年齢・ワクチン未接種・体調不良・咬み癖' in text:add('prohibited','年齢・未接種・体調不良・咬み癖によって断る、または中断する場合あり。')
    if 'ノミ・ダニがいた場合、お断りする場合' in text:add('prohibited','ノミ・ダニがいる場合は受付不可の場合あり。')
    if 'ノミ取りシャンプーを使用させていただきます' in text and 'お客様負担' in text:add('fee_scope','ノミ・ダニがいた場合の専用シャンプー費は利用者負担。')
    if 'もつれや死毛(抜け毛)がひどい場合は、別途料金550円(税込)~' in text or 'もつれや死毛(抜け毛)がひどい場合は、別途料金(550円(税込)~)' in text:add('fee_scope','強いもつれ・死毛は別途税込550円以上。')
    if '8mm以上の全身バリカンは、ハサミ仕上げコースの料金' in text:add('fee_scope','8mm以上の全身バリカンはハサミ仕上げ料金。')
    if '毛量やサイズにより料金は異なります' in text or '毛量やサイズにより、料金は異なります' in text:add('fee_scope','掲載犬種でも毛量・体格により料金変動。')
    if 'MIX犬は、サイズ毛量により、上記犬種に近い種類' in text or 'MIX犬は、サイズや毛量により、上記犬種に近い種類' in text:add('fee_scope','ミックス犬は体格・毛量から近い犬種の区分を担当者が判断。')
    if 'トリマー指名の際は、別途1頭につき指名料税込330円' in text:add('fee_scope','トリマー指名は1頭につき税込330円追加。')
    if '予定時刻の前後2時間を超えるお預かりの場合、別途1時間につき550円' in text:add('fee_scope','予定時刻前後2時間超の預かりは1時間につき税込550円追加。')
    if 'コースには爪切り、足裏周カット、耳掃除、肛門周バリカン、肛門腺しぼり、リボン' in text:add('combination','コースに爪切り・足裏周カット・耳掃除・肛門周バリカン・肛門腺絞り・リボンを含む。')
    if '上記以外の犬種' in text and '応相談' in text:add('eligible_user','表にない犬種は相談。')
    if '上記カットコースはシャンプーコース+カット' in text:add('combination','カットコースはシャンプーとカットの組合せ。')
    if 'Aコース(シャンプーコース)' in text and 'Aコース+ご希望に合わせたカット' in text:add('combination','BコースはA（シャンプー）に希望に合わせたカットを追加。')
    if '終了予定時刻より2時間を超えるお迎えの場合は、別途お預かり料金' in text:add('fee_scope','終了予定時刻から2時間超の迎えは別途預かり料金。')
    if 'お預かり時に緊急連絡先をお聞きします' in text or 'お預かり時に緊急連絡先をお聞かせ頂きます' in text:add('procedure','預け入れ時に緊急連絡先を申告。')
    if 'ご連絡無く、ご予約時間から15分以上遅れてご来店の場合、キャンセル' in text:add('procedure','無連絡で予約から15分以上遅れた場合は取消。')
    if '当日予約に関しましては、予約状況によりお断り' in text:add('same_day','当日予約は空き状況により受付不可の場合あり。')
    if '1年以内の狂犬病接種及び、混合ワクチン接種証明書をお持ち' in text:add('bring_items','1年以内の狂犬病・混合ワクチン証明書。')
    if '新規お申し込みの際、1年以内に接種したワクチン接種証明書' in text:add('bring_items','新規申込時は1年以内のワクチン証明書。')
    if '老犬、体調不良、噛み癖のある場合はお断り' in text:add('prohibited','老犬・体調不良・噛み癖は受付不可の場合あり。')
    if '年齢や体調によりお断りする場合' in text:add('prohibited','年齢・体調により受付不可の場合あり。')
    return {k:' '.join(dict.fromkeys(v)) for k,v in f.items()}
def main(pdfdir,srcdir):
    data=json.loads(DETAIL.read_text());rules=json.loads(RULES.read_text())
    data['records']=[r for r in data['records'] if r.get('status')!=STATUS]
    data['sources']=[s for s in data['sources'] if not s['id'].startswith('fastgap:')]
    rules['rules']=[r for r in rules['rules'] if not r['id'].startswith('fastgap_')]
    rules['sources']=[s for s in rules['sources'] if not s['id'].startswith('fastgap_')]
    src={s['id']:s for s in data['sources']}
    listed={s['store_id']:set(s['listings']) for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
    checked=[];skipped=[]
    def add(i,svc,source,fields,scope=SCOPE,page=None):
        assert svc in listed[i],(i,svc)
        fs=[dict(field=k,value=v,source_id=source,source_page=page,source_line=None,scope=scope) for k,v in fields.items()]
        if fs:data['records'].append(dict(store_id=i,service_id=svc,source_id=source,fields=fs,price_examples=[],status=STATUS))
    for r in list(data['records']):
        if r['status']!='verified_provider_public_page' or r['service_id']!='pet_grooming':continue
        i=r['store_id']
        for ps in r.get('price_status',[]):
            sid=ps.get('source_id','')
            if not sid.endswith('pdf0') or ps['status'] not in ('parsed','no_unambiguous_target_price'):continue
            path=pdfdir/('kohnan-'+i.split(':')[1]+'-trimming-0.pdf')
            if not path.is_file():continue
            assert hashlib.sha256(path.read_bytes()).hexdigest()==src[sid]['sha256'],sid
            pg=subprocess.check_output(['pdftotext','-f','1','-l','1','-layout',str(path),'-'],stderr=subprocess.DEVNULL,text=True,timeout=15)
            fields=grooming_notes(pg)
            if fields:
                add(i,'pet_grooming',sid,fields,page=1);checked.append([i,sid,1])
            else:skipped.append([i,sid,1])
    # The hourly table must contain a numeric price in both columns and the
    # temporary-care service must also be listed by the host. Never infer hotel
    # eligibility from a day-only table, or apply lodging-only clauses to daycare.
    hourly=[]
    for r in list(data['records']):
        i=r['store_id']
        if r['status']!='verified_provider_public_page' or r['service_id']!='pet_hotel' or 'pet_temporary_care' not in listed[i]:continue
        for ps in r.get('price_status',[]):
            sid=ps.get('source_id','')
            if not sid.endswith('pdf0') or ps['status'] not in ('parsed','no_unambiguous_target_price'):continue
            path=pdfdir/('kohnan-'+i.split(':')[1]+'-hotel-0.pdf')
            if not path.is_file():continue
            assert hashlib.sha256(path.read_bytes()).hexdigest()==src[sid]['sha256'],sid
            try:pg=subprocess.check_output(['pdftotext','-f','2','-l','2','-layout',str(path),'-'],stderr=subprocess.DEVNULL,text=True,timeout=12)
            except subprocess.CalledProcessError:continue
            pg=unicodedata.normalize('NFKC',pg);head=' '.join(pg.splitlines()[:5]);compact=norm(pg)
            if 'ホテル料金一覧' not in head or 'トリミング料金' in head:continue
            # Only unambiguous standard two-column table: overnight, then one-hour.
            if not re.search(r'1泊(?:料金|2日|\(税込\))',head) or '1時間預かり' not in head:continue
            rows=[]
            for line in pg.splitlines()[:24]:
                m=re.match(r'\s*(小型犬(?:\(DXルーム\))?|中型犬|大型犬|猫)\s+([\d,]+円?)\s+([\d,]+円?)(?:\s|$)',line)
                if m:rows.append((m[1],m[3]))
            if not rows:continue
            info='、'.join(x+' '+y.removesuffix('円')+'円' for x,y in rows)
            tax='税込' if '税込' in head else '税区分未確認'
            provider=r.get('provider_name') or 'コーナン公式予約窓口'
            add(i,'pet_temporary_care',sid,{'provider':provider+'の店舗固有料金表に1時間預かり欄を確認。','eligible_user':'1時間預かり欄に料金がある対象：'+'、'.join(x for x,y in rows)+'。個々の動物の受付は別確認。','fee':'1時間預かりの掲載料金：'+info+'（'+tax+'）。','fee_scope':'1時間の預かり料金（'+tax+'）。宿泊・延長・追加料金とは別。'},SCOPE,2)
            shared={}
            if 'お預かり・お迎えは営業時間中に限' in compact or 'お預かり時間とお迎え時間は、当店の営業時間内' in compact:shared['service_hours']='同料金表の預入・迎えは営業時間内という案内。短時間預かりの受付枠・最終受付は要確認。'
            if 'ワクチン接種証明書を必ずご持参' in compact and '狂犬病未接種の場合はお断り' in compact:
                shared['bring_items']='同料金表にワクチン・狂犬病予防接種証明書の持参を掲載。短時間預かりでも適用されるかは窓口確認。'
                shared['prohibited']='同料金表はワクチン・狂犬病未接種の受付不可を案内。短時間預かりでの適用は窓口確認。'
            if '完全予約制となっております' in compact:shared['reservation']='同料金表に完全予約制の案内あり。短時間預かりに適用されるか要確認。'
            if shared:add(i,'pet_temporary_care',sid,shared,'provider_policy_for_verified_store',2)
            hourly.append([i,sid,2])
    def source(key):
        m=json.loads((srcdir/(key+'.json')).read_text())
        assert m['status']==200 and hashlib.sha256((srcdir/(key+'.html')).read_bytes()).hexdigest()==m['sha256']
        sid='fastgap:'+key
        if sid not in src:
            record=dict(id=sid,url=m['url'],title=m['title'],checked_jst=m['checked_jst'],sha256=m['sha256'],retrieval='direct_official_public_page_reviewed')
            data['sources'].append(record);src[sid]=record
        return sid
    spec='store_specific_official_directory';common='provider_policy_for_verified_store'
    # Chain's Pet Plaza reservation portal flow applies only where the
    # booking page and store/address association were independently verified.
    # These remain common/limited evidence, never a local rate or guarantee.
    flow=source('k_pet_flow')
    portal_counts=defaultdict(int)
    for r in list(data['records']):
        i,svc=r['store_id'],r['service_id']
        if not i.startswith('kohnan:') or svc not in ('pet_hotel','pet_grooming') or r.get('status')!='verified_provider_public_page' or r.get('scope')!='official_directory_id_and_provider_address' or svc not in listed[i]:continue
        if not any(f['field']=='reservation' and 'オンライン予約ページ' in f['value'] for f in r['fields']):continue
        fs={'eligible_user':'公式Pet Plazaのオンライン予約・利用にはコーナンプラス会員登録が必要との案内。電話・店頭の可否や動物の受入条件とは別。','reservation':'公式Pet Plaza予約窓口はコーナンプラス会員登録が必要。予約枠・成立は未確認。'}
        if svc=='pet_grooming':
            fs.update({'procedure':'公式Pet Plazaの標準手順：来店時に予約内容・体調・施術内容を確認、迎えの目安を案内、施術後に仕上がりの説明と精算。個店の手順・時間は確認要。','bring_items':'公式Pet Plazaの初回案内：1年以内の混合・狂犬病ワクチン証明書を提示。個店の例外規定は別確認。','equipment':'公式Pet Plazaの標準施術フローでは乾燥にドライヤーを使用。個店の機種は未確認。','combination':'公式Pet Plazaの標準フローは基本のお手入れ（爪・耳）とシャンプー・リンス、カットコースは全身カット。個別コースの含有項目・追加料金は店別確認。'})
        add(i,svc,flow,fs,common);portal_counts[svc]+=1
    # Only the identified store, and only listed services.
    j=source('jnp')
    for i,name,hrs in [('kohnan:36','高槻店','9:00〜20:00'),('kohnan:152','高槻城西店','9:00〜20:00')]:
        for svc in ('pet_grooming','pet_hotel'):
            if svc in listed[i]:add(i,svc,j,{'provider':'JNP株式会社 ペットプラザ'+name+'。公式の同名・同番地の店舗欄に当該サービス掲載。','service_hours':'提供者の店舗営業時間'+hrs+'。個別の受付終了・預かり中の職員配置は別確認。'},spec)
    j=source('jnp_wash')
    add('kohnan:36','pet_self_wash',j,{'provider':'JNP ペットプラザ高槻店の1店舗限定案内。','eligible_user':'愛犬を自分で洗う利用者向け。','worker':'利用者が自分で作業。','fee':'30分税込550円。','fee_scope':'30分単位の利用料金（税抜500円）。','quantities':'30分ごとに延長、最大3時間。','reservation':'電話または受付カウンターで予約。空き情報は目安で、電話で確定。','bring_items':'シャンプー、タオル、道具を持参。','equipment':'部屋、スタンドドライヤー、トリミング台、シャワーの貸出。','procedure':'当日と終了時に受付カウンターへ。作業後は清掃。'},spec)
    j=source('jnp');add('kohnan:36','pet_self_wash',j,{'service_hours':'専門店営業時間9:00〜20:00。セルフウォッシュの予約枠・最終受付は要確認。'},spec)
    w=source('wan_shop');policy=source('wan_policy');i='dcm:02_4507'
    for svc in ('pet_hotel','pet_grooming'):
        add(i,svc,w,{'provider':'ワンニャンハウス岡山店（DCM岡山店内 動物の森、藤田560-236）。','service_hours':'提供者店舗10:00〜19:00、電話086-296-3099。最終受付は要確認。'},spec)
    # Provider's general policy, not a quote or local guarantee. The DCM host lists both service categories.
    add(i,'pet_hotel',policy,{'reservation':'提供者の共通案内：事前に各店へ電話予約。ケージ満室の場合は受付不可。','eligible_user':'原則ワクチン接種済み。大型犬・猫は受入できない店舗があるため岡山店の対象は未確認。','bring_items':'1年以内の狂犬病・伝染病ワクチン証明、普段のフードを日数分。','procedure':'預入時に支払い。変更・取消は早めに連絡。','fee_scope':'取消料なしの共通案内。空きがある場合の延泊は通常料金、繁忙期除外。個店料金未確認。','prohibited':'ワクチン未接種は原則対象外。満室時は受付不可。','equipment':'ホテル用ケージを使用。種類・設置数不明。'},common)
    add(i,'pet_grooming',policy,{'reservation':'提供者の共通案内：各店へ電話で事前予約。','eligible_user':'大型犬・高齢・未接種・気性・犬種等で要相談または不可の場合あり。','prohibited':'犬種や体調により施術できないことがある。','combination':'全コースに爪切り・耳掃除、長毛種のシャンプー仕上げには顔と足先カットを含む共通案内。','fee_scope':'サイズ差、毛玉、ノミ取り、薬浴で加算の場合。個店料金未確認。','worker':'トリマーが加算の要否を判断。'},common)
    for i,key,hrs in [('kohnan:153','kowa_haneda','平日9:30〜20:00、土日祝9:00〜20:00'),('kohnan:338','kowa_adachi','10:00〜19:00')]:
        sid=source(key)
        for svc in ('pet_hotel','pet_grooming'):
            if svc in listed[i]:add(i,svc,sid,{'eligible_user':'提供者の同一所在地個店案内に犬対象の当該サービスを掲載。猫・その他動物の受付可否は未確認。','service_hours':'提供者店舗の掲載時間'+hrs+'。受付終了は別確認。'},spec)
    def rule_source(key):
        m=json.loads((srcdir/(key+'.json')).read_text())
        assert m['status']==200 and hashlib.sha256((srcdir/(key+'.html')).read_bytes()).hexdigest()==m['sha256']
        sid='fastgap_'+key
        if sid not in {s['id'] for s in rules['sources']}:rules['sources'].append(dict(id=sid,url=m['url'],title=m['title'],checked_jst=m['checked_jst'],sha256=m['sha256'],retrieval='direct_official_public_page_reviewed'))
        return sid
    # Purpose-limited DCM cycle department and new-bike maintenance package, not normal repair pricing.
    sid=rule_source('cycle_ins')
    stores=[i for i,ls in listed.items() if 'dcm_cycle_department' in ls and 'bike_repair' in ls]
    fields={'eligible_user':'サイクルメンテナンスパック加入はDCM新車購入当日に限る。一般修理の利用資格とは別。','purchase_condition':'新車購入時のみ加入可能な別制度。既存の他店購入車への適用は未確認。','fee':'加入者の1年間点検調整無料・修理工賃50%割引。加入料・一般工賃は別確認。','fee_scope':'加入者限定の1年間の点検・修理工賃の特典。部品代・総額は未確定。','procedure':'パックは新車購入時に店舗で申し込む。通常修理の受付手続きとは別。','quantities':'点検調整無料と修理工賃割引の対象期間は1年間。'}
    rules['rules'].append(dict(id='fastgap_d_cycle_package',chain='dcm',service_id='bike_repair',evidence_ids=[sid],summary='新車購入時のパック限定条件。通常修理との区別。',fields=fields,raw_names=['自転車修理'],store_ids=stores,scope='purpose_limited_chain_policy',limits='対象22店のDCMサイクル部門掲載に限定。一般修理・加入料・現地受付は未確認。'))
    data['fast_gap_review']={'grooming_pages':checked,'skipped_grooming_pages':skipped,'hourly_care_pages':hourly,'verified_portal_counts':dict(portal_counts),'source_count':sum(s['id'].startswith('fastgap:') for s in data['sources']),'records':sum(r.get('status')==STATUS for r in data['records']),'method':'取得容易・適用範囲明示の項目のみ。曖昧なものは未解決のまま。旧母数固定。'}
    DETAIL.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')
    RULES.write_text(json.dumps(rules,ensure_ascii=False,indent=2)+'\n')
    print('grooming pages',len(checked),'skipped',len(skipped),'hourly tables',len(hourly),'new records',data['fast_gap_review']['records'],'cycle stores',len(stores))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

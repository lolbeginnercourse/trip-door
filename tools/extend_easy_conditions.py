"""Second quick-source pass: verified complex day-care tables and provider service terms."""
import json,hashlib,re,subprocess,sys,unicodedata
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
RULEFILE=ROOT/'data/purpose-evidence-rules.json'
STATUS='easy_conditions_20261226'
PDF='store_specific_provider_pdf_service_reviewed'
DIRECT='store_specific_official_directory'
COMMON='provider_policy_for_verified_store'
def compact(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t))
# Individually reviewed exact table layouts: each amount is from the daytime
# column (before or after overnight columns depending on the individual sheet).
# A day billing unit is not a night.
DAY={
 '127':('2時間','大型犬30kg以下・中型犬15kg以下・中小型犬10kg以下・小型犬と猫5kg以下は各550円','4つの体重区分の犬および5kg以下の猫','2時間料金。以後の延長単価は未確認。'),
 '211':('1時間・1日','中型犬880円/時間・2,750円/日、小型犬550円/時間・2,200円/日','小型犬・中型犬。大型犬・猫は表の両区分で取扱なし。','1時間・1日料金。1日を宿泊とみなさない。'),
 '215':('1時間','大型犬1,100円〜、中型犬880円〜、小型犬550円〜、猫880円〜','犬、猫の価格掲載。大型犬はスタッフに確認。','最低表示額・1時間。体格差・繁忙期の追加料金に注意。'),
 '227':('2時間毎','5kg以下550円、6〜10kg1,100円、11〜15kg1,100円、16〜25kg2,200円、26〜39kg2,200円、40kg以上要相談','体重区分別の預かり案内、40kg以上は相談。犬猫の個別受付は確認。','2時間毎の掲載額。'),
 '239':('1時間・日額上限','猫・小型犬7.9kg以下440円/時間・日額上限2,200円、小型犬8〜14.9kg550円/時間・上限2,750円、中型犬6〜14.9kg660円/時間・上限3,300円、中型犬・大型犬15kg以上880円/時間・上限4,400円','掲載犬種・猫と体重区分。小型犬・中型犬の重量範囲は重複するため区分確認。','時間料金と1日最長料金を区別。'),
 '279':('1時間以内','15kg以上330円、中型犬330円、小型犬275円、猫取扱なし','犬の3区分。猫は短時間欄に取扱なし。','1時間以内、延長単価未確認。'),
 '310':('最初1時間・以降30分・日帰り','L25kgまで880円/最初1時間・440円/以降30分・4,400円/日、M15kgまで660円・330円・3,300円、S8kgまで550円・275円・2,750円（猫はSと同料金）','L・M・Sおよび猫の掲載料金。','最初1時間、以降30分ごと、日帰り営業時間内の3区分。'),
 '344':('最初1時間・以降30分・日帰り','M15kgまで660円/最初1時間・330円/以降30分・3,300円/日、S8kgまで550円・275円・2,750円（猫はSと同料金）','M・S・猫の掲載。L25kgまでの区分は取扱なし。','最初1時間、以降30分ごと、日帰り営業時間内の3区分。'),
 '348':('1時間以内','15kg以上330円、中型犬330円、小型犬275円、猫取扱なし','犬の3区分。猫は短時間欄に取扱なし。','1時間以内、延長単価未確認。'),
 '353':('1時間・日帰り','大型犬880円/時間・3,850円/日、中型犬550円/時間・2,750円/日、小型犬330円/時間・1,650円/日','犬の3区分。その他の動物の短時間受付は未確認。','1時間と日帰り料金。宿泊料金ではない。'),
 '356':('30分','中型犬350円・小型犬200円/30分、大型犬取扱なし、猫要相談','中型犬・小型犬。大型犬不可、猫相談。','30分につき。宿泊とは別。'),
 '361':('最初1時間・以降30分・日帰り','M15kgまで660円/最初1時間・330円/以降30分・3,300円/日、S8kgまで550円・275円・2,750円（猫はSと同料金）','M・S・猫の掲載。L25kgまでの区分は取扱なし。','最初1時間、以降30分ごと、日帰り営業時間内の3区分。'),
 '383':('当日営業時間内','小型犬DXルーム6,500円、中型犬4,400円、小型犬4,400円、猫取扱なし','小型・中型犬（体重基準：小型8kg未満、中型8kg以上15kg未満）。猫取扱なし。','当日預かり営業時間内。時間単価ではない。'),
 '389':('1時間・1日','中型犬550円/時間・2,750円/日、小型犬330円/時間・1,650円/日','中型犬・小型犬。大型犬・猫は両区分取扱なし。','1時間・1日料金。1日を宿泊とみなさない。'),
 '831':('1時間・日帰り','大型犬880円/時間・3,850円/日、中型犬550円/時間・2,750円/日、小型犬330円/時間・1,650円/日','犬の3区分。猫取扱なし。','1時間と日帰り料金。宿泊料金ではない。'),
}
# Distinctly hourly clauses and other shared notes kept separate.
def shared_notes(t):
    f=defaultdict(list)
    def add(k,v):f[k].append(v)
    if any(x in t for x in ('お預かり・お迎えは営業時間中に限','お預かり時間とお迎え時間は、当店の営業時間内','お預かりとお帰りは、当店の営業時間内')):add('service_hours','同じ料金表に預入・迎えは営業時間内と記載。短時間の最終受付枠は要確認。')
    if '完全予約制となっております' in t or '当店は予約制で行っております' in t:add('reservation','同じ料金表に予約制の案内。短時間への適用は窓口確認。')
    elif '予約の方を優先' in t:add('reservation','同じ料金表に予約優先の案内。短時間への適用は窓口確認。')
    if 'ワクチン接種証明書を必ずご持参' in t or 'ワクチン接種の証明書を必ずご持参' in t or '混合ワクチン及び狂犬病' in t or '狂犬病ワクチン・混合ワクチンの接種証明書' in t:add('bring_items','同じ料金表にワクチンの接種証明を求める記載。短時間預かりで必要な書類の詳細は要確認。')
    if '1年以内に接種した狂犬病ワクチン及び混合ワクチンの接種証明書' in t:add('bring_items','新規の場合の1年以内の狂犬病・混合ワクチン証明。短時間への適用は窓口確認。')
    if '生後120日以内の子犬・子猫' in t:add('prohibited','同料金表に生後120日以内・未接種・持病、治療・投薬中等の受付制限。短時間への適用は窓口確認。')
    if '狂犬病未接種の場合はお断り' in t:add('prohibited','未接種の場合は同料金表で受付不可と案内。短時間への適用は窓口確認。')
    if '高齢犬の場合や健康状態' in t:add('prohibited','高齢・健康状態により預かり不可の場合。短時間への適用は窓口確認。')
    if '24時間冷暖房完備' in t:add('equipment','同料金表に24時間冷暖房完備と記載。スタッフ常駐とは別。')
    if 'お預かり中に、万が一健康を害した場合' in t or 'お預かり中に、万が一健康を害した場合は' in t:add('procedure','体調不良時は緊急連絡先へ連絡して獣医治療。治療費は利用者負担と案内。短時間への適用は窓口確認。')
    return {k:' '.join(v) for k,v in f.items()}
def hotel_notes(t):
    f={}
    if 'ペットホテルは、ケージ数に限りがあります' in t:f['equipment']='ホテルのケージ数に限り。先着順案内、設置数不明。'
    if 'ゲージ飼いされていること前提' in t:f['eligible_user']='ケージ飼育に慣れていることが前提と掲載。'
    if 'お散歩は、お客様のご希望に応じて' in t or 'お散歩はご希望に応じて' in t:f['combination']='散歩は希望に応じて実施する案内。'
    if '散歩につきましては、天候や気温、その他体調を考慮し実施しない' in t:f['combination']='散歩は天候・気温・体調により実施しない場合あり。'
    if '散歩は、朝夕の1日2回となります。宿泊のワンちゃんのみ' in t:f['combination']='宿泊犬のみ朝夕2回の散歩を案内。一時預かり対象外。'
    if 'お散歩料金込の料金となります' in t:f['combination']='散歩料金込みの掲載案内。'
    if '年末年始、お盆、GWは特別料金' in t:f['fee_scope']='年末年始・お盆・GWは特別料金、通常価格と別。'
    if 'ハイシーズン期間のペットホテルは料金は、別途追加料金' in t:f['fee_scope']='繁忙期はホテル料金の追加徴収あり。'
    if 'チェックアウトが午後以降になる場合、1泊料金の半額' in t:f['fee_scope']=f.get('fee_scope','')+'午後以降のチェックアウトは1泊料金の半額追加。'
    if 'お預かり中に、万が一健康を害した場合' in t:
        f['procedure']='預かり中の体調悪化時は緊急連絡先へ連絡し、獣医治療。'
        if 'ご連絡がつかない場合は、獣医の指示にしたがって' in t:f['procedure']+='連絡不能時は獣医判断に従う。'
    if 'お客様の緊急連絡先は、3か所以上' in t:
        f['procedure']='緊急連絡先を3か所以上知らせる。'
        if '前払い制' in t:f['procedure']+='前払い制。'
        if '日数差額分の返金はできません' in t:f['procedure']+='早期迎えでも日数差額返金なし。'
    if 'ペットホテル利用承諾書に署名・捺印' in t:f['procedure']='ペットホテル利用承諾書への署名・捺印、本人確認書類提示。'
    if '料金は前払いにてお願いいたします' in t:f['procedure']='料金前払い。'
    if 'チェックイン・チェックアウトは、営業時間内(10:00~19:30)' in t:f['service_hours']='チェックイン・アウト10:00〜19:30。'
    return f
def main(pdfdir,srcdir,previous_dir,host_dir):
    d=json.loads(FILE.read_text());rules=json.loads(RULEFILE.read_text())
    d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
    d['condition_checks']=[c for c in d['condition_checks'] if not c.get('easy_conditions_review')]
    d['sources']=[s for s in d['sources'] if not s['id'].startswith('easycond:')]
    rules['rules']=[r for r in rules['rules'] if not r['id'].startswith('easycond_')]
    rules['sources']=[s for s in rules['sources'] if not s['id'].startswith('easycond_')]
    sources={s['id']:s for s in d['sources']}
    listed={s['store_id']:set(s['listings']) for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
    def add(i,svc,source,fields,scope=PDF,page=None):
        assert svc in listed[i],(i,svc)
        assert source in sources
        if fields:d['records'].append(dict(store_id=i,service_id=svc,source_id=source,fields=[dict(field=k,value=v,scope=scope,source_id=source,source_page=page,source_line=None) for k,v in fields.items()],price_examples=[],status=STATUS))
    def source(k):
        m=json.loads((srcdir/(k+'.json')).read_text());assert m['status']==200 and hashlib.sha256((srcdir/(k+'.html')).read_bytes()).hexdigest()==m['sha256']
        sid='easycond:'+k
        if sid not in sources:
            v=dict(id=sid,url=m['url'],title=m['title'],checked_jst=m['checked_jst'],sha256=m['sha256'],retrieval='direct_official_public_page_reviewed')
            sources[sid]=v;d['sources'].append(v)
        return sid
    hourly=[];hotel=[]
    for r in list(d['records']):
        i=r['store_id']
        if r['status']!='verified_provider_public_page' or r['service_id']!='pet_hotel' or not i.startswith('kohnan:'):continue
        n=i.split(':')[1]
        for ps in r.get('price_status',[]):
            sid=ps.get('source_id','')
            if not sid.endswith('pdf0') or ps['status'] not in ('parsed','no_unambiguous_target_price'):continue
            path=pdfdir/('kohnan-'+n+'-hotel-0.pdf')
            if not path.is_file():continue
            assert hashlib.sha256(path.read_bytes()).hexdigest()==sources[sid]['sha256']
            try:raw=subprocess.check_output(['pdftotext','-f','2','-l','2','-layout',str(path),'-'],stderr=subprocess.DEVNULL,text=True,timeout=12)
            except subprocess.CalledProcessError:continue
            text=unicodedata.normalize('NFKC',raw);head=compact(text[:420]);t=compact(text)
            if 'ホテル料金一覧' not in head or 'トリミング料金一覧' in head:continue
            if n in DAY and 'pet_temporary_care' in listed[i]:
                unit,fee,user,scope=DAY[n];assert '預かり' in head and '税込' in head
                f={'provider':r.get('provider_name','公式予約窓口')+'の個店料金表に一時預かりの掲載。','fee':fee+'（税込）','fee_scope':scope,'eligible_user':user,'quantities':'料金単位：'+unit+'。受付・最大預かり時間は別確認。'}
                if n=='227':f['combination']='一時預かりは食事・散歩サービスなしと個店表に明記。'
                if n in ('310','344','361'):f['combination']='散歩は宿泊犬のみ。一時預かりには付かない。'
                add(i,'pet_temporary_care',sid,f,page=2)
                add(i,'pet_temporary_care',sid,shared_notes(t),COMMON,2);hourly.append(n)
            elif n=='313' and 'pet_temporary_care' in listed[i] and '一時預かり:お預かり時間が1時間を過ぎた場合は30分単位' in t:
                add(i,'pet_temporary_care',sid,{'provider':r.get('provider_name','公式予約窓口')+'の料金表に一時預かり案内。','fee_scope':'1時間超は30分刻みで加算。金額は未確認。','quantities':'1時間超は30分単位の料金計算。'},page=2);add(i,'pet_temporary_care',sid,shared_notes(t),COMMON,2);hourly.append(n)
            # Hotel-only further clauses, only if an overnight column is
            # explicitly identified rather than a day/initial-day ambiguity.
            if re.search(r'1泊(?:2日|料金|\(税込\)|につき)',head):
                fields=hotel_notes(t)
                if fields:add(i,'pet_hotel',sid,fields,page=2);hotel.append(n)
    # Alice official price sheet names exact address and phone; associated
    # Petland directory has same phone and registration numbers, desk-only
    # trimming hours are separately scoped.
    a=source('alice_price');ah=source('alice');pl=source('petland_nishi');i='dcm:03_3006'
    add(i,'pet_hotel',a,{'provider':'ペットショップ アリス（DCM西岡店1F、011-855-1121）の専門窓口。','eligible_user':'犬・猫と小鳥、うさぎ、ハムスターの掲載料金。犬は小ケージ5kg以下、中ケージ10kg以下、サークル20kg以下。高齢・療養・感染症等は相談。','fee':'犬5kg以下2,750円、10kg以下3,850円、20kg以下4,950円、猫3,850円、小鳥小1,980円・大2,530円、うさぎ2,530円、ハムスター1,980円（ホテル掲載額・税込）。','fee_scope':'税込ホテル料金。先払い、一時預かり3時間までは半額、超える場合は1泊料金と同額（当該窓口のみ）。','reservation':'ホテル専用LINE予約窓口を掲載。空き未確認。','prohibited':'高齢犬猫・療養中・療養直後・感染症キャリアは受付不可の場合あり。','service_hours':'ホテル受付営業時間10:00〜19:00。夜間のスタッフ在否は未確認。','equipment':'冷暖房・冷蔵庫冷凍庫。うさぎ用ケージ、トイレ、給水器、牧草入れ、食器を用意。','carry_in':'小鳥・ハムスターはケージごと。うさぎのケージ持込は申告。','bring_items':'有効な混合・狂犬病ワクチン証明、1食ずつ小分けした普段のフード、猫のトイレ砂、散歩用首輪等。小鳥は必要に応じヒーターと覆い。','procedure':'料金前払い。受付を事前に済ませることも可。','combination':'犬の散歩は朝晩2回まで。うさぎ預かり中の爪切り税込770円を案内。'},DIRECT)
    add(i,'pet_grooming',a,{'provider':'ペットショップ アリス（DCM西岡店1F）の専門窓口。','eligible_user':'犬種別コース、猫は被毛別のシャンプー料金例あり。猫カット料金は横棒表示のため受付は未確認。','fee':'例：スムースチワワのシャンプー4,150円、トイプードル5kg以下シャンプー5,500円・カット込み7,900円、短毛猫シャンプー7,700円〜（表示価格）。','fee_scope':'大型犬は目安で体格・毛量・カット有無により変動。施術時間から2時間以上の預かりは1匹1,100円。','carry_in':'ノルバサン持参の場合は同シャンプー追加料金なし。','reservation':'専用LINE予約案内。単品コースも要予約。','prohibited':'12歳以上の犬、噛む・暴れる・病気のある子は断る場合あり、危険な場合は中止し返金なし。','equipment':'ミラブルプロアルファ導入、基本料金で使用すると案内。','combination':'シャンプー・カット時に各種追加コース選択可。','procedure':'予約から10分超過かつ連絡なしの場合は取消。遅刻・取消は予約時刻までに連絡。','bring_items':'初回は有効な接種ワクチン・狂犬病証明書を持参。','quantities':'トイプードルは5kg以下・5〜8kg・8kg以上の料金区分。'},DIRECT)
    add(i,'pet_grooming',pl,{'service_hours':'同住所・同電話のペットランド店舗公式（登録番号857・858）：トリミング・爪切り等の対応時間10:00〜18:00。希望日時は電話で予約状況確認。'},DIRECT)
    # Petit Maria confirms exact address and named both services in directory;
    # its standard care flow is provider-wide, not local availability or quote.
    pc=source('petit_service');pk=source('petit_karakida');pd=source('petit_dir')
    for i,dsrc,name,hr,phone in [('dcm:13_0304',pk,'多摩唐木田店','10:00〜19:00','080-6974-0996'),('kohnan:227',pd,'横浜港北センター南店','10:00〜20:00','045-947-0919')]:
        for svc in ('pet_hotel','pet_grooming'):
            if svc not in listed[i]:continue
            add(i,svc,dsrc,{'provider':'ペットショップ プチマリア '+name+'（所在地・専門店名を照合）。','service_hours':'提供者の店舗営業時間'+hr+'、電話'+phone+'。個別受付時間・空きは確認要。'},DIRECT)
            if svc=='pet_hotel':
                f={'eligible_user':'公式の直営店共通案内：犬種・年齢・体重を確認。中大型犬は受入困難な場合があり、超大型犬は断る場合あり。小動物は要相談。','reservation':'ホテル完全予約制。','prohibited':'超大型犬は受入不可の場合あり。','quantities':'ホテル宿泊コースは1泊2日から、一時預かりコースは1時間からの共通案内（個店確認）。','procedure':'予約時に犬種・年齢・体重を確認する。'}
            else:
                f={'eligible_user':'提供者共通案内は犬対象、猫のシャンプー・カットは行わない。猫のその他の単品サービスは別確認。','prohibited':'猫のシャンプー・カットは提供者共通案内で非提供。','reservation':'事前予約が必要。','worker':'トリマー学校卒業のトリマーによる施術案内。','combination':'シャンプーコースに爪切り、肛門腺絞り、耳掃除、足裏バリカン、リボン又はバンダナ。カットコースは全身カットを追加。オプションは店舗別。'}
            add(i,svc,pc,f,COMMON)
        if 'pet_temporary_care' in listed[i]:
            add(i,'pet_temporary_care',pc,{'reservation':'直営店のホテルは完全予約制。一時預かりコースの枠・対象は要確認。','quantities':'提供者共通案内の一時預かりは1時間から。個店料金は別根拠。','provider':'同住所のプチマリア'+name+'がホテルの提供を案内。'},COMMON)
    # Official Petland operator expressly describes hotel service at all
    # branches. Directory-identified branches are matched by host address;
    # grooming is covered only where an individual listing actually names it.
    ph='provider-extra:petland_hotel';pt='provider-extra:petland_trim'
    for key,sid in [('petland_hotel',ph),('petland_trim',pt)]:
        path=previous_dir/(key+'.html')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==sources[sid]['sha256']
    branch_ids={'dcm:03_3002':'gap2:land_kiba','dcm:03_3004':'provider-extra:ishikawa','dcm:03_3009':'gap2:land_miyamae','dcm:03_3011':'provider-extra:hassamu','dcm:03_3012':'gap2:land_atsubetsu','dcm:03_3006':pl}
    for i,bsid in branch_ids.items():
        if 'pet_hotel' in listed[i]:
            add(i,'pet_hotel',ph,{'worker':'ペットランドの全店向けホテル案内では専門ドッグトレーナーが預かる。個店の勤務・常駐時間は未確認。','quantities':'ホテル1晩以上、数時間の一時預かりの全店向け案内。個店料金・制度は異なる。'},COMMON)
        if i in ('dcm:03_3002','dcm:03_3004','dcm:03_3009','dcm:03_3006') and 'pet_grooming' in listed[i]:
            add(i,'pet_grooming',pt,{'worker':'担当トリマーによる施術の共通案内。','procedure':'施術前に健康状態と希望を確認。施術後に皮膚等の状態をカルテで伝える共通案内。','combination':'トリミングコースにシャンプー・カット、爪切り、耳掃除、肛門腺絞りを含む共通案内。個店コース確認。'},COMMON)
    for i,bsid,hrs,phone in [('dcm:03_3004',branch_ids['dcm:03_3004'],'10:00〜19:00','0138-47-3100'),('dcm:03_3011',branch_ids['dcm:03_3011'],'10:00〜19:00','011-671-2220')]:
        if 'pet_hotel' in listed[i]:add(i,'pet_hotel',bsid,{'service_hours':'ペットランド個店営業時間'+hrs+'、電話'+phone+'。ホテルの専用受付枠は別確認。'},DIRECT)
        if i=='dcm:03_3004':
            for svc in ('pet_grooming','pet_temporary_care'):
                if svc in listed[i]:add(i,svc,bsid,{'service_hours':'ペットランド個店営業時間'+hrs+'。個別受付は別確認。'},DIRECT)
            if 'pet_temporary_care' in listed[i]:add(i,'pet_temporary_care',ph,{'worker':'提供者のホテル案内で専門ドッグトレーナーが預かる。','quantities':'数時間の一時預かりの案内、細かな時間単位・料金は個店で確認。'},COMMON)
    # Complete 13-page directory inspection. The whitelist contains only
    # manually matched host name + municipality/lot/floor. Missing icons
    # never prove non-availability; multiple providers remain distinct.
    from lxml import html
    page_matches={1:['153'],7:['289','89','168'],8:['44','41','151','78'],9:['321','144','204','147','124'],10:['309','215','85'],11:['121','286','347'],12:['207','341','802','338','180']}
    ss={x['store_id']:x for x in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
    def normalize(x):return unicodedata.normalize('NFKC',x).replace(' ','').replace('　','')
    kcontact=source('kowa_contact');matched=[]
    def contact(i,svc):
        add(i,svc,kcontact,{'reservation':'コーワペッツの共通案内ではサービス予約は店舗へ電話、同社問い合わせフォームでは不可。他の公式予約経路は別確認。','procedure':'コーワペッツの予約手続きは利用店舗への電話。個店の受付条件は確認要。'},COMMON)
    for pg,ids in page_matches.items():
        p=srcdir/('kowa_list_'+str(pg)+'.html');sid=source('kowa_list_'+str(pg));root=html.parse(str(p))
        for n in ids:
            i='kohnan:'+n;s=ss[i];name=normalize(s['official_name']).replace('コーナン','')
            cards=[a for a in root.xpath('//a[@class="c-card-block__block"]') if normalize(''.join(a.xpath('.//div[@class="c-card-block__title"]/text()'))).replace('ペットプラザ','')==name];assert len(cards)==1,(pg,n)
            a=cards[0];addr=normalize(''.join(a.xpath('.//div[@class="c-card-block__address"]//text()')))
            # All these specific addresses were reviewed against the host snapshots.
            hrs=normalize(''.join(a.xpath('.//div[@class="c-card-block__time"]//text()')))
            phone=normalize(''.join(a.xpath('.//div[@class="c-card-block__tel"]//text()')))
            alts=a.xpath('.//img/@alt')
            for svc,jp in [('pet_hotel','ホテル'),('pet_grooming','トリミング')]:
                animals=[animal for animal,x in [('犬','ワンちゃん'),('猫','ネコちゃん')] if any(x+jp+'のサービスを実施' in t for t in alts)]
                if not animals or svc not in listed[i]:continue
                add(i,svc,sid,{'provider':'コーワペッツ公式店舗一覧「ペットプラザ'+name+'」に当該サービスの掲載。所在地：'+addr+'。','service_hours':'提供者公式ディレクトリの店舗営業時間'+hrs+'、電話'+phone+'。個別サービス受付時刻・空きは別確認。','eligible_user':'同提供者の個店一覧に'+'・'.join(animals)+'向けの当該サービスを掲載。掲載がない動物の受付可否と個別条件は未確認。'},DIRECT)
                contact(i,svc);matched.append([i,svc,sid,a.get('href')])
    # Prior verified Kowa DCM stores, not merely pet sales.
    for r in list(d['records']):
        if r.get('status')=='provider_followup_20261226' and r['store_id'].startswith('dcm:') and r['source_id'].startswith('gap2:kowa_') and r['service_id'] in ('pet_hotel','pet_grooming'):
            contact(r['store_id'],r['service_id'])
    # Host specialty-counter listing with explicit paid service description
    # and exact four stores on operator's official Benben directory.
    bstores=['dcm:03_3011','dcm:03_3012','dcm:03_3108','dcm:03_3206']
    observations={r['store_id']:r for r in json.loads((ROOT/'data/direct-store-observations-20261226.json').read_text())['stores']}
    def host_source(i):
        sid='direct:'+i
        b=(host_dir/('dcm-'+i.split(':')[1]+'.html')).read_bytes()
        assert hashlib.sha256(b).hexdigest()==observations[i]['source_html_sha256']
        return sid,b
    for i in bstores:
        sid,body=host_source(i);txt=html.fromstring(body)
        content=compact(' '.join(txt.xpath('//body//text()')))
        assert '合鍵・表札・Tシャツ・印鑑などの作成' in content and '承っております(有料)' in content
        for svc in ('key_making','nameplate_making'):
            if svc in listed[i]:add(i,svc,sid,{'provider':'店舗公式のDCM便利屋ベンベン併設専門窓口。','worker':'ベンベン窓口担当。','fee':'有料との店舗公式案内。個店の具体額は未確認。'},'direct_store_listing_condition')
    # Exact service desk time in the host's own opening-hours table.
    for i,svc,v in [('dcm:03_4203','pet_hotel','ペットサービス10:00～19:00'),('dcm:03_4203','pet_grooming','ペットサービス10:00～19:00'),('dcm:03_3206','staff_wood_processing_workshop','マイスター工房(木材加工)受付時間 9:30～18:00'),('dcm:03_4302','staff_wood_processing_workshop','マイスター工房(木材加工)受付時間 月～土曜日10:00～18:00、日曜日9:30～18:00')]:
        sid,body=host_source(i)
        assert any(compact(v) in compact(h['value']) for r in d['contexts'] if r['store_id']==i for h in r['opening_hours'])
        add(i,svc,sid,{'service_hours':'店舗公式の部門・サービス受付案内：'+v+'。休業日・当日の空きは別確認。'},'direct_store_listing_condition')
    # PRO explicit current listing + brand-specific terms, not other store types.
    z=json.loads((srcdir/'pro_hem.json').read_text());assert z['status']==200 and hashlib.sha256((srcdir/'pro_hem.html').read_bytes()).hexdigest()==z['sha256']
    rs='easycond_pro_hem'
    rules['sources'].append(dict(id=rs,url=z['url'],title=z['title'],checked_jst=z['checked_jst'],sha256=z['sha256'],retrieval='direct_official_public_page_reviewed'))
    fields={'quantities':'当店購入ズボン1枚から、複数枚可。','same_day':'注文が多い場合は日数がかかる場合あり。即日完了を保証しない。','prohibited':'商品によって裾上げができない場合あり。','procedure':'購入したズボンについて係員へ確認。'}
    rules['rules'].append(dict(id='easycond_pro_hem_rules',chain='kohnan',service_id='hemming',evidence_ids=[rs],summary='コーナンPROの裾上げ案内。',fields=fields,raw_names=[],store_ids=['kohnan:644'],scope='chain_policy_for_listed_service',limits='PRO関目店の現行掲載とブランド一般案内の照合。店舗個別の受付・仕上がりは要確認。'))
    d['easy_conditions_review']={'daycare_pdf_rows':hourly,'overnight_pdf_rows':hotel,'kowa_directory_matches':matched,'added_records':sum(r.get('status')==STATUS for r in d['records']),'added_sources':sum(s['id'].startswith('easycond:') for s in d['sources']),'notes':'明示された範囲の追加のみ。日帰りと宿泊、共通案内と個店を区別。'}
    FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n');RULEFILE.write_text(json.dumps(rules,ensure_ascii=False,indent=2)+'\n')
    print(d['easy_conditions_review'])
if __name__=='__main__':main(*(Path(x) for x in sys.argv[1:5]))

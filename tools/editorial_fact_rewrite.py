"""Editorial projection: transform reviewed source wording into independently
structured facts. This does not grant permission or resolve site terms.
Do not infer applicability or remove a substantive restriction. Keep URL,
date, status, scope, and historical raw source records separate.
"""
from collections import Counter
import re

# Audit markers are candidates, not a copyright or legal test.
SOURCE_VOICE = re.compile(
    r'お客様[にのをはが]|いただけます|いたします|お日にちをいただき|'
    r'お済みのお客様|ご了承(?:ください|下さい)|お申し込みください|ご利用頂けます|'
    r'当店では|当社では|弊社では|お待ちしております|詳しくはこちら|'
    r'お申込OK|ご案内いたします|承ります|しております|くださいませ'
)
# Reviewed, context-specific phrasing. No deletion of date, quantity,
# eligibility or a negative statement. Ordinary factual labels are unchanged.
REPLACEMENTS = (
    ('※22:00～翌6:00まではBizSPOTアプリにて本人確認がお済みのお客様のみご利用いただけます。','夜間（22:00～翌6:00）はBizSPOTアプリの本人確認完了が利用条件。'),
    ('清潔で快適な空間にて 皆様のご利用お待ちしております。',''),
    ('年末年始も休まず24時間営業しております。','年末年始も24時間営業の予定。'),
    ('※10月～12月の一部土日祝日につきましては、9時から営業いたします。 詳しくは店舗までお問い合わせください。','10～12月の土日祝は一部の日程で9時開店（日程は店舗へ確認）。'),
    ('営業時間を変更しております。','特別営業時間：'),
    ('下記日程は特別営業時間：','特別営業時間：'),
    ('お客さまにはご不便をおかけいたしますが、ご理解賜りますようよろしくお願い申し上げます。',''),
    ('お客様へはご迷惑をおかけいたしますが、ご了承ください。',''),
    ('現在臨時休業しております。 営業再開日が決まり次第ご案内いたします。','確認日時点の公式告知：臨時休業中。再開日は公式案内待ち。'),
    ('ショッピングセンターの駐車場をご利用いただけます','商業施設の駐車場を利用可'),
    ('の駐車場をご利用いただけます','の駐車場を利用可'),
    ('の駐車場 をご利用いただけます','の駐車場を利用可'),
    ('駐車場をご利用いただけます','駐車場を利用可'),
    ('提携駐車場もご利用いただけます','提携駐車場も利用可'),
    ('本館の駐車場ではございません','本館駐車場は対象外'),
    ('お支払をされたお客様に1時間分の サービス券をお渡し','支払いをした利用者に1時間の駐車サービス券'),
    ('お買い上げのお客様に無料駐車券サービスあり','購入時に無料駐車券を発行'),
    ('三井ショッピングパークカードをお持ちのお客様','三井ショッピングパークカード保有者'),
    ('詳しくみる',''),
    ('当店購入タイヤ&ホイール','当該店舗で購入したタイヤ・ホイール'),
    ('お客様のタイヤを預かると説明するが','利用者のタイヤ保管を案内する一方、'),
    ('ご来店の際は、お電話でご確認いただけますと幸いです。','来店前に電話で営業日を確認。'),
    ('近鉄南駐車場(最寄り)・近鉄パーキングビルが提携しております。','提携先：近鉄南駐車場（最寄り）・近鉄パーキングビル。'),
    ('お買い物当日3,000円(税込)以上のレシートで２時間無料です。','当日の購入額3,000円（税込）以上のレシートで駐車2時間無料。'),
    ('※中古買取のみご利用の場合は優待ございません。 ご了承くださいませ。','中古買取のみの場合は駐車優待の対象外。'),
    ('10:00～21:00年末年始も！ ！ 休まず！ ！ 営業いたします！ ！','10:00～21:00。年末年始も休業日なしの予定。'),
    ('通常営業時間を','通常営業時間：'),
    ('定休日を毎週木曜日と変更させていただきます。','定休日は毎週木曜。'),
    ('と変更させていただきます。','に変更。'),
    ('営業いたします','営業'),
    ('営業しております','営業'),
    ('休業いたします','休業'),
    ('休業とさせていただきます','休業'),
    ('閉店いたします','閉店'),
    ('営業時間を短縮いたします','短縮営業'),
    ('年末年始の営業につきましては、下記の期間を休業','年末年始の休業期間'),
    ('買取は20時までの営業とさせていただきます','買取の終了時刻は20時'),
    ('18時までの営業とさせていただきます','18時で営業終了'),
    ('店舗の営業時間と携帯電話の受付可能時間は異なりますので、詳細は店舗へ直接お問い合わせくださいませ。 Googleマップで混雑状況をみる','店舗の営業時間と携帯電話の受付時間は別。受付時間は店舗に確認。'),
    ('年末年始は営業時間が異なる場合がございます','年末年始は営業時間が変動する場合あり。'),
    ('たまプラーザテラス店は、靴修理、時計電池交換等も承ります。 ＊傘修理は作業出来かねます、ご了承ください。','たまプラーザテラス店：靴修理・時計電池交換に対応。傘修理は非対応。'),
    ('*東武船橋店は染め直しの取り扱いはございません。 恐れ入りますが、染め直しのご利用の場合は他店舗をご利用くださいませ。','東武船橋店：染め直しは非対応。染め直しは別の店舗へ。'),
    ('上記時間での受付対応はできかねます。','休憩時間中は受付不可。'),
    ('※天災、交通機関の乱れ等、諸事情により急遽営業時間に変更が発生する場合がございます。 最新の営業時間につきましては、公式HPをご確認下さいませ。','天災・交通機関の乱れ等により営業時間が変動する場合あり。最新の営業時間は公式案内で確認。'),
    ('一般のお客様が','一般利用者が'),
    ('一般のお客様の','一般利用者の'),
    ('WEBなら24時間・土日祝もお申込OK','Web申込み：24時間・土日祝も受付。'),
    ('出張買取スタッフがご自宅まで取りに伺います／店舗に持ち帰り後日清算','出張買取：訪問回収し、店舗で後日精算。'),
    ('出張買取スタッフがご自宅まで伺います／梱包不要','出張買取：訪問対応、梱包不要。'),
    ('宅配買取箱に詰めて送るだけ／送料無料','宅配買取：箱詰めして発送、送料は無料と案内。'),
    ('店舗出張買取受付中！','店舗の出張買取受付あり。'),
    ('出張買取受付中！','出張買取受付あり。'),
    ('宅配買取サービス受付中','宅配買取受付あり。'),
    ('詳しくはこちら',''),
    ('※出張買取では家具のお取扱いがございません。','出張買取の対象外：家具。'),
    ('※本・CD・DVD・Blu-rayは30点から受付となります。','本・CD・DVD・Blu-ray：30点以上で受付。'),
    ('受付・集荷を停止いたします','受付・集荷を休止'),
    ('受付、集荷を停止いたします','受付・集荷を休止'),
    ('受付を停止いたします','受付を休止'),
    ('集荷を停止いたします','集荷を休止'),
    ('集荷は停止いたします','集荷を休止'),
    ('集荷は休止いたします','集荷を休止'),
    ('受付は休止いたします','受付を休止'),
    ('お電話がつながりませんのでご注意ください。','期間中は電話受付なし。'),
    ('お売りいただけるお客様は2時間無料となります。','売却時は駐車2時間無料。'),
    ('お売りいただけるお品物をお持ちいただいたお客様は、エレベーター直結の地下・屋上駐車場が便利です。','売却品を持参する場合：地下・屋上駐車場はエレベーター直結。'),
    ('※地下・屋上駐車場は21：00にて閉鎖となりますのでご注意ください。','地下・屋上駐車場は21:00閉鎖。'),
    ('駐輪場も770台完備しております。','駐輪場：770台。'),
    ('【スタッフ在店しております♪】',''),
    ('100L以上からご注文受付いたします。','注文量の下限：100L。'),
    ('お声掛けは省略させて頂きます。','配達時の声掛けなし。'),
    ('新規でご登録いただいた会員様の初回の配送には１０日ほどお日にちをいただきます。','新規会員の初回配送は約10日。'),
    ('ポリ缶のみの宅配は承れません（アクアカードはご利用いただけません）。','ポリ缶だけの宅配は不可（アクアカード利用不可）。'),
    ('★2階以上の宅配いたします。 【別途料金：1缶あたり250円】（エレベーター無しは3階まで）','2階以上への配送：追加250円/缶、エレベーターなしの場合は3階まで。'),
    ('★ポリ1・2缶でも宅配いたします。 【別途料金：1回につき250円】','ポリ缶1～2缶も配送可（追加250円/回）。'),
    ('集合住宅のお客様で、ポリ缶をエントランス等へ出していただくお客様は、必ずポリ缶に部屋番号または名前を明記ください。','集合住宅でポリ缶を入口等に置く場合は、缶に部屋番号または氏名の記入が必要。'),
    ('定期宅配は毎月7〜13日の配送となります。','定期配送：毎月7～13日。'),
    ('定期配送は11月〜3月のみになります。','定期配送の対象期間：11～3月。'),
    ('※第1類医薬品は薬剤師がいる時間のみ販売しております。','第1類医薬品の販売は薬剤師の在店時間に限る。'),
    ('当店ではスマートフォンには非対応、カメラのみ','カメラのみ対応。スマートフォンは対象外'),
    ('※電話番号をよくお確かめの上、お掛け間違えのないようお願い申し上げます',''),
    ('当社購入必須ではない','同社での購入は必須ではない'),
    ('個人のお客さまが撮影したフィルム','個人利用者が撮影したフィルム'),
    ('当社取扱商品','同社取扱商品'),
    ('当社直営店舗として','運営会社の直営店舗として'),
    ('当店以外で買った物の運搬不可','他店購入品の運搬は不可'),
    ('受付時に当店コード','受付時に該当店舗のコード'),
    ('当店掲示で確認','店舗内の掲示で確認'),
    ('各種当店例','各種店舗の例'),
    ('営業時間の最新情報につきましてはこちらをご覧ください。','最新の営業時間は公式案内で確認。'),
    ('年末年始の営業時間を下記の通り変更させていただきます。','年末年始の特別営業時間：'),
    ('定休日とさせていただきます。','定休日。'),
    ('9:00までは資材コーナー側出入り口をご利用ください。','9:00までは資材コーナー側の出入口を使用。'),
    ('提携駐車場はございませんので周辺の駐車場をご利用ください。','提携駐車場なし。周辺の駐車場を利用。'),
    ('お車でご来店の際は近隣駐車場をご利用ください。','車で来店する場合は近隣駐車場を利用。'),
    ('お子さま向けランドセルのご来店予約は、こちらをご覧ください。','子ども向けランドセルの来店予約は公式案内を参照。'),
    ('※当面の間、時短営業とさせていただきます','当面は短縮営業'),
    ('当店検査ラインで','当該店の検査ラインで'),
    ('当店の個別案内','該当店舗の個別案内'),
    ('当店は現行店舗一覧にも掲載','該当店舗は現行店舗一覧にも掲載'),
    ('全作業を当店内で実施すること','全作業を該当店舗内で実施すること'),
    ('土日祝は当店ご利用で追加2時間無料','土日祝は当該店利用で駐車追加2時間無料'),
    ('当店の2026年12月30日まで','当該店舗の2026年12月30日まで'),
    ('当店商品企画','該当店舗の商品企画'),
)

def factual_text(v):
    if not isinstance(v,str): return v
    for old,new in REPLACEMENTS:
        if old in v:v=v.replace(old,new)
    # Store-specific hotel restriction. Preserve the original threshold
    # relationship and species qualifier exactly; don't infer AND/OR.
    v=re.sub(r'※([^、]+?)店では、体長(\d+)cm、体高(\d+)cm（猫(\d+)cm）以上のペットをお預かりすることができませんのでご了承ください。',
             r'\1店の公式サイズ基準：体長\2cm、体高\3cm（猫\4cm）以上のペットは預かり不可。',v)
    v=re.sub(r'(受付[、・]商品のお渡しについては)(\d+)時まで承ります。\s*(\d+)時まで店内ご見学いただけます。',r'受付・商品受取は\2時まで。店内見学は\3時まで。',v)
    return v.strip()

def accea(v):
    if 'アクセアカフェ東京駅八重洲店は、改装のため下記の日程' in v:
        return ('通常は24時間営業（土日祝を含む）、22:00～翌6:00はBizSPOTアプリの本人確認完了が利用条件。'
                '特別日程：カフェは2026/12/27 16:00から12/29の改装終了後まで休業予定。'
                '併設のアクセア東京駅八重洲店は12/19・12/27通常営業との告知、12/28・12/29休業予定。'
                'カフェは12/30～2027/1/4に24時間営業予定。公式告知には12/27の日付と曜日の不一致があるため、利用前に日程を公式窓口で照合。')
    if 'アクセアカフェ本町店 一時休業のお知らせ' in v:
        return ('通常は24時間営業（年中無休）。22:00～翌6:00はBizSPOTアプリの本人確認完了が利用条件。'
                '改装休業の告知対象：2026/12/16 18:00～12/17 8:00（過去の予定）。'
                '年末年始の営業予定：12/29 0:00～24:00、12/30 0:00～19:00、12/31～2027/1/3は各日10:00～19:00、1/4 8:00～24:00。')
    if '清潔で快適な空間にて' in v and '年末年始の営業時間のお知らせ' in v:
        return '年末年始の営業予定：2026/12/28～12/30は各日8:00～22:00、12/31～2027/1/3は休業、1/4は8:00～22:00。'
    return factual_text(v)

def model_list(v):
    if not v.startswith('料金表の機種一覧：'):return v
    # Technical model identifiers are facts. Use a new alphabetic index
    # instead of reproducing the provider's presentation order.
    models=v.split('：',1)[1].split('、')
    return '公式料金表の掲載機種（名称順）：'+'、'.join(sorted(set(x.strip() for x in models if x.strip()),key=str.casefold))

def listing(v,brand):
    if brand=='ヨドバシカメラ' and '／' in v:
        # Keep actionable facts, group by use instead of reproducing the
        # floor-by-floor sequence, and remove identical duplicate entries.
        v=factual_text(v)
        if v.count('／')>=8:
            cats=[('加工・修理',r'修理|貼り替え|貼り付け|現像|プリント|ダビング|フォト|印刷|証明写真|写真'),('購入・相談・受取',r'相談|受け取り|受取り|お渡し|買取|カウンター|受付|購入|販売'),('試用・体験',r'試打|ゲーム|ガチャ|アミューズ'),('施設・その他',r'.')]
            gr={k:[] for k,_ in cats}
            for x in set(y.strip(' 。') for y in v.split('／') if y.strip(' 。')):
                for k,p in cats:
                    if re.search(p,x):gr[k].append(x);break
            return '；'.join(k+'：'+'、'.join(sorted(xs)) for k,xs in gr.items() if xs)
    if brand=='郵便局' and '取扱い：' in v and '用途別の掲載取扱い' not in v:
        # Counters and factual service names, independent category order.
        pre,items=v.split('取扱い：',1)
        if '窓口：' in pre and len(items)>70:
            gr={'郵便・荷物':[],'金融・ATM':[],'保険':[],'その他':[]}
            for x in re.split(r'、(?![^（）]*）)',items.strip('。 ')):
                if re.search(r'保険|年金保険',x):k='保険'
                elif re.search(r'郵便|ゆうパック|印紙|内容証明|e発送',x):k='郵便・荷物'
                elif re.search(r'貯金|ATM|為替|振替|振込|国債|投資信託|年金|口座|財形|払込|簡易払|通帳|送金|カード',x):k='金融・ATM'
                else:k='その他'
                gr[k].append(x)
            return pre.strip()+' 用途別の掲載取扱い：'+'；'.join(k+'：'+'、'.join(sorted(set(xs))) for k,xs in gr.items() if xs)
    return v

def rewrite_value(brand,field,v):
    if not isinstance(v,str):return v
    if brand=='靴専科' and field=='address':
        if 'お車でご来店のお客様へ' in v and '東山公園駅' in v:
            return '〒464-0807 愛知県名古屋市千種区東山通4-1-1 STARRY PLACE 1F。地下鉄東山公園駅1番出口から徒歩3分。駐車優待：会計1,100円以上が条件、周辺リパーク駐車場の滞在時間に応じた返金・サービス券の案内あり。'
        if '苦楽園口駅' in v and '店舗裏のコインパーキング' in v:
            return '〒662-0075 兵庫県西宮市南越木岩町8-13 苦楽園口第1ビル。阪急甲陽線苦楽園口駅から徒歩20秒。店舗裏の三井リパーク利用案内あり。'
        if '高崎駅西口ペガサス駐車場' in v:
            return '〒370-0052 群馬県高崎市旭町37-6 アーキ・ビルディング101。JR高崎駅西口から徒歩2分、高島屋高崎店西口側。高崎駅西口ペガサス駐車場のサービス券はスタッフに確認。'
    if brand=='アクセア' and field=='opening_hours':return accea(v)
    if brand=='iCracked' and field=='equipment':return model_list(v)
    if field in ('service_list','equipment_list') and brand in ('ヨドバシカメラ','郵便局'):
        v=listing(v,brand)
    if brand=='ビバホーム' and '駐車台数5000台' in v:
        return '駐車場5,000台。基本無料1時間、購入または利用額1,000円以上で追加4時間無料。5時間以降は100円/30分。駐車券を持参し、利用施設で駐車サービススタンプを受ける。'
    if brand=='Coo&RIKU' and '夏季期間は室内が高温' in v:
        return '平日11:00～20:00、土日祝10:00～20:00（いずれも最終受付19:30）。夏季は建物内の温度が上がりやすく、気温・天候により営業時間が変動する場合あり。来店前に店舗へ確認。'
    if brand=='コメリ' and '灯油宅配エリア表' in v:
        v=v.replace('受注センターへお問い合わせください','受注センターへの確認が必要').replace('備考欄を確認してください。','（公式備考参照）').replace('土、日、祝日配送なし','土日祝は配送なし。').replace('注文宅配の場合は200Ｌ以上の給油が必要です。','注文配送：200L以上。').replace('屋内のタンクには給油が出来ません。','屋内タンクへの給油不可。').replace('屋内タンクには給油が出来ません。','屋内タンク給油不可。').replace('100L未満のタンクは定期宅配できません。','定期配送対象外：100L未満のタンク。')
    return factual_text(v)

def apply_projection(d):
    """Mutate a fresh deserialized projection. Preserve source metadata and
    every observation. Return counts useful for editorial verification."""
    counts=Counter(); stores=set();brands=set()
    for s in d['stores']:
        b=s['brand']
        for lab,fields in [('',s['fields']),*s['services'].items()]:
            for field,rows in fields.items():
                for r in rows:
                    for key in ('value','qualifier'):
                        old=r.get(key,'')
                        if not old:continue
                        new=rewrite_value(b,field,old) if key=='value' else factual_text(old)
                        if new!=old and new:
                            r[key]=new;counts[(b,field,key)]+=1;stores.add(s['id']);brands.add(b)
        # Do not let the same promotional formal-name phrase survive the
        # directory title, even if its separate factual field was rewritten.
        for key in ('name','address'):
            old=s.get(key,'')
            if not old:continue
            new=rewrite_value(b,key,old)
            if new!=old and new:s[key]=new;counts[(b,key,'directory')]+=1;stores.add(s['id']);brands.add(b)
    return {'changed_values':sum(counts.values()),'stores':len(stores),'brands':len(brands),
            'by_field':[{'brand':b,'field':f,'part':p,'count':n} for (b,f,p),n in sorted(counts.items())]}

def apply_legacy_detail(detail, replacements=None):
    """Target one reviewed source-derived opening-hours note, preserving the
    captured weekly schedule and seasonal warning without the provider voice."""
    count=0
    for ctx in detail.get('contexts',[]):
        for r in ctx.get('opening_hours',[]):
            v=r.get('value','')
            if '当店ご利用のお客様には、ご不便をおかけいたしますが' in v and '冬季特別営業時間' in v:
                r['value']=('取得週の公式掲載：土～木曜は9:00～20:00、金曜は特別営業時間として休業表示。'
                            '冬季（1月～2月末日）の特別営業時間は9:00～19:00。')
                if replacements is not None:replacements[v]=r['value']
                count+=1
            elif '2026年7月と8月の金曜日と土曜日は閉店時間を20時としております' in v:
                r['value']=('取得週の公式掲載：土～木曜10:00～19:00、金曜は特別営業時間として休業表示。'
                            '2026年7～8月の金・土曜は閉店20:00との過去の夏季案内。')
                if replacements is not None:replacements[v]=r['value']
                count+=1
    return count

def audit_public_voices(out):
    """Scan rendered visible text. Markers are review leads, not legal findings."""
    from html.parser import HTMLParser
    class Visible(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True);self.hidden=[];self.parts=[]
        def handle_starttag(self,tag,attrs):
            if tag in ('script','style','nav','footer'):self.hidden.append(tag)
        def handle_endtag(self,tag):
            if self.hidden and tag==self.hidden[-1]:self.hidden.pop()
        def handle_data(self,data):
            if not self.hidden:self.parts.append(data)
    rows=[];n=0
    for p in sorted(out.rglob('*.html')):
        n+=1
        parser=Visible();parser.feed(p.read_text(encoding='utf-8'))
        # Entirely self-authored interface notice, not provider language.
        body=' '.join(parser.parts).replace('JavaScriptが無効でも、下の比較結果をご覧いただけます。','')
        matches=SOURCE_VOICE.findall(body)
        if matches:rows.append({'path':str(p.relative_to(out)),'hits':len(matches)})
    return {'html_count':n,'candidate_pages':len(rows),'marker_count':sum(r['hits'] for r in rows),'pages':rows,
            'note':'公式の一人称・宣伝調の表現を抽出する検査。著作権・利用許諾・規約の適法性を証明しない。'}

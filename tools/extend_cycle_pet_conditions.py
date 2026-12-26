"""Third quick-source pass; operator identity, current tariff and pet-desk details."""
import hashlib,json,re,sys
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='cycle_pet_conditions_20261226'
DIRECT='store_specific_official_directory'
COMMON='provider_policy_for_verified_store'
HOST='direct_store_listing_condition'
def main(srcdir,hostdir):
    d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
    d['sources']=[s for s in d['sources'] if not s['id'].startswith('cycpet:')]
    sources={s['id']:s for s in d['sources']}
    stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
    def add(i,svc,sid,fields,scope=COMMON,line=None):
        assert svc in stores[i]['listings'] and sid in sources,(i,svc,sid)
        if fields:d['records'].append({'store_id':i,'service_id':svc,'source_id':sid,'fields':[dict(field=k,value=v,scope=scope,source_id=sid,source_line=line,source_page=None) for k,v in fields.items()],'price_examples':[],'status':STATUS})
    def source(k):
        m=json.loads((srcdir/(k+'.json')).read_text());assert m['status']==200 and hashlib.sha256((srcdir/(k+'.html')).read_bytes()).hexdigest()==m['sha256']
        sid='cycpet:'+k
        if sid not in sources:
            title=html.fromstring((srcdir/(k+'.html')).read_bytes().decode('utf-8','replace')).xpath('//title/text()')
            v=dict(id=sid,url=m['url'],title=' '.join(title) or m['title'],checked_jst=m['checked_jst'],sha256=m['sha256'],retrieval='direct_official_public_page_reviewed')
            sources[sid]=v;d['sources'].append(v)
        return sid
    def txt(k):return (srcdir/(k+'.txt')).read_text()
    matched=d['cycle_operator_check']['matched']
    h_ids=[i for i,v in matched.items() if 'HELLO CYCLING' in v]
    n_ids=[i for i,v in matched.items() if 'ドコモ・バイクシェア' in v]
    # Cross-check the original host's explicit operator-to-address table.
    assert 'HELLO CYCLING サービス提供店舗' in txt('k_share') and 'ドコモ・バイクシェア サービス提供店舗' in txt('k_share')
    assert len(h_ids)==14 and len(n_ids)==7
    hf=source('h_faq');hr=source('h_res');ht=source('h_ret');hp=source('h_price')
    for phrase in ('1アカウントにつき1台','メールアドレスの登録とSMS認証','原則24時間営業','スマートフォンもしくはタブレット','自転車は年齢制限はございません'):
        assert phrase in txt('h_faq')
    assert '予約は10分間有効' in txt('h_res') and '30分以内に返却' in txt('h_ret')
    rates=[];direct_ids=[]
    for i in h_ids:
        n=i.split(':')[1]
        add(i,'bike_share',hf,{'eligible_user':'HELLO CYCLING共通：アプリで会員登録。自転車は年齢制限なし、電動サイクルは16歳以上・年齢認証・交通ルールテスト合格が必要（車種別）。','bring_items':'HELLO CYCLING：スマートフォン又はタブレット、メールアドレス・SMS認証、決済方法。','quantities':'HELLO CYCLING：1アカウントにつき同時1台。','service_hours':'HELLO CYCLING：ステーションは原則24時間。ただし個店ポートの営業時間・休業日はアプリで確認。','worker':'HELLO CYCLING：利用者がアプリで操作し、自転車を借りて返却する。','prohibited':'HELLO CYCLING：満車又は非対応車種のポートへの返却不可。レンタル中のステーション内一時駐輪を避ける。'})
        add(i,'bike_share',hr,{'reservation':'HELLO CYCLING：貸出予約はアプリで10分間有効、予約中無料。','same_day':'HELLO CYCLING：アプリからその場又は遠隔で当日の貸出予約。空き車両が必要。','procedure':'HELLO CYCLING：ステーションと車両を選択、決済方法を確認して予約、解錠から返却完了まで課金。'})
        add(i,'bike_share',ht,{'delivery':'HELLO CYCLING：返却先ラックを30分前から予約可能。30分経過で取消、満車の場合は別ポートを確認。'})
        add(i,'bike_share',hp,{'fee_scope':'HELLO CYCLING：エリア・車種別。利用前にアプリの車両ごとの料金を確認。1分未満の秒数切上げ。'})
        key='hc_'+n
        if n!='345' and (srcdir/(key+'.html')).is_file():
            lines=txt(key).splitlines();assert lines[17].startswith('コーナン')
            sid=source(key);direct_ids.append(n)
            info={'equipment':'HELLO CYCLING公式個別ポート詳細に当店の自転車貸出・返却ステーションが掲載。駐輪空き・車両台数は変動。'}
            money={x for x in lines if '¥' in x}
            if {'¥160/30分まで','(+ ¥160/15分)','¥2,500/12時間'}<=money:
                info['fee']='HELLO CYCLING個別ポートに掲載の車両料金例：最初30分160円、以降15分160円、12時間2,500円。車両・時点で異なる。'
                rates.append(n)
            add(i,'bike_share',sid,info,DIRECT)
        elif n in ('144','52'):
            k='h_osaka' if n=='144' else 'h_kobe'
            name='コーナン天王寺店' if n=='144' else 'コーナン灘大石川店'
            addr='大阪府大阪市阿倍野区天王寺町南1-3-10' if n=='144' else '兵庫県神戸市灘区下河原通5-1-8'
            assert name+'\n'+addr+'\n最大駐輪可能台数\n5\n台' in txt(k)
            add(i,'bike_share',source(k),{'equipment':'HELLO CYCLING公式ステーション一覧に設置・最大駐輪5台の掲載。空き台数ではない。','quantities':'HELLO CYCLING公式ステーションの最大駐輪5台。空きは変動。'},DIRECT)
            direct_ids.append(n)
    ng=source('doc_guide')
    assert '30分間ポート枠を確保' in txt('doc_guide') and '会員登録に必要なもの' in txt('doc_guide')
    for i in n_ids:
        n=i.split(':')[1]
        # Host directory confirms named operator, not that any particular port is operational.
        region='osaka' if n in ('101','144','78','166') else {'153':'tokyo','279':'kawa','227':'yoko'}[n]
        rkey='doc_'+region+'_now';sid=source(rkey)
        add(i,'bike_share',ng,{'eligible_user':'ドコモ・バイクシェア（NOLL）共通：d・Google・Appleいずれかのアカウントで会員登録、支払い方法登録。特定小型原付は別条件。','bring_items':'NOLL：スマートフォン、外部アカウント、クレジットカード（d払い時不要）。','reservation':'NOLL：利用中、返却ポートを30分間予約可能。満車・営業時間外は不可。空きがあれば返却予約なしでも返せる。','same_day':'NOLL：アプリ会員登録後、現場で対応車両を解錠して利用開始。空き・営業時間は別確認。','worker':'NOLL：利用者が操作端末またはアプリで解錠・施錠・返却を行う。','procedure':'NOLL：車両状態とバッテリーを確認して解錠。利用途中の一時駐輪も利用時間に算入し、返却時はアプリで完了通知を確認。','service_hours':'NOLL共通の24時間利用案内。ポートによって営業時間や返却制限があるため当店ポートの現況を確認。','delivery':'NOLL：対応するポートへ返却、満車の場合返却予約不可。','prohibited':'NOLL：放置禁止区域や非対応ポートへの返却は不可。'})
        if region=='osaka':
            assert '2026年12月1日' in txt(rkey) and '99\n円/10分' in txt(rkey)
            fee='NOLL大阪エリア（旧大阪バイクシェア）の税込案内：従来型の電動アシスト自転車99円/10分、新型通常120円/10分（掲載キャンペーン99円/10分）。3時間900円、6時間1,500円の時間パス。'
            qty='NOLL大阪：3時間・6時間パス、月額利用等。時間パスは次回乗車に自動適用し取消不可。'
        else:
            assert '2027年1月5日' in txt(rkey) and '165\n円/30分' in txt(rkey)
            fee='NOLL'+{'tokyo':'東京広域','kawa':'川崎','yoko':'横浜'}[region]+'エリアの税込案内（2027年1月4日までの現行掲載）：電動アシスト自転車165円/最初30分、以降30分毎165円、月額3,300円。2027年1月5日に改定予定。'
            qty='NOLL：現行の30分単位の1回利用、月額プラン・当日23:59までのコンビニパス。2027年1月5日改定予定。'
        add(i,'bike_share',sid,{'fee':fee+'。コーナンの設置案内上のNOLL対象店、当日の稼働と実車両はアプリで確認。','fee_scope':'NOLLのエリア別料金、別事業者HELLO CYCLINGには適用しない。','quantities':qty,'provider':'旧ドコモ・バイクシェアは現行NOLL案内。コーナンの設置一覧で照合した事業者。ポート稼働は別確認。'})
    # Department-specific hours from the exact host official table; avoid
    # using aquatic/small-animal-only hours as grooming/hotel hours.
    obs={s['store_id']:s for s in json.loads((ROOT/'data/direct-store-observations-20261226.json').read_text())['stores']}
    desk=[]
    for i,s in stores.items():
        if not i.startswith('dcm:'):continue
        p=hostdir/(i.replace(':','-')+'.html')
        if not p.is_file():continue
        root=html.parse(str(p))
        h=root.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," rt_cf_s_petshop_business_hour ")]')
        sv=root.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," rt_cf_s_petshop_service ")]')
        if len(h)!=1 or len(sv)!=1:continue
        hrs=h[0].text_content().strip()
        if not re.search(r'\d{1,2}:\d\d[～〜]\d{1,2}:\d\d',hrs):continue
        if '（' in hrs:
            match=re.search(r'(\d{1,2}:\d\d[～〜]\d{1,2}:\d\d)\s*（(?:わんちゃん・ねこちゃん|犬・猫|犬猫)）',hrs)
            if not match:continue
            hrs=match[1]+'（犬猫部門）'
        sid='direct:'+i
        if sid not in sources:continue
        assert hashlib.sha256(p.read_bytes()).hexdigest()==obs[i]['source_html_sha256']
        table=sv[0].getparent().getparent()
        phone=table.xpath('.//tr[contains(@class,"rt_cf_s_petshop_tel_no_exists")]//a[starts-with(@href,"tel:")]/text()')
        phone='・'.join(x.strip() for x in phone if re.search(r'\d{2,4}-\d',x))
        for svc,jp in [('pet_hotel','ペットホテル'),('pet_grooming','トリミング')]:
            if svc in s['listings'] and jp in sv[0].text_content():
                add(i,svc,sid,{'service_hours':'公式の同一ペットショップ欄に当サービスを掲載、専門窓口営業時間'+hrs+('、電話'+phone if phone else '')+'。個別施術・預入・迎えの最終受付は別確認。'},HOST,h[0].sourceline)
                desk.append([i,svc])
    # Lovers Dog: exact host in Morioka and old address in Ageo with
    # matching current registration business name + telephone; make
    # address discrepancy explicit rather than importing it.
    l=source('lover_service')
    assert 'その全ての店舗' in txt('lover_service') and '1時間ごと' in txt('lover_service')
    for i,k,name,phone,note in [('dcm:03_3207','lover_ageo','PCP埼玉上尾店','048-871-9556','提供者ページの旧住所表示は現行DCMと異なるが、DCM公式の同一屋号・電話と一致。所在地は現行DCMを優先。'),('dcm:03_3108','lover_mori','ペットエキスポ盛南店 犬猫コーナー','019-635-6155','現行DCMと名称・住所・電話一致。')]:
        assert phone in txt(k)
        sid=source(k);scope=COMMON if i.endswith('3207') else DIRECT
        for svc in ('pet_grooming','pet_hotel'):
            add(i,svc,sid,{'provider':'ラバーズ・ドッグ公式掲載 '+name+'。'+note,'service_hours':'提供者店舗10:00〜19:00、電話'+phone+'。サービス最終受付は別確認。'},scope)
        add(i,'pet_grooming',l,{'eligible_user':'犬・猫の施術について毛質・皮膚の状態によりシャンプー・コンディショナーを相談。','reservation':'店舗に電話で予約、予約優先。','worker':'トリマーが担当。','bring_items':'初回トリミング時、1年以内のワクチン証明書提示。','procedure':'犬種・皮膚状態に合わせ相談。使用器具は滅菌消毒。','combination':'爪切り、耳掃除、肛門腺絞り、足裏バリカン、足周りカットから選択できるケア案内。','equipment':'施術器具を滅菌消毒。シャンプー種類の掲載あり。'})
        add(i,'pet_hotel',l,{'eligible_user':'犬猫のお預かり案内。個店の対象・年齢は個別確認。','equipment':'冷暖房完備、ホテル室の消毒。','quantities':'1泊ごと及び1時間ごとの預かりの共通案内。','bring_items':'毎回1年以内のワクチン証明、食べ慣れたフード、リード、首輪又はハーネス、必要に応じ食器・玩具・タオル。','carry_in':'フード・リード・首輪の持込。食器・タオルは店舗でも用意。','combination':'朝夕の散歩、希望があれば雨天時は室内運動。','reservation':'電話で予約・問い合わせ案内。','worker':'提供者スタッフが世話。'})
    # DisOne FC affiliation and exact department identity, not assumed chain
    # terms; Osugi direct named operator at Natori.
    j=source('japell');o=source('osugi')
    for i,name,phone in [('dcm:03_3003','ディスワン稲田店','0155-47-5611'),('dcm:03_3101','ディスワン名取店','022-383-3929')]:
        assert name in txt('japell') and phone in txt('japell')
        for svc in ('pet_grooming','pet_hotel'):
            add(i,svc,j,{'provider':'ジャペルパートナーシップサービスの公式FC一覧掲載「'+name+'」（DCM個店名・住所照合）。電話'+phone+'。'},DIRECT)
            if i.endswith('3101'):add(i,svc,o,{'provider':'有限会社ペットの大杉の個店公式ページにディスワン名取店、同一住所・電話・動物取扱登録番号を掲載。'},DIRECT)
    d['cycle_pet_review']={'hello_stores':h_ids,'hello_official_ports':direct_ids,'hello_port_price_examples':rates,'hello_port_address_conflict':['kohnan:345'],'noll_stores':n_ids,'pet_desk_rows':desk,'lovers_dog_stores':['dcm:03_3207','dcm:03_3108'],'disone_stores':['dcm:03_3003','dcm:03_3101']}
    FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
    print(d['cycle_pet_review'],len([r for r in d['records'] if r.get('status')==STATUS]))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

"""Scoped delivery, tax timing and paired steel-transport observations."""
import json,sys,hashlib,collections,re,unicodedata
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
P='mdst:'; STATUS='municipal_delivery_steel_20261226'
DIRECT='store_specific_provider_reviewed';LOCAL='dated_local_service_directory_reference';CHAIN='chain_policy_for_listed_service'
LAW='national_policy_not_store_confirmed';COL='store_co_listing_not_combination_confirmed'
def main(base):
    d=json.loads(FILE.read_text()); d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
    p=read_purpose(ROOT)
    m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
    snap={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
    sources={s['id']:s for s in d['sources']}; added=set();summary=collections.Counter()
    def txt(k):return (base/(k+'.txt')).read_text()
    def source(k,ext='html',kind='direct_official_public_page_reviewed'):
        sid=P+k;md=json.loads((base/(k+'.json')).read_text());b=(base/(k+'.'+ext)).read_bytes()
        assert md['status']==200 and md['sha256']==hashlib.sha256(b).hexdigest(),k
        if sid not in sources:
            sources[sid]=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=kind)
            d['sources'].append(sources[sid])
        return sid
    def add(i,svc,k,fields,scope=DIRECT,ext='html',page=None,also=False,kind='direct_official_public_page_reviewed'):
        assert (i,svc) in m
        fs=[]
        for f,v in fields.items():
            key=i,svc,f
            existing=m[i,svc]['fields'].get(f,[])
            was=f in m[i,svc]['unknown_fields'] or (bool(existing) and all(x.get('source_id','').startswith(P) for x in existing))
            if was and key not in added or also:
                fs.append(dict(field=f,value=v,scope=scope,source_id=source(k,ext,kind),source_page=page))
                if was and key not in added:summary[scope]+=1;added.add(key)
        if fs:d['records'].append(dict(store_id=i,service_id=svc,source_id=source(k,ext,kind),fields=fs,price_examples=[],status=STATUS))
    # The 2026-11 revised NTA Q&A gives a precise legal deadline; this is NOT a
    # promise that a particular branch is open, or that a customer receives a refund that day.
    qa=txt('nta_qa').split('\f')[44]
    assert '譲渡した日と同一の日' in qa and '承認免税手続事業者' in qa and '令和８年11月改訂' in txt('nta_qa')
    assert 'その販売の際に次の所定の手続' in txt('nta') and '事業者は、免税購入対象者本人から旅券等の提示' in txt('nta')
    tax=[]
    for (i,svc),r in m.items():
        if svc!='tax_free_service': continue
        tax.append(i)
        add(i,svc,'nta_qa',{'same_day':'国税庁2026年11月改訂Q&A問24：承認免税手続事業者に委託する場合、購入日と同じ日に免税手続カウンターで手続が必要。翌日手続ではその取引の免税適用不可。個店の受付時間・委託有無・当日の返金は未確認。'},LAW,'pdf',45,kind='direct_official_public_guidance_reviewed')
        add(i,svc,'nta',{'worker':'国の制度では販売事業者が購入者資格・旅券情報を確認し購入記録を提供。承認免税手続事業者への事務委託も可能。個店の担当者や受付機・委託先は未確認。'},LAW)
        if i=='dcm:02_4563':
            add(i,svc,'nta',{'combination':'国の制度では同日・同一購入者が同じ承認免税手続カウンターで複数対象店の合算手続をする場合、税抜5,000円以上の下限判定に合算可能。なんば店の委託・他店合算は未確認。'},LAW)
    # Co-listed services are documented as a comparison lead, never an established combined transaction.
    steel=[]
    for (i,svc),r in m.items():
        if svc!='steel_cut':continue
        k='steel_'+i.split(':')[1];t=txt(k);s=snap[i];ev=s['listings']['truck_rental']['evidence']
        variants=[x['raw_name'] for x in ev]
        assert '鋼材カット' in t and all(x in t for x in variants) and '鋼材カット' in s['listings']['steel_cut']['evidence'][0]['raw_name'],(i,variants)
        steel.append(i)
        add(i,svc,k,{'combination':'公式個店に有料鋼材カットと'+ '・'.join(variants)+'（無料表示）を併記。購入・加工・運搬を相談する候補。加工品の積載可否・荷台寸法・免許・同日貸出は未確認。'},COL)
    # Older official store opening columns confirm general visitors, NOT a promise to accept all steel cut requests.
    for i,k,phrase,day in [('kohnan:644','sekime_col','一般のお客様も、ぜひコーナンPRO関目店をご利用ください','2023年9月20日'),('kohnan:807','takao_col','もちろん一般のお客様のご利用もOKです','2024年10月23日')]:
        assert phrase in txt(k) and day in txt(k) and '鋼材カット' in txt('steel_'+i.split(':')[1])
        add(i,'steel_cut',k,{'eligible_user':day+'の公式開店時の紹介で一般のお客様も店舗（PRO売場）を利用できると明示。鋼材加工自体の資格・受付対象者・現在の利用条件は未確認。'},'dated_store_official_reference')
    # Exact store's plant-only delivery policy, not a generic all-items delivery tariff.
    i='kohnan:804';t=txt('garden_delivery')
    assert all(x in t for x in ['店頭でのお支払い時','大阪市内','1,100円（税込）','火・木・土・日','高さ２ｍ以内','佐川急便・ヤマト運輸','440円～2,640円','チャーター便','室内への設置は行っておりません','商品到着後2日以内','グラングリーン大阪'])
    add(i,'product_delivery','garden_delivery',{'eligible_user':'植物の配達は店頭で支払う際に依頼可能。代引きは受付なし。持込品や別店舗購入品は未確認。',
      'reservation':'植物購入時の店頭会計で配送を受付。自社便は配送件数に上限あり、宅配便は時間枠指定、大型品は都度見積もり。事前予約日数・当日の配送可否は未確認。',
      'service_hours':'植物の自社配送（大阪市内）は火・木・土・日曜午後、時刻指定不可。宅配便は時間枠指定。店頭受付時間とは別。',
      'worker':'植物配送は大阪市内の自社便、全国（離島除く）の佐川急便・ヤマト運輸、2m超等のチャーター便、ブーケは大阪市内自社便・市外ヤマト便を案内。',
      'prohibited':'植物・花の配達は代引不可、形状・重量・遠方によって断る場合あり。玄関渡しのみ、室内設置なし。植物・花の返品交換なし（劣化破損は到着後2日以内に連絡）。不在返却時は返却送料請求、商品返金なし。',
      'quantities':'自社便と宅配便は高さ2m以内、2m超・異形はチャーター見積もり（形・重量・区域により受付不可）。自社便1日件数に上限、具体数は非公開。',
      'combination':'植物配送の玄関先引渡しに限定し、室内設置は行わない。購入後植え替えと配送の一体受付は未確認。'})
    add(i,'product_delivery','garden_delivery',{'fee':'植物の自社便（大阪市内）基本税込1,100円から。宅配便はサイズ・地域で決定し箱代440〜2,640円（明記当該額、税区分別記なし）。大型品都度見積もり。ブーケ市外はヤマト便の別見積もり。',
       'fee_scope':'自社配送の大阪市内1,100円〜と、全国宅配便の別料金・箱代、2m超等チャーター見積もりを区別。植物以外に転用しない。',
       'provider':'店舗の自社配送、佐川急便、ヤマト運輸、チャーター便を配送方式別に明示。',
       'delivery':'植物は大阪市内自社便、全国（離島除く）宅配便、2m超・異形チャーター。玄関渡し、室内設置なし。'},also=True)
    # The municipal/social welfare sources report local historical conditions.
    # Match names, current official phone/address, service listing; do not
    # silently transfer the old EC price to in-person orders.
    for i,k,phone,checks in [
       ('kohnan:44','nara_store','0742-36-8157',['三条大路２丁目３番２１号','商品配送サービス']),
       ('kohnan:121','kashihara_store','0744-21-7657',['膳夫町','商品配送サービス']),
       ('dcm:03_3103','kitakami_store','0197-61-4600',['藤沢','商品配達'])]:
        assert phone in txt(k) and all(x in txt(k) for x in checks)
    kind='direct_local_public_service_directory_reviewed'
    assert '配達受付は' in txt('nara2').split('\f')[7] and '即日配達可' in txt('nara2').split('\f')[7] and '1,000円(税別)' in txt('nara2').split('\f')[7]
    add('kohnan:44','product_delivery','nara2',{'eligible_user':'奈良市公開PDF（2022年8月作成ファイル）掲載時点、ご来店の方対象。現行資格・利用条件は未確認。',
      'same_day':'奈良市2022年8月資料の掲載時点、即日配達可との案内。現在の即日受付・配送枠は未確認。',
      'service_hours':'奈良市2022年8月資料では配達受付が水曜午前・金曜午後・日曜午後。店舗営業時間と別、現在の受付曜日は未確認。'},LOCAL,'pdf',8,kind=kind)
    add('kohnan:44','product_delivery','nara2',{'fee':'奈良市2022年8月資料掲載時点、重量等により税別1,000円から。現行料金不明。',
      'fee_scope':'奈良市2022年8月資料掲載時点、重量等によって配達料金が異なる。現行見積もり別確認。',
      'delivery':'奈良市2022年8月資料掲載時点、日用品・DIY用品を奈良市内（山間部除く）へ配達。現行範囲は未確認。'},LOCAL,'pdf',8,also=True,kind=kind)
    a=txt('kashihara').split('\f')[13]
    assert '橿原香久山店' in a and '応相談' in a and '橿原市内' in a and '0744-21-7657' in a
    add('kohnan:121','product_delivery','kashihara',{'reservation':'橿原市社協2024年8月資料による掲載時点の受付・配達日時は応相談。現行配送日時・予約条件は未確認。',
      'service_hours':'橿原市社協2024年8月資料では受付・配達日時は応相談と掲載。固定窓口時間・現在の受付は未確認。'},LOCAL,'pdf',14,kind=kind)
    add('kohnan:121','product_delivery','kashihara',{'delivery':'橿原市社協2024年8月資料では日用品全般、橿原市内への配達と掲載。現在の区域・商品条件は未確認。資料の7,700円送料無料/660円はEC料金と同額のため店頭配送料金として確定しない。'},LOCAL,'pdf',14,also=True,kind=kind)
    # Kitakami 2025 network order route has since closed; record dated separate path, not present store delivery.
    assert 'DCM北上藤沢店' in txt('kitakami') and '①ネット注文' in txt('kitakami') and '5,000円未満の場合、660円' in txt('kitakami')
    add('dcm:03_3103','product_delivery','kitakami',{'procedure':'北上市社協2025年1月31日資料にネット注文・市内全域の配達が掲載。旧DCMオンラインは2026年12月閉店告知済みのため、この旧ネット注文経路を現行受付・店頭配送の条件に適用しない。現在の店頭配達は個店確認。'},LOCAL,'pdf',1,also=True,kind=kind)
    # Explicitly scoped coupon presentation; not a mandatory document for ordinary delivery.
    assert '配達基本料金割引クーポン' in txt('plus') and 'レジ担当者にクーポンを使う旨お声がけの上、スマホ画面をお見せください' in txt('app')
    assert '配達等のサービス料金' in txt('coupon') and '2026/12/21（月）～12/31（木）' in txt('coupon')
    source('plus')  # corroborating official listing of the dedicated delivery coupon
    coupons=[]
    for (i,svc),r in m.items():
        if r['chain']!='kohnan' or svc!='product_delivery':continue
        coupons.append(i)
        # gardens plant shipping has an exact store-specific protocol and no evidence
        # that its charges qualify for the general delivery-basic-fee coupon.
        if i=='kohnan:804':continue
        add(i,svc,'app',{'bring_items':'配達基本料金割引クーポンが個店で利用可能な場合：コーナンアプリの画面を担当者に提示し確認後に使用。通常配達の必要書類は未確認。'},'purpose_limited_chain_policy')
        add(i,svc,'coupon',{'fee_scope':'2026年12月31日までの一般商品向け200円引・10%引クーポンは配達等サービス料金を割引対象外と明記。配達基本料金専用クーポンと別、適用店と対象商品を要確認。'},'purpose_limited_chain_policy',also=True)
    # A limited floral-delivery option exists only in identified floral departments.
    assert '全国へ配送を承ります（有料）' in txt('flower') and '店舗により実施しているサービスが異なる' in txt('flower')
    floral=[]
    for (i,svc),r in m.items():
        if svc!='plant_wrapping' or not any(x.get('source_id','').startswith('notephoto:flower_') for x in r['fields'].get('provider',[])):continue
        floral.append(i)
        add(i,svc,'flower',{'delivery':'照合済みDCMフラワーショップの共通案内に全国への有料配送あり。ただし店舗によってサービスが異なる。ラッピング済み商品の配送可否・送料・受付店は未確定。'},'provider_policy_for_verified_store')
    # Toyota chain-wide recovery category, with store listing but no specific contractor.
    assert '段ボール、新聞、雑誌類及び紙類などの回収' in txt('csr_hold') and '店舗により回収品目が異なる' in txt('csr_hold')
    add('dcm:01_0308','paper_recycling','csr_hold',{'carry_in':'DCMの共通回収案内には段ボール・新聞・雑誌等の紙類を記載。豊田店の古紙無料回収掲載と照合。品目ごとの持込可否・分別条件は個店未確認。',
        'fee_scope':'豊田店公式は古紙回収を無料表示。DCM共通紙類回収の品目は店舗差あり。古着や他品目、回収数量による条件は未確認。'},CHAIN)
    d['municipal_delivery_steel_review']={'tax_law_stores':tax,'steel_co_listed_stores':steel,'delivery_coupon_candidates':coupons,'floral_provider_stores':floral,'source_ids':sorted(s for s in sources if s.startswith(P)),'added_by_scope':dict(summary)}
    FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
    print(dict(summary),len(added))
if __name__=='__main__':main(Path(sys.argv[1]))

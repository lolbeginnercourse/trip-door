"""Refine saved source receipts, not live booking systems.
Mixed PDF pages are never treated as one service. Curated clauses are checked
against the archived source hash and exact identifying terms before use.
Usage: python -m tools.refine_store_conditions /tmp/pet-conditions /tmp/condition-correction-sources /tmp/trip-door-direct-pages
"""
import json,sys,hashlib,re,subprocess,unicodedata
from pathlib import Path
from collections import defaultdict
from lxml import html
from tools.extract_store_provider_detail import address_key,norm
ROOT=Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n')
def normalize(s):return unicodedata.normalize('NFKC',s)
def contains(s,terms):
    return all(norm(t) in norm(s) for t in terms)
def run(pet,extra,direct):
    path=ROOT/'data/store-detail-additions-20261226.json';d=read(path)
    store={x['store_id']:x for x in read(ROOT/'data/listing-snapshot.json')['stores']}
    sources={s['id']:s for s in d['sources']}; receipts={}
    for f in pet.glob('*.json'):
        j=read(f);sid=f"booking:{j['store_id']}:{j['type']}"
        receipts[sid]=f.with_suffix('.html')
        for n,p in enumerate(j.get('pdfs',[])):
            if 'sha256' in p:receipts[sid+f':pdf{n}']=pet/p['file']
    for f in direct.glob('*.json'):
        j=read(f);receipts['direct:'+j['store_id']]=f.with_suffix('.html')
    def source_file(sid):
        f=receipts[sid]
        if sha(f.read_bytes())!=sources[sid]['sha256']:raise ValueError('source hash '+sid)
        return f
    def new_source(sid,name,title):
        j=read(extra/(name+'.json'));f=extra/(name+'.html')
        if j['status']!=200 or sha(f.read_bytes())!=j['sha256']:raise ValueError(name)
        source=dict(id=sid,url=j['url'],title=title,checked_jst=j['checked_jst'],retrieval='direct_official_service_html',sha256=j['sha256'])
        if sid not in sources:d['sources'].append(source)
        sources[sid]=source;receipts[sid]=f
        return html.fromstring(f.read_bytes())
    def raw_page(sid,page):
        return normalize(subprocess.check_output(['pdftotext','-layout',str(source_file(sid)),'-']).decode()).split('\f')[page-1]
    # Discard prior automated whole-page extraction on mixed pages or outdated
    # booking directories. Re-insert only explicitly assigned service clauses.
    mixed_ids=set();removed=0
    page_cache={}
    for r in d['records']:
        kept=[]
        for f in r['fields']:
            if f['scope']=='store_specific_provider_pdf':
                key=(f['source_id'],f['source_page'])
                if key not in page_cache:page_cache[key]=raw_page(*key)
                pg=page_cache[key]
                mixed=bool(re.search('トリミング料金|トリミング価格|シャンプー料金',pg) and re.search('ホテル料金|ホテル価格|ペットホテル|宿泊料金',pg))
                if mixed:
                    mixed_ids.add((r['store_id'],r['service_id']));removed+=1;continue
                if r['status']=='provider_price_source_not_current_booking_list':
                    f={**f,'scope':'provider_price_pdf_not_current_directory'}
            kept.append(f)
        r['fields']=kept
    # Remove the refinement's own rows for deterministic reruns.
    d['records']=[r for r in d['records'] if r['status']!='scoped_condition_refinement']
    d['condition_checks']=[]
    groups={}
    def add(i,svc,field,value,sid,terms,page=None,line=None,scope='store_specific_provider_reviewed'):
        if i not in store or svc not in store[i]['listings'] and (i,svc) not in (('kohnan:804','plant_repotting'),('dcm:03_0137','diy_class')):
            raise ValueError('unlisted '+i+' '+svc)
        if page:
            key=(sid,page)
            if key not in page_cache:page_cache[key]=raw_page(*key)
            raw=page_cache[key]
        else:raw=html.fromstring(source_file(sid).read_bytes()).text_content()
        if not contains(raw,terms):raise ValueError('missing evidence '+str((sid,terms)))
        rec=groups.setdefault((i,svc,sid),dict(store_id=i,service_id=svc,source_id=sid,fields=[],price_examples=[],status='scoped_condition_refinement'))
        f=dict(field=field,value=value,source_id=sid,source_line=line,scope=scope)
        if page:f['source_page']=page
        if f not in rec['fields']:rec['fields'].append(f)
        return f
    def check(i,svc,q,status,reason,f):
        d['condition_checks'].append(dict(store_id=i,service_id=svc,question_id=q,status=status,reason=reason,
            source_id=f['source_id'],source_page=f.get('source_page'),source_line=f.get('source_line'),scope=f['scope']))
    def pdf(i,svc,field,value,terms,check_args=None):
        # The hotel and grooming directions use their own verified linked receipts.
        sid=f'booking:kohnan:{i}:'+('trimming' if svc=='pet_grooming' else 'hotel')+':pdf0'
        f=add('kohnan:'+str(i),svc,field,value,sid,terms,page=1,scope='store_specific_provider_pdf_service_reviewed')
        if check_args:check('kohnan:'+str(i),svc,*check_args,f)
        return f
    H='pet_hotel';G='pet_grooming'
    # Each clause was assigned by its actual table/section, not by PDF filename.
    for i in (205,248):
        pdf(i,H,'eligible_user','犬・猫は1〜8歳が対象。', ['お預かりできる','1歳','8歳まで'],('hotel_age_10','condition_excluded','公開対象年齢は1〜8歳。'))
        pdf(i,H,'bring_items','1年以内のワクチン証明書（犬は狂犬病も）と普段の食事・用品を持参。',['1年以内','狂犬病','フード'])
        pdf(i,H,'fee_scope','宿泊料金に散歩を含む。天候・実施方法の条件は原表確認。',['宿泊料金にはお散歩'])
        pdf(i,G,'fee_scope','週末（土日祝）は500円加算、サイズ・被毛状態で料金変動。',['土日祝','500円','被毛の状態'])
    pdf(205,H,'eligible_user','犬・猫の宿泊料金区分あり。年齢・接種条件確認。',['ネコちゃん','1泊2日'],('hotel_cat','listing_candidate','猫の宿泊料金区分あり。受付条件・空き未確認。'))
    pdf(248,H,'eligible_user','猫の宿泊料金区分あり。1〜8歳など条件確認。',['ネコちゃん','1泊2日'],('hotel_cat','listing_candidate','猫の宿泊料金区分あり。受付条件・空き未確認。'))
    pdf(253,H,'eligible_user','猫の宿泊料金区分あり。予約ページでは最大3泊4日。',['ネコちゃん','1泊2日'],('hotel_cat','listing_candidate','猫の宿泊料金区分あり。最大3泊4日等の条件。'))
    pdf(803,H,'eligible_user','猫の宿泊料金区分あり。1〜8歳など条件確認。',['ネコちゃん','1泊2日'],('hotel_cat','listing_candidate','猫の宿泊料金区分あり。受付条件・空き未確認。'))
    pdf(222,H,'eligible_user','5kgまでの犬・猫の宿泊料金区分あり。',['猫','4,400円'],('hotel_cat','listing_candidate','猫の宿泊料金区分あり。受付条件・空き未確認。'))
    pdf(205,H,'quantities','小型犬区分は6kg未満。',['6kg未満','小型犬'])
    pdf(207,H,'eligible_user','猫のホテルは取扱なし。犬のサイズ別料金表あり。',['猫','当店ではお預かりしておりません'],('hotel_cat','condition_excluded','猫は預かり対象外との明示。'))
    pdf(207,H,'eligible_user','大型犬の宿泊料金区分あり。年齢・健康・受付条件確認。',['大型犬','7,250円'],('hotel_large_dog','listing_candidate','大型犬の宿泊料金区分あり。個体・空き未確認。'))
    pdf(207,H,'reservation','年末年始・GW・お盆は1週間以上早めの予約を案内。初回は相談。',['1週間以上前','初めてのお客様'])
    pdf(207,H,'prohibited','混合ワクチン未接種・噛み癖・老犬・病犬は預かり不可と記載。',['混合ワクチン未接種','老犬','病犬'])
    pdf(207,H,'procedure','預ける際に緊急連絡先が必要。',['緊急連絡先'])
    pdf(207,G,'eligible_user','猫のトリミングは取扱なし。',['ネコ','当店ではお受けしておりません'])
    pdf(207,G,'fee_scope','サイズ・毛量・もつれ・汚れで料金変動。',['毛量','もつれ','料金'])
    pdf(222,H,'eligible_user','大型犬の宿泊・一時預かりは取扱なし。犬・猫・小動物は区分別。',['大型犬','取扱なし','小動物'],('hotel_large_dog','condition_excluded','大型犬の宿泊・一時預かりは料金表上取扱なし。'))
    pdf(222,H,'delivery','散歩は利用者の希望に応じて実施。',['お散歩','ご希望'])
    pdf(222,G,'prohibited','年齢、ワクチン未接種、体調、咬み癖などにより受付制限。',['ワクチン未接種','咬み癖'])
    pdf(235,H,'reservation','初回は試し預かり、繁忙期は1週間以上前の予約案内。',['初回','おためし預かり','1週間以上前'])
    pdf(235,H,'procedure','預ける際に緊急連絡先が必要。',['緊急連絡先'])
    pdf(235,H,'prohibited','混合ワクチン未接種・噛み癖・老犬・病犬は預かり不可と記載。',['混合ワクチン未接種','老犬','病犬'])
    pdf(235,G,'eligible_user','猫のトリミングは取扱なし。',['ネコ','当店ではお受けしておりません'])
    pdf(235,G,'fee_scope','サイズ・毛量・もつれ・汚れで料金変動。',['毛量','もつれ','料金'])
    pdf(248,G,'prohibited','25kg以上の大型犬は施術できない場合あり。10歳以上も相談・受付制限。',['25kg以上','10歳以上'])
    pdf(248,G,'reservation','予約制、連絡なし15分以上遅刻でキャンセル扱い。',['予約制','15分以上遅れ'])
    pdf(248,G,'prohibited','未接種・ノミダニ未駆除・治療中等は受付できない場合あり。',['ワクチン未接種','ノミ','治療中'])
    pdf(253,H,'reservation','予約優先。事前電話または来店で確認。',['予約優先','電話またはご来店'])
    pdf(253,H,'bring_items','1年以内の接種証明（犬5種以上と狂犬病、猫3種）、身分証・普段の食事等を持参。',['1年以内','5種以上','3種混合','身分'])
    pdf(253,H,'prohibited','接種・駆除・治療状況で預かれない場合あり。',['ノミ','治療中','お預かりできない'])
    pdf(253,H,'procedure','宿泊料金は前払、延泊料金は後払。早い迎えでも返金不可。',['前払い','後払い','返金'])
    pdf(253,H,'quantities','ケージ持参の小動物・小鳥向け宿泊区分あり。動物の対象・可否は確認。',['小動物','小鳥','飼育ケージ'])
    pdf(253,G,'fee_scope','週末500円加算、サイズや被毛で料金変動。',['土日祝','500円','被毛の状態'])
    pdf(253,G,'prohibited','未接種・ノミダニ・治療中などは受付制限。',['ワクチン未接種','ノミ','治療中'])
    pdf(803,H,'eligible_user','犬・猫は1〜8歳の範囲。',['1歳','8歳まで','お預かりできる'],('hotel_age_10','condition_excluded','公開対象年齢は1〜8歳。'))
    pdf(803,H,'bring_items','1年以内の接種証明（犬5種以上と狂犬病、猫3種）、身分証、普段の食事・リード等を持参。貸出なし。',['1年以内','5種以上','3種混合','貸し出し'])
    pdf(803,H,'quantities','宿泊上限6泊。',['最大6泊'],('hotel_8_nights','condition_excluded','最大6泊の明示。'))
    pdf(803,H,'prohibited','宿泊中の投薬が必要な場合は預かり不可。',['お薬の投与ができない'],('hotel_medication','condition_excluded','宿泊中は投薬対応不可。'))
    pdf(803,H,'service_hours','24時間スタッフ常駐ではない。',['24時間スタッフ完備ではありません'],('hotel_staff_24h','condition_excluded','24時間スタッフ常駐ではない。'))
    pdf(803,H,'prohibited','屋外排泄のみの犬、緊急時に即連絡がとれない場合は預かり不可。',['屋外でしか排泄','緊急時すぐに連絡'])
    pdf(803,H,'procedure','料金前払い、LINE・コーナンプラス登録が必要。',['前払い','LINE','コーナンプラス'])
    pdf(803,H,'fee_scope','繁忙期はシーズン料金追加。',['繁忙期','シーズン料金'])
    pdf(803,G,'reservation','予約優先、事前電話・来店確認。',['予約優先','電話またはご来店'])
    pdf(803,G,'prohibited','10歳以上の犬・猫は施術を断る場合あり。',['10歳以上','トリミングをお断り'])
    pdf(803,G,'fee_scope','週末500円加算、サイズ・被毛で料金変動。',['土日祝','500円','被毛の状態'])
    def price(i,service,label,unit,yen,lower,terms,condition):
        sid=f'booking:kohnan:{i}:hotel:pdf0'
        value=f'{label}・{unit}：{yen:,}円'+('〜' if lower else '')+'（税込、公開料金例）'
        add('kohnan:'+str(i),service,'fee',value,sid,terms,page=1,scope='store_specific_provider_pdf_service_reviewed')
        groups['kohnan:'+str(i),service,sid]['price_examples'].append(dict(service_id=service,label=label,unit=unit,yen=yen,lower_bound=lower,tax='税込',page=1,condition=condition,source_id=sid))
    price(222,H,'犬（5kgまで）・猫','1泊2日',4400,False,['犬（〜5ｋｇ）、猫','4,400円','1泊2日'],'料金表の明示区分。個体・空き別確認。')
    price(222,H,'犬（5.1〜8kg）','1泊2日',4950,False,['5.1ｋｇ〜8ｋｇ','4,950円','1泊2日'],'料金表の明示区分。個体・空き別確認。')
    price(222,H,'犬（8.1〜15kg）','1泊2日',5500,False,['8.1ｋｇ〜15ｋｇ','5,500円','1泊2日'],'料金表の明示区分。個体・空き別確認。')
    price(222,H,'小動物（種別未確認）','1泊2日',2200,False,['小動物','2,200円','1泊2日'],'料金表の小動物区分、動物種・受付条件要確認。')
    price(207,'pet_temporary_care','小型犬','1時間',370,False,['小型犬','370円','時間預かり（1時間）'],'最大料金2,220円の記載あり。時間・受付条件確認。')
    price(248,'pet_temporary_care','小型犬（価格表区分）','1時間',770,True,['770円より','1時間につき','小型犬'],'犬種・ハーフ犬体重区分、繁忙期等を原表確認。')
    # Explicit booking-page terms override generic online booking messages;
    # preserve PDF and current reception differences rather than silently pick.
    def hp(i,svc,field,value,terms,checks=()):
        sid=f'booking:kohnan:{i}:'+('trimming' if svc==G else 'hotel')
        el=html.fromstring(source_file(sid).read_bytes())
        e=el.xpath('//div[contains(@class,"shopInfo")]//dl[dt[contains(text(),"その他")]]/dd')
        f=add('kohnan:'+str(i),svc,field,value,sid,terms,line=e[0].sourceline if e else None)
        for q,t,reason in checks:check('kohnan:'+str(i),svc,q,t,reason,f)
    hp(239,H,'service_hours','チェックイン・アウト：平日10:00〜19:30／土日祝9:00〜19:30。予約窓口営業時間とは別。',['チェックイン','平日10:00','土日祝9:00'])
    hp(239,H,'reservation','初回の犬・猫は前日までに試しホテル利用が必要。',['初めて','前日まで','お試しホテル'],[('hotel_first_no_trial','condition_excluded','初回は預かり前日までに試しホテルが必要。')])
    hp(239,H,'prohibited','お盆・年末年始は10歳以上の犬・猫を断る場合あり。通常期の一律禁止とはしない。',['お盆・年末年始','10歳以上'],[('hotel_age_10','conditional_restriction','お盆・年末年始は受付制限あり。通常期・個体条件は未確認。')])
    hp(239,H,'service_hours','営業時間外スタッフ不在。',['営業時間外','スタッフは不在'],[('hotel_staff_24h','condition_excluded','営業時間外はスタッフ不在。')])
    hp(239,H,'equipment','空調付き完全個室。',['エアコン完備','完全個室'])
    hp(239,H,'procedure','宿泊料金は前払い。GW・お盆・年末年始は追加料。',['前払い','ハイシーズン料'])
    hp(239,H,'eligible_user','小動物のホテルは取扱なし。',['小動物のホテルはしておりません'])
    hp(239,G,'eligible_user','猫のシャンプー・カットは取扱なし。部分美容は個別相談。',['猫のシャンプーやカットはしておりません'])
    hp(235,H,'reservation','初めての犬は前日まで試し預かり。初めての犬猫・電子カルテ未作成は電話予約。',['前日まで','お試し預かり','電話予約'],[('hotel_first_no_trial','condition_excluded','初めての犬は前日まで試し預かりが必要。'),('hotel_new_online','condition_excluded','初回・カルテ未作成は電話予約。')])
    hp(235,H,'eligible_user','初回の犬・猫は電話予約と明示。猫の実際の受入・空きは別確認。',['初めてのワンちゃんニャンちゃん','電話予約'],[('hotel_cat','listing_candidate','猫の初回電話予約案内あり。個体・空き未確認。')])
    hp(235,H,'service_hours','チェックイン・アウト全日10:00〜19:00。',['チェックイン','全日10:00'])
    hp(235,H,'combination','ホテル迎え時のトリミングには別予約が必要。',['トリミング予約も別で必要'])
    hp(235,H,'quantities','最大7泊。',['7泊まで'],[('hotel_8_nights','condition_excluded','最大7泊。')])
    hp(235,H,'eligible_user','現在の予約案内は大型犬の預かり不可。リンク価格表には大型犬料金があり、現行適用の矛盾あり。',['大型犬のお預かりはしておりません'],[('hotel_large_dog','condition_excluded','予約ページは大型犬不可。料金表との不一致を確認。')])
    hp(248,H,'procedure','通常は預ける際に精算、5・8・12・1月は宿泊10日前までに支払。',['基本お預り時','10日前まで'])
    hp(248,H,'service_hours','夜間無人。',['夜間は無人'],[('hotel_staff_24h','condition_excluded','夜間は無人。')])
    hp(253,H,'eligible_user','予約ページは中型・大型犬不可、小型犬10歳以上不可。PDFは原則1〜10歳だが10歳の受付は明示された予約制限を優先。',['中型犬、大型犬','10歳以上','お断り'],[('hotel_large_dog','condition_excluded','中・大型犬は予約案内で不可。'),('hotel_age_10','condition_excluded','小型犬10歳以上は予約案内で不可。')])
    hp(253,H,'quantities','猫は最大3泊4日。',['最長3泊4日'])
    hp(253,H,'reservation','新規は店舗から連絡がついた時点で予約確定。',['連絡が取れ次第ご予約確定'])
    hp(253,G,'service_hours','トリミング9:30〜18:00。',['9時30分','18時'])
    hp(253,G,'eligible_user','10歳以上の犬・猫は電話で相談。',['10歳以上','お電話にてご相談'])
    hp(341,H,'reservation','初回は小型犬のみ、電話予約のみ。ネット予約は利用歴のある客のみ。',['新規受付は小型犬のみ','新規受付は電話予約のみ'],[('hotel_new_online','condition_excluded','新規受付は電話予約のみ。')])
    hp(341,H,'eligible_user','新規の中・大型犬受付中止。既利用者は別確認。',['大型犬、中型犬','新規受付を中止'],[('hotel_large_dog','conditional_restriction','新規の大型犬は不可。既利用者への適用は未確認。')])
    hp(341,H,'service_hours','ホテル受付10:00〜19:00。',['ホテル受付時間','10:00'])
    hp(341,G,'reservation','新規は電話か来店、完全予約制。単品は電話または来店。',['完全予約制','電話かご来店'])
    hp(807,H,'eligible_user','小型犬5kgまで。',['小型犬5Kgまで'],[('hotel_large_dog','condition_excluded','小型犬5kgまで。'),('hotel_cat','condition_excluded','小型犬5kgまで。')])
    hp(807,H,'reservation','初回、半年以上利用なし、7歳以上は事前一時預かりが必要。',['半年以上','7歳以上','事前に一時預かり'],[('hotel_first_no_trial','condition_excluded','初回は事前一時預かりが必要。')])
    hp(807,H,'service_hours','チェックイン10:00以降、チェックアウト18:00まで。',['チェックイン10:00','チェックアウト18:00'])
    hp(229,H,'reservation','新規は宿泊前に約1時間の無料試し預かりが必要。',['新規のお客様','お試しお預かり','無料'],[('hotel_first_no_trial','condition_excluded','新規は約1時間の無料試し預かりが必要。')])
    hp(48,G,'eligible_user','小型犬10歳以上・大型犬8歳以上は希望コース前に試し3点セット。大型犬は電話受付。',['小型犬10歳以上','大型犬8歳以上','お試し3点セット'])
    for i,terms,value in [(76,['チェックイン','10時','19時'],'チェックイン10時、チェックアウト19時。'),(41,['チェックイン','10:00','19:30'],'チェックイン10時以降、チェックアウト19:30まで。'),(314,['チェックイン','10時','19時'],'チェックイン10時、チェックアウト19時まで。')]:
        hp(i,H,'service_hours',value,terms)
    hp(41,H,'eligible_user','犬のみ受付。',['わんちゃんのみ'],[('hotel_cat','condition_excluded','犬のみ受付。')])
    # Remove the over-general age restriction for Fukuchiyama, since the
    # original source restricts it to Obon/year-end.
    for r in d['records']:
        if r['store_id']=='kohnan:239' and r['service_id']==H:
            r['fields']=[f for f in r['fields'] if f['value']!='10歳以上について受付制限の記載あり。対象・例外確認。']
    # Resolve actual operator per official store code AND exact normalized
    # address, not chain-wide assumptions or similar store names.
    cyc=new_source('official:cycle-share-directory','cycle_share','コーナン自転車シェア提供店舗一覧')
    matched=defaultdict(set);rejected=[]
    for a in cyc.xpath('//a[contains(@href,"map.hc-kohnan.com/shop/")]'):
        i='kohnan:'+a.get('href').split('/')[-1]
        if i not in store or 'bike_share' not in store[i]['listings']:continue
        parents=a.xpath('ancestor::tr[1]') if a.getparent().tag=='th' else a.xpath('ancestor::li[1]')
        if not parents:continue
        adr=' '.join(parents[0].text_content().split()).replace(a.text_content().strip(),'').strip()
        title=''.join(a.xpath('preceding::h5[1]/text()'))
        provider='HELLO CYCLING' if 'HELLO' in title else 'ドコモ・バイクシェア' if 'ドコモ' in title else None
        if not provider or address_key(adr)!=address_key(store[i]['address']):
            rejected.append((i,adr));continue
        matched[i].add(provider)
        add(i,'bike_share','provider',provider+'の公式設置店一覧で、店舗コードと住所が一致。ポート稼働は別確認。','official:cycle-share-directory',[a.text_content().strip(),adr],line=a.sourceline,scope='store_specific_official_directory')
    d['cycle_operator_check']={'listed_stores':sum('bike_share' in s['listings'] for s in store.values()),'matched':{i:sorted(v) for i,v in matched.items()},'rejected':rejected,
        'unresolved':sorted(i for i,s in store.items() if 'bike_share' in s['listings'] and i not in matched)}
    g=new_source('official:gardens-umekita-service','gardens_service','gardens umekita 店舗サービス')
    for field,value,terms in [
      ('fee','宅配1,100円（税込）から。区域・日・最終料金は別確認。',['宅配は税込1,100円']),
      ('fee_scope','配送可能エリア、配達日と料金の案内あり。',['配送可能エリア、配達日'])]:
        add('kohnan:804','product_delivery',field,value,'official:gardens-umekita-service',terms,scope='store_specific_official_directory')
    for field,value,terms in [
      ('fee','購入者向け植え替え：3号まで600円、6号まで1,000円、9号まで2,000円、10号まで3,000円、11号以上4,000円（各税込）。',['植え替えサービス価格表','600円','1,000円','2,000円','3,000円','4,000円']),
      ('purchase_condition','当店購入者向け。持込の植物・鉢は対応外。',['購入者への植え替え','持ち込みの植物・鉢']),
      ('service_hours','実施期間目安4月初旬〜7月中旬、9月中旬〜10月下旬。気温で変更。',['4月初旬','7月中旬','9月中旬','10月下旬']),
      ('fee_scope','鉢底ネット・鉢底石・用土込み。',['鉢底ネット','鉢底石','用土']),
      ('carry_in','持込の植物・鉢は不可。',['持ち込みの植物・鉢の対応はいたしておりません'])]:
        add('kohnan:804','plant_repotting',field,value,'official:gardens-umekita-service',terms,scope='store_specific_official_directory')
    # Explicit car-pit services: a facility label alone is not a service
    # predicate; match the separate provider address and extract like-for-like
    # 15-inch carry-in price from the labeled carry-in table.
    auto_specs=[
      ('dcm:02_4028','tamano','玉野店','岡山県玉野市宇野1-16-1',3190,12760,'10:30～12:00 14:00～18:00'),
      ('dcm:02_4063','uwajimakita','宇和島北店','愛媛県宇和島市伊吹町1263',3190,12760,'10:30～12:00 14:00～18:00'),
      ('dcm:02_4562','shimonoseki','下関店','山口県下関市東大和町2-12-12',3190,12760,'10:30～12:00 14:00～18:00'),
      ('dcm:01_0308','toyota','豊田店','愛知県豊田市上挙母4-1-1',3080,12320,'10:00～18:30'),
      ('dcm:03_3006','nishioka','西岡店','北海道札幌市豊平区西岡1条8丁目8-1',2970,11880,'9:30～18:30')]
    d['tire_price_examples']=[]
    for i,name,official,addr,one,four,hours in auto_specs:
        sid='official:auto-in:'+name
        x=new_source(sid,'auto_'+name,'AUTO IN '+official+' タイヤ工賃')
        # Official shop name plus DCM premises and full lot; Uwajima uses
        # the same city/lot but omits the sublocal name カネツキ田.
        st=store[i]
        if address_key(addr)!=address_key(st['address']) and not (i=='dcm:02_4063' and address_key(addr)==address_key(st['address'].replace('カネツキ田',''))):
            raise ValueError('auto pit address '+i)
        if not contains(x.text_content(),[addr,official+'敷地内']):raise ValueError('auto pit source '+i)
        tables=[t for t in x.xpath('//table') if contains(t.text_content(),['15インチ',f'{one:,}円',f'{four:,}円','組替','バランス調整','廃タイヤ料金','バルブ交換']) and '持込' in ''.join(t.xpath('preceding::h3[1]/text()'))]
        if not tables or four!=4*one:raise ValueError('carry-in price table '+i)
        add(i,'auto_in_car_pit','provider','AUTO IN '+official+'（DCM敷地内）を事業者公式所在地と照合。',sid,[addr,official+'敷地内'],scope='store_specific_official_directory')
        add(i,'auto_in_car_pit','fee',f'新品純正15インチ持込：1本{one:,}円、4本{four:,}円（税込の掲載工賃例）。',sid,[f'{one:,}円',f'{four:,}円','15インチ','持込'],line=tables[0].sourceline,scope='store_specific_official_directory')
        add(i,'auto_in_car_pit','fee_scope','掲載合計は組替・バランス調整、廃タイヤ処分、バルブ交換。車種・追加作業・受付可否で変動。タイヤ本体別。',sid,['組替・バランス調整','廃タイヤ料金','バルブ交換'],line=tables[0].sourceline,scope='store_specific_official_directory')
        add(i,'auto_in_car_pit','carry_in','持込は16インチまでの純正サイズに限るとの案内。中古品不可。',sid,['16インチまでの純正サイズ','中古品不可'],scope='store_specific_official_directory')
        add(i,'auto_in_car_pit','prohibited','輸入車・TPMS取付車は設備・安全上の理由で受付外。装着部品の劣化などで作業不可の場合あり。',sid,['輸入車','TPMS','お受けしておりません','劣化'],scope='store_specific_official_directory')
        add(i,'auto_in_car_pit','service_hours','作業受付 '+hours+'、事業者の定休日は火曜日。DCM側の休日・臨時変更も確認。',sid,['作業受付時間',hours,'定休日','火曜日'],scope='store_specific_official_directory')
        add(i,'auto_in_car_pit','reservation','公式ページに電話・WEB予約の案内。空き・予約成立は未確認。',sid,['WEB予約','作業受付時間'],scope='store_specific_official_directory')
        d['tire_price_examples'].append(dict(store_id=i,service_id='auto_in_car_pit',source_id=sid,source_line=tables[0].sourceline,unit='新品持込純正15インチ・4本',yen=four,one_yen=one,tax='税込',included='組替・バランス調整／廃タイヤ処分／バルブ交換',limitations='タイヤ本体別、車種・追加作業・実受付は未確認'))
    add('dcm:02_4453','auto_in_car_pit','service_hours','カーピット9:00〜20:00の店舗公式掲載。最終作業受付・事業者・持込・料金は未確認。','direct:dcm:02_4453',['カーピット','9:00～20:00','タイヤ交換'],scope='direct_store_listing_condition')
    add('dcm:02_4453','auto_in_car_pit','worker','店舗公式に車両タイヤ交換・メンテナンスを明示。料金・作業内容は別確認。','direct:dcm:02_4453',['タイヤ交換','メンテナンス'],scope='direct_store_listing_condition')
    # Three remaining Kohnan pickup stores: exact e-shop store IDs,
    # address and the specific pickup counter (not neighboring PRO).
    for i,name,adr,counter in [(261,'厚木下荻野店','神奈川県厚木市下荻野1200番地1','サービスカウンター'),(504,'HS上富田店','和歌山県西牟婁郡上富田町岩田2350番地の1','くらし館サービスカウンター'),(519,'HS久万店','愛媛県上浮穴郡久万高原町入野1180番地','サービスカウンター')]:
        sid=f'official:pickup:{i}';el=new_source(sid,'pickup_'+str(i),'コーナンeショップ '+name+' 受取店舗')
        if address_key(adr)!=address_key(store['kohnan:'+str(i)]['address']) or not contains(el.text_content(),[name,adr,counter]):raise ValueError('pickup identity '+str(i))
        add('kohnan:'+str(i),'store_pickup_order','delivery','eショップ個店詳細の受取場所：'+counter+'。対象注文・準備完了連絡・受取可能時間は別確認。',sid,[name,adr,counter],scope='store_specific_official_directory')
    # Welfare service locations: require address match. The Ishikawa directory
    # says a different lot number, so leave the associated conditions unresolved.
    w=new_source('official:welfare-shoplist','welfare_shoplist','DCM はぁ～とふるの森 店舗一覧')
    wr=new_source('official:welfare-rental','welfare_rental','DCM はぁ～とふるの森 レンタル案内')
    d['welfare_scope_check']={'matched':[],'unresolved':[]}
    for i,st in store.items():
        if 'welfare_support_department' not in st['listings']:continue
        name=normalize(st['official_name']).replace('DCM','').strip()
        hs=[h for h in w.xpath('//h2') if norm(h.text_content())==norm(name)]
        if len(hs)!=1:raise ValueError('welfare directory '+i)
        row=hs[0].getparent()
        adr=re.search(r'住所\s*(.+?)\s*TEL',' '.join(row.text_content().split()))
        text=' '.join(row.text_content().split())
        if not adr or not (address_key(st['address'])==address_key(adr[1]) or address_key(st['address']).endswith(address_key(adr[1]))):
            d['welfare_scope_check']['unresolved'].append(dict(store_id=i,reason='別番地の記載。店名だけで適用しない。',listed_address=adr[1] if adr else None));continue
        hm=re.search(r'\(はぁ～とふるの森\)\s*(\d{1,2}:\d{2}～\d{1,2}:\d{2})',text)
        if not hm:raise ValueError('welfare hours '+i)
        add(i,'welfare_support_department','service_hours','福祉相談窓口の営業時間 '+hm[1]+'。店舗本体の時間とは別。','official:welfare-shoplist',[name,adr[1],hm[1]],line=hs[0].sourceline,scope='store_specific_official_directory')
        add(i,'welfare_support_department','provider','DCM福祉サポートショップ はぁ～とふるの森（店舗住所確認）。','official:welfare-shoplist',[name,adr[1]],line=hs[0].sourceline,scope='store_specific_official_directory')
        add(i,'welfare_support_department','procedure','提供者共通：専門相談員に相談、身体・住環境に合わせて選定、契約・納品・調整。個人の介護保険の適用や負担額は制度・認定状況確認。','official:welfare-rental',['福祉用具専門相談員','ご契約','納品'],scope='provider_policy_for_verified_store')
        add(i,'welfare_support_department','quantities','提供者共通：レンタルは1か月単位。地域・対象品・契約条件は確認。','official:welfare-rental',['レンタルは1ヵ月単位'],scope='provider_policy_for_verified_store')
        add(i,'welfare_support_department','fee_scope','提供者共通：開始16日以降・終了15日以前の月額半額案内。同月内の開始終了は全額。実際の保険負担・料金は確認。','official:welfare-rental',['16日以降','15日以前','同じ月内'],scope='provider_policy_for_verified_store')
        d['welfare_scope_check']['matched'].append(i)
    add('dcm:03_0137','self_workshop','purchase_condition','公式店舗案内：店舗購入の木材などを使うセルフ工作室。持込材料は未確認。','direct:dcm:03_0137',['ご購入いただいた木材','DIY'],scope='direct_store_listing_condition')
    y=new_source('official:taihei-diy-event','taihei_event','DCM太平店 2027年1月のDIY教室')
    add('dcm:03_0137','diy_class','service_hours','2027年1月4日〜31日の教室スケジュール案内。個別開催日・受付状況は別確認。','official:taihei-diy-event',['01月04日','01月31日','太平店'],scope='store_specific_official_directory')
    add('dcm:03_0137','diy_class','reservation','事前申込：DIY倶楽部ウェブ予約（無料会員登録）またはサービスカウンター・電話。満員で締切。','official:taihei-diy-event',['無料会員登録','電話申込み可','定員'],scope='store_specific_official_directory')
    add('dcm:03_0137','diy_class','bring_items','作品持帰り用のマイバッグ・エプロンを持参。子ども・初心者も案内。','official:taihei-diy-event',['マイバッグ','エプロン','初心者'],scope='store_specific_official_directory')
    add('dcm:03_4202','bike_repair','worker','店舗のDCMサイクル専門コーナー案内でメンテナンスを明示。作業・料金・他店購入品の可否は別確認。','direct:dcm:03_4202',['サイクルショップ','メンテナンスもお任せ'],scope='direct_store_listing_condition')
    # Store-specific direct workshop conditions from previously downloaded store pages.
    for i,svc,field,value,terms in [
      ('dcm:03_0706','staff_wood_processing_workshop','worker','専任スタッフが要望に応じ木材加工・オーダーメイドを有料で案内。材料・価格・受付は個別確認。',['専任のスタッフ','オーダーメイド','有料']),
      ('dcm:03_0208','diy_class','worker','講師によるDIY体験を案内。開催日・料金は講座別。',['講師','DIY']),
      ('dcm:03_6101','diy_class','worker','DIY体験教室の掲載。開催日・料金・空きは講座別。',['DIY教室'])]:
        add(i,svc,field,value,'direct:'+i,terms,scope='direct_store_listing_condition')
    for r in d['records']:
        if r['service_id']==H and r['store_id'] in ('kohnan:235','kohnan:341'):
            for f in r['fields']:
                if f['field']=='reservation' and f['value'].startswith('当該店舗の公式案内からオンライン予約ページ'):
                    f['value']='オンライン予約ページはあるが、初回は電話予約など個店の受付条件が別途ある。予約成立・空き未確認。'
    d['records'].extend(groups.values())
    prior=d.get('refinement',{})
    d['refinement']={'mixed_service_store_count':max(len({i for i,s in mixed_ids}),prior.get('mixed_service_store_count',0)), 'mixed_service_rows':max(len(mixed_ids),prior.get('mixed_service_rows',0)),'removed_unscoped_fields':max(removed,prior.get('removed_unscoped_fields',0)),
        'reviewed_fields':sum(len(r['fields']) for r in groups.values()),'reviewed_store_count':len({r['store_id'] for r in groups.values()}),
        'note':'混在PDFはページ全体をサービス条件としない。審査済み項目のみを個店・サービス・根拠資料へ結合。'}
    write(path,d)
    print(d['refinement']);print('cycle',len(matched),'checks',len(d['condition_checks']))
if __name__=='__main__':run(*(Path(v) for v in sys.argv[1:4]))

"""Review unambiguous hotel-only PDF pages from existing, identity-checked provider captures.
No page belonging to another store, day-only rates, or mixed hotel/grooming pages may be used as an overnight exclusion.
Usage: python -m tools.extend_pet_gap_evidence /path/to/captured/pet-conditions
"""
import hashlib,json,re,subprocess,sys,unicodedata
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
SCOPE='store_specific_provider_pdf_service_reviewed'
def run(directory):
    data=json.loads(FILE.read_text())
    data['records']=[r for r in data['records'] if r.get('status')!='gap_pdf_conditions_reviewed']
    data['condition_checks']=[r for r in data['condition_checks'] if not r.get('gap_pdf_review')]
    sources={s['id']:s for s in data['sources']}
    records=[r for r in data['records'] if r['status']=='verified_provider_public_page' and r['service_id']=='pet_hotel']
    base=json.loads((ROOT/'data/listing-snapshot.json').read_text())
    listed={r['store_id']:set(r['listings']) for r in base['stores']}
    checked=[];skipped=[]
    def add(i,svc,sid,pn,fields,qs=()):
        assert svc in listed[i],(i,svc)
        fs=[dict(field=k,value=v,source_id=sid,source_page=pn,source_line=None,scope=SCOPE) for k,v in fields.items()]
        if not fs:return
        data['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status='gap_pdf_conditions_reviewed'))
        for q,status,reason in qs:
            data['condition_checks'].append(dict(store_id=i,service_id=svc,question_id=q,status=status,reason=reason,source_id=sid,source_page=pn,source_line=None,scope=SCOPE,gap_pdf_review=True))
    for r in records:
        i=r['store_id']
        if not i.startswith('kohnan:'):continue
        for ps in r.get('price_status',[]):
            sid=ps.get('source_id','')
            if not sid.endswith('pdf0') or ps['status'] not in ('parsed','no_unambiguous_target_price'):continue
            f=directory/('kohnan-'+i.split(':')[1]+'-hotel-0.pdf')
            if not f.is_file():continue
            assert hashlib.sha256(f.read_bytes()).hexdigest()==sources[sid]['sha256'],sid
            text=subprocess.check_output(['pdftotext','-layout',str(f),'-'],stderr=subprocess.DEVNULL,text=True,timeout=15)
            for pn,pg in enumerate(text.split('\f'),1):
                pg=unicodedata.normalize('NFKC',pg);compact=re.sub(r'\s+','',pg)
                if 'ホテル料金一覧' not in pg[:160] or 'トリミング料金' in pg[:160] or pn!=2:continue
                fields={};qs=[];shortfields={};header=' '.join(pg.splitlines()[:6])
                overnight=bool(re.search(r'1泊(?:2日|料金|\b)',header))
                # Price table explicit "no treatment" only for identified columns.
                for line in pg.splitlines()[:26]:
                    m=re.match(r'\s*(大型犬|中型犬|猫)\s+(取扱(?:い)?(?:なし|無し|無)|取り扱いなし)\s+(取扱(?:い)?(?:なし|無し|無)|取り扱いなし)(?:\s|$)',line)
                    if m:
                        animal=m[1]
                        if overnight:
                            fields['eligible_user']=fields.get('eligible_user','')+(' / ' if 'eligible_user' in fields else '')+animal+'は宿泊料金欄に取扱なしと明示。'
                            q={'大型犬':'hotel_large_dog','猫':'hotel_cat'}.get(animal)
                            if q:qs.append((q,'condition_excluded',animal+'は店舗固有の宿泊料金欄に取扱なし。'))
                        if '1時間預かり' in header and 'pet_temporary_care' in listed[i]:
                            shortfields['eligible_user']=shortfields.get('eligible_user','')+(' / ' if 'eligible_user' in shortfields else '')+animal+'は1時間預かり欄に取扱なし。'
                # Explicit hotel-only text, not inferred from a grooming rule or mere table omission.
                if '管理時間はホームセンターコーナンの営業時間内' in compact and '営業時間外はスタッフ不在' in compact:
                    fields['worker']='管理はコーナン営業時間内。営業時間外はスタッフが不在と明示。'
                    qs.append(('hotel_staff_24h','condition_excluded','営業時間外スタッフ不在。24時間常駐ではない。'))
                if 'ワクチン接種証明書を必ずご持参' in compact and '狂犬病未接種の場合はお断り' in compact:
                    fields['bring_items']='ワクチン接種証明書、狂犬病予防注射接種証明書、本人確認書類（原表に列挙がある場合）。'
                    if 'お客様の身分証明書' not in compact:fields['bring_items']='ワクチン接種証明書。狂犬病接種条件あり。'
                    fields['prohibited']='ワクチン・狂犬病未接種は受付しない。'
                    if '2週間以上経過していなければ' in compact:fields['prohibited']+=' 子犬・子猫は最終接種後2週間以上経過が必要。'
                    if 'ノミ・ダニは、事前に駆除' in compact:
                        fields['prohibited']+=' ノミ・ダニは事前駆除。'
                        if '別途お客様のご負担' in compact and 'シャンプー代' in compact:fields['fee_scope']='未駆除時のノミ取りシャンプー代は別途利用者負担。'
                    if 'お預かり中の治療は、お客様負担' in compact:fields['fee_scope']=fields.get('fee_scope','')+' 預かり中に体調を害した場合の獣医治療費は利用者負担。'
                if '新規受付は10歳未満まで' in compact:
                    fields['eligible_user']=fields.get('eligible_user','')+' 新規受付は10歳未満。'
                    qs.append(('hotel_age_10','conditional_restriction','新規受付は10歳未満。再利用の条件は別確認。'))
                if '完全予約制' in compact:fields['reservation']='完全予約制。'
                if 'お預かり・お迎えは営業時間中に限' in compact:
                    fields['service_hours']='預け入れ・迎えは営業時間内に限る。'
                if '持病を持っている、または治療中及び投薬中' in compact and 'お断りする場合' in compact:
                    fields['prohibited']=fields.get('prohibited','')+' 持病、治療中・投薬中の場合は受付を断る場合がある。'
                    qs.append(('hotel_medication','conditional_restriction','治療中・投薬中の場合は受付を断る場合がある。'))
                if '宿泊は、14日間以内' in compact or '宿泊は、14日間以内' in pg:
                    fields['quantities']='宿泊は14日以内。ケージ数有限、先着順予約の記載。'
                if 'ご利用料金は、前払い制' in compact or 'ホテル料金は前払い' in compact:
                    fields['procedure']='料金前払い。'
                    if '返金はできません' in compact:fields['procedure']+=' 早い引取りによる差額返金なし。'
                if 'ホテルご利用の際のトリミングは、ご予約状況により' in compact:fields['combination']='ホテル利用中のトリミングは予約状況により不可の場合あり。別途確認。'
                if '宿泊中のごはん' in compact and '身分証明書' in compact and 'リード' in compact:
                    fields['bring_items']='本人確認書類、1年以内の混合・狂犬病ワクチン証明、普段の食事を小分け、首輪または胴輪・リード。'
                    if '誤飲する可能性' in compact:fields['prohibited']=fields.get('prohibited','')+' 誤飲のおそれがある物は避ける。'
                if '24時間冷暖房完備' in compact:fields['equipment']='冷暖房24時間完備と掲載。スタッフ24時間常駐とは別。'
                if '投稿' in compact:pass
                if fields or shortfields:
                    add(i,'pet_hotel',sid,pn,fields,qs)
                    if shortfields:add(i,'pet_temporary_care',sid,pn,shortfields)
                    checked.append((i,sid,pn))
    # For already verified actual rate examples record the scope, not new amounts or applicability.
    for r in list(data['records']):
        if r['status']!='verified_provider_public_page':continue
        i,svc=r['store_id'],r['service_id']
        if svc not in listed[i]:continue
        groups=defaultdict(list)
        for x in r['price_examples']:
            if x['service_id']==svc and x.get('page') and x['source_id'] in sources:
                groups[x['source_id'],x['page']].append(x)
        for (sid,pn),xs in groups.items():
            scopes='、'.join(sorted({x['label']+'・'+x['unit']+'・'+x['tax']+('・最低表示額' if x['lower_bound'] else '・掲載額') for x in xs}))
            add(i,svc,sid,pn,{'fee_scope':scopes+'の価格表区分。実際の受入・追加費用・適用日は要確認。'})
    data['gap_pdf_review']={'hotel_only_pages':len(checked),'added_records':sum(r.get('status')=='gap_pdf_conditions_reviewed' for r in data['records']),'question_checks':sum(bool(x.get('gap_pdf_review')) for x in data['condition_checks']),'source_pages':sorted(checked)}
    FILE.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')
    print(data['gap_pdf_review']['hotel_only_pages'],data['gap_pdf_review']['added_records'],data['gap_pdf_review']['question_checks'])
if __name__=='__main__':run(Path(sys.argv[1]))

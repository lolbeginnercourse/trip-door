"""Extract only scoped public business/condition facts from saved official store,
provider booking pages, and linked price PDFs. Does not book or scrape calendars.
Requires lxml and pdftotext; takes directory of retrieval receipts and files.
"""
import hashlib,json,re,sys,unicodedata,subprocess
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('ヶ','ケ').casefold()
def text(e):return ' '.join(e.text_content().split())
def address_key(s):
    s=unicodedata.normalize('NFKC',s)
    s=re.sub(r'^\s*〒\s*\d{3}-?\d{3,4}\s*','',s,count=1)
    # Japanese block/lot digits, e.g. 三丁目 ↔ 3丁目, not words in the town name.
    digits={'一':'1','二':'2','三':'3','四':'4','五':'5','六':'6','七':'7','八':'8','九':'9','十':'10'}
    s=re.sub(r'([一二三四五六七八九十])(?=丁目|丁|番地|番|号)',lambda m:digits[m[1]],s)
    s=re.sub(r'(?<=\d)(?:丁目|丁|番地の|番地|番|号|の)(?=\d|\D|$)','-',s)
    s=s.replace('ー','-').replace('−','-').replace('―','-').replace('－','-')
    return re.sub(r'[\s-]+','',s)
def numphone(s):return re.sub(r'[^0-9]','',unicodedata.normalize('NFKC',s))
def parse_info(d):
    h=d.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," shopInfo ")]')
    if len(h)!=1:raise ValueError('missing shop info')
    p=h[0];title=text(p.xpath('.//h1')[0]);info={}
    for dl in p.xpath('.//dl'):
        dt=dl.xpath('./dt');dd=dl.xpath('./dd')
        if dt and dd:info[text(dt[0])]=dd[0]
    return title,info
def verified_address(actual,base):
    a,b=address_key(actual),address_key(base)
    # base building details may be more specific, but require same geographic/address-number prefix.
    # If the name contains kanji-number spellings, the official store code + exact booking title
    # still need at least prefecture/municipality and a shared first street number.
    if a.startswith(b) or b.startswith(a):return True
    ax=re.search(r'\d+',a);bx=re.search(r'\d+',b)
    if not ax or not bx:return False
    pa=a[:ax.start()];pb=b[:bx.start()]
    return bool((pa==pb or pa.endswith(pb) or pb.endswith(pa)) and ax.group()==bx.group())
def field(field,value,src,line=None,scope='store_specific_provider'):
    return dict(field=field,value=value,source_id=src,source_line=line,scope=scope)
def conditions(info,src,kind):
    out=[]
    if '営業時間' in info:
        v=text(info['営業時間'])
        if v and len(v)<120:out.append(field('service_hours','予約窓口の掲載営業時間：'+v+'。最終受付・空きは別確認。',src,info['営業時間'].sourceline))
    if '休日' in info:
        v=text(info['休日'])
        if v and len(v)<90:out.append(field('service_hours','掲載休日：'+v+'。臨時休業は別確認。',src,info['休日'].sourceline))
    # The booking page explicitly offers a login-gated reservation workflow; never submit it.
    out.append(field('reservation','当該店舗の公式案内からオンライン予約ページに到達。ログインが必要（予約成立・空き未確認）。',src))
    if 'その他' not in info:return out
    e=info['その他'];parts=re.split(r'\n|<br\s*/?>',html.tostring(e,encoding='unicode',method='html'))
    plain=e.text_content()
    # lxml text_content discards breaks, split br-preserving strings from source element.
    lines=[re.sub(r'\s+',' ',html.fromstring('<p>'+part+'</p>').text_content()).strip() for part in parts if part.strip()]
    alltext=unicodedata.normalize('NFKC','\n'.join(lines)).replace('〜','~').replace('～','~')
    def add(f,v):out.append(field(f,v,src,e.sourceline))
    if re.search('ワクチン|予防接種',alltext):
        v='ワクチン接種証明の案内あり'
        if re.search('1年以内|一年以内|1年に1回',alltext):v+='（1年以内の記載）'
        if '狂犬病' in alltext:v+='、犬は狂犬病予防接種の証明も案内'
        add('bring_items',v+'。個体・接種条件を予約時確認。')
    if re.search('身分証|免許証|本人確認',alltext):add('bring_items','身分証明・本人確認書類の案内あり。')
    if kind=='hotel' and re.search('フード|食事|食器|リード|首輪|ハーネス|ごはん|ご飯',alltext):
        tokens=[word for word in ('フード','食事','食器','リード','首輪','ハーネス','トイレシーツ','トイレ砂','タオル','ベッド','おやつ') if word in alltext]
        if tokens:add('bring_items','預かり時の持参物として'+ '・'.join(tokens)+'の記載あり（個別条件確認）。')
    for m in re.finditer(r'(\d{1,2})\s*歳\s*(?:~|から|〜)\s*(\d{1,2})\s*歳',alltext):
        if int(m[1])<=int(m[2])<=25:add('eligible_user',f'年齢範囲の記載：{m[1]}〜{m[2]}歳。対象動物・例外は要確認。')
    for line in lines:
        t=unicodedata.normalize('NFKC',line)
        if re.search(r'\d{1,2}歳以上',t) and re.search('お受けでき|お断り|お預かりでき|不可|新規',t):
            age=re.search(r'(\d{1,2})歳以上',t)[1]
            add('prohibited',f'{age}歳以上'+('の新規利用' if '新規' in t else '')+'について受付制限の記載あり。対象・例外確認。')
    if re.search('高齢|持病|体調',alltext) and re.search('お断り|中断|お受けでき|ご相談|預かりでき',alltext):
        add('prohibited','高齢・持病・健康状態等により受付相談・制限がある旨の記載。')
    if re.search('噛み|かみ癖|凶暴|攻撃性|暴れ',alltext) and re.search('断り|中断|受けでき',alltext):
        add('prohibited','攻撃性や噛み癖等により受付不可・中断となる場合の記載。')
    if re.search('ノミ|ダニ',alltext) and re.search('断り|中断|駆除|駆虫|ご来店',alltext):
        add('prohibited','ノミ・ダニ等の対策・受付制限に関する案内あり。')
    if '夜間' in alltext and ('無人' in alltext or 'スタッフ不在' in alltext):
        add('service_hours','夜間は無人またはスタッフ不在の記載あり。')
    if '予約優先' in alltext:add('reservation','予約優先の記載。')
    if '完全予約制' in alltext:add('reservation','完全予約制の記載。')
    elif '予約制' in alltext:add('reservation','予約制の記載。')
    if re.search('当日.{0,30}(?:施術可能|受付可能|お受け|対応可能)',alltext):add('same_day','当日でも受付できる場合がある旨の案内。空き・作業内容確認。')
    if re.search(r'当日(?:の)?(?:予約|受付|施術|利用).{0,18}(?:不可|お断り|できません)',alltext):add('same_day','当日受付に制限がある旨の案内。')
    if re.search('キャンセル料|キャンセル扱い|返金不可|返金でき',alltext):add('prohibited','取消・変更にキャンセル扱いまたは返金制限の記載あり。詳細は個店規定。')
    if re.search('追加料金|別途料金|別料金|割増|追加費用',alltext):add('fee_scope','毛量・仕上げ・繁忙日等により追加料金が生じる記載あり（具体条件要確認）。')
    if re.search('前払|前払い|お預かり時|お預り時',alltext):add('procedure','支払い時期に前払・預かり時等の指定あり。')
    if re.search('お迎え|お引渡し|お迎え時間',alltext):add('delivery','来店預かり・迎えまたは引渡し時間の案内あり。')
    # Specific arithmetic cancellation percent only from unambiguous pattern.
    if '2日から7日前50%返金' in alltext and '当日' in alltext and '返金不可' in alltext:
        add('prohibited','取消時の返金：8日前全額、7〜2日前50%、前日・当日は返金なしの記載。')
    return out
def get_amounts(line):
    return list(re.finditer(r'(?<![\d,])(?:\d{1,3}(?:,\d{3})+|\d{2,6})\s*円\s*(?:\(税込\))?\s*([~〜～]|より)?',line))
def amount(m):return int(re.sub(r'[^0-9]','',m.group().split('円')[0]))
def parse_prices(pdf,phone,store_name,kind):
    try:t=subprocess.check_output(['pdftotext','-layout',str(pdf),'-'],timeout=15,stderr=subprocess.DEVNULL).decode('utf-8','replace')
    except Exception:return [],'text_extraction_failed'
    if not t.strip():return [],'image_or_no_text'
    t=unicodedata.normalize('NFKC',t)
    # The linked PDF must identify the same pet business by title/name or business phone.
    nm=norm(store_name).replace('コーナン','').replace('ペットプラザ','')
    if len(phone)<9 or phone not in numphone(t):
        if not nm or nm not in norm(t):return [],'pdf_identity_unconfirmed'
    examples=[]
    for pn,page in enumerate(t.split('\f'),1):
        if kind=='hotel':
            if not re.search('ホテル料金|ホテル価格|ペットホテル|宿泊料金',page):continue
            lines=page.splitlines()
            header=None
            for i,line in enumerate(lines):
                if re.search(r'(?:種類|犬種|区分|サイズ)',line) and re.search(r'1\s*泊',line):
                    header=(i,line);break
            if not header:
                # Official side-by-side template: hotel columns are Cat, small dog,
                # medium, large (or Cat, small dog). Use only explicit 1泊2日 row.
                if 'ペットホテル料金表' in page and 'ネコちゃん' in page[:700] and '小型犬' in page[:700]:
                    for ln in lines[:60]:
                        m=re.search(r'1泊2日',ln)
                        if not m:continue
                        av=get_amounts(ln[m.end():])
                        if len(av) not in (2,4):continue
                        # Number immediately following the explicit cat column is small dog.
                        examples.append(dict(service_id='pet_hotel',label='小型犬（価格表区分）',unit='1泊2日',yen=amount(av[1]),lower_bound=bool(av[1].group(1)),tax='税込' if '税込' in page[:700] else '税区分未確認',page=pn,condition='猫、小型犬等が明示された列の小型犬料金。体重区分、繁忙期、追加料金は原表確認。'))
                        break
                if examples:break
                # Day-rate is not an overnight rate. Keep the literal unit.
                dayhead=next(((i,line) for i,line in enumerate(lines) if '種類' in line and re.search(r'1日料金|初日',line)),None)
                if dayhead:
                    di,dh=dayhead
                    for ln in lines[di+1:di+15]:
                        if not re.match(r'\s*小型犬',ln):continue
                        av=get_amounts(ln)
                        if not av:continue
                        examples.append(dict(service_id='pet_hotel',label=ln[:av[0].start()].strip(),unit='日帰り1日（宿泊単価ではない）' if '日帰り' in dh else '1日・初日料金（泊数に換算不可）',yen=amount(av[0]),lower_bound=bool(av[0].group(1)),tax='税込' if '税込' in page[:500] else '税区分未確認',page=pn,condition='明示された日単位料金。1泊2日と比較しない。'))
                        break
                if examples:break
                continue
            i,h=header
            # Strictly use the first value only if 1泊 is the first price column.
            first=re.search(r'1\s*泊',h)
            if not first:continue
            before=h[:first.start()]
            if re.search(r'時間|預かり|日帰り|一時|1時',before):continue
            tax='税込' if '税込' in h or '税込' in page[:500] else '税区分未確認'
            for line in lines[i+1:i+24]:
                if not re.match(r'\s*(?:小型犬|小型\s*犬|中小型犬|小ルーム|[~〜～]\s*\d+(?:\.\d+)?kg)',line):continue
                amounts=get_amounts(line)
                if not amounts:continue
                label=line[:amounts[0].start()].strip()
                if len(label)>50:continue
                examples.append(dict(service_id='pet_hotel',label=label,unit='1泊' if '1泊2日' not in h else '1泊2日',yen=amount(amounts[0]),lower_bound=bool(amounts[0].group(1)),tax=tax,page=pn,condition='掲載された基本区分。繁忙期・部屋・体重・追加料金・改定状況を確認。'))
                # One adjacent time-price column is usable only when the header and exact row both identify it.
                if len(amounts)>=2 and re.search(r'1\s*時間預かり|一時預かり\s*\(2時間\)|当日預かり',h) and not re.search('以降|繁忙期|延長',h[h.find('1泊')+2:]) and '以降' not in line:
                    unit='1時間（表に別時間の併記あり）' if re.search(r'1\s*時間預かり\s*\(\d+時間\)',h) else '1時間' if re.search(r'1\s*時間預かり',h) else '2時間' if '一時預かり' in h and '2時間' in h else '当日預かり（時間未確定）'
                    examples.append(dict(service_id='pet_temporary_care',label=label,unit=unit,yen=amount(amounts[1]),lower_bound=bool(amounts[1].group(1)),tax=tax,page=pn,condition='掲載された預かり料金区分。時間上限・繁忙期・受付確認。'))
            if examples:break
        else:
            if not re.search('トリミング料金|トリミング価格',page):continue
            lines=page.splitlines();header=next((i for i,line in enumerate(lines) if ('犬種' in line or '種類' in line) and 'シャンプー' in line),None)
            if header is None:continue
            tax='税込' if '税込' in page[:500] else '税区分未確認'
            for line in lines[header+1:header+45]:
                if not re.match(r'\s*(?:トイ[・ ]?プードル|チワワ)',line):continue
                amounts=get_amounts(line)
                if not amounts:continue
                label=line[:amounts[0].start()].strip()
                if len(label)>60 or not re.search('プードル|チワワ',label):continue
                # First displayed price under a shampoo-leading price header.
                hh=lines[header]
                if not re.search(r'(?:犬種|種類)\s+シャンプー',hh):continue
                examples.append(dict(service_id='pet_grooming',label=label,unit='シャンプーコース',yen=amount(amounts[0]),lower_bound=bool(amounts[0].group(1)),tax=tax,page=pn,condition='犬種・体重・毛量等により追加料金。掲載料金例。'))
            if examples:break
    return examples,'parsed' if examples else 'no_unambiguous_target_price'
def pdf_conditions(pdf,kind,src):
    """Only use the relevant service page(s) of an identity-verified price table."""
    try:t=subprocess.check_output(['pdftotext','-layout',str(pdf),'-'],timeout=15,stderr=subprocess.DEVNULL).decode('utf-8','replace')
    except Exception:return []
    out=[]
    for pn,page in enumerate(unicodedata.normalize('NFKC',t).split('\f'),1):
        # Mixed service pages require section-level manual review.
        if re.search('トリミング料金|トリミング価格|シャンプー料金',page) and re.search('ホテル料金|ホテル価格|ペットホテル|宿泊料金',page):continue
        if kind=='hotel' and not re.search('ホテル料金|ホテル価格|ペットホテル|宿泊料金',page):continue
        if kind=='trimming' and not re.search('トリミング料金|トリミング価格',page):continue
        def add(k,v):
            r=field(k,v,src,scope='store_specific_provider_pdf');r['source_page']=pn
            if r not in out:out.append(r)
        if 'ワクチン' in page or '予防接種証明' in page:
            a='予防接種証明に関する案内あり'
            if re.search('1年以内|一年以内|年1回',page):a+='（1年以内・年1回等の記載）'
            if '狂犬病' in page:a+='。狂犬病予防接種証明の記載あり'
            add('bring_items',a+'。個体・接種条件を確認。')
        if '完全予約制' in page:add('reservation','完全予約制との記載。')
        elif '予約優先' in page:add('reservation','予約優先との記載。')
        for line in page.splitlines():
            if re.search(r'\d{1,2}歳以上',line) and re.search('お受けでき|お断り|お預かりでき|受付不可|新規',line):
                age=re.search(r'(\d{1,2})歳以上',line)[1]
                add('prohibited',f'{age}歳以上'+('の新規利用' if '新規' in line else '')+'について受付制限記載。対象・例外確認。')
            if re.search(r'当日(?:でも|の)?(?:受付|施術|予約)',line) and re.search('可能|場合|致し|いたし',line):
                if not re.search('キャンセル|取消|返金',line):add('same_day','当日の受付に関する案内あり。空き・作業内容確認。')
            if re.search('繁忙期|土日祝|休日',line) and re.search(r'追加料金|割増|加算|別途|プラス|\+|＋',line):
                add('fee_scope','繁忙期・休日等に通常料金と異なる追加料金の記載。')
        if re.search('高齢|持病|健康状態|体調',page) and re.search('お断り|中断|お受けでき|ご相談|お預かりでき',page):
            add('prohibited','高齢・持病・体調による利用相談や受付制限の記載。')
        if re.search('ノミ|ダニ',page) and re.search('断り|中断|駆除|駆虫',page):
            add('prohibited','ノミ・ダニの対策・受付制限または施術中断について記載。')
        if kind=='hotel' and '夜間' in page and re.search('無人|不在',page):add('service_hours','夜間無人・スタッフ不在の記載。')
        if re.search('毛玉|もつれ|毛量|オールハサミ',page) and re.search('追加料金|別途料金|別料金',page):add('fee_scope','被毛状態・仕上げによる追加料金の記載。')
    return out

def run(base_dir, matched_file):
    raw=Path(base_dir);matched={x['store_id']:x for x in json.load(open(matched_file))}
    records=[];sources=[];fail=[]
    for receipt in sorted(raw.glob('*.json')):
        rec=json.loads(receipt.read_text());i=rec['store_id'];s=matched[i];k=rec['type'];sid='pet_'+('grooming' if k=='trimming' else 'hotel')
        try:
            p=receipt.with_suffix('.html');b=p.read_bytes()
            if hashlib.sha256(b).hexdigest()!=rec['sha256']:raise ValueError('source hash mismatch')
            d=html.fromstring(b);title,info=parse_info(d)
            # official JSON maps exact numeric code, title/prefecture plus address confirmation.
            name=norm(s['name']).replace('コーナン','').removesuffix('店')
            actual=norm(title).replace('ペットプラザ','').replace('コーナン','').removesuffix('店')
            # Explicitly reviewed store ID/title variants from the official booking directory.
            aliases={'kohnan:201':'フレスポ東大阪','kohnan:219':'グリーンウォーク多摩','kohnan:222':'南十番','kohnan:265':'兵庫松原通','kohnan:347':'港南台バーズ'}
            if not (name in actual or actual in name or (i in aliases and norm(aliases[i]) in actual)):raise ValueError('booking title mismatch')
            actual_address=text(info['所在地']) if '所在地' in info else ''
            # Official directory 0254 and name match; provider omits the 大山字 from same plot.
            address_alias=i=='kohnan:254' and address_key(actual_address)==address_key(s['address'].replace('大山',''))
            if '所在地' not in info or not (verified_address(actual_address,s['address']) or address_alias):raise ValueError('booking address mismatch '+text(info.get('所在地'))[:100] if info.get('所在地') is not None else 'missing address')
            src=f'booking:{i}:{k}'
            sources.append(dict(id=src,url=rec['source_url'],title=title+' '+k,checked_jst=rec['retrieved_jst'][:10],retrieval='public_provider_page_not_in_current_directory' if rec.get('directory_not_listed') else 'official_linked_provider_page',sha256=rec['sha256']))
            phone=numphone(text(info['電話'])) if '電話' in info else ''
            detail=conditions(info,src,k)
            if rec.get('directory_not_listed'):
                detail=[f for f in detail if f['field']!='reservation']
                detail.append(field('reservation','公開予約ページは取得できたが、現在の公式予約一覧に当該コードがない。現行予約受付は未確認。',src,scope='provider_page_not_current_directory'))
            if '当日のご予約は店舗に直接お問い合わせください' in d.text_content():
                detail.append(field('same_day','当日の予約は店舗に直接確認する旨の表示。利用できるとは断定しない。',src))

            detail.append(field('provider',title,src))
            price_status=[]
            prices=[]
            for j,pdf in enumerate(rec['pdfs']):
                if 'error' in pdf:
                    price_status.append(dict(url=pdf['source_url'],status='retrieve_failed'));continue
                f=raw/pdf['file']
                if hashlib.sha256(f.read_bytes()).hexdigest()!=pdf['sha256']:raise ValueError('PDF hash mismatch')
                pp,st=parse_prices(f,phone,s['name'],k)
                ps=src+f':pdf{j}'
                price_status.append(dict(url=pdf['source_url'],status=st,source_id=ps))
                sources.append(dict(id=ps,url=pdf['source_url'],title=title+' リンク先価格表',checked_jst=rec['retrieved_jst'][:10],retrieval='official_linked_price_pdf',sha256=pdf['sha256']))
                if st in ('parsed','no_unambiguous_target_price'):detail.extend(pdf_conditions(f,k,ps))
                if rec.get('directory_not_listed') and k=='trimming':
                    other,other_status=parse_prices(f,phone,s['name'],'hotel')
                    if other_status in ('parsed','no_unambiguous_target_price'):
                        for pr in other:pr['source_id']=ps
                        for svc in ('pet_hotel','pet_temporary_care'):
                            vals=[pr for pr in other if pr['service_id']==svc and svc in s['pet_listing_ids']]
                            if vals:
                                fields=[field('fee',f"{pr['label']}・{pr['unit']}：{pr['yen']:,}円"+('〜' if pr['lower_bound'] else '')+'（'+pr['tax']+'、掲載料金例）',ps,scope='provider_price_pdf_not_current_directory') for pr in vals]
                                fields+=pdf_conditions(f,'hotel',ps) if svc=='pet_hotel' else []
                                records.append(dict(store_id=i,service_id=svc,source_id=src,fields=fields,price_examples=vals,price_status=[dict(url=pdf['source_url'],status=other_status,source_id=ps)],scope='verified_address_pdf_not_current_directory',status='provider_price_source_not_current_booking_list'))
                for price in pp:
                    price['source_id']=ps
                    if price['service_id'] in s['pet_listing_ids']:prices.append(price)
            for price in prices:
                if price['service_id']==sid:
                    detail.append(field('fee',f"{price['label']}・{price['unit']}：{price['yen']:,}円"+('〜' if price['lower_bound'] else '')+'（'+price['tax']+'、'+price['condition']+'）',price['source_id']))
            records.append(dict(store_id=i,service_id=sid,source_id=src,fields=detail,price_examples=prices,price_status=price_status,
                provider_name=title,booking_address=text(info['所在地']),scope='official_directory_id_and_provider_address',status='verified_provider_public_page'))
            # Temporarily retain a separate hotel day-care rate only if the store itself lists day-care.
            short=[v for v in prices if v['service_id']=='pet_temporary_care']
            if short:
                fs=[field('fee',f"{v['label']}・{v['unit']}：{v['yen']:,}円"+('〜' if v['lower_bound'] else '')+'（'+v['tax']+'）',v['source_id']) for v in short]
                records.append(dict(store_id=i,service_id='pet_temporary_care',source_id=src,fields=fs,price_examples=short,price_status=price_status,scope='official_provider_price_table_only',status='verified_provider_public_page'))
        except Exception as e:fail.append(dict(store_id=i,type=k,reason=str(e)))
    return dict(schema='store-provider-detail-1',sources=sources,records=records,failures=fail)
if __name__=='__main__':print(json.dumps(run(sys.argv[1],sys.argv[2]),ensure_ascii=False,indent=2))

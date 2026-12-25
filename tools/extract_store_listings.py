"""Extract public store listing labels from previously downloaded official HTML.
Usage: python tools/extract_store_listings.py DIRECTORY
Requires lxml only for this optional offline extractor. Does not fetch pages.
Each source page must have a sibling .json retrieval receipt.
"""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
def txt(e):return ' '.join(e.text_content().split())
def flat(e):return ''.join(e.itertext()).strip()
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).casefold()
def cls(name):return f'contains(concat(" ",normalize-space(@class)," ")," {name} ")'
def service_link(e,url):
    a=e if e.tag=='a' else next(iter(e.xpath('ancestor::a[1]')),None)
    h=a.get('href') if a is not None else None
    return urljoin(url,h) if h and urlsplit(urljoin(url,h)).scheme in ('http','https') else None
def listing(e,section,url,raw=None,fee=None,extra=None):
    name=raw or flat(e)
    if not name:raise ValueError('Empty listing')
    r=dict(source_section=section,raw_name=name,fee_display=fee,source_line=e.sourceline)
    link=service_link(e,url)
    if link:r['service_source_url']=link
    if extra:r.update(extra)
    return r
def dcm(d,url):
    headings=d.xpath('//h1'); assert len(headings)==1
    heading=txt(headings[0])
    prefix=d.xpath('//*[@class="rt_cf_s_prefecture"]')
    if not prefix:prefix=d.xpath('//*[contains(@class,"rt_cf_s_prefecture")]')
    prefecture=txt(prefix[0]) if prefix else None
    obs=[];ends=[]
    for section,cl in [('service','rt_cf_st_name_d_service'),('facility','rt_cf_st_name_d_facility')]:
        for e in d.xpath(f'//section[@id="01"]//*[{cls(cl)}]'):
            raw=flat(e)
            if raw:obs.append(listing(e,section,url,fee='無料' if '無料' in raw else None))
    for e in d.xpath(f'//section[@id="04"]//*[{cls("rt_cf_st_name_m")}]'):
        raw=flat(e);desc=' '.join(e.xpath('ancestor::li[1]//p/text()'))
        # Use a few tightly scoped factual conditions, not copied promotional prose.
        rule={}
        if '専任のスタッフ' in desc and ('カット' in desc or '加工' in desc):
            rule=dict(condition_summary='専任スタッフによる加工の案内あり',fee_display='有料' if '有料' in desc else None)
        elif '購入いただいた' in desc and ('DIY' in unicodedata.normalize('NFKC',desc)):
            rule=dict(condition_summary='購入品を用いる工作スペース。申込不要の記載あり' if 'お申込不要' in desc else '購入品を用いる工作スペース',fee_display='無料' if '（無料）' in desc else None)
        elif '講師' in desc and 'DIY' in desc:
            rule=dict(condition_summary='講師によるDIY体験の支援を案内')
        elif '専門コーナー' in desc and '自分で' in desc:
            rule=dict(condition_summary='セルフリフォーム向け専門売場')
        if raw=='便利屋ベンベン' and url.endswith('/03_3012.html') and '厚別東店では靴修理を実施しておりません' in desc:
            ends.append(dict(canonical_service_id='shoe_repair',effective_date=None,source_line=e.sourceline,scope='当該店舗・便利屋ベンベンのみ',status='explicit_not_offered'))
        obs.append(listing(e,'specialty',url,extra=rule or None))
    for e in d.xpath('//section[@id="05"]//h3'):
        if txt(e):obs.append(listing(e,'tenant',url))
    for e in d.xpath(f'//td[{cls("rt_cf_s_petshop_service")}]'):
        raw=flat(e)
        # Parentheses may contain repeated labels or conditions, not additional services.
        stripped=re.sub(r'（[^）]*）|\([^)]*\)','',raw)
        for label in re.split(r'[、,，／/・\n]+',stripped):
            if label.strip():
                extra={'source_display':raw}
                if '犬・猫実施' in raw and label.strip() in ('トリミング','ペットホテル'):extra['condition_summary']='犬・猫が対象との記載'
                obs.append(listing(e,'pet_service',url,raw=label.strip(),extra=extra))
    # Keep separately named pet business facilities; omit names of individual employees.
    for e in d.xpath('//td[contains(@class,"petbiz_reg_info") and contains(@class,"base_name")]'):
        if txt(e):obs.append(listing(e,'pet_business',url))
    status='listed' if any(r['source_section']=='service' for r in obs) else 'section_not_observed'
    return heading,prefecture,status,obs,ends,[]
def kohnan(d,url):
    headings=d.xpath(f'//h2[{cls("header-content-name")}]');assert len(headings)==1
    heading=txt(headings[0]);title=d.xpath('string(//title)')
    prefecture=next((x for x in re.findall(r'(?:北海道|東京都|京都府|大阪府|[一-龥]{2,3}県)',title.split('|')[-1])),None)
    section_names={'サービス':'service','施設':'facility','サービス・施設':'mixed','施設・サービス':'mixed'}
    obs=[];seen=set();ends=[];notes=[];found=[]
    for p in d.xpath(f'//p[{cls("font-weight-bold")}]'):
        section=section_names.get(txt(p))
        if not section:continue
        found.append(section)
        for box in p.getparent().xpath(f'./div[{cls("service-custom")}]'):
            names=box.xpath(f'.//span[{cls("font-weight-bold")}]')
            if len(names)!=1:raise ValueError('Unexpected label shape '+url)
            e=names[0];fee=box.xpath(f'.//span[{cls("text-label")}]')
            desc=' '.join(txt(z) for z in box.xpath(f'.//div[{cls("text-description")}]'))
            row=listing(e,section,url,fee=txt(fee[0]) if fee else None)
            link=box.xpath(f'.//a[{cls("text-link")}]/@href')
            if link and link[0].startswith(('https://','http://')):row['service_source_url']=link[0]
            if '整備士不在' in desc:row['condition_summary']='整備士の在店・修理内容によって即時対応できない場合あり'
            elif '購入' in desc and 'DIY' in desc:row['condition_summary']='購入した商品を使うDIYスペース'
            elif '準中型' in desc:row['condition_summary']='準中型免許以上の記載あり'
            elif 'ご購入' in desc and 'すそ' in row['raw_name']:row['condition_summary']='購入品が対象との記載'
            key=(section,row['raw_name'])
            if key in seen:raise ValueError('Duplicate section/label '+url+str(key))
            seen.add(key);obs.append(row)
    # Official store-specific notices of discontinuation need manual review except the already verified exact notice.
    for e in d.xpath(f'//div[{cls("facility-mgs")}]'):
        t=flat(e)
        if any(k in t for k in ('終了','休止','中止','休業','閉店')):
            if url.endswith('/331') and 'レーザー加工' in t and '2027年1月' in t and '一時休止' in t:
                notes.append(dict(source_line=e.sourceline,kind='scheduled_suspension',service_id='laser_processing',effective_month='2027-01',summary='常設PCのメンテナンスに伴い時間貸しとレーザー加工を一時休止予定。再開日は未確認。'))
            elif url.endswith('/337') and '2026年10月25日' in t:
                notes.append(dict(source_line=e.sourceline,kind='explicit_service_ending',effective_date='2026-10-25',summary='店舗受取、合鍵、工具レンタルの終了告知。'))
            else:notes.append(dict(source_line=e.sourceline,notice_review_required=True))
        if url.endswith('/337') and '2026年10月25日' in t and all(k in t for k in ('店舗で受取','合鍵作成','レンタル工具','サービスを終了')):
            ends=[dict(canonical_service_id=k,effective_date='2026-10-25',source_line=e.sourceline,scope='当該店舗のみ') for k in ('store_pickup_order','key_making','tool_rental')]
    status='listed' if 'service' in found and any(r['source_section']=='service' for r in obs) else 'combined_section' if 'mixed' in found else 'section_not_observed'
    return heading,prefecture,status,obs,ends,notes
def main():
    directory=Path(sys.argv[1]);out=[];failed=[]
    for ch in ('dcm','kohnan'):
        baseline=json.loads((ROOT/f'facility-analysis-{ch}.json').read_text())['stores']
        for s in baseline:
            i=s['store_id'];file=directory/(i.replace(':','-')+'.html')
            try:
                b=file.read_bytes();receipt=json.loads(file.with_suffix('.json').read_text())
                if receipt['url']!=s['source_url'] or receipt['store_id']!=i or receipt['final_url'].rstrip('/')!=s['source_url'].rstrip('/') or receipt['http_status']!=200 or hashlib.sha256(b).hexdigest()!=receipt['sha256']:
                    raise ValueError('Receipt/URL mismatch')
                d=html.fromstring(b);heading,region,status,obs,ends,notes=(dcm if ch=='dcm' else kohnan)(d,s['source_url'])
                if region and region!=s['prefecture']:raise ValueError(f'Prefecture mismatch: {region}')
                if not obs:raise ValueError('No listing elements found')
                if len({(r['source_section'],r['raw_name']) for r in obs})!=len(obs):
                    # Some DCM pet-business registrations repeat the same business name; dedup same label/section only.
                    unique={}
                    for r in obs:unique.setdefault((r['source_section'],r['raw_name']),r)
                    obs=list(unique.values())
                out.append(dict(store_id=i,official_name=s['official_name'],official_heading=heading,prefecture=s['prefecture'],
                    source_url=s['source_url'],checked_jst=receipt['retrieved_at_jst'][:10],retrieved_at_jst=receipt['retrieved_at_jst'],
                    retrieval_method='direct_official_http_html',http_status=200,source_html_sha256=receipt['sha256'],
                    name_exact_after_normalization=norm(heading)==norm(s['official_name']),service_list_status=status,
                    observations=obs,explicit_ended_services=ends,notice_review=notes))
            except Exception as e:failed.append(dict(store_id=i,error=str(e)))
    out.sort(key=lambda s:s['store_id'])
    print(json.dumps(dict(schema='direct-store-observations-1',stores=out,failed=failed),ensure_ascii=False,indent=2))
if __name__=='__main__':main()

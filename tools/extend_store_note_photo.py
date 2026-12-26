"""Official facility notes, public locator entries and flower department scope."""
import hashlib,json,re,sys,unicodedata
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
STATUS='store_note_photo_20261226'
DIRECT='store_specific_official_directory'
COMMON='provider_policy_for_verified_store'
HOST='direct_store_listing_condition'
def main(src,host):
    d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith('notephoto:')]
    sources={s['id']:s for s in d['sources']}
    stores={s['store_id']:s for s in json.loads((ROOT/'data/listing-snapshot.json').read_text())['stores']}
    def add(i,svc,sid,fields,scope=COMMON,line=None):
        assert svc in stores[i]['listings'] and sid in sources,(i,svc,sid)
        if fields:d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=[dict(field=k,value=v,scope=scope,source_id=sid,source_line=line,source_page=None) for k,v in fields.items()],price_examples=[],status=STATUS))
    def source(k,jdata=False,title=None):
        m=json.loads((src/(k+('.meta.json' if jdata else '.json'))).read_text());p=src/(k+('.json' if jdata else '.html'))
        assert m['status']==200 and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
        sid='notephoto:'+k
        if sid not in sources:
            v=dict(id=sid,url=m['url'],title=title or m.get('title',k),checked_jst=m['checked_jst'],sha256=m['sha256'],retrieval='direct_official_public_locator_data' if jdata else 'direct_official_public_page_reviewed')
            sources[sid]=v;d['sources'].append(v)
        return sid
    def txt(k):return (src/(k+'.txt')).read_text()
    def host_doc(i):
        p=host/(i.replace(':','-')+'.html');sid='direct:'+i
        assert hashlib.sha256(p.read_bytes()).hexdigest()==sources[sid]['sha256']
        return sid,html.parse(str(p))
    def normalize(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
    # Exact facility notes. One week is lead time, not an outright denial.
    note_ids=[]
    for n in ('100','234','803'):
        i='kohnan:'+n;sid,root=host_doc(i)
        e=root.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," facility-mgs ")]')[0];t=normalize(e.text_content());line=e.sourceline
        if n in ('100','234'):
            assert '当店購入品を無料で実施致します。納期1週間程度' in t
            add(i,'hemming',sid,{'same_day':'当店購入品の無料すそ上げは納期約1週間と個店案内。当日完了は保証されない。','quantities':'仕上がりの目安は約1週間。','purchase_condition':'当店で購入した衣服が無料すそ上げ対象。','fee_scope':'当店購入品のみの無料案内、他店品・持込品の扱いは不明。'},HOST,line)
        if n=='100':
            assert '19:00までの受付' in t and '隣接のPRO店依頼時のみ可能' in t
            add(i,'truck_rental',sid,{'service_hours':'軽トラックの貸出受付は19:00まで。1.5t車の受付時間とは別。','procedure':'1.5tトラック貸出は隣接PRO店へ依頼した場合のみ可。軽トラックとは別条件。','equipment':'軽トラックと1.5tトラックの別区分。1.5tは隣接PRO店への依頼時のみ。'},HOST,line)
        elif n=='803':
            assert '1.5tではなく1.55t' in t
            add(i,'truck_rental',sid,{'equipment':'個店の施設備考で貸出トラックは1.5tではなく1.55tと明示。対象車両の免許は準中型以上の掲載。'},HOST,line)
        note_ids.append(i)
    # Flower specialist store list dynamically rendered by official page.
    # Match official store code, not just general badge or prefecture.
    fp=source('flower_policy');assert 'フラワーラッピング' in txt('flower_policy') and 'ラッピングもお任せください（有料）' in txt('flower_policy') and '店舗により実施しているサービスが異なる' in txt('flower_policy')
    flower=[]
    for code in ('21','22','23','27','28','29','33','34','37','38','39'):
        k='flower_'+code
        j=json.loads((src/(k+'.json')).read_text())
        for entry in j['rt_bn_shops_list']:
            href=entry['rt_cf_s_href']['href'];i='dcm:'+href.rsplit('/',1)[1].removesuffix('.html')
            if i not in stores or 'plant_wrapping' not in stores[i]['listings']:continue
            assert stores[i]['source_url'].endswith(href) and normalize(entry['cf_s_shop_name_abbreviation'])==normalize(stores[i]['official_name'])
            sid=source(k,True,'DCMフラワーショップ公式対象店舗一覧（都道府県コード'+code+'）')
            add(i,'plant_wrapping',sid,{'provider':'DCMフラワーショップ対象店舗一覧に個店名・店舗コード掲載。本店サービス一覧にも植物ラッピングを掲載。'},DIRECT)
            add(i,'plant_wrapping',fp,{'fee':'DCMフラワーショップ一般案内ではフラワーラッピング有料。個店の料金・対象は未確認。','fee_scope':'フラワーショップの花・植物ラッピングの共通有料案内。材料・サイズ別の金額、持込可否は別確認。','worker':'フラワーショップではスタッフによるラッピングの案内。時間によってスタッフ不在の場合あり。'},COMMON)
            flower.append(i)
    # DCM's CSR confirms the chain-operated used printer cartridge collection;
    # combine with individual free label only for that specific program.
    csr=source('ink_csr');assert 'プリンターの使用済みインクカートリッジ' in txt('ink_csr') and '回収箱の設置' in txt('ink_csr')
    ink=[]
    for i,s in stores.items():
        if not i.startswith('dcm:') or 'ink_cartridge_recycling' not in s['listings']:continue
        listing=s['listings']['ink_cartridge_recycling']
        if not any(x.get('fee_display')=='無料' for x in listing['evidence']):continue
        add(i,'ink_cartridge_recycling',csr,{'provider':'DCMの店舗回収事業として使用済みプリンターインクカートリッジの回収箱を設置。実際の再生処理委託先は未確認。'},'chain_policy_for_listed_service')
        sid='direct:'+i
        add(i,'ink_cartridge_recycling',sid,{'fee_scope':'個店サービス欄が「インクカートリッジ回収（無料）」と明示。DCMの使用済みプリンターインク回収制度に限定、他品目・メーカー要件は別確認。'},HOST,listing['evidence'][0].get('source_line'))
        ink.append(i)
    # Photo ME provider public site search. Address must match, or a named
    # store + phone match with explicitly preserved address discrepancy.
    pm=source('photo_query_ascii',True,'ME Group Japan公式設置名検索 DCM（証明写真機）')
    pp=source('photo_policy');pi=source('photo_ikeep');pn=source('photo_myna')
    assert '6か月間' in txt('photo_ikeep') and 'i-keepは有料' in txt('photo_ikeep')
    assert '個人番号カード交付申請書QRコード部分' in txt('photo_myna')
    assert '自動証明写真機' in txt('photo_policy')
    rows=json.loads((src/'photo_query_ascii.json').read_text())
    # Explicit exact municipality/lot entries; two are flagged address spelling or former address.
    mapping={'03_3207':('上尾','上尾市壱丁目上原397','048-783-8211',False),'03_3206':('八王子みなみ野','八王子市みなみ野1-3-1','0426326868',True),'03_3003':('稲田','帯広市稲田町南9線9-1','0155-49-1101',False),'03_3101':('名取','名取市田高字原509番地','022-381-4755',True),'03_3004':('石川','函館市石川町231-1','0138-34-3330',True),'03_3009':('宮前','旭川市南7条通19丁目2182-83','0166-39-2101',True),'03_3002':('木場','釧路郡釧路町木場2-2-3','0154-37-1496',True),'03_0205':('星が浦','釧路市星が浦大通2丁目6-36','0154-54-2111',True),'03_3012':('厚別東','札幌市厚別区厚別東5条1丁目2番10号','011-809-5000',True)}
    photo_exact=[];photo_conflicts=[]
    for n,(name,addr,tel,exact) in mapping.items():
        i='dcm:'+n
        found=[r for r in rows if normalize(r['LocNmKanji'])=='DCM'+name+'店'];assert len(found)==1
        r=found[0];assert normalize(r['Address'])==normalize(addr)
        digits=lambda x:re.sub(r'\D','',x)
        assert digits(r['TelNo'])==digits(tel)
        sid,doc=host_doc(i)
        tr=doc.xpath('//tr[th[contains(.,"電話番号")]]')[0]
        assert digits(tel) in digits(tr.text_content())
        assert r['MachineType']=='S' and '証明' in r['MachServ']
        flags=r['MachServ'];scope=DIRECT if exact else COMMON
        note='' if exact else ' 提供者側の住所表記がDCM現行住所と異なる。屋号・電話一致の候補、機器現況と設置位置は再確認。'
        (photo_exact if exact else photo_conflicts).append(i)
        add(i,'certificate_photo',pm,{'provider':'ME Group Japan Photo MEの公式設置場所検索に当該DCM店舗名と電話を掲載。'+note,'equipment':'自動証明写真機の公式設置情報。機能表示：'+flags+'。'+note},scope)
        add(i,'certificate_photo',pp,{'worker':'Photo MEの自動証明写真機で利用者自身が撮影。','quantities':'提供者の参考サイズ例：履歴書40×30mm 6枚、免許30×25mm 3枚、パスポート・マイナンバー45×35mm 4枚。機種・提出先による。'},COMMON)
        if 'クラウド' in flags:
            add(i,'certificate_photo',pi,{'fee_scope':'画像データのi-keepは有料、機種別金額は撮影画面確認。写真の基本料金は未確認。','delivery':'i-keep対応機の写真データはスマートフォン又はPCからダウンロードできる。事前アプリ不要。','procedure':'撮影後の画面案内からダウンロードページへ進む。保存期間6か月。'},COMMON)
        if 'マイナンバー' in flags:
            add(i,'certificate_photo',pm,{'combination':'当該機器のマイナンバー直接申請対応表示。'},scope)
            add(i,'certificate_photo',pn,{'bring_items':'マイナンバー直接申請時はQRコード付き個人番号カード交付申請書を持参。','same_day':'対応機では撮影と申請送信を同じ機器で行い申請確認証を受け取る。カード交付自体は別。'},COMMON)
    # DNP locator is dated 2026-12-25; exact lots and facility name match.
    dp=source('dnp_ascii');df=source('dnp_faq')
    dd=html.parse(str(src/'dnp_ascii.html'))
    dnp=[]
    for i,name,addr in [('dcm:01_0305','DCM西尾店','愛知県西尾市丁田町杢左28番地'),('dcm:01_0308','DCM豊田店','愛知県豊田市上挙母4-1-1'),('dcm:01_0281','DCM熱田','愛知県名古屋市熱田区花表町2103-1')]:
        rr=[tr for tr in dd.xpath('//tr') if tr.xpath('.//a[normalize-space(text())="'+name+'"]')];assert len(rr)==1
        r=rr[0];assert normalize(addr) in normalize(r.text_content())
        alts=r.xpath('.//img/@alt');assert {'マイナンバー','QR決済','証明写真データダウンロードサービス（Withスマホ）','エクセレントモード（肌補正＆明るさ変更/背景選択）'}<=set(alts)
        add(i,'certificate_photo',dp,{'provider':'DNPフォトイメージングジャパンのKi-Re-i公式設置一覧で当該店舗・住所一致（掲載データ2026年12月25日）。','equipment':'Ki-Re-i機：QR決済、エクセレントモード、Withスマホ、マイナンバー直接申請の掲載。','combination':'マイナンバーカード直接申請、Withスマホ写真データ取得に対応する機器の掲載。'},DIRECT)
        add(i,'certificate_photo',df,{'same_day':'Ki-Re-i共通の撮影所要は約3〜5分。待ち時間・稼働は別。','worker':'音声・画面ガイダンスに従い利用者自身で撮影。','quantities':'通常2回撮影＋2回撮り直しの最大4ショットから1枚選択。設置場所により2回まで。','fee_scope':'設置場所ごとに撮影料金が異なる。装置の表示・メニューで確認。','prohibited':'クレジットカード決済非対応。料金投入後の現場キャンセル・返金不可（機器故障等はコールセンター）。','procedure':'音声ガイドに従い撮影し、申請書のQR読取でマイナンバー申請も可能。','bring_items':'マイナンバー直接申請には個人番号カード交付申請書。現金は1,000円紙幣・500/100/50/10円硬貨、QR決済は対応機。','delivery':'Withスマホ対応機では写真データをスマートフォンにダウンロード。ダウンロード期限7日。'},COMMON)
        dnp.append(i)
    d['store_note_photo_review']={'notes':note_ids,'flower_stores':flower,'ink_stores':ink,'photo_me_exact':photo_exact,'photo_me_address_conflict':photo_conflicts,'dnp_stores':dnp}
    FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
    print({k:len(v) for k,v in d['store_note_photo_review'].items()})
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))

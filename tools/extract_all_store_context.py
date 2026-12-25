"""Read the previously verified direct official store HTML for all 157 store IDs.
Store hours are context, not service reception hours. Only explicit service
conditions are added as fields, preserving original source line and hash.
"""
import hashlib,json,re,sys,unicodedata
from collections import defaultdict
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
def text(e):return ' / '.join(' '.join(v.split()) for v in e.itertext() if v.strip())
def flat(e):return ' '.join(e.text_content().split())
def norm(s):return unicodedata.normalize('NFKC',s)
def cls(s):return f'contains(concat(" ",normalize-space(@class)," ")," {s} ")'
def main():
    root=Path(sys.argv[1]); snap=json.loads((ROOT/'data/listing-snapshot.json').read_text())
    contexts=[];sources=[];records=[];special=[]
    for s in snap['stores']:
        i=s['store_id'];p=root/(i.replace(':','-')+'.html');b=p.read_bytes()
        if hashlib.sha256(b).hexdigest()!=s['source_html_sha256']:raise ValueError('HTML mismatch '+i)
        d=html.fromstring(b);src='direct:'+i
        sources.append(dict(id=src,url=s['source_url'],title=s['official_name'],checked_jst=s['source_checked_at'],retrieval='direct_official_store_html',sha256=s['source_html_sha256']))
        c=dict(store_id=i,official_name=s['official_name'],source_id=src,store_hours_scope='店舗・部門営業時間の掲載。個別サービス受付時間とは別。',opening_hours=[],holiday=None)
        byservice=defaultdict(list)
        def add(k,f,v,el,scope='direct_store_listing_condition'):
            if k not in s['listings']:raise ValueError('Unlisted service '+i+':'+k)
            byservice[k].append(dict(field=f,value=v,source_id=src,source_line=el.sourceline,scope=scope))
        if s['chain_key']=='dcm':
            for tr in d.xpath('//section[@id="01"]//tr'):
                name=tr.xpath('string(th)').strip()
                if name in ('営業時間','休業日'):
                    els=tr.xpath('./td')
                    if els:
                        value=text(els[0])
                        if name=='営業時間':c['opening_hours'].append(dict(value=value,source_line=els[0].sourceline))
                        else:c['holiday']=value
            hs=d.xpath(f'//td[{cls("rt_cf_s_petshop_business_hour")}]')
            if hs:
                e=hs[0];v=text(e)
                c['pet_department_hours']=dict(value=v,source_line=e.sourceline,scope='ペット部門の営業時間、明示的な受付時間を除き個別サービス受付は未確認')
                for k in ('pet_hotel','pet_grooming'):
                    if k not in s['listings']:continue
                    # Parse the three direct explicit service-specific reception strings.
                    if i=='dcm:02_4563' and 'トリミング受付時間' in v and 'ペットホテル受付時間' in v:
                        t='10:00～19:00' if k=='pet_grooming' else '10:00～20:00'
                        add(k,'service_hours','公式店舗の該当サービス受付時間 '+t+'（臨時変更・空き別確認）',e)
                    elif i=='dcm:01_0305' and 'トリミング・ホテルなど各種サービスは10:00～19:00' in v:
                        add(k,'service_hours','公式店舗の各種サービス時間 10:00～19:00（最終受付・空き別確認）',e)
                    elif i=='dcm:03_3103' and '18:00まで' in v:
                        add(k,'service_hours','ペットサービス（ホテル、トリミング等）は18時までと公式明記。',e)
                    # A recorded business name is not by itself a proof of who performs a service.
                    names=[z['raw_name'] for z in s['registered_pet_business_names']]
                    if names:
                        add(k,'provider','店舗の動物取扱登録事業所名：'+'、'.join(names)+'。各サービスの担当主体は個別確認。',e,'store_registered_business_name_not_service_operator')
                pets=d.xpath(f'//td[{cls("rt_cf_s_petshop_service")}]')
                if pets and i=='dcm:03_3003' and '犬・猫実施' in flat(pets[0]):
                    for k in ('pet_hotel','pet_grooming'):add(k,'eligible_user','犬・猫で実施との明示。動物の健康・体重等の受付条件は別確認。',pets[0])
            for e in d.xpath('//section[@id="04"]//*[contains(@class,"rt_cf_st_name_m")]'):
                lab=flat(e);desc=' '.join(e.xpath('ancestor::li[1]//p/text()'))
                if lab=='便利屋ベンベン' and '有料' in desc:
                    for k in ('watch_battery','shoe_repair','key_making','nameplate_making'):
                        if k not in s['listings']:continue
                        if k=='shoe_repair' and i=='dcm:03_3012':continue
                        add(k,'provider','店舗のベンベン案内に当該サービス記載。個店の受付・作業範囲は要確認。',e)
        else:
            for e in d.xpath('//p[normalize-space(text())="営業時間"]'):
                parent=e.getparent()
                v=text(parent)
                if v:c['opening_hours'].append(dict(value=v[:700],source_line=e.sourceline,scope='取得時の曜日別表示、特別営業時間が含まれる場合あり。翌週へ転用しない。'))
            # Direct source descriptions are short store-specific public statements; keep only structured facts.
            for box in d.xpath(f'//div[{cls("service-custom")}]'):
                names=box.xpath(f'.//span[{cls("font-weight-bold")}]')
                if len(names)!=1:continue
                e=names[0];lab=flat(e);desc=' '.join(flat(z) for z in box.xpath(f'.//div[{cls("text-description")}]'))
                if not desc:continue
                if lab=='すそ上げ' and 'お買い上げ' in desc:
                    add('hemming','purchase_condition','当該店舗で購入した衣服のすそ上げを無料で案内。持込衣類は未確認。',e)
                    if '無料' in desc:add('hemming','fee','店舗購入衣類のすそ上げ無料の明記。別条件の持込品は対象と断定しない。',e)
                elif lab=='ペット一時預かり' and '半日' in desc:
                    add('pet_temporary_care','quantities','数時間〜半日程度の預かりと店舗ページに記載。時間単価・受付は別確認。',e)
                elif lab=='ペットホテル' and '預かり' in desc:
                    add('pet_hotel','delivery','旅行・出張時等の預かりサービスと店舗ページに記載。動物・宿泊受入条件別確認。',e)
                elif lab=='ペットトリミング' and 'シャンプー' in desc:
                    add('pet_grooming','worker','カット・シャンプー・爪切り等のサービス掲載。担当者・メニュー詳細確認。',e)
                elif lab=='ペットセルフウォッシュ' and 'お客様' in desc:
                    add('pet_self_wash','worker','利用者自身が設備でペットを洗浄するサービスの明記。',e)
                    add('pet_self_wash','equipment','店舗設備を使用する案内。機種やサイズは要確認。',e)
                elif lab=='自転車簡易修理・調整' and '即時対応できない' in desc:
                    add('bike_repair','same_day','整備士不在・修理内容等により即時対応不可の場合ありと明記。',e)
                elif lab=='セルフ工房' and '購入' in desc:
                    add('self_workshop','purchase_condition','購入した木材等の商品を使うDIY用スペースの明記。',e)
                    add('self_workshop','worker','利用者自身のDIYスペース。スタッフ加工とは別。',e)
                elif lab=='1.5t超トラック貸出 (90分)' and '準中型' in desc:
                    add('truck_rental','eligible_user','1.5t超車両には準中型以上の免許が必要と明記。',e)
                elif lab=='ファーマーズカウンター' and 'エンジン刈払機' in desc and '農業機械' in desc:
                    special.append(dict(store_id=i,source_id=src,source_line=e.sourceline,service_ids=['farm_engine_repair','farm_machine_rental'],description='エンジン刈払機修理と農業機械レンタルの受付案内。機種、持込、料金、レンタル期間、予約は未確認。'))
        if not c['opening_hours']:c['opening_hours_status']='店舗営業時間未取得'
        contexts.append(c)
        for k,fields in byservice.items():
            records.append(dict(store_id=i,service_id=k,source_id=src,fields=fields,price_examples=[],status='direct_store_descriptor'))
    out=dict(schema='store-context-detail-1',contexts=contexts,sources=sources,records=records,supplemental_services=special)
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

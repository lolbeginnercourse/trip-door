"""Evidence-based editorial reasons for inclusion in store trees.
Frequency is calculated only within the selected cohort, not the whole chain.
Absence from a listing is never interpreted as a service being unavailable.
"""
from collections import Counter
from tools.build_purpose_analysis import E

EXCLUDED={'aed','accessible_parking','accessible_restroom','diaper_changing_table','wheelchair_lending','pet_cart','baby_bed','bank_atm','nursing_room','self_checkout','membership_program','free_wifi'}
SPECIAL_EQUIPMENT={'rice_polishing_machine','ev_charging_station','pickup_locker','self_workshop','copy_machine','currency_exchange_machine'}
THEMES={
 'ペット関連の利用先':{'pet_microbubble_shampoo','pet_medical_listing','pet_training_unspecified','pet_self_wash','pet_grooming','pet_hotel','pet_temporary_care','pet_shop_department','pet_live_animal_department'},
 '素材加工・DIY':{'laser_processing','steel_cut','wood_cut','self_workshop','staff_wood_processing_workshop','diy_class','tool_rental','building_material_department','quick_parts_department'},
 '修理・暮らしの支援':{'shoe_repair','watch_battery','key_making','hemming','living_support','convenience_support','nameplate_making','welfare_support_department'},
 '資源回収':{'used_clothing_recycling_free','paper_recycling','recycling_station','cooking_oil_recycling','ink_cartridge_recycling'},
 '車・自転車関連':{'auto_in_car_pit','bike_share','bike_repair','ev_charging_station','dcm_cycle_department'},
 '配送・受取':{'kerosene_delivery','product_delivery','store_pickup_order','pickup_locker','furniture_assembly_delivery','truck_rental'},
 '専門売場・住まい':{'appliance_department','lifestyle_department','remodeling','exterior_center','diy_remodeling_department','rose_herb_department','pharmacy_department','outdoor_department','hobby_department'},
 '地域・その他のサービス':{'local_produce_market','farmers_counter','culture_class','photo_print','certificate_photo','rice_polishing_machine','tax_free_service','currency_exchange_machine','copy_machine','union_member_discount','early_drink_service','coin_laundry_tenant','security_center_tenant','tapas_food','cafe_listing','hundred_yen_shop','cando_tenant'}
}
def theme(k):
    return next((name for name,ids in THEMES.items() if k in ids),'店舗別サービス')
def preferred(k,z):
    return z['status']=='listed' and k not in EXCLUDED and (z['entity_type'] in {'service','co_located_facility','specialty_department','facility','program','product_sales'} or k in SPECIAL_EQUIPMENT or k=='early_drink_service')
def legacy_reasons(snap,detail,supplemental):
    stores=snap['stores'];counts=Counter((s['chain_key'],i) for s in stores for i,z in s['listings'].items() if preferred(i,z));totals=Counter(s['chain_key'] for s in stores)
    rec={}
    for r in detail['records']:rec.setdefault(r['store_id'],[]).append(r)
    sources={x['id']:x for x in detail['sources']}
    result={}
    for s in stores:
        sid=s['store_id'];ch=s['chain_key'];n=totals[ch];src=s['source_url'];kind='DCM' if ch=='dcm' else 'コーナン'
        base=dict(source_url=src,checked=s['source_checked_at'],cohort_size=n,features=[],detail=None)
        spec=supplemental.get('specialty_facilities',{}).get(sid)
        if 'CAMP DEPOT' in s['official_name']:
            base.update(reason='アウトドア専門業態「CAMP DEPOT」を、通常のホームセンター業態とは分けて比較するため選定。',basis='専門業態の公式店舗名・所在地',features=[])
            if spec:
                url=supplemental['sources'][spec['source']]['url']
                base['detail']={'text':spec['name']+'のメーカー公式店舗一覧にも掲載。専門売場の比較対象。','url':url,'checked':supplemental['checked_jst']}
            result[sid]=base;continue
        opts=[(i,z) for i,z in s['listings'].items() if preferred(i,z)]
        # Focus on what users can actually seek: prioritize listed services or
        # specialty facilities by cohort rarity. No inference from nonlisting.
        opts.sort(key=lambda item:(counts[ch,item[0]] + (4 if item[1]['entity_type']=='product_sales' else 0),item[0]))
        chosen=opts[:2]
        if 'PRO' in s['official_name'] and 'steel_cut' in dict(opts):
            chosen=[('steel_cut',dict(opts)['steel_cut'])]+[(i,z) for i,z in opts if i!='steel_cut'][:1]
        if chosen:
            groups=list(dict.fromkeys(theme(i) for i,z in chosen))
            features=[dict(id=i,label=z['label'],listed_count=counts[ch,i],source_url=next((e.get('source_url') for e in z['evidence'] if e.get('source_url')),src)) for i,z in chosen]
            # Same reference cohort denominator; restrict comparative language
            # to the documented listing distribution, never all chain branches.
            facts='・'.join(f'{x["label"]}（選定{n}店中{x["listed_count"]}店掲載）' for x in features)
            base.update(reason=facts+'の公式案内があり、'+('鋼材加工や建設作業向け窓口' if 'PRO' in s['official_name'] else '、'.join(g for g in groups if g!='地域・その他のサービス') or '店舗ごとのサービス')+'の比較に適した調査対象として選定。',basis=f'{kind}の選定{n}店内での掲載数',features=features)
        else:
            base.update(reason='公式店舗案内を、店舗のサービス・設備の比較基準として掲載。',basis='公式店舗案内',features=[])
        if spec:
            url=supplemental['sources'][spec['source']]['url']
            base['detail']={'text':spec['name']+'のメーカー公式店舗一覧にも掲載。専門売場を併せて比較できる。','url':url,'checked':supplemental['checked_jst']}
        tenant=supplemental.get('new_provider_leads',{}).get(sid)
        if tenant and not base['detail']:
            ev=next((e for rows in tenant.get('service_evidence',{}).values() for e in rows if e.get('source') in supplemental['sources']),None)
            if ev:
                ss=supplemental['sources'][ev['source']]
                base['detail']={'text':'別窓口の'+tenant['provider']+'で'+ '・'.join(tenant['listed_services'][:3])+'の掲載。店舗本体のサービスとは別。','url':ss['url'],'checked':ss.get('checked_jst',supplemental['checked_jst'])}
        if not base['detail']:
            # A concise, specifically scoped store condition. Keep complete
            # qualifying language: do not truncate or omit restrictions.
            candidate=[]
            keys={x['id'] for x in base['features']}
            fields={'equipment':0,'carry_in':1,'reservation':2,'same_day':3,'quantities':4,'service_hours':5,'delivery':6,'fee':7}
            scopes={'store_specific','store_specific_official_directory','store_specific_provider','store_specific_provider_reviewed','store_specific_provider_pdf','store_specific_provider_pdf_service_reviewed','direct_store_listing_condition'}
            for r in rec.get(sid,[]):
                label=s['listings'].get(r['service_id'],{}).get('label')
                if not label:continue
                for f in r['fields']:
                    v=f.get('value');ss=sources.get(f.get('source_id'))
                    if f.get('scope') not in scopes or f.get('field') not in fields or not isinstance(v,str) or not 8<=len(v)<=100 or not ss or not ss.get('url','').startswith('https://'):continue
                    if any(w in v for w in ('未確認','未確定','根拠不足','不明','未検証','確認できず','照合待ち','要問い合わせ','未調査','未公表','一般条件は別','別確認')):continue
                    candidate.append((r['service_id'] not in keys,fields[f['field']],len(v),r['service_id'],label,v,ss))
            if candidate:
                best=min(candidate,key=lambda x:x[:4])
                base['detail']={'text':best[4]+'：'+best[5],'url':best[6]['url'],'checked':best[6].get('checked_jst',s['source_checked_at'])}
        result[sid]=base
    return result

def reason_markup(r,details=True):
    text='<span class="selection-reason"><strong>選定理由：</strong>'+E(r['reason'])+'</span>'
    text+=' <a href="'+E(r['source_url'])+'">公式根拠（'+E(r['checked'])+'）</a>'
    seen={r['source_url']}
    for f in r.get('features',[]):
        if f['source_url'] not in seen:
            text+=' <a href="'+E(f['source_url'])+'">'+E(f['label'])+'の根拠</a>'
            seen.add(f['source_url'])
    if details and r.get('detail'):
        d=r['detail'];text+='<br><small><strong>個店の掲載情報：</strong>'+E(d['text'])+' <a href="'+E(d['url'])+'">参照（'+E(d['checked'])+'）</a></small>'
    return text
def directory_item(name,url,address,r,cls='',id_attr='',search=''):
    return '<li class="selection-entry'+(' '+E(cls) if cls else '')+'"'+(' id="'+E(id_attr)+'"' if id_attr else '')+(' data-search="'+E(search)+'"' if search else '')+'><a href="'+E(url)+'"><strong>'+E(name)+'</strong></a>　｜　'+reason_markup(r)+'<br><small>'+E(address)+'</small></li>'

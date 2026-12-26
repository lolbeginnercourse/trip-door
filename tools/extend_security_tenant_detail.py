"""Reviewed DCM security-desk and co-tenant evidence; preserve operator vs service scope."""
from pathlib import Path
if __package__:
 from .purpose_artifact import read_purpose
else:
 from purpose_artifact import read_purpose
import json,hashlib,sys
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'
P='securitydesk:';STATUS='security_tenant_detail_20261226'
EXACT='store_specific_provider_reviewed';LIMITED='provider_policy_for_verified_store';DIRECT='direct_store_listing_condition';REF='third_party_store_reference_not_official'
def main(base):
    d=json.loads(FILE.read_text());d['records']=[r for r in d['records'] if r.get('status')!=STATUS];d['sources']=[s for s in d['sources'] if not s['id'].startswith(P)]
    p=read_purpose(ROOT);m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
    sources={s['id']:s for s in d['sources']};added=set();summary=Counter()
    def txt(k):return (base/(k+'.txt')).read_text()
    def source(k,third=False):
        sid=P+k;md=json.loads((base/(k+'.json')).read_text());b=(base/(k+'.html')).read_bytes()
        assert md['status']==200 and md['sha256']==hashlib.sha256(b).hexdigest(),k
        if sid not in sources:
            sources[sid]=dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval='direct_third_party_public_directory_reviewed' if third else 'direct_official_public_page_reviewed')
            d['sources'].append(sources[sid])
        return sid
    def add(i,svc,k,fields,scope=EXACT,third=False,also=False):
        assert (i,svc) in m
        fs=[]
        for field,val in fields.items():
            key=(i,svc,field)
            was_missing=field in m[i,svc]['unknown_fields'] or any(x.get('source_id','').startswith(P) for x in m[i,svc]['fields'].get(field,[]))
            if (was_missing and key not in added) or also:
                fs.append(dict(field=field,value=val,scope=scope,source_id=source(k,third)))
                if was_missing and key not in added:summary[scope]+=1;added.add(key)
        if fs:d['records'].append(dict(store_id=i,service_id=svc,source_id=source(k,third),fields=fs,price_examples=[],status=STATUS))
    table=[
        ('dcm:01_0251','dcm_toyohashi','aisapo_toyohashi','豊橋汐田橋','扇田21-3','合鍵作成、腕時計電池交換、印鑑・ゴム印・表札'),
        ('dcm:01_0268','dcm_hamamatsu','aisapo_hamamatsu','浜松','中田町800','特殊キーの合鍵、防犯カメラの設置、錠前交換、時計の電池交換'),
        ('dcm:01_0301','dcm_nagoya','aisapo_nagoya','名古屋城北','浪打町1-51','合鍵の作製・腕時計の電池交換、防犯カメラの設置、錠前交換'),
    ]
    # Exact same-address co-tenant pages explicitly identify these services and the desk.
    for i,k,a,name,addr,phrase in table:
        t=txt(a)
        assert name in t and addr in t and phrase in t and '合鍵' in txt(k) and '時計電池交換' in txt(k)
        add(i,'key_making',a,{'worker':'併設セキュリティセンターの受付・作業サービス。アイサポ個店公式の案内で照合。具体的な担当者・資格・作業可能時間は未確認。',
            'combination':'同じ専門窓口の併設サービスにスマートフォン修理と時計電池交換がある。複数件の同時受付・料金・引渡し時刻は未確認。'})
        add(i,'watch_battery',a,{'provider':'併設セキュリティセンター'+name+'店。併設アイサポ個店公式が時計電池交換の取扱を明示。',
            'worker':'併設セキュリティセンターで作業として案内。担当者・資格、店内作業と預かりの区別は未確認。',
            'combination':'同窓口に合鍵作成とアイサポのスマートフォン修理を案内。時計の作業時間や同時受付は未確認。'})
        if 'セキュリティーセンター 9:00～20:00' in txt(k):
            for svc in ('key_making','watch_battery'):
                add(i,svc,k,{'service_hours':'店舗公式の専門窓口通常営業時間9:00～20:00。個別作業の最終受付および休業日は別。'},DIRECT)
        if name=='浜松':
            add(i,'key_making',a,{'eligible_user':'併設個店案内に特殊キーの合鍵を扱う記載。お子様に持たせる鍵の相談例あり。未成年本人の申込条件・具体的な鍵種や作成可否は未確認。',
                'procedure':'併設個店公式に子ども用の鍵の相談例。具体的な鍵を作製できるか専門窓口へ相談。iPhoneの予約方法や見積条件は合鍵へ転用しない。'})
    # Exact partner directory matches DCM store and company-operated branch. Company
    # general services are limited information, never individual acceptance.
    others=[('dcm:01_0208','dcm_seto','瀬戸'),('dcm:01_0214','dcm_ginan','岐南'),('dcm:01_0308','dcm_toyota','豊田'),('dcm:02_4507','dcm_okayama','岡山'),('dcm:02_4563','dcm_namba','難波')]
    for i,k,name in others:
        assert name in txt('security_company') and '合鍵作成' in txt(k) and 'セキュリティセンター' in txt(k)
        assert '一般的な合鍵から特殊キーまで' in txt('security_service') and '鍵・カメラ・電気錠を一括対応' in txt('security_service')
        add(i,'key_making','security_service',{'worker':'照合済みの専門提供者が合鍵製作を事業として案内。自分で加工するサービスではなく依頼する方式。個店の担当者・資格・作業受付時間は未確認。',
            'combination':'照合済み提供者の事業案内では鍵、カメラ、電気錠の一括相談・施工を扱う。個店の受付範囲、施工訪問・同時依頼の可否は未確認。'},LIMITED)
    # Security desk closures explicitly listed for the two stores; do NOT use
    # host-store normal hours as the service's standard hours.
    for i,k in [('dcm:02_4507','dcm_okayama'),('dcm:02_4563','dcm_namba')]:
        assert '2027年1月2日（土）：10:00～18:00（セキュリティーセンター休業）' in txt(k) and '2027年1月3日（日）：10:00～18:00（セキュリティーセンター休業）' in txt(k)
        add(i,'key_making',k,{'service_hours':'2027年1月2日・3日は本体店舗10:00～18:00だが、セキュリティーセンターは休業と公式に明記。'},DIRECT,also=True)
    # Third-party service marketplace: exact name/address, but neither current
    # tenant's official tariff nor a guarantee. Explicit conflicts remain unresolved.
    t=txt('namba_directory')
    assert '大阪府大阪市浪速区湊町1-2-3' in t and 'ダイキセキュリティセンターなんば' in t and '650円（税込）～' in t and '2,750円（税込）～' in t and '最短20分' in t
    add('dcm:02_4563','key_making','namba_directory',{'fee':'外部の店舗紹介サイト掲載参考額：一般合鍵650円（税込）から、ディンプルキー2,750円（税込）から。現行の個店公式料金・実際の総額は未確認。',
      'fee_scope':'外部紹介の下限参考額のみ。鍵種・実物・店舗公式見積もりで確認が必要。',
      'quantities':'外部店舗紹介の作業時間参考：一般ギザギザキー最短10分、ディンプルキー最短20分。現在の所要時間や即日引渡しは未確認。'},REF,True)
    # Conflicting external statement deliberately not used as affirmative evidence.
    # The chain FAQ prohibits copying a spare; leave this discrepancy explicit.
    assert 'スペアキーで合鍵は作れますか？' in t and 'はい、作成できます。' in t
    add('dcm:02_4563','key_making','namba_directory',{'prohibited':'外部の同住所専門店紹介ではスペアキーからの複製可能と記載する一方、DCMの共通FAQはスペアキーからの複製を断る記載。内容に差異があり、当店の現行受付可否は未確定。'},REF,True,also=True)
    d['security_tenant_review']={'exact_co_tenant_stores':[i for i,*_ in table],'provider_common_stores':[i for i,*_ in others],'reference_scope':REF,'namba_conflict':'チェーンFAQと外部店舗紹介の内容が異なる。個店へ確認するまで可否未確定。','source_ids':sorted(s for s in sources if s.startswith(P)),'added_by_scope':dict(summary)}
    FILE.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
    print(dict(summary),len(added))
if __name__=='__main__':main(Path(sys.argv[1]))

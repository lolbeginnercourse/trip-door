"""Verified provider's grooming role, limited add-on consultation and separate purchase trial."""
import hashlib,json,sys
from pathlib import Path
from .purpose_artifact import read_purpose
ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'data/store-detail-additions-20261226.json'; PREFIX='kg52:'; STATUS='kowa_groom_trial_20261226'
LIMIT='provider_policy_for_verified_store'; DATED='dated_store_official_reference'
def main(base):
    d=json.loads(FILE.read_text())
    prior={tuple(x) for x in d.get('kowa_groom_trial_review',{}).get('new_keys',[])}
    d['records']=[r for r in d['records'] if r.get('status')!=STATUS]
    d['sources']=[s for s in d['sources'] if not s['id'].startswith(PREFIX)]
    p=read_purpose(ROOT); m={(r['store_id'],r['service_id']):r for r in p['condition_matrix']}
    old_sources={x['id']:x for x in d['sources']}; new=set(); known=set()
    def txt(k):return (base/(k+'.txt')).read_text()
    def src(k,*terms,retrieval='direct_official_public_page_reviewed'):
        assert all(z in txt(k) for z in terms),(k,terms)
        md=json.loads((base/(k+'.json')).read_text())
        assert md['status']==200 and hashlib.sha256((base/(k+'.html')).read_bytes()).hexdigest()==md['sha256']
        sid=PREFIX+k
        d['sources'].append(dict(id=sid,url=md['url'],title=md['title'],sha256=md['sha256'],checked_jst=md['checked_jst'][:10],retrieval=retrieval))
        return sid
    def add(i,svc,sid,vals,scope=LIMIT):
        r=m[i,svc]; fs=[]
        for f,v in vals.items():
            key=(i,svc,f); (new if f in r['unknown_fields'] or key in prior else known).add(key)
            fs.append(dict(field=f,value=v,scope=scope,source_id=sid))
        d['records'].append(dict(store_id=i,service_id=svc,source_id=sid,fields=fs,price_examples=[],status=STATUS))
    home=src('kowa_home','PetEstheのシャンプー','アロママッサージ','タラソセラピー')
    recruit=src('kowa_recruit','トリマー','シャンプー・カット','飼い主様と普段の悩みや現在の状態をヒアリング',retrieval='direct_official_provider_role_description_reviewed')
    groom={}
    for i,word,phone in [('dcm:01_0208','seto','0561-42-8010'),('dcm:01_0214','ginan','058-259-3375'),('dcm:01_0251','toyohashi','0532-48-1211'),('dcm:01_0268','hamamatsu','053-468-6686'),('dcm:01_0281','atsuta','052-881-6300'),('dcm:01_0300','inazawa','0587-81-3001'),('dcm:01_0301','johoku','052-508-9530'),('dcm:01_0302','mizuho','058-322-9755'),('dcm:01_0323','toyokawa','0533-65-8111')]:
        r=m[i,'pet_grooming']; key='kowa_'+word; sid='gap2:'+key
        # Recheck already captured, individually verified provider official page hashes and listing.
        b=(Path('/tmp/gap2')/(key+'.html')).read_bytes()
        assert hashlib.sha256(b).hexdigest()==old_sources[sid]['sha256']
        t=(Path('/tmp/gap2')/(key+'.txt')).read_text()
        assert 'ワンちゃんトリミング' in t and phone in t,(i,phone)
        assert any(x.get('source_id')==sid for x in r['fields']['provider'])
        add(i,'pet_grooming',recruit,{'worker':'運営コーワペッツ・ペッツフレンズ公式の職務案内ではトリマーがシャンプー、カット、愛犬の状態と飼い主の希望の聞取、アドバイスを担当。犬美容を公式掲載する個店に限った運営共通の担当区分。個店在席人数、保有資格、担当指名、当日受入枠は未確認。'})
        # A provider-level menu/consultation route, not a promise that an individual salon offers these options.
        add(i,'pet_grooming',home,{'combination':'運営公式のトリミングサロン案内にはPetEstheのシャンプーを用いる施術とアロママッサージ・タラソセラピー等のエステの提供例がある。犬美容掲載を照合した個店でこれらのオプションを相談する共通経路に限定。個店の実施有無、同時施術、追加料金や対象犬種は未確認。'})
        groom[i]=dict(source_id=sid,phone=phone)
    assert len(groom)==9
    promo=src('seto_promo','2026.09.30','ペットエキスポ瀬戸店','初回50％OFF・2回目、3回目は30％OFF','2026年10月3日(土)～10月12日(月)')
    # Past, exactly scoped purchase discount: not standard purchase eligibility or current fee.
    add('dcm:01_0208','pet_grooming',promo,{'purchase_condition':'2026年10月3〜12日の瀬戸店限定の対象犬の成約特典として美容割引券を配布した過去例。通常トリミングへの生体購入必須条件ではない。2026年12月の配布・適用可否、券の有効期限は未確認。','fee_scope':'上記10月限定成約特典は初回50%引き、2・3回目30%引きの券。基準コース料金・有効期間・現行配布は未確認、通常価格には使用しない。'},DATED)
    job=src('job_180','ペットプラザ 鎌倉大船店','岡本１１８８－１','ワンちゃんのカットやシャンプー','体調確認','カルテ記入',retrieval='direct_official_provider_linked_recruitment_reviewed')
    add('kohnan:180','pet_grooming',job,{'worker':'提供者公式求人の鎌倉大船店（ホームセンター内岡本1188-1）で犬のカット・シャンプー担当のトリマーを募集。職務に体調確認・ブロー・仕上げ・カルテ記入・お見送りを掲載。現行人数/資格/当日枠は不明。','procedure':'個店求人の職務例：来店時に体調確認、洗浄・ブロー、カット・セット、カルテ記入後お見送り。現行の施術手順・受入条件・予約成立は個店に確認。'},LIMIT)
    trial=src('kowa_trial','下記の東海圏内10店舗限定','11,000円','原則平日のみ','翌日の18時まで','ご利用できるのは1頭のみ','お世話アイテムのレンタル（無料）','生体代金に充当','身分証明書')
    trials={}
    for i,name,phone in [('dcm:01_0208','ペットエキスポ瀬戸店','0561-42-8010'),('dcm:01_0268','ペットエキスポ浜松店','053-468-6686'),('dcm:01_0301','ペットコート名古屋城北店','052-508-9530'),('dcm:01_0302','ペットコート瑞穂店','058-322-9755'),('dcm:01_0323','ペットエキスポ豊川正岡店','0533-65-8111')]:
        assert name in txt('kowa_trial') and phone in txt('kowa_trial') and groom[i]['phone']==phone
        trials[i]=dict(provider=name,phone=phone,source_id=groom[i]['source_id'])
    d['kowa_groom_trial_review']=dict(new_keys=sorted(new),known_field_updates=len(known-new),groom=groom,groom_sources=[home,recruit],promo_source_id=promo,job_source_id=job,trial_source_id=trial,trial_stores=trials,
        groom_note='コーワペッツ・ペッツフレンズの公式職務・美容案内を、運営確認・犬美容掲載を照合したDCM9店に限定。トリマーが洗浄・カット、愛犬の状態と飼い主の希望を聞く業務。ペットエステ（アロマ・タラソ等）の提供例もあるが、各店の実施有無・組合せ・追加費用・当日枠は未確認。個店への相談先を掲載する。瀬戸2026年10月購入特典の初回50%・2/3回30%割引券は過去例で、通常の購入必須条件や現在の料金ではない。',
        trial_note='自分のペットを店舗に預けるホテルとは逆方向。提供者の対象10店の在籍犬について自宅1泊2日（延泊不可）の迎入れ前体験。固定店舗との照合5店のみ別カードに掲載しホテル・短時間預かりの件数や可否を変えない。税込11,000円、購入成立時は生体代へ充当、不成立時は利用料。原則平日、翌日18時までに同店へ戻す、猫不可・1頭のみ、飼育可能な住居と写真付き身分証を用意。ケージ・フード・トイレ用品・食器等を準備（在庫により無料貸出相談）。店頭相談または来店予約、体調等により利用できない場合あり。接種未完了犬の散歩・先住犬との接触は不可。実際の対象犬・空き・予約成立は未確認。')
    FILE.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    print('new',len(new),'known',len(known-new))
if __name__=='__main__':main(Path(sys.argv[1]))

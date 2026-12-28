"""Focused decision cards for locations with similar but material differences.
Each field is retrieved from the exact local record, not transcribed into a
second source of truth. Group comparisons distinguish plan / item / scope.
"""
from tools.build_purpose_analysis import E
from tools.expansion100_topics import clean_public,slug_label
from tools.expansion100_decisions import stable
GROUPS=(
 ('空港・観光施設で手荷物を預ける／当日配送する',
  ('07bc36b43e4c9b58','bbd216d28870330e','7656b8ab7bcad1b6','9e4084e27a36abd2'),
  [('当日手荷物配送','fee'),('当日手荷物配送','service_hours'),('当日手荷物配送','quantities'),('手荷物一時預かり','fee'),('手荷物一時預かり','carry_in'),('手荷物一時預かり','prohibited'),('手荷物一時預かり','reservation')],
  '当日配送は行先・受付締切・サイズ区分が別です。預かりと配送のサイズ・料金を混同せず、締切の記載が複数ある場合は最新の窓口案内を確認してください。'),
 ('個室・会議室の利用人数と予約方法',
  ('3ccfb9661c752b93','caf495084898ef79'),
  [('アクセアカフェ利用','equipment'),('アクセアカフェ利用','reservation'),('アクセアカフェ利用','fee')],
  '個室や会議室の定員・予約料は一般席の利用料金と区別。席数は掲載数であって、空席や希望時刻の予約成立ではありません。'),
 ('犬の美容・セルフ洗浄の条件',
  ('47a6563fe1429bf0','62fb5cb088283bf1'),
  [('トリミング','prohibited'),('トリミング','reservation'),('セルフウォッシュ','carry_in'),('セルフウォッシュ','equipment'),('ペットホテル','reservation'),('ペットホテル','service_hours')],
  'セルフ洗浄とスタッフ施術、宿泊の受付条件は別です。対象動物や予防接種の期間、年齢制限は利用サービスごとに確認してください。'),
 ('浜松の犬猫預かり・セルフ洗浄を比較',
  ('7c70d2b28f8c7211','c3eb64f351e64f70'),
  [('セルフウォッシュ','fee'),('セルフウォッシュ','equipment'),('セルフウォッシュ','reservation'),('ペットホテル','equipment'),('ペットホテル','service_hours'),('ペットホテル','prohibited')],
  '30分の洗浄料金と延長料金、会員区分は別です。宿泊室の区分や受付時間も個別に比較し、動物の条件が異なる場合は料金の単純比較を避けてください。'),
 ('京都のセルフコピーとセルフラミネート',
  ('786a2304855f7395','b00f903a0259391a'),
  [('セルフコピー','fee'),('セルフコピー','carry_in'),('セルフコピー','prohibited'),('セルフラミネート（○）','fee'),('セルフラミネート（○）','quantities'),('セルフラミネート（○）','carry_in')],
  'コピーは用紙に印刷する作業、ラミネートは印刷物を加工する作業です。異なるメニューの料金を同じ作業の価格差として計算しません。'),
)
FIELD={'fee':'料金例','service_hours':'受付時間','quantities':'数量・サイズ・時間','equipment':'設備','carry_in':'持参条件','prohibited':'制限','reservation':'予約条件'}

# The comparison table lives once per brand, so each location's answer
# remains about the local decision rather than copying reciprocal tables.
PRIMARY={
 '07bc36b43e4c9b58':('旭川市内の宿泊施設へ当日送るには', '当日手荷物配送','fee','service_hours'),
 'bbd216d28870330e':('冷蔵・冷凍の手荷物を帯広空港で預けるには','手荷物一時預かり','fee','service_hours'),
 '7656b8ab7bcad1b6':('那覇空港から提携ホテルへ160cm・30kgの荷物を送るには','当日手荷物配送','fee','service_hours'),
 '9e4084e27a36abd2':('退園前に荷物を引き取る／提携ホテルへ配送する','手荷物一時預かり','service_hours','quantities'),
 '3ccfb9661c752b93':('8名用貸会議室と1名用ブースを使い分けるには','アクセアカフェ利用','equipment','reservation'),
 'caf495084898ef79':('6名用ミーティングルームと一般席を使い分けるには','アクセアカフェ利用','equipment','reservation'),
 '47a6563fe1429bf0':('10歳以上の犬のトリミングに関する受付制限','トリミング','prohibited','reservation'),
 '62fb5cb088283bf1':('セルフ洗浄で必要な接種条件・貸出設備','セルフウォッシュ','carry_in','equipment'),
 '7c70d2b28f8c7211':('セルフ洗浄の最初の30分と持参する道具','セルフウォッシュ','fee','equipment'),
 'c3eb64f351e64f70':('セルフ洗浄の延長単位と会員区分','セルフウォッシュ','fee','quantities'),
 '786a2304855f7395':('A3までのセルフラミネートを利用するには','セルフラミネート（○）','quantities','fee'),
 'b00f903a0259391a':('自分の紙を持ち込んでセルフコピーするには','セルフコピー','carry_in','prohibited'),
}
def group_anchor(group):return 'focused-comparison-'+group[1][0]
def guide_path(group):return 'expansion100-compare-'+group[1][0]+'.html'
def focus(s,stores,targets,refs):
    sid=s['id'];group=next((g for g in GROUPS if sid in g[1]),None)
    if not group:return '',0
    title,ids,fields,note=group
    question,lab,*keys=PRIMARY[sid]
    out=['<section id="focused-comparison"><h2>'+E(question)+'</h2>']
    count=0
    for f in keys:
        for r in s['services'].get(lab,{}).get(f,[]):
            if not stable(r):continue
            out.append('<p><strong>'+E(FIELD[f])+'：</strong>'+E(clean_public(r['value']))+' <small>'+E(r['status'])+'｜'+E(clean_public(r.get('qualifier','')))+'｜'+refs(r)+'</small></p>')
            count+=1;break
    if sid=='9e4084e27a36abd2':
        out.append('<p>配送の締切は当日配送欄の10:30と預かり欄の14:00の記載が一致しません。どちらの時刻を適用できるかは窓口に確認し、遅い方で間に合うとは判定しません。</p>')
    out.append('<p><a href="'+guide_path(group)+'#'+group_anchor(group)+'">'+E(title)+'</a>：選定店舗を同じ表で比較できます。</p></section>')
    return ''.join(out),count

def brand_comparison(bid,stores,targets,refs):
    out=[];count=0
    for group in GROUPS:
        title,ids,fields,note=group
        if not all(i in stores and stores[i]['brand_id']==bid for i in ids):continue
        out.append('<section id="'+group_anchor(group)+'"><h2>'+E(title)+'</h2><p>'+E(note)+'</p><div style="overflow-x:auto"><table><thead><tr><th>サービス・利用条件</th>'+''.join('<th><a href="'+E(targets[i])+'">'+E(stores[i]['name'])+'</a></th>' for i in ids)+'</tr></thead><tbody>')
        for lab,f in fields:
            rr=[[r for r in stores[i]['services'].get(lab,{}).get(f,[]) if stable(r)] for i in ids]
            if not any(rr):continue
            out.append('<tr><th scope="row">'+E(lab+'・'+FIELD[f])+'</th>')
            for i,rs in zip(ids,rr):
                if not rs:out.append('<td>—</td>');continue
                r=rs[0]
                out.append('<td>'+E(clean_public(r['value']))+'<br><small>'+E(r['status'])+'｜'+E(clean_public(r.get('qualifier','')))+'｜'+refs(r)+'</small></td>')
            out.append('</tr>');count+=1
        out.append('</tbody></table></div><p>—は該当する比較用根拠が掲載されていない欄であり、利用不可ではありません。条件は各店の確認時点および対象サービスに限定します。</p></section>')
    return ''.join(out),count

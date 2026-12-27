"""Second pass, focused on actual usage conditions. Add only supported scoped records."""
import gzip, json
from pathlib import Path
from tools.expansion_research import ROOT,DATA,load,validate,stats
DATE='2026-12-27'
def apply(d):
 sources={x['id']:x for x in d['sources']}
 def source(k,url,title):
  sources.setdefault(k,dict(id=k,url=url,title=title,checked_jst=DATE,retrieval='official_page_web_search'))
  return k
 def cond(z,field,value,k,scope='chain_policy_for_listed_service',replace=False):
  if z['listing']['status']=='利用不可':return
  if not replace and z['conditions'][field]['value'] is not None:return
  z['conditions'][field]=dict(status='条件付き',value=value,scope=scope,source_id=k)
 def fee(z,yen,unit,k,scope='chain_policy_for_listed_service',note='',tax='税込'):
  if z['listing']['status']=='利用不可':return
  x=dict(yen=yen,unit=unit,source_id=k,scope=scope,tax=tax,condition=note)
  if x not in z['price_examples']:z['price_examples'].append(x)
  cond(z,'fee',f'{yen:,}円／{unit}（{tax}）'+('・'+note if note else ''),k,scope)
 caster=source('minit-caster-detail','https://www.minit.co.jp/service/suitcase_repair/caster/','キャスター・車輪修理：タイプ別条件・価格')
 minfaq=source('minit-estimate-faq','https://www.minit.co.jp/support/faq/shoe_repair/001292/','修理相談・見積りFAQ')
 cut=source('cainz-cut-faq','https://customer.cainz.com/support/faq/0000000169/0000000171/000001427','木材加工費・購入条件FAQ')
 faq=source('magic-alteration-faq','https://www.magicmachine-rs.com/faq/','洋服のお直しFAQ')
 embroidery=source('magic-embroidery-historical','https://www.magicmachine-rs.com/sv_onepoint/','2024年ワンポイント刺繍案内（料金の現行適用未確認）')
 revision=source('magic-price-revision','https://www.magicmachine-rs.com/news_price20261201/','2026年12月1日料金改定の告知')
 copy=source('kinkos-copy-common','https://www.kinkos.co.jp/service/self-copy/','セルフコピー公式条件・価格')
 laminate=source('kinkos-laminate-common','https://www.kinkos.co.jp/service/self-laminate/','セルフラミネート公式条件・価格')
 kinkfaq=source('kinkos-self-faq','https://www.kinkos.co.jp/faq/services/','セルフサービス予約FAQ')
 toolfaq=source('cainz-tool-faq','https://reserve.cainz.com/faq','レンタル工具利用条件FAQ')
 truck=source('cainz-truck-faq','https://customer.cainz.com/support/faq/0000000061/0000000106/000017195','サービスカー貸出条件')
 for s in d['stores']:
  z=s['services']
  if s['chain_key']=='minit':
   for id in ('suitcase_wheel','suitcase_handle','suitcase_body','suitcase_lock_zip'):
    if id not in z:continue
    t=z[id]
    cond(t,'procedure','現物を持参して状態・修理内容・見積りを相談。スマホから画像で事前相談も可能',minfaq)
    cond(t,'fee_scope','修理価格は部材・破損状態・構造で変動。保険用の正式見積書は別料金',caster if id=='suitcase_wheel' else 'minit-suitcase')
    cond(t,'bring_items','修理現物を持参。画像見積りと受付成否は別',minfaq)
   if 'suitcase_wheel' in z:
    t=z['suitcase_wheel']
    cond(t,'quantities','一般ダブルは50・55・60mm、埋め込み型は2箇所単位等。車輪形式で区別',caster,replace=True)
    cond(t,'prohibited','ロック付きや一部カバー付きのダブル車輪は修理対象外。交換後はストッパー機能を失う場合あり',caster,replace=True)
    cond(t,'same_day','通常一輪・二輪は最短15分の案内。特殊ブランドは数日〜数週間預かり、形式により異なる',caster,replace=True)
    cond(t,'fee_scope','形式・箇所数・構造で変動。掲載最低価格を最終見積額としない',caster,replace=True)
    fee(t,4400,'一般ダブルキャスター1か所から',caster,note='2タイヤの付いた1脚。4か所同時16,500円の例')
    fee(t,11000,'埋め込み2輪1台・2か所から',caster,note='通常一輪や一般ダブルとは異なる')
    fee(t,10340,'キャスター全体・ハウジング1か所から',caster,note='部材・状態により変動')
   if s['store_id']=='minit:normal':
    for id in ('shoe_sole','bag_repair'):
     if id in z:
      cond(z[id],'carry_in','現品を店頭に持参し状態を確認',minfaq)
      cond(z[id],'delivery','靴・スニーカー・バッグ・財布の画像見積りと配送修理受付は2025年11月から停止の共通案内',minfaq)
  if s['chain_key']=='cainz' and 'wood_material_cut' in z:
   t=z['wood_material_cut']
   cond(t,'purchase_condition','購入した当日の同一カインズ店舗の木材が対象（資材の種類別条件は確認）',cut)
   cond(t,'carry_in','スタッフによる木材カットは他店購入・自宅保管の木材を対象としない共通案内',cut)
   cond(t,'worker','スタッフに木材カットを依頼するサービス。セルフ工房とは別',cut)
   cond(t,'fee_scope','直線10カット無料となる対象カードあり。その他の適用条件は公式確認',cut)
   fee(t,50,'木材1カット',cut,note='同一店舗で当日購入した木材のみ')
  if s['chain_key']=='cainz':
   if 'tool_rental' in z:
    t=z['tool_rental']
    for f,v in [('reservation','商品・受取店舗・貸出日を指定して申し込み'),('bring_items','貸出時に身分証明書を確認'),('fee_scope','貸出日に全額前払い。延長追加料・消耗品別、早期返却の返金なし'),('procedure','準備完了メール後に指定窓口で貸出・返却'),('prohibited','営業時間外の貸出・返却および配送レンタル不可'),('delivery','店頭貸出・同じ場所への返却'),('worker','工具は利用者が使用。操作不備による破損費用は利用者負担'),('service_hours','店舗営業時間中のみ貸出・返却（個別枠は別確認）')]:cond(t,f,v,toolfaq)
   if 'truck_rental' in z:
    t=z['truck_rental']
    for f,v in [('purchase_condition','当日その店で購入した運搬対象商品で所定条件を満たす場合'),('reservation','電話の事前予約不可'),('service_hours','当日最終貸出受付は閉店120分前'),('procedure','車両借用書を確認し署名'),('same_day','当日購入時の貸出。車両状況により不可')]:cond(t,f,v,truck)
  if s['chain_key']=='kinkos':
   for id in ('self_copy','self_laminate','self_usb_print','self_pc'):
    if id in z:cond(z[id],'reservation','一般セルフサービスは予約制でなく受付順。機器の空きは要確認',kinkfaq)
   if 'self_copy' in z:
    t=z['self_copy']
    for f,v in [('carry_in','コピー機に対応する持込用紙なら印刷可能'),('equipment','コピー機・穴あけ・ホチキス対応の案内。店舗機種は別確認'),('fee_scope','会員割引、地域・精算条件による価格差あり'),('quantities','白黒A4/A3/B5/B4、カラーも寸法別')]:cond(t,f,v,copy)
    fee(t,11,'白黒A4・A3・B5・B4 1面',copy,note='共通表示価格、会員割引等別')
    fee(t,55,'カラーA4・B5・B4 1面',copy,note='共通表示価格、会員割引等別')
   if 'self_laminate' in z:
    t=z['self_laminate']
    for f,v in [('carry_in','写真程度の厚みまで持込原稿に対応。貼合せは相談'),('prohibited','感熱紙等の熱に弱い物、代替不能の貴重品、公文書・有価証券等は対象外'),('quantities','最大A3、名刺/写真/A4/A3/B5/B4、厚手はA4/A3'),('equipment','熱圧着式ラミネーター'),('fee_scope','厚み・サイズ別、地域による料金差あり'),('procedure','フィルムに原稿を入れて利用者が機器操作')]:cond(t,f,v,laminate)
    fee(t,165,'A4/B5標準100µm 1枚',laminate,note='共通表示価格')
    fee(t,275,'A3/B4標準100µm 1枚',laminate,note='共通表示価格')
  if s['chain_key']=='magic':
   if 'clothes_alteration' in z:
    t=z['clothes_alteration']
    for field,value in [('carry_in','手持ちの衣類を店頭で相談可能'),('worker','店舗スタッフが加工内容を提案。特殊設備がない場合は加工センターへ預かり'),('procedure','現物の素材・余り縫い代・状態を見て加工可否と見積りを相談'),('fee_scope','素材・仕様・直す箇所等で料金は変動'),('prohibited','素材・構造・縫い代によって希望の仕上げに対応できないことがある')]:cond(t,field,value,faq)
   if 'onepoint_embroidery' in z:
    t=z['onepoint_embroidery']
    cond(t,'carry_in','洋服・ハンカチ等の布製品、入園入学用品の持込刺繍の公式案内（掲載店の現在の素材条件は要確認）',embroidery,'dated_official_announcement')
    cond(t,'fee_scope','2026年12月1日に一部料金改定。2024年掲載料金は現行価格として使用しない',revision,'brand_common')
    cond(t,'quantities','過去公式案内では50種類以上の絵柄。現在の柄数は要確認',embroidery,'dated_official_announcement')
    note='刺繍は店舗ページに現行掲載。旧告知の770円は2026年12月改定後の適用が不明のため料金例に含めない。'
    if note not in s['notes']:s['notes'].append(note)
 d['sources']=list(sources.values())
 return d
if __name__=='__main__':
 d=load();before=stats(d);d=apply(d);validate(d)
 (ROOT/DATA).write_bytes(gzip.compress((json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n').encode(),mtime=0));print(json.dumps({'before':before,'after':stats(d)},ensure_ascii=False,indent=2))

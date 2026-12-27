(function(root){
'use strict';
const normalize=x=>String(x||'').normalize('NFKC').toLowerCase().replace(/[\s　]+/g,' ').trim();
// Do not discard unrecognized requirements. A query can match a location,
// but requested conditions need their own evidence for the exact service.
const unknownKey='unresolvedCondition';
function parse(query,cfg){
 let q=normalize(query),rest=q,region=null,city=null,landmark=null,ambiguousCity=null,geoConflict=false;
 const prefs=cfg.prefectures.slice().sort((a,b)=>b.length-a.length);
 for(const p of prefs){if(rest.includes(p)){region=p;rest=rest.replace(p,' ');break;}}
 // Exact station/airport first: 名古屋駅 must not become 名古屋市.
 const lm=rest.match(/(東京駅|京都駅|大阪駅|名古屋駅|羽田空港|成田空港|羽田|成田|博多駅|新宿駅)/);
 if(lm){landmark=lm[1];rest=rest.replace(lm[1],' ');const lp=({'東京駅':'東京都','京都駅':'京都府','大阪駅':'大阪府','名古屋駅':'愛知県','羽田空港':'東京都','羽田':'東京都','成田空港':'千葉県','成田':'千葉県','博多駅':'福岡県','新宿駅':'東京都'})[landmark];if(region&&region!==lp)geoConflict=true;else region=region||lp;}
 // Nationwide municipality names, including same-named municipalities that
 // do not happen to occur in the selected-store cohort.
 const cityMap={...cfg.cities,...cfg.cityCandidates};
 const cities=Object.entries(cityMap).sort((a,b)=>b[0].length-a[0].length);
 for(const [c,p] of cities){if(rest.includes(c)){const ps=Array.isArray(p)?p:[p];if(region&&!ps.includes(region))geoConflict=true;else if(!region&&ps.length===1)region=ps[0];else if(!region)ambiguousCity=ps;city=c;rest=rest.replace(c,' ');break;}}
 if(!region&&!city){
  for(const [c,p] of cities){const a=c.replace(/市$/,'');if(c.endsWith('市')&&a.length>=2&&!prefs.some(p=>p.replace(/[都府県]$/,'')===a)&&rest.includes(a)){const ps=Array.isArray(p)?p:[p];city=c;if(ps.length===1)region=ps[0];else ambiguousCity=ps;rest=rest.replace(a,' ');break;}}
 }
 if(!region&&!city){for(const p of prefs){const a=p.replace(/[都府県]$/,'');if(a.length>=2&&rest.includes(a)){region=p;rest=rest.replace(a,' ');break;}}}
 const pairs=[];for(const [key,t] of Object.entries(cfg.topics))for(const label of t.aliases)pairs.push([normalize(label),key]);
 pairs.sort((a,b)=>b[0].length-a[0].length);
 const topics=[];
 const addTopic=k=>{if(cfg.topics[k]&&!topics.includes(k))topics.push(k);};
 for(const [alias,key]of pairs){if(rest.includes(alias)){addTopic(key);rest=rest.split(alias).join(' ');}}
 // Slot-in natural forms that do not contain an exact registered alias.
 if(/タイヤ.{0,24}(?:交換|取付|取り付け|脱着|持[ち]?込)|(?:持[ち]?込|中古).*タイヤ/.test(q))addTopic('tire');
 if(/(?:犬|猫|ペット).{0,25}(?:預け|宿泊|泊)|(?:ペット|ドッグ)ホテル/.test(q)&&!topics.includes('pet-groom'))addTopic('pet-hotel');
 if(/(?:靴|かかと).{0,12}(?:修理|直し|直す|直したい)/.test(q))addTopic('shoe');
 if(/木材.{0,22}(?:加工|カット|切|工作)/.test(q))addTopic('wood');
 // A disclosed long natural compound is not a different new service.
 const topic=topics[0]||null;
 const criteria=[],unresolved=[],numeric={};
 const add=c=>{if(!criteria.includes(c))criteria.push(c)};
 const hold=reason=>{if(!unresolved.includes(reason))unresolved.push(reason)};
 if(/持ち?込|持参/.test(q))add('bring');
 if(/無料|タダ/.test(q))add(/無料.{0,5}(?:見積|査定|相談)|(?:見積|査定|相談).{0,5}無料/.test(q)?'freeEstimate':'free');
 if(/当日|即日|今日/.test(q))add(/(?:当日|即日|今日).{0,15}(?:仕上|完了|直して|印刷)|(?:仕上|完了).{0,8}(?:当日|即日)/.test(q)?'sameDayComplete':'sameDay');
 if(/予約(?:なし|不要|せず)|予約しない|無予約/.test(q))add('noBooking');
 if(topic==='pet-hotel'){
  if(/猫/.test(q))add(/一泊|1泊|宿泊|泊め/.test(q)?'catNight':'cat');
  else if(/一泊|1泊|宿泊|泊め/.test(q))add('overnight');
  if(/大型犬/.test(q))add('largeDog');
  if(/(?<!\d)10歳/.test(q))add('age10');
  else if(/\d+歳/.test(q))add('ageNotParsed');
  if(/生後|\d+\s*(?:ヶ|か|カ|ケ|ヵ|箇)?月齢|\d+[ヶかカケヵ箇]月/.test(q))hold('月齢条件');
  if(/(?:初めて|初回|新規).*(?:ネット|オンライン|web).*(?:予約)|(?:ネット|オンライン|web).*初回.*予約/i.test(q))add('firstOnline');
  if(/(?:試し預かり|事前練習|お試し).*(?:なし|無し|せず|不要)/.test(q))add('noTrial');
  if(/(?<!\d)8泊/.test(q))add('eightNights');
  else if(/\d+泊/.test(q)&&!/(?<!\d)1泊(?!\d)/.test(q))add('nightsNotParsed');
  if(/投薬|服薬|薬を|薬が/.test(q))add('medication');
  if(/24時間.*(?:常駐|スタッフ|職員)|(?:常駐|スタッフ|職員).*24時間/.test(q))add('staff24h');
  if(/日帰り|数時間|一時預かり/.test(q))add('hotelDay');
  if(/\d+(?:\.\d+)?(?:kg|キロ|cm)/i.test(q))add('sizeNotParsed');
 }
 if(topic==='luggage-delivery'&&/から.*(?:ホテル|宿泊先|配送)/.test(q))add('dispatch');
 if(topic==='bike'&&/パンク/.test(q))add('puncture');
 if(topic==='shoe'&&/かかと/.test(q))add('heel');
 if(topic==='print'&&/ポスター/.test(q))add('poster');
 if(topic==='wood'){
  if(/木材/.test(q))add('woodMaterial');
  if(/購入(?:せず|しない|していない)|買わず|他店購入|自宅の木材/.test(q))add('bring');
  if(/自分で|セルフ|自ら/.test(q))add('selfWorker');
  else if(/切ってもら|スタッフ|店員/.test(q))add('staffWorker');
  if(/\d+\s*(?:カット|回|mm|cm)/.test(q))hold('木材の寸法・加工回数');
 }
 if(topic==='luggage'){
  if(/冷蔵/.test(q))add('refrigerated');
  if(/冷凍/.test(q))add('frozen');
  let cm=q.match(/3辺(?:合計|計)?\s*(\d+(?:\.\d+)?)\s*cm/),kg=q.match(/(\d+(?:\.\d+)?)\s*(?:kg|キロ)/);
  if(cm){numeric.luggageCm=+cm[1];add('luggageCm:'+cm[1]);}else if(/\d+\s*(?:cm|サイズ)/.test(q))hold('荷物寸法');
  if(kg){numeric.luggageKg=+kg[1];add('luggageKg:'+kg[1]);}
 }
 if(topic==='tool-rental'){
  let nights=q.match(/(\d+)泊(?:\s*(\d+)日)?/),days=q.match(/(\d+)日(?:間)?/);
  if(nights){const n=+nights[1]+1;if(nights[2]&&+nights[2]!==n)hold('貸出日数の指定不一致');else{numeric.toolDays=n;add('toolDays:'+n);}}
  else if(days){numeric.toolDays=+days[1];add('toolDays:'+days[1]);}
  else if(/\d+時間|一週間|週間/.test(q))hold('貸出期間');
 }
 if(topic==='tire'){
  if(/輸入車/.test(q))add('importCar');
  if(/中古/.test(q))add('tireUsed');
  if(/\d+\s*(?:インチ|本|サイズ|輪)|tpms/i.test(q))hold('タイヤのサイズ・本数・作業区分');
 }
 if(topic==='coworking'){
  if(/アルコール|飲酒/.test(q)){add('alcohol');const i=criteria.indexOf('bring');if(i>=0)criteria.splice(i,1);}
  if(/18歳未満|未成年/.test(q)){if(/一人|ひとり|単独|保護者なし/.test(q))add('minorAlone');else hold('未成年利用条件');}
 }
 if(['sewing','fabrication','accessory-workshop','wrapping','chopstick'].includes(topic)&&/初心者/.test(q))add('beginner');
 if(['truck','tool-rental','pet-groom'].includes(topic)&&/非会員|会員でなく|会員登録なし/.test(q))add('nonmember');
 if(/外国人|外国籍|国籍|国際免許|外国免許/.test(q))add('foreignEligibility');
 if(topic==='photo'&&/ハーフサイズ/.test(q)){add('halfFilm');if(/当日|即日|今日/.test(q))hold('ハーフサイズの当日仕上げ条件');}
 if(topic==='print'&&/\b[a-b][0-9]\b|\d+(?:cm|mm|インチ)/i.test(q))hold('用紙・出力サイズ');
 // Restrict broad purpose pages to the requested actual service type.
 const subtype={};
 if(/セルフウォッシュ|自分で.{0,12}(?:犬|猫|ペット).{0,8}洗|自分で洗/.test(q))subtype['pet-groom']='selfWash';
 else if(/トリミング|スタッフ.{0,8}シャンプー/.test(q))subtype['pet-groom']='staffGroom';
 if(topic==='tire'&&/交換|脱着|取付|取り付け/.test(q))subtype.tire='tireWork';
 if(topic==='tire'&&/保管/.test(q)&&!(/交換|脱着|取付/.test(q)))subtype.tire='tireStore';
 // Common unhandled concrete tokens never silently disappear.
 if(/持ち?込|持参/.test(q)&&!/木材|タイヤ|アルコール|冷蔵|冷凍|荷物|靴|衣類|工具|写真|フィルム|ペット|犬|猫|データ|原稿/.test(q))hold('持込品の具体的条件');
 if(/\d+(?:\.\d+)?(?:kg|キロ|cm|mm|インチ|本|回|枚|頭|時間|円|分)/i.test(q)&&!['luggage','tool-rental','tire','wood','pet-hotel','print'].includes(topic))hold('数量・寸法・金額・時間の指定');
 if(/(?:予算|以内|以下|以上|限定|のみ|専用|未満|持病|妊娠|障害|アレルギー|深夜|24時間|営業時間外|子供|子ども|小学生|高校生|高齢者)/.test(q)&&!/18歳未満|24時間.*(?:常駐|スタッフ)|(?:kg|cm|歳)以内|初心者/.test(q))hold('その他の限定条件');
 if(/(?:ネット|オンライン|電話|web|事前)予約|完全予約制/i.test(q)&&!criteria.includes('firstOnline')&&!criteria.includes('noBooking'))hold('予約方法・事前受付');
 if(topics.length>1)hold('複数目的の組み合わせ・同時利用');
 if(ambiguousCity)hold('同名自治体の都道府県指定');
 if(geoConflict)hold('指定地域の不一致');
 if(unresolved.length)add(unknownKey);
 let brands=[];
 const brandAliases={'ヤマト':'ヤマト運輸','佐川':'佐川急便','アミーゴ':'ペットワールドアミーゴ'};
 for(const [a,b] of Object.entries(brandAliases)){if(rest.includes(normalize(a))){brands.push(b);rest=rest.replace(normalize(a),' ');break;}}
 for(const b of cfg.brands||[]){if(!brands.length&&rest.includes(normalize(b))){brands.push(b);rest=rest.replace(normalize(b),' ');break;}}
 let tokens=[];if(!topic)tokens=rest.split(' ').map(x=>x.trim()).filter(Boolean);
 return {region,city,landmark,ambiguousCity,geoConflict,topic,topics,criteria,unresolved,numeric,subtype,brands,tokens,original:q};
}
function optionMatchesSubtype(o,subtype){
 const v=String(o.label||'');
 if(!subtype)return true;
 if(subtype==='selfWash')return /セルフウォッシュ|セルフ.*洗浄|自分で.*洗/.test(v);
 if(subtype==='staffGroom')return /トリミング|ペットシャンプー/.test(v)&&!/セルフ/.test(v);
 if(subtype==='tireWork')return /交換|脱着|組み換え|取付|取り付け/.test(v)&&!/保管/.test(v);
 if(subtype==='tireStore')return /保管/.test(v);
 return true;
}
function withNumeric(o,p){
 const conditions={...o.conditions},conditionEvidence={...o.conditionEvidence};
 for(const [key,value] of Object.entries(p.numeric)){
  const c=key+':'+value,lim=o.limits?.[key];
  if(!lim){conditions[c]='unknown';continue;}
  conditions[c]=value<=lim.max?'yes':'no';
  if(conditions[c]==='yes')conditionEvidence[c]={value:lim.value,url:lim.url};
 }
 return {...o,conditions,conditionEvidence};
}
function search(query,cfg){
 const p=parse(query,cfg);
 if(p.geoConflict)return {parsed:p,hits:[],excluded:0};
 const list=cfg.records.filter(r=>{
  if(p.region&&r.prefecture!==p.region)return false;
  if(p.city&&r.city!==p.city&&r.municipality!==p.city)return false;
  if(p.landmark&&!normalize(r.name+' '+r.address).includes(normalize(p.landmark)))return false;
  if(p.brands.length&&!p.brands.some(b=>normalize(r.brand).includes(normalize(b))))return false;
  if(p.topics.some(k=>!r.topics[k]))return false;
  const hay=normalize([r.name,r.brand,r.address,...r.services,...r.menu].join(' '));
  if(p.tokens.some(t=>!hay.includes(t)))return false;
  return true;
 });
 let excluded=0;const hits=[];
 for(const r of list){
  let t=p.topic?r.topics[p.topic]:null,rank=2,extra=[];
  if(p.topics.length>1){
   // Same-location intersection: multiple separate service records, not
   // automatic evidence of joint fulfillment or one combined transaction.
   const choices=p.topics.map(k=>({k,t:r.topics[k],options:(r.topics[k].options||[]).filter(o=>optionMatchesSubtype(o,p.subtype[k]))}));
   if(choices.some(x=>x.t.direct&&x.t.options?.length&&!x.options.length)){excluded++;continue}
   if(choices.every(x=>x.options.length)){
    rank=1;const first=choices[0].options[0];t={...choices[0].t,...first};
    extra=choices.slice(1).map(x=>x.options[0]);
   }
  }else if(t&&t.direct){
    const raw=t.options||[],opts=raw.filter(o=>optionMatchesSubtype(o,p.subtype[p.topic])).map(o=>withNumeric(o,p));
    if(raw.length&&!opts.length){excluded++;continue;}
    const possible=opts.filter(o=>!p.criteria.some(c=>o.conditions[c]==='no'));
    const match=possible.find(o=>p.criteria.every(c=>o.conditions[c]==='yes'));
    if(p.criteria.length&&opts.length&&!possible.length){excluded++;continue;}
    if(match&&!p.unresolved.length){rank=0;t={...t,...match};}
    else if(possible.length){rank=1;t={...t,...possible[0]};}
    else rank=2;
  }
  hits.push({r,t,rank,criteria:p.criteria,extra});
 }
 hits.sort((a,b)=>a.rank-b.rank||a.r.brand.localeCompare(b.r.brand,'ja')||a.r.name.localeCompare(b.r.name,'ja'));
 return {parsed:p,hits,excluded};
}
if(typeof module!=='undefined'&&module.exports){module.exports={parse,search};return}
const doc=root.document;const form=doc.getElementById('exp100-search-form');if(!form)return;
const input=doc.getElementById('exp100-q'),list=doc.getElementById('exp100-results'),status=doc.getElementById('exp100-search-status'),prev=doc.getElementById('exp100-prev'),next=doc.getElementById('exp100-next');
const regionSelect=doc.getElementById('exp100-region'),purposeSelect=doc.getElementById('exp100-purpose');
let promise,current=null,offset=0,seq=0;
function render(){
 list.replaceChildren();if(!current)return;
 for(const h of current.hits.slice(offset,offset+20)){
  const r=h.r,t=h.t,li=doc.createElement('li'),a=doc.createElement('a'),p=doc.createElement('p'),b=doc.createElement('strong');
  a.href=t&&t.path?t.path:r.path;a.textContent=r.brand+' '+r.name;
  b.textContent=h.rank===0?(h.criteria.length?'指定条件の根拠あり（利用前確認）':'サービスの個店根拠あり（利用条件は別）'):h.rank===1?'対象サービスの根拠あり・指定条件は要確認':'店舗案内からの調査候補';
  if(!t)b.textContent='店舗・サービス名称の一致';
  p.textContent=r.address+'｜'+r.reason;
  li.append(a,doc.createElement('br'),b,p);
  if(t&&t.hint){const evid=h.criteria.map(c=>t.conditionEvidence?.[c]).filter(Boolean);
   const visible=evid.length?evid:[{value:t.hint,url:t.source}];
   for(const item of visible){const detail=doc.createElement('p');detail.textContent=item.value;
   if(item.url){const src=doc.createElement('a');src.href=item.url;src.rel='nofollow';src.textContent=' 根拠';detail.append(src)}
   li.append(detail);}
  }
  for(const option of h.extra||[]){const a=doc.createElement('a');a.href=option.path;a.textContent='別の指定サービス：'+option.label;li.append(a,doc.createElement('br'));}
  list.append(li);
 }
 const n=current.hits.length;let header=n?n+'件の調査候補（'+(offset+1)+'〜'+Math.min(offset+20,n)+'件）':'掲載範囲内で一致する調査候補なし。利用不可を意味しません。';
 if(current.excluded)header+='｜明示された条件不一致 '+current.excluded+'件を除外';
 if(current.parsed.criteria.length)header+='｜指定条件は根拠のある範囲のみ表示。予約成立や当日可否は保証しません。';
 if(current.parsed.unresolved.length)header+='｜個別確認が必要：'+current.parsed.unresolved.join('、');
 if(current.parsed.ambiguousCity)header+='｜同名自治体：'+current.parsed.ambiguousCity.join('・')+'。都道府県を指定できます。';
 status.textContent=header;prev.disabled=offset===0;next.disabled=offset+20>=n;
}
form.addEventListener('submit',async e=>{
 e.preventDefault();let q=normalize(input.value);const region=regionSelect?.value,purpose=purposeSelect?.value;
 const request=++seq;status.textContent='検索中…';
 try{
  if(!promise)promise=root.fetch('data/expansion100-search.json').then(r=>{if(!r.ok)throw Error('fetch');return r.json()}).catch(err=>{promise=null;throw err});
  const cfg=await promise;if(seq!==request)return;
  if(region)q=region+' '+q;
  if(purpose)q=cfg.topics[purpose].aliases[0]+' '+q;
  if(!q){status.textContent='店舗名、地域または目的を指定してください。';return;}
  current=search(q,cfg);offset=0;render();
 }catch(err){status.textContent='一覧の取得に失敗しました。下の目的・ブランド一覧から選択できます。';}
});
prev.addEventListener('click',()=>{offset=Math.max(0,offset-20);render()});
next.addEventListener('click',()=>{if(current&&offset+20<current.hits.length){offset+=20;render()}});
})(typeof window!=='undefined'?window:globalThis);

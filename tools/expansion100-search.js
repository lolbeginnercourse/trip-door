(function(root){
'use strict';
const normalize=x=>String(x||'').normalize('NFKC').toLowerCase().replace(/[\s　]+/g,' ').trim();
function parse(query,cfg){
 let q=normalize(query),rest=q,region=null,city=null,landmark=null;
 // Full prefecture first, then city, then short alias. Remove the matched
 // prefix before considering another (東京都 must not become 京都).
 const cities=Object.entries(cfg.cities||{}).sort((a,b)=>b[0].length-a[0].length);
 const prefs=cfg.prefectures.slice().sort((a,b)=>b.length-a.length);
 for(const p of prefs){if(rest.includes(p)){region=p;rest=rest.replace(p,' ');break;}}
 for(const [c,p] of cities){if(rest.includes(c)){if(!region||region===p){city=c;region=p;rest=rest.replace(c,' ');break;}}}
 if(!region&&!city){
  for(const [c,p] of cities){const a=c.replace(/市$/,'');if(c.endsWith('市')&&a.length>=2&&!prefs.some(p=>p.replace(/[都府県]$/,'')===a)&&rest.includes(a)){city=c;region=p;rest=rest.replace(a,' ');break;}}
 }
 // Specific stations are not prefecture tokens.
 const lm=rest.match(/(東京駅|京都駅|大阪駅|名古屋駅|羽田空港|成田空港|羽田|成田|博多駅|新宿駅)/);
 if(lm){landmark=lm[1];rest=rest.replace(lm[1],' ');}
 if(!region){
  for(const p of prefs){const a=p.replace(/[都府県]$/,'');if(a.length>=2&&rest.includes(a)){region=p;rest=rest.replace(a,' ');break;}}
 }
 const pairs=[];for(const [key,t] of Object.entries(cfg.topics))for(const label of t.aliases)pairs.push([normalize(label),key]);
 pairs.sort((a,b)=>b[0].length-a[0].length);
 let topic=null;
 for(const [alias,key]of pairs){if(rest.includes(alias)){topic=key;rest=rest.replace(alias,' ');break;}}
 // Recognize concrete pet-hotel questions even when the user uses numerals,
 // a long natural-language phrase, or an unstated "ペットホテル" alias.
 if(!topic&&(/(?:犬|猫|ペット).{0,25}(?:預け|宿泊|泊)|(?:ペット|ドッグ)ホテル/.test(q)))topic='pet-hotel';
 const criteria=[];
 if(/持ち?込|持参/.test(q))criteria.push('bring');
 if(/無料|タダ/.test(q))criteria.push('free');
 if(/当日|即日|今日/.test(q))criteria.push('sameDay');
 if(/猫/.test(q)&&topic==='pet-hotel'&&!/一泊|1泊|宿泊|泊め/.test(q))criteria.push('cat');
 if(/一泊|1泊|宿泊|泊め/.test(q)&&topic==='pet-hotel'&&!/猫/.test(q))criteria.push('overnight');
 if(topic==='pet-hotel'){
  if(/猫/.test(q)&&/一泊|1泊|宿泊|泊め/.test(q))criteria.push('catNight');
  if(/大型犬/.test(q))criteria.push('largeDog');
  if(/(?<!\d)10歳/.test(q))criteria.push('age10');
  else if(/\d+歳/.test(q))criteria.push('ageNotParsed');
  if(/(?:初めて|初回|新規).*(?:ネット|オンライン|web).*(?:予約)|(?:ネット|オンライン|web).*初回.*予約/i.test(q))criteria.push('firstOnline');
  if(/(?:試し預かり|事前練習|お試し).*(?:なし|無し|せず|不要)/.test(q))criteria.push('noTrial');
  if(/(?<!\d)8泊/.test(q))criteria.push('eightNights');
  else if(/\d+泊/.test(q)&&!/(?<!\d)1泊(?!\d)/.test(q))criteria.push('nightsNotParsed');
  if(/投薬|服薬|薬を|薬が/.test(q))criteria.push('medication');
  if(/24時間.*(?:常駐|スタッフ|職員)|(?:常駐|スタッフ|職員).*24時間/.test(q))criteria.push('staff24h');
  if(/日帰り|数時間|一時預かり/.test(q))criteria.push('hotelDay');
  if(/\d+(?:\.\d+)?(?:kg|キロ|cm)/i.test(q))criteria.push('sizeNotParsed');
 }

 if(/から.*(?:ホテル|宿泊先|配送)/.test(q)&&topic==='luggage-delivery')criteria.push('dispatch');
 if(/パンク/.test(q)&&topic==='bike')criteria.push('puncture');
 if(/かかと/.test(q)&&topic==='shoe')criteria.push('heel');
 if(/ポスター/.test(q)&&topic==='print')criteria.push('poster');
 if(/木材/.test(q)&&topic==='wood')criteria.push('woodMaterial');
 if(topic==='luggage'&&/冷蔵/.test(q))criteria.push('refrigerated');
 if(topic==='luggage'&&/冷凍/.test(q))criteria.push('frozen');
 if(['luggage','pet-hotel','used','reuse-dropoff','pet-clinic','coworking'].includes(topic)&&/予約(?:なし|不要|せず)|予約しない/.test(q))criteria.push('noBooking');
 if(['sewing','fabrication','accessory-workshop','wrapping','chopstick'].includes(topic)&&/初心者/.test(q))criteria.push('beginner');
 if(topic==='tire'&&/輸入車/.test(q))criteria.push('importCar');
 if(['truck','tool-rental','pet-groom'].includes(topic)&&/非会員|会員でなく|会員登録なし/.test(q))criteria.push('nonmember');

 let brands=[];
 const brandAliases={'ヤマト':'ヤマト運輸','佐川':'佐川急便','アミーゴ':'ペットワールドアミーゴ'};
 for(const [a,b] of Object.entries(brandAliases)){if(rest.includes(normalize(a))){brands.push(b);rest=rest.replace(normalize(a),' ');break;}}
 for(const b of cfg.brands||[]){if(!brands.length&&rest.includes(normalize(b))){brands.push(b);rest=rest.replace(normalize(b),' ');break;}}
 let tokens=[];
 if(!topic)tokens=rest.split(' ').map(x=>x.trim()).filter(Boolean);
 // Natural-language requests with a known purpose remain candidates; any
 // unparsed condition cannot be treated as satisfied.
 return {region,city,landmark,topic,criteria,brands,tokens,original:q};
}
function search(query,cfg){
 const p=parse(query,cfg);
 let list=cfg.records.filter(r=>{
  if(p.region&&r.prefecture!==p.region)return false;
  if(p.city&&r.city!==p.city&&r.municipality!==p.city)return false;
  if(p.landmark&&!normalize(r.name+' '+r.address).includes(normalize(p.landmark)))return false;
  if(p.brands.length&&!p.brands.some(b=>normalize(r.brand).includes(normalize(b))))return false;
  if(p.topic&&!r.topics[p.topic])return false;
  const hay=normalize([r.name,r.brand,r.address,...r.services,...r.menu].join(' '));
  if(p.tokens.some(t=>!hay.includes(t)))return false;
  return true;
 });
 let excluded=0;const hits=[];
 for(const r of list){
  let t=p.topic?r.topics[p.topic]:null,rank=2;
  if(t&&t.direct){
    // Conditions must all match the SAME existing service label.
    const opts=t.options||[];
    const possible=opts.filter(o=>!p.criteria.some(c=>o.conditions[c]==='no'));
    const match=possible.find(o=>p.criteria.every(c=>o.conditions[c]==='yes'));
    if(p.criteria.length&&opts.length&&!possible.length){excluded++;continue;}
    if(match){rank=0;t={...t,...match};}
    else if(possible.length){rank=1;t={...t,...possible[0]};}
    else rank=2;
  }
  hits.push({r,t,rank,criteria:p.criteria});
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
  b.textContent=h.rank===0?'対象サービス・条件の根拠あり（利用前確認）':h.rank===1?'対象サービスの根拠あり・指定条件は要確認':'店舗案内からの調査候補';
  if(!t)b.textContent='店舗・サービス名称の一致';
  p.textContent=r.address+'｜'+r.reason;
  li.append(a,doc.createElement('br'),b,p);
  if(t&&t.hint){const evid=h.criteria.map(c=>t.conditionEvidence?.[c]).filter(Boolean);
   const visible=evid.length?evid:[{value:t.hint,url:t.source}];
   for(const item of visible){const detail=doc.createElement('p');detail.textContent=item.value;
   if(item.url){const src=doc.createElement('a');src.href=item.url;src.rel='nofollow';src.textContent=' 根拠';detail.append(src)}
   li.append(detail);}
  }
  list.append(li);
 }
 const n=current.hits.length;let header=n?n+'件の調査候補（'+(offset+1)+'〜'+Math.min(offset+20,n)+'件）':'掲載範囲内で一致する調査候補なし。利用不可を意味しません。';
 if(current.excluded)header+='｜明示された条件不一致 '+current.excluded+'件を除外';
 if(current.parsed.criteria.length)header+='｜指定条件は根拠のある範囲のみ表示。予約成立や当日可否は保証しません。';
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

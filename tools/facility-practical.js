(function(root){
'use strict';
const qualifies=s=>s==='documented_fit'||s==='conditional_candidate';
const serviceNames={pet_grooming:'トリミング',pet_hotel:'ペットホテル',pet_temporary_care:'一時預かり',pet_self_wash:'セルフ洗浄'};
function plan(model,ids,pref=''){
 if(ids.length<3||ids.length>4||new Set(ids).size!==ids.length||ids.some(q=>!model.purpose_ids.includes(q)))throw Error('異なる登録済みの3〜4目的を選んでください。');
 if(pref&&!Object.values(model.stores).some(s=>s.prefecture_code===pref))throw Error('調査対象外地域です。');
 const entries=Object.entries(model.stores).filter(([id,s])=>!pref||s.prefecture_code===pref);
 const matches=entries.filter(([id])=>ids.every(q=>qualifies(model.questions[q].statuses[id]))).map(([id])=>id);
 return {sampleCount:entries.length,matches};
}
function woodPrice(model,id,count){
 if(!Number.isInteger(count)||count<1||count>100)throw Error('参考計算は1〜100回の整数で入力してください。');
 const rate=model.wood_rate_examples.find(v=>v.method_id===id);
 if(!rate)throw Error('掲載単価例を選択してください。');
 return {yen:rate.yen_per_cut*count,rate,count};
}
function feeFilter(model,service='',pref=''){
 if(service&&!Object.hasOwn(serviceNames,service))throw Error('登録サービスを選択してください。');
 if(pref&&!Object.values(model.stores).some(s=>s.prefecture_code===pref))throw Error('調査対象外地域です。');
 return model.price_examples.filter(x=>(!service||x.service_id===service)&&(!pref||model.stores[x.store_id].prefecture_code===pref));
}
if(typeof module!=='undefined'&&module.exports)module.exports={plan,woodPrice,feeFilter};
if(root&&root.document){
 const doc=root.document;
 const elem=id=>doc.getElementById(id);
 const add=(parent,tag,text)=>{const e=doc.createElement(tag);if(text!==undefined)e.textContent=text;parent.appendChild(e);return e;};
 function anchor(parent,text,href){const a=add(parent,'a',text);a.href=href;return a;}
 const storePath=id=>'store-'+id.replace(':','-')+'.html';
 const claim=(id,q)=>storePath(id)+'#claim-'+q.replace(/_/g,'-');
 let decisionPromise,practicalPromise;
 const getDecision=()=>decisionPromise||(decisionPromise=fetch('data/decision-insights.json').then(r=>{if(!r.ok)throw Error('データ取得失敗');return r.json();}).catch(e=>{decisionPromise=null;throw e;}));
 const getPractical=()=>practicalPromise||(practicalPromise=fetch('data/practical-insights.json').then(r=>{if(!r.ok)throw Error('データ取得失敗');return r.json();}).catch(e=>{practicalPromise=null;throw e;}));
 function submit(formId,targetId,fn){
  const form=elem(formId),target=elem(targetId);if(!form||!target)return;
  let seq=0;
  form.addEventListener('submit',async e=>{e.preventDefault();const request=++seq;target.textContent='読み込み中です。';
   try{const render=await fn();if(request!==seq)return;target.replaceChildren();render(target);}
   catch(err){if(request===seq)target.textContent=err.message;}});
 }
 submit('plan-form','plan-result',async()=>{
  const ids=[1,2,3,4].map(n=>elem('plan-input-'+n).value).filter(Boolean),pref=elem('plan-pref').value;
  const model=await getDecision(),r=plan(model,ids,pref);
  return target=>{
   add(target,'p','選定'+r.sampleCount+'店舗中、各目的の個別条件に根拠がある共通候補 '+r.matches.length+'店。同時・同日利用、予約成立は未確認です。評価基準日 '+model.evaluation_date+'。');
   const ul=add(target,'ul');
   for(const id of r.matches){const li=add(ul,'li');anchor(li,model.stores[id].official_name,storePath(id));for(const q of ids){li.appendChild(doc.createTextNode(' ／ '));anchor(li,model.questions[q].title+'：個別根拠',claim(id,q));}}
  };
 });
 submit('wood-price-form','wood-price-result',async()=>{
  const id=elem('wood-rate').value,count=Number(elem('wood-count').value);
  const model=await getPractical(),r=woodPrice(model,id,count);
  return target=>{add(target,'p',r.rate.yen_per_cut+'円 × '+r.count+'回 = '+r.yen.toLocaleString('ja-JP')+'円（加工料の算術参考額）。'+r.rate.scope+'。実際の受付、適合寸法、最終料金は店舗確認。');for(const sid of r.rate.source_ids){anchor(target,'参照根拠 '+(model.sources[sid].checked_jst||''),model.sources[sid].url);target.appendChild(doc.createTextNode(' ／ '));}};
 });
 submit('fee-form','fee-result',async()=>{
  const service=elem('fee-service').value,pref=elem('fee-pref').value;
  const model=await getPractical(),r=feeFilter(model,service,pref);
  return target=>{
   add(target,'p','条件に合う公開料金例 '+r.length+'件。金額単位・税・適用条件を区別し、最安・実際の支払総額として比較しません。');
   const ul=add(target,'ul');for(const x of r){const li=add(ul,'li');anchor(li,model.stores[x.store_id].official_name,storePath(x.store_id));li.appendChild(doc.createTextNode('：'+serviceNames[x.service_id]+'・'+x.label+'・'+x.unit+' '+x.yen.toLocaleString('ja-JP')+'円'+(x.lower_bound?'〜':'')+'（'+x.tax+'）。'+x.condition+'。'));const src=model.sources[x.source_id];anchor(li,'参照根拠 '+(src.checked_jst||''),x.page&&!src.url.includes('#')?src.url+'#page='+x.page:src.url);}
  };
 });
}
})(typeof window!=='undefined'?window:null);

/* Compare only the derived primary-purpose decision matrix. No source lookup,
   no inference of same-day/simultaneous service, no individual-question promotion. */
(function(root){
'use strict';
const groups=['candidate','excluded','lead','unknown'];
const labels={candidate:'条件根拠付き候補',excluded:'指定条件と明示規定が不一致',lead:'掲載のみ・一部掲載・ブランド共通制度',unknown:'判定根拠不足'};
const exact={documented_fit:'店舗固有条件の候補',conditional_candidate:'条件付き候補',condition_excluded:'指定条件と明示規定が不一致',listing_only:'掲載のみ・条件未確認',partial_listing:'一部機能のみ掲載確認',brand_policy_only:'ブランド共通制度・個店未確認',unknown:'判定根拠不足'};
function coarse(s){
  if(s==='documented_fit'||s==='conditional_candidate')return 'candidate';
  if(s==='condition_excluded')return 'excluded';
  if(['listing_only','partial_listing','brand_policy_only'].includes(s))return 'lead';
  if(s==='unknown')return 'unknown';
  throw Error('Unrecognized primary purpose status');
}
function compare(model,a,b,pref=''){
  if(a===b)throw Error('異なる2つの目的を選んでください。');
  if(!model.purpose_ids.includes(a)||!model.purpose_ids.includes(b))throw Error('登録済みの利用目的を選択してください。');
  if(pref&&!Object.values(model.stores).some(s=>s.prefecture_code===pref))throw Error('調査対象外地域です。');
  const transitions=Object.fromEntries(groups.flatMap(x=>groups.map(y=>[x+':'+y,[]])));
  for(const [id,store] of Object.entries(model.stores)){
    if(pref && store.prefecture_code!==pref)continue;
    const sa=model.questions[a].statuses[id],sb=model.questions[b].statuses[id];
    transitions[coarse(sa)+':'+coarse(sb)].push({id,sa,sb});
  }
  const n=Object.fromEntries(Object.entries(transitions).map(([k,v])=>[k,v.length]));
  const total=Object.values(n).reduce((x,y)=>x+y,0),both=n['candidate:candidate'];
  const aOnly=groups.filter(x=>x!=='candidate').reduce((x,y)=>x+n['candidate:'+y],0);
  const bOnly=groups.filter(x=>x!=='candidate').reduce((x,y)=>x+n[y+':candidate'],0);
  return {total,both,aOnly,bOnly,neither:total-both-aOnly-bOnly,n,transitions};
}
function render(doc,target,model,a,b,pref){
  target.replaceChildren();
  const node=(tag,text,parent=target)=>{const el=doc.createElement(tag);if(text!==undefined)el.textContent=text;parent.appendChild(el);return el;};
  try{
    const v=compare(model,a,b,pref);
    node('h3',model.questions[a].title+' と '+model.questions[b].title);
    const refs=node('p');for(const q of [a,b]){const l=node('a',model.questions[q].title+'：個別根拠',refs);l.href='purpose-'+q.replace(/_/g,'-')+'.html';refs.appendChild(doc.createTextNode(' ／ '));}
    node('p','選定 '+v.total+'店舗：両方の個別条件候補 '+v.both+'店、Aのみ '+v.aOnly+'店、Bのみ '+v.bOnly+'店、両方とも条件根拠付き候補ではない '+v.neither+'店。候補外は利用不可を意味せず、同時受付や予約成立は未確認です。評価基準日 '+model.evaluation_date+'。');
    const wrap=node('div');wrap.className='decision-scroll';
    const table=node('table',undefined,wrap),caption=node('caption','A（行）×B（列）の判定数',table);
    const head=node('thead',undefined,table),thRow=node('tr',undefined,head);
    for(const v of ['A＼B',...groups.map(x=>labels[x])]){const th=node('th',v,thRow);th.scope='col';}
    const tbody=node('tbody',undefined,table);
    for(const x of groups){const tr=node('tr',undefined,tbody);const th=node('th',labels[x],tr);th.scope='row';for(const y of groups)node('td',v.n[x+':'+y]+'店',tr);}
    for(const x of groups)for(const y of groups){
      const items=v.transitions[x+':'+y];if(!items.length)continue;
      const det=node('details');node('summary','A：'+labels[x]+'／B：'+labels[y]+'（'+items.length+'店）',det);
      const ul=node('ul',undefined,det);
      for(const r of items){const li=node('li',undefined,ul),link=node('a',model.stores[r.id].official_name,li);link.href='store-'+r.id.replace(':','-')+'.html';li.appendChild(doc.createTextNode('：A '+exact[r.sa]+'／B '+exact[r.sb]));}
    }
  }catch(err){node('p',err.message);}
}
if(typeof module!=='undefined'&&module.exports)module.exports={compare,coarse};
if(root&&root.document){
 const doc=root.document,form=doc.getElementById('decision-form'),result=doc.getElementById('decision-result');
 if(form&&result){
  let loaded;
  async function run(e){if(e)e.preventDefault();result.textContent='比較データを読み込み中です。';
   try{if(!loaded){loaded=fetch('data/decision-insights.json').then(r=>{if(!r.ok)throw Error('比較データ取得失敗');return r.json();});}
    render(doc,result,await loaded,doc.getElementById('decision-a').value,doc.getElementById('decision-b').value,doc.getElementById('decision-pref').value);
   }catch(e){loaded=null;result.textContent='比較データを取得できません。下の固定比較をご覧ください。';}}
  form.addEventListener('submit',run);
 }
}
})(typeof window!=='undefined'?window:null);

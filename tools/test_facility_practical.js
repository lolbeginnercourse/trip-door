'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const m=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),d=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const {plan,woodPrice,feeFilter}=require('./facility-practical.js');
let cases=0;const p=d.purpose_ids,yes=s=>s==='documented_fit'||s==='conditional_candidate';
for(let i=0;i<p.length;i++)for(let j=i+1;j<p.length;j++)for(let k=j+1;k<p.length;k++){
 const ids=[p[i],p[j],p[k]],r=plan(d,ids);
 const exact=Object.keys(d.stores).filter(s=>ids.every(q=>yes(d.questions[q].statuses[s])));
 assert.deepEqual(r.matches,exact);assert.equal(r.sampleCount,157);cases++;
}
for(const x of m.plans){
 const r=plan(d,x.purpose_ids);assert.deepEqual([...r.matches].sort(),x.candidate_store_ids);
 for(const code of new Set(Object.values(d.stores).map(s=>s.prefecture_code))){
  const v=plan(d,x.purpose_ids,code);assert.deepEqual(v.matches,r.matches.filter(id=>d.stores[id].prefecture_code===code));
 }
}
for(const r of m.wood_rate_examples){for(let n=1;n<=100;n++)assert.equal(woodPrice(m,r.method_id,n).yen,n*r.yen_per_cut);}
for(const svc of ['',...new Set(m.price_examples.map(x=>x.service_id))])for(const pref of ['',...new Set(Object.values(m.stores).map(x=>x.prefecture_code))]){
 assert.deepEqual(feeFilter(m,svc,pref),m.price_examples.filter(x=>(!svc||x.service_id===svc)&&(!pref||m.stores[x.store_id].prefecture_code===pref)));
}
assert.throws(()=>plan(d,[p[0],p[1],p[1]]));assert.throws(()=>plan(d,[p[0],p[1],d.individual_question_ids[0]]));assert.throws(()=>woodPrice(m,m.wood_rate_examples[0].method_id,2.5));assert.throws(()=>woodPrice(m,m.wood_rate_examples[0].method_id,101));assert.throws(()=>woodPrice(m,'tire-carry15',4));
console.log('PASS',cases,'three-purpose comparisons, six predefined 3–4 purpose plans, regional checks, 300 per-cut calculations and fee filter checks');

'use strict';
const assert=require('node:assert/strict');
const {compare}=require('./facility-decision.js');
const m=JSON.parse(require('node:fs').readFileSync(process.argv[2],'utf8'));
const p=m.purpose_ids,regions=[...new Set(Object.values(m.stores).map(s=>s.prefecture_code))];
let n=0;
for(let i=0;i<p.length;i++)for(let j=i+1;j<p.length;j++){
 for(const pref of ['',...regions]){
  const x=compare(m,p[i],p[j],pref),selected=Object.entries(m.stores).filter(([id,s])=>!pref||s.prefecture_code===pref);
  const eligible=s=>s==='documented_fit'||s==='conditional_candidate';
  const both=selected.filter(([id])=>eligible(m.questions[p[i]].statuses[id])&&eligible(m.questions[p[j]].statuses[id]));
  assert.equal(x.total,selected.length);assert.equal(x.both,both.length);
  assert.equal(x.both+x.aOnly+x.bOnly+x.neither,x.total);
  assert.equal(Object.values(x.transitions).flat().length,x.total);
  n++;
 }
}
for(const c of m.comparisons){const x=compare(m,c.a,c.b);assert.deepEqual(x.n,c.transition_counts);}
assert.throws(()=>compare(m,p[0],p[0]));
assert.throws(()=>compare(m,p[0],m.individual_question_ids[0]));
assert.throws(()=>compare(m,p[0],p[1],'99'));
console.log('PASS',n,'two-purpose / region combinations and',m.comparisons.length,'precomputed comparisons');

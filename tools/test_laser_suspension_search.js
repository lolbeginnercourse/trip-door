const assert=require('assert'),fs=require('fs'),s=require('./facility-search.js');
const rows=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const store=rows.find(x=>x.storeId==='kohnan:331');
assert(store.operationalPeriods?.length===1);
for(const [q,id] of [['レーザーでスタッフ加工したい','laser-staff'],['レーザー加工機 自分で加工したい','laser-own-self']]){
 const before=s.analyze(rows,q,'2026-12-31'),after=s.analyze(rows,q,'2027-01-01'),later=s.analyze(rows,q,'2027-02-01');
 assert.equal(before.purposeId,id,q);assert(before.positiveCount>0,q);
 for(const a of [after,later]){
  assert.equal(a.positiveCount,0,q);
  assert(a.hits.some(x=>x.storeId==='kohnan:331'&&x.status==='condition_excluded'),q);
 }
}
const generic=s.analyze(rows,'レーザー加工','2027-01-01');
assert(!generic.hits.some(x=>x.storeId==='kohnan:331'&&x.status!=='condition_excluded'),JSON.stringify(generic).slice(0,200));
const jan=s.analyze(rows,'2027年1月にレーザー加工を使いたい','2026-12-28');
assert.equal(jan.positiveCount,0);
console.log('PASS: staff/self, generic listing, explicit January and no implicit reopen');

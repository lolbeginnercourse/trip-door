// Independent executable regression tests against the generated current index.
// These assertions cover the reported failures and general failure modes.
const assert=require('assert'),s=require('./facility-search.js'),rows=require(process.argv[2]);
const query=q=>s.analyze(rows,q),stores=r=>r.hits.filter(x=>x.type==='店舗');
const assertNoPositive=(q,id)=>{const a=query(q);if(id)assert.equal(a.purposeId,id,q);assert(!a.hits.some(x=>s.positive.has(x.status)),q);assert.equal(a.positiveCount||0,0,q);for(const k of s.positive)assert(!(a.counts[k]>0),q+' count '+k);return a;};
const denyRegion=(q,fn)=>{const a=query(q);assert(stores(a).length>0,q);assert(stores(a).every(fn),q);return a;};
denyRegion('大阪以外 ペットホテル',x=>x.prefecture!=='大阪府');
denyRegion('大阪府外ペットホテル',x=>x.prefecture!=='大阪府');
denyRegion('大阪市を除く ペットホテル',x=>!x.municipality.startsWith('大阪市'));
denyRegion('大阪府 大阪市以外 ペットホテル',x=>x.prefecture==='大阪府'&&!x.municipality.startsWith('大阪市'));
denyRegion('DCM以外 大阪 ペットホテル',x=>x.chain!=='dcm'&&x.prefecture==='大阪府');
denyRegion('コーナン福知山店以外 ペットホテル',x=>!x.title.includes('福知山店'));
assert.equal(query('大阪と京都以外 ペットホテル').mode,'unsupported');
assert.equal(query('大阪府と京都府のペットホテル').mode,'unsupported');
assert.equal(query('千代田区以外 ペットホテル').mode,'unsupported');
assert.equal(query('関西以外 ペットホテル').mode,'unsupported');
assert(stores(query('大阪府 外環八尾山本店')).every(x=>x.prefecture==='大阪府'));
const specific=query('DCMなんば店 ペットホテル');assert.equal(specific.selectedRegionCount,1);assert(stores(specific).every(x=>x.storeId==='dcm:02_4563'));
for(const q of ['新品15インチタイヤ2本','15インチタイヤ二本','15インチタイヤ3本','15インチタイヤ4本 TPMSあり','15インチタイヤ2〜4本'])assertNoPositive(q,'tire-carry15');
assert.equal(query('ネット購入した新品純正15インチタイヤ4本を持ち込み交換したい').positiveCount,5);
for(const q of ['大阪市 ペットホテル 送迎','大阪市 ペットホテル 送り迎え','大阪 ペットホテル 予約必要','大阪 ペットホテル 予約必須','大阪 ペットホテル 予約不要','大阪 ペットホテル 当日','大阪市 ペットホテル 保険付','大阪市 ペットホテル 送迎 予約不要'])assertNoPositive(q,'pet-overnight');
const tool=assertNoPositive('工具を8泊借りたい');assert.equal(tool.mode,'listing');assert(!tool.purposeId);assert(stores(tool).every(x=>x.listings.some(y=>y.id==='tool_rental')&&x.status==='unverified_query'));
assertNoPositive('電動ドリルを8泊借りたい','drill-2n');assertNoPositive('電動ドリルを3泊4日借りたい','drill-2n');
assert(!query('犬に投薬したい').purposeId);
assertNoPositive('猫を8泊預けたい','hotel_cat');
assertNoPositive('10歳の犬を1泊預けたい','hotel_age_10');
const self=query('木材を持ち込んで自分で切りたい');assert.equal(self.purposeId,'workroom-own');assert.equal(self.positiveCount,0);assert.equal(self.counts.condition_excluded,101);assert.equal(self.counts.listing_only,19);
const staff=query('木材を持ち込んでスタッフに切ってもらいたい');assert.equal(staff.purposeId,'own-wood');assert.equal(staff.counts.condition_excluded,141);
const exacts=rows.filter(x=>x.type==='目的');assert.equal(exacts.length,64);
for(const p of exacts){
 const a=query(p.title);assert.equal(a.purposeId,p.purposeId,p.title);
 assert(!a.hits[0]?.queryExtra?.length,p.title);
 // A novel compound query is never a confirmed candidate or a false exclusion.
 const b=assertNoPositive(p.title+' 保険付 送迎 予約不要');
 assert(!b.hits.some(x=>x.status==='condition_excluded'),p.title+' compound excluded');
}
assert.equal(query('大阪市 ペットホテル').positiveCount,7);
assert.equal(query('東京都内で猫を一泊預けたい').positiveCount,1);
assert.equal(query('大阪市 植物ラッピング').counts.direct_additional,1);
console.log('PASS: 6 reported bugs; exclusion, named-store, quantities, unsupported terms, and all 64 registered intents with compound queries');

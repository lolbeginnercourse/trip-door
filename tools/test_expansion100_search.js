'use strict';
const fs=require('node:fs'), assert=require('node:assert/strict');
const {parse,search}=require('./expansion100-search.js');
const cfg=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const queries=['ヤマト 羽田','コメリ 工具','東京都 木材加工','大阪 靴修理','木材を持ち込んで切ってもらえる店','猫を一泊預けたい','東京駅で荷物を預けたい','東京都内 ペットホテル','大阪市で靴のかかとを直したい','大判ポスター 当日印刷','無料で借りられる軽トラック','自転車のパンクを直したい','羽田からホテルまで荷物を配送','東京 ペットホテル','東京都 工具 レンタル','京都 手荷物一時預かり'];
let nonempty=0;
for(const q of queries){
 const a=search(q,cfg);if(a.hits.length)nonempty++;
 if(a.parsed.region)assert.ok(a.hits.every(h=>h.r.prefecture===a.parsed.region),q);
 if(a.parsed.city)assert.ok(a.hits.every(h=>h.r.city===a.parsed.city||h.r.municipality===a.parsed.city),q);
 for(const h of a.hits.filter(x=>x.rank===0&&x.criteria.length))assert.ok(h.criteria.every(c=>h.t.conditions[c]==='yes'),q);
 console.log(q,a.hits.length,'候補',a.hits.filter(h=>h.rank===0).length,'根拠一致',a.excluded,'明示不一致');
}
assert.equal(nonempty,16);
assert.equal(parse('京都 手荷物一時預かり',cfg).region,'京都府');
assert.equal(parse('東京都内 ペットホテル',cfg).region,'東京都');
assert.equal(parse('東京駅で荷物を預けたい',cfg).landmark,'東京駅');
assert.ok(search('京都 手荷物一時預かり',cfg).hits.every(h=>h.r.prefecture==='京都府'));
assert.ok(search('大阪市で靴のかかとを直したい',cfg).hits.every(h=>h.r.city==='大阪市'));
assert.ok(search('羽田からホテルまで荷物を配送',cfg).hits.every(h=>!/[（(]受取[）)]/.test(h.r.name)));
assert.equal(search('ランダム非存在文字123',cfg).hits.length,0);
for(const pref of cfg.prefectures){
 assert.equal(parse(pref+' ペットホテル',cfg).region,pref);
 const a=search(pref+' ペットホテル',cfg);
 assert.ok(a.hits.every(h=>h.r.prefecture===pref));
}
// Opposite evidence in different service labels must never be synthesized.
let fake={...cfg,records:[{name:'仮',brand:'仮',address:'東京都',prefecture:'東京都',city:'',services:['ペットホテル'],menu:[],topics:{'pet-hotel':{direct:true,options:[{conditions:{cat:'yes',overnight:'no',catNight:'no'}},{conditions:{cat:'no',overnight:'yes',catNight:'no'}}]}}}]};
assert.equal(search('猫を一泊預けたい',fake).hits.length,0);
let splitPlan={...fake,records:[{...fake.records[0],topics:{'pet-hotel':{direct:true,options:[{conditions:{cat:'yes',overnight:'yes',catNight:'unknown'}}]}}}]};
assert.equal(search('猫を一泊預けたい',splitPlan).hits[0].rank,1);
for(const [q,cond] of [['東京 手荷物預かり 冷蔵品','refrigerated'],['北海道 手荷物預かり 冷凍品','frozen'],['手荷物預かり 予約なし','noBooking'],['ソーイング 初心者','beginner'],['タイヤ交換 輸入車','importCar'],['軽トラック 非会員','nonmember']]){
 const result=search(q,cfg);
 assert.ok(result.parsed.criteria.includes(cond),q);
 assert.ok(result.hits.filter(h=>h.rank===0).every(h=>h.t.conditions[cond]==='yes'),q);
 assert.ok(result.hits.every(h=>!h.t?.conditions||h.t.conditions[cond]!=='no'),q);
 console.log(q,result.hits.length,'候補',result.hits.filter(h=>h.rank===0).length,'条件根拠',result.excluded,'除外');
}
const petCases=[['猫を1泊預けたい','catNight'],['大型犬を1泊預けたい','largeDog'],['10歳の小型犬を1泊預けたい','age10'],['ペットホテル 初回ネット予約','firstOnline'],['初めて犬を預ける 試し預かりなし','noTrial'],['犬を8泊預けたい','eightNights'],['投薬が必要な犬を預けたい','medication'],['ペットホテル 24時間スタッフ常駐','staff24h'],['ペットホテル 11歳の犬','ageNotParsed']];
for(const [q,c] of petCases){
 const result=search(q,cfg);
 assert.equal(result.parsed.topic,'pet-hotel',q);
 assert.ok(result.parsed.criteria.includes(c),q);
 assert.ok(result.hits.filter(h=>h.rank===0).every(h=>h.t.conditions[c]==='yes'),q);
 assert.ok(result.hits.every(h=>h.t?.conditions?.[c]!=='no'),q);
 console.log(q,result.hits.length,'候補',result.hits.filter(h=>h.rank===0).length,'条件根拠',result.excluded,'除外');
}
console.log('PASS 31 search scenarios, region 47, incorrect direction, same-service and precise pet conditions');

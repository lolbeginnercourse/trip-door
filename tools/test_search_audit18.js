'use strict';
const assert=require('assert/strict'),fs=require('fs');
const {parse,search,unpackConfig}=require('./expansion100-search.js');
const cfg=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),compact=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
assert.deepEqual(unpackConfig(compact),cfg,'lossless compact index');
const hold=['ペットホテル 犬 1泊 ケージなし','犬を一泊預けたい 夜中に迎え','ペットホテル 猫 1泊 500円','手荷物預かり 3辺120cm 10kg 500円','工具レンタル 2泊3日 100円','工具レンタル 2泊3日 電動ドリル','工具レンタル 2泊3日 チェーンソー','ペットホテル 2匹一緒に宿泊','ペットホテル 犬 1泊 100頭','セルフコピー A0','手荷物預かり 冷蔵品ではない','コワーキング 飲酒しない','コワーキング 無料ではない','木材カット 無料ではない','木材カット 木材以外','手荷物預かり 空港以外','タイヤ交換 バイク','靴修理 かばんだけ','ペットホテル 旅行キャンセル料','東京都 大阪府 ペットホテル','東京都 新宿区 渋谷区 ペットホテル','工具レンタル 0日','手荷物預かり 3辺80cm 重さ0kg','ペットホテル 猫 1泊 不明な特別条件'];
for(const q of hold){const x=search(q,cfg);assert.equal(x.hits.filter(h=>h.rank===0).length,0,q);}
for(const q of ['ペットホテル 犬 1泊 ワクチン未接種','犬を一泊預けたい 予防接種なし']){
 const x=search(q,cfg);assert.equal(x.hits.filter(h=>h.rank===0).length,0,q);
 assert(x.excluded>=40,q+' clear contraindications excluded');assert(x.hits.every(h=>h.t?.conditions?.unvaccinated!=='no'),q);
}
for(const q of ['コワーキング 飲酒しない','手荷物預かり 冷蔵品ではない'])assert.equal(search(q,cfg).excluded,0,q+' no reverse exclusion');
for(const q of ['工具レンタル 0日','工具レンタル -1日','手荷物預かり 3辺80cm 重さ0kg'])assert.equal(search(q,cfg).hits.length,0,q);
const as=search('佐川 手荷物預かり 旭川空港',cfg);assert(as.hits.some(h=>h.r.name.includes('旭川空港')));assert(as.hits.every(h=>h.r.name.includes('旭川空港')));
const sd=search('手荷物預かり 仙台空港',cfg);assert(sd.hits.every(h=>h.r.name.includes('仙台空港')||h.r.address.includes('仙台空港')));
const room=search('コワーキング 8名会議室',cfg);assert(room.hits.filter(h=>h.rank===0).every(h=>h.t.limits.meetingSeats.max>=8&&h.t.conditionEvidence['meetingSeats:8']));
assert(room.hits.some(h=>h.rank===0),'explicit meeting capacity positive evidence');
const catGroom=search('トリミング 猫',cfg);assert(catGroom.hits.filter(h=>h.rank===0).every(h=>h.t.conditions.catGroom==='yes'));
assert(search('革製品のお手入れ 無料',cfg).hits.some(h=>h.rank===0),'explicit basic care price');
for(const q of [...hold,'佐川 手荷物預かり 旭川空港','コワーキング 8名会議室','猫を一泊預けたい','工具を2泊3日借りたい']){
 const a=search(q,cfg),b=search(q,compact);assert.deepEqual({p:a.parsed,h:a.hits.map(x=>[x.r.path,x.rank]),e:a.excluded},{p:b.parsed,h:b.hits.map(x=>[x.r.path,x.rank]),e:b.excluded},q);
}
console.log('PASS 18-audit regression: 24 held inputs, source restrictions, airport identity, invalid numeric, typed meeting capacity and full/compact parity');
const vacc=search('ペットホテル 犬 1泊 ワクチン未接種',cfg);
assert(!vacc.hits.some(h=>h.r.name==='スーパービバホームちはら台店'),'known explicit required vaccination is excluded');
assert(vacc.hits.every(h=>h.rank!==0),'remaining ambiguous records not positive');

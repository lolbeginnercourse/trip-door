'use strict';
// DOM/event integration test of the actual two browser scripts with a local
// deterministic fetch stub. No visual/mobile rendering claim.
const vm=require('vm'),fs=require('fs'),assert=require('assert/strict'),path=require('path');
const root=process.argv[2];const elements={};
class El extends EventTarget{
 constructor(tag='x'){super();this.tagName=tag;this.value='';this.children=[];this._text='';this.disabled=false}
 set textContent(x){this._text=String(x);this.children=[]}
 get textContent(){return this._text+this.children.map(x=>typeof x==='string'?x:x.textContent||'').join('')}
 append(...xs){this.children.push(...xs)}
 replaceChildren(...xs){this.children=xs;this._text=''}
}
const ids=['facility-query','facility-results','facility-count','facility-result-filter','facility-prev','facility-next','facility-page','facility-search-form','exp100-search-form','exp100-q','exp100-results','exp100-search-status','exp100-prev','exp100-next','exp100-region','exp100-purpose'];
for(const i of ids)elements[i]=new El();
const document={getElementById:id=>elements[id]||null,createElement:x=>new El(x),createTextNode:x=>String(x)};
const requested=[];
const fetch=async url=>{requested.push(url);return {ok:true,json:async()=>JSON.parse(fs.readFileSync(path.join(root,url),'utf8'))}};
const cx={document,location:{hash:'#q='+encodeURIComponent('佐川 手荷物預かり 旭川空港'),search:''},fetch,Event,URLSearchParams,console};cx.window=cx;
vm.createContext(cx);
for(const file of ['expansion100-search.js','facility-search.js'])vm.runInContext(fs.readFileSync(path.join(root,file),'utf8'),cx);
async function main(){
 await new Promise(r=>setTimeout(r,100));
 assert(requested.includes('data/expansion100-search-compact.json'));
 assert(!requested.includes('data/expansion100-search.json'));
 assert(requested.includes('data/facility-search-index.json'));
 assert(elements['exp100-results'].textContent.includes('旭川空港'));
 assert(elements['exp100-results'].textContent.includes('条件比較：'),'new primary guide is linked');
 elements['facility-query'].value='ペットホテル 犬 1泊 ワクチン未接種';
 elements['facility-search-form'].dispatchEvent(new Event('submit',{cancelable:true}));
 await new Promise(r=>setTimeout(r,100));
 assert(elements['facility-count'].textContent.includes('追加条件'));
 assert(elements['exp100-q'].value.includes('ワクチン未接種'));
 assert(elements['exp100-search-status'].textContent.includes('明示された条件不一致'));
 assert(!elements['exp100-results'].textContent.includes('指定条件の根拠あり（利用前確認）'));
 console.log('PASS unified search form initial URL and submit, compact fetch, guide link and withheld/rejected conditions');
}
main().catch(e=>{console.error(e);process.exitCode=1});

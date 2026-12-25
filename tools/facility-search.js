const facilitySearch = (() => {
  const normalize=s=>s.normalize('NFKC').toLowerCase().replace(/\s+/g,'');
  const synonyms=[[/ペットを一泊預け|ペットを1泊預け|犬を預け|猫を預け|ペットを預け/g,'ペットホテル'],[/持ち込み|持込み|持込/g,'持込'],[/パンク修理/g,'自転車修理'],[/木を切|木材カット|木材切断/g,'木材カット'],[/すそ上げ|裾上げ/g,'すそ上げ'],[/15インチ(?:の|持込の?)?タイヤ/g,'15インチタイヤ']];
  function norm(s){s=normalize(s);for(const [regex,replacement] of synonyms)s=s.replace(regex,replacement);return s;}
  const known=/(北海道|青森|岩手|宮城|秋田|山形|福島|茨城|栃木|群馬|埼玉|千葉|東京|神奈川|新潟|富山|石川|福井|山梨|長野|岐阜|静岡|愛知|三重|滋賀|京都|大阪|兵庫|奈良|和歌山|鳥取|島根|岡山|広島|山口|徳島|香川|愛媛|高知|福岡|佐賀|長崎|熊本|大分|宮崎|鹿児島|沖縄|ペットホテル|自転車修理|木材カット|すそ上げ|タイヤ|15インチ)/g;
  function terms(q){
    const words=q.trim().split(/[\s　]+/).filter(Boolean).flatMap(w=>{
      const v=norm(w);const extracted=[...v.matchAll(known)].map(m=>m[0]);
      if(!extracted.length)return [v];
      const rest=v.replace(known,' ').split(/[\s]+/).map(s=>s.replace(/^(?:県|府|都)?(?:の|で|にある|でできる)?$/,'')).filter(Boolean);
      return [...extracted,...rest];
    });
    return [...new Set(words)];
  }
  function find(entries,q){
    const ts=terms(q);
    if(!ts.length)return [];
    return entries.filter(r=>ts.every(t=>norm(r.title+' '+r.keywords+' '+r.summary).includes(t)))
      .sort((a,b)=>Number(norm(b.title).includes(norm(q)))-Number(norm(a.title).includes(norm(q))));
  }
  return {find,terms,norm};
})();
if(typeof module!=='undefined')module.exports=facilitySearch;
if(typeof document!=='undefined'){
  const input=document.getElementById('facility-query'),output=document.getElementById('facility-results'),status=document.getElementById('facility-count');
  let entries=[];
  function run(){
    output.replaceChildren();
    if(!input.value.trim()){status.textContent='店舗名や目的、地域を入力してください。';return;}
    const hits=facilitySearch.find(entries,input.value);
    status.textContent=hits.length+'件（最大40件表示）';
    for(const r of hits.slice(0,40)){
      const li=document.createElement('li'),a=document.createElement('a'),p=document.createElement('p');
      a.href=r.path;a.textContent=r.title+'（'+r.type+'）';p.textContent=r.summary;li.append(a,p);output.append(li);
    }
    if(!hits.length)status.textContent+='。表記や条件を変えてください。未掲載は不可ではありません。';
  }
  document.getElementById('facility-search-form').addEventListener('submit',e=>{e.preventDefault();run();});
  input.addEventListener('input',run);
  fetch('data/facility-search-index.json').then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(r=>{entries=r;run();}).catch(()=>status.textContent='検索データ取得失敗。下の静的一覧を利用してください。');
}

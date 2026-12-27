(function () {
  'use strict';
  const form=document.getElementById('exp100-search-form');
  if (!form) return;
  const input=document.getElementById('exp100-q'), list=document.getElementById('exp100-results');
  const status=document.getElementById('exp100-search-status'), prev=document.getElementById('exp100-prev'), next=document.getElementById('exp100-next');
  let promise, matches=[], offset=0;
  const norm=x=>String(x||'').normalize('NFKC').toLowerCase().replace(/[\s　]+/g,' ');
  function render() {
    list.replaceChildren();
    for(const r of matches.slice(offset,offset+20)){
      const li=document.createElement('li'), a=document.createElement('a'), p=document.createElement('p');
      a.href=r.path; a.textContent=r.brand+' '+r.name; p.textContent=r.address+'｜'+r.reason;
      li.append(a,p);list.append(li);
    }
    status.textContent=matches.length?matches.length+'件（'+(offset+1)+'〜'+Math.min(offset+20,matches.length)+'件）':'掲載データに一致する候補がありません。利用不可を意味しません。';
    prev.disabled=offset===0; next.disabled=offset+20>=matches.length;
  }
  form.addEventListener('submit',async e=>{
    e.preventDefault();const q=norm(input.value).trim().split(' ').filter(Boolean);
    if(!q.length)return;
    status.textContent='検索中…';
    try{
      if(!promise)promise=fetch('data/expansion100-search.json').then(r=>{if(!r.ok)throw Error('fetch');return r.json()}).catch(err=>{promise=null;throw err});
      let records=await promise;
      matches=records.filter(r=>q.every(t=>norm([r.name,r.brand,r.address,...r.services].join(' ')).includes(t)));
      offset=0;render();
    }catch(err){status.textContent='一覧の取得に失敗しました。下のブランド一覧から選択できます。';}
  });
  prev.addEventListener('click',()=>{offset=Math.max(0,offset-20);render()});
  next.addEventListener('click',()=>{if(offset+20<matches.length){offset+=20;render()}});
})();

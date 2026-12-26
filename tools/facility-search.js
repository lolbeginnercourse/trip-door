// Search only same-store, same-purpose evidence. Never infer a condition from unrelated keywords.
const facilitySearch=(()=>{
  const norm=s=>String(s??'').normalize('NFKC').toLowerCase().replace(/[\s　]+/g,'');
  const nameNorm=s=>norm(s).replace(/\([^)]*\)/g,'');
  const prefs=['北海道','青森県','岩手県','宮城県','秋田県','山形県','福島県','茨城県','栃木県','群馬県','埼玉県','千葉県','東京都','神奈川県','新潟県','富山県','石川県','福井県','山梨県','長野県','岐阜県','静岡県','愛知県','三重県','滋賀県','京都府','大阪府','兵庫県','奈良県','和歌山県','鳥取県','島根県','岡山県','広島県','山口県','徳島県','香川県','愛媛県','高知県','福岡県','佐賀県','長崎県','熊本県','大分県','宮崎県','鹿児島県','沖縄県'];
  const labels={documented_fit:'個店根拠付き候補',conditional_candidate:'条件付き候補',listing_candidate:'質問に対応する掲載根拠あり・受付未確認',listing_only:'名称掲載のみ・条件未確認',partial_listing:'一部掲載・条件未確認',brand_policy_only:'ブランド共通制度・個店未確認',conditional_restriction:'制限あり・適用要確認',condition_excluded:'指定条件と不一致',unknown:'判定根拠不足',unverified_query:'追加条件未検証',store_match:'店舗情報',purpose_guide:'条件判定ページ',listing_match:'サービス名掲載・条件未確認',tenant_listing:'専門窓口の公式掲載・本体とは別',direct_additional:'個店公式の追加サービス・固定集計外'};
  const positive=new Set(['documented_fit','conditional_candidate','listing_candidate']);
  const leads=new Set(['listing_only','partial_listing','brand_policy_only','conditional_restriction','listing_match','unverified_query','tenant_listing','direct_additional']);
  const order={documented_fit:0,conditional_candidate:1,listing_candidate:2,listing_only:3,listing_match:3,tenant_listing:3,direct_additional:2,partial_listing:4,brand_policy_only:5,conditional_restriction:6,unverified_query:7,condition_excluded:8,unknown:9,purpose_guide:-1,store_match:0};
  const rules=[
    ['hotel_first_no_trial',/試し預かり(?:なし|無し|不要)|お試し(?:なし|不要)/],
    ['hotel_new_online',/(?:初めて|初回).*(?:ネット|web|オンライン).*予約|(?:ネット|web|オンライン).*予約.*(?:初めて|初回)/],
    ['hotel_staff_24h',/24時間.*(?:スタッフ|常駐|有人)|(?:スタッフ|常駐|有人).*24時間/],
    ['hotel_medication',/投薬|薬を(?:飲|あげ)|服薬/],
    ['hotel_8_nights',/8泊|八泊/],
    ['hotel_age_10',/10歳.*(?:犬|小型犬)|(?:犬|小型犬).*10歳/],
    ['hotel_large_dog',/大型犬.*(?:泊|預|ホテル)|(?:泊|預|ホテル).*大型犬/],
    ['hotel_cat',/猫.*(?:泊|預|ホテル|宿泊)|(?:泊|預|ホテル|宿泊).*猫/],
    ['pet-short',/(?:数時間|日帰り|一時|買物中|買い物中).*(?:犬|猫|ペット|預)|(?:犬|猫|ペット).*(?:数時間|日帰り|一時|買物中|買い物中)/],
    ['pet-microbubble',/マイクロバブル/],
    ['pet-groom',/トリミング|犬の(?:カット|美容)|ペット美容/],
    ['pet-wash',/(?:ペット|犬).*(?:セルフ|自分で).*(?:洗|シャンプー)|セルフシャンプー/],
    ['pet-overnight',/ペットホテル|(?:犬|ペット).*(?:一泊|1泊|宿泊|預け)|(?:一泊|1泊|宿泊).*(?:犬|ペット)/],
    ['laser-metal',/レーザー.*金属|金属.*レーザー/],
    ['laser-no-data',/レーザー.*(?:データなし|データを持た|データ無し)|(?:データなし|データを持た|データ無し).*レーザー/],
    ['laser-jan',/レーザー.*(?:2027年1月|1月|来年)|(?:2027年1月|1月|来年).*レーザー/],
    ['laser-own-self',/レーザー.*(?:持込|持ち込|持込み|自分で|セルフ)|(?:持込|持ち込|持込み|自分で|セルフ).*レーザー/],
    ['laser-staff',/レーザー.*(?:スタッフ|店員|購入)|(?:スタッフ|店員|購入).*レーザー/],
    ['wood-steel',/(?:木材|木).*(?:鋼材|鉄材)|(?:鋼材|鉄材).*(?:木材|木)/],
    ['wood-transport',/(?:木材|木).*(?:運び|持ち帰)|(?:運び|持ち帰).*(?:木材|木)/],
    ['workroom-own',/(?:工作室|工房|作業場).*(?:持込|持ち込|持込み|自宅|手持ち|他店)|(?:持込|持ち込|持込み|自宅|手持ち|他店).*(?:工作室|工房|作業場)/],
    ['own-wood',/(?:木材|木|板|角材).*(?:持込|持ち込|持込み|自宅|手持ち|他店|家にある)|(?:持込|持ち込|持込み|自宅|手持ち|他店|家にある).*(?:木材|木|板|角材)/],
    ['staff-custom',/オーダーメイド.*(?:木|加工)|直線以外|曲線加工/],
    ['wood-10',/(?:木材|木|板|角材).*(?:購入|10カット|10回)|(?:購入|10カット|10回).*(?:木材|木|板|角材)/],
    ['wood-10',/木材カット|木材切断|木材を切|木を切|板を切/],
    ['workroom-purchased',/工作室|セルフ工房|diy工房/],
    ['steel-cut',/鋼材.*(?:加工|カット|切断)|(?:加工|カット|切断).*鋼材/],
    ['drill-4n',/ドリル.*(?:4泊5日|4泊)|(?:4泊5日|4泊).*ドリル/],
    ['drill-2n',/ドリル.*(?:借|レンタル)|(?:借|レンタル).*ドリル/],
    ['heavy-truck',/1[.]5t|1[.]5トン|大型トラック/],
    ['large-transport',/軽トラ|トラック貸出/],
    ['bike-today',/(?:自転車|パンク).*(?:今日|当日|即日)|(?:今日|当日|即日).*(?:自転車|パンク)/],
    ['bike-home',/自転車.*(?:運び|持ち帰)/],
    ['bicycle-share',/シェアサイクル|自転車シェア/],
    ['own-hemming',/(?:すそ上げ|裾上げ|丈詰め).*(?:手持ち|持込|持ち込|他店)|(?:手持ち|持込|持ち込|他店).*(?:すそ上げ|裾上げ|丈詰め)/],
    ['bought-hemming',/購入.*(?:すそ上げ|裾上げ)|(?:すそ上げ|裾上げ).*購入/],
    ['duplicate-key',/合鍵|合カギ|スペアキー/],['battery',/腕時計.*電池|時計.*電池交換/],
    ['benben-shoe',/ベンベン.*靴|靴.*ベンベン/],['shoe',/靴.*(?:修理|直し)/],
    ['furniture-delivery',/家具.*(?:組立|組み立|配送)/],['home-help',/訪問.*電球|電球交換|自宅.*収納庫/],
    ['diy-lesson',/diy.*(?:教室|講座)|木工教室/],['photo-id',/証明写真/],['photo-print',/写真.*(?:プリント|印刷)|(?:プリント|印刷).*写真/],
    ['ink-recycling',/インク.*(?:回収|リサイクル)/],['kerosene-delivery',/灯油.*(?:配達|宅配|配送)/],
    ['manufacturer-pickup',/メーカー直送.*(?:受取|受け取)|(?:受取|受け取).*メーカー直送/],['online-pickup',/(?:ネット|オンライン).*(?:受取|受け取)/],
    ['nameplate',/表札/],['plant-wrap',/植物.*(?:包装|ラッピング)|花.*ラッピング/],
    ['oil-recycling',/食用油.*(?:回収|リサイクル)/],['paper-recycling',/古紙.*(?:回収|リサイクル)/],['clothes-recycling',/(?:衣類|古着).*(?:回収|リサイクル)/],
    ['remodel-home',/リフォーム/],['culture-class',/カルチャー教室|カルチャー講座/],['tax-refund',/免税|taxfree/],
    ['repair-brushcutter',/刈払機.*修理|草刈機.*修理/],['farm-rental',/農機.*(?:借|レンタル)|農業機械.*(?:借|レンタル)/],
    ['repot-own',/(?:植え替え|植替).*(?:持込|持ち込|自宅|手持ち)|(?:持込|持ち込|自宅|手持ち).*(?:植え替え|植替)/],['repot-purchased',/植え替え|植替/],
    ['tire-used',/中古.*タイヤ|タイヤ.*中古/],['tire-carry15',/15インチ.*タイヤ|タイヤ.*15インチ/],['tire-general',/タイヤ.*(?:交換|取付|取り付)|(?:交換|取付|取り付).*タイヤ/],
    ['welfare-rental',/福祉用具.*(?:借|レンタル)|介護用品.*レンタル/]
  ];
  // Extra constraints not represented by the selected purpose must not become positive hits.
  const constraintRules=[
    [/予約不要|予約なし|予約無し|予約せず|予約しない/,'予約不要'],
    [/無料|タダ/,'無料'],[/当日|今日|即日/,'当日'],[/明日|来週|来月|今夜|深夜|夜間/,'日時指定'],
    [/持込|持ち込|持込み|持参|手持ち|他店購入/,'持込'],[/中古/,'中古'],[/猫/,'猫'],[/大型犬/,'大型犬'],[/\d+歳/,'年齢'],[/\d+泊/,'泊数'],[/\d+円|円以下|予算/,'予算'],[/\d+時|営業時間/,'時刻'],[/\d+インチ/,'インチ'],
    [/複数|同時|一緒に/,'複合条件']
  ];
  const allowed={
    'own-wood':['持込'],'workroom-own':['持込'],'laser-own-self':['持込'],'own-hemming':['持込'],'shoe':['持込'],'repot-own':['持込'],'tire-carry15':['持込','インチ'],'tire-used':['中古','持込'],'bike-today':['当日'],'bought-hemming':['無料'],'ink-recycling':['無料'],'hotel_cat':['猫','泊数'],'hotel_large_dog':['大型犬','泊数'],'hotel_age_10':['年齢','泊数'],'hotel_8_nights':['泊数'],'hotel_first_no_trial':[],'pet-overnight':['泊数'],'pet-short':[],'wood-steel':['複合条件'],'wood-transport':['複合条件'],'laser-jan':[],'drill-2n':['泊数'],'drill-4n':['泊数']
  };
  function location(stores,q){
    let rest=q,regions=[];
    if(rest.includes('都内')&&!rest.includes('東京都内')){regions.push({type:'prefecture',value:'東京都'});rest=rest.replace('都内','');}
    const keys=new Map();
    function put(k,t,v){if(k&&!keys.has(k))keys.set(k,{type:t,value:v});}
    for(const s of stores){
      const m=norm(s.municipality),city=m.match(/^(.+?市)/)?.[1];
      put(m,'municipality',m);if(city)put(city,'city',city);
      if(m.endsWith('市'))put(m.slice(0,-1),'municipality',m);
      if(city)put(city.slice(0,-1),'city',city);
    }
    for(const p of prefs){const n=norm(p);keys.set(n,{type:'prefecture',value:p});if(p!=='北海道')keys.set(n.slice(0,-1),{type:'prefecture',value:p});}
    for(const [k,v] of [...keys].sort((a,b)=>b[0].length-a[0].length)){
      const i=rest.indexOf(k);if(i<0)continue;
      // Store names are handled before this pass. Unstructured neighborhood strings are not prefectures.
      regions.push(v);rest=rest.slice(0,i)+rest.slice(i+k.length);
    }
    const unresolved=rest.match(/^(?:の|で|に|と)?([一-龯ぁ-んァ-ヶ々]{1,12}?(?:市|区|町|村))/)?.[1];
    return {regions,unresolved,rest:rest.replace(/^(?:内|の|で|にある|にて|周辺|近く|近辺)+/,'')};
  }
  function regionFits(s,regions){return regions.every(r=>r.type==='prefecture'?s.prefecture===r.value:r.type==='city'?norm(s.municipality).startsWith(r.value):norm(s.municipality)===r.value);}
  function chainFilter(q){const chains=[];let rest=q;for(const [name,key] of [['コーナン','kohnan'],['dcm','dcm']]){if(rest.includes(name)){chains.push(key);rest=rest.replace(name,'');}}return {chains,rest};}
  function label(row,status,extra={}){return {...row,...extra,status,statusLabel:labels[status]||status};}
  function analyze(entries,raw){
    const q=norm(raw);if(!q)return {hits:[],mode:'empty',message:'店舗名・地域・目的を入力してください。',counts:{}};
    const stores=entries.filter(r=>r.type==='店舗'),purposes=entries.filter(r=>r.type==='目的');
    const exact=stores.filter(r=>norm(r.title)===q || (q.length>=5&&nameNorm(r.title).replace(/店$/,'')===q));
    if(exact.length)return {hits:exact.map(r=>label(r,'store_match')),mode:'store',counts:{store_match:exact.length},message:'店舗名の一致'};
    const loc=location(stores,q),ch=chainFilter(loc.rest),rest=ch.rest.replace(/^(?:の|で|にある|にて|周辺|近く)+/,'');
    if(loc.unresolved)return {mode:'unsupported',hits:[],counts:{},message:'指定地域（'+loc.unresolved+'）の掲載店舗を照合できません。別地域の店舗は候補にしません。'};
    const regionStores=stores.filter(s=>regionFits(s,loc.regions)&&(!ch.chains.length||ch.chains.includes(s.chain)));
    const exactPurpose=purposes.find(r=>norm(r.title)===rest);
    let id=exactPurpose?.purposeId||rules.find(([,re])=>re.test(rest))?.[0];
    // Detect another unrepresented qualification without claiming it is available.
    const extra=constraintRules.filter(([re,key])=>re.test(rest)&&!(allowed[id]||[]).includes(key)).map(([,key])=>key);
    // A quantity for hotel_cat/large-dog/overnight specifically differs from one night.
    if(id&&['hotel_cat','hotel_large_dog','pet-overnight','hotel_age_10'].includes(id)&&/([2-9]|\d{2,})泊/.test(rest))extra.push('指定泊数');
    if(id==='tire-carry15'&&/(?:16|17|18|19|20)インチ/.test(rest))extra.push('指定インチ');
    if(id==='pet-overnight'&&!/ペットホテル|一泊|1泊|宿泊/.test(rest))extra.push('預ける時間・宿泊の有無');
    if(['hotel_cat','hotel_large_dog','hotel_age_10'].includes(id)&&!/一泊|1泊|一晩/.test(rest))extra.push('指定の宿泊日数');
    if(/最寄り|現在地|近く|徒歩|半径/.test(q))extra.push('現在地・距離');
    if(id){
      const purpose=purposes.find(r=>r.purposeId===id);
      if(purpose){
        const hits=[],counts={};for(const st of regionStores){
          const outcome=st.outcomes?.[id];if(!outcome)continue;let status=outcome.status;
          counts[status]=(counts[status]||0)+1;
          if(status!=='unknown'){
            if(extra.length&&status!=='condition_excluded')status='unverified_query';
            hits.push(label(st,status,{purposeId:id,purposeTitle:purpose.title,purposePath:purpose.path,reason:outcome.reason||'',queryExtra:extra}));
          }
          const tenant=st.tenantOutcomes?.[id];
          if(tenant){
            counts[tenant.status]=(counts[tenant.status]||0)+1;
            hits.push(label({...st,title:tenant.provider,summary:tenant.reason},extra.length?'unverified_query':tenant.status,{purposeId:id,purposeTitle:purpose.title,purposePath:purpose.path,reason:(tenant.status==='tenant_listing'?'店舗本体の判定とは別。':'元の固定条件集計とは別。')+tenant.serviceEvidence.map(e=>e.fact+'（'+e.scope+'）').join('。'),queryExtra:extra}));
          }
        }
        hits.sort((a,b)=>(order[a.status]??99)-(order[b.status]??99)||a.title.localeCompare(b.title,'ja'));
        const n=hits.filter(x=>positive.has(x.status)).length;
        const guide=label(purpose,'purpose_guide',{purposeTitle:purpose.title,queryExtra:extra});
        return {mode:'purpose',purposeId:id,purposeTitle:purpose.title,hits:[guide,...hits],counts,selectedRegionCount:regionStores.length,
          message:extra.length?'追加条件（'+[...new Set(extra)].join('・')+'）は未検証。下記は調査先であり利用候補を確定しません。':n+'店舗が条件付き・根拠付き候補。掲載のみ、条件不一致、根拠不足は別表示。',positiveCount:n};
      }
    }
    // A service-name lookup is distinct from scenario eligibility. No cross-service keyword matching.
    let clean=rest.replace(/(?:を|が|の)?(?:できる|使える|利用したい|を探す|を探したい|はどこ|ありますか|したい|してほしい)$/,'');
    clean=clean.replace(/(?:自転車)?パンク修理/g,'自転車修理').replace(/裾上げ/g,'すそ上げ');
    let candidates=regionStores.filter(r=>clean&&r.listings?.some(x=>norm(x.label)===clean||norm(x.label).includes(clean)&&clean.length>=3));
    if(candidates.length){
      return {mode:'listing',hits:candidates.map(r=>label(r,extra.length?'unverified_query':'listing_match',{reason:'サービス名称の掲載のみ。条件・受付・料金は確認が必要です。',queryExtra:extra})),counts:{listing_match:candidates.length},message:'名称掲載の調査先。利用条件を判定した結果ではありません。'};
    }
    if(clean&&clean.length>=2){
      const partial=regionStores.filter(r=>nameNorm(r.title).includes(clean) || nameNorm(r.title).replace(/^(?:dcm|コーナン)/,'').includes(clean));
      if(partial.length)return {mode:'store',hits:partial.map(r=>label(r,'store_match')),counts:{store_match:partial.length},message:'店舗名の一致'};
    }
    if(!clean&&(loc.regions.length||ch.chains.length))return {mode:'store',hits:regionStores.map(r=>label(r,'store_match')),counts:{store_match:regionStores.length},message:'地域・チェーンに一致した選定店舗'};
    return {mode:'unsupported',hits:[],counts:{},message:'この質問に対応する条件判定は未登録です。店舗が利用不可という意味ではありません。目的一覧から条件を確認してください。'};
  }
  return {analyze,find:(entries,q)=>analyze(entries,q).hits,norm,labels,positive,leads};
})();
if(typeof module!=='undefined')module.exports=facilitySearch;
if(typeof document!=='undefined'){
  const input=document.getElementById('facility-query'),output=document.getElementById('facility-results'),status=document.getElementById('facility-count');
  if(input&&output&&status){
    let entries=[],loaded=false,page=1,filter='all',last=null;const size=20;
    const filters=document.getElementById('facility-result-filter'),prev=document.getElementById('facility-prev'),next=document.getElementById('facility-next'),pageInfo=document.getElementById('facility-page');
    const show=r=>filter==='all'||r.status==='purpose_guide'||(filter==='positive'&&facilitySearch.positive.has(r.status))||(filter==='leads'&&facilitySearch.leads.has(r.status))||(filter==='excluded'&&r.status==='condition_excluded')||(filter==='stores'&&r.status==='store_match');
    function render(){
      output.replaceChildren();if(!loaded){status.textContent='検索データを読み込み中です。';return;}
      last=facilitySearch.analyze(entries,input.value);
      const hits=last.hits.filter(show),pages=Math.max(1,Math.ceil(hits.length/size));page=Math.min(page,pages);
      const counts=Object.entries(last.counts).map(([k,v])=>(facilitySearch.labels[k]||k)+' '+v+'件').join('／');
      status.textContent=last.message+(counts?'　'+counts:'')+(hits.length?'　表示対象 '+hits.length+'件。':'');
      for(const r of hits.slice((page-1)*size,page*size)){
        const li=document.createElement('li'),a=document.createElement('a'),p=document.createElement('p'),badge=document.createElement('strong');
        a.href=r.path;a.textContent=r.title+'（'+r.type+'）';badge.textContent=r.statusLabel;li.append(a,document.createTextNode('　'),badge);
        p.textContent=[r.purposeTitle&&r.type==='店舗'?'利用目的：'+r.purposeTitle:'',r.reason,r.queryExtra?.length?'追加条件未検証：'+r.queryExtra.join('・'):'',r.summary].filter(Boolean).join('。');li.append(p);
        if(r.purposePath){const l=document.createElement('a');l.href=r.purposePath;l.textContent='目的別の根拠・条件を見る';li.append(l);}
        output.append(li);
      }
      if(prev&&next&&pageInfo){prev.disabled=page<=1;next.disabled=page>=pages;pageInfo.textContent=hits.length?page+' / '+pages:'0 / 0';}
    }
    const run=()=>{page=1;filter='all';if(filters)filters.value='all';render();};
    document.getElementById('facility-search-form')?.addEventListener('submit',e=>{e.preventDefault();run();});
    input.addEventListener('input',run);
    filters?.addEventListener('change',()=>{filter=filters.value;page=1;render();});
    prev?.addEventListener('click',()=>{if(page>1){page--;render();}});next?.addEventListener('click',()=>{page++;render();});
    const query=new URLSearchParams(location.hash.slice(1)).get('q')||new URLSearchParams(location.search).get('q');if(query)input.value=query;
    fetch('data/facility-search-index.json').then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(r=>{entries=r;loaded=true;run();}).catch(()=>status.textContent='検索データ取得失敗。下の静的一覧を利用してください。');
  }
}

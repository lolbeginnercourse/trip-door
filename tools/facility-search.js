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
    ['workroom-own',/(?=.*(?:木材|木|板|角材|材料))(?=.*(?:持込|持ち込|持込み|自宅|手持ち|他店|家にある))(?=.*(?:自分で|自力|自ら|セルフ))/],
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
    [/予約不要|予約なし|予約無し|予約せず|予約しない|予約がいら|予約が要ら/,'予約不要'],
    [/予約必要|予約が必要|予約必須|要予約|事前予約|予約制|予約でき|予約可能|予約したい|予約を|予約/,'予約条件'],
    [/送迎|送り迎え|迎えに来|お迎えサービス|引き取りに来|迎えにき/,'送迎'],
    [/自分で|自力で|自ら|セルフ/,'セルフ作業'],[/店員|スタッフ|職人|プロに/,'スタッフ作業'],
    [/無料|タダ/,'無料'],[/当日|今日|即日/,'当日'],[/明日|来週|来月|今夜|深夜|夜間/,'日時指定'],
    [/持込|持ち込|持込み|持参|手持ち|他店購入/,'持込'],[/中古/,'中古'],[/猫/,'猫'],[/大型犬/,'大型犬'],[/\d+歳/,'年齢'],[/\d+泊/,'泊数'],[/\d+円|円以下|予算/,'予算'],[/\d+時|営業時間/,'時刻'],[/\d+インチ/,'インチ'],
    [/複数|同時|一緒に/,'複合条件']
  ];
  const allowed={
    'own-wood':['持込','スタッフ作業'],'workroom-own':['持込','セルフ作業'],'workroom-purchased':['セルフ作業'],'wood-transport':['複合条件','セルフ作業'],'wood-10':['スタッフ作業'],'staff-custom':['スタッフ作業'],'laser-own-self':['持込','セルフ作業'],'laser-staff':['スタッフ作業','予約条件'],'pet-wash':['セルフ作業'],'pet-groom':['スタッフ作業'],'hotel_new_online':['予約条件'],'hotel_staff_24h':['スタッフ作業','時刻'],'own-hemming':['持込'],'shoe':['持込'],'repot-own':['持込'],'tire-carry15':['持込','インチ'],'tire-used':['中古','持込'],'bike-today':['当日'],'bought-hemming':['無料'],'ink-recycling':['無料'],'hotel_cat':['猫','泊数'],'hotel_large_dog':['大型犬','泊数'],'hotel_age_10':['年齢','泊数'],'hotel_8_nights':['泊数'],'hotel_first_no_trial':[],'pet-overnight':['泊数'],'pet-short':[],'wood-steel':['複合条件'],'laser-jan':[],'drill-2n':['泊数'],'drill-4n':['泊数']
  };
  const negSuffix=/^(?:を)?(?:除外(?:する|して)?|除いて|除き|除く|含まない|以外(?:で|の)?|ではない|じゃない)/;
  function location(stores,q){
    let rest=q,regions=[],excluded=[];
    if(rest.includes('都内')&&!rest.includes('東京都内')){
      const k='都内',i=rest.indexOf(k),suffix=rest.slice(i+k.length).match(negSuffix);
      (suffix?excluded:regions).push({type:'prefecture',value:'東京都'});
      rest=rest.slice(0,i)+rest.slice(i+k.length+(suffix?.[0].length||0));
    }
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
      let i;
      while((i=rest.indexOf(k))>=0){
        const tail=rest.slice(i+k.length);
        const suffix=tail.match(negSuffix)||(/[都道府県市区町村]$/.test(k)?tail.match(/^外(?!環|国|出|部|側|周|来|装|付)(?:で|の|に)?/):null);
        (suffix?excluded:regions).push(v);
        rest=rest.slice(0,i)+rest.slice(i+k.length+(suffix?.[0].length||0));
      }
    }
    const unresolved=rest.match(/^(?:の|で|に|と)?([一-龯ぁ-んァ-ヶ々]{1,12}?(?:市|区|町|村))/)?.[1];
    return {regions,excluded,unresolved,rest:rest.replace(/^(?:内|の|で|にある|にて|周辺|近く|近辺)+/,'')};
  }
  const matchesRegion=(s,r)=>r.type==='prefecture'?s.prefecture===r.value:r.type==='city'?norm(s.municipality).startsWith(r.value):norm(s.municipality)===r.value;
  function regionFits(s,regions,excluded){return regions.every(r=>matchesRegion(s,r))&&!excluded.some(r=>matchesRegion(s,r));}
  function chainFilter(q){
    const chains=[],excludedChains=[];let rest=q;
    for(const [name,key] of [['コーナン','kohnan'],['dcm','dcm']]){
      const i=rest.indexOf(name);if(i<0)continue;
      const suffix=rest.slice(i+name.length).match(negSuffix);
      (suffix?excludedChains:chains).push(key);
      rest=rest.slice(0,i)+rest.slice(i+name.length+(suffix?.[0].length||0));
    }
    return {chains,excludedChains,rest};
  }
  // A rule may recognize a phrase but cannot establish that every requested
  // condition is represented by a fixed scenario. Keep unparsed terms explicit.
  const hotelDomain=/ペット|犬|猫|ワンちゃん|わんちゃん|ネコちゃん|ねこちゃん|愛犬|愛猫|動物/;
  const hotelContext=/ホテル|泊|預け|宿泊|一晩|一時預かり/;
  function intent(rest,purposes){
    const exact=purposes.find(r=>norm(r.title)===rest);
    if(exact)return {id:exact.purposeId,exact:true};
    for(const [id,re] of rules){
      if(id.startsWith('hotel_')&&(!hotelDomain.test(rest)||!hotelContext.test(rest)))continue;
      if(['hotel_8_nights','hotel_age_10','hotel_large_dog','hotel_medication','hotel_first_no_trial'].includes(id)&&/猫|ネコ/.test(rest)&&!/犬|ワンちゃん|わんちゃん/.test(rest))continue;
      if(re.test(rest))return {id,exact:false};
    }
    return {id:null,exact:false};
  }
  // Controlled numeric vocabulary. Unsupported values stay unverified;
  // scenario-specific examples may not be silently generalized.
  function kanjiNum(s){
    if(/^\d+(?:\.\d+)?$/.test(s))return Number(s);
    const d={'〇':0,'零':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9};
    const parts=s.split('十');if(parts.length===2)return (parts[0]?d[parts[0]]:1)*10+(parts[1]?d[parts[1]]:0);
    if(parts.length>2)return NaN;return Number([...s].map(c=>d[c]??'').join(''));
  }
  const quantityRe=/([0-9]+(?:[.]\d+)?|[〇零一二三四五六七八九十]+)(インチ|泊|日|本|回|カット|頭|匹|歳|時間|分|枚|個|台|kg|キロ|トン|t|円|cm|センチ|mm|ミリ)/g;
  const quantityByIntent={
    'tire-carry15':{'インチ':[15],'本':[4]},'hotel_cat':{'泊':[1],'日':[2]},'hotel_large_dog':{'泊':[1],'日':[2]},'hotel_age_10':{'泊':[1],'日':[2],'歳':[10]},
    'hotel_8_nights':{'泊':[8],'日':[9]},'pet-overnight':{'泊':[1],'日':[2]},'hotel_staff_24h':{'時間':[24]},
    'drill-2n':{'泊':[2],'日':[3]},'drill-4n':{'泊':[4],'日':[5]},'wood-10':{'回':[10],'カット':[10]},'heavy-truck':{'t':[1.5],'トン':[1.5]}
  };
  // Purpose-specific semantic terms, not just the first substring that happened
  // to match a rule. A second service or unfamiliar qualifier is not swallowed.
  const vocab={
    'own-wood':/木材|角材|板|木|材料|持ち込み|持ち込んで|持ち込む|持ち込|持込み|持込|持参|手持ち|他店で購入|他店購入|他店|自宅|家にある|切ってもらいたい|切ってもらう|切ってもら|切断|カット|加工|切り|店員|スタッフ|依頼/g,
    'workroom-own':/木材|角材|板|木|材料|工作室|工房|作業場|diy|持ち込み|持ち込んで|持ち込む|持ち込|持込み|持込|持参|手持ち|他店購入|他店|自宅|家にある|自分で|自力で|自ら|セルフ|切断|カット|加工|切り|切る/g,
    'pet-overnight':/ペットホテル|ペット|愛犬|犬|ワンちゃん|わんちゃん|ホテル|宿泊|一泊|一晩|預け|預か|旅行|出張/g,
    'hotel_cat':/ペットホテル|ペット|愛猫|猫|ネコちゃん|ねこちゃん|ホテル|宿泊|一泊|一晩|預け|預か/g,
    'hotel_large_dog':/ペットホテル|ペット|愛犬|大型犬|犬|ホテル|宿泊|一泊|一晩|預け|預か/g,
    'hotel_age_10':/ペットホテル|ペット|愛犬|小型犬|犬|ホテル|宿泊|一泊|一晩|預け|預か/g,
    'hotel_8_nights':/ペットホテル|ペット|愛犬|犬|ホテル|宿泊|預け|預か/g,
    'hotel_staff_24h':/ペットホテル|ペット|ホテル|宿泊|預け|預か|スタッフ|常駐|有人/g,
    'hotel_medication':/ペットホテル|ペット|愛犬|犬|ホテル|宿泊|預け|預か|投薬|服薬|薬|飲ませ|飲|あげ/g,
    'hotel_new_online':/ペットホテル|ペット|犬|ホテル|初めて|初回|ネット|web|オンライン|予約|利用/g,
    'hotel_first_no_trial':/ペットホテル|ペット|犬|ホテル|初めて|初回|試し預かり|お試し|事前|なし|無し|不要|預け|利用/g,
    'tire-carry15':/タイヤ|新品|純正|持ち込み|持ち込んで|持ち込む|持ち込|持込み|持込|ネット購入|ネット|購入|交換|取り付け|取付|装着|国産車|tpmsなし|tpms無し/g,
    'tire-used':/タイヤ|中古|持ち込み|持ち込んで|持ち込む|持ち込|持込み|持込|交換|取り付け|取付/g,
    'drill-2n':/電動ドリル|ドリル|借り|レンタル/g,'drill-4n':/電動ドリル|ドリル|借り|レンタル/g,
    'wood-10':/木材|角材|板|木|購入|買った|直線|スタッフ|店員|カット|切断|切ってもら|切り|加工/g,
    'pet-short':/ペット|犬|猫|愛犬|愛猫|数時間|日帰り|一時|買物中|買い物中|預け|預か/g,
    'duplicate-key':/合鍵|合カギ|スペアキー|作製|作成|複製|作ってもら|作り|鍵/g,
    'plant-wrap':/植物|花|贈答用|贈答|プレゼント|包装|ラッピング|購入|買った/g,
    'pet-groom':/ペット|犬|ワンちゃん|トリミング|美容|スタッフ|カット|依頼/g,
    'pet-wash':/ペット|犬|セルフ|自分で|洗える|洗う|洗い|洗|シャンプー|設備/g,
    'pet-microbubble':/ペット|犬|マイクロバブル|シャンプー|洗浄/g,
    'laser-metal':/レーザー|金属|切断|切る|加工/g,
    'laser-no-data':/レーザー|アクリル|切断|切る|加工|データなし|データを持たず|データ無し/g,
    'laser-jan':/レーザー|加工|2027年1月|来年1月|1月/g,
    'laser-own-self':/レーザー加工機|レーザー|加工|持込|持込み|持ち込み|持ち込|持参|素材|セルフ|自分で/g,
    'laser-staff':/レーザー加工機|レーザー|加工|木材|アクリル|購入|スタッフ|店員|彫刻|切断|予約/g,
    'wood-steel':/木材|木|鋼材|鉄材|両方|同じ店舗|同じ店|切断|カット|加工/g,
    'wood-transport':/木材|木|購入|カット|切断|加工|運び|運ぶ|持ち帰り|持ち帰る|軽トラ|自分で/g,
    'staff-custom':/木材|木|スタッフ|店員|直線以外|曲線加工|曲線|オーダーメイド|加工|相談/g,
    'workroom-purchased':/購入|買った|工作室|工房|diy|ラボ|labo|材料|店内|作業|自分で|セルフ|工作|加工|木材/g,
    'steel-cut':/鋼材|鉄材|切断|カット|加工|スタッフ|相談/g,
    'heavy-truck':/大型トラック|トラック|車両|超|以上|借り|レンタル|貸出/g,
    'large-transport':/軽トラック|軽トラ|トラック|貸出し|貸出|借り|レンタル|購入|大型商品|商品|運ぶ|運び|持ち帰る|持ち帰り|自分で/g,
    'bike-today':/自転車|パンク|修理|調整|今日|当日|即日|簡単|完了|受付/g,
    'bike-home':/自転車|購入|買った|運び|運ぶ|自分で|持ち帰る|持ち帰り/g,
    'bicycle-share':/シェアサイクル|自転車シェア|移動|乗り|借り|利用/g,
    'own-hemming':/すそ上げ|裾上げ|丈詰め|ズボン|衣類|手持ち|持参|持込|持ち込|他店|自宅/g,
    'bought-hemming':/すそ上げ|裾上げ|丈詰め|ズボン|衣類|購入|買った|無料/g,
    'battery':/腕時計|時計|電池|交換|依頼/g,
    'benben-shoe':/便利屋|ベンベン|靴|修理|直し|相談/g,
    'shoe':/靴|修理|直し|持込|持ち込|持参|手持ち/g,
    'furniture-delivery':/購入|買った|家具|自宅|届け|配送|組み立て|組立/g,
    'home-help':/自宅|訪問|電球交換|電球|交換|収納庫|組立|組み立て|頼み|来てもら/g,
    'diy-lesson':/diy|初心者|教室|木工|講座|参加/g,
    'photo-id':/証明写真|撮影|撮り/g,
    'photo-print':/写真|現地|店内|プリント|印刷/g,
    'ink-recycling':/使用済み|使い終えた|インクカートリッジ|インク|回収|リサイクル|無料/g,
    'kerosene-delivery':/灯油|自宅|配達|宅配|配送/g,
    'manufacturer-pickup':/メーカー直送品|メーカー直送|キャンプデポ|店舗|受け取り|受取|受け取/g,
    'online-pickup':/ネット注文|ネット|オンライン|注文|商品|店頭|店舗|受け取り|受取|受け取/g,
    'nameplate':/表札|作成|作り|作ってもら/g,
    'oil-recycling':/使用済み|食用油|回収|リサイクル/g,
    'paper-recycling':/古紙|回収|リサイクル/g,
    'clothes-recycling':/不要衣類|衣類|古着|回収|リサイクル/g,
    'remodel-home':/住宅設備|リフォーム|相談/g,
    'culture-class':/定期的|カルチャー教室|カルチャー講座|参加/g,
    'tax-refund':/旅行者向け|旅行者|免税制度|免税|taxfree|対象店舗/g,
    'repair-brushcutter':/エンジン|刈払機|草刈機|修理/g,
    'farm-rental':/農業機械|農機|借り|レンタル/g,
    'repot-own':/自宅|手持ち|植物|鉢|持込|持ち込んで|持ち込|植え替え|植替/g,
    'repot-purchased':/購入|買った|植物|鉢|植え替え|植替/g,
    'tire-general':/車|タイヤ|交換|取り付け|取付/g,
    'welfare-rental':/福祉用具|介護用品|レンタル|店頭|借り|相談/g
  };
  const filler=/してください|してほしい|して欲しい|してもらいたい|してもらう|もらいたい|利用したい|利用できる|使いたい|使える|できる|できますか|できるか|ありますか|あるか|どこですか|どこ|探したい|探す|したい|ほしい|欲しい|たい|してください|ですか|下さい|ください|まで|から|について|にある|お店|店舗|店|を|が|の|で|に|は|へ|と|も|か|て|し/g;
  function validateConstraints(rest,match){
    const id=match.id;if(!id||match.exact)return [];
    const permit=new Set(allowed[id]||[]),extra=[];
    // Context-specific constraints: "予約不要" also contains "予約".
    const noBooking=constraintRules[0][0].test(rest);
    for(const [re,key] of constraintRules){
      if(key==='予約条件'&&noBooking)continue;
      if(re.test(rest)&&!permit.has(key))extra.push(key);
    }
    if(/(?:先端|種類|資格|免許|ワクチン|持参物|禁止|追加料金|車種|輸入車|ペット可|支払い|決済|現金|クレジット|支払)/.test(rest)&&!match.exact)extra.push('追加の利用条件');
    let coveredQuantity=rest.replace(quantityRe,(all,num,unit)=>{
      const n=kanjiNum(num),ok=(quantityByIntent[id]?.[unit]||[]).includes(n);
      if(!ok)extra.push('指定数量・規格（'+all+'）');
      return '';
    });
    if(/\d+(?:[-〜～~]|から)\d+/.test(rest))extra.push('指定範囲');
    // 24h requires the specified staffing context, not merely long hours.
    if(id==='hotel_staff_24h'&&!/24時間.*(?:スタッフ|常駐|有人)|(?:スタッフ|常駐|有人).*24時間/.test(rest))extra.push('24時間の常駐条件');
    if(id==='pet-overnight'&&!/ペットホテル|一泊|1泊|宿泊/.test(rest))extra.push('預ける時間・宿泊の有無');
    if(['hotel_cat','hotel_large_dog','hotel_age_10'].includes(id)&&!/一泊|1泊|一晩/.test(rest))extra.push('指定の宿泊日数');
    // Distinct cat vs dog/size/species restrictions cannot be resolved by a dog-only rule.
    if(id.startsWith('hotel_')&&id!=='hotel_cat'&&/猫|ネコ/.test(rest))extra.push('猫の条件');
    if(id==='hotel_age_10'&&!/小型犬/.test(rest))extra.push('犬の大きさ（登録目的は小型犬）');
    if(['hotel_8_nights','hotel_medication','hotel_first_no_trial'].includes(id)&&!/犬|ワンちゃん|わんちゃん/.test(rest))extra.push('動物種（登録目的は犬）');
    if(id==='tire-carry15'&&/tpms/.test(rest)&&!/tpms(?:なし|無し)/.test(rest))extra.push('TPMS条件');
    const remainingNeg=id==='staff-custom'?rest.replace(/直線以外/g,''):rest;
    if(/以外|除く|除外|含まない|ではない|じゃない/.test(remainingNeg))extra.push('未解決の除外条件');
    if(/最寄り|現在地|近く|徒歩|半径/.test(rest))extra.push('現在地・距離');
    if(!match.exact&&vocab[id]){
      let leftover=coveredQuantity;
      for(const [re,key] of constraintRules)if(!permit.has(key)&&extra.includes(key))leftover=leftover.replace(new RegExp(re.source,'g'),'');
      let left=leftover.replace(vocab[id],'').replace(filler,'').replace(/[、。！？?！・／/()（）,:：!]/g,'');
      // Recognized but unresolved terms already explained in extra; retaining
      // remaining tokens prevents unexpected compound queries being promoted.
      if(left)extra.push('未判定の表現（'+left.slice(0,40)+'）');
    }
    // For other goals, an exact registered sentence is fine. An inferred rule
    // may guide discovery, but cannot certify an arbitrary natural-language tail.
    if(!match.exact&&!vocab[id])extra.push('登録目的と入力条件の完全一致は未確認');
    return [...new Set(extra)];
  }
  function label(row,status,extra={}){return {...row,...extra,status,statusLabel:labels[status]||status};}
  const todayJst=()=>new Date(Date.now()+9*3600000).toISOString().slice(0,10);
  const paused=(periods,date)=>(periods||[]).some(v=>date>=v.scheduled_suspension_from_jst&&(!v.resume_date_jst||date<v.resume_date_jst));
  function analyze(entries,raw,asOfJst=todayJst()){
    const q=norm(raw);if(!q)return {hits:[],mode:'empty',message:'店舗名・地域・目的を入力してください。',counts:{}};
    const stores=entries.filter(r=>r.type==='店舗'),purposes=entries.filter(r=>r.type==='目的');
    const exact=stores.filter(r=>norm(r.title)===q || (q.length>=5&&nameNorm(r.title).replace(/店$/,'')===q));
    if(exact.length)return {hits:exact.map(r=>label(r,'store_match')),mode:'store',counts:{store_match:exact.length},message:'店舗名の一致'};
    // Recognize a unique complete store name before parsing place substrings.
    // Store-name targeting is a separate constraint on every subsequent intent.
    const names=new Map();
    for(const st of stores){
      const full=nameNorm(st.title),short=full.replace(/^(?:dcm|コーナン)/,'');
      for(const alias of new Set([full,short])){
        if(alias.length<4||(!alias.endsWith('店')&&!alias.includes('diyplace')))continue;
        const bucket=names.get(alias)||[];bucket.push(st.storeId);names.set(alias,bucket);
      }
    }
    let queryRest=q,onlyStore=null,excludedStore=null;
    for(const [alias,ids] of [...names].sort((a,b)=>b[0].length-a[0].length)){
      if(ids.length!==1)continue;const idx=queryRest.indexOf(alias);if(idx<0)continue;
      const suffix=queryRest.slice(idx+alias.length).match(negSuffix);
      if(suffix)excludedStore=ids[0];else onlyStore=ids[0];
      queryRest=queryRest.slice(0,idx)+queryRest.slice(idx+alias.length+(suffix?.[0].length||0));break;
    }
    const loc=location(stores,queryRest),ch=chainFilter(loc.rest),rest=ch.rest.replace(/^(?:の|で|にある|にて|周辺|近く)+/,'');
    const match=intent(rest,purposes),id=match.id;

    if(loc.unresolved)return {mode:'unsupported',hits:[],counts:{},message:'指定地域（'+loc.unresolved+'）の掲載店舗を照合できません。別地域の店舗は候補にしません。'};
    if(!match.exact&&/(?:以外|除く|除外|含まない|ではない|じゃない)/.test(id==='staff-custom'?rest.replace(/直線以外/g,''):rest))return {mode:'unsupported',hits:[],counts:{},message:'除外する地域・条件を特定できません。逆の条件で候補を表示しないよう保留しました。'};
    const mixedGeo=loc.excluded.length&&loc.regions.length;
    // A hierarchical inclusion (prefecture) with an excluded contained city
    // is unambiguous. Other mixed exclusions or conjunctions need clarification.
    if(mixedGeo&&!loc.regions.every(r=>r.type==='prefecture'&&loc.excluded.every(e=>e.type!=='prefecture'&&stores.some(st=>matchesRegion(st,r)&&matchesRegion(st,e)))))return {mode:'unsupported',hits:[],counts:{},message:'複数の地域の除外範囲が曖昧です。地域条件を分けて検索してください。'};
    if(new Set(loc.regions.filter(r=>r.type==='prefecture').map(r=>r.value)).size>1)return {mode:'unsupported',hits:[],counts:{},message:'複数の都道府県を同時に指定しています。1地域ずつ検索してください。'};
    if(ch.excludedChains.length&&ch.chains.length)return {mode:'unsupported',hits:[],counts:{},message:'チェーンの指定と除外が同時にあります。条件を分けて検索してください。'};
    const regionStores=stores.filter(s=>regionFits(s,loc.regions,loc.excluded)&&(!ch.chains.length||ch.chains.includes(s.chain))&&!ch.excludedChains.includes(s.chain)&&(!onlyStore||s.storeId===onlyStore)&&s.storeId!==excludedStore);
    const extra=validateConstraints(rest,match);
    if(/最寄り|現在地|近く|徒歩|半径/.test(q)&&!extra.includes('現在地・距離'))extra.push('現在地・距離');
    if(id){
      const purpose=purposes.find(r=>r.purposeId===id);
      if(purpose){
        const hits=[],counts={};for(const st of regionStores){
          const outcome=st.outcomes?.[id];if(!outcome)continue;let status=outcome.status;
          const suspended=paused(outcome.operationalPeriods,asOfJst);
          if(suspended)status='condition_excluded';
          const baseStatus=status;
          if(extra.length&&status!=='unknown')status='unverified_query';
          counts[status]=(counts[status]||0)+1;
          if(status!=='unknown'){
            hits.push(label(st,status,{purposeId:id,purposeTitle:purpose.title,purposePath:purpose.path,baseStatus,reason:(extra.length?'元の登録目的の判定：'+(labels[baseStatus]||baseStatus)+'。':'')+(suspended?'公式の休止告知：2027年1月から休止、再開時期未確認。':outcome.reason||''),queryExtra:extra}));
          }
          const tenant=st.tenantOutcomes?.[id];
          if(tenant){
            const tenantStatus=extra.length?'unverified_query':tenant.status;counts[tenantStatus]=(counts[tenantStatus]||0)+1;
            hits.push(label({...st,title:tenant.provider,summary:tenant.reason},tenantStatus,{purposeId:id,purposeTitle:purpose.title,purposePath:purpose.path,reason:(tenant.status==='tenant_listing'?'店舗本体の判定とは別。':'元の固定条件集計とは別。')+tenant.serviceEvidence.map(e=>e.fact+'（'+e.scope+'）').join('。'),queryExtra:extra}));
          }
        }
        hits.sort((a,b)=>(order[a.status]??99)-(order[b.status]??99)||a.title.localeCompare(b.title,'ja'));
        const n=hits.filter(x=>positive.has(x.status)).length;
        const guide=label(purpose,'purpose_guide',{purposeTitle:purpose.title,queryExtra:extra});
        return {mode:'purpose',purposeId:id,purposeTitle:purpose.title,hits:[guide,...hits],counts,selectedRegionCount:regionStores.length,
          message:'登録目的：'+purpose.title+'。'+(extra.length?'追加条件（'+[...new Set(extra)].join('・')+'）は未検証。入力条件に合うと判定した候補は0店舗です。表示される調査先の元判定は入力全体の可否ではありません。':n+'店舗が条件付き・根拠付き候補。掲載のみ、条件不一致、根拠不足は別表示。'+(loc.excluded.length?' 除外地域：'+loc.excluded.map(r=>r.value).join('・')+'。':'')+(counts.direct_additional?' 固定集計外の個店公式追加サービス '+counts.direct_additional+'件。':'')),positiveCount:n};
      }
    }
    // A service-name lookup is distinct from scenario eligibility. No cross-service keyword matching.
    let clean=rest.replace(/(?:を|が|の)?(?:できる|使える|利用したい|を探す|を探したい|はどこ|ありますか|したい|してほしい)$/,'');
    clean=clean.replace(/(?:自転車)?パンク修理/g,'自転車修理').replace(/裾上げ/g,'すそ上げ');
    const toolQuery=/(?:工具|ドリル|丸ノコ).*(?:借|レンタル)|(?:借|レンタル).*(?:工具|ドリル|丸ノコ)/.test(rest);
    if(!id)for(const [re,key] of constraintRules){if(re.test(rest)&&!extra.includes(key))extra.push(key);}
    if(toolQuery){quantityRe.lastIndex=0;const quantities=[...rest.matchAll(quantityRe)].map(x=>x[0]);if(quantities.length)extra.push('指定した貸出条件（'+quantities.join('・')+'）');quantityRe.lastIndex=0;}
    if(toolQuery&&!extra.length)extra.push('工具の種類・貸出日数');
    let candidates=regionStores.filter(r=>r.listings?.some(x=>toolQuery?x.id==='tool_rental':clean&&(norm(x.label)===clean||norm(x.label).includes(clean)&&clean.length>=3)));
    if(candidates.length){
      const hits=candidates.map(r=>{
        const matching=r.listings.filter(x=>toolQuery?x.id==='tool_rental':clean&&(norm(x.label)===clean||norm(x.label).includes(clean)&&clean.length>=3));
        const allPaused=matching.length&&matching.every(x=>paused((r.operationalPeriods||[]).filter(v=>v.service_id===x.id),asOfJst));
        return label(r,extra.length?'unverified_query':allPaused?'condition_excluded':'listing_match',{reason:allPaused?'公式の休止告知あり。再開時期未確認。':'サービス名称の掲載のみ。条件・受付・料金は確認が必要です。',queryExtra:extra});
      });
      const counts={};for(const h of hits)counts[h.status]=(counts[h.status]||0)+1;
      return {mode:'listing',hits,counts,message:extra.length?'追加条件を確定できません。名称掲載の調査先のみです。':'名称掲載の調査先と公式休止の情報。受付を保証しません。'};
    }
    if(clean&&clean.length>=2){
      const partial=regionStores.filter(r=>nameNorm(r.title).includes(clean) || nameNorm(r.title).replace(/^(?:dcm|コーナン)/,'').includes(clean));
      if(partial.length)return {mode:'store',hits:partial.map(r=>label(r,'store_match')),counts:{store_match:partial.length},message:'店舗名の一致'};
    }
    if(!clean&&(onlyStore||excludedStore||loc.regions.length||loc.excluded.length||ch.chains.length||ch.excludedChains.length))return {mode:'store',hits:regionStores.map(r=>label(r,'store_match')),counts:{store_match:regionStores.length},message:'地域・チェーンに一致した選定店舗'};
    return {mode:'unsupported',hits:[],counts:{},message:'この質問に対応する条件判定は未登録です。店舗が利用不可という意味ではありません。目的一覧から条件を確認してください。'};
  }
  return {analyze,find:(entries,q)=>analyze(entries,q).hits,norm,labels,positive,leads};
})();
if(typeof module!=='undefined')module.exports=facilitySearch;
if(typeof document!=='undefined'){
  const input=document.getElementById('facility-query'),output=document.getElementById('facility-results'),status=document.getElementById('facility-count');
  if(input&&output&&status){
    let entries=[],loaded=false,page=1,filter='all',last=null,guideMap={};const size=20;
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
        p.textContent=[r.purposeTitle&&r.type==='店舗'?'利用目的：'+r.purposeTitle:'',r.reason,r.queryExtra?.length?'追加条件未検証：'+r.queryExtra.join('・'):'',r.selectionReason?'選定理由：'+r.selectionReason:'',r.summary].filter(Boolean).join('。');li.append(p);
        if(r.purposePath){const l=document.createElement('a');l.href=r.purposePath;l.textContent='目的別の根拠・条件を見る';li.append(l);}
        const g=guideMap[String(r.path||'').split('#')[0]]||guideMap[String(r.purposePath||'').split('#')[0]];if(g){const a=document.createElement('a');a.href=g.target;a.textContent='条件比較：'+g.title;li.append(document.createElement('br'),a);}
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
    fetch('data/quality-guide-map.json').then(r=>r.ok?r.json():{}).then(g=>{guideMap=g;if(loaded)render()}).catch(()=>{});
    fetch('data/facility-search-index.json').then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(r=>{entries=r;loaded=true;run();}).catch(()=>status.textContent='検索データ取得失敗。下の静的一覧を利用してください。');
  }
}

(function(root){
'use strict';
const normalize=x=>String(x||'').normalize('NFKC').toLowerCase().replace(/[\s　]+/g,' ').trim();
// Do not discard unrecognized requirements. A query can match a location,
// but requested conditions need their own evidence for the exact service.
const unknownKey='unresolvedCondition';
function parse(query,cfg){
 let q=normalize(query),rest=q,region=null,city=null,landmark=null,ambiguousCity=null,geoConflict=false;
 const prefs=cfg.prefectures.slice().sort((a,b)=>b.length-a.length);
 // A facility name is not a municipality. Airport boundaries often extend
 // beyond the city in the name. Respect the named facility and its prefecture.
 const landmarks={'東京駅':'東京都','京都駅':'京都府','大阪駅':'大阪府','名古屋駅':'愛知県','羽田空港':'東京都','成田空港':'千葉県','羽田':'東京都','成田':'千葉県','博多駅':'福岡県','新宿駅':'東京都',
 '旭川空港':'北海道','新千歳空港':'北海道','千歳空港':'北海道','とかち帯広空港':'北海道','帯広空港':'北海道','函館空港':'北海道','釧路空港':'北海道','女満別空港':'北海道','稚内空港':'北海道',
 '仙台空港':'宮城県','青森空港':'青森県','秋田空港':'秋田県','山形空港':'山形県','福島空港':'福島県','新潟空港':'新潟県','富山空港':'富山県','小松空港':'石川県','松本空港':'長野県','静岡空港':'静岡県','中部国際空港':'愛知県','セントレア':'愛知県',
 '関西国際空港':'大阪府','関西空港':'大阪府','伊丹空港':null,'大阪国際空港':null,'神戸空港':'兵庫県','岡山空港':'岡山県','広島空港':'広島県','出雲空港':'島根県','米子空港':'鳥取県','高松空港':'香川県','徳島空港':'徳島県','松山空港':'愛媛県','高知空港':'高知県','福岡空港':'福岡県','北九州空港':null,'佐賀空港':'佐賀県','長崎空港':'長崎県','熊本空港':'熊本県','大分空港':'大分県','宮崎空港':'宮崎県','鹿児島空港':'鹿児島県','那覇空港':'沖縄県','宮古空港':'沖縄県','石垣空港':'沖縄県'};
 const namedLandmarks=Object.keys(landmarks).sort((a,b)=>b.length-a.length);
 const matched=[];
 for(const name of namedLandmarks){if(rest.includes(name)){matched.push(name);rest=rest.split(name).join(' ');}}
 if(matched.length){landmark=matched[0];if(matched.length>1)geoConflict=true;}
 const namedPrefs=prefs.filter(p=>rest.includes(p));
 if(namedPrefs.length>1)geoConflict=true;
 if(namedPrefs.length){region=namedPrefs[0];for(const p of namedPrefs)rest=rest.split(p).join(' ');}
 if(landmark&&landmarks[landmark]){if(region&&region!==landmarks[landmark])geoConflict=true;else region=region||landmarks[landmark];}
 // Exact municipality matching; never silently ignore a second location.
 const cityMap={...cfg.cities,...cfg.cityCandidates};
 const cities=Object.entries(cityMap).sort((a,b)=>b[0].length-a[0].length);
 const matchedCities=[];
 for(const [c,p] of cities){if(rest.includes(c)){matchedCities.push([c,p]);rest=rest.split(c).join(' ');}}
 if(matchedCities.length>1)geoConflict=true;
 if(matchedCities.length){const [c,p]=matchedCities[0],ps=Array.isArray(p)?p:[p];if(region&&!ps.includes(region))geoConflict=true;else if(!region&&ps.length===1)region=ps[0];else if(!region)ambiguousCity=ps;city=c;}
 if(!region&&!city&&!landmark){
  for(const [c,p] of cities){const a=c.replace(/市$/,'');if(c.endsWith('市')&&a.length>=2&&!prefs.some(p=>p.replace(/[都府県]$/,'')===a)&&rest.includes(a)){const ps=Array.isArray(p)?p:[p];city=c;if(ps.length===1)region=ps[0];else ambiguousCity=ps;rest=rest.replace(a,' ');break;}}
 }
 if(!region&&!city&&!landmark){for(const p of prefs){const a=p.replace(/[都府県]$/,'');if(a.length>=2&&rest.includes(a)){region=p;rest=rest.replace(a,' ');break;}}}
 const pairs=[];for(const [key,t] of Object.entries(cfg.topics))for(const label of t.aliases)pairs.push([normalize(label),key]);
 pairs.sort((a,b)=>b[0].length-a[0].length);
 const topics=[];
 const addTopic=k=>{if(cfg.topics[k]&&!topics.includes(k))topics.push(k);};
 for(const [alias,key]of pairs){if(rest.includes(alias)){addTopic(key);rest=rest.split(alias).join(' ');}}
 // Slot-in natural forms that do not contain an exact registered alias.
 if(/タイヤ.{0,24}(?:交換|取付|取り付け|脱着|持[ち]?込)|(?:持[ち]?込|中古).*タイヤ/.test(q))addTopic('tire');
 if(/(?:犬|猫|ペット).{0,25}(?:預け|宿泊|泊)|(?:ペット|ドッグ)ホテル/.test(q)&&!topics.includes('pet-groom'))addTopic('pet-hotel');
 if(/(?:靴|かかと).{0,12}(?:修理|直し|直す|直したい)/.test(q))addTopic('shoe');
 if(/木材.{0,22}(?:加工|カット|切|工作)/.test(q))addTopic('wood');
 // A disclosed long natural compound is not a different new service.
 const topic=topics[0]||null;
 const criteria=[],unresolved=[],numeric={};let invalid=false;
 const add=c=>{if(!criteria.includes(c))criteria.push(c)};
 const hold=reason=>{if(!unresolved.includes(reason))unresolved.push(reason)};
 const negation=/(?:ではない|じゃない|しない|しません|以外|除く|除外|含まない|禁止でない|不可ではない|なしでない)/.test(q);
 if(negation)hold('否定・除外の指定（反対条件に置き換えない）');
 if([region,city,landmark].filter(Boolean).some(g=>['以外','を除く','除外','外'].some(suffix=>q.includes(g+suffix)))){geoConflict=true;hold('除外地域・施設の範囲は別指定');}
 if(/持ち?込|持参/.test(q))add('bring');
 if(/無料|タダ/.test(q)&&!/無料(?:ではない|じゃない|以外)|タダ(?:ではない|じゃない)/.test(q))add(/無料.{0,5}(?:見積|査定|相談)|(?:見積|査定|相談).{0,5}無料/.test(q)?'freeEstimate':'free');
 if(/当日|即日|今日/.test(q))add(/(?:当日|即日|今日).{0,15}(?:仕上|完了|直して|印刷)|(?:仕上|完了).{0,8}(?:当日|即日)/.test(q)?'sameDayComplete':'sameDay');
 if(/予約(?:なし|不要|せず)|予約しない|無予約/.test(q))add('noBooking');
 if(/予約必須|予約必要|完全予約制|予約が必要/.test(q))add('bookingRequired');
 if(topic==='pet-hotel'){
  if(/ワクチン未接種|予防接種(?:なし|無し|していない)|未接種|ワクチン(?:なし|無し)/.test(q))add('unvaccinated');
  else if(/ワクチン|予防接種/.test(q))hold('接種の種類・有効期間');
  if(/ケージ|ゲージ|夜中|迎え|キャンセル料|複数頭|複数匹|\d+\s*(?:頭|匹)/.test(q))hold('動物の頭数・部屋・迎え・取消条件');
  if(/猫/.test(q))add(/一泊|1泊|宿泊|泊め/.test(q)?'catNight':'cat');
  else if(/一泊|1泊|宿泊|泊め/.test(q))add('overnight');
  if(/大型犬/.test(q))add('largeDog');
  if(/(?<!\d)10歳/.test(q))add('age10');
  else if(/\d+歳/.test(q))add('ageNotParsed');
  if(/生後|\d+\s*(?:ヶ|か|カ|ケ|ヵ|箇)?月齢|\d+[ヶかカケヵ箇]月/.test(q))hold('月齢条件');
  if(/(?:初めて|初回|新規).*(?:ネット|オンライン|web).*(?:予約)|(?:ネット|オンライン|web).*初回.*予約/i.test(q))add('firstOnline');
  if(/(?:試し預かり|事前練習|お試し).*(?:なし|無し|せず|不要)/.test(q))add('noTrial');
  if(/(?<!\d)8泊/.test(q))add('eightNights');
  else if(/\d+泊/.test(q)&&!/(?<!\d)1泊(?!\d)/.test(q))add('nightsNotParsed');
  if(/投薬|服薬|薬を|薬が/.test(q))add('medication');
  if(/24時間.*(?:常駐|スタッフ|職員)|(?:常駐|スタッフ|職員).*24時間/.test(q))add('staff24h');
  if(/日帰り|数時間|一時預かり/.test(q))add('hotelDay');
  if(/\d+(?:\.\d+)?(?:kg|キロ|cm)/i.test(q))add('sizeNotParsed');
 }
 if(topic==='luggage-delivery'&&/から.*(?:ホテル|宿泊先|配送)/.test(q))add('dispatch');
 if(topic==='bike'&&/パンク/.test(q))add('puncture');
 if(topic==='shoe'&&/かかと/.test(q))add('heel');
 if(topic==='print'&&/ポスター/.test(q))add('poster');
 if(topic==='wood'){
  if(/木材/.test(q))add('woodMaterial');
  if(/購入(?:せず|しない|していない)|買わず|他店購入|自宅の木材/.test(q))add('bring');
  if(/自分で|セルフ|自ら/.test(q))add('selfWorker');
  else if(/切ってもら|スタッフ|店員/.test(q))add('staffWorker');
  if(/\d+\s*(?:カット|回|mm|cm)/.test(q))hold('木材の寸法・加工回数');
 }
 if(topic==='luggage'){
  if(/冷蔵/.test(q)&&!/冷蔵(?:品)?(?:ではない|以外|じゃない)/.test(q))add('refrigerated');
  if(/冷凍/.test(q)&&!/冷凍(?:品)?(?:ではない|以外|じゃない)/.test(q))add('frozen');
  let cm=q.match(/3辺(?:合計|計)?\s*(\d+(?:\.\d+)?)\s*cm/),kg=q.match(/(\d+(?:\.\d+)?)\s*(?:kg|キロ)/);
  if(cm){numeric.luggageCm=+cm[1];add('luggageCm:'+cm[1]);}else if(/\d+\s*(?:cm|サイズ)/.test(q))hold('荷物寸法');
  if(kg){numeric.luggageKg=+kg[1];add('luggageKg:'+kg[1]);}
 }
 if(topic==='tool-rental'){
  let nights=q.match(/(\d+)泊(?:\s*(\d+)日)?/),days=q.match(/(\d+)日(?:間)?/);
  if(nights){const n=+nights[1]+1;if(nights[2]&&+nights[2]!==n)hold('貸出日数の指定不一致');else{numeric.toolDays=n;add('toolDays:'+n);}}
  else if(days){numeric.toolDays=+days[1];add('toolDays:'+days[1]);}
  else if(/\d+時間|一週間|週間/.test(q))hold('貸出期間');
 }
 if(topic==='tire'){
  if(/輸入車/.test(q))add('importCar');
  if(/中古/.test(q))add('tireUsed');
  if(/\d+\s*(?:インチ|本|サイズ|輪)|tpms/i.test(q))hold('タイヤのサイズ・本数・作業区分');
 }
 if(topic==='coworking'){
  if(/アルコール|飲酒/.test(q)&&!/飲酒しない|飲酒しません|アルコール(?:なし|以外)/.test(q)){add('alcohol');const i=criteria.indexOf('bring');if(i>=0)criteria.splice(i,1);}
  if(/18歳未満|未成年/.test(q)){if(/一人|ひとり|単独|保護者なし/.test(q))add('minorAlone');else hold('未成年利用条件');}
 }
 if(['sewing','fabrication','accessory-workshop','wrapping','chopstick'].includes(topic)&&/初心者/.test(q))add('beginner');
 if(['truck','tool-rental','pet-groom'].includes(topic)&&/非会員|会員でなく|会員登録なし/.test(q))add('nonmember');
 if(/外国人|外国籍|国籍|国際免許|外国免許/.test(q))add('foreignEligibility');
 if(topic==='photo'&&/ハーフサイズ/.test(q)){add('halfFilm');if(/当日|即日|今日/.test(q))hold('ハーフサイズの当日仕上げ条件');}
 if(['print','copy'].includes(topic)&&/\b[a-b][0-9]\b|\d+(?:cm|mm|インチ)/i.test(q))hold('用紙・出力サイズ');
 if(topic==='pet-groom'&&/猫/.test(q))add('catGroom');
 if(topic==='coworking'){const size=q.match(/(\d+)\s*(?:名|人).{0,5}(?:会議室|ミーティングルーム)/);if(size){numeric.meetingSeats=+size[1];add('meetingSeats:'+size[1]);}}
 if(topic==='tool-rental'&&/電動ドリル|チェーンソー|インパクト|草刈|刈払|丸ノコ|丸のこ|高圧洗浄機|機種/.test(q))hold('工具の機種・型番');
 if(topic==='tire'&&/バイク|二輪|オートバイ/.test(q))hold('対象車両の種類');
 if(/\d[\d,]*(?:\.\d+)?\s*円|予算|費用|料金|金額|価格/.test(q)&&!/無料|タダ/.test(q))hold('料金・予算の適用区分');
 if(/(?:^|[^0-9])[-−]\s*\d+(?:\.\d+)?\s*(?:日|泊|kg|cm|名|人|頭|匹)|(?:^|[^0-9.])0(?:\.0+)?\s*(?:日|泊|kg|キロ|cm|名|人|頭|匹)/i.test(q))invalid=true;
 if(Object.values(numeric).some(v=>!Number.isFinite(v)||v<=0))invalid=true;
 if(invalid)hold('無効な数量（正の値を指定）');
 if(/空港以外|駅以外/.test(q))hold('施設の除外指定');
 if(/空港/.test(rest)&&!landmark&&!/空港以外/.test(q))hold('施設名が特定できない空港指定');
 // Restrict broad purpose pages to the requested actual service type.
 const subtype={};
 if(/セルフウォッシュ|自分で.{0,12}(?:犬|猫|ペット).{0,8}洗|自分で洗/.test(q))subtype['pet-groom']='selfWash';
 else if(/トリミング|スタッフ.{0,8}シャンプー/.test(q))subtype['pet-groom']='staffGroom';
 if(topic==='tire'&&/交換|脱着|取付|取り付け/.test(q))subtype.tire='tireWork';
 if(topic==='tire'&&/保管/.test(q)&&!(/交換|脱着|取付/.test(q)))subtype.tire='tireStore';
 // Common unhandled concrete tokens never silently disappear.
 if(/持ち?込|持参/.test(q)&&!/木材|タイヤ|アルコール|冷蔵|冷凍|荷物|靴|衣類|工具|写真|フィルム|ペット|犬|猫|データ|原稿/.test(q))hold('持込品の具体的条件');
 if(/\d+(?:\.\d+)?(?:kg|キロ|cm|mm|インチ|本|回|枚|頭|時間|円|分)/i.test(q)&&!['luggage','tool-rental','tire','wood','pet-hotel','print'].includes(topic))hold('数量・寸法・金額・時間の指定');
 if(/(?:予算|以内|以下|以上|限定|のみ|専用|未満|持病|妊娠|障害|アレルギー|深夜|24時間|営業時間外|子供|子ども|小学生|高校生|高齢者)/.test(q)&&!/18歳未満|24時間.*(?:常駐|スタッフ)|(?:kg|cm|歳)以内|初心者/.test(q))hold('その他の限定条件');
 if(/(?:ネット|オンライン|電話|web|事前)予約|完全予約制/i.test(q)&&!criteria.includes('firstOnline')&&!criteria.includes('noBooking'))hold('予約方法・事前受付');
 if(topics.length>1)hold('複数目的の組み合わせ・同時利用');
 if(ambiguousCity)hold('同名自治体の都道府県指定');
 if(geoConflict)hold('指定地域の不一致');
 if(unresolved.length)add(unknownKey);
 let brands=[];
 const brandAliases={'ヤマト':'ヤマト運輸','佐川':'佐川急便','アミーゴ':'ペットワールドアミーゴ'};
 for(const [a,b] of Object.entries(brandAliases)){if(rest.includes(normalize(a))){brands.push(b);rest=rest.replace(normalize(a),' ');break;}}
 for(const b of cfg.brands||[]){if(!brands.length&&rest.includes(normalize(b))){brands.push(b);rest=rest.replace(normalize(b),' ');break;}}
 // Preserve any meaningful clause not understood by the typed parser.
 // Only remove wording for conditions explicitly recognized above, plus
 // neutral grammar/filler. Never discard arbitrary leftover nouns.
 if(topic){
  let rem=rest;
  rem=rem.replace(/(?:で|に|から|まで|へ|の|を|が|は|も|と)?(?:借りられる|借りたい|利用したい|使いたい|預けたい|預ける|切ってもらえる|切ってもらいたい|加工したい|直したい|探したい|できる店|できる|したい|店を探す|同じ店舗|同じ店|店舗|条件)/g,' ');
  rem=rem.replace(/(?:道内|都内|府内|県内|市内|地域|周辺)/g,' ');
  const recognized={bring:/持[ち]?込(?:み|んで)?|持参|他店購入|自宅/g,free:/無料|タダ/g,freeEstimate:/無料|タダ|見積(?:り|もり)?|査定|相談/g,sameDay:/当日|即日|今日/g,sameDayComplete:/当日|即日|今日|仕上げ|完了|印刷/g,noBooking:/予約(?:なし|不要|せず)|予約しない|無予約/g,bookingRequired:/予約必須|予約必要|完全予約制|予約が必要/g,cat:/猫/g,catNight:/猫|一泊|1泊|宿泊|泊め/g,overnight:/犬|ペット|一泊|1泊|宿泊|泊め/g,largeDog:/大型犬|一泊|1泊|宿泊/g,age10:/10歳|小型犬|犬|一泊|1泊/g,firstOnline:/初めて|初回|新規|ネット|オンライン|web|予約/g,noTrial:/初めて|犬|預ける|試し預かり|事前練習|お試し|なし|無し|せず|不要/g,eightNights:/8泊|犬/g,medication:/投薬|服薬|薬を|薬が|必要|犬/g,staff24h:/24時間|スタッフ|職員|常駐/g,hotelDay:/日帰り|数時間|一時預かり/g,dispatch:/ホテル|宿泊先|配送/g,puncture:/自転車|パンク|修理|直し/g,heel:/靴|かかと|修理|直し/g,poster:/大判|ポスター|印刷/g,woodMaterial:/木材|加工|カット|切る/g,selfWorker:/自分で|セルフ|自ら/g,staffWorker:/スタッフ|店員|切ってもら/g,refrigerated:/冷蔵(?:品)?/g,frozen:/冷凍(?:品)?/g,alcohol:/アルコール|飲酒|持参/g,minorAlone:/18歳未満|未成年|一人|ひとり|単独|保護者なし|利用/g,beginner:/初心者/g,importCar:/輸入車/g,nonmember:/非会員|会員でなく|会員登録なし/g,foreignEligibility:/外国人|外国籍|国籍|国際免許|外国免許/g,halfFilm:/ハーフサイズ|フィルム/g,unvaccinated:/ワクチン未接種|予防接種(?:なし|無し|していない)|未接種|ワクチン(?:なし|無し)/g,catGroom:/猫/g};
  for(const c of criteria){if(recognized[c])rem=rem.replace(recognized[c],' ');}
  if(numeric.toolDays)rem=rem.replace(/\d+泊(?:\s*\d+日)?|\d+日(?:間)?/g,' ');
  if(numeric.luggageCm)rem=rem.replace(/3辺(?:合計|計)?\s*\d+(?:\.\d+)?\s*cm/g,' ');
  if(numeric.luggageKg)rem=rem.replace(/\d+(?:\.\d+)?\s*(?:kg|キロ)/g,' ');
  if(numeric.meetingSeats)rem=rem.replace(/\d+\s*(?:名|人).{0,5}(?:会議室|ミーティングルーム)/g,' ');
  if(topic==='tool-rental')rem=rem.replace(/工具|レンタル|貸出/g,' ');
  if(topic==='pet-hotel')rem=rem.replace(/犬|猫|ペットホテル|ペット|預けたい|預ける|預かり|一泊|1泊|宿泊/g,' ');
  rem=rem.replace(/(?:使う|利用|探す|希望|お願い|でき|借りる|加工|切って|直す|預け|直し|印刷|予約|配送)/g,' ').replace(/[\s、。・？！?！,]/g,'').replace(/^(?:で|に|の|を|が|は|も|と|へ|から|まで|たい|る|な|です|ます)*$/,'');
  if(rem.length>=2&&!unresolved.length)hold('未評価の表現：'+rem.slice(0,60));
 }
 if(unresolved.length)add(unknownKey);
 let tokens=[];if(!topic)tokens=rest.split(' ').map(x=>x.trim()).filter(Boolean);
 return {region,city,landmark,ambiguousCity,geoConflict,invalid,negation,topic,topics,criteria,unresolved,numeric,subtype,brands,tokens,original:q};
}
function optionMatchesSubtype(o,subtype){
 const v=String(o.label||'');
 if(!subtype)return true;
 if(subtype==='selfWash')return /セルフウォッシュ|セルフ.*洗浄|自分で.*洗/.test(v);
 if(subtype==='staffGroom')return /トリミング|ペットシャンプー/.test(v)&&!/セルフ/.test(v);
 if(subtype==='tireWork')return /交換|脱着|組み換え|取付|取り付け/.test(v)&&!/保管/.test(v);
 if(subtype==='tireStore')return /保管/.test(v);
 return true;
}
function withNumeric(o,p){
 const conditions={...o.conditions},conditionEvidence={...o.conditionEvidence};
 for(const [key,value] of Object.entries(p.numeric)){
  const c=key+':'+value,lim=o.limits?.[key];
  if(!lim){conditions[c]='unknown';continue;}
  conditions[c]=value<=lim.max?'yes':'no';
  if(conditions[c]==='yes')conditionEvidence[c]={value:lim.value,url:lim.url};
 }
 return {...o,conditions,conditionEvidence};
}
function unpackConfig(cfg){
 if(cfg.schema!=='expansion100-compact-1')return cfg;
 const pool=cfg.pool,unknowns=Object.fromEntries(cfg.conditionKeys.map(k=>[k,'unknown']));
 const states=i=>({...unknowns,...pool[i]});
 const evidence=i=>Object.fromEntries(Object.entries(pool[i]).map(([k,v])=>[k,pool[v]]));
 const option=a=>({label:pool[a[0]],path:pool[a[1]],conditions:states(a[2]),conditionEvidence:evidence(a[3]),limits:pool[a[4]],hint:pool[a[5]],source:pool[a[6]]});
 const topic=a=>({direct:!!a[1],labels:pool[a[2]],path:pool[a[3]],hint:pool[a[4]],source:pool[a[5]],conditions:states(a[6]),conditionEvidence:evidence(a[7]),options:a[8].map(option),menuLead:!!a[9]});
 const keys=['name','brand','address','prefecture','city','municipality','path','services','menu','reason'];
 const records=cfg.records.map(a=>({...Object.fromEntries(keys.map((k,i)=>[k,pool[a[i]]])),topics:Object.fromEntries(a[10].map(t=>[pool[t[0]],topic(t)]))}));
 const {pool:ignored,conditionKeys:ignored2,originalSchema,schema,...rest}=cfg;
 return {...rest,schema:originalSchema,records};
}
function search(query,cfg){
 cfg=unpackConfig(cfg);
 const p=parse(query,cfg);
 if(p.geoConflict||p.invalid)return {parsed:p,hits:[],excluded:0};
 const list=cfg.records.filter(r=>{
  if(p.region&&r.prefecture!==p.region)return false;
  if(p.city&&r.city!==p.city&&r.municipality!==p.city)return false;
  if(p.landmark&&!normalize(r.name+' '+r.address).includes(normalize(p.landmark)))return false;
  if(/空港以外/.test(p.original)&&/空港/.test(r.name+' '+r.address))return false;
  if(/駅以外/.test(p.original)&&/駅/.test(r.name+' '+r.address))return false;
  if(p.brands.length&&!p.brands.some(b=>normalize(r.brand).includes(normalize(b))))return false;
  if(p.topics.some(k=>!r.topics[k]))return false;
  const hay=normalize([r.name,r.brand,r.address,...r.services,...r.menu].join(' '));
  if(p.tokens.some(t=>!hay.includes(t)))return false;
  return true;
 });
 let excluded=0;const hits=[];
 for(const r of list){
  let t=p.topic?r.topics[p.topic]:null,rank=2,extra=[];
  if(p.topics.length>1){
   // Same-location intersection: multiple separate service records, not
   // automatic evidence of joint fulfillment or one combined transaction.
   const choices=p.topics.map(k=>({k,t:r.topics[k],options:(r.topics[k].options||[]).filter(o=>optionMatchesSubtype(o,p.subtype[k]))}));
   if(choices.some(x=>x.t.direct&&x.t.options?.length&&!x.options.length)){excluded++;continue}
   if(choices.every(x=>x.options.length)){
    rank=1;const first=choices[0].options[0];t={...choices[0].t,...first};
    extra=choices.slice(1).map(x=>x.options[0]);
   }
  }else if(t&&t.direct){
    const raw=t.options||[],opts=raw.filter(o=>optionMatchesSubtype(o,p.subtype[p.topic])).map(o=>withNumeric(o,p));
    if(raw.length&&!opts.length){excluded++;continue;}
    const possible=opts.filter(o=>p.negation||!p.criteria.some(c=>o.conditions[c]==='no'));
    const match=possible.find(o=>p.criteria.every(c=>o.conditions[c]==='yes'));
    if(!p.negation&&p.criteria.length&&opts.length&&!possible.length){excluded++;continue;}
    if(match&&!p.unresolved.length){rank=0;t={...t,...match};}
    else if(possible.length){rank=1;t={...t,...possible[0]};}
    else rank=2;
  }
  hits.push({r,t,rank,criteria:p.criteria,extra});
 }
 hits.sort((a,b)=>a.rank-b.rank||a.r.brand.localeCompare(b.r.brand,'ja')||a.r.name.localeCompare(b.r.name,'ja'));
 return {parsed:p,hits,excluded};
}
if(typeof module!=='undefined'&&module.exports){module.exports={parse,search,unpackConfig};return}
const doc=root.document;const form=doc.getElementById('exp100-search-form');if(!form)return;
const input=doc.getElementById('exp100-q'),list=doc.getElementById('exp100-results'),status=doc.getElementById('exp100-search-status'),prev=doc.getElementById('exp100-prev'),next=doc.getElementById('exp100-next');
const regionSelect=doc.getElementById('exp100-region'),purposeSelect=doc.getElementById('exp100-purpose');
let promise,current=null,offset=0,seq=0;
function render(){
 const sources=doc.getElementById('result-sources'),refs=new Map();
 if(sources){sources.replaceChildren();sources.hidden=true}
 list.replaceChildren();if(!current)return;
 for(const h of current.hits.slice(offset,offset+20)){
  const r=h.r,t=h.t,li=doc.createElement('li'),a=doc.createElement('a'),p=doc.createElement('p'),b=doc.createElement('strong');
  a.href=t&&t.path?t.path:r.path;a.textContent=normalize(r.name).startsWith(normalize(r.brand))?r.name:r.brand+' '+r.name;
  b.textContent=h.rank===0?(h.criteria.length?'指定条件の根拠あり（利用前確認）':'サービスの個店根拠あり（利用条件は別）'):h.rank===1?'対象サービスの根拠あり・指定条件は要確認':'店舗案内からの調査候補';
  if(!t)b.textContent='店舗・サービス名称の一致';
  p.textContent=r.address+'｜'+r.reason;
  li.append(a,doc.createElement('br'),b,p);
  const guide=current.guideMap?.[r.path.split('#')[0]];if(guide){const g=doc.createElement('a');g.href=guide.target;g.textContent='条件比較：'+guide.title;li.append(g,doc.createElement('br'));}
  if(t&&t.hint){const evid=h.criteria.map(c=>t.conditionEvidence?.[c]).filter(Boolean);
   const visible=evid.length?evid:[{value:t.hint,url:t.source}];
   for(const item of visible){const detail=doc.createElement('p');detail.textContent=item.value;
   if(item.url && sources){
    if(!refs.has(item.url)){
     const id='検索'+(refs.size+1),src=doc.createElement('a'),line=doc.createElement('p');
     refs.set(item.url,id);src.href=item.url;src.rel='nofollow';
     src.textContent='['+id+'] '+a.textContent+'の参照元';line.append(src);sources.append(line);sources.hidden=false;
    }
    const mark=doc.createElement('sup');mark.textContent='['+refs.get(item.url)+']';detail.append(mark);
   }
   li.append(detail);}
  }
  for(const option of h.extra||[]){const a=doc.createElement('a');a.href=option.path;a.textContent='別の指定サービス：'+option.label;li.append(a,doc.createElement('br'));}
  list.append(li);
 }
 const n=current.hits.length;let header=n?n+'件の調査候補（'+(offset+1)+'〜'+Math.min(offset+20,n)+'件）':'掲載範囲内で一致する調査候補なし。利用不可を意味しません。';
 if(current.excluded)header+='｜明示された条件不一致 '+current.excluded+'件を除外';
 if(current.parsed.invalid)header+='｜数量が不正です。正の値を入力してください。';
 if(current.parsed.geoConflict)header+='｜複数・矛盾した地域指定を分けてください。';
 if(current.parsed.criteria.length)header+='｜指定条件は根拠のある範囲のみ表示。予約成立や当日可否は保証しません。';
 if(current.parsed.unresolved.length)header+='｜個別確認が必要：'+current.parsed.unresolved.join('、');
 if(current.parsed.ambiguousCity)header+='｜同名自治体：'+current.parsed.ambiguousCity.join('・')+'。都道府県を指定できます。';
 status.textContent=header;prev.disabled=offset===0;next.disabled=offset+20>=n;
}
form.addEventListener('submit',async e=>{
 e.preventDefault();let q=normalize(input.value);const region=regionSelect?.value,purpose=purposeSelect?.value;
 const request=++seq;status.textContent='検索中…';
 try{
  if(!promise)promise=root.fetch('data/expansion100-search-compact.json').then(r=>{if(!r.ok)throw Error('fetch');return r.json()}).then(unpackConfig).catch(err=>{promise=null;throw err});
  const cfg=await promise;if(seq!==request)return;
  if(region)q=region+' '+q;
  if(purpose)q=cfg.topics[purpose].aliases[0]+' '+q;
  if(!q){status.textContent='店舗名、地域または目的を指定してください。';return;}
  current=search(q,cfg);current.guideMap=cfg.guideMap||{};offset=0;render();
 }catch(err){status.textContent='一覧の取得に失敗しました。下の目的・ブランド一覧から選択できます。';}
});
const unified=doc.getElementById('facility-search-form');
if(unified){unified.addEventListener('submit',()=>{input.value=doc.getElementById('facility-query').value; if(regionSelect)regionSelect.value='';if(purposeSelect)purposeSelect.value='';form.dispatchEvent(new Event('submit',{cancelable:true}));});}
const initial=new URLSearchParams(root.location.hash.slice(1)).get('q')||new URLSearchParams(root.location.search).get('q');
if(initial){input.value=initial;form.dispatchEvent(new Event('submit',{cancelable:true}));}
prev.addEventListener('click',()=>{offset=Math.max(0,offset-20);render()});
next.addEventListener('click',()=>{if(current&&offset+20<current.hits.length){offset+=20;render()}});
})(typeof window!=='undefined'?window:globalThis);

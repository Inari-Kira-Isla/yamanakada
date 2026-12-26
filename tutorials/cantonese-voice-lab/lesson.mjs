// Original fictional text-only exercise. No real TTS, ASR, media or API.
const examples=Object.freeze([
 {id:'mix',label:'兩種讀音',subtitle:'我行路去銀行。',lines:[{text:'行路',target:'行',reading:'haang4',sense:'步行'},{text:'銀行',target:'行',reading:'hong4',sense:'金融機構'}]},
 {id:'long',label:'最長詞先',subtitle:'銀行家行路去公園。',lines:[{text:'銀行家',target:'行',reading:'hong4',sense:'金融從業者'},{text:'行路',target:'行',reading:'haang4',sense:'步行'}]},
 {id:'unknown',label:'未知語境',subtitle:'今日行程有變。',lines:[]}
]);
export const EXAMPLES=examples;
export const RULES=Object.freeze([
 {text:'銀行',target:'行',reading:'hong4',sense:'金融機構'},
 {text:'行路',target:'行',reading:'haang4',sense:'步行'},
 {text:'銀行家',target:'行',reading:'hong4',sense:'金融從業者'}
]);
export function resolve(exampleId,mapState='ready'){
 const e=examples.find(x=>x.id===exampleId);
 if(!e)return {state:'HOLD',reason:'不存在的練習'};
 if(mapState!=='ready')return {state:'HOLD',reason:'未能確認字庫版本或完整性',subtitle:e.subtitle,hints:[],notes:null};
 const hits=[],unresolved=[],rules=[...RULES].sort((a,b)=>b.text.length-a.text.length||a.text.localeCompare(b.text));
 for(let i=0;i<e.subtitle.length;){
  const hit=rules.find(r=>e.subtitle.startsWith(r.text,i));
  if(hit){hits.push({...hit,offset:i});i+=hit.text.length;continue;}
  if(e.subtitle[i]==='行')unresolved.push(i);
  i++;
 }
 return {state:unresolved.length?'HOLD':'CANDIDATE',reason:unresolved.length?'未知語境，請先審詞':'詞組候選已辨識，仍需實聽',subtitle:e.subtitle,hints:hits,unresolved,notes:hits.map(x=>({start:x.offset,length:x.text.length,target:x.target,jyutping:x.reading}))};
}
export function audit({example='mix',mapState='ready',window=6000,head=200,tail=300,original=5000,rate=1,measured=5000,asr='match',ear='notchecked'}={}){
 const d=resolve(example,mapState);
 const nums=[window,head,tail,original,rate,measured];
 if(!nums.every(Number.isFinite)||window<=0||head<0||tail<0||original<=0||rate<=0||measured<=0||window-head-tail<=0)return {state:'HOLD',reason:'時槽或數值無效',dict:d};
 const usable=window-head-tail,estimated=original/rate,required=original/usable;
 const checks={
  dictionary:d.state==='CANDIDATE',
  rate:rate>=1&&rate<=1.15,
  length:measured<=usable,
  asr:asr==='match',
  ear:ear==='scenario-pass'
 };
 let failed=Object.keys(checks).filter(k=>!checks[k]);
 return {state:failed.length?'HOLD':'SIMULATION_PASS_ONLY',dict:d,checks,failed,usable,estimated,required,measured,remaining:usable-measured};
}

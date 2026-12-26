// Newly authored fictional editorial teaching model. No media or decoder.
const A={asset:"PAPER-RED",version:1};const B={asset:"PAPER-BLUE",version:1};
const cue=(media,from,to,source,rate=1)=>({media,from,to,source,rate});
export const earlier=[cue(A,0,4000,1000),cue(B,4000,6000,0)];
export const revised=[cue(A,6000,8000,1000,2),cue(B,8000,10000,0)];
const validID=m=>m&&typeof m.asset==='string'&&m.asset.trim()&&Number.isSafeInteger(m.version)&&m.version>0;
const validCue=c=>c&&[c.from,c.to,c.source,c.rate].every(Number.isSafeInteger)&&c.from>=0&&c.to>c.from&&c.source>=0&&c.rate>0;
function project(c,t){const ms=c.source+(t-c.from)*c.rate;return Number.isSafeInteger(ms)?ms:null}
export function locate(list,t){
 if(!Array.isArray(list)||!Number.isSafeInteger(t)||list.some(c=>!validCue(c)))return {status:'invalid'};
 const active=list.filter(c=>c.from<=t&&t<c.to);
 if(active.length!==1)return {status:active.length===0?'gap':'ambiguous'};
 const c=active[0];
 if(!validID(c.media))return {status:'missing-identity'};
 const ms=project(c,t);
 if(ms===null)return {status:'invalid'};
 return {status:'candidate-time',asset:c.media.asset,version:c.media.version,sourceMs:ms,decodedPtsVerified:false};
}
export function compare(a,b,timeA,timeB){
 const x=locate(a,timeA),y=locate(b,timeB);
 if(x.status!=='candidate-time'||y.status!=='candidate-time')return {status:'HOLD',left:x.status,right:y.status,decodedPtsVerified:false};
 return {status:x.asset===y.asset&&x.version===y.version&&x.sourceMs===y.sourceMs?'candidate-aligned':'different',left:x.sourceMs,right:y.sourceMs,decodedPtsVerified:false};
}
export const scenarios=[
 {name:'移動及2倍速：候選同源時間',a:earlier,b:revised,t1:2000,t2:7000,expect:'candidate-aligned'},
 {name:'兩個來源皆未提供ID',a:[cue({},0,4000,1000)],b:[cue({},6000,8000,1000,2)],t1:2000,t2:7000,expect:'HOLD'},
 {name:'重疊：紅紙與藍紙同時佔時段',a:[...earlier,cue(B,1000,3000,0)],b:revised,t1:2000,t2:7000,expect:'HOLD'},
 {name:'同毫秒，不同素材',a:earlier,b:[cue(B,6000,8000,1000,2)],t1:2000,t2:7000,expect:'different'},
 {name:'同ID但不同素材版本',a:earlier,b:[cue({...A,version:2},6000,8000,1000,2)],t1:2000,t2:7000,expect:'different'},
 {name:'半開區間末端：8000ms已轉入藍紙',a:earlier,b:revised,t1:2000,t2:8000,expect:'different'}
];

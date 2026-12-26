// Original fictitious integer times and packet labels. No actual media or FFmpeg process.
export const SCENES=Object.freeze([
 {id:'A',kind:'普通',text:'紙船滑過藍色水面。',ms:2800,voice:1550,rmsDb:-18,peakDb:-4},
 {id:'B',kind:'普通',text:'一陣微風吹開波紋。',ms:3100,voice:1800,rmsDb:-19,peakDb:-5},
 {id:'C',kind:'轉折',text:'忽然，紙船轉向。',ms:3300,voice:1720,rmsDb:-17,peakDb:-3},
 {id:'D',kind:'普通',text:'它沿着石岸向前。',ms:3000,voice:1900,rmsDb:-20,peakDb:-6},
 {id:'E',kind:'結尾',text:'停在一片安靜的光中。',ms:3500,voice:2050,rmsDb:-21,peakDb:-7}
]);
export function makePlan({normal=500,turn=900,ending=1100,policy='semantic',uniform=500,peakOverride=null}={}){
 const ns=[normal,turn,ending,uniform];
 if(!ns.every(x=>Number.isInteger(x)&&x>=0)||!['semantic','uniform'].includes(policy))return {state:'HOLD',reason:'invalid pause'};
 let old=0,next=0;
 const scene=SCENES.map(s=>{
  const pause=policy==='uniform'?uniform:s.kind==='轉折'?turn:s.kind==='結尾'?ending:normal;
  const newMs=s.voice+pause+150;
  const x={...s,oldStart:old,oldEnd:old+s.ms,newStart:next,newEnd:next+newMs,pause,newMs,voiceStart:next+150,voiceEnd:next+150+s.voice,subtitleStart:next+50,subtitleEnd:next+newMs-50,speed:s.ms/newMs,cps:s.text.replace(/[，。]/g,'').length/((newMs-100)/1000),peakDb:peakOverride===null?s.peakDb:peakOverride};
  old+=s.ms;next+=newMs;return x;
 });
 return {state:'CANDIDATE',scene,oldMs:old,newMs:next,savedMs:old-next};
}
export function mapTime(t,plan){
 if(!Number.isFinite(t)||!plan?.scene?.length)throw new Error('invalid mapping');
 // Locally extend first/last slope for hypothetical DTS outside presentation range.
 const s=plan.scene.find(s=>t>=s.oldStart&&t<s.oldEnd)||(t<0?plan.scene[0]:plan.scene.at(-1));
 return Math.round(s.newStart+(t-s.oldStart)*(s.newEnd-s.newStart)/(s.oldEnd-s.oldStart));
}
export function packets(plan,{fault='none'}={}){
 const src=[];
 for(const s of plan.scene){
  // decode order I P B B; separate PTS ordering. Fixed marks stand for hypothetical payload hashes only.
  const d=[0,100,200,300],p=[200,500,300,400];
  for(let i=0;i<4;i++)src.push({id:s.id+i,mark:'payload-'+s.id+i,pts:s.oldStart+p[i],dts:s.oldStart+d[i]});
 }
 let out=src.map(p=>({...p,pts:mapTime(p.pts,plan),dts:mapTime(p.dts,plan)}));
 if(fault==='drop')out=out.slice(0,-1);
 if(fault==='collision')out[2].dts=out[1].dts;
 if(fault==='collapse')out=out.map(p=>({...p,pts:p.dts}));
 if(fault==='changed')out[0].mark='altered-demo-mark';
 return {src,out,same:src.length===out.length&&src.every((p,i)=>p.id===out[i].id&&p.mark===out[i].mark),
 strictDts:out.every((p,i)=>i===0||p.dts>out[i-1].dts),
 exact:src.length===out.length&&src.every((p,i)=>mapTime(p.pts,plan)===out[i].pts&&mapTime(p.dts,plan)===out[i].dts),
 order:out.every(p=>p.pts>=p.dts)&&src.length===out.length&&src.slice().sort((a,b)=>a.pts-b.pts).every((p,i)=>p.id===out.slice().sort((a,b)=>a.pts-b.pts)[i].id)};
}
export function audit(cfg={}){
 const plan=makePlan(cfg);if(plan.state==='HOLD')return {...plan,failed:['invalid']};
 const pkt=packets(plan,cfg);
 const checks={
  pause:plan.scene.every(s=>s.kind==='普通'?s.pause>=300&&s.pause<=850:s.kind==='轉折'?s.pause>=800:s.pause>=1000),
  lowEnergy:cfg.rmsEvidence==='verified-sim',
  voice:cfg.voice==='unchanged-sim',
  time:plan.scene.every((s,i)=>s.newMs>0&&s.speed<=1.6&&s.voiceEnd<=s.newEnd&&s.subtitleEnd>s.subtitleStart&&s.voiceStart>=s.subtitleStart&&s.voiceEnd<=s.subtitleEnd&&(i===0||s.newStart===plan.scene[i-1].newEnd)),
  subtitle:plan.scene.every((s,i)=>s.cps<=7&&(i===0||plan.scene[i-1].subtitleEnd<=s.subtitleStart)),
  peak:plan.scene.every(s=>Number.isFinite(s.peakDb)&&s.peakDb<=-1),
  packet:pkt.same&&pkt.strictDts&&pkt.exact&&pkt.order,
  ear:cfg.ear==='checked-sim'
 };
 const failed=Object.keys(checks).filter(k=>!checks[k]);
 return {state:failed.length?'HOLD':'SIMULATION_PASS_ONLY',plan,pkt,checks,failed};
}

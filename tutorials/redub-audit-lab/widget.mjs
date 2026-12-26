import {slotPlan,timeReadback,streamEvidence,backgroundGate,levelPlan,examples,sampleHashA,sampleHashB} from './lesson.mjs';
const $=id=>document.getElementById(id);
const num=id=>Number($(id).value);
const bool=id=>$(id).checked;
function build(){
 const data={slotMs:num('slot'),voiceMs:num('voice'),leadMs:200,tailMs:200,renderedMs:num('rendered')},plan=slotPlan(data),readback=timeReadback(data);
 const kind=$('background').value,hearing=bool('ear'),gate=backgroundGate({kind,referenceUsable:bool('ref'),asrOverlap:num('asr'),vadSpeechMs:num('vad'),earReview:hearing});
 let h=$('hash').value;
 const video=streamEvidence({originalHash:sampleHashA,outputHash:h==='same'||h==='duration'?sampleHashA:h==='different'?sampleHashB:undefined,originalFrames:120,outputFrames:h==='duration'?119:120,originalMs:5000,outputMs:h==='duration'?4999:5000});
 const levels=levelPlan({voiceRms:num('voiceRms'),backgroundRms:num('bgRms'),voicePeak:num('voicePeak'),backgroundPeak:num('bgPeak')});
 for(const id of ['slot','voice','rendered','asr','vad','voiceRms','bgRms','voicePeak','bgPeak'])$(id+'Value').textContent=$(id).value;
 const slotBase=Math.max(data.slotMs,data.voiceMs,data.renderedMs,1);
 $('slotBar').style.width=(data.slotMs/slotBase*100)+'%';
 $('voiceBar').style.width=(data.voiceMs/slotBase*100)+'%';
 $('readbar').style.width=(data.renderedMs/slotBase*100)+'%';
 function renderLine(out,title,v){const row=document.createElement('div'),b=document.createElement('strong'),p=document.createElement('span');b.textContent=title+': ';p.textContent=v;row.append(b,p);out.append(row)}
 const out=$('result');out.replaceChildren();
 renderLine(out,'時槽',plan.reason?plan.status+' '+plan.reason:plan.status+' · 可用 '+plan.availableMs+'ms · 需要速度 '+plan.plannedRate.toFixed(3)+'×');
 renderLine(out,'模擬讀回',readback.status+' · 剩餘 '+(readback.remainingMs??'—')+'ms');renderLine(out,'影像封包',video.status);renderLine(out,'背景來源',gate.status+(gate.reason?' · '+gate.reason:''));renderLine(out,'電平',levels.status+' · 差 '+(levels.relativeDb??'—')+'dB · 峰值上限 '+(levels.conservativePeak?.toFixed(2)??'—'));
 renderLine(out,'正式媒體','未驗：本頁沒有影片、音檔、解碼器或實際雜湊讀回。');
}
for(const e of document.querySelectorAll('#redubLab input,#redubLab select'))e.addEventListener('input',build);
for(const btn of document.querySelectorAll('[data-example]')) btn.addEventListener('click',()=>{const ex=examples[btn.dataset.example];$('slot').value=ex.slotMs;$('voice').value=ex.voiceMs;$('rendered').value=ex.renderedMs;build()});
build();

import {EXAMPLES,audit} from './lesson.mjs';
const $=id=>document.getElementById(id);
const inputs=['scenario','dictionary','window','original','rate','measured','asr','ear'];
function refresh(){
 const cfg={example:$('scenario').value,mapState:$('dictionary').value,window:+$('window').value,original:+$('original').value,rate:+$('rate').value,measured:+$('measured').value,asr:$('asr').value,ear:$('ear').value};
 const a=audit(cfg);
 for(const id of ['window','original','rate','measured'])$(id+'Val').textContent=$(id).value;
 $('subtitle').textContent=a.dict.subtitle||'—';
 $('hints').textContent=a.dict.hints?.length?a.dict.hints.map(h=>h.text+'｜'+h.target+' '+h.reading+'｜'+h.sense).join('；'):'—';
 $('dictreason').textContent=a.dict.reason;
 $('status').textContent=a.state==='SIMULATION_PASS_ONLY'?'模擬條件齊全（不是音訊驗收）':'HOLD｜'+(a.failed||[]).map(k=>({dictionary:'詞庫／語境',rate:'語速練習上限',length:'實測時槽',asr:'ASR疑點',ear:'人耳確認'}[k])).join('、');
 $('available').textContent=a.usable+' ms';$('estimate').textContent=Math.round(a.estimated)+' ms';$('remaining').textContent=a.remaining+' ms';
 $('slotBar').style.width='100%';$('voiceBar').style.width=Math.min(100,cfg.measured/cfg.window*100)+'%';
 $('voiceBar').classList.toggle('overflow',a.remaining<0);
}
inputs.forEach(id=>$(id).addEventListener('input',refresh));
$('reset').addEventListener('click',()=>{for(const [k,v] of Object.entries({scenario:'mix',dictionary:'ready',window:6000,original:5000,rate:1,measured:5000,asr:'match',ear:'notchecked'}))$(k).value=v;refresh()});
refresh();

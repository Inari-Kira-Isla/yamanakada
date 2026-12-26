import {audit} from './lesson.mjs';
const $=id=>document.getElementById(id);
const controls=['policy','normal','turn','ending','uniform','fault','rmsEvidence','voice','ear','peak'];
function refresh(){
 const c={policy:$('policy').value,normal:+$('normal').value,turn:+$('turn').value,ending:+$('ending').value,uniform:+$('uniform').value,fault:$('fault').value,rmsEvidence:$('rmsEvidence').value,voice:$('voice').value,ear:$('ear').value,peakOverride:$('peak').value==='clipping'?0:null};
 const a=audit(c);
 for(const k of ['normal','turn','ending','uniform'])$(k+'Value').textContent=$(k).value;
 const p=a.plan;
 $('summary').textContent=p?('原 '+p.oldMs+' ms → 新 '+p.newMs+' ms；差額 '+p.savedMs+' ms'):'無有效時槽';
 $('status').textContent=a.state==='SIMULATION_PASS_ONLY'?'模擬條件齊全，非真實媒體驗收':'HOLD｜'+a.failed.map(x=>({pause:'語義停頓',lowEnergy:'低能段證據',voice:'完整音稿',time:'時間戳或畫面倍率',subtitle:'字幕閱讀／交疊',peak:'峰值',packet:'原包或順序',ear:'待耳聽',invalid:'無效參數'}[x])).join('、');
 if(!p)return;
 $('scenes').replaceChildren(...p.scene.map(s=>{
  let li=document.createElement('li'),t=document.createElement('strong'),bar=document.createElement('div'),v=document.createElement('span'),q=document.createElement('p');
  t.textContent=s.id+'｜'+s.kind+'｜'+s.text;
  bar.className='pace-bar';bar.style.width=Math.min(100,s.newMs/5000*100)+'%';
  v.style.width=(s.voice/s.newMs*100)+'%';bar.append(v);
  q.textContent=s.newStart+'–'+s.newEnd+' ms；旁白 '+s.voice+'ms + 句尾 '+s.pause+'ms；字幕 '+s.cps.toFixed(1)+'字/s；畫面 '+s.speed.toFixed(2)+'x；RMS '+s.rmsDb+'dBFS；峰 '+s.peakDb+'dBFS';
  li.append(t,bar,q);return li;
 }));
 $('packetInfo').textContent='虛構包 '+a.pkt.out.length+'/'+a.pkt.src.length+'；DTS嚴格遞增 '+a.pkt.strictDts+'；PTS/DTS 精確映射 '+a.pkt.exact+'；顯示順序 '+a.pkt.order+'；標記相同 '+a.pkt.same;
 $('packetRows').textContent=a.pkt.src.slice(0,4).map((s,i)=>{const q=a.pkt.out[i];return s.id+'：('+s.dts+', '+s.pts+') → '+(q?'('+q.dts+', '+q.pts+')':'缺失')}).join('\n');
}
controls.forEach(k=>$(k).addEventListener('input',refresh));
$('reset').addEventListener('click',()=>{for(const [k,v] of Object.entries({policy:'semantic',normal:500,turn:900,ending:1100,uniform:500,fault:'none',rmsEvidence:'unverified',voice:'unchanged-sim',ear:'unchecked',peak:'safe'}))$(k).value=v;refresh()});
refresh();

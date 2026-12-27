/* Optional enhancement: all curriculum is server-rendered; no network or login. */
(()=>{'use strict';const root=document.getElementById('learning-paths');if(!root)return;
const key='smartrealm-public-learning-plan-v1';const els=[...root.querySelectorAll('.sr-milestone')];const byId=new Map(els.map(x=>[x.id,x]));const activeTrack=new Map([...root.querySelectorAll('.sr-path-track')].map(x=>[x.dataset.track,x]));const controls=[...root.querySelectorAll('[data-role-link]')];const status=root.querySelector('#sr-path-progress');const next=root.querySelector('#sr-next');const showAll=root.querySelector('#sr-show-all');const level=root.querySelector('#sr-level');const state={checks:{},track:'all',level:'all'};let storage=true, canWrite=true;
try{let saved=JSON.parse(localStorage.getItem(key)||'{}');if(saved&&typeof saved==='object'&&!Array.isArray(saved)){if(saved.checks&&typeof saved.checks==='object'){for(const [id, arr] of Object.entries(saved.checks)){if(byId.has(id)&&Array.isArray(arr)){const count=byId.get(id).querySelectorAll('[data-check]').length;state.checks[id]=Array.from(new Set(arr.filter(n=>Number.isInteger(n)&&n>=0&&n<count)))}}}if(saved.track==='all'||activeTrack.has(saved.track))state.track=saved.track;if(['all','beginner','intermediate','professional'].includes(saved.level))state.level=saved.level}else throw Error('unsupported storage')}catch(e){storage=false;canWrite=false}
const persist=()=>{try{if(!canWrite)throw Error('storage unreadable');localStorage.setItem(key,JSON.stringify(state));storage=true}catch(e){storage=false}};
const ownComplete=e=>(state.checks[e.id]||[]).length===e.querySelectorAll('[data-check]').length;
const complete=(e,seen=new Set())=>{if(seen.has(e.id))return false;const ns=new Set(seen);ns.add(e.id);return ownComplete(e)&&prereqReady(e,ns)};
const prereqReady=(e,seen=new Set())=>(e.dataset.requires||'').split(',').filter(Boolean).every(id=>byId.has(id)&&complete(byId.get(id),seen));
function chooseTrack(track,scroll){if(track!=='all'&&!activeTrack.has(track))return;state.track=track;for(const [id,el] of activeTrack)el.hidden=track!=='all'&&track!==id;for(const a of controls)a.setAttribute('aria-current',String(a.dataset.roleLink===track));showAll.hidden=track==='all'&&state.level==='all';persist();refresh();if(scroll&&track!=='all')activeTrack.get(track).scrollIntoView({block:'start',behavior:'instant'})}
function refresh(){showAll.hidden=state.track==='all'&&state.level==='all';let shown=els.filter(e=>(state.track==='all'||e.dataset.track===state.track)&&(state.level==='all'||e.dataset.level===state.level));for(const e of els)e.hidden=!shown.includes(e);for(const e of els){const ready=prereqReady(e);const done=ready&&ownComplete(e);const stage=e.querySelector('.sr-stage');stage.classList.toggle('ready',ready&&!done);stage.classList.toggle('done',done);stage.textContent=done?'已完成自查':ready?'可開始自查':'先完成上一階段自查（仍可閱讀教材）';for(const cb of e.querySelectorAll('[data-check]')){cb.checked=(state.checks[e.id]||[]).includes(Number(cb.dataset.check));cb.disabled=!ready}}
const finished=shown.filter(e=>complete(e)).length;status.textContent=`自查進度 ${finished} / ${shown.length} 個練習${storage?' · 同一瀏覽器記錄':' · 本機記錄未能保存'}`;const n=shown.find(e=>prereqReady(e)&&!complete(e));if(n){next.href='#'+n.id;next.textContent='繼續：'+n.querySelector('h4').textContent;next.hidden=false}else {next.href='#learning-paths';next.textContent=finished===shown.length?'挑選另一條路線或覆核成果':'先完成前置練習（顯示全部難度）';next.hidden=false;}}
for(const e of els)for(const cb of e.querySelectorAll('[data-check]'))cb.addEventListener('change',()=>{if(!prereqReady(e)){cb.checked=false;refresh();return}const current=new Set(state.checks[e.id]||[]);let v=Number(cb.dataset.check);if(cb.checked)current.add(v);else current.delete(v);state.checks[e.id]=[...current].sort((a,b)=>a-b);persist();refresh()});
for(const a of controls)a.addEventListener('click',e=>{e.preventDefault();chooseTrack(a.dataset.roleLink,true);history.replaceState(null,'','#track-'+a.dataset.roleLink)});level.addEventListener('change',()=>{state.level=level.value;persist();refresh()});showAll.addEventListener('click',()=>{state.level='all';level.value='all';chooseTrack('all',false);history.replaceState(null,'','#learning-paths')});
next.addEventListener('click',()=>{const e=byId.get(next.hash.slice(1));if(e)e.querySelector('details').open=true;else{state.level='all';level.value='all';chooseTrack('all',false)}});
// Optional level recommendation: answers stay ephemeral and never modify state.checks.
const assess=root.querySelector('#sr-assessment'),form=root.querySelector('#sr-assess-form'),result=root.querySelector('#sr-assess-result'),apply=root.querySelector('#sr-assess-apply');
let suggested=null;
const clearSuggestion=()=>{suggested=null;result.textContent='';apply.disabled=true};
assess.hidden=false;
form.addEventListener('change',clearSuggestion);
form.addEventListener('reset',clearSuggestion);
form.addEventListener('submit',e=>{e.preventDefault();const answers=['sr-q1','sr-q2','sr-q3'].map(name=>form.querySelector('input[name="'+name+'"]:checked')?.value);if(answers.some(a=>!a)){clearSuggestion();result.textContent='請先回答全部三題。';return}const [a,b,c]=answers;suggested=a==='yes'&&b==='yes'?(c==='yes'?'professional':'intermediate'):'beginner';const recommendations={beginner:'初級：先建立目標、實作及驗收的基本方法。',intermediate:'中級：你已有基礎，可練習組合技巧與修正。',professional:'專業：可嘗試完整交付與可重現的工作流程。'};result.textContent='建議 '+recommendations[suggested]+' 只是自評建議，不會跳過前置驗收。';apply.disabled=false});
apply.addEventListener('click',()=>{if(!suggested)return;state.level=suggested;level.value=suggested;persist();refresh();level.focus();});
// Search is independent of the saved learning plan. Only opening an exercise changes the visible route.
function installIndexSearch() {
  const panel=root.querySelector('#sr-index-search'),form=root.querySelector('#sr-index-form'),input=root.querySelector('#sr-index-query'),clear=root.querySelector('#sr-index-clear'),out=root.querySelector('#sr-index-status'),list=root.querySelector('#sr-index-results');
  if(!panel||!form||!input||!clear||!out||!list)return;
  const normalise=v=>String(v??'').normalize('NFKC').toLowerCase().replace(/[\u2010-\u2015\u2212]/g,'-').replace(/\s+/g,' ').trim();
  const labels={beginner:'初級',intermediate:'中級',professional:'專業'};
  const records=[
    ...els.map(e=>({id:e.id,track:e.dataset.track,level:e.dataset.level,title:e.querySelector('h4').textContent,kind:'練習',href:'#'+e.id,body:e.textContent})),
    ...[...document.querySelectorAll('a.tcard')].map(e=>({id:'',title:e.querySelector('h3').textContent,kind:'教學',href:e.getAttribute('href'),body:e.textContent}))
  ].map((r,index)=>({...r,index,search:normalise([r.id,r.title,r.track,r.level,labels[r.level],r.kind,r.body,r.href].filter(Boolean).join(' '))}));
  let composing=false;
  function openExercise(r,ev) {
    if(ev.defaultPrevented||ev.button!==0||ev.metaKey||ev.ctrlKey||ev.shiftKey||ev.altKey)return;
    const target=byId.get(r.id);if(!target)return;
    ev.preventDefault();state.level='all';level.value='all';chooseTrack(r.track,false);
    history.pushState(null,'','#'+r.id);
    target.querySelector('details').open=true;
    const heading=target.querySelector('h4');heading.tabIndex=-1;
    target.scrollIntoView({block:'start',behavior:'instant'});
    heading.focus({preventScroll:true});
  }
  function renderSearch() {
    const q=normalise(input.value);list.replaceChildren();
    if(!q){out.textContent='輸入關鍵詞或編號，搜尋全部學習方向。';return;}
    const terms=q.split(' ').filter(Boolean);
    const rank=r=>normalise(r.id)===q?0:normalise(r.title)===q?1:normalise(r.title).includes(q)?2:3;
    const matches=records.filter(r=>terms.every(term=>r.search.includes(term))).sort((a,b)=>rank(a)-rank(b)||a.index-b.index);
    out.textContent=matches.length?'找到 '+matches.length+' 筆（教學及練習分開列出）':'沒有符合的教學或練習。請試試其他關鍵詞。';
    for(const r of matches){
      const li=document.createElement('li'),a=document.createElement('a'),small=document.createElement('small');
      a.href=r.href;a.textContent=r.title;small.textContent=[r.kind,r.id,labels[r.level]].filter(Boolean).join(' · ');
      a.append(small);li.append(a);list.append(li);
      if(r.id)a.addEventListener('click',ev=>openExercise(r,ev));
    }
  }
  input.addEventListener('compositionstart',()=>{composing=true;});
  input.addEventListener('compositionend',()=>{composing=false;renderSearch();});
  input.addEventListener('input',()=>{if(!composing)renderSearch();});
  input.addEventListener('search',()=>{if(!composing)renderSearch();});
  form.addEventListener('submit',ev=>{ev.preventDefault();if(!composing)renderSearch();});
  clear.addEventListener('click',()=>{input.value='';composing=false;renderSearch();input.focus();});
  panel.hidden=false;
  renderSearch();
}
installIndexSearch();
const hash=location.hash.slice(1);let track=hash.startsWith('track-')?hash.slice(6):byId.get(hash)?.dataset.track;if(byId.has(hash))state.level='all';level.value=state.level;chooseTrack(activeTrack.has(track)?track:state.track,false);
if(byId.has(hash))byId.get(hash).querySelector('details').open=true;
})();

import{scenarios,compare}from './lesson.mjs';
const menu=document.querySelector('#example'),run=document.querySelector('#run'),out=document.querySelector('#result'),details=document.querySelector('#fixture');
for(const [i,s] of scenarios.entries()){const op=document.createElement('option');op.value=String(i);op.textContent=s.name;menu.append(op)}
function show(){const s=scenarios[Number(menu.value)];if(!s)return;details.textContent=JSON.stringify({earlier:s.a,revised:s.b,t1:s.t1,t2:s.t2},null,2);const x=compare(s.a,s.b,s.t1,s.t2);out.textContent=JSON.stringify(x,null,2)+'\n本教材不解碼，真正PTS一律待驗。';}
run.addEventListener('click',show);menu.addEventListener('change',()=>{out.textContent='已選案例，按驗證後顯示狀態。';details.textContent=''});show();

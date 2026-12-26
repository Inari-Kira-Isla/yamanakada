import {scenario,fixture} from "./model.mjs";
const menu=document.querySelector("#case"),out=document.querySelector("#result"),manifest=document.querySelector("#manifest"),button=document.querySelector("#run");
async function run(){button.disabled=true;menu.disabled=true;try{const f=await fixture(),r=await scenario(menu.value);manifest.textContent=JSON.stringify(f.manifest,null,2);out.textContent=JSON.stringify(r,null,2)}catch{out.textContent="HOLD：雜湊功能無法使用，沒有宣稱切換成功。"}finally{button.disabled=false;menu.disabled=false}}
button.addEventListener("click",run);run();

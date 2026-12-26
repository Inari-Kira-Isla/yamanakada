'use strict';
(()=>{const q=document.getElementById('atlas-q'),cat=document.getElementById('atlas-cat'),res=document.getElementById('atlas-result'),empty=document.getElementById('atlas-empty'),cards=[...document.querySelectorAll('.atlas-card')];
const normalized=x=>x.normalize('NFKC').toLocaleLowerCase().replace(/咤/g,'吒').replace(/[\s‐‑–—]/g,'');
function filter(){const key=normalized(q.value),category=cat.value;let n=0;for(const card of cards){const match=(!category||card.dataset.category===category)&&(!key||normalized(card.textContent).includes(key));card.hidden=!match;if(match)n++}res.textContent='顯示 '+n+' / '+cards.length+' 筆公開索引';empty.hidden=n!==0}
function reset(){q.value='';cat.value='';filter()}
q.addEventListener('input',filter);cat.addEventListener('change',filter);document.getElementById('atlas-reset').addEventListener('click',()=>{reset();q.focus()});window.addEventListener('hashchange',()=>{let key;try{key=decodeURIComponent(location.hash.slice(1))}catch{return}const target=document.getElementById(key);if(target?.classList.contains('atlas-card')&&target.hidden){reset();target.scrollIntoView({block:'start'})}});
filter()})();

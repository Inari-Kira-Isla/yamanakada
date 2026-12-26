'use strict';
const $=id=>document.getElementById(id),world=$('world'),scene=$('scene'),sky=$('sky'),dust=$('dust'),bg=dust.getContext('2d'),frozen=$('frozen');
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
const engine=new BookEngine(scene);
$('renderer-mode').textContent=engine.gl?'WebGL 3D':'Canvas 2D 相容投影';
const smooth=x=>(x=clamp(x),x*x*(3-2*x)),smoother=x=>(x=clamp(x),x*x*x*(x*(x*6-15)+10)),wrap=(x,span)=>((x%span)+span)%span;
let W,H,D,atlas,detailTex,category='全部',stock=catalog,drawer='',active=null,playing=!reduced;
let time=0,spin=0,travel=0,vertical=0,spinTarget=0,travelTarget=0,verticalTarget=0,pace=0,hover=-1,over=false,lastFrame=0,invalid=true;
// Demo-only favorites in memory; not persisted, no account, no existing collection lookup.
const saved=new Set();
catalog.forEach((b,i)=>{b.excerpts=window.readings[i];});
const N=432,L=3.92,random=rng(1294),nodes=[],visible=[],embers=[];
// Keep the largest volumes separated along the orbit as new layers enter.
const foreground=new Set([1,6,10,14,18,22,25,29,34,39,43,46,51,54,58,60,64,68,69,73,77,82,86,88,91,95,102,105,110,115,119,124,128,132,137,142]);
for(let i=0;i<N;i++){
 const prominent=foreground.has(i%144);
 const open=i%7===0||i%13===7||i%144===46;
 const angle=(random()-.5);
 nodes.push({index:i,layer:(i+.5+(random()-.5)*.82)/N*L,twist:(i%12)*TAU/12+(random()-.5)*.094,
  scale:prominent?.402+random()*.063:.114+random()*.122,
  phase:random()*TAU,tilt:angle*(prominent?1.21:2.13),
  pitch:(random()-.5)*(prominent?1.0:1.73),
  yaw:(random()>.51?-1:1)*(prominent?.24+random()*.52:.14+random()*1.23),
  open:open?1.89+random()*1.01:0,bright:0,hot:0,hero:prominent})
}
for(let i=0;i<810;i++)embers.push({u:random(),v:random(),p:TAU*random(),s:random()});
function resize(){
 W=world.clientWidth;H=world.clientHeight;D=Math.min(devicePixelRatio||1,2,Math.sqrt(3800000/(W*H)));
 engine.resize(W,H,D);
 let d=Math.min(D,1.4);dust.width=Math.round(W*d);dust.height=Math.round(H*d);bg.setTransform(d,0,0,d,0,0);
 frozen.width=scene.width;frozen.height=scene.height;
 if(active)active.capture=true;
 invalid=true
}
function moteSprite(){
 const s=surface(48,48),c=s.getContext('2d'),g=c.createRadialGradient(24,24,0,24,24,24);
 g.addColorStop(0,'#FFFFFF');g.addColorStop(.14,'#f4fbff');g.addColorStop(.29,'rgba(216,239,255,.32)');g.addColorStop(1,'rgba(187,220,255,0)');c.fillStyle=g;c.fillRect(0,0,48,48);return s
}
const mote=moteSprite();
function dustField(cx,cy,roll,depth,ax,ay){
 bg.clearRect(0,0,W,H);
 bg.globalCompositeOperation='lighter';
 // Broken arcs of firefly dust, woven between the book spirals.
 for(let j=0;j<12;j++){
  let base=j*TAU/12+roll+1.58*depth+.32;
  for(let i=0;i<100;i++){
   let u=wrap(i/100+time*.008+j*.12,1),a=base+u*5.846,r=Math.exp(-3.7*u)*1.60;
   let x=cx+Math.cos(a)*ax*r,y=cy+Math.sin(a)*ay*r;
   let b=a+.058,q=r*.965;
   bg.lineWidth=.48+r*.53;bg.strokeStyle='rgba(227,246,255,'+(.025+.20*Math.pow(Math.cos(u*7+j*3.7),4))+')';
   bg.beginPath();bg.moveTo(x,y);bg.lineTo(cx+Math.cos(b)*ax*q,cy+Math.sin(b)*ay*q);bg.stroke()
  }
 }
 for(let e of embers){
  const near=wrap(e.u+depth*.16+time*.008,1),r=.08+near*1.2,a=roll*.7+TAU*e.v+(1-near)*2.1;
  let x=cx+Math.cos(a)*r*ax,y=cy+Math.sin(a)*r*ay+Math.sin(e.p+time*.53)*5;
  if(x<0||x>W||y<0||y>H)continue;
  let glow=.45+.48*Math.sin(e.p+time*1.6);
  let s=1+near*(2+Math.pow(e.s,4)*23);
  bg.globalAlpha=clamp((.42+.6*glow)*Math.min(1,(1-near)*9,near*12));
  bg.drawImage(mote,x-s*.5,y-s*.5,s,s)
 }
 bg.globalAlpha=1;bg.globalCompositeOperation='source-over'
}
function setBooks(){
 stock=category==='全部'?catalog:catalog.filter(b=>b.cat===category);
 for(let o of nodes){o.b=stock[(o.index*37+Math.floor(o.index/72)*11+19)%stock.length]}
 invalid=true
}
function stage(except=-1){
 const base=Math.min(W,H),wide=W/H;
 const ax=(wide>=1?W*.553:W*.69),ay=(wide>=1?H*.694:H*.545);
 let roll=time*.068+spin+.085*Math.sin(time*.32);
 const cycle=time*TAU/25;
 const truck=.13*Math.sin(cycle)+.037*Math.sin(cycle*2),orbitX=Math.sin(time*.205)*.064+Math.sin(spin*.79)*.12,orbitY=Math.sin(time*.254)*.052+vertical*.22;
 let cx=W*(.5+orbitX*.51),cy=H*(.486+orbitY*.57);
 const zoom=.025+.027*Math.sin(cycle-.2);
 sky.style.setProperty('--sx',((cx-W*.5)*.72).toFixed(1)+'px');sky.style.setProperty('--sy',((cy-H*.49)*.65).toFixed(1)+'px');sky.style.setProperty('--roll',(-Math.sin(time*.135+spin)*3.5).toFixed(2)+'deg');sky.style.setProperty('--zoom',(1+zoom).toFixed(3));
 dustField(cx,cy,roll,travel,ax,ay);
 visible.length=0;
 let softMotion=false;
 for(let o of nodes){
  o.hit=null;if(o.index===except)continue;
  let goal=o.index===hover?1:0;
  if(Math.abs(goal-o.hot)>.002){o.hot+=.16*(goal-o.hot);softMotion=true}else o.hot=goal;
  let dist=wrap(o.layer-travel,L),s=Math.exp(-dist),r=1.60*s/(1-truck*s*1.38);
  let t=o.phase,near=clamp(r),a=o.twist+1.58*o.layer+roll+.024*Math.sin(t+time*.41)+.079*Math.sin(t)*r;
  let rx=mix(base*.67,ax,clamp(.30+near)),ry=mix(base*.67,ay,clamp(.30+near));
  let px=Math.cos(a),py=Math.sin(a);
  o.x=cx+px*rx*r-orbitX*W*r*.74+Math.cos(t+time*.25)*r*base*.012;
  o.y=cy+py*ry*r-orbitY*H*r*.72+Math.sin(t+time*.49)*r*base*.018;
  const diff=wide<.8?(o.hero?1.72:1.22):wide>1.7?(o.hero?1.28:1.13):wide>1.42?1.1:1;
  o.size=base*.66*o.scale*r*(1+o.hot*.21)*diff*(o.hero?.63+.32*near:.88+.12*near)*(o.open?.9:1);
  if(o.x< -o.size||o.x>W+o.size||o.y< -o.size||o.y>H+o.size)continue;
  o.rx=o.pitch+.22*Math.sin(t+.42*time)+vertical*.46+.15*py;
  o.ry=(o.yaw+.21*Math.sin(2*t+time*.3)+.10*px+Math.sin(spin)*.22)*(1-.57*o.hot);
  let flat=o.tilt+.16*Math.sin(t+time*.32)+.28*Math.sin(2*a)+.21*Math.sin(roll*.65);
  let tangent=wrap(o.twist+1.58*o.layer+(o.open?HALF:0)+HALF,PI)-HALF+roll+.4*o.tilt;
  o.rz=o.hero||o.index%4===1?flat*(1-.2*o.hot):wrap(tangent+.14*Math.sin(t+time*.43)+PI,TAU)-PI;
  o.flutter=time*1.67+t;
  o.fog=clamp(.008+.35*Math.pow(dist/L,1.65)-o.hot*.25,0,.31);
  o.alpha=smooth(dist/.17)*smooth((L-dist)/.38);o.bright=o.hot*.13;
  if(o.alpha>.002)visible.push(o)
 }
 visible.sort((a,b)=>a.size-b.size);
 engine.begin(atlas);for(let o of visible)engine.book(o);engine.finish();
 return softMotion
}
function pick(x,y){
 let best=null,min=1e6;
 for(let j=visible.length-1;j>=0;j--){
  const o=visible[j];if(!o.hit)continue;
  const [l,t,r,b]=o.hit;
  if(x<l-5||x>r+5||y<t-5||y>b+5)continue;
  let d=Math.hypot((x-(r+l)*.5)/Math.max(14,(r-l)*.5),(y-(t+b)*.5)/Math.max(14,(b-t)*.5));
  if(d<1.04)return o;
  if(d<min&&d<1.33){min=d;best=o}
 }
 return best
}
function frame(now){
 requestAnimationFrame(frame);
 if(!atlas||document.hidden)return;
 const dt=Math.min((now-(lastFrame||now))/1000,.16);lastFrame=now;
 if(active){readingFrame(now);return}
 const run=playing&&!drawer&&pointers.size===0&&!over;
 if(run)time+=dt;
 if(!run&&!invalid&&Math.abs(travel-travelTarget)+Math.abs(spin-spinTarget)+Math.abs(vertical-verticalTarget)<.00015)return;
 let p=1-Math.exp(-dt*(pointers.size?18:6.2));
 if(!pointers.size&&Math.abs(pace)>.002){spinTarget+=pace*dt;pace*=Math.exp(-dt*4.7)}
 travel=mix(travel,travelTarget,p);spin=mix(spin,spinTarget,p);vertical=mix(vertical,verticalTarget,p);
 invalid=stage()||Math.abs(pace)>.002
}
const pointers=new Map();
let gesture=null,pinchDistance=0;
function pairDistance(){let [a,b]=[...pointers.values()];return Math.hypot(a.x-b.x,a.y-b.y)}
scene.addEventListener('pointerdown',e=>{
 if(e.button!==0)return;
 if(drawer){closeShelf();return}
 let x=e.clientX,y=e.clientY;scene.setPointerCapture(e.pointerId);pointers.set(e.pointerId,{x,y});pace=0;
 if(pointers.size===2){pinchDistance=pairDistance();gesture=null;return}
 gesture={x,y,spin:spinTarget,v:verticalTarget,start:e.timeStamp,lx:x,ts:e.timeStamp,far:false,ix:active?null:pick(x,y)};
 if(!active){hover=-1;over=false;scene.style.cursor='grabbing'}invalid=true
});
scene.addEventListener('pointermove',e=>{
 let x=e.clientX,y=e.clientY;
 if(!pointers.has(e.pointerId)){
  if(e.pointerType==='mouse'&&!active&&!drawer){
   const o=pick(x,y);hover=o?.index??-1;over=!!o;scene.style.cursor=over?'pointer':'grab';invalid=true
  }
  return
 }
 pointers.set(e.pointerId,{x,y});
 if(pointers.size>=2&&!active){
  let d=pairDistance();travelTarget+=Math.log(Math.max(5,d)/Math.max(5,pinchDistance))*.85;pinchDistance=d;invalid=true;return
 }
 if(!gesture)return;
 let dx=x-gesture.x,dy=y-gesture.y;
 if(Math.hypot(dx,dy)>6)gesture.far=true;
 if(active||!gesture.far)return;
 const speed=3.6/Math.max(370,W);
 spinTarget=gesture.spin+dx*speed;verticalTarget=clamp(gesture.v+dy*2.55/H,-1.05,1.05);
 pace=clamp((x-gesture.lx)*speed*1000/Math.max(9,e.timeStamp-gesture.ts),-2.4,2.4);
 gesture.lx=x;gesture.ts=e.timeStamp;invalid=true
});
function pointerEnd(e,cancel){
 pointers.delete(e.pointerId);let g=gesture;gesture=null;
 if(!g||cancel){pace=0;return}
 if(e.timeStamp-g.ts>90)pace=0;
 if(active){
  let dx=e.clientX-g.x;
  if(Math.abs(dx)>30)turnPage(dx>0?-1:1);
  else if(!g.far){
   if(active.hit&&g.x>=active.hit[0]&&g.x<=active.hit[2]&&g.y>=active.hit[1]&&g.y<=active.hit[3])turnPage(g.x<W*.5?-1:1);
   else if(active.ready)closeBook()
  }
 }else{
  scene.style.cursor='grab';if(!g.far&&g.ix)openBook(g.ix.b,g.ix);
 }
 invalid=true
}
scene.onpointerup=e=>pointerEnd(e,false);scene.onpointercancel=e=>pointerEnd(e,true);
scene.onpointerleave=()=>{over=false;hover=-1;invalid=true};
scene.addEventListener('wheel',e=>{e.preventDefault();if(!active&&!drawer){over=false;hover=-1;travelTarget+=clamp(e.deltaY*(e.deltaMode===1?.024:.0015),-.32,.32);invalid=true}},{passive:false});
function playUI(){
 $('auto').setAttribute('aria-pressed',playing);$('auto').title=playing?'暫停漫遊':'開始漫遊';$('auto').setAttribute('aria-label',$('auto').title);$('auto').querySelector('use').setAttribute('href',playing?'#pause':'#play');$('auto').querySelector('span').textContent=playing?'自動漫遊':'開始漫遊'
}
function resetView(){
 spinTarget=TAU*Math.round(spin/TAU);verticalTarget=0;travelTarget=Math.round(travel/L)*L;time=0;hover=-1;over=false;pace=0;invalid=true
}
$('auto').onclick=()=>{playing=!playing;over=false;hover=-1;invalid=true;playUI()};
$('in').onclick=()=>{travelTarget+=.45;invalid=true};$('out').onclick=()=>{travelTarget-=.45;invalid=true};$('resetView').onclick=resetView;
function fullIcon(on){$('full').querySelector('use').setAttribute('href',on?'#shrink':'#expand');$('full').title=on?'退出全螢幕':'全螢幕';$('full').setAttribute('aria-label',$('full').title)}
document.onfullscreenchange=()=>fullIcon(!!document.fullscreenElement);
$('full').onclick=async()=>{
 if(document.fullscreenElement){await document.exitFullscreen();return}
 if(document.fullscreenEnabled)try{await document.documentElement.requestFullscreen();return}catch{}
 world.classList.add('zen');announce('輕點空白處還原選單')
};
scene.addEventListener('click',()=>{if(!active&&world.classList.contains('zen'))world.classList.remove('zen')});
let notice=0;
function announce(message){$('flash').textContent=message;$('flash').classList.add('show');clearTimeout(notice);notice=setTimeout(()=>$('flash').classList.remove('show'),1700)}
for(let bt of document.querySelectorAll('nav button'))bt.onclick=()=>{
 category=bt.dataset.cat;document.querySelectorAll('nav button').forEach(btn=>btn.setAttribute('aria-pressed',bt===btn));closeShelf();setBooks();announce((category==='全部'?'全部示例':bt.textContent)+' · '+stock.length+' 種')
};
function closeShelf(){
 $('shelf').hidden=true;drawer='';$('find').setAttribute('aria-expanded',false);$('saves').setAttribute('aria-expanded',false);invalid=true
}
function listBooks(){
 const term=$('query').value.trim().toLowerCase();
 const rows=catalog.filter(b=>drawer==='saves'?saved.has(b.id):[b.title,b.author,b.cat,{藝術:'藝術設計',生活:'生活探索',哲學:'哲學思考'}[b.cat]].join(' ').toLowerCase().includes(term));
 $('rows').replaceChildren();$('result').textContent=rows.length?rows.length+' 本虛構示例':drawer==='saves'?'尚未加入本次示例收藏。此功能只在當前頁面記憶。':'找不到相符的示例';
 for(let b of rows){
  let button=document.createElement('button'),icon=surface(100,138),label=document.createElement('span');button.className='entry';coverPrint(icon.getContext('2d'),b,100,138);
  label.textContent=b.title;const info=document.createElement('small');info.textContent='虛構示例　·　'+b.cat;label.append(info);button.append(icon,label);
  button.onclick=()=>{closeShelf();let o=[...visible].reverse().find(o=>o.b.id===b.id&&o.x>0&&o.x<W&&o.y>0&&o.y<H);openBook(b,o)};
  $('rows').append(button)
 }
 $('rows').scrollTop=0
}
function showShelf(name){
 if(drawer===name){closeShelf();return}
 closeShelf();drawer=name;hover=-1;over=false;
 $(name).setAttribute('aria-expanded','true');$('shelf').hidden=false;$('look').hidden=name!=='find';$('shelf').querySelector('h2').textContent=name==='find'?'搜尋示例':'本次示例收藏';$('query').value='';listBooks();
 if(name==='find')$('query').focus();else $('closeShelf').focus()
}
$('closeShelf').onclick=closeShelf;$('find').onclick=()=>showShelf('find');$('saves').onclick=()=>showShelf('saves');$('query').oninput=listBooks;
function savedUI(){
 const state=saved.has(active.b.id);$('markBook').setAttribute('aria-pressed',state);$('markBook').title=state?'移除示例收藏':'加入本次示例收藏';$('markBook').setAttribute('aria-label',$('markBook').title)
}
$('markBook').onclick=()=>{
 let b=active.b,wasSaved=saved.has(b.id);
 if(wasSaved)saved.delete(b.id);else saved.add(b.id);savedUI();
 announce(wasSaved?'已移除示例收藏':'已加入本次示例收藏（不會保存）')
};
function pageUI(){
 const a=active,i=a.spread,locked=a.flip||!a.ready||a.closing;
 $('prevPage').disabled=!!locked||i===0;$('nextPage').disabled=!!locked||i===2;
 $('position').textContent=['書　介','1 – 2  /  4','3 – 4  /  4'][i];
 $('accessible').textContent=i===0?a.b.desc:a.b.excerpts.slice(i*2-2,i*2).join('\n')
}
function turnPage(direction){
 const a=active;if(!a||a.closing||a.flip||!a.ready||a.spread+direction<0||a.spread+direction>2)return;
 a.auto=false;a.flip={start:performance.now(),direction};pageUI()
}
function openBook(b,o){
 if(!atlas||active)return;
 detailTex=createAtlas(b);
 active={b,original:o?{...o}:{b,index:-5,x:W*.6,y:H*.5,size:4,rx:.15,ry:-.55,rz:.2,open:0},start:performance.now(),capture:true,ready:false,spread:reduced?1:0,flip:null,auto:!reduced,current:null,closing:false};
 hover=-1;over=false;pace=0;scene.style.cursor='pointer';world.classList.remove('zen');
 $('title').textContent=b.title;$('byline').textContent='虛構概念示例　·　'+b.cat+' 試讀（非正式出版品）';
 $('explore').inert=true;$('reader').hidden=false;world.classList.add('reading');$('reader').querySelector('.readnav').style.opacity='0';$('reader').querySelector('.readhead').style.opacity='0';
 $('dismiss').focus({preventScroll:true});savedUI();pageUI()
}
function closeBook(){
 let a=active;if(!a||a.closing)return;
 if(!a.current){leaveReader();return}
 a.flip=null;a.auto=false;a.closing=true;a.end=performance.now();a.from={...a.current};
 $('reader').style.opacity='0';$('reader').inert=true;pageUI()
}
function leaveReader(){
 engine.free(detailTex);detailTex=null;
 active=null;invalid=true;world.querySelector('.shade').style.opacity='0';world.classList.remove('reading');$('reader').hidden=true;$('reader').inert=false;$('reader').style.opacity='';
 $('explore').inert=false;scene.style.cursor='grab';scene.focus({preventScroll:true});stage()
}
function readingFrame(now){
 const a=active,src=a.original,small=H<560&&W>H;
 if(a.idle&&!a.capture&&!a.closing&&!a.flip)return;
 a.idle=false;
 if(a.capture){
  if(!!detailTex.portrait!==(W<560||H<470)){
   engine.free(detailTex);detailTex=createAtlas(a.b)
  }
  stage(src.index);let c=frozen.getContext('2d');c.clearRect(0,0,frozen.width,frozen.height);c.drawImage(scene,0,0);a.capture=false
 }
 const header=$('reader').querySelector('.readhead').getBoundingClientRect(),foot=$('reader').querySelector('.readnav').getBoundingClientRect();
 const avail=Math.min(2*(H/2-header.bottom),2*(foot.top-H/2));
 const size=Math.max(72,Math.min((W-(W<620?15:70))/1.48,avail-(small?14:36),765));
 const hero=Math.min(size*(W<560&&W<H?1.39:1.00),(W-52)/.76);
 let secs=reduced?9:(now-a.start)*.001;
 let o={...src,detail:true,alpha:1,fog:0,bright:0,turn:0,spread:a.spread};
 if(a.closing){
  let t=reduced?1:(now-a.end)/955;
  if(t>=1){leaveReader();return}
  let shut=smooth(t/.44),back=smoother((t-.32)/.68);
  const p=a.from;
  o.x=mix(p.x,src.x,back);o.y=mix(p.y,src.y,back);o.size=mix(p.size,src.size,back);
  for(let key of ['rx','ry','rz'])o[key]=mix(p[key],src[key],back);
  o.open=mix(p.open,0,shut)+src.open*back;o.offset=mix(mix(p.offset,.361,shut),src.open?0:.361,back);o.spread=a.spread;
  world.querySelector('.shade').style.opacity=.78*(1-back)
 }else{
  $('reader').querySelector('.readhead').style.opacity=String(smooth((secs-.24)/.42));
  let approach=smoother(secs/.92),unfold=smooth((secs-1.08)/.94),landing=Math.sin(approach*PI);
  o.x=mix(src.x,W*.5,approach)+landing*W*.032;o.y=mix(src.y,H*.5,approach)-landing*H*.069;
  o.size=mix(src.size,hero,approach)+landing*size*.047+(size-hero)*smooth((secs-.99)/.67);
  o.rx=mix(src.rx,.036,approach)-.19*landing-.036*unfold;
  o.ry=mix(src.ry,-.15,approach)-landing*.47+.15*unfold;
  o.rz=mix(src.rz,-.055,approach)+.12*landing+.055*unfold;
  o.open=src.open*(1-smooth(secs/.54))+PI*unfold;
  o.offset=mix(src.open?0:.361,.361,smooth(secs/.54))*(1-unfold);
  o.fog=(src.fog||0)*(1-approach);
  if(!a.ready&&secs>=2.02){a.ready=true;pageUI()}
  if(a.auto&&secs>=3.28)turnPage(1);
  if(a.flip){
    let f=a.flip,t=reduced?1:clamp((now-f.start)/1030);
    if(t>=1){a.spread+=f.direction;o.spread=a.spread;a.flip=null;pageUI()}
    else {o.spread=a.spread+(f.direction<0?-1:0);o.turn=f.direction>0?smooth(t):1-smooth(t)}
  }
  $('reader').querySelector('.readnav').style.opacity=String(smooth((secs-1.52)/.5));
  world.querySelector('.shade').style.opacity=.78*smooth(secs/.82)
 }
 a.current=o;a.hit=[W*.5-size*.75,H*.5-size*.54,W*.5+size*.75,H*.5+size*.54];
 engine.begin(detailTex);engine.book(o);engine.finish();
 if(a.ready&&!a.closing&&!a.flip&&!a.auto)a.idle=true
}
$('dismiss').onclick=closeBook;$('prevPage').onclick=()=>turnPage(-1);$('nextPage').onclick=()=>turnPage(1);
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){if(active)closeBook();else if(drawer)closeShelf();else world.classList.remove('zen');return}
 if(e.target.tagName==='INPUT')return;
 if(active){
  if(e.key==='Tab'){
   const tabbable=[...$('reader').querySelectorAll('button:not([disabled])')],n=tabbable.length;
   e.preventDefault();tabbable[(tabbable.indexOf(document.activeElement)+(e.shiftKey?-1:1)+n)%n].focus()
  }
  if(e.key==='ArrowLeft')turnPage(-1);
  if(e.key==='ArrowRight')turnPage(1);
  return
 }
 if(drawer)return;
 if(e.key==='ArrowLeft')spinTarget-=.4;
 if(e.key==='ArrowRight')spinTarget+=.4;
 if(e.key==='ArrowUp'||e.key==='+')travelTarget+=.32;
 if(e.key==='ArrowDown'||e.key==='-')travelTarget-=.32;
 if(e.target.tagName!=='BUTTON'){
  if(e.key===' '){e.preventDefault();$('auto').click()}
  if(e.key==='Enter'){let o=[...visible].reverse().find(o=>o.x>0&&o.x<W&&o.y>H*.15&&o.y<H*.85);if(o)openBook(o.b,o)}
  if(e.key==='/'){e.preventDefault();showShelf('find')}
 }
 invalid=true
});
addEventListener('resize',resize);
scene.addEventListener('webglcontextlost',e=>{e.preventDefault()});
scene.addEventListener('webglcontextrestored',()=>location.reload());
resize();playUI();setBooks();
artImage.decode().catch(()=>{}).then(()=>{atlas=createAtlas();requestAnimationFrame(frame)});

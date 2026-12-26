import {point,wave,initialCatalog,appendVersion,latestOnly,readRating,setRating,clamp} from './model.mjs';
const $=s=>document.querySelector(s), text=(e,s)=>{e.textContent=s};
function dimensions(c){let r=c.getBoundingClientRect(),d=Math.min(2,window.devicePixelRatio||1);return [Math.max(1,Math.round(r.width*d)),Math.max(1,Math.round(r.height*d))]}
function fit(c){const [w,h]=dimensions(c);if(c.width!==w||c.height!==h){c.width=w;c.height=h}return [w,h]}
const lesson=document.body.dataset.lesson;
if(lesson==='canvas'){
 const c=$('#wave'),g=c.getContext('2d'),sl=$('#density'),phase=$('#phase'),msg=$('#status');let pos={x:.5,y:.5},pid=null;
 function draw(){ if(!g){text(msg,'Canvas 2D 不可用，練習停止');return} const[w,h]=fit(c),p=+phase.value,k=+sl.value;g.fillStyle='#132033';g.fillRect(0,0,w,h);
  const max=Math.hypot(w,h);for(let i=0;i<18;i++){let r=i*max/18;let v=wave((pos.x*w+r)/w,pos.y,pos.x,pos.y,p,k);g.strokeStyle=v>0?'#78d9b8':'#6f8cc4';g.globalAlpha=.12+Math.abs(v)*.82;g.lineWidth=2+Math.abs(v)*3;g.beginPath();g.arc(pos.x*w,pos.y*h,r,0,Math.PI*2);g.stroke();}g.globalAlpha=1;
  text(msg,'中心 '+pos.x.toFixed(2)+', '+pos.y.toFixed(2)+' · 密度 '+k+' · 相位 '+p.toFixed(1));}
 function move(e){pos=point(e.clientX,e.clientY,c.getBoundingClientRect());draw();}
 c.addEventListener('pointerdown',e=>{if(pid!==null)return;pid=e.pointerId;c.setPointerCapture(pid);move(e)});
 c.addEventListener('pointermove',e=>{if(e.pointerId===pid)move(e)});
 for(const evt of ['pointerup','pointercancel','lostpointercapture'])c.addEventListener(evt,e=>{if(e.pointerId===pid)pid=null});
 sl.addEventListener('input',draw);phase.addEventListener('input',draw);
 for(const b of document.querySelectorAll('[data-dx]'))b.addEventListener('click',()=>{pos={x:clamp(pos.x+Number(b.dataset.dx),0,1),y:clamp(pos.y+Number(b.dataset.dy),0,1)};draw()});
 $('#reset').addEventListener('click',()=>{pos={x:.5,y:.5};sl.value='6';phase.value='0';draw()});
 new ResizeObserver(draw).observe(c);draw();
}
if(lesson==='shader'){
 const c=$('#glass'),fallback=$('#fallback'),msg=$('#status'),eta=$('#eta'),force=$('#force');let gl=null,prog=null,buffer=null,locs=null,lost=false;
 const vs='attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';
 const fs=`precision mediump float;
 uniform vec2 uResolution;uniform float uIor;
 vec3 env(vec3 d){return mix(vec3(.08,.16,.30),vec3(.82,.97,.92),smoothstep(-.4,.9,d.y)) + vec3(.40,.22,.08)*pow(max(0.,dot(normalize(d),normalize(vec3(-.5,.7,.4)))),12.);}
 void main(){vec2 p=(2.*gl_FragCoord.xy-uResolution)/min(uResolution.x,uResolution.y);vec3 ray=normalize(vec3(p,-2.5));vec3 ro=vec3(0.,0.,3.);float b=dot(ro,ray);float disc=b*b-dot(ro,ro)+1.;
 if(disc<0.){gl_FragColor=vec4(env(ray)*.45,1.);return;}float t=-b-sqrt(disc);vec3 n=normalize(ro+ray*t);
 float f0=pow((uIor-1.)/(uIor+1.),2.);float fres=f0+(1.-f0)*pow(1.-max(0.,dot(-ray,n)),5.);
 vec3 rr=reflect(ray,n);vec3 a=refract(ray,n,1./(uIor-.018));vec3 q=refract(ray,n,1./uIor);vec3 z=refract(ray,n,1./(uIor+.018));
 vec3 trans=vec3(env(a).r,env(q).g,env(z).b);gl_FragColor=vec4(mix(trans,env(rr),fres),1.);}`;
 function compile(type,src){let sh=gl.createShader(type);gl.shaderSource(sh,src);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS)){gl.deleteShader(sh);throw Error('shader compile');}return sh}
 function setup(){gl=c.getContext('webgl',{antialias:false});if(!gl)throw Error('WebGL unavailable');let a=compile(gl.VERTEX_SHADER,vs),b=compile(gl.FRAGMENT_SHADER,fs);prog=gl.createProgram();gl.attachShader(prog,a);gl.attachShader(prog,b);gl.linkProgram(prog);gl.deleteShader(a);gl.deleteShader(b);if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error('link');
 buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);locs={a:gl.getAttribLocation(prog,'a'),resolution:gl.getUniformLocation(prog,'uResolution'),ior:gl.getUniformLocation(prog,'uIor')}}
 function degrade(reason){c.hidden=true;fallback.hidden=false;const [w,h]=fit(fallback),g=fallback.getContext('2d');if(g){g.fillStyle='#182232';g.fillRect(0,0,w,h);g.strokeStyle='#9cb7c5';g.lineWidth=2;g.beginPath();g.arc(w/2,h/2,Math.min(w,h)*.3,0,Math.PI*2);g.stroke()}text(msg,'降級：'+reason+'；僅 2D 線框，非玻璃渲染。折射率控制停用。');eta.disabled=true;}
 function draw(){if(force.checked){degrade('手動測試');return} if(lost){degrade('context lost');return}try{if(!prog)setup();c.hidden=false;fallback.hidden=true;eta.disabled=false;const[w,h]=fit(c);gl.viewport(0,0,w,h);gl.useProgram(prog);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.enableVertexAttribArray(locs.a);gl.vertexAttribPointer(locs.a,2,gl.FLOAT,false,0,0);gl.uniform2f(locs.resolution,w,h);gl.uniform1f(locs.ior,+eta.value);gl.drawArrays(gl.TRIANGLES,0,3);if(gl.getError()!==gl.NO_ERROR)throw Error('render');text(msg,'WebGL fragment shader 活動中；折射率 '+Number(eta.value).toFixed(2)+'（單表面教學近似）');}catch{degrade('WebGL 或 shader 不可用');}}
 c.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;prog=null;degrade('context lost')});
 c.addEventListener('webglcontextrestored',()=>{lost=false;prog=null;draw()});
 force.addEventListener('change',draw);eta.addEventListener('input',draw);new ResizeObserver(draw).observe($('#shader-stage'));draw();
}
if(lesson==='identity'){
 let catalog=initialCatalog(),selected='LAB-101',storage,reverse=false;
 try{storage=window.localStorage}catch{storage=null}
 const list=$('#cards'),msg=$('#status');
 function refresh(){list.replaceChildren();for(const row of latestOnly(catalog)){const item=document.createElement('button');item.type='button';item.textContent=row.id+' · r'+row.rev+' · '+row.name;item.setAttribute('aria-pressed',String(row.id===selected));item.addEventListener('click',()=>{selected=row.id;refresh()});list.append(item)}
 const read=readRating(storage,selected);text(msg,read.status==='ready'?selected+' 評分：'+(read.rating||'未標'):'儲存區不可用／無法確認，不顯示全空假象');
 for(const b of document.querySelectorAll('[data-rating]')){b.disabled=read.status!=='ready';b.setAttribute('aria-pressed',String(read.status==='ready'&&read.rating===b.dataset.rating))}}
 for(const b of document.querySelectorAll('[data-rating]'))b.addEventListener('click',()=>{const r=setRating(storage,selected,b.dataset.rating||null);refresh();if(!r.ok)text(msg,'寫入未確認；沒有宣稱保存成功')});
 $('#version').addEventListener('click',()=>{let old=latestOnly(catalog).find(x=>x.id===selected);catalog=appendVersion(catalog,{id:old.id,rev:old.rev+1,name:old.name});refresh()});
 $('#order').addEventListener('click',()=>{reverse=!reverse;catalog=[...catalog].sort((a,b)=>a.id===b.id?a.rev-b.rev:(reverse?b.id.localeCompare(a.id):a.id.localeCompare(b.id)));refresh()});
 refresh();
}

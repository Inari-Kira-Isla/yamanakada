/* Original public WebGL ripple exercise; no external data, textures, audio or telemetry. */
(()=>{'use strict';
const c=document.querySelector('#ripple-canvas'),freq=document.querySelector('#ripple-frequency'),pause=document.querySelector('#ripple-pause'),reset=document.querySelector('#ripple-reset'),report=document.querySelector('#ripple-status');
if(!c||!freq||!pause||!reset||!report)return;
const gl=c.getContext('webgl',{alpha:false,antialias:false});
let raf=0,dead=false,playing=!matchMedia('(prefers-reduced-motion: reduce)').matches,time=0,last=0,drag=false,x=.5,y=.5;
const fail=msg=>{dead=true;if(raf)cancelAnimationFrame(raf);report.textContent=msg;freq.disabled=pause.disabled=reset.disabled=true};
if(!gl){fail('本裝置未取得 WebGL：互動未驗證，請改用支援的瀏覽器，不顯示假效果。');return}
const vertex=`
attribute vec2 a_position;
void main(){gl_Position=vec4(a_position,0.,1.);}
`,fragment=`
precision mediump float;
uniform vec2 u_resolution,u_center;
uniform float u_time,u_frequency;
void main(){
  vec2 p=(gl_FragCoord.xy-u_center*u_resolution)/max(u_resolution.y,1.);
  float r=length(p);
  float wave=sin(r*u_frequency-u_time*3.5);
  float fade=exp(-2.8*r);
  float crest=smoothstep(.65,.96,wave)*fade;
  vec3 dark=vec3(.035,.065,.12),light=vec3(.25,.75,.95);
  gl_FragColor=vec4(mix(dark,light,crest),1.);
}`;
function shader(type,code){const s=gl.createShader(type);if(!s)throw Error('shader create');gl.shaderSource(s,code);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){gl.deleteShader(s);throw Error('shader compile')}return s}
let program;
try{const v=shader(gl.VERTEX_SHADER,vertex),f=shader(gl.FRAGMENT_SHADER,fragment);program=gl.createProgram();gl.attachShader(program,v);gl.attachShader(program,f);gl.linkProgram(program);gl.deleteShader(v);gl.deleteShader(f);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error('program link');gl.useProgram(program)}catch(e){fail('Shader 編譯／連結失敗：本裝置驗收不通過。');return}
const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
const a=gl.getAttribLocation(program,'a_position');gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);
const u={resolution:gl.getUniformLocation(program,'u_resolution'),center:gl.getUniformLocation(program,'u_center'),time:gl.getUniformLocation(program,'u_time'),frequency:gl.getUniformLocation(program,'u_frequency')};
function draw(){if(dead)return;const r=c.getBoundingClientRect();const dpr=Math.min(devicePixelRatio||1,2);const w=Math.max(1,Math.round(r.width*dpr)),h=Math.max(1,Math.round(r.height*dpr));if(c.width!==w||c.height!==h){c.width=w;c.height=h}gl.viewport(0,0,w,h);gl.uniform2f(u.resolution,w,h);gl.uniform2f(u.center,x,y);gl.uniform1f(u.time,time);gl.uniform1f(u.frequency,Number(freq.value));gl.drawArrays(gl.TRIANGLES,0,3)}
const renderStatus=()=>{pause.textContent=playing?'暫停動畫':'播放動畫';pause.setAttribute('aria-pressed',String(!playing));report.textContent=`WebGL 已連結｜中心 x=${x.toFixed(2)} y=${y.toFixed(2)}｜頻率 ${freq.value}｜${playing?'播放中':'暫停'}`};
function tick(now){raf=0;if(dead||!playing||document.hidden)return;if(last)time+=Math.min(.08,(now-last)/1000);last=now;draw();raf=requestAnimationFrame(tick)}
function schedule(){if(dead)return;if(raf)cancelAnimationFrame(raf);raf=0;last=0;draw();if(playing&&!document.hidden)raf=requestAnimationFrame(tick);renderStatus()}
function move(e){const r=c.getBoundingClientRect();if(!r.width||!r.height)return;x=Math.min(1,Math.max(0,(e.clientX-r.left)/r.width));y=1-Math.min(1,Math.max(0,(e.clientY-r.top)/r.height));draw();renderStatus()}
c.addEventListener('pointerdown',e=>{if(dead)return;drag=true;c.setPointerCapture(e.pointerId);move(e)});
c.addEventListener('pointermove',e=>{if(drag&&!dead)move(e)});c.addEventListener('pointerup',()=>drag=false);c.addEventListener('pointercancel',()=>drag=false);c.addEventListener('lostpointercapture',()=>drag=false);
c.addEventListener('keydown',e=>{if(dead)return;const dirs={ArrowLeft:[-.04,0],ArrowRight:[.04,0],ArrowUp:[0,.04],ArrowDown:[0,-.04]};if(!dirs[e.key])return;e.preventDefault();x=Math.min(1,Math.max(0,x+dirs[e.key][0]));y=Math.min(1,Math.max(0,y+dirs[e.key][1]));draw();renderStatus()});
freq.addEventListener('input',()=>{draw();renderStatus()});pause.addEventListener('click',()=>{playing=!playing;schedule()});reset.addEventListener('click',()=>{x=y=.5;freq.value='28';time=0;schedule()});
c.addEventListener('webglcontextlost',e=>{e.preventDefault();fail('WebGL context 已遺失：請重新載入並驗證，不把此狀態當成功。')});document.addEventListener('visibilitychange',schedule);window.addEventListener('resize',draw);
freq.disabled=pause.disabled=reset.disabled=false;
schedule();
})();

'use strict';
const TAU=Math.PI*2, PI=Math.PI, HALF=PI/2, clamp=(x,l=0,h=1)=>Math.max(l,Math.min(h,x)), mix=(a,b,p)=>a+(b-a)*p;
const serif='"Songti TC","Noto Serif CJK TC","Noto Serif TC","PMingLiU",Georgia,serif';
const colors=['#0a4249','#771629','#172848','#4b2014','#193e29','#833417','#1b253f','#861c18','#791417','#1a321c','#133d48','#471a0c'];
const patterns=[0,1,11,3,4,5,2,7,6,8,10,9];
function rng(seed){return ()=>{seed=Math.imul(1664525,seed)+1013904223>>>0;return seed/4294967296}}
function surface(w,h){let a=document.createElement('canvas');a.width=w;a.height=h;return a}
let artImage=new Image();artImage.src='covers.webp';
const sourceX=[0,314,623,942,1254],sourceY=[0,418,838,1254];
function gradient(c,x,y,w,h,stops){let g=c.createLinearGradient(x,y,w,h);for(let [p,col]of stops)g.addColorStop(p,col);return g}
function coverPrint(c,b,w,h,reverse=false){
 const k=patterns[b.id],i=k%4,j=Math.floor(k/4),l=sourceX[i]+2,t=sourceY[j]+2,r=sourceX[i+1]-2,d=sourceY[j+1]-2;
 c.save();c.scale(w/400,h/552);
 c.fillStyle=colors[k];c.fillRect(0,0,400,552);
 if(artImage.naturalWidth)c.drawImage(artImage,l,t,r-l,d-t,0,0,400,552);
 if(reverse){
 c.fillStyle=colors[k]+'e9';c.fillRect(18,18,364,516);c.strokeStyle='#f2c575';c.lineWidth=1.5;c.strokeRect(25,25,350,502);c.beginPath();c.arc(200,276,60,0,TAU);c.stroke();c.beginPath();c.arc(200,276,53,0,TAU);c.stroke();c.fillStyle='#f2c575';c.textAlign='center';c.font='60px Georgia';c.fillText('✦',200,295)
 }else{
 c.fillStyle=gradient(c,0,40,0,194,[[0,colors[k]+'00'],[.27,colors[k]+'f0'],[.74,colors[k]+'df'],[1,colors[k]+'00']]);c.fillRect(24,34,352,160)
 c.textAlign='center';c.textBaseline='middle';c.font='bold '+Math.min(53,290/b.title.length)+'px '+serif;
 c.shadowColor='#230c06';c.shadowBlur=2;c.shadowOffsetY=2;c.fillStyle='#fffaf1';c.strokeStyle='#182a39';c.lineWidth=1.5;c.strokeText(b.title,200,k===5?92:106,300);c.fillText(b.title,200,k===5?92:106,300);
 c.fillStyle='#fafff6';c.font='22px '+serif;c.fillText('虛構示例',200,k===5?135:155);
 }
 c.fillStyle=gradient(c,0,0,400,0,[[0,'#19060090'],[.014,'#ffdf9670'],[.032,'#0b050096'],[.046,'#fff4ab30'],[.15,'#ffdd9910'],[.95,'#ffbf7300'],[.99,'#15080333'],[1,'#f8b86180']]);c.fillRect(0,0,400,552);
 c.restore()
}
function spinePrint(c,k,w,h){
 c.fillStyle=colors[k];c.fillRect(0,0,w,h);
 c.fillStyle=gradient(c,0,0,w,0,[[0,'#06030090'],[.24,'#ebbb744a'],[.6,'#ffcb8633'],[1,'#090301c2']]);c.fillRect(0,0,w,h);
 c.fillStyle='#f1bd67';[.025,.045,.17,.19,.33,.69,.81,.83,.955,.975].forEach((v,i)=>c.fillRect(0,v*h,w,h*(i%2?.006:.011)));
 c.fillStyle='#eec880';c.textAlign='center';c.font=w*.72+'px Georgia';c.fillText('✦',w*.5,h*.55)
}
function paper(c,w,h,edge=false){
 let rnd=rng(312);c.fillStyle=gradient(c,0,0,w,0,[[0,'#b1ac9c'],[.06,'#e5e2d5'],[.25,'#fffdf5'],[.7,'#f5f1e7'],[1,'#cac5b7']]);c.fillRect(0,0,w,h);
 for(let i=0;i<w;i+=2+rnd()*2){c.fillStyle='rgba(90,86,76,'+(rnd()*.30)+')';c.fillRect(i,0,1.1,h)}
}
function pagePrint(c,w,h,b,page){
 c.save();c.scale(w/480,h/666);w=480;h=666;
 let odd=page%2===1,rnd=rng(17+page);
 c.fillStyle=gradient(c,odd?0:w,0,odd?w:0,0,[[0,'#a59c89'],[.015,'#cbc5b9'],[.055,'#e9e4db'],[.15,'#faf8f0'],[.39,'#fffdf6'],[.75,'#faf8f0'],[.98,'#ebe6d9'],[1,'#c3b9a5']]);c.fillRect(0,0,w,h);
 for(let i=0;i<2300;i++){c.fillStyle=rnd()>.4?'#8e541113':'#fff8da88';c.fillRect(rnd()*w,rnd()*h,1.5,1.2)}
 c.fillStyle='#73441f';c.strokeStyle='#a5763c99';c.lineWidth=1.3;c.textAlign='center';
 if(!b){
 c.fillStyle='#7a4a2b';c.fillRect(125,77,230,6);c.fillStyle='#583826';c.font='38px Georgia';c.fillText('✧',240,64);
 for(let col=0;col<2;col++)for(let j=0;j<30;j++){if(j===9||j===22)continue;let x=50+col*195;for(let l=0;l<10;l++){c.fillStyle='rgba(77,40,14,'+(.4+rnd()*.48)+')';c.fillRect(x+l*17.5,109+j*16,rnd()*5+11,4+rnd()*4)}}
 c.fillRect(224,614,32,4);c.restore();return
 }
 c.strokeRect(28,28,w-56,h-56);c.lineWidth=.8;c.strokeRect(34,34,w-68,h-68);
 if(page===0){
 c.font='25px '+serif;c.fillText('浮 書 之 境 · 示 例',240,112);c.font='17px Georgia';c.fillText('C O N C E P T   D E M O',240,150);
 c.font='bold '+Math.min(63,354/b.title.length)+'px '+serif;c.fillStyle='#50290f';c.fillText(b.title,240,313);c.font='32px '+serif;c.fillText('虛構示例',240,393);c.font='54px Georgia';c.fillStyle='#b07b33';c.fillText('✦',240,535);
 }else{
 const phone=world.clientWidth<560||world.clientHeight<470;
 c.font=(phone?'30px ':'25px ')+serif;c.fillStyle='#805126';c.fillText(page===1?'書  介':b.title,240,95);c.fillRect(170,121,140,1.6);c.fillText('✧',240,158);
 const body=page===1?b.desc:b.excerpts[page-2];
 const chars=[...body],lines=[];let limit=phone?9:11;
 while(chars.length){let ln=chars.splice(0,limit);if('，。；、？！：⋯」』）'.includes(chars[0]))ln.push(chars.shift());if('「『（'.includes(ln.at(-1)))chars.unshift(ln.pop());lines.push(ln.join(''))}
 const step=Math.min(phone?59:53,387/lines.length),fs=phone?Math.min(42,step*.77):33;
 c.font='500 '+fs+'px '+serif;c.fillStyle='#381e0e';c.textAlign='left';let start=185+(380-step*lines.length)*.34+fs;
 lines.forEach((line,i)=>c.fillText(line,phone?50:60,start+i*step,phone?382:367));
 c.font='25px Georgia';c.textAlign='center';c.fillStyle='#996c3c';c.fillText(page===1?'❦':String(page-1),w/2,596)
 }
 c.restore()
}
function createAtlas(b){
 let canvas=surface(2048,2048),c=canvas.getContext('2d',{alpha:false}),out={canvas,portrait:world.clientWidth<560||world.clientHeight<470,front:[],back:[],spines:[],paper:[],solid:[]};
 c.fillStyle='#755236';c.fillRect(0,0,2048,2048);
 function cell(x,y,w,h,paint){
   c.save();c.translate(x,y);c.beginPath();c.rect(0,0,w,h);c.clip();paint(c,w,h);c.restore();
   return [(x+1)/2048,(y+1)/2048,(x+w-1)/2048,(y+h-1)/2048]
 }
 if(!b){
  for(let book of catalog){const i=book.id;out.front[i]=cell((i%12)*170,Math.floor(i/12)*234,170,234,(c,w,h)=>coverPrint(c,book,w,h))}
  for(let k=0;k<12;k++){
   out.back[k]=cell(k*170,1404,170,234,(c,w,h)=>coverPrint(c,catalog.find(b=>patterns[b.id]===k),w,h,true));
   out.spines[k]=cell(k*46,1638,46,300,(c,w,h)=>spinePrint(c,k,w,h));
   out.solid[k]=cell(k*46,1940,46,64,(c,w,h)=>{c.fillStyle=colors[k];c.fillRect(0,0,w,h);c.fillStyle='#ffdda955';c.fillRect(0,0,w,8)})
  }
  out.edge=cell(560,1638,206,404,paper);out.left=cell(778,1638,286,400,(c,w,h)=>pagePrint(c,w,h,null,0));out.right=cell(1070,1638,286,400,(c,w,h)=>pagePrint(c,w,h,null,1));
 }else{
  let k=patterns[b.id];
  for(let i=0;i<6;i++)out.paper[i]=cell((i%3)*490,Math.floor(i/3)*674,490,674,(c,w,h)=>pagePrint(c,w,h,b,i));
  out.front[b.id]=cell(1470,0,565,776,(c,w,h)=>coverPrint(c,b,w,h));
  out.back[k]=cell(1470,778,412,565,(c,w,h)=>coverPrint(c,b,w,h,true));
  out.spines[k]=cell(1890,780,110,530,(c,w,h)=>spinePrint(c,k,w,h));
  out.solid[k]=cell(0,1350,40,76,(c,w,h)=>{c.fillStyle=colors[k];c.fillRect(0,0,w,h)});
  out.edge=cell(60,1350,290,690,paper);out.left=cell(370,1350,470,665,(c,w,h)=>pagePrint(c,w,h,null,0));out.right=cell(850,1350,470,665,(c,w,h)=>pagePrint(c,w,h,null,1));
 }
 return out
}

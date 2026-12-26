'use strict';
/* Each corner travels through the same perspective projection, including
   covers, fore edges, the rotating boards, and each strip of the turning leaf. */
class BookEngine{
 constructor(canvas){
  this.el=canvas;
  let g;
  try{g=canvas.getContext('webgl',{alpha:true,antialias:true,premultipliedAlpha:true,preserveDrawingBuffer:false,powerPreference:'low-power'})}catch{}
  if(!g){this.ctx=canvas.getContext('2d');return}
  this.gl=g;
  const shader=(kind,src)=>{let s=g.createShader(kind);g.shaderSource(s,src);g.compileShader(s);if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s));return s};
  let vs=shader(g.VERTEX_SHADER,`
    attribute vec3 pos;attribute vec2 tex;attribute vec4 lamp;uniform vec2 screenSize;
    varying vec2 uv;varying vec4 light;
    void main(){float d=pos.z;vec2 ndc=pos.xy/screenSize*2.-1.;
      gl_Position=vec4(ndc.x*d,-ndc.y*d,d*.99995-.72,d);uv=tex;light=lamp;}`);
  let fs=shader(g.FRAGMENT_SHADER,`
    precision mediump float;uniform sampler2D sheet;
    varying vec2 uv;varying vec4 light;
    void main(){
      vec3 ink=texture2D(sheet,uv).rgb;
      float gilding=smoothstep(.33,.93,ink.r)*smoothstep(.11,.7,ink.g);
      vec3 color=pow(ink,vec3(.84))*light.r*vec3(1.01,1.00,.98)+vec3(1.,.94,.77)*(light.a*(.11+.42*gilding));
      color=mix(color,vec3(.70,.85,.97),light.g);
      gl_FragColor=vec4(color,light.b);
    }`);
  let p=this.program=g.createProgram();g.attachShader(p,vs);g.attachShader(p,fs);g.linkProgram(p);
  if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));g.useProgram(p);
  this.res=g.getUniformLocation(p,'screenSize');
  this.buf=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,this.buf);
  for(let [field,count,ofs] of [['pos',3,0],['tex',2,3],['lamp',4,5]]){
   let loc=g.getAttribLocation(p,field);g.enableVertexAttribArray(loc);g.vertexAttribPointer(loc,count,g.FLOAT,false,36,ofs*4)
  }
  g.enable(g.DEPTH_TEST);g.depthFunc(g.LEQUAL);g.enable(g.BLEND);g.blendFuncSeparate(g.SRC_ALPHA,g.ONE_MINUS_SRC_ALPHA,g.ONE,g.ONE_MINUS_SRC_ALPHA);
  this.pool=new Float32Array(54*5400);this.count=0
 }
 resize(w,h,dpr){
  this.w=w;this.h=h;this.dpr=dpr;this.el.width=Math.round(w*dpr);this.el.height=Math.round(h*dpr);
  if(this.gl){let g=this.gl;g.viewport(0,0,this.el.width,this.el.height);g.uniform2f(this.res,w,h)}
 }
 begin(sheet){
  this.sheet=sheet;this.count=0;
  if(this.ctx){this.ctx.resetTransform();this.ctx.clearRect(0,0,this.el.width,this.el.height);return}
  let g=this.gl;g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
  if(!sheet.tex){
   sheet.tex=g.createTexture();g.bindTexture(g.TEXTURE_2D,sheet.tex);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,sheet.canvas);
   g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.LINEAR);g.generateMipmap(g.TEXTURE_2D);
  }else g.bindTexture(g.TEXTURE_2D,sheet.tex);
 }
 free(sheet){if(this.gl&&sheet.tex)this.gl.deleteTexture(sheet.tex);sheet.canvas.width=1;sheet.canvas.height=1}
 finish(){
  if(this.ctx||!this.count)return;
  const g=this.gl;g.bufferData(g.ARRAY_BUFFER,this.pool.subarray(0,this.count),g.DYNAMIC_DRAW);g.drawArrays(g.TRIANGLES,0,this.count/9);this.count=0
 }
 vertex(a,u,v,light,glint){
  let p=this.pool,k=this.count;p[k++]=a[0];p[k++]=a[1];p[k++]=a[2];p[k++]=u;p[k++]=v;p[k++]=light;p[k++]=this.fog;p[k++]=this.alpha;p[k++]=glint;this.count=k
 }
 face(a,b,c,d,rect,light,glint=0,rotate=false){
  if((b[0]-a[0])*(d[1]-a[1])-(b[1]-a[1])*(d[0]-a[0])<.003)return;
  if(rotate){let q=a;a=d;d=c;c=b;b=q}
  if(this.ctx){this.list.push({a,b,c,d,rect,light,glint,z:a[2]+b[2]+c[2]+d[2]});return}
  if(this.count+54>this.pool.length)this.finish();
  let [u,v,s,t]=rect;
  this.vertex(a,u,v,light,glint);this.vertex(b,s,v,light,glint);this.vertex(c,s,t,light,glint);
  this.vertex(a,u,v,light,glint);this.vertex(c,s,t,light,glint);this.vertex(d,u,t,light,glint)
 }
 paint2d(){
  const g=this.ctx,k=this.dpr;
  this.list.sort((a,b)=>b.z-a.z);
  for(let {a,b,c,d,rect,light,glint} of this.list){
   const [u,v,s,t]=rect;
   const x=(b[0]-a[0]+c[0]-d[0])*.5,y=(b[1]-a[1]+c[1]-d[1])*.5,m=(d[0]-a[0]+c[0]-b[0])*.5,n=(d[1]-a[1]+c[1]-b[1])*.5;
   g.setTransform(x*k,y*k,m*k,n*k,(a[0]+c[0]-x-m)*.5*k,(a[1]+c[1]-y-n)*.5*k);g.globalAlpha=this.alpha;
   g.drawImage(this.sheet.canvas,u*2048,v*2048,(s-u)*2048,(t-v)*2048,-.003,-.002,1.006,1.004);
   if(light<.94){g.fillStyle='rgba(21,44,69,'+clamp(1-light)+')';g.fillRect(0,0,1,1)}
   if(this.fog+glint>.02){g.globalAlpha=this.alpha*clamp(this.fog+glint*.45);g.fillStyle='#c4e1f8';g.fillRect(0,0,1,1)}
  }
  g.globalAlpha=1
 }
 book(o){
  let {x,y,size,rx,ry,rz,open,b,alpha,fog}=o;
  const cx=this.w*.5,cy=this.h*.5,detail=o.detail,proj=detail?Math.max(this.w,this.h)*1.4:Math.max(this.w*.72,this.h*.95);
  const depth=proj/size;
  if(this.ctx)this.list=[];
  this.alpha=alpha;this.fog=fog;
  const tex=this.sheet,k=patterns[b.id],front=tex.front[b.id],back=tex.back[k],solid=tex.solid[k],spine=tex.spines[k],edge=tex.edge;
  const W=.722,T=.074+.012*(b.id%4),H=.5;
  const cr=Math.cos(rz),sr=Math.sin(rz),cp=Math.cos(rx),sp=Math.sin(rx),cu=Math.cos(ry),su=Math.sin(ry);
  const ax=cr*cu-sr*sp*su,ay=sr*cu+cr*sp*su,az=-cp*su;
  const bx=-sr*cp,by=cr*cp,bz=sp;
  const nx=cr*su+sr*sp*cu,ny=sr*su-cr*sp*cu,nz=cp*cu;
  const offset=o.offset??(open<.01?.5*W:0);
  const point=(u,v,z)=>{
   u-=offset;
   let s=depth-(u*az+v*bz+z*nz),q=depth/s;
   return [cx+(x-cx+(u*ax+v*bx+z*nx)*size)*q,cy+(y-cy+(u*ay+v*by+z*ny)*size)*q,s]
  };
  const light=(X,Y,Z)=>clamp(.93+.13*Z-.19*Y-.15*X,.68,1.18);
  const rim=detail?.035:clamp(.02+.14*Math.pow(1-Math.abs(nz),2)+(o.bright||0),0,.21);
  const face=(...args)=>this.face(...args);
  const rightLight=light(ax,ay,az),upLight=light(-bx,-by,-bz),downLight=light(bx,by,bz);
  let clickable=[];
  function block(start,end,h,low,high,ang,ft,bt,side,bind,cover=false){
   const ca=Math.cos(ang),sa=Math.sin(ang);
   let project=(u,v,z)=>point(u*ca-z*sa,v,z*ca+u*sa);
   let a=project(start,-h,high),b=project(end,-h,high),c=project(end,h,high),d=project(start,h,high);
   let e=project(start,-h,low),f=project(end,-h,low),g=project(end,h,low),j=project(start,h,low);
   let fx=nx*ca-ax*sa,fy=ny*ca-ay*sa,fz=nz*ca-az*sa;
   let sx=ax*ca+nx*sa,sy=ay*ca+ny*sa,sz=az*ca+nz*sa;
   let spec=detail?.038:rim+.135*Math.pow(Math.max(0,.8*fz-.55*fx-.18*fy),14);
   if(ft)face(a,b,c,d,ft,light(fx,fy,fz),cover?spec:.006);
   if(bt)face(f,e,j,g,bt,light(-fx,-fy,-fz),cover?spec:.006);
   face(b,f,g,c,side,light(sx,sy,sz)*.96,.02);
   face(e,a,d,j,bind,light(-sx,-sy,-sz),.04);
   face(e,f,b,a,side,upLight,.055,true);face(d,c,g,j,side,downLight*.95,.022,true);
   if(cover)clickable.push(a,b,c,d,e,f,g,j)
  }
  if(open<.001){
   if(size>34||detail){
    block(.003,W-.013,.487,-T+.012,T-.012,0,null,null,edge,spine);
    block(0,W,H,T-.012,T,0,front,null,solid,solid,true);
    block(0,W,H,-T,-T+.012,0,null,back,solid,solid,true);
    face(point(-.002,-H,-T),point(-.002,-H,T),point(-.002,H,T),point(-.002,H,-T),spine,light(-ax,-ay,-az),rim)
   }else block(0,W,H,-T,T,0,front,back,edge,spine,true);
  }else{
   const spread=o.spread||0,turn=o.turn||0;
   let left=detail?tex.paper[spread*2]:tex.left,right=detail?tex.paper[spread*2+1+(turn>0?2:0)]:tex.right;
   block(0,W,H,-T,-T+.013,0,solid,back,solid,solid,true);
   block(0,W,H,T-.013,T,open,front,solid,solid,solid,true);
   block(.002,W-.014,.483,-T+.013,0,0,right,null,edge,spine);
   block(.002,W-.014,.483,0,T-.013,open,null,left,edge,spine);
   function leaf(angle,bend,texFront,texBack,segments,zoff){
    const co=Math.cos(angle),si=Math.sin(angle);
    let l,r;
    for(let i=0;i<=segments;i++){
     let f=i/segments,w=f*(W-.018),rise=Math.sin(PI*f)*bend;
     let X=w*co-rise*si,Z=w*si+rise*co+zoff;
     const top=point(X,-.48,Z),bottom=point(X,.48,Z);
     if(i){
      let q=(i-1)/segments;
      let rect=(s,fr,to)=>[mix(s[0],s[2],fr),s[1],mix(s[0],s[2],to),s[3]];
      let illum=.93+.085*Math.sin(PI*f)-Math.abs(bend)*Math.cos(PI*f)*1.7;
      face(l,top,bottom,r,rect(texFront,q,f),illum,.022);
      face(top,l,r,bottom,rect(texBack,1-f,1-q),illum,.022)
     }
     l=top;r=bottom
    }
   }
   if(detail&&turn>0){
     let angle=PI*turn;
     leaf(angle,.111*Math.sin(angle)*Math.cos(angle),tex.paper[spread*2+1],tex.paper[spread*2+2],32,.003)
   }else if((detail&&open<PI-.03)||(!detail&&size>21)){
     let n=detail?6:3;
     for(let i=0;i<n;i++){
       const phase=(i+1)/(n+1),a=detail?mix(phase,phase<.55?.007:.993,Math.pow(open/PI,3)):clamp((i==1?.54+.23*Math.sin(o.flutter):i===0?.11:.91),.04,.96);
       leaf(a*open,.022*Math.sin(a*PI),tex.right,tex.left,detail?9:3,.002)
     }
   }
  }
  if(this.ctx)this.paint2d();
  if(!detail&&size>9&&alpha>.23){
   let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
   for(const p of clickable){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);y0=Math.min(y0,p[1]);y1=Math.max(y1,p[1])}
   o.hit=[x0,y0,x1,y1];o.poly=clickable;
  }
 }
}

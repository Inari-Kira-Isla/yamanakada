// Original educational logic, no production library data.
export const clamp=(n,a,b)=>Math.min(b,Math.max(a,n));
export function point(clientX,clientY,rect) {
 if(![clientX,clientY,rect.left,rect.top,rect.width,rect.height].every(Number.isFinite)||rect.width<=0||rect.height<=0)throw Error('invalid viewport');
 return {x:clamp((clientX-rect.left)/rect.width,0,1),y:clamp((clientY-rect.top)/rect.height,0,1)};
}
export function wave(x,y,cx,cy,phase,scale){
 if(![x,y,cx,cy,phase,scale].every(Number.isFinite)||scale<1||scale>12)throw Error('bad parameter');
 return Math.sin(Math.hypot(x-cx,y-cy)*scale*12-phase);
}
export const initialCatalog=()=>[{id:'LAB-101',rev:1,name:'合成波圈'},{id:'LAB-102',rev:1,name:'合成折射球'}];
export function appendVersion(rows,row){
 if(!Array.isArray(rows)||!row||!/^LAB-\d{3}$/.test(row.id)||!Number.isSafeInteger(row.rev)||row.rev<1||typeof row.name!=='string'||!row.name.trim())throw Error('invalid');
 const latest=rows.filter(x=>x.id===row.id).reduce((max,x)=>Math.max(max,x.rev),0);
 if(row.rev!==latest+1)throw Error('revision must append, never overwrite');
 return [...rows,{id:row.id,rev:row.rev,name:row.name}];
}
export function latestOnly(rows){const m=new Map;for(const row of rows){if(!m.has(row.id)||m.get(row.id).rev<row.rev)m.set(row.id,row)}return [...m.values()]}
const flags=['heart','star','home'], prefix='sr-motion-education-r1:';
export function readRating(storage,id){
 if(!/^LAB-\d{3}$/.test(id))throw Error('invalid id');
 try {let raw=storage.getItem(prefix+id);if(raw===null)return {status:'ready',rating:null};
 let x=JSON.parse(raw);if(!flags.includes(x))throw Error('bad value');return {status:'ready',rating:x};}
 catch{return {status:'unavailable',rating:null};}
}
export function setRating(storage,id,rating){
 if(!/^LAB-\d{3}$/.test(id)||!(rating===null||flags.includes(rating)))throw Error('bad value');
 try{if(rating===null)storage.removeItem(prefix+id);else storage.setItem(prefix+id,JSON.stringify(rating));
 const v=readRating(storage,id);return {ok:v.status==='ready'&&v.rating===rating,...v};}
 catch{return {ok:false,status:'unavailable',rating:null};}
}

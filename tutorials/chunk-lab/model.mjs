const encoder=new TextEncoder();
export async function digest(v){return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",encoder.encode(v))),b=>b.toString(16).padStart(2,"0")).join("")}
export async function fixture(){
 const chunks=["虛構藍紙","虛構紅紙","虛構白紙"];
 return {manifest:{version:2,entries:await Promise.all(chunks.map(async (content,index)=>({index,bytes:encoder.encode(content).length,sha256:await digest(content)})))},chunks};
}
// Teaching-only in-memory active reference, not a persistent or multiwriter database.
export async function verify(manifest,chunks){
 if(!manifest||manifest.version!==2||!Array.isArray(manifest.entries)||!Array.isArray(chunks)||manifest.entries.length!==3||chunks.length!==3)return "HOLD_COUNT";
 for(let i=0;i<3;i++){
  const e=manifest.entries[i],c=chunks[i];
  if(!e||e.index!==i||typeof c!=="string")return "HOLD_ORDER";
  if(encoder.encode(c).length!==e.bytes)return "HOLD_LENGTH";
  if(await digest(c)!==e.sha256)return "HOLD_HASH";
 }
 return "VERIFIED";
}
export async function release(current,manifest,chunks,simulateFault=false){
 // Copy candidate before await so mutation by caller cannot affect staged content.
 const stage=structuredClone({manifest,chunks});
 if(current.version!==1)return {status:"HOLD_VERSION",active:current};
 const status=await verify(stage.manifest,stage.chunks);
 if(status!=="VERIFIED")return {status,active:current};
 if(simulateFault)return {status:"HOLD_PRE_SWITCH",active:current};
 return {status:"SWITCHED",active:Object.freeze({version:stage.manifest.version,chunks:Object.freeze(stage.chunks)})};
}
export async function scenario(name){
 const {manifest,chunks}=await fixture();const current=Object.freeze({version:1,chunks:Object.freeze(["舊版合成紙"])});
 if(name==="swap")[chunks[0],chunks[1]]=[chunks[1],chunks[0]];
 if(name==="truncate")chunks.pop();
 if(name==="tamper")chunks[0]="虛構紫紙";
 if(name==="order")manifest.entries[0].index=2;
 return release(current,manifest,chunks,name==="fault");
}

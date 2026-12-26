// Completely fictional numerical exercise. No media, audio, external network or user data.
const finite=(v)=>typeof v==='number'&&Number.isFinite(v);
const hash=/^[a-f0-9]{64}$/;
export const MAX_TEACHING_RATE=1.12; // A conservative exercise threshold, not an FFmpeg technical limit.
export function slotPlan({slotMs,voiceMs,leadMs=150,tailMs=150}){
 if(![slotMs,voiceMs,leadMs,tailMs].every(v=>Number.isSafeInteger(v)&&v>=0)||slotMs<=leadMs+tailMs||voiceMs===0)return {status:'HOLD',reason:'invalid-slot'};
 const available=slotMs-leadMs-tailMs,required=voiceMs/available,applied=Math.max(1,required);
 return {status:applied>MAX_TEACHING_RATE?'REWRITE':applied>1?'CHECK-TEMPO':'FIT',availableMs:available,requiredRate:required,plannedRate:applied,estimatedVoiceMs:applied===1?voiceMs:available,actualMediaVerified:false};
}
export function timeReadback({slotMs,leadMs,tailMs,renderedMs}){
 if(![slotMs,leadMs,tailMs,renderedMs].every(v=>Number.isSafeInteger(v)&&v>=0)||renderedMs===0||slotMs<=leadMs+tailMs)return {status:'HOLD',reason:'invalid-readback'};
 return {status:renderedMs<=slotMs-leadMs-tailMs?'SIMULATED-FIT':'HOLD',remainingMs:slotMs-leadMs-tailMs-renderedMs,actualMediaVerified:false};
}
export function streamEvidence({originalHash,outputHash,originalFrames,outputFrames,originalMs,outputMs}){
 if(typeof originalHash!=='string'||typeof outputHash!=='string'||!hash.test(originalHash)||!hash.test(outputHash)||![originalFrames,outputFrames,originalMs,outputMs].every(v=>Number.isSafeInteger(v)&&v>0))return {status:'HOLD',reason:'missing-evidence',actualMediaVerified:false};
 return {status:originalHash===outputHash&&originalFrames===outputFrames&&originalMs===outputMs?'SYNTHETIC-MATCH':'HOLD',actualMediaVerified:false};
}
export function backgroundGate({kind,referenceUsable=false,asrOverlap=null,vadSpeechMs=null,earReview=false}){
 if(kind==='silent')return {status:'SILENT-OPTION',actualMediaVerified:false};
 if(kind==='mixed'||kind==='unknown')return {status:'HOLD',reason:'mixed-or-unknown-source',actualMediaVerified:false};
 if(kind==='stem')return {status:earReview?'SIMULATED-CANDIDATE':'HOLD',reason:'authorized-stem-still-needs-review',actualMediaVerified:false};
 if(kind!=='estimate'||!referenceUsable||typeof asrOverlap!=='number'||!finite(asrOverlap)||asrOverlap<0||asrOverlap>1||!Number.isSafeInteger(vadSpeechMs)||vadSpeechMs<0)return {status:'HOLD',reason:'missing-or-unusable-reference',actualMediaVerified:false};
 // Exercise's conservative gate: machine signal can never replace listening.
 return {status:asrOverlap===0&&vadSpeechMs===0&&earReview?'SIMULATED-CANDIDATE':'HOLD',reason:'estimate-not-original-stem',actualMediaVerified:false};
}
export function levelPlan({voiceRms,backgroundRms,voicePeak,backgroundPeak}){
 if(![voiceRms,backgroundRms].every(v=>finite(v)&&v<=0&&v>=-100)||![voicePeak,backgroundPeak].every(v=>finite(v)&&v>=0&&v<=1))return {status:'HOLD',reason:'invalid-level'};
 if(10**(voiceRms/20)>voicePeak+1e-9||10**(backgroundRms/20)>backgroundPeak+1e-9)return {status:'HOLD',reason:'inconsistent-rms-peak'};
 const conservativePeak=voicePeak+backgroundPeak,delta=voiceRms-backgroundRms;
 return {status:conservativePeak>1?'HOLD-PEAK':delta<12?'CHECK-BALANCE':'SIMULATED-LEVEL',relativeDb:delta,conservativePeak,actualMediaVerified:false};
}
export const examples={
 base:{slotMs:5000,voiceMs:4400,leadMs:200,tailMs:200,renderedMs:4400,voiceRms:-18,backgroundRms:-34,voicePeak:.65,backgroundPeak:.18},
 tight:{slotMs:5000,voiceMs:4900,leadMs:200,tailMs:200,renderedMs:4600},
 tooLong:{slotMs:5000,voiceMs:6200,leadMs:200,tailMs:200,renderedMs:6200}
};
// These are fictional hash placeholders for the UI; the test uses real SHA-256 of synthetic byte strings.
export const sampleHashA='a'.repeat(64),sampleHashB='b'.repeat(64);

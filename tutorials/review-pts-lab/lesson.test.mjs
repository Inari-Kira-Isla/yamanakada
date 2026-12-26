import test from 'node:test';import assert from 'node:assert/strict';
import{earlier,revised,locate,compare,scenarios}from './lesson.mjs';
for(const s of scenarios)test(s.name,()=>{const x=compare(s.a,s.b,s.t1,s.t2);assert.equal(x.status,s.expect);assert.equal(x.decodedPtsVerified,false)});
test('同一素材不同來源時間亦不同',()=>assert.equal(compare(earlier,revised,2000,7100).status,'different'));
test('未知、間隙、非法數值不通過',()=>{assert.equal(locate(revised,5000).status,'gap');assert.equal(compare([null],revised,2000,7000).status,'HOLD');assert.equal(locate(revised,Infinity).status,'invalid')});
test('undefined === undefined 不等於有來源識別',()=>{const a={},b={};assert.equal(a.asset===b.asset,true);assert.equal(compare([{media:a,from:0,to:2,source:0,rate:1}],[{media:b,from:0,to:2,source:0,rate:1}],1,1).status,'HOLD')});

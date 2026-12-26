import test from 'node:test';import assert from 'node:assert/strict';import {point,wave,initialCatalog,appendVersion,latestOnly,readRating,setRating}from './model.mjs';
function memory(){let m=new Map;return{getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}}
test('pointer maps CSS rect',()=>assert.deepEqual(point(70,40,{left:20,top:10,width:100,height:60}),{x:.5,y:.5}));
test('outside clamped',()=>assert.deepEqual(point(-50,500,{left:0,top:0,width:200,height:100}),{x:0,y:1}));
test('zero rect rejects',()=>assert.throws(()=>point(0,0,{left:0,top:0,width:0,height:1})));
test('density changes state',()=>assert.notEqual(wave(.5,.5,0,0,0,1),wave(.5,.5,0,0,0,8)));
test('density outside range rejects',()=>assert.throws(()=>wave(0,0,0,0,0,13)));
test('append retains original',()=>{let a=initialCatalog(),b=appendVersion(a,{id:'LAB-101',rev:2,name:'new'});assert.equal(a.length,2);assert.equal(b.length,3);assert.equal(latestOnly(b)[0].rev,2)});
test('duplicate revision rejects',()=>assert.throws(()=>appendVersion(initialCatalog(),{id:'LAB-101',rev:1,name:'bad'})));
test('revision skip rejects',()=>assert.throws(()=>appendVersion(initialCatalog(),{id:'LAB-101',rev:3,name:'bad'})));
test('persist keyed ID across reload/version/sort',()=>{let s=memory();assert.equal(setRating(s,'LAB-101','star').ok,true);let c=appendVersion(initialCatalog(),{id:'LAB-101',rev:2,name:'new'});c.reverse();assert.equal(latestOnly(c).find(x=>x.id==='LAB-101').rev,2);assert.equal(readRating(s,'LAB-101').rating,'star');assert.equal(readRating(s,'LAB-102').rating,null)});
test('clear only selected rating',()=>{let s=memory();setRating(s,'LAB-101','star');setRating(s,'LAB-102','home');assert.equal(setRating(s,'LAB-101',null).ok,true);assert.equal(readRating(s,'LAB-102').rating,'home')});
test('storage inaccessible must not claim ready',()=>{let s={getItem(){throw Error('blocked')},setItem(){throw Error('blocked')}};assert.equal(readRating(s,'LAB-101').status,'unavailable');assert.equal(setRating(s,'LAB-101','heart').ok,false)});
test('corruption is not no rating',()=>{let s=memory();s.setItem('sr-motion-education-r1:LAB-101','broken');assert.equal(readRating(s,'LAB-101').status,'unavailable')});

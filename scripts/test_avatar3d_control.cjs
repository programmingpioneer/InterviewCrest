const test=require('node:test');
const assert=require('node:assert/strict');
const {createAvatarController}=require('../app/static/avatar3d-control.js');
test('identity change cancels old load and cannot display a stale avatar',async()=>{
 const resolvers={},disposed=[],states=[];
 const c=createAvatarController((id,signal)=>new Promise(resolve=>{resolvers[id]={resolve,signal}}),()=>true,(state,id)=>states.push([state,id]));
 const a=c.select('alex');const b=c.select('maya');
 assert.equal(resolvers.alex.signal.aborted,true);
 resolvers.alex.resolve({dispose:()=>disposed.push('alex')});await a;
 resolvers.maya.resolve({dispose:()=>disposed.push('maya')});await b;
 assert.deepEqual(disposed,['alex']);assert.deepEqual(states.at(-1),['ready','maya']);
 c.dispose();assert.deepEqual(disposed,['alex','maya']);
});
test('low-resource device never loads a 3D model; failure keeps fallback',async()=>{
 let calls=0;const states=[];
 const low=createAvatarController(()=>{calls++},()=>false,(state,id)=>states.push([state,id]));
 await low.select('alex');assert.equal(calls,0);assert.deepEqual(states.at(-1),['fallback','alex']);
 const fail=createAvatarController(async()=>{calls++;throw Error('unavailable')},()=>true,(state,id)=>states.push([state,id]));
 await fail.select('alex');await fail.select('alex');assert.equal(calls,1);assert.deepEqual(states.at(-1),['fallback','alex']);
});
test('audio uses current model only and stop releases its local visual branch',async()=>{
 const events=[];
 const c=createAvatarController(async id=>({dispose:()=>events.push('disposed '+id),attachAudio:(ctx,source)=>events.push(source),stopAudio:()=>events.push('stop'),pose:(w,h)=>events.push([w,h])}),()=>true,()=>{});
 c.attachAudio({},'before');await c.select('alex');c.attachAudio({},'existing source');c.pose(16,4);c.stopAudio();
 assert.deepEqual(events,['existing source',[16,4],'stop']);
});
test('audio warmup and attachment return awaitable results only for selected renderer',async()=>{
 const c=createAvatarController(async()=>({dispose(){},prepareAudio:async()=>true,attachAudio:async()=>true}),()=>true,()=>{});
 assert.equal(await c.attachAudio({},{}),undefined);await c.select('alex');
 assert.equal(await c.prepareAudio({}),true);assert.equal(await c.attachAudio({},{}),true);
});

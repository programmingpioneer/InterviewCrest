const test=require('node:test');
const assert=require('node:assert/strict');
const {waitForReady}=require('../app/static/setup-preparation.js');
const url='/guest/studio/'+'a'.repeat(32);
const result=(status,question_count=6,extra={})=>({url,preparation:{status,question_count},...extra});
test('ready plan proceeds immediately without status requests',async()=>{
 const ready=result('ready');const got=await waitForReady(ready,6,()=>{throw Error('unnecessary request')});assert.equal(got,ready);
});
test('pending plan remains in setup until same completed plan is verified',async()=>{
 let calls=0,t=0,updates=0;
 const got=await waitForReady(result('pending'),6,async(path)=>{assert.equal(path,'/api/v1/guest-interviews/'+'a'.repeat(32)+'/preparation');return result(++calls===2?'ready':'pending');},{now:()=>t,sleep:async(ms)=>{t+=ms},onPending:()=>{updates++}});
 assert.equal(calls,2);assert.equal(updates,2);assert.equal(got.preparation.status,'ready');
});
test('timeout and wrong session or incomplete plan never grant room navigation',async()=>{
 let t=0;
 await assert.rejects(waitForReady(result('pending'),6,async()=>result('pending'),{now:()=>t,sleep:async(ms)=>{t+=ms},timeoutMs:1600}),/saved|retry/i);
 await assert.rejects(waitForReady(result('pending'),6,async()=>({...result('ready'),url:'/guest/studio/'+'b'.repeat(32)}),{sleep:async()=>{}}),/plan|session/i);
 await assert.rejects(waitForReady(result('ready',3),6,async()=>result('ready')),/plan/i);
});

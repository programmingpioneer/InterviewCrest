const test=require('node:test');
const assert=require('node:assert/strict');
const {createWarmup}=require('../app/static/voice-warmup.js');

test('one low-priority warmup at a time and each next slot attempted once',async()=>{
 let calls=[], resolve;
 const controller=createWarmup((index,voice,signal)=>{calls.push({index,voice,signal});return new Promise(r=>resolve=r);});
 assert.equal(controller.warm(2,'austin'),true);
 assert.equal(controller.warm(2,'austin'),false);
 assert.equal(controller.warm(3,'austin'),false);
 await Promise.resolve();
 assert.equal(calls.length,1);
 resolve();await new Promise(r=>setImmediate(r));
 assert.equal(controller.warm(2,'austin'),false);
 assert.equal(controller.warm(3,'austin'),true);
 await Promise.resolve();
 assert.equal(calls.length,2);
 controller.cancel();
 assert.equal(calls[1].signal.aborted,true);
});

test('cancel before start prevents fetch, failure never retries the same slot',async()=>{
 let calls=0;
 const controller=createWarmup(async()=>{calls++;throw Error('synthetic network failure');});
 assert.equal(controller.warm(1,'austin'),true);
 controller.cancel();
 await new Promise(r=>setImmediate(r));
 assert.equal(calls,0);
 assert.equal(controller.warm(1,'austin'),false);
 assert.equal(controller.warm(2,'austin'),true);
 await new Promise(r=>setImmediate(r));
 assert.equal(calls,1);
 assert.equal(controller.warm(2,'austin'),false);
});

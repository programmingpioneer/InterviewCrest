import test from 'node:test';
import assert from 'node:assert/strict';
import {createSpeechMotion} from '../app/static/avatar3d-v1/speech-motion.mjs';
test('speech onset creates bounded asymmetric shoulder and arm gesture',()=>{
 const m=createSpeechMotion();m.sample(0,false,0);m.sample(100,true,.65);const p=m.sample(450,true,.65);
 assert.ok(Math.abs(p.leftArmPitch)+Math.abs(p.rightArmPitch)>.02);
 assert.ok(p.leftArmPitch!==p.rightArmPitch);
 assert.ok(Math.max(...Object.values(p).map(Math.abs))<=.35);
});
test('speech pause returns arms to neutral; next phrase uses opposite side',()=>{
 const m=createSpeechMotion();m.sample(0,true,.8);const a=m.sample(400,true,.8);
 m.sample(1300,false,0);m.sample(2300,false,0);const idle=m.sample(3000,false,0);
 assert.ok(Math.abs(idle.leftArmPitch)+Math.abs(idle.rightArmPitch)<.01);
 m.onset(3200);m.sample(3200,true,.8);const b=m.sample(3600,true,.8);
 assert.ok((a.leftArmPitch-a.rightArmPitch)*(b.leftArmPitch-b.rightArmPitch)<0);
});
test('reduced motion is static and invalid energy cannot produce NaN',()=>{
 const m=createSpeechMotion();const q=m.sample(100,true,NaN,true);
 assert.ok(Object.values(q).every(x=>x===0));
 assert.ok(Object.values(m.sample(120,true,NaN)).every(Number.isFinite));
});

import {createFaceMotion,createFrameBudget} from '../app/static/avatar3d-v1/speech-motion.mjs';
test('face blinks naturally at non-fixed intervals and remains bounded',()=>{
 const face=createFaceMotion(19),peaks=[];let prior=false;
 for(let t=0;t<=25000;t+=25){const p=face.sample(t,false,0);assert.ok(Object.values(p).every(Number.isFinite));assert.ok(p.blink>=0&&p.blink<=1);if(p.blink>.6&&!prior)peaks.push(t);prior=p.blink>.6}
 assert.ok(peaks.length>=3&&peaks.length<=10);assert.ok(new Set(peaks.slice(1).map((x,i)=>x-peaks[i])).size>=2);
});
test('speech emphasis changes brows and cheeks without overriding viseme jaw; reduction neutralizes spatial motion',()=>{
 const face=createFaceMotion(7);face.sample(0,false,0);let peak=0,cheek=0;
 for(let t=50;t<1000;t+=50){const p=face.sample(t,true,.9);peak=Math.max(peak,p.brow);cheek=Math.max(cheek,p.cheek);assert.ok(!('jawOpen' in p))}
 assert.ok(peak>.08&&cheek>.01);
 const quiet=face.sample(1050,true,1,true);assert.equal(quiet.blink,0);assert.equal(quiet.headPitch,0);assert.equal(quiet.gazeX,0);assert.equal(quiet.cheek,0);
});
test('phrase accents animate wrist and finger flex and relax smoothly',()=>{
 const m=createSpeechMotion();m.sample(0,false,0);let peak=0;
 for(let t=100;t<1400;t+=40){const p=m.sample(t,true,.85);peak=Math.max(peak,Math.abs(p.leftWrist),Math.abs(p.rightWrist),p.leftFinger,p.rightFinger);assert.ok(Object.values(p).every(Number.isFinite))}
 assert.ok(peak>.02);const rest=m.sample(3200,false,0);assert.ok(Math.abs(rest.leftWrist)+Math.abs(rest.rightWrist)+rest.leftFinger+rest.rightFinger<.02);
 assert.ok(Object.values(m.sample(3400,true,1,true)).every(x=>x===0));
});
test('sustained heavy rendering reduces quality before allowing fallback',()=>{
 const b=createFrameBudget();let mode='high';
 for(let i=0;i<25;i++)mode=b.sample(100);
 assert.equal(mode,'light');
 for(let i=0;i<28;i++)mode=b.sample(160);
 assert.equal(mode,'fallback');
 const healthy=createFrameBudget();for(let i=0;i<60;i++)assert.equal(healthy.sample(34),'high');
});

test('skin micro-detail affects only the central skin atlas, never original color',async()=>{
 const {skinPixel}=await import('../app/static/avatar3d-v1/studio-skin.mjs');
 const base=[128,128,255],albedo=[178,125,98];
 const face=skinPixel(.51,.74,albedo,base,41);
 assert.ok(face.roughness>=.71&&face.roughness<=.88);
 assert.ok(face.normal[0]>=124&&face.normal[0]<=132);
 assert.notDeepEqual(face.normal,base);
 assert.deepEqual(skinPixel(.08,.08,[22,18,19],base,41).normal,base);
 assert.deepEqual(skinPixel(.51,.74,[18,16,15],base,41).normal,base);
 assert.deepEqual(albedo,[178,125,98]);assert.deepEqual(base,[128,128,255]);
});
import {conversationPhase,renderInterval,createAttentionMotion} from '../app/static/avatar3d-v1/speech-motion.mjs';
test('conversation state is derived only from actual turn state and playback',()=>{
 assert.equal(conversationPhase({callState:'active',listening:'true'},false),'listening');
 assert.equal(conversationPhase({callState:'active',saving:'true',listening:'true'},false),'thinking');
 assert.equal(conversationPhase({callState:'active',recovering:'true',listening:'true'},false),'idle');
 assert.equal(conversationPhase({callState:'active',listening:'true'},true),'speaking');
 assert.equal(conversationPhase({callState:'paused',listening:'true'},false),'idle');
});
test('listening nods are subtle, occasional and never simulate speech',()=>{
 const m=createAttentionMotion();let peaks=0,max=0,prior=false;
 for(let t=0;t<16000;t+=40){const p=m.sample(t,'listening');max=Math.max(max,p.pitch);if(p.pitch>.035&&!prior)peaks++;prior=p.pitch>.035;assert.ok(Math.abs(p.yaw)<.06)}
 assert.ok(max>.035&&max<.10);assert.ok(peaks>=1&&peaks<=4);
 const reduced=m.sample(17000,'thinking',true);assert.deepEqual(reduced,{pitch:0,yaw:0});
});
test('camera coexistence reduces idle renderer cadence but speaking remains real-time',()=>{
 assert.equal(renderInterval('high','speaking',false),1000/30);
 assert.equal(renderInterval('light','speaking',true),40);
 assert.equal(renderInterval('light','listening',true),50);
 assert.ok(renderInterval('high','idle',true)>renderInterval('high','speaking',true));
});
test('new phrase never snaps a residual gesture to the opposite hand',()=>{
 const m=createSpeechMotion();let before;
 for(let t=0;t<=1100;t+=20)before=m.sample(t,true,.85);
 m.onset(1101);const after=m.sample(1101,true,.85);
 assert.ok(Math.abs(after.leftElbow-before.leftElbow)<.018);
 assert.ok(Math.abs(after.rightElbow-before.rightElbow)<.018);
 assert.ok(Math.abs(after.chestRoll-before.chestRoll)<.008);
});
test('speech expression settles rather than jumping when audio pauses',()=>{
 const m=createFaceMotion(7);let before;
 for(let t=0;t<=500;t+=20)before=m.sample(t,true,.9);
 const after=m.sample(501,false,0);
 assert.ok(Math.abs(after.headPitch-before.headPitch)<.004);
 assert.ok(Math.abs(after.brow-before.brow)<.005);
});
test('animation cadence preserves 25fps at 60Hz without catch-up bursts',async()=>{
 const {createRenderClock}=await import('../app/static/avatar3d-v1/speech-motion.mjs');
 const clock=createRenderClock();let count=0;
 for(let i=0;i<120;i++)if(clock.step(i*1000/60,40)!==null)count++;
 assert.ok(count>=48&&count<=51,count);
 assert.ok(clock.step(10000,40)!==null);
 assert.equal(clock.step(10001,40),null);
 clock.reset();assert.equal(clock.step(20000,40),40);
});

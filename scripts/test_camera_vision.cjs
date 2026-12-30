const test=require('node:test');
const assert=require('node:assert/strict');
const {faceBounds,frameIssue,frameWatchdog,cameraConstraints,poseGuidance,personConfidenceMask}=require('../app/static/face-detector/vision-geometry.js');
const {normalizeFilter,sessionFilter,previewGain}=require('../app/static/camera-look.js');
test('landmarks yield only bounded geometry, never landmark arrays',()=>{
 const f=faceBounds([{x:.25,y:.25},{x:.75,y:.65},{x:.5,y:.45}]);
 assert.equal(f.x,.5);assert.equal(f.y,.45);assert.equal(f.w,.5);assert.equal(f.h,.4);
 assert.equal(faceBounds([{x:NaN,y:.3}]),null);
 assert.equal(faceBounds([{x:-1,y:.4},{x:2,y:.5}]),null);
 assert.equal(faceBounds([{x:.1,y:.1},{x:.1,y:.1}]),null);
});
test('one face framing and multiple people remain distinguishable',()=>{
 assert.equal(frameIssue(null,0),'missing');
 assert.equal(frameIssue(null,2),'multiple');
 assert.equal(frameIssue({x:.15,y:.4,w:.3,h:.4},1),'outside');
 assert.equal(frameIssue({x:.5,y:.5,w:.3,h:.15},1),'small');
 assert.equal(frameIssue({x:.5,y:.5,w:.3,h:.4},1),'centered');
 assert.equal(frameIssue(null,1),'unknown');
});
test('freeze is elapsed time without new decoded frame, not still subject',()=>{
 const w=frameWatchdog(5000);
 assert.equal(w.observe(1,0),false);
 assert.equal(w.observe(1,4999),false);
 assert.equal(w.observe(1,5000),true);
 assert.equal(w.observe(2,5001),false);
 w.reset();
 assert.equal(w.observe(2,20000),false);
});
test('quality constraints prefer 720p and retain 480p low-device option',()=>{
 assert.equal(cameraConstraints(false).width.ideal,1280);
 assert.equal(cameraConstraints(false).height.ideal,720);
 assert.equal(cameraConstraints(true).height.ideal,480);
 assert.equal(cameraConstraints(true).frameRate.max,30);
 assert.equal(cameraConstraints(false).facingMode.ideal,'user');
});
test('blur choice is session-scoped and explicitly selected',()=>{
 assert.equal(normalizeFilter('blur'),'blur');
 assert.equal(sessionFilter({id:'a',filter:'blur'},'a'),'blur');
 assert.equal(sessionFilter({id:'a',filter:'blur'},'b'),'original');
});

test('pose only gives optional camera framing, never a score or confidence claim',()=>{
 const points=Array.from({length:33},()=>({x:.5,y:.5,visibility:0}));
 points[11]={x:.22,y:.6,visibility:.95};points[12]={x:.78,y:.61,visibility:.91};
 assert.equal(poseGuidance(points,1),'centered');
 points[12].x=.99;assert.equal(poseGuidance(points,1),'shoulders');
 points[12]={x:.78,y:.92,visibility:.91};assert.equal(poseGuidance(points,1),'level');
 points[12].visibility=.3;assert.equal(poseGuidance(points,1),'unknown');
 assert.equal(poseGuidance(points,2),'unknown');
 assert.equal(poseGuidance(null,0),'unknown');
});

test('bounded auto-lighting corrects scene exposure without skin-tone classification',()=>{
 const dim=new Uint8ClampedArray([35,35,35,255,40,40,40,255]);
 const bright=new Uint8ClampedArray([240,240,240,255,230,230,230,255]);
 const balanced=new Uint8ClampedArray([120,120,120,255,130,130,130,255]);
 assert.ok(previewGain(dim,1)>1&&previewGain(dim,1)<=1.18);
 assert.ok(previewGain(bright,1)<1&&previewGain(bright,1)>=.94);
 assert.equal(previewGain(balanced,1),1);
 assert.equal(previewGain(null,1),1);
});

test('foreground confidence preserves person rather than inverted background',()=>{
 assert.deepEqual([...personConfidenceMask(new Float32Array([0,.99,.9,.01]),2,2)],[0,255,255,0]);
 assert.equal(personConfidenceMask(new Float32Array([0,NaN,1,0]),2,2),null);
 assert.equal(personConfidenceMask(new Float32Array([0,0,0,0]),2,2),null);
 assert.equal(personConfidenceMask(new Float32Array([1,1,1,1]),2,2),null);
 assert.equal(personConfidenceMask(new Float32Array(4),300,300),null);
 const alpha=personConfidenceMask(new Float32Array([0,.5,.9,0]),2,2);
 assert.ok(alpha[1]>100&&alpha[1]<155);
});
test('vision workload yields to 3D and audio on small devices while preserving fresh framing',()=>{
 const {visionCadence}=require('../app/static/face-detector/vision-geometry.js');
 assert.deepEqual(visionCadence({avatar:false,compact:false,workerMs:30}),{detectMs:350,drawMs:66,maxEdge:480});
 const shared=visionCadence({avatar:true,compact:true,workerMs:30});
 assert.ok(shared.detectMs>=450&&shared.detectMs<=800);
 assert.ok(shared.drawMs>=85&&shared.maxEdge<=400);
 const slow=visionCadence({avatar:true,compact:true,workerMs:350});
 assert.ok(slow.detectMs>=shared.detectMs&&slow.detectMs<=1000);
});
test('scene exposure protects highlight detail in backlit rooms and never changes hue',()=>{
 const {sceneExposure}=require('../app/static/camera-look.js');
 const backlit=new Uint8ClampedArray(Array.from({length:10},(_,i)=>i<8?[25,25,25,255]:[250,250,250,255]).flat());
 const s=sceneExposure(backlit,1);
 assert.equal(s.light,'backlit');assert.ok(s.gain<=1);assert.ok(s.studioGain<=1);
 const dim=sceneExposure(new Uint8ClampedArray([40,40,40,255,48,48,48,255]),1);
 assert.equal(dim.light,'dim');assert.ok(dim.gain>1&&dim.gain<=1.18);
 assert.ok(dim.studioGain>=dim.gain&&dim.studioGain<=1.18);
 assert.deepEqual(sceneExposure(null),{gain:1,studioGain:1,light:'unknown'});
});
test('face framing handles overly close camera and stabilizes small position jitter without ghosting',()=>{
 const {createFaceTrack}=require('../app/static/face-detector/vision-geometry.js');
 assert.equal(frameIssue({x:.5,y:.5,w:.6,h:.86},1),'close');
 const tracker=createFaceTrack();
 const a={x:.5,y:.5,w:.3,h:.4},b={...a,x:.515},c={...a,x:.72};
 assert.deepEqual(tracker.update(a),a);
 const stable=tracker.update(b);assert.ok(stable.x>a.x&&stable.x<b.x);
 assert.deepEqual(tracker.update(c),c);
 assert.equal(tracker.update(null),null);
});
test('stable foreground mask retains soft boundaries but never drags a moved subject',()=>{
 const {createMaskTrack}=require('../app/static/face-detector/vision-geometry.js');
 const m=createMaskTrack(),a=new Uint8Array([0,128,255,0]),b=new Uint8Array([0,100,255,0]),moved=new Uint8Array([255,0,0,255]);
 assert.deepEqual(m.update(a,2,2,true),a);
 const result=m.update(b,2,2,true);assert.ok(result[1]>100&&result[1]<128);
 assert.deepEqual(m.update(moved,2,2,false),moved);
 m.reset();assert.deepEqual(m.update(b,2,2,true),b);
});
test('guidance is delayed until stable and clears promptly when corrected',()=>{
 const {createGuidance}=require('../app/static/face-detector/vision-geometry.js');
 const g=createGuidance();
 assert.equal(g.update('Center',0),'');
 assert.equal(g.update('Center',899),'');
 assert.equal(g.update('Center',900),'Center');
 assert.equal(g.update('',1000),'Center');
 assert.equal(g.update('',1400),'');
 assert.equal(g.update('Bright',1410),'');
 g.reset();assert.equal(g.update('',1500),'');
});
test('camera selection maps to explicit local device constraints; invalid selection is safe default',()=>{
 const {cameraConstraints,normalizeCameraChoice,sessionCameraChoice}=require('../app/static/face-detector/vision-geometry.js');
 assert.deepEqual(cameraConstraints(false,'front').facingMode,{exact:'user'});
 assert.deepEqual(cameraConstraints(false,'rear').facingMode,{exact:'environment'});
 assert.deepEqual(cameraConstraints(true,'device:camera-1').deviceId,{exact:'camera-1'});
 assert.equal(cameraConstraints(true,'device:camera-1').height.ideal,480);
 assert.equal(normalizeCameraChoice('other'), 'default');
 assert.equal(sessionCameraChoice({id:'a',choice:'rear'},'b'),'default');
 assert.equal(sessionCameraChoice({id:'a',choice:'rear'},'a'),'rear');
});
test('sustained nonzero frame drops request lower camera quality only once',()=>{
 const {createQualityMonitor}=require('../app/static/face-detector/vision-geometry.js');
 const q=createQualityMonitor(false);
 assert.equal(q.observe(0,1600),false);
 assert.equal(q.observe(36,1600),false);
 for(let i=0;i<2;i++)assert.equal(q.observe(15,1600),false);
 assert.equal(q.observe(15,1600),true);
 assert.equal(q.observe(15,1600),false);
 assert.equal(createQualityMonitor(true).observe(15,1600),false);
});
test('soft skin and blur intensity remain bounded, 0 disables cosmetic overlay, settings are session scoped',()=>{
 const {filterStrength,sessionStrengths,filterParameters}=require('../app/static/camera-look.js');
 assert.equal(filterStrength(-20),0);assert.equal(filterStrength(130),100);
 assert.equal(filterStrength('bad'),55);assert.equal(filterStrength(null),55);
 assert.deepEqual(sessionStrengths({id:'x',strengths:{soft:90,blur:30}},'z'),{soft:55,blur:55});
 assert.deepEqual(sessionStrengths({id:'x',strengths:{soft:90,blur:30}},'x'),{soft:90,blur:30});
 const min=filterParameters(0,0,100,480),max=filterParameters(100,100,100,480);
 assert.equal(min.skinOpacity,0);assert.equal(min.blurRadius,0);
 assert.ok(max.skinOpacity<=.66&&max.skinOpacity>.5&&max.skinRadius<=3);
 assert.ok(max.blurRadius<=18&&max.blurRadius>=12);
});

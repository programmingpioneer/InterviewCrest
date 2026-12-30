/* Original rigged digital interviewers. Mouth shapes follow audio-clock visemes.
   Browser voices use their real word-boundary events where available. */
(() => {
 "use strict";
 const host=document.querySelector("[data-interviewer-avatar]");
 if(!host)return;
 const reduced=matchMedia("(prefers-reduced-motion: reduce)");
 // Keep the original 2D companion on limited devices, data-saving connections,
 // reduced-motion preferences, unknown voices, or failed 3D initialization.
 const suitable=key=>["alex","maya"].includes(key)&&!document.hidden&&!reduced.matches&&
  (!navigator.deviceMemory||navigator.deviceMemory>=4)&&(!navigator.hardwareConcurrency||navigator.hardwareConcurrency>=4)&&
  !navigator.connection?.saveData&&!["slow-2g","2g"].includes(navigator.connection?.effectiveType);
 const visual=window.ICAvatar3DControl?.createAvatarController(async(key,signal)=>{
  const module=await import("/v2-static/avatar3d-v1/interviewer.mjs?v=fluid-1");
  if(signal.aborted)return null;
  return module.createInterviewer(host,key,signal);
 },suitable,state=>{host.dataset.avatarMode=state==="ready"?"3d":state==="loading"?"loading":"fallback"});

 const voices={
  alex:{name:"Alex",skin:"#bb8871",light:"#ecc2a6",shadow:"#8d5a49",hair:"#28252b",hairLight:"#4a4446",jacket:"#263c53",jacketLight:"#3e5670",shirt:"#ebeff2",iris:"#44392f",lip:"#a86c60"},
  maya:{name:"Maya",skin:"#b98668",light:"#efbf98",shadow:"#8d5947",hair:"#382b2b",hairLight:"#655048",jacket:"#334759",jacketLight:"#4e6173",shirt:"#efe1d2",iris:"#57443b",lip:"#ad6867"}
 };
 let identity="alex",audio=null,raf=0,shape=[16,0.8],target=[16,0.8],resetTimer=0,blinkTimer=0,lastCue=-1, lastFrame=0;
 const ids={mouth:null,lips:null,teeth:null,eyes:[]};
 function portrait(key){
  // Original vector artwork: fictional adult professional interviewers.
  // Fixed mouth coordinates and eye hooks stay aligned to the existing speech rig.
  const v=voices[key],female=key==="maya";
  const hairBack="";
  const frontHair=female?
   "<g data-female-hijab><path d='M120 14C86 13 65 39 62 74L55 123Q49 151 33 172Q30 193 48 208Q120 224 192 208Q211 193 207 172Q191 151 185 123L178 74C175 39 154 13 120 14Z M120 45C90 46 80 62 80 83L82 102Q84 122 99 137Q111 149 120 149Q129 149 141 137Q156 122 158 102L160 83C160 62 150 46 120 45Z' fill='url(#ic-scarf)' fill-rule='evenodd'/><path d='M69 73Q72 43 105 36Q132 29 156 47M65 111Q66 143 96 158Q143 182 183 148M52 163Q85 195 134 190Q171 187 195 170M50 186Q112 222 187 190' stroke='#d8c68c' stroke-opacity='.38' stroke-width='2' fill='none' stroke-linecap='round'/><path d='M75 126Q90 171 147 167Q166 164 178 154M65 177Q107 206 154 198' stroke='#5b5547' stroke-opacity='.65' stroke-width='3' fill='none' stroke-linecap='round'/></g>":
   "<path d='M75 82Q67 64 74 45Q82 21 111 18Q138 13 156 25Q181 36 172 65L167 80L160 61Q150 50 139 40Q118 59 88 60L81 82Z' fill='url(#ic-hair)'/><path d='M80 43Q99 22 133 25Q151 26 163 41M84 50Q110 33 138 32M98 25Q128 17 148 31' stroke='#999398' stroke-opacity='.29' stroke-width='1.7' stroke-linecap='round' fill='none'/>"
  const attire=female?
   "<path d='M100 150Q120 170 140 150L151 161L149 214H91L89 161Z' fill='"+v.shirt+"'/><path d='M81 158L100 151 120 176 108 182 118 214H32Q36 181 67 167Z M159 158L140 151 120 176 132 182 122 214H208Q204 181 173 167Z' fill='url(#ic-suit)'/><path d='M96 156L79 167 108 182M144 156L161 167 132 182' stroke='#a8b9c9' stroke-opacity='.36' stroke-width='1.3' fill='none'/>":
   "<path d='M100 151L120 169 140 151 155 161 150 214H90L85 161Z' fill='"+v.shirt+"'/><path d='M120 168L114 176 118 184 116 214H124L122 184 126 176Z' fill='#536b83'/><path d='M100 155L116 170 105 181 91 163M140 155L124 170 135 181 149 163' fill='#f8fafc' stroke='#b5c3cd' stroke-width='.8'/><path d='M81 158L100 151 108 176 95 186 111 214H32Q36 181 67 166Z M159 158L140 151 132 176 145 186 129 214H208Q204 181 173 166Z' fill='url(#ic-suit)'/><path d='M99 153L83 166 108 176 95 186 111 214M141 153L157 166 132 176 145 186 129 214' fill='none' stroke='#a8b9c9' stroke-opacity='.35' stroke-width='1.3'/>";
  const eye=(x)=>"<g data-eye transform='translate("+x+" 88)'><path d='M-10.2 .5Q-.6 -5.1 10.2 .3Q.3 4.8 -10.2 .5Z' fill='#faeee7'/><circle cx='.4' cy='.1' r='3.7' fill='"+v.iris+"'/><circle cx='.4' cy='.1' r='2.1' fill='#241f20'/><circle cx='-.8' cy='-1.1' r='.9' fill='#fff'/><path d='M-10.2 .5Q-.6 -5.1 10.2 .3' stroke='#4d3934' stroke-width='1.1' fill='none' stroke-linecap='round'/><path d='M-7.5 3Q0 6 7.8 2.9' fill='none' stroke='"+v.shadow+"' stroke-opacity='.38' stroke-width='.8'/></g>";
  return "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 214' class='ic-interviewer-portrait' aria-hidden='true'>"+
   "<defs>"+
   "<radialGradient id='ic-bg' cx='.46' cy='.35' r='.76'><stop stop-color='#415f70'/><stop offset='.60' stop-color='#243849'/><stop offset='1' stop-color='#182733'/></radialGradient>"+
   "<linearGradient id='ic-skin' x1='0' y1='0' x2='1' y2='.8'><stop stop-color='"+v.light+"'/><stop offset='.50' stop-color='"+v.skin+"'/><stop offset='1' stop-color='"+v.shadow+"'/></linearGradient>"+
   "<linearGradient id='ic-neck' x1='0' y1='0' x2='.3' y2='1'><stop stop-color='"+v.shadow+"'/><stop offset='1' stop-color='"+v.skin+"'/></linearGradient>"+
   "<linearGradient id='ic-hair' x1='.25' y1='0' x2='.9' y2='1'><stop stop-color='"+v.hairLight+"'/><stop offset='.72' stop-color='"+v.hair+"'/><stop offset='1' stop-color='#211f24'/></linearGradient>"+
   "<linearGradient id='ic-suit' x1='0' y1='0' x2='.9' y2='1'><stop stop-color='"+v.jacketLight+"'/><stop offset='.55' stop-color='"+v.jacket+"'/><stop offset='1' stop-color='#1a2b3b'/></linearGradient>"+
   (female?"<linearGradient id='ic-scarf' x1='0' y1='0' x2='1' y2='1'><stop stop-color='#454449'/><stop offset='.52' stop-color='#242428'/><stop offset='1' stop-color='#141418'/></linearGradient>":"")+
   "<radialGradient id='ic-cheek'><stop stop-color='#f3c6b1' stop-opacity='.36'/><stop offset='1' stop-color='#f3c6b1' stop-opacity='0'/></radialGradient>"+
   "</defs><rect width='240' height='214' fill='url(#ic-bg)'/><ellipse cx='120' cy='114' rx='87' ry='90' fill='#8aabbc' opacity='.075'/>"+
   hairBack+
   "<path d='M100 131L100 155Q120 169 140 155L140 131Z' fill='url(#ic-neck)'/>"+
   "<path d='M99 151Q81 155 65 163Q33 178 26 214H214Q207 178 175 163L141 151Z' fill='url(#ic-suit)'/>"+
   attire+
   "<path d='M49 188Q73 180 87 193M191 188Q167 180 153 193' stroke='#dbe9f7' stroke-width='1.1' stroke-opacity='.14' fill='none'/>"+
   "<ellipse cx='75.5' cy='94' rx='8.9' ry='15.2' fill='"+v.skin+"'/><ellipse cx='164.5' cy='94' rx='8.9' ry='15.2' fill='"+v.shadow+"'/><path d='M74 86Q68 93 75 101M164 85Q171 91 164 102' fill='none' stroke='"+v.shadow+"' stroke-opacity='.70' stroke-width='1.4' stroke-linecap='round'/>"+
   "<path d='M77 69Q77 43 95 34Q118 23 143 33Q163 43 163 69L162 99Q161 119 148 135Q136 149 120 150Q104 149 92 135Q79 119 78 100Z' fill='url(#ic-skin)' stroke='"+v.shadow+"' stroke-opacity='.30' stroke-width='.8'/>"+
   "<path d='M82 96Q84 119 100 138Q113 149 131 144' fill='none' stroke='"+v.shadow+"' stroke-opacity='.29' stroke-width='1.5' stroke-linecap='round'/><ellipse cx='92' cy='104' rx='14' ry='10' fill='url(#ic-cheek)'/><ellipse cx='143' cy='103' rx='12' ry='10' fill='url(#ic-cheek)' opacity='.65'/>"+
   frontHair+
   "<path d='M88.5 78.7Q99.5 74 111 78.2M129 78.2Q140.7 73.8 152.2 78.6' stroke='"+v.hair+"' stroke-width='"+(female?2.4:2.9)+"' fill='none' stroke-linecap='round'/>"+
   eye(100)+eye(140)+
   "<path d='M119 88Q118 96 113.7 104Q113.3 106 116.5 107.2M127 104Q125.6 107.5 122.2 107.8' fill='none' stroke='"+v.shadow+"' stroke-opacity='.60' stroke-width='1.45' stroke-linecap='round'/><path d='M118 92Q117.4 98 116 102' fill='none' stroke='#f5d3b6' stroke-opacity='.38' stroke-width='1.4' stroke-linecap='round'/>"+
   "<path d='M116 108.7Q120 110 124 108.7' stroke='"+v.shadow+"' stroke-opacity='.55' stroke-width='1.1' fill='none'/>"+
   "<path data-mouth-lips d='M104 119Q120 116 136 119Q120 122 104 119Z' fill='"+v.lip+"'/><path data-mouth d='M104 119Q120 119 136 119Q120 120 104 119Z' fill='#4b2727'/><path data-teeth d='' fill='#f8ebde' opacity='0'/>"+
   "<path d='M110 132Q120 135 130 132' stroke='"+v.shadow+"' stroke-opacity='.34' fill='none' stroke-width='1.2' stroke-linecap='round'/>"+
   "</svg>";
 }
 // Standard Windows viseme IDs (0-21) use an intentionally small, readable
 // family of mouth poses; this is a 2D rig, not a photorealistic video.
 const poses=[[16,.7],[16,6],[13,10],[12,8],[17,4],[15,7],[18,3],[9,7],[8,4],[12,9],[11,8],[16,5],[14,5],[16,3],[17,2],[15,4],[14,5],[12,3],[16,3],[13,3],[16,3],[15,.8]];
 function visemeAt(cues,ms){
  let lo=0,hi=cues.length-1,best=-1;
  while(lo<=hi){const m=(lo+hi)>>1;if(cues[m][0]<=ms){best=m;lo=m+1}else hi=m-1}
  if(best<0)return 0;
  const [start,id,span]=cues[best];
  const next=cues[best+1]?.[0]??start+span;
  return ms>start+span+90&&ms<next?0:id;
 }
 function render(w,h){
  visual?.pose(w,h);
  if(!ids.mouth||host.dataset.avatarMode==="3d")return;
  const x=120,y=119,left=x-w,right=x+w,open=Math.max(.6,h);
  ids.lips.setAttribute("d","M"+left+" "+y+"Q120 "+(y-open*.68-2)+" "+right+" "+y+"Q120 "+(y+open*.78+2)+" "+left+" "+y+"Z");
  ids.mouth.setAttribute("d","M"+(left+1.8)+" "+y+"Q120 "+(y-open*.52)+" "+(right-1.8)+" "+y+"Q120 "+(y+open*.7)+" "+(left+1.8)+" "+y+"Z");
  ids.teeth.setAttribute("d","M"+(left+5)+" "+(y-.5)+"Q120 "+(y-open*.35)+" "+(right-5)+" "+(y-.5)+"L"+(right-6)+" "+(y+1.8)+"Q120 "+(y+.6)+" "+(left+6)+" "+(y+1.8)+"Z");
  ids.teeth.setAttribute("opacity",open>4?".82":"0");
 }
 function blink(){
  clearTimeout(blinkTimer);
  if(document.hidden||reduced.matches)return;
  if(host.dataset.avatarMode!=="3d")for(const e of ids.eyes)e.classList.add("ic-eye-blink");
  setTimeout(()=>{for(const e of ids.eyes)e.classList.remove("ic-eye-blink")},140);
  blinkTimer=setTimeout(blink,4600);
 }
 function setIdentity(key,name){
  if(!voices[key])key="neutral";
  if(key!==identity||!host.firstElementChild){
   visual?.dispose();host.dataset.avatarMode="fallback";identity=key;host.innerHTML=key==="neutral"?'<svg class="ic-interviewer-portrait" viewBox="0 0 120 108" aria-hidden="true"><rect width="120" height="108" rx="13" fill="#172635"/><path d="M38 58V47a22 22 0 0 1 44 0v11M38 58v12h10V51H38m44 7v12H72V51h10M72 75q-2 7-12 7h-7" fill="none" stroke="#bfd4e7" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="60" cy="83" r="3" fill="#75c7b6"/></svg>':portrait(key);
   ids.mouth=host.querySelector("[data-mouth]");ids.lips=host.querySelector("[data-mouth-lips]");ids.teeth=host.querySelector("[data-teeth]");ids.eyes=[...host.querySelectorAll("[data-eye]")];shape=[16,.8];render(...shape);
   clearTimeout(blinkTimer);blinkTimer=setTimeout(blink,2700);
  }
  const label=document.querySelector("[data-interviewer-name]");if(label)label.textContent=name||voices[key]?.name||"Interviewer";
  host.dataset.identity=key;
  visual?.select(key);
 }
 function tick(t){
  if(!audio||audio.paused||audio.ended||document.hidden){raf=0;return}
  const cue=visemeAt(audio.cues||[],audio.currentTime*1000);target=poses[cue]||poses[0];
  const k=reduced.matches?1:Math.min(1,Math.max(.15,(t-lastFrame)/48));lastFrame=t;
  shape=shape.map((v,i)=>v+(target[i]-v)*k);render(...shape);
  raf=requestAnimationFrame(tick);
 }
 function stop(item){
  if(item&&audio&&item!==audio)return;
  visual?.stopAudio();cloudLevel=0;cloudLast=0;
  if(raf)cancelAnimationFrame(raf);raf=0;audio=null;clearTimeout(resetTimer);shape=[16,.8];render(...shape);host.dataset.speaking="false";
 }
 function play(item,cues){
  stop();audio=item;audio.cues=cues;host.dataset.speaking="true";lastFrame=performance.now();raf=requestAnimationFrame(tick);
 }
 // A browser speech engine may expose only word boundaries. We never pretend
 // those are phoneme timing; animate a bounded pose only at actual speech events.
 function boundary(text,index){
  if(audio)return;
  const word=String(text||"").slice(index||0).split(/\s/)[0].toLowerCase();
  const pose=/^[oubw]/.test(word)?[10,6]:/^[aei]/.test(word)?[16,8]:[15,4];
  host.dataset.speaking="true";render(...pose);clearTimeout(resetTimer);resetTimer=setTimeout(()=>render(16,.8),180);
 }
 function browserStart(){host.dataset.speaking="true";render(15,3);clearTimeout(resetTimer);resetTimer=setTimeout(()=>render(16,.8),180)}
 let cloudLevel=0,cloudLast=0;
 function cloudAmplitude(rms){
  if(audio)return;
  const now=performance.now(),elapsed=cloudLast?now-cloudLast:16;cloudLast=now;
  const desired=Math.max(0,Math.min(1,rms*12));const tau=desired>cloudLevel?150:250;
  cloudLevel+=(desired-cloudLevel)*(1-Math.exp(-elapsed/tau));
  host.dataset.speaking="true";render(16+cloudLevel*2,reduced.matches ? .8 : Math.max(.8,cloudLevel*10));
 }
 const avatarFor=voice=>{
  if(/^cloud:(autumn|diana|hannah)$/.test(voice||""))return "maya";
  if(/^cloud:(austin|daniel|troy)$/.test(voice||""))return "alex";
  if(voice==="studio:maya"||/^Microsoft (Zira|Hazel|Susan|Linda|Jessa|Aria|Jenny|Sonia|Libby)\b/i.test(voice||""))return "maya";
  if(voice==="studio:alex"||/^Microsoft (David|Mark|George|James|Richard|Ryan)\b/i.test(voice||""))return "alex";
  return null;
 };
 const voiceName=(voice,name)=>{
  if(voice==="studio:alex")return "David";
  if(voice==="studio:maya")return "Zira";
  return String(name||"").replace(/^(Microsoft|Google|Apple)\s+/i,"").replace(/\s*-\s*English(?:\s*\([^)]*\))?$/i,"").trim().slice(0,80)||"Interviewer";
 };
 window.ICAvatar={setIdentity,avatarFor,voiceName,play,stop,boundary,browserStart,visemeAt,cloudAmplitude,prepareCloudAudio:ctx=>visual?.prepareAudio(ctx),attachCloudAudio:(ctx,source)=>visual?.attachAudio(ctx,source)};
 let pref={};try{const stage=document.querySelector("[data-guest]");pref=JSON.parse((stage?.dataset.guest?sessionStorage.getItem("ic:guest-audio:"+stage.dataset.guest):sessionStorage.getItem("ic:guest-audio"))||"{}")}catch{}
 const known=avatarFor(pref.voice);setIdentity(known||"neutral",voiceName(pref.voice,pref.voiceName));
 document.addEventListener("visibilitychange",()=>{if(document.hidden){stop();clearTimeout(blinkTimer)}else{blinkTimer=setTimeout(blink,2000);if(host.dataset.avatarMode!=="3d"){visual?.dispose();visual?.select(identity)}}});
 reduced.addEventListener?.("change",()=>{visual?.dispose();host.dataset.avatarMode="fallback";visual?.select(identity)});
 window.addEventListener("pagehide",()=>{stop();visual?.dispose();clearTimeout(blinkTimer)},{once:true});
})();

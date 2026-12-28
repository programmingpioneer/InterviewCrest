/* Original rigged digital interviewers. Mouth shapes follow audio-clock visemes.
   Browser voices use their real word-boundary events where available. */
(() => {
 "use strict";
 const host=document.querySelector("[data-interviewer-avatar]");
 if(!host)return;
 const reduced=matchMedia("(prefers-reduced-motion: reduce)");
 const voices={
  alex:{name:"Alex",skin:"#bb876a",light:"#e7bb97",shadow:"#895d4b",hair:"#24252d",jacket:"#263d59",shirt:"#b9c8d9"},
  maya:{name:"Maya",skin:"#ac7559",light:"#e1aa83",shadow:"#784b3e",hair:"#2d2328",jacket:"#39566c",shirt:"#e7d9c4"}
 };
 let identity="alex",audio=null,raf=0,shape=[16,0.8],target=[16,0.8],resetTimer=0,blinkTimer=0,lastCue=-1, lastFrame=0;
 const ids={mouth:null,lips:null,teeth:null,eyes:[]};
 function portrait(key){
  const v=voices[key],female=key==="maya";
  const hairBack=female?'<path d="M70 75Q63 36 93 21Q112 10 137 19Q170 19 178 57L183 114Q178 139 191 169L148 153 88 153 51 165Q66 139 64 111Z" fill="'+v.hair+'"/><path d="M78 46Q63 95 75 141M164 44Q178 91 167 145" fill="none" stroke="#49343a" stroke-width="5" stroke-linecap="round"/>':'';
  const frontHair=female?'<path d="M74 73Q61 37 91 22Q117 9 143 24Q169 27 173 70Q158 64 149 42Q124 64 84 66L82 89Q71 82 74 73Z" fill="'+v.hair+'"/><path d="M82 55Q114 48 142 28M88 32Q110 17 134 26" stroke="#584047" fill="none" stroke-width="3" stroke-linecap="round"/>':'<path d="M72 76Q65 52 80 29Q97 12 131 15Q161 17 171 40Q179 57 169 79L162 59Q150 45 140 38Q117 60 86 56L79 78Z" fill="'+v.hair+'"/><path d="M83 36Q107 17 141 30M90 45Q120 23 151 37" stroke="#444752" fill="none" stroke-width="3" stroke-linecap="round"/>';
  const attire=female?'<path d="M97 155L120 177 143 155 157 160 153 214H87L83 160Z" fill="'+v.shirt+'"/><path d="M97 152L80 165 105 180 92 184 111 214H33Q34 184 66 166Z M143 152L160 165 137 180 148 184 129 214H207Q206 184 174 166Z" fill="'+v.jacket+'"/>':'<path d="M98 153L120 169 142 153 155 161 149 214H91L85 161Z" fill="'+v.shirt+'"/><path d="M98 157L115 174 103 184 88 165M142 157L125 174 137 184 152 165" fill="#edf2f6"/><path d="M98 152L78 165 104 181 91 187 111 214H32Q33 184 66 166Z M142 152L162 165 136 181 149 187 129 214H208Q207 184 174 166Z" fill="'+v.jacket+'"/>';
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 214" class="ic-interviewer-portrait" aria-hidden="true">'+
   '<defs><linearGradient id="ic-skin" x1="0" y1="0" x2=".9" y2="1"><stop stop-color="'+v.light+'"/><stop offset=".52" stop-color="'+v.skin+'"/><stop offset="1" stop-color="'+v.shadow+'"/></linearGradient><linearGradient id="ic-neck" x1="0" y1="0" x2="0" y2="1"><stop stop-color="'+v.shadow+'"/><stop offset="1" stop-color="'+v.skin+'"/></linearGradient><radialGradient id="ic-bg"><stop stop-color="#314f64"/><stop offset="1" stop-color="#172635"/></radialGradient></defs>'+
   '<rect x="0" y="0" width="240" height="214" rx="12" fill="url(#ic-bg)"/>'+hairBack+
   '<path d="M101 131L101 154Q120 171 139 154L139 131" fill="url(#ic-neck)"/>'+
   '<path d="M101 151Q83 155 65 163Q32 176 27 214H213Q208 176 175 163L139 151Z" fill="'+v.jacket+'"/>'+attire+
   '<ellipse cx="76" cy="92" rx="9" ry="16" fill="'+v.skin+'"/><ellipse cx="164" cy="92" rx="9" ry="16" fill="'+v.skin+'"/>'+
   '<path d="M80 68Q79 47 98 35Q120 24 143 35Q161 44 161 70L160 103Q157 124 143 138L133 145Q120 150 107 145L97 138Q83 124 80 103Z" fill="url(#ic-skin)"/>'+
   '<path d="M84 93Q87 113 98 130L106 137Q116 145 131 141" fill="none" stroke="'+v.shadow+'" stroke-opacity=".23" stroke-width="2"/>'+
   frontHair+
   '<path d="M88 78Q100 73 111 78M129 78Q140 73 152 78" stroke="'+v.hair+'" stroke-width="'+(female?2.3:3)+'" fill="none" stroke-linecap="round"/>'+
   '<g data-eye transform="translate(100 88)"><path d="M-10 0Q0 -6 10 0Q0 5 -10 0Z" fill="#f4eee5"/><circle cx="0" cy="0" r="4" fill="#3b302b"/><circle cx="-1" cy="-1.3" r="1" fill="#fff"/><path d="M-10 0Q0 -6 10 0" stroke="#59433b" stroke-width="1.2" fill="none"/></g>'+
   '<g data-eye transform="translate(140 88)"><path d="M-10 0Q0 -6 10 0Q0 5 -10 0Z" fill="#f4eee5"/><circle cx="0" cy="0" r="4" fill="#3b302b"/><circle cx="-1" cy="-1.3" r="1" fill="#fff"/><path d="M-10 0Q0 -6 10 0" stroke="#59433b" stroke-width="1.2" fill="none"/></g>'+
   '<path d="M118 87Q116 97 113 105Q120 109 127 105" fill="none" stroke="'+v.shadow+'" stroke-opacity=".7" stroke-width="1.6" stroke-linecap="round"/>'+
   '<path d="M116 108Q120 110 124 108" stroke="'+v.shadow+'" stroke-width="1" fill="none"/>'+
   '<path data-mouth-lips d="M104 119Q120 116 136 119Q120 122 104 119Z" fill="'+(female?"#95524d":"#995f50")+'"/><path data-mouth d="M104 119Q120 119 136 119Q120 120 104 119Z" fill="#4b2727"/><path data-teeth d="" fill="#f8ebde" opacity="0"/>'+
   '<path d="M110 132Q120 134 130 132" stroke="'+v.shadow+'" stroke-opacity=".45" fill="none" stroke-width="1.2"/>'+
   (female?'<circle cx="77" cy="107" r="2.4" fill="#d5b685"/><circle cx="163" cy="107" r="2.4" fill="#d5b685"/>':'')+
   '</svg>';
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
  if(!ids.mouth)return;
  const x=120,y=119,left=x-w,right=x+w,open=Math.max(.6,h);
  ids.lips.setAttribute("d","M"+left+" "+y+"Q120 "+(y-open*.68-2)+" "+right+" "+y+"Q120 "+(y+open*.78+2)+" "+left+" "+y+"Z");
  ids.mouth.setAttribute("d","M"+(left+1.8)+" "+y+"Q120 "+(y-open*.52)+" "+(right-1.8)+" "+y+"Q120 "+(y+open*.7)+" "+(left+1.8)+" "+y+"Z");
  ids.teeth.setAttribute("d","M"+(left+5)+" "+(y-.5)+"Q120 "+(y-open*.35)+" "+(right-5)+" "+(y-.5)+"L"+(right-6)+" "+(y+1.8)+"Q120 "+(y+.6)+" "+(left+6)+" "+(y+1.8)+"Z");
  ids.teeth.setAttribute("opacity",open>4?".82":"0");
 }
 function blink(){
  clearTimeout(blinkTimer);
  if(document.hidden||reduced.matches)return;
  for(const e of ids.eyes)e.classList.add("ic-eye-blink");
  setTimeout(()=>{for(const e of ids.eyes)e.classList.remove("ic-eye-blink")},140);
  blinkTimer=setTimeout(blink,4600);
 }
 function setIdentity(key,name){
  if(!voices[key])key="neutral";
  if(key!==identity||!host.firstElementChild){
   identity=key;host.innerHTML=key==="neutral"?'<svg class="ic-interviewer-portrait" viewBox="0 0 120 108" aria-hidden="true"><rect width="120" height="108" rx="13" fill="#172635"/><path d="M38 58V47a22 22 0 0 1 44 0v11M38 58v12h10V51H38m44 7v12H72V51h10M72 75q-2 7-12 7h-7" fill="none" stroke="#bfd4e7" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="60" cy="83" r="3" fill="#75c7b6"/></svg>':portrait(key);
   ids.mouth=host.querySelector("[data-mouth]");ids.lips=host.querySelector("[data-mouth-lips]");ids.teeth=host.querySelector("[data-teeth]");ids.eyes=[...host.querySelectorAll("[data-eye]")];shape=[16,.8];render(...shape);
   clearTimeout(blinkTimer);blinkTimer=setTimeout(blink,2700);
  }
  const label=document.querySelector("[data-interviewer-name]");if(label)label.textContent=name||voices[key]?.name||"Interviewer";
  host.dataset.identity=key;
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
 window.ICAvatar={setIdentity,avatarFor,voiceName,play,stop,boundary,browserStart,visemeAt,cloudAmplitude};
 let pref={};try{const stage=document.querySelector("[data-guest]");pref=JSON.parse((stage?.dataset.guest?sessionStorage.getItem("ic:guest-audio:"+stage.dataset.guest):sessionStorage.getItem("ic:guest-audio"))||"{}")}catch{}
 const known=avatarFor(pref.voice);setIdentity(known||"neutral",voiceName(pref.voice,pref.voiceName));
 document.addEventListener("visibilitychange",()=>{if(document.hidden){stop();clearTimeout(blinkTimer)}else{blinkTimer=setTimeout(blink,2000)}});
 window.addEventListener("pagehide",()=>{stop();clearTimeout(blinkTimer)},{once:true});
})();

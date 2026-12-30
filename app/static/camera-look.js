/* Local-only cosmetic preview and coarse, non-biometric scene guidance. */
(() => {
 "use strict";
 const FILTERS=new Set(["original","natural","soft","warm","blur"]);
 const normalizeFilter=value=>FILTERS.has(value)?value:"original";
 const sessionFilter=(record,id)=>record&&typeof id==="string"&&record.id===id?normalizeFilter(record.filter):"original";
 const filterStrength=value=>typeof value==="number"&&Number.isFinite(value)?Math.round(Math.max(0,Math.min(100,value))):55;
 const readStrengths=record=>({soft:filterStrength(record?.strengths?.soft),blur:filterStrength(record?.strengths?.blur)});
 const sessionStrengths=(record,id)=>readStrengths(record?.id===id?record:null);
 function filterParameters(soft,blur,faceWidth,frameEdge){
  const s=filterStrength(soft)/100,b=filterStrength(blur)/100;
  return {skinOpacity:s*.64,skinRadius:s*Math.max(1.4,Math.min(3,faceWidth*.025)),blurRadius:b*Math.max(10,Math.min(18,frameEdge*.034))};
 }
 function sceneExposure(pixels,previous=1){
  if(!pixels||!pixels.length||pixels.length%4!==0)return {gain:1,studioGain:1,light:"unknown"};
  // Whole-scene luminance only. No skin-color target or identity inference.
  const hist=new Uint32Array(256);let total=0,high=0,low=0,n=pixels.length/4;
  for(let i=0;i<pixels.length;i+=4){const l=Math.round(.2126*pixels[i]+.7152*pixels[i+1]+.0722*pixels[i+2]);hist[l]++;total+=l;if(l>=225)high++;if(l<=55)low++}
  const mean=total/n;let cumulative=0,p95=255;
  for(let i=0;i<256;i++){cumulative+=hist[i];if(cumulative>=n*.95){p95=i;break}}
  const light=high/n>=.10&&low/n>=.35?"backlit":mean<55?"dim":mean>215?"bright":"moderate";
  const guard=Math.max(.94,Math.min(1.18,240/Math.max(1,p95)));
  const target=Math.min(guard,mean<80?Math.min(1.18,1+(80-mean)/260):mean>195?Math.max(.94,1-(mean-195)/600):1);
  const old=Number.isFinite(previous)?Math.max(.94,Math.min(1.18,previous)):1;
  // Safe highlights immediately, soft exposure recovery over successive samples.
  const gain=Math.max(.94,Math.min(guard,old+(target-old)*.5));
  const studioGain=Math.max(.94,Math.min(guard,light==='bright'||light==='backlit'?1:1.18,gain*1.055));
  return {gain,studioGain,light};
 }
 function previewGain(pixels,previous=1){return sceneExposure(pixels,previous).gain}
 function sceneMonitor(){
  let previous=null,values=[],last=null;
  function reset(){previous=null;values=[];last=null}
  function observe(pixels,now){
   if(!pixels||!pixels.length||pixels.length%4!==0||!Number.isFinite(now)){reset();return null}
   const frame=new Float32Array(pixels.length/4);
   let mean=0;
   for(let i=0;i<frame.length;i++){let j=i*4;frame[i]=.2126*pixels[j]+.7152*pixels[j+1]+.0722*pixels[j+2];mean+=frame[i]}
   mean/=frame.length;
   if(previous&&previous.frame.length===frame.length&&now>=previous.at&&now-previous.at<=4000){
    let difference=0,shift=mean-previous.mean;
    for(let i=0;i<frame.length;i++)difference+=Math.abs(frame[i]-previous.frame[i]-shift);
    values.push(difference/frame.length>=13);if(values.length>3)values.shift();
   }else values=[];
   previous={frame,mean,at:now};last=now;
   return latest(now)
  }
  function latest(now){return last!==null&&now>=last&&now-last<=4000&&values.length===3?(values.filter(Boolean).length>=2?"movement":"steady"):null}
  return {observe,latest,reset};
 }
 if(typeof module!=="undefined"&&module.exports){module.exports={normalizeFilter,sessionFilter,sceneMonitor,previewGain,sceneExposure,filterStrength,sessionStrengths,filterParameters};return}
 const stage=document.querySelector(".call-stage"),video=document.getElementById("camera-preview");
 if(!stage||!video)return;
 const session=stage.dataset.guest,choices=[...document.querySelectorAll("[data-camera-look]")],monitor=sceneMonitor();
 let selected="original",gain=1,strengths={soft:55,blur:55};
 const intensityWrap=document.getElementById("camera-intensity-wrap"),slider=document.getElementById("camera-intensity"),intensityLabel=document.getElementById("camera-intensity-value");
 const filterStatus=document.getElementById("camera-filter-status"),preview=video.parentElement;
 const descriptions={original:"Original preview",natural:"Natural lighting",soft:"Soft skin",warm:"Studio light",blur:"Background blur"};
 function report(state){if(!filterStatus)return;const name=descriptions[selected];const message=state||(!video.hidden?name+" active.":name+" selected. Test camera to preview.");if(filterStatus.textContent!==message)filterStatus.textContent=message;}
 const read=key=>{try{return JSON.parse(sessionStorage.getItem(key)||"null")}catch{return null}};
 const write=(key,value)=>{try{sessionStorage.setItem(key,JSON.stringify(value))}catch{}};
 function updateIntensity(){
  const adjustable=["soft","blur"].includes(selected);const n=adjustable?strengths[selected]:0;
  video.dataset.cameraIntensity=String(n);
  if(intensityWrap)intensityWrap.hidden=!adjustable;
  if(slider&&adjustable){slider.value=String(n);slider.setAttribute("aria-valuetext",n+" percent")}
  if(intensityLabel)intensityLabel.textContent=n+"%";
 }
 function apply(value){selected=normalizeFilter(value);video.dataset.cameraFilter=selected;updateIntensity();
  for(const choice of choices)choice.setAttribute("aria-pressed",String(choice.dataset.cameraLook===selected));
  report(!video.hidden&&["soft","blur"].includes(selected)?"Preparing "+descriptions[selected].toLowerCase()+"...":null);
  window.dispatchEvent(new Event("ic:camera-look"));
 }
 const stored=read(session?"ic:camera-look-session":"ic:camera-look-draft");
 strengths=session?sessionStrengths(stored,session):readStrengths(stored);
 apply(session?sessionFilter(stored,session):normalizeFilter(typeof stored==="string"?stored:stored?.filter));
 const saveDraft=()=>{if(!session)write("ic:camera-look-draft",{filter:selected,strengths})};
 for(const choice of choices)choice.addEventListener("click",()=>{apply(choice.dataset.cameraLook);saveDraft()});
 slider?.addEventListener("input",()=>{if(!["soft","blur"].includes(selected))return;strengths[selected]=filterStrength(Number(slider.value));updateIntensity();saveDraft();window.dispatchEvent(new Event("ic:camera-intensity"))});
 window.ICCameraLook={persistForSession(id){if(!session&&typeof id==="string"&&id.length<=128)write("ic:camera-look-session",{id,filter:selected,strengths})},
  parameters(faceWidth,frameEdge){return filterParameters(strengths.soft,strengths.blur,faceWidth,frameEdge)},
  observe(pixels){const exposure=sceneExposure(pixels,gain);gain=exposure.gain;preview.style.setProperty("--ic-light-gain",gain.toFixed(3));preview.style.setProperty("--ic-studio-gain",exposure.studioGain.toFixed(3));return {motion:monitor.observe(pixels,performance.now()),light:exposure.light}},
  report,
  latestMotion(){return monitor.latest(performance.now())},
  reset(){monitor.reset();gain=1;preview.style.removeProperty("--ic-light-gain");preview.style.removeProperty("--ic-studio-gain");report()}};
 window.addEventListener("ic:camera-state",()=>report(!video.hidden&&["soft","blur"].includes(selected)?"Preparing "+descriptions[selected].toLowerCase()+"...":null));
 window.addEventListener("pagehide",()=>monitor.reset(),{once:true});
})();
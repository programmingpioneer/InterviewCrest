(()=>{"use strict";
const root=document.getElementById("capabilities-page");if(!root)return;
const $=id=>document.getElementById(id),cards=[...root.querySelectorAll("[data-agent]")],example=root.dataset.exampleScore;
const original=$("agent-detail-quote").textContent.trim();
const details={
 content:{title:"Content & Structure",label:"REFERENCE COVERAGE EXAMPLE",score:example+" / 100",desc:"Review the example answer against three reference criteria. Coverage is not a separate structure or hiring score.",signals:["Row count","Non-null count","Explain difference"],quote:original},
 confidence:{title:"Confidence & Delivery",label:"CAPTURED DELIVERY SIGNALS",score:"N/A",desc:"Speaking pace can be estimated from recorded timing, and filler tokens counted in the saved transcript. Confidence is not inferred.",signals:["Speaking pace estimate","Filler tokens","Speaking time"],quote:"Not measured in this text-only illustration. Speak in a practice session to capture delivery observations."},
 expression:{title:"Expression & Camera",label:"LOCAL CAMERA OBSERVATIONS",score:"N/A",desc:"The local camera preview offers framing and lighting guidance. Facial expressions, gaze, emotion and stress are not scored.",signals:["On-device","Framing","Lighting"],quote:"No camera measurement in this illustrative example. No images, recordings or biometric scores are shown."},
 accuracy:{title:"Accuracy & Grounding",label:"REFERENCE COVERAGE EXAMPLE",score:example+" / 100",desc:"The real Data Analyst reference checker matches two of three criteria. The answer counts rows and non-null scores but does not explicitly explain the difference.",signals:["Row count matched","Non-null count matched","Explanation missing"],quote:original}
};
function select(key){const x=details[key];if(!x)return;for(const card of cards)card.setAttribute("aria-pressed",String(card.dataset.agent===key));$("agent-detail-eyebrow").textContent=x.label;$("agent-detail-title").textContent=x.title;$("agent-detail-score").textContent=x.score;$("agent-detail-desc").textContent=x.desc;$("agent-detail-quote").textContent=x.quote;$("agent-detail-signals").replaceChildren(...x.signals.map(t=>{const e=document.createElement("span");e.className="cap-signal";e.textContent=t;return e}));}
for(const card of cards){card.addEventListener("click",()=>select(card.dataset.agent));card.addEventListener("keydown",event=>{if(!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","Home","End"].includes(event.key))return;event.preventDefault();const i=cards.indexOf(card);const next=event.key==="Home"?0:event.key==="End"?cards.length-1:(i+(["ArrowLeft","ArrowUp"].includes(event.key)?-1:1)+cards.length)%cards.length;cards[next].focus();select(cards[next].dataset.agent);})}
const header=document.querySelector("[data-shared-navbar]");let request=null,loaded=false,inView=false;
const clear=()=>{request?.abort();request=null;loaded=false;$("cap-latest").textContent="N/A";$("cap-growth").textContent="N/A";};
async function stats(){
 if(header?.dataset.accountState!=="authenticated"){clear();return}
 if(!inView||loaded||request)return;
 const own=new AbortController();request=own;
 try{const r=await fetch("/api/v1/auth/navbar-summary",{credentials:"same-origin",cache:"no-store",signal:own.signal});if(!r.ok)return;const d=await r.json();if(own.signal.aborted||header.dataset.accountState!=="authenticated")return;
 $("cap-latest").textContent=Number.isInteger(d.latest)?d.latest+"/100":"N/A";
 $("cap-growth").textContent=Number.isInteger(d.growth)?(d.growth>0?"+":"")+d.growth+" pts":"N/A";loaded=true;
 }catch{}finally{if(request===own)request=null}
}
if(header){new MutationObserver(stats).observe(header,{attributes:true,attributeFilter:["data-account-state"]});const metric=$("cap-latest");if("IntersectionObserver" in window){const io=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){inView=true;stats();io.disconnect()}});io.observe(metric)}else{inView=true;stats()}}
window.addEventListener("pagehide",clear);
})();

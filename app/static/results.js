(() => {
 const status=document.querySelector("#report-status"), content=document.querySelector("#report-content"), retry=document.querySelector("#retry-report");
 const endpoint="/api/v1/interviews/"+document.querySelector("#main").dataset.session+"/evaluation";
 const source=document.querySelector("#report-source");
 const fixtureMessages={queued:"Your answers are saved. Evaluation is queued for the local test worker.",running:"Local evaluation is in progress.",failed:"Evaluation failed. Your answers remain saved.",uncertain:"Evaluation outcome is uncertain. Your answers remain saved; no automatic retry.",not_reserved:"Your answers are saved. Evaluation has not been queued."};
 const messages={created:"Start your saved interview to receive feedback.",in_progress:"Finish your interview before evaluation.",submitted:"Your answers are saved. Evaluation has not been generated yet.",evaluating:"Evaluation is in progress.",evaluation_failed:"Evaluation is unavailable. Your interview answers are still saved."};
 function fill(id,items){const list=document.getElementById(id);list.replaceChildren();for(const value of items){const li=document.createElement("li");li.textContent=value;list.append(li);}}
 async function load(){
  retry.hidden=true;retry.disabled=true;content.hidden=true;source.hidden=true;status.textContent="Loading saved evaluation...";document.querySelector(".report-banner").dataset.state="loading";
  try{
   const response=await fetch(endpoint,{cache:"no-store"});
   if(response.status===401){location.assign("/login");return;}
   if(!response.ok)throw Error();
   const data=await response.json();
   const fixture=data.source==="offline_fixture";
   if(fixture){source.textContent="Sample report / OFFLINE TEST REPORT - Synthetic fixture feedback, not a real AI assessment.";source.hidden=false;}
   if(!data.report){
    status.textContent=(fixture&&fixtureMessages[data.evaluation_state])||messages[data.status]||"Evaluation unavailable.";
    retry.hidden=false;retry.textContent="Check evaluation status";
    document.querySelector(".report-banner").dataset.state=["failed","uncertain"].includes(data.evaluation_state)||data.status==="evaluation_failed"?"error":"pending";return;
   }
   const report=data.report;
   for(const key of ["overall","communication"]){document.getElementById(key+"-score").textContent=report[key]+" / 100";document.getElementById(key+"-meter").value=report[key];}
   for(const [id,key] of [["strengths","strengths"],["improvements","improvements"],["next-steps","next_steps"]])fill(id,report[key]);
   const guides=document.querySelector("#recommended-guides"), guideSection=document.querySelector("#guide-recommendations");
   guides.replaceChildren();
   const allowed=new Set(["star-method","problem-solving","first-interview","architecture-tradeoffs","leadership-ownership","interviewer-questions"]);
   const bases={feedback_topic:"Related to feedback topics",career_stage:"Career-stage suggestion",general_practice:"General practice suggestion"};
   for(const item of data.recommended_guides||[]){
    if(!allowed.has(item.id)||!Object.hasOwn(bases,item.basis))continue;
    const li=document.createElement("li"),link=document.createElement("a"),reason=document.createElement("p"),action=document.createElement("p");
    link.href="/learning#"+item.id;link.textContent=item.title;reason.className="guide-basis";reason.textContent=bases[item.basis];action.textContent=item.action;li.append(reason,link,action);guides.append(li);
   }
   guideSection.hidden=!guides.children.length;
   const feedback=document.querySelector("#answer-feedback");feedback.replaceChildren();
   for(const item of [...report.answers].sort((a,b)=>a.sequence-b.sequence)){
    const article=document.createElement("article"),heading=document.createElement("h3"),quote=document.createElement("blockquote"),text=document.createElement("p");
    heading.textContent="Answer "+((item.sequence+1)/2);const evidenceLabel=document.createElement("p"),feedbackLabel=document.createElement("p");evidenceLabel.className=feedbackLabel.className="feedback-label";evidenceLabel.textContent="Your answer excerpt";feedbackLabel.textContent="Feedback";quote.textContent=item.evidence;text.textContent=item.feedback;article.append(heading,evidenceLabel,quote,feedbackLabel,text);feedback.append(article);
   }
   status.textContent=fixture?"Saved offline test evaluation available.":"Saved evaluation available.";document.querySelector(".report-banner").dataset.state="completed";content.hidden=false;
  }catch{status.textContent="Unable to load evaluation. Try again.";document.querySelector(".report-banner").dataset.state="error";retry.hidden=false;retry.textContent="Reload report";}finally{retry.disabled=false;}
 }
 retry.addEventListener("click",load);load();
})();

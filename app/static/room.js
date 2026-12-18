"use strict";
const questions=["Tell me about yourself and your career goals.","Describe a challenge you faced and how you handled it.","How do you approach learning a new skill?"];
const form=document.getElementById("answer-form");
const answer=document.getElementById("answer");
const transcript=document.getElementById("transcript");
const status=document.getElementById("room-status");
const end=document.getElementById("end-session");
let index=0, finished=false;
const start=performance.now();
const timer=setInterval(()=>{
 const seconds=Math.floor((performance.now()-start)/1000);
 document.getElementById("timer").textContent=String(Math.floor(seconds/60)).padStart(2,"0")+":"+String(seconds%60).padStart(2,"0");
},250);
function add(speaker,content){
 const item=document.createElement("article");
 const label=document.createElement("strong");
 const text=document.createElement("p");
 label.textContent=speaker; text.textContent=content;
 item.append(label,text); transcript.append(item);
}
function finish(){
 if(finished)return;
 finished=true; clearInterval(timer);
 answer.disabled=true; form.querySelector("button").disabled=true; end.disabled=true;
 status.textContent="Practice ended. Responses are not saved and no score was generated.";
 const link=document.createElement("a"); link.href="/interview/results"; link.className="resource-link"; link.textContent="View results preview"; status.after(link);
}
add("Interviewer",questions[0]);
form.addEventListener("submit",event=>{
 event.preventDefault();
 if(finished||!answer.value.trim())return;
 add("You",answer.value.trim()); answer.value="";
 index++;
 if(index===questions.length){finish();return;}
 document.getElementById("question-count").textContent="QUESTION "+(index+1)+" / "+questions.length;
 document.getElementById("question-text").textContent=questions[index];
 add("Interviewer",questions[index]); answer.focus();
});
end.addEventListener("click",()=>{if(confirm("End this practice session? Responses will not be saved."))finish();});

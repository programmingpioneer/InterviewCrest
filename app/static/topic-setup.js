(() => {
 const form=document.querySelector("#setup-form[data-topic-setup]");if(!form)return;
 const track=form.querySelector("#category-select"),topic=form.querySelector("#topic-select");
 const levelLabel=()=>form.querySelector('input[name="level"]:checked')?.parentElement.textContent.trim()||"Student / Intern";
 const summary=form.querySelector("#summary-level");
 const selectedLevel=new URLSearchParams(location.search).get("level");
 for(const input of form.querySelectorAll('input[name="level"]')){
   if(input.value===selectedLevel)input.checked=true;
   input.addEventListener("change",()=>{summary.textContent=levelLabel();});
 }
 summary.textContent=levelLabel();
 function move(key,value){
   if(!value)return;
   const u=new URL("/topic-interview",location.origin);
   u.searchParams.set(key,value);u.searchParams.set("level",form.elements.level.value);
   location.assign(u.href);
 }
 track.addEventListener("change",()=>move("track",track.value));
 topic.addEventListener("change",()=>move("topic",topic.value));
})();

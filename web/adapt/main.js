function initialSettings(){
 const p=new URLSearchParams(location.search);
 ui.en=p.get("lang")==="en";
 const config={};
 try{
  const require=value=>{if(!value)throw Error("Invalid selection");};
  if(p.has("case")){
   const name=p.get("case");require(Object.hasOwn(cases,name));
   Object.assign(config,cases[name],{example:name});
  }
  if(p.has("split")||p.has("seed")||p.has("task")){
   const split=p.get("split"), slot=names.includes(split)?launch[split].seeds.indexOf(Number(p.get("seed"))):-1;
   const task=Number(p.get("task"))-1;
   require(!ui.fallback&&slot>=0&&Number.isInteger(task)&&task>=0&&task<35);
   Object.assign(config,{split,slot,task,example:"custom"});
  }
  for(const key of ["a","b"]){
   if(p.has(key)){require(order.includes(p.get(key)));config[key]=p.get(key);}
  }
  for(const [key,field] of [["step","frame"],["right","right"]]){
   if(!p.has(key))continue;
   const index=steps.indexOf(Number(p.get(key)));require(index!==-1&&p.get(key)!=="");
   config[field]=index;
  }
  config.sync=!p.has("right");
  if(p.has("tick")){
   const i=Number(p.get("tick"));require(Number.isInteger(i)&&i>=0&&i<=24);
   config.tick=i;
  }
  Object.assign(ui,config);
  return config.tick===undefined;
 }catch(_){
  tip(L("未找到完整的起点设置，已显示默认案例。","Selection unavailable. Showing the default example."));
  return true;
 }
}
function renderPage(){
 localized();
 mainResults();
 contrasts();
 practice();
 decisionEvidence();
 fuelPanel();
 launchEvidence();
 differences();
 supplement();
 lateControls();
 provenance();
}
function bindEvidence(){
 bind("language","click",()=>{
  ui.en=!ui.en;
  renderPage();refresh(false);
 });
 bind("fuelState","change",event=>{ui.fuel=event.target.value;evidenceAtFuel();});
 bind("fuelExamples","click",event=>{
  if(!event.target.dataset.case)return;
  chooseCase(event.target.dataset.case);$("replays").scrollIntoView();
 });
 bind("courseAt","input",e=>{ui.lesson=Number(e.target.value);trainingCourse();});
 bind("originLesson","click",()=>{ui.lesson=D.lesson.number;trainingCourse();});
 bind("downloadCourse","click",()=>download("adapt_course.json",JSON.stringify(course)+"\n"));
 bind("downloadZip","click",()=>download("adapt-tables.zip",decodeBytes($("bundle").textContent),"application/zip"));
 bind("downloadFlights","click",()=>download("adapt_flights.json",JSON.stringify(F)+"\n"));
 bind("downloadSummary","click",()=>download("adapt.json",$("data").textContent+"\n"));
}
try{
 if(names.length!==36||F.source!==D.hashes.scores||D.flights.count!==D.totals.students*735||
    course.learning!==D.lesson.learning||course.lessons.length!==course.starts.length){
  throw Error("Inventory mismatch");
 }
 const focus=initialSettings();
 bindFlight();bindEvidence();bindDifferences();bindCharts();bindLate();
 renderPage();refresh(focus);
}catch(error){fatal(error);}

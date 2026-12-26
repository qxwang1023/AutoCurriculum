function renderPage(launchDemo){
  localeText();
  pillGroup("presets",Object.entries(examples).map(([id,names])=>[id,local(names)]),S.preset,preset);
  if(launchDemo) preset("feedback",true);
  else showReplay(false);
  prepareAnalysis();
  renderLessonFilters(S.pricing!==undefined);
  factorial();
  records();
}
function attach(){
  $("downloads").onclick=exportEvidence;
  $("play").onclick=()=>running?jump(S.tick):play();
  $("back").onclick=()=>jump(S.tick-1);
  $("next").onclick=()=>jump(S.tick+1);
  $("restart").onclick=()=>{jump(0);play();};
  $("moment").oninput=e=>jump(+e.target.value);
  $("checkpoint").oninput=e=>changeCheckpoint(e.target.value);
  $("allFrames").onclick=()=>{updateSelector("member",0);$("checkpoint").focus();};
  $("copyCase").onclick=()=>{jump(S.tick);saveCase();};
  $("thrusts").onclick=e=>{
    const b=e.target.closest("button");
    if(b)jump(+b.dataset.step);
  };
  $("language").onclick=()=>{
    const resume=running;
    S.lang=txt("en","zh");
    renderPage(false);
    if(resume)play();
  };
  for(const [id,field] of Object.entries({panel:"panel",split:"block",member:"member",origin:"origin",sideA:"left",sideB:"right"})){
    $(id).onchange=e=>updateSelector(field,e.target.value);
  }
  $("contrast").onchange=e=>{S.contrast=+e.target.value;S.activeSplit=0;selectedEffect();};
  $("scorePanel").onchange=e=>{S.table=e.target.value;scoreTable();};
  $("practicePair").onchange=e=>{S.practice=e.target.value;renderPractice();};
  $("curveMode").onchange=e=>{S.curve=e.target.value;renderPractice();};
  $("practiceUnit").onchange=e=>{S.unit=e.target.value;drawHeat();gateInfo();};
  $("window").oninput=e=>moveCursor(+e.target.value);
  $("event").onchange=e=>{S.example=e.target.value;renderLesson();};
  $("teachingArm").onchange=e=>{S.teaching=e.target.value;renderLessonFilters();};
  document.addEventListener("visibilitychange",()=>{
    if(document.hidden&&running)jump(S.tick);
  });
  document.addEventListener("keydown",e=>{
    if(e.key==="Escape"&&running)jump(S.tick);
  });
  const resize=()=>{
    if(!flights.length)return;
    stage();
    drawCurves();
  };
  if(typeof ResizeObserver!=="undefined"){
    const observer=new ResizeObserver(resize);
    observer.observe($("scene"));
    observer.observe($("curve"));
  }else window.addEventListener("resize",resize);
}
try{
  requireRecord([...D.downloads,"support.json","support_ready.json"].every(key=>has(files,key)));
  requireRecord([...D.downloads,"support.json"].every(key=>has(D.attachments,key)));
  attach();
  renderPage(!loadURL());
  document.documentElement.dataset.ready="true";
}catch(error){
  warn(error);
}

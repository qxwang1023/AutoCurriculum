const exportLabels={
  students:["逐学生汇总","Students"],timeline:["学习检查点","Checkpoints"],means:["拆分均值","Partition means"],
  pairs:["学生配对差","Student differences"],intervals:["配对区间","Paired intervals"],shares:["时段练习份额","Practice shares"],
  peers:["同伴课表","Peer schedules"],errors:["失误与动作分数","Errors and action values"],
  origins:["按起点汇总","By start"],development:["开发与筛选","Development and selection"],
  decisions:["授课原因","Selection reasons"],overlap:["训练中途经过","In-flight overlap"],partners:["实时学生配对","Live partner alignment"],
  local:["逐组份额检查","Shares by partition"],bins:["燃料与可行动作","Fuel and feasible actions"]
};
let archiveCSV;
async function csv(name){
  try{
    archiveCSV=archiveCSV||read("sheets");
    const content=await (await inflate(archiveCSV[name])).arrayBuffer();
    save(name,new Blob([content],{type:"text/csv;charset=utf-8"}));
  }catch(err){alertError(err);}
}
function downloadFlight(){
  if(!scene||S.loaded!==S.split){tip(tr("试飞记录载入中","Flight loading"));return;}
  const [b,h,v,f]=taskInfo();
  const methods=[S.left,S.right].map((m,j)=>{
    const course=arm(m),decision=course.decisions[S.cp];
    return {method:m,flight:flights[j],last_lesson:decision,
      training_start:decision?scene.train[decision[1]][decision[2]]:null,
      review_options:course.options&&course.options[S.cp]};
  });
  jsonFile("flight-"+S.split+"-"+studentSeed()+"-"+S.task+".json",{
    run:cfg.number,scores:D.hashes.scores,partition:S.split,seed:studentSeed(),training_steps:S.cp*cfg.stride,
    task:S.task,bucket:b+1,start:[h,v,f],methods
  });
}
function development(){
  const {W,Y}=D.development;
  const teacherHeading=tr(["候选","机制","匹配","同伴面积差","末次差","固定面积差","末次差","得分"],
    ["ID","Rule","Match","Area over peer","Final","Area over fixed","Final","Score"]);
  const kinds={
    breadth:["候选覆盖","Coverage"],bridge:["早期衔接","Early links"],economy:["滑行反馈","Coast feedback"],
    frontier:["扩展查找","Extended scan"],reserve:["低燃料复习","Low reserves"],combined:["查找与滑行","Scan and coast"]
  };
  const teacher=r=>{
    const [a,b,c,d]=r.effects;
    const spec=Y.trials.find(x=>x.design.id===r.id).design;
    return [r.id,lang(kinds[spec.rule.kind]),r.adequate?"✓":"✗",
      effectLabel("auc",a),effectLabel("end",b),effectLabel("auc",c),effectLabel("end",d),r.score.toFixed(6)];
  };
  const bins=tr(["候选","开发面积","末次成功率","明确误选","开发得分","独立筛选得分"],
    ["ID","U area","Final success","Strict events","U score","W score"]);
  const fuel=W.trials.map(({design,rank,metrics})=>{
    const match=W.shortlist.find(x=>x.id===design.id);
    return [design.id,metrics.auc.toFixed(5),pct(metrics.end,3),metrics.quantities.strict,
      rank.score.toFixed(6),match?match.score.toFixed(6):"—"];
  });
  const blocks=[
    [tr("U 与 W · 燃料分箱","U and W · Fuel groups"),bins,fuel],
    [tr("U · 教师开发","U · Teacher development"),teacherHeading,Y.trials.map(x=>teacher(x.rank))],
    [tr("Y · 教师筛选","Y · Teacher selection"),teacherHeading,Y.shortlist.map(teacher)]
  ];
  setHTML("candidates",`<p>${tr("只看开发探针。每轮改一个主要因素，按预注册规则选出前三名，再换独立拆分筛选。W 选出 089，Y 选出 106。末次差用百分点。第 116、117 组因实际步数份额偏差过大排在匹配组之后。","Development probes only. Each trial changes one main factor. The three leaders progress to independent selection. W chose 089 and Y chose 106. Final differences use percentage points. Designs 116 and 117 rank behind matched designs because the step-share gap exceeded the limit.")}</p>`+
    blocks.map(([t,h,r])=>`<h3>${t}</h3><div class="scroller">${table(h,r)}</div>`).join(""));
}
function records(){
  const r=D.records;
  setText("studyNote",tr(
    "新登记 56 组拆分。20 组用于开发和筛选，36 组只在训练锁定后计分。每组 8 个学生种子，各练 5 种课表。共 "+number(r.steps)+" 步、"+number(r.frames)+" 个检查点、"+number(r.landings)+" 次同分布试飞。每组内三份起点清单互斥，跨组可能重复。016 的结论单独保留。",
    "Of 56 preregistered partitions, 20 served development and selection. The other 36 were scored only after training was locked. Eight student seeds per partition and five methods give "+number(r.steps)+" training steps, "+number(r.frames)+" checkpoints and "+number(r.landings)+" evaluation flights. Launch lists are disjoint within a partition and can overlap across partitions. Study 016 is reported separately."));
  development();
  const files=Object.keys(D.exports).filter(n=>n.endsWith(".csv"));
  const fileList=files.map(n=>`<button data-file="${n}"><svg aria-hidden="true"><use href="#save"/></svg>${lang(exportLabels[n.slice(9,-4)])}<small>CSV</small></button>`).join("");
  const controls=`<div class="file-grid">${fileList}<button data-action="results">${tr("研究结果","All results")}<small>JSON</small></button><button data-action="flight">${tr("当前试飞","Current flight")}<small>JSON</small></button></div>`;
  setHTML("files",controls);setHTML("downloads",controls);
  all("button[data-file]").forEach(el=>el.addEventListener("click",()=>csv(el.dataset.file)));
  all('button[data-action="results"]').forEach(el=>el.addEventListener("click",()=>jsonFile("practice.json",D)));
  all('button[data-action="flight"]').forEach(el=>el.addEventListener("click",downloadFlight));
  setHTML("sources",`<a href="../docs/practice-protocol.md">${tr("预注册方案","Registration")}</a> · <a href="../runs/082/manifest.json">${tr("起点清单","Assignments")}</a> · <a href="../runs/121/lock.json">${tr("训练锁","Lock")} ${D.hashes.lock.slice(0,12)}</a> · <a href="../runs/121/scores.json">${tr("计分索引","Score index")} ${D.hashes.scores.slice(0,12)}</a>`);
}
function overlays(){
  plotResults();learning();matching();errors();records();renderContext();
}
async function initialize(){
  listenFlight();listenPlots();listenInspect();listenContext();localize();
  click("download",()=>byId("exportDialog").showModal());
  click("close",()=>byId("exportDialog").close());
  click("lang",()=>{
    S.en=!S.en;localize();stop();
    if(scene&&S.loaded===S.split){reword();paint(S.tick);}
    overlays();
  });
  await visit({},true);
  incidents=await (await inflate(A.misses)).json();
  reserveTable=await (await inflate(A.geometry)).json();
  overlays();
  if(["#match","#effects","#errors","#learning","#records","#flight"].includes(location.hash)){
    byId(location.hash.slice(1)).scrollIntoView({block:"start"});
  }
}
initialize().catch(alertError);

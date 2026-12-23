const exportLabels={
  students:["逐学生汇总","Students"],timeline:["学习检查点","Checkpoints"],means:["拆分均值","Partition means"],
  pairs:["学生配对差","Student differences"],intervals:["配对区间","Paired intervals"],shares:["时段练习份额","Practice shares"],
  peers:["同伴课表","Peer schedules"],errors:["失误与动作分数","Errors and action values"],
  origins:["按起点汇总","By start"],development:["教师筛选","Teacher selection"]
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
  const dev=D.development;
  const labels=tr(["候选","依据","匹配","与同伴的面积差","末次差","与时段的面积差","末次差"],
                  ["ID","Rule","Match","Area over peer","Final","Area over time","Final"]);
  const desc={recent:["近期表现","Recent"],support:["访问计数","Visits"],actions:["动作计数","Actions"],
              phase:["分阶段","Phases"],credit:["结果加权","Outcome weights"]};
  const row=t=>{
    const def=dev.E.find(item=>item.id===t.id);
    const [a,b,c,d]=t.effects;
    return [t.id,has(desc,def.rule.kind)?lang(desc[def.rule.kind]):def.rule.kind,t.adequate?"✓":"✗",
            effectLabel("auc",a),effectLabel("end",b),effectLabel("auc",c),effectLabel("end",d)];
  };
  const labelF=tr(["燃料候选","开发分数","筛选分数"],["Fuel design","Development score","Selection score"]);
  const fuels=dev.fuel.map(t=>{
    const match=dev.F.ranking.find(x=>x.id===t.id);
    return [t.id,t.score.toFixed(6),match?match.score.toFixed(6):"—"];
  });
  const blocks=[
    [tr("E 与 F · 燃料分箱","E and F · Fuel groups"),labelF,fuels],
    [tr("E · 教师开发","E · Teacher development"),labels,dev.E.map(row)],
    [tr("G · 教师筛选","G · Teacher selection"),labels,dev.G.ranking.map(row)]
  ];
  setHTML("candidates",`<p>${tr("每轮只改一个因素，按预注册规则把前三名送往另一组拆分。048 与 068 分别在 F 和 G 胜出。末次差用百分点。这里的开发探针与正式计分分开。","Each trial changes one factor. The top three under each prespecified rule move to a separate selection panel. Designs 048 and 068 led on F and G respectively. Final differences use percentage points. These are development probes.")}</p>`+
    blocks.map(([t,h,r])=>`<h3>${t}</h3><div class="scroller">${table(h,r)}</div>`).join(""));
}
function records(){
  const r=D.records;
  setText("studyNote",tr(
    "先登记 38 组新拆分，用 14 组开发和筛选，剩余 24 组封存确认。每组 8 个学生种子各练 7 种课表，共 "+number(r.steps)+" 步、"+number(r.frames)+" 个检查点、"+number(r.landings)+" 次同分布试飞。每组内的训练、开发、封存起点互斥。不同拆分会有重叠，飞行途中也可能经过封存起点。",
    "Of 38 preregistered partitions, 14 were used for development and selection. Confirmation used 24 partitions, eight student seeds each and seven methods. The archive covers "+number(r.steps)+" training steps, "+number(r.frames)+" checkpoints and "+number(r.landings)+" in-distribution evaluation flights. Launch lists are disjoint within a partition. Other partitions and intermediate states may overlap."));
  development();
  const files=Object.keys(D.exports).filter(n=>n.endsWith(".csv"));
  const fileList=files.map(n=>`<button data-file="${n}"><svg aria-hidden="true"><use href="#save"/></svg>${lang(exportLabels[n.slice(9,-4)])}<small>CSV</small></button>`).join("");
  const controls=`<div class="file-grid">${fileList}<button data-action="results">${tr("研究结果","All results")}<small>JSON</small></button><button data-action="flight">${tr("当前试飞","Current flight")}<small>JSON</small></button></div>`;
  setHTML("files",controls);setHTML("downloads",controls);
  all("button[data-file]").forEach(el=>el.addEventListener("click",()=>csv(el.dataset.file)));
  all('button[data-action="results"]').forEach(el=>el.addEventListener("click",()=>jsonFile("feedback.json",D)));
  all('button[data-action="flight"]').forEach(el=>el.addEventListener("click",downloadFlight));
  setHTML("sources",`<a href="../docs/feedback-protocol.md">${tr("预注册方案","Registration")}</a> · <a href="../runs/044/manifest.json">${tr("起点清单","Assignments")}</a> · <a href="../runs/081/lock.json">${tr("训练锁","Lock")} ${D.hashes.lock.slice(0,12)}</a> · <a href="../runs/081/scores.json">${tr("计分索引","Score index")} ${D.hashes.scores.slice(0,12)}</a>`);
}
function overlays(){
  plotResults();learning();matching();errors();records();
}
async function initialize(){
  listenFlight();listenPlots();listenInspect();localize();
  click("download",()=>byId("exportDialog").showModal());
  click("close",()=>byId("exportDialog").close());
  click("lang",()=>{
    S.en=!S.en;localize();stop();
    if(scene&&S.loaded===S.split){reword();paint(S.tick);}
    overlays();
  });
  await visit({},true);
  incidents=await (await inflate(A.misses)).json();
  overlays();
  if(["#match","#effects","#errors","#learning","#records","#flight"].includes(location.hash)){
    byId(location.hash.slice(1)).scrollIntoView({block:"start"});
  }
}
initialize().catch(alertError);

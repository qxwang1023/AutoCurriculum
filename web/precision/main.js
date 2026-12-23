let files;
const exportsByName={
  subsets:["配对组合","Dyad subsets"],
  intervals:["主检验","Primary tests"],blocks:["嵌套种子分组","Nested blocks"],means:["拆分均值","Partition means"],pairs:["学生配对差","Paired differences"],
  shares:["练习时段","Practice windows"],checkpoints:["学习曲线","Learning curves"],origins:["按起点汇总","By launch"],errors:["末次失败","Final errors"],
  students:["学生记录","Students"],local:["逐组份额","Local exposure"],peers:["同伴课表","Peer schedules"]
};
async function download(name){
  try{
    if(name.endsWith(".json")){
      const id=name==="precision.json"?"study":"archive";
      save(name,new Blob([get(id).textContent+"\n"],{type:"application/json;charset=utf-8"}));
      return;
    }
    files=files||read("sheets");
    const buffer=await (await decompress(files[name])).arrayBuffer();
    save(name,new Blob([buffer],{type:"text/csv;charset=utf-8"}));
  }catch(e){message(e);}
}
function documents(){
  const r=D.records,f=r.focus;
  const hits=arms.map(m=>caption(m)+" "+f.landings[m]+" / "+f.attempts).join(" · ");
  const cost=tr("完整 Z 面板共 "+number(r.students)+" 名学生、"+number(r.steps)+" 个训练交互、"+number(r.draws)+" 次选题、"+number(r.frames)+" 个策略快照和 "+number(r.landings)+" 次原范围试飞。三组均不额外探测。复用了实时组的供课记录，另行生成同伴课表还需训练供课学生。",
    "Z contains "+number(r.students)+" students, "+number(r.steps)+" interactions, "+number(r.draws)+" lesson draws, "+number(r.frames)+" policy snapshots and "+number(r.landings)+" in-range flights. None of the arms adds probes. Donor tapes come from the live arm. An independent tape would cost one donor student.");
  const focus=f.attempts?tr("上轮最常失败的起点 15 / −4 / 8 在本次的末次成功次数为 ","Final landings at 15 / −4 / 8, the most frequent live failure in R, were ")+hits+tr("。","."):
   tr("上轮难例未抽入本次封存清单。","The earlier hard case was absent from the Z held-out starts.");
  html("totals",`<p>${cost}</p><p>${focus}</p><p>${tr("Z 只复验已经选定的教师。T、R、Z 各自保留判定。拆分内的起点清单互斥，跨拆分可重叠。训练途中也可能经过封存的起始状态。","Z replicates a previously selected teacher. T, R and Z keep separate decisions. Starts are disjoint within a partition and can recur across partitions. A training flight can pass through a held-out initial state.")}</p>`);
  const labels=Object.keys(exportsByName).map(k=>["precision_"+k+".csv",tr(...exportsByName[k])]).filter(([k])=>Object.hasOwn(D.exports,k));
  labels.push(["precision.json",tr("完整统计","Statistics")],["precision_outcomes.json",tr("全部试飞结果","All outcomes")]);
  html("files",labels.map(([key,name])=>`<button data-file="${key}">${name}<small>${key.split(".")[1].toUpperCase()}</small></button>`).join(""));
  html("links",`<a href="../runs/122/manifest.json">${tr("预注册拆分","Assignments")}</a>
    <a href="../runs/123/lock.json">${tr("训练锁","Training lock")} ${D.hashes.lock.slice(0,12)}</a>
    <a href="../runs/123/scores.json">${tr("计分索引","Score index")} ${D.hashes.scores.slice(0,12)}</a>
    <a href="../docs/precision-records.md">${tr("数据字典","Data dictionary")}</a>
    <a href="choices.html${tr("","?lang=en")}">${tr("R 的第一次选题分歧","First different lesson in R")}</a>
    <a href="practice.html${tr("","?lang=en")}#effects">${tr("R 的八项检验","Eight R tests")}</a>`);
}
function sensitivity(){
  const titles=tr(["实时减去","指标","去掉单一起点的均差范围","实时领先组数","桶内起点等权"],
    ["Live minus","Measure","Mean gap after each omission","Positive partitions","Equal starts by bucket"]);
  html("omissions",table(titles,D.plan.primary.map(([a,b,k])=>{
    const row=D.support.contrasts[a+"-"+b][k];
    return [caption(b),metricName(k)+unit(k),row.mean_range.map(n=>format(n,k)).join(" … "),
      row.vote_range.join("–"),format(row.equal,k)];
  })));
  const head=tr(["教师","可滑行却加推力","需推力却滑行","推力选错档","并列","未访问","其中第一步"],
    ["Teacher","Burned instead of coasting","Coasted instead of burning","Wrong thrust level","Tie","Unvisited","At launch"]);
  html("directions",table(head,arms.map(m=>{
    const row=D.support.errors[m];
    return [caption(m),...["burn","coast","other","tie","unvisited","first"].map(k=>number(row[k]))];
  })));
}
function paint(){
  localize();panel();phase();averageTable();exposure();documents();sensitivity();launch();
}
async function initialize(){
  gridEvents();exploreEvents();
  click("lang",()=>{S.en=!S.en;text("copied","");paint();});
  click("allFiles",()=>{
    try{
      const bytes=Uint8Array.from(atob(get("bundle").textContent),x=>x.charCodeAt(0));
      save("precision_tables.zip",new Blob([bytes],{type:"application/zip"}));
    }catch(e){message(e);}
  });
  change("local",s=>{S.local=s;local();});
  on("files","click",e=>{
    const b=e.target.closest("[data-file]");if(b)download(b.dataset.file);
  });
  paint();
  await loadScene();
  const anchor=location.hash.slice(1);
  if(["main","starts","course","shares","data"].includes(anchor))get(anchor).scrollIntoView();
}
initialize().catch(message);

let compareTimer=0, compareFlights=[], comparisonFrame=0;

function drawFailure(position=null){
  const box=$("comparison");
  const {original,partial,target} = data.diagnostics;
  const exampleMethod="progress";
  const cases=[original,partial];
  const examples=cases.map(c=>c.examples[exampleMethod][0]);
  compareFlights=examples.map(e=>simulate(target.state,e.actions));
  const n=Math.max(...compareFlights.map(f=>f.length))-1;
  const at=position===null?n:position;
  const [h,v,f]=target.state;
  const maxHeight=Math.max(1,...compareFlights.flat().map(row=>row.h));
  $("failureLead").textContent=tr(
    `最常失败的封存起点为高度 ${h}、速度 ${signed(v)}、燃料 ${f}。下方重放学习进展教师在种子 ${examples[0].seed} 的两次末期试飞。`,
    `The most frequent held-out failure started at height ${h}, speed ${signed(v)} and fuel ${f}. Replay both end policies for Progress, seed ${examples[0].seed}.`);
  box.innerHTML=compareFlights.map((flight,j)=>{
    const stop=Math.min(flight.length-1,at);
    const x=i=>26+392*i/n, y=a=>118-88*a/maxHeight;
    const color=j?"#157f7e":"#bb5d42";
    const path=flight.map((row,i)=>(i?"L":"M")+x(i)+" "+y(row.h));
    const sample=flight[stop];
    const title=j?tr("部分共享","Partial sharing"):tr("原分箱","Original bins");
    const actions=flight.slice(1).map((row,k)=>`<b class="${k<stop?"active":""}">${row.a}</b>`).join("");
    const text=tr(`${title}，第 ${stop} 步，高度 ${sample.h}，剩余燃料 ${sample.f}`,
                  `${title}, step ${stop}, height ${sample.h}, fuel ${sample.f}`);
    return `<div class="case-side"><div class="case-heading"><h3>${title}</h3><b>${cases[j].won}/${cases[j].n}</b><span>${tr("次成功","landed")}</span></div>
      <svg class="mini-trajectory" role="img" aria-label="${text}" viewBox="0 0 444 148">
        <path d="M26 30H428M26 74H428" stroke="#d9e4ee" stroke-dasharray="4 5" fill="none"/>
        <path d="M26 118H428" stroke="#b0c3d6" stroke-width="2"/>
        <text x="0" y="34">${maxHeight}</text><text x="0" y="121">0</text>
        <text x="26" y="14">${tr("高度","Height")}</text>
        <text x="425" y="14" text-anchor="end">${tr("剩余燃料 ","Fuel left ")}${sample.f}</text>
        <path d="${path.join(" ")}" stroke="#c4d1df" stroke-width="2.5" stroke-dasharray="5 4" fill="none"/>
        <path d="${path.slice(0,stop+1).join(" ")}" fill="none" stroke="${color}" stroke-width="3.5" stroke-linejoin="round"/>
        ${Array.from({length:n+1},(_,i)=>`<text x="${x(i)}" y="140" text-anchor="middle">${i}</text>`).join("")}
        ${flight.slice(0,stop+1).map((row,i)=>`<circle cx="${x(i)}" cy="${y(row.h)}" r="${i===stop?6:3.5}" stroke="${color}" fill="white" stroke-width="2.5"/>`).join("")}
      </svg>
      <div class="example-commands"><span>${tr("推力","Thrust")}</span>${actions}${sample.result?tag(sample.result):""}</div></div>`;
  }).join("");
  const counts=Object.entries(original.visits), total=counts.reduce((s,[,k])=>s+k,0);
  const less=counts.reduce((s,[fuel,k])=>s+(Number(fuel)<f?k:0),0);
  $("whyFailure").textContent=tr(
    `原分箱把燃料 0、1、2 合并。这个状态对应的 ${fmt(total)} 次训练更新中，有 ${fmt(less)} 次实际燃料更少。原策略第一步就耗尽燃料。部分共享将这三档分开，学生先滑行，最后一步才用推力 2 刹车。`,
    `The original table groups fuel 0, 1 and 2. Of ${fmt(total)} updates to this row, ${fmt(less)} came from lower-fuel states. The first policy burns everything at launch. Partial sharing separates these levels and this student saves thrust 2 for the last step.`);
  $("failureNote").textContent=tr(
    "每组计数包括四位主要教师和 16 个种子。此例按原分箱失败次数选出，分箱效果应看全表。横轴为飞行步，纵轴为高度。",
    "Counts pool four core teachers and 16 seeds. This example was selected by original failure count. Use the full table for the overall effect. Horizontal axis shows flight step, vertical axis height.");
}

function replayBoth() {
  clearInterval(compareTimer);
  comparisonFrame=0;
  drawFailure(comparisonFrame);
  compareTimer=setInterval(()=>{
    comparisonFrame++;
    drawFailure(comparisonFrame);
    if(comparisonFrame>=Math.max(...compareFlights.map(f=>f.length))-1) clearInterval(compareTimer);
  },650);
}

function methodsCopy(){
  const meanOverlap=study.table.uniform.overlap.mean;
  const pairs=[
    [tr("世界与奖励","Dynamics and rewards"),
     tr("推力可取 0、1、2，且不能超过燃料。每步先扣燃料，再把速度加上推力减 1，最后用新速度更新高度。触地立即判定，先于超时。软着陆奖励 +1，坠毁、越过高度 40 或 24 步超时得 −1，其余为 0。",
        "A thrust of 0, 1 or 2 must be affordable. Spend fuel, add thrust minus one to velocity, then add the new velocity to height. Touchdown takes priority over timeout. Soft landing earns +1. Crash, exceeding height 40 and a 24-step timeout earn −1. Other transitions earn zero.")],
    [tr("未见初始条件的边界","What was held out"),
     tr(`1,782 个可解起点按余量分成五桶。训练、开发和封存各有 1,072、355、355 个起点。按桶均匀训练时，封存起点中平均约 ${Math.round(meanOverlap)} 个三元组也曾作为训练中间状态出现。`,
        `The 1,782 feasible starts are grouped by fuel margin. Training, development and evaluation have 1,072, 355 and 355 disjoint starts. With uniform sampling, about ${Math.round(meanOverlap)} of the 355 held-out triples also occurred mid-training.`)],
    [tr("教师能看到什么","Teacher inputs"),
     tr("教师只看训练记录和已用步数。进展教师先轮询，窗口不足时均匀抽样。之后按前后两段各 24 课的成功率变化加权，回落补偿系数为 0.8，平滑项为 0.02，均匀复习占 10%。额外探测为 0 步。",
        "Teachers see training history and the step clock. Progress warms up in rotation and falls back to uniform draws until two 24-lesson windows are full. It weights gains and discounts declines by 0.8, adds 0.02 smoothing and mixes in 10% uniform review. No extra probing steps.")],
    [tr("复核结果","Reproduce the tables"),
     tr("曲线面积按梯形积分后除以训练总步数。配对区间只反映训练种子间波动。封存结果从锁定快照一次性计算。项目根目录执行 <code>python run.py report</code> 可离线重建本页。",
        "Area is the trapezoidal integral divided by training steps. Paired intervals capture variation across training seeds. The held-out outcomes were recorded once from frozen snapshots. Run <code>python run.py report</code> in the project root to rebuild this page offline.")]
  ];
  $("methodCopy").innerHTML=pairs.map(([title,copy])=>`<div><h3>${title}</h3><p>${copy}</p></div>`).join("");
}

function exportData(kind) {
  let lines=[], mime="text/csv;charset=utf-8", extension="csv", payload="";
  if (kind==="all") {
    mime="application/json"; extension="json"; payload=JSON.stringify(data);
  } else if(kind==="replay") {
    lines=[["method","seed","mode","training_step","flight_step","height","speed","fuel","thrust","outcome"]];
    const source=ui.actual ? "training" : "checkpoint";
    frames.forEach((f,i)=>lines.push([ui.method,ui.seed,source,ui.actual?currentDraw[0]:clock[ui.cp],i,f.h,f.v,f.f,i?f.a:"",f.result]));
  } else if (kind==="paired" || kind==="paired_areas") {
    const cols=["n","mean","sd","low","high","wins","ties"];
    if(kind==="paired") lines.push(["scope","left_minus_right","metric",...cols]);
    else lines.push(["scope","left_minus_right","seed","auc","B1","B2","B3","B4","B5","mean_without_seed"]);
    for(const [scope,pairs] of [[study.number,study.comparisons],
          [data.alternate.number,data.alternate.comparisons],["sensitivity",data.sensitivity]]){
      for(const [pair,metrics] of Object.entries(pairs)){
        if(kind==="paired"){
          for(const [key,stat] of Object.entries(metrics)) lines.push([scope,pair,key,...cols.map(c=>stat[c])]);
        } else {
          for(const row of data.breakdown[scope][pair].rows)
            lines.push([scope,pair,row.seed,row.auc,...row.buckets,row.without]);
        }
      }
    }
  } else if (kind==="recovery" || kind==="intervention") {
    const cols=["pre","post","drop","recovery","restricted_recovery","block_steps","easy_end","loss_area"];
    lines.push(["run","method","seed",...(kind==="recovery"?["steps_since_release","B1"]:cols)]);
    for(const m of study.methods){
      for(const r of study.shock_rows[m]){
        const prefix=[study.number,m,r.seed];
        if(kind==="intervention") lines.push([...prefix,...cols.map(k=>r[k])]);
        else r.recovery_steps.forEach((x,i)=>lines.push([...prefix,x,r.recovery_rates[i]]));
      }
    }
  } else {
    const ids=["run","method","seed"];
    const fields=["auc","end","b5","worst","forget","peak_drop","reached","restricted_steps","train_success",
                  "length","episodes","censored","teacher_s","training_s","extra_steps","dev_end","dev_auc","shift","overlap"];
    const buckets=["B1","B2","B3","B4","B5"];
    if(kind==="seeds") lines.push([...ids,...fields]);
    if(kind==="curves") lines.push([...ids,"step","macro","forgetting",...buckets]);
    if(kind==="sampling") lines.push([...ids,"from_inclusive","to_exclusive",...buckets]);
    for(const exp of [data.main,data.alternate]){
      for(const m of exp.methods){
        for(const r of exp.rows[m]){
          const prefix=[exp.number,m,r.seed];
          if(kind==="seeds") lines.push([...prefix,...fields.map(k=>r[k])]);
          if(kind==="curves") r.steps.forEach((x,i)=>lines.push([...prefix,x,r.macro[i],r.forgetting[i],...r.by_bucket[i]]));
          if(kind==="sampling") r.starts.forEach((row,i)=>lines.push([...prefix,r.steps[i],r.steps[i+1],...row]));
        }
      }
    }
  }
  if (extension==="csv") payload="\ufeff"+lines.map(row=>row.join(",")).join("\r\n")+"\r\n";
  const link=document.createElement("a");
  const url=URL.createObjectURL(new Blob([payload],{type:mime}));
  link.href=url;
  link.download=`autocurriculum-${kind}.${extension}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2500);
  $("downloads").open=false;
}

function wirePage(){
  $("downloads").onclick=e=>{
    const button=e.target.closest("button[data-export]");
    if(button) exportData(button.dataset.export);
  };
  document.addEventListener("click",e=>{
    if(!$("downloads").contains(e.target)) $("downloads").open=false;
  });
  document.addEventListener("keydown",e=>{
    if(e.key==="Escape"&&$("downloads").open){
      $("downloads").open=false;
      $("downloads").querySelector("summary").focus();
    }
  });
  $("language").onclick=()=>{
    const oldPosition=position;
    stopFlight();
    clearInterval(compareTimer);
    ui.en=!ui.en;
    translateStatic();
    controls();
    loadFlight(false);
    seek(oldPosition);
    drawResearch();
    drawFailure();
    stressCheck($("stressWorst").getAttribute("aria-pressed")==="true");
    methodsCopy();
  };
  $("comparePlay").onclick=replayBoth;
  const navLinks=[...document.querySelectorAll(".nav a")];
  let scheduled=false;
  function nav(){
    const threshold=Math.max(119,window.innerHeight*.29);
    let selected=navLinks[0];
    for(const link of navLinks){
      if($(link.hash.slice(1)).getBoundingClientRect().top<=threshold) selected=link;
    }
    if (window.innerHeight+window.scrollY>=document.documentElement.scrollHeight-8) selected=navLinks.at(-1);
    for(const link of navLinks){
      if(link===selected) link.setAttribute("aria-current","location");
      else link.removeAttribute("aria-current");
    }
    scheduled=false;
  }
  window.addEventListener("scroll",()=>{
    if(!scheduled){scheduled=true;requestAnimationFrame(nav);}
  },{passive:true});
  nav();
}

// Optional links from the bilingual guides. Only allow values from this study.
const requested=new URLSearchParams(location.search);
if(requested.get("lang")==="en") ui.en=true;
const requestedTask=["high","brake","low","gentle"].indexOf(requested.get("task"));
if(requestedTask>=0) ui.task=requestedTask;
if(requested.has("step")&&clock.includes(Number(requested.get("step")))) ui.cp=clock.indexOf(Number(requested.get("step")));
if(study.methods.includes(requested.get("teacher"))) ui.method=requested.get("teacher");
if(config.seeds.includes(Number(requested.get("seed")))) ui.seed=Number(requested.get("seed"));
translateStatic();
controls();
wireFlight();
wirePage();
drawResearch();
wireResearch();
bindStress();
drawFailure();
methodsCopy();
loadFlight(!reduced.matches && !location.hash && !document.hidden);

// The guide and numeric tables use the same rows as the charts.
function selection(){
  const winner=D.choice.winner, recipe=winner.recipe;
  $("finalists").innerHTML=D.choice.ranking.map(item=>{
    const selected=item.id===winner.id;
    const delta=item.delta, effect=item.feedback;
    return `<div class="finalist ${selected?"chosen":""}">
      <div class="metric-line"><b>${tr("候选 ","Teacher ")}${item.id}</b>
      <span>${selected ? tr("入选","Selected") : tr("未入选","Runner-up")}</span></div>
      <strong>${sign(item.score,5)}</strong><small>${tr("独立筛选分","Validation score")}</small>
      <div class="short-table">
        <span>${tr("相对","Reference")}</span><span>${tr("面积差","Δ area")}</span><span>${tr("末值差","Δ end")}</span>
        <span>${tr("按桶均匀","Uniform")}</span><b>${sign(delta.auc.mean,5)}</b><b>${sign(delta.end.mean*100)} ${tr("点","pp")}</b>
        <span>${tr("关闭反馈","No feedback")}</span><b>${sign(effect.auc.mean,5)}</b><b>${sign(effect.end.mean*100)} ${tr("点","pp")}</b>
      </div>
    </div>`;
  }).join("");
  $("policyHeading").textContent=tr(`教师 ${winner.id} 如何出题`,`How teacher ${winner.id} assigns practice`);
  const until=recipe.schedule[1][0];
  const span=until===1 ? tr("第 8,000 步起","From step 8,000 onward") : tr("第 8,000 至 23,999 步","From step 8,000 through 23,999");
  $("policy").textContent=tr(
    `教师只看各桶最近 ${recipe.window} 次已完成的训练。加上 ${recipe.prior_count} 次胜负各半的虚拟观测后，估计各桶成功率。成功率越低，抽中概率越高。${span}，燃料最紧的 B5 权重再乘 1.5。最后把 ${pct(recipe.mix,0)} 的概率分给均匀抽取。关闭反馈后仍按相同时段加权。两组都没有额外试飞。`,
    `The teacher estimates success from at most ${recipe.window} completed training flights per bucket, with ${recipe.prior_count} equally split pseudo-observations. Lower success raises the draw probability. ${span}, B5 gets a 1.5× weight multiplier. The teacher mixes in ${pct(recipe.mix,0)} uniform draws. The control follows the same clock with feedback off. Neither receives extra flights.`);
  const changes={
    "016":["近期错误率","Recent errors"],"017":["反馈增益 8","Error gain 8"],"018":["反馈增益 12","Error gain 12"],
    "019":["固定先验拟合平均选题","Match mean exposure"],"020":["128 次窗口","128 flights"],"021":["桶内无放回轮换","Shuffled cycles"],
    "022":["间隔复习失败题","Spaced retries"],"023":["32 次窗口","32 flights"],"024":["首段 B5 权重翻倍","Early 2× B5"],
    "025":["中后段增强反馈","Later gain increase"],"026":["中段 B5 权重翻倍","Mid-course 2× B5"],
    "027":["中段 B5 权重 ×1.5","Mid-course 1.5× B5"],"028":["延续至训练结束","Maintain late bias"],
    "029":["指数平滑","Age-weighted errors"],"030":["提前至 4,000 步","Bias from step 4,000"],
    "031":["均匀混合 10%","10% uniform"],"032":["均匀混合 40%","40% uniform"],"033":["8 个伪观测","8 pseudo-observations"]
  };
  const labels=tr(["候选","参照","单项改动","面积","末值","B5 占比","面积正向","末值正向","开发分"],
                  ["ID","Parent","Change","Area","End","B5 share","Area wins","End wins","Design score"]);
  const rows=D.development.designs.map(x=>{
    const count=k=>Object.values(x.delta[k].splits).filter(v=>v>0).length;
    return [x.id,x.trial.parent,tr(...changes[x.id]),fixed(x.active.auc,5),pct(x.active.end),pct(x.active.share[4],1),
            count("auc")+"/4",count("end")+"/4",sign(x.score,5)];
  });
  table("designTable",labels,rows);
  $("designNotes").textContent=tr(
    "开发与筛选各用 4 组不同拆分，每组 6 个训练种子。开发分取面积差和末值差中较小的一项，加上二者之和的 1/4。前三名参加独立筛选，再加上相对关闭反馈的同类得分的 1/4。计算使用原始比例，排名不参考正式评测。",
    "Design and validation use separate sets of four partitions, six training seeds each. Merit is the smaller of the two gains over uniform plus one quarter of their sum. The three finalists repeat this on validation, adding one quarter of the merit against their own control. All scores use fractions. Confirmation data play no role in selection.");
  const cold=D.checked;
  const limitations=tr([
    "每组从同一个有限网格重新分层随机洗牌，1,072 个训练起点、355 个开发起点、355 个封存起点在本组内互斥。同一起点可以出现在其他组，也可能在训练飞行途中经过。结论仅适用于这个整数世界。",
    "原燃料分箱按每三格一组，最高一组合并剩余区间。部分共享把 0、1、2 单独保留，再分成 3–5、6–8 和至少 9。只有原分箱均匀组使用原表示。",
    "每名学生从零开始，采用相同学习率、探索进度和动作约束。封存成功率先分桶计算，再对五桶等权平均。面积按每 2,000 步的曲线做梯形积分，除以 40,000。",
    `独立复核了 ${fmt(cold.held_end)} 条封存末次轨迹和 ${fmt(cold.shift_end)} 条高空轨迹。起点图可查看所有封存末次动作。每组 B1、B3 的中位起点及 B5 的 6 个等距序位还保留了全部检查点，共 ${fmt(cold.replay_paths)} 条轨迹。动画在相邻整数帧之间平滑移动。`
  ],[
    "Every partition reshuffles the same finite grid within each bucket. The 1,072 training, 355 development and 355 held-out starts are disjoint inside a split. A state can appear in another split or along a training flight. The conclusions are specific to this integer world.",
    "Original fuel bins have width three and a pooled top bin. Partial sharing preserves 0, 1 and 2 separately, then uses 3–5, 6–8 and at least 9. Only the original uniform reference uses the original bins.",
    "Every student starts from zero with the same learning rate, exploration schedule and action constraints. Each score equally weights five bucket rates. Area uses trapezoids at 2,000-step intervals divided by 40,000.",
    `Independent arithmetic checks cover ${fmt(cold.held_end)} held-out and ${fmt(cold.shift_end)} higher-start endpoint paths. The grid links to every held-out endpoint. The median B1 and B3 starts plus six spaced B5 ranks provide ${fmt(cold.replay_paths)} saved flights across all checkpoints. Animation interpolates height between observations.`
  ]);
  $("limits").innerHTML=limitations.map(s=>`<p>${s}</p>`).join("");
}

function goFlight(s,k){
  leaveGridFlight();
  [ui.right,ui.left]=methodsFor();
  ui.split=s;ui.seed=String(k);
  ui.cp=20;
  const tasks=D.replay[s].starts, group=D.replay[s].seeds[ui.seed];
  const find=tasks.findIndex(([,,start],j)=>{
    const status=m=>trajectory(start,group[m].actions[ui.cp][j]).at(-1).status;
    return status(ui.left)!==status(ui.right);
  });
  ui.task=find<0?Math.max(2,ui.task):find;
  drawFlight(true);renderEvidence();
  $("flight").scrollIntoView({block:"start",behavior:reduced.matches?"instant":"smooth"});
  $("viewport").focus({preventScroll:true});
}

function downloadFile(name,body,type){
  const url=URL.createObjectURL(new Blob([body],{type}));
  const link=document.createElement("a");
  link.href=url;link.download=name;document.body.append(link);
  link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function downloadFlight(){
  let text="side,method,split,seed,bucket,held_index,training_step,flight_step,height,speed,fuel,thrust,status\r\n";
  const [b,i]=flightStart();
  track.paths.forEach((p,n)=>p.forEach((f,j)=>{
    text+=["AB"[n],n?ui.right:ui.left,ui.split,ui.seed,b+1,i,ui.cp*cfg.stride,j,f.h,f.v,f.f,f.a,f.status].join(",")+"\r\n";
  }));
  downloadFile(`flight-${ui.split}-${ui.seed}-${ui.cp*cfg.stride}.csv`,text,"text/csv;charset=utf-8");
}

function showAll(){
  const current=inspection.rows[inspection.at];
  translate();drawFlight(false,true);renderEvidence();renderTable();renderLearning();renderInspection(current);renderProfile();selection();
}
function openCase(name){
  leaveGridFlight();
  Object.assign(ui,D.examples[name]);
  ui.comparison=ui.right+"-"+ui.left;
  drawFlight(true);
  renderEvidence();
  renderBucketBars();
}
function seek(t){
  if(ui.endpoint)return;
  ui.cp=Math.max(0,Math.min(20,t));
  drawFlight(false);
}
function changeSplit(s){
  leaveGridFlight();
  ui.split=s;
  ui.seed=String(cfg.splits[s][0]);
  drawFlight(false);renderPairs();
  all("[data-split]").forEach(e=>active(e,e.dataset.split===ui.split));
}
$("splitID").onchange=e=>changeSplit(e.target.value);
$("seedID").onchange=e=>{
  ui.seed=e.target.value;
  if(ui.fromGrid&&ui.fromGrid.join(",")===startView.state.join(",")){
    startView.student=ui.split+"-"+ui.seed;
    $("oStudent").value=startView.student;
  }
  drawFlight(true);renderPairs();
};
$("launch").onchange=e=>{
  const choice=Number(e.target.value);
  if(choice<D.replay[ui.split].starts.length){leaveGridFlight();ui.task=choice;drawFlight(true);}
};
$("returnTimeline").onclick=()=>{
  leaveGridFlight();drawFlight(false);$("checkpoint").focus({preventScroll:true});
};
lanes.forEach((lane,i)=>{
  lane.pick.onchange=e=>{
    const newName=e.target.value,here=i?"right":"left",other=i?"left":"right";
    if(ui[other]===newName)ui[other]=ui[here];
    ui[here]=newName;
    drawFlight(true);
  };
});
$("checkpoint").oninput=e=>seek(Number(e.target.value));
all("[data-at]").forEach(button=>button.onclick=()=>seek(Number(button.dataset.at)));
$("burns").onclick=e=>{const btn=e.target.closest("[data-frame]");if(btn)jump(Number(btn.dataset.frame));};
$("presets").onclick=e=>{const btn=e.target.closest("[data-case]");if(btn)openCase(btn.dataset.case);};
$("repeat").onclick=()=>play(true);
$("play").onclick=toggle;
$("prev").onclick=()=>jump(ui.frame-1);
$("next").onclick=()=>jump(ui.frame+1);
$("viewport").onkeydown=e=>{
  if(e.target!==$("viewport") || e.ctrlKey || e.altKey || e.metaKey)return;
  const key=e.key;
  if([" ","ArrowRight","ArrowLeft","Home","End"].includes(key)){
    e.preventDefault();
    if(key===" ")toggle();
    else jump(key==="Home"?0:key==="End"?track.end:ui.frame+(key==="ArrowRight"?1:-1));
  }
};
$("language").onclick=()=>{ui.en=!ui.en;showAll();};
$("contrast").onchange=e=>{ui.comparison=e.target.value;renderEvidence();renderBucketBars();};
$("switches").onclick=e=>{
  const btn=e.target.closest("[data-compare]");
  if(btn){ui.comparison=btn.dataset.compare;renderEvidence();renderBucketBars();}
};
$("primaryCharts").onclick=e=>{
  const btn=e.target.closest("[data-split]");
  if(btn){ui.metric=btn.dataset.metric;changeSplit(btn.dataset.split);}
};
function inspectSplit(e){
  const btn=e.target.closest("[data-split]");
  if(btn)showSplit(btn.dataset.split);
}
$("primaryCharts").onmouseover=inspectSplit;
$("primaryCharts").onfocusin=inspectSplit;
$("primaryCharts").onmouseleave=()=>showSplit(ui.split);
$("primaryCharts").onfocusout=()=>showSplit(ui.split);
$("worst").onclick=()=>changeSplit(D.comparisons[ui.comparison][ui.metric].worst);
$("pairs").onclick=e=>{
  const btn=e.target.closest("[data-seed]");
  if(btn)goFlight(ui.split,btn.dataset.seed);
};
$("scope").onchange=renderTable;
$("bucket").onchange=e=>{ui.bucket=Number(e.target.value);renderLines();renderBucketBars();};
$("heatMethod").onchange=e=>{ui.heat=e.target.value;renderHeat();};
$("exposureType").onclick=e=>{
  if(e.target.dataset.exposure){ui.exposure=e.target.dataset.exposure;renderHeat();}
};
$("legend").onclick=e=>{
  const btn=e.target.closest("[data-series]");
  if(!btn)return;
  const m=btn.dataset.series;
  if(ui.shown.has(m)){
    if(ui.shown.size>1)ui.shown.delete(m);
  } else ui.shown.add(m);
  active(btn,ui.shown.has(m));
  renderLines();
};
$("probe").oninput=e=>{ui.probe=Number(e.target.value);renderLines();};
function heatEvent(e){
  const cell=e.target.closest("[data-col]");
  if(cell)heatRead(Number(cell.dataset.col),Number(cell.dataset.row));
}
$("heatmap").onmouseover=heatEvent;
$("heatmap").onfocusin=heatEvent;
$("heatmap").onclick=e=>{
  const cell=e.target.closest("[data-col]");
  if(cell){
    heatEvent(e);ui.probe=Number(cell.dataset.col)+1;
    ui.bucket=Number(cell.dataset.row);$("bucket").value=String(ui.bucket);
    if(!ui.shown.has(ui.heat)){ui.shown.add(ui.heat);active(document.querySelector(`[data-series="${ui.heat}"]`),true);}
    renderLines();renderBucketBars();
  }
};
$("bucketBars").onclick=e=>{
  const btn=e.target.closest("[data-bucket]");
  if(btn){
    const b=Number(btn.dataset.bucket);
    ui.bucket=ui.bucket===b?-1:b;$("bucket").value=String(ui.bucket);
    methodsFor().forEach(m=>ui.shown.add(m));
    renderLearning();
  }
};
$("downloads").addEventListener("keydown",e=>{
  if(e.key==="Escape"){$("downloads").open=false;$("downloads").querySelector("summary").focus();}
});
document.addEventListener("click",e=>{
  if(!e.target.closest("#downloads summary"))$("downloads").open=false;
});
$("exportFlight").onclick=downloadFlight;
$("exportAll").onclick=()=>downloadFile("multisplit-replays.json",JSON.stringify(M?{...D,matched:M}:D),"application/json");
// Standalone pages include losslessly compressed copies. Older browsers
// can use the sibling CSV files through the links without this handler.
if(typeof DecompressionStream==="function"){
  all("#downloads a[download],#profileDownloads a[download],#origins a[download]").forEach(link=>{
    link.addEventListener("click",async event=>{
      event.preventDefault();
      const name=link.getAttribute("href");
      const store=link.closest("#profileDownloads")?"profileFiles":"tables";
      const bytes=Uint8Array.from(atob(JSON.parse($(store).textContent)[name]),x=>x.charCodeAt(0));
      const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
      downloadFile(name,await new Response(stream).arrayBuffer(),"text/csv;charset=utf-8");
    });
  });
}
document.addEventListener("visibilitychange",()=>{if(document.hidden && ui.playing)jump(ui.frame);});
let layout;
window.addEventListener("resize",()=>{
  cancelAnimationFrame(layout);layout=requestAnimationFrame(()=>{renderLines();profileChart();});
});
const sections=all(".nav a");
function updateNav(){
  const current=sections.filter(a=>document.querySelector(a.hash).getBoundingClientRect().top<=145).at(-1)??sections[0];
  for(const a of sections){
    if(a===current)a.setAttribute("aria-current","location");else a.removeAttribute("aria-current");
  }
}
window.addEventListener("scroll",updateNav,{passive:true});
showAll();updateNav();
if(location.hash==="#allocation")$("allocation").open=true;
if(Object.hasOwn(caseIDs,params.get("error")))selectIssue(params.get("error"));
if(!reduced.matches && (!location.hash||location.hash==="#flight"))play();

// The fixed recipe and the evidence available immediately before each draw
// suffice to reconstruct the five probabilities. No student state is used.
function lessonRates(record){
  const recipe=D.choice.winner.recipe;
  const [at,b,,,,prob,counts]=record;
  const [,prior,gain]=recipe.schedule.find(([until])=>at<until*cfg.steps);
  const smooth=counts.map(([w,n])=>(w+recipe.prior_count/2)/(n+recipe.prior_count));
  const weights=smooth.map((p,j)=>recipe.prior[j]*prior[j]);
  const mix=a=>{
    const total=a.reduce((s,v)=>s+v,0);
    return a.map(x=>(1-recipe.mix)*x/total+recipe.mix/a.length);
  };
  const off=mix(weights), on=mix(weights.map((w,j)=>w*Math.exp(gain*(.5-smooth[j]))));
  if(Math.abs(on[b]-prob)>5.01e-10)throw Error("Draw differs from the recorded probability");
  return {smooth,weights,off,on};
}

function explainLesson(rec){
  const panel=$("allocation");
  panel.hidden=ui.left!=="adaptive" && ui.right!=="adaptive";
  if(panel.hidden)return;
  const step=rec?rec[0]:0;
  $("assignedAt").textContent=tr(`${ui.split} · 种子 ${ui.seed} · 出题时已训练 ${fmt(step)} 步`,
    `${ui.split} · Seed ${ui.seed} · ${fmt(step)} steps before the draw`);
  const plot=$("allocationPlot");
  if(!rec){
    plot.innerHTML="";
    $("allocationNote").textContent=tr("初始检查点没有已抽取的训练题目。向右拖动训练检查点查看选题。",
      "No draws at the initial checkpoint. Move the training slider to see the next lesson.");
    return;
  }
  const [,chosen,,,,,counts]=rec;
  const {off,on,smooth,weights}=lessonRates(rec);
  plot.innerHTML=on.map((p,b)=>{
    const picked=b===chosen;
    const [wins,n]=counts[b];
    const bar=(x,kind,label)=>`<div class="alloc-line ${kind}"><span>${label}</span><i><em style="width:${100*x}%"></em></i><b>${pct(x,1)}</b></div>`;
    return `<div class="alloc-cell ${picked?"drawn":""}">
      <div class="metric-line"><strong>B${b+1}</strong><small>${picked?tr("实际抽中","Drawn"):tr("权重","Prior")+" ×"+weights[b]}</small></div>
      <p>${tr("近期成功","Wins")} ${wins}/${n} · ${tr("平滑后","smoothed")} ${pct(smooth[b],1)}</p>
      ${bar(p,"active-rate",tr("实际","On"))}${bar(off[b],"prior-rate",tr("关闭","Off"))}
    </div>`;
  }).join("");
  const recipe=D.choice.winner.recipe;
  const stage=weights[4]>1?tr(`此时 B5 的时段权重为 ${weights[4]} 倍。`,`The B5 clock multiplier is ${weights[4]}×. `):
    tr("此时各桶时段权重相同。","Clock weights are equal at this step. ");
  $("allocationNote").textContent=stage+tr(
    `绿色条是用实际反馈还原的概率，灰色条是同一步关闭反馈的概率。每桶取最近 ${recipe.window} 次完成的试飞，加入 ${recipe.prior_count} 次胜负各半的虚拟观测。分数越低，抽取权重越高。保留 ${pct(recipe.mix,0)} 均匀抽样，所以每桶至少有 ${pct(recipe.mix/5,0)} 机会。`,
    `Green shows the recorded teacher's probabilities. Gray removes feedback at the same clock step. Each estimate uses up to ${recipe.window} completed attempts plus ${recipe.prior_count} evenly split pseudo-observations. Lower success increases the draw weight. A ${pct(recipe.mix,0)} uniform component gives each bucket at least ${pct(recipe.mix/5,0)} probability.`);
}

const inspected=["adaptive","uniform","static","original"];
const categories=["all","unvisited","tie","strict"];
const categoriesText={
  all:["全部失败","All misses"],unvisited:["未访问该行","No visits"],
  tie:["最高分并列","Tied best"],strict:["唯一最高分","Unique best"]
};
const inspection={method:"adaptive",split:"all",kind:"all",at:0,rows:[]};
const caseIDs={
  common:r=>r.method==="adaptive"&&r.start.join()===D.failure_case.start.join()&&r.preference==="unvisited",
  s08:r=>r.method==="adaptive"&&r.split==="S08"&&r.peer_soft&&r.preference==="strict"&&r.exact>0,
  fuel:r=>r.method==="adaptive"&&r.peer_soft&&r.other_fuel.length>0&&r.step>1
};
function selectIssue(key){
  const r=D.misses.find(caseIDs[key]);
  if(!r)return;
  inspection.method=r.method;
  inspection.split=key==="s08"?"S08":"all";
  inspection.kind="all";
  renderInspection(r);
}

function renderInspection(target){
  const z=inspection;
  if(!D.misses?.length){$("failures").hidden=true;return;}
  setSelect($("lossMethod"),inspected,label,z.method);
  setSelect($("lossSplit"),["all",...ids],s=>s==="all"?tr("全组","All"):s,z.split);
  const group=D.misses.filter(r=>r.method===z.method&&(z.split==="all"||z.split===r.split));
  const totals=categories.map(k=>group.filter(r=>k==="all"||k===r.preference).length);
  if(!totals[categories.indexOf(z.kind)])z.kind="all";
  $("lossKinds").innerHTML=categories.map((k,i)=>{
    const size=totals[i],share=size/Math.max(1,group.length);
    return `<button data-kind="${k}" aria-pressed="${z.kind===k}" ${size?"":"disabled"}>
      <span>${tr(...categoriesText[k])}</span><b>${fmt(size)}</b>
      <i><em style="width:${100*share}%"></em></i></button>`;
  }).join("");
  const states=new Map();
  for(const r of group)states.set(r.start.join(),(states.get(r.start.join())||0)+1);
  const visible=group.filter(r=>z.kind==="all"||r.preference===z.kind);
  z.rows=visible.sort((a,b)=>states.get(b.start.join())-states.get(a.start.join()) ||
    a.start.join().localeCompare(b.start.join(),"en") || a.split.localeCompare(b.split,"en") || a.seed-b.seed);
  const first=z.rows.filter(r=>r.step===1).length;
  const peer=z.rows.filter(r=>r.peer_soft).length;
  const other=z.rows.filter(r=>r.other_fuel.length).length;
  $("lossCounts").textContent=z.rows.length?tr(
    `所选 ${fmt(z.rows.length)} 次失败中，${first} 次在第一步就失去机会，${peer} 次对照组成功。若换成同一分箱中训练时见过的其他油量，有 ${other} 次失误所用的推力仍可保留软着陆机会。`,
    `Of ${fmt(z.rows.length)} selected misses, ${first} became irreversible on the first step. The partner landed in ${peer} cases. In ${other} cases the same thrust could work with another fuel amount observed in this row.`):
    tr("这个拆分中没有失败。","No misses in this split.");
  z.at=target && z.rows.includes(target)?z.rows.indexOf(target):0;
  setSelect($("lossPick"),z.rows.map((_,j)=>j),j=>{
    const r=z.rows[j];
    return `${r.split}  /  ${r.seed}  /  B${r.b+1}  ${vector(r.start)}`;
  },z.at);
  $("lossPick").disabled=!z.rows.length;
  showError();
  const g=D.failure_case;
  if(g){
    const stats=g.summaries.adaptive;
    const won=Object.values(g.paths).find(p=>p.outcome==="soft"&&g.records.adaptive.some(r=>r.actions===p.actions));
    const path=won?[...won.actions].join(" "):"—";
    const when=g.feasible.join(", ");
    $("frequentCase").textContent=tr(
      `031 失手次数最多的起点是 ${vector(g.start)}，需至少 ${g.needed} 单位燃料。${stats.trials} 次只成功 ${stats.successes} 次，第一步可行推力为 ${when}。成功序列为 ${path}。失败中有 ${stats.missed_unallocated} 次起点对应的 Q 行未被访问。`,
      `The most frequent miss for 031 was ${vector(g.start)}. It requires at least ${g.needed} fuel units. The student landed in ${stats.successes} of ${stats.trials} trials. Viable initial thrust is ${when}. A successful sequence was ${path}. The initial Q row was unvisited in ${stats.missed_unallocated} failures.`);
  }
  const c=D.initial_q[z.method], n=c.unvisited+c.tie+c.strict;
  $("rowCoverage").textContent=tr(
    `作为参照，${label(z.method)}在全部拆分的 ${fmt(n)} 次试飞第一步中，有 ${fmt(c.unvisited)} 次没有 Q 行，${fmt(c.tie)} 次最高分并列，${fmt(c.strict)} 次有唯一最高分。这里也包含成功试飞。`,
    `For context, ${label(z.method)} began ${fmt(n)} flights across all partitions. These include successes. At launch ${fmt(c.unvisited)} had no Q row, ${fmt(c.tie)} had tied best actions and ${fmt(c.strict)} had a unique best action.`);
}

function showError(){
  const {rows,at}=inspection;
  const r=rows[at];
  $("lossDetails").hidden=!r;
  $("lossPick").value=String(at);
  $("lossIndex").textContent=rows.length?`${at+1} / ${rows.length}`:"0 / 0";
  $("lossPrev").disabled=at===0;
  $("lossNext").disabled=at>=rows.length-1;
  if(!r)return;
  const step=r.step;
  $("lossStart").textContent=tr(`起点 ${vector(r.start)} · 第 ${step} 步失去机会`,
    `Start ${vector(r.start)} · First error at step ${step}`);
  $("lossFlights").innerHTML=[r.method,r.peer].map((m,i)=>{
    const path=i?r.peer_actions:r.actions;
    const status=trajectory(r.start,path).at(-1).status;
    const btns=[...path].map((a,j)=>{
      const tip=tr(`${label(m)}第 ${j+1} 步，推力 ${a}`,`${label(m)}, step ${j+1}, thrust ${a}`);
      return `<button data-path="${i}" data-tick="${j+1}" aria-label="${tip}" title="${tip}"
        class="${!i&&j+1===step?"loss-point":""}">${a}</button>`;
    }).join("");
    return `<div><div class="metric-line">${methodTitle(m)}<b class="${status==="soft"?"soft":"failed"}">${tr(...info[status])}</b></div>
      <div class="action-strip">${btns}</div></div>`;
  }).join("");
  readCommand(0,step);
  const possible=r.feasible.join(", ");
  $("actionTitle").textContent=tr(`失误前的 Q 值 · ${vector(r.state)}`,
    `Q values at the error · ${vector(r.state)}`);
  $("actionValues").innerHTML=[0,1,2].map(a=>{
    const legal=a<=r.state[2];
    const note=!legal?tr("燃料不足","Too costly"):a===r.action?tr("实际选择","Chosen"):
      r.feasible.includes(a)?tr("可行","Viable"):tr("不可行","No safe path");
    const value=!legal?"—":r.q?fixed(r.q[a],5):tr("未访问","Unvisited");
    return `<div class="${a===r.action?"chosen-thrust":r.feasible.includes(a)?"safe-thrust":""}">
      <small>${tr("推力","Thrust")} ${a}</small><strong>${value}</strong><span>${note}</span></div>`;
  }).join("");
  const prefix=tr(`第 ${step} 步可行推力为 ${possible}。${label(r.method)} · ${tr(...categoriesText[r.preference])}。`,
    `Step ${step} · Viable thrust ${possible}. ${label(r.method)} · ${tr(...categoriesText[r.preference])}. `);
  const visits=tr(`该行训练访问 ${r.visits} 次，其中精确状态 ${r.exact} 次。`,
    `The row had ${r.visits} training visits, ${r.exact} with exactly this fuel. `);
  const more=r.other_fuel.length?tr(`若油量为同箱见过的 ${r.other_fuel.join("、")}，这个推力仍有机会落地。`,
    `The same thrust could still work with fuel ${r.other_fuel.join(", ")} observed in this bin.`):
    r.viable_tie?tr("零初始化与并列规则下，更小的推力优先。最高分中另有可行推力。",
      "The low-thrust tie rule applied. Another maximizing action could preserve a landing."):
      tr("可行推力在合法动作中得分更低。","The viable choices scored lower.");
  $("qReading").textContent=prefix+visits+more;
}

function readCommand(side,t){
  const r=inspection.rows[inspection.at];
  const path=trajectory(r.start,side?r.peer_actions:r.actions);
  const pair=[path[t-1],path[t]].map(f=>vector([f.h,f.v,f.f]));
  all("[data-path]",$("lossFlights")).forEach(e=>active(e,+e.dataset.path===side && +e.dataset.tick===t));
  const name=label(side?r.peer:r.method);
  $("lossReading").textContent=tr(`${name} · 第 ${t} 步 · 推力 ${path[t].a}。高度、速度、燃料从 ${pair[0]} 变为 ${pair[1]}。`,
    `${name} · Step ${t} · Thrust ${path[t].a}. Height, speed and fuel change from ${pair[0]} to ${pair[1]}.`);
}
$("lossMethod").onchange=e=>{inspection.method=e.target.value;inspection.kind="all";renderInspection();};
$("lossSplit").onchange=e=>{inspection.split=e.target.value;inspection.kind="all";renderInspection();};
$("lossKinds").onclick=e=>{
  const b=e.target.closest("[data-kind]");
  if(b){inspection.kind=b.dataset.kind;renderInspection();$("lossKinds").querySelector('[aria-pressed="true"]').focus({preventScroll:true});}
};
$("lossPick").onchange=e=>{inspection.at=Number(e.target.value);showError();};
$("lossPrev").onclick=()=>{if(inspection.at>0){inspection.at--;showError();}};
$("lossNext").onclick=()=>{if(inspection.at+1<inspection.rows.length){inspection.at++;showError();}};
$("lossFlights").onclick=e=>{
  const b=e.target.closest("[data-path]");
  if(b)readCommand(Number(b.dataset.path),Number(b.dataset.tick));
};
$("lossExamples").onclick=e=>{
  const b=e.target.closest("[data-loss-example]");
  if(b)selectIssue(b.dataset.lossExample);
};

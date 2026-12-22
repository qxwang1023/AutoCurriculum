// Descriptive decomposition from the committed score vectors. No re-scoring.
function pairOptions(block) {
  const preferred=["progress-uniform","progress-fixed","preview-rolling","deficit-uniform"];
  const rank=key=>preferred.includes(key)?preferred.indexOf(key):preferred.length;
  const choices=Object.keys(block.comparisons).sort((a,b)=>rank(a)-rank(b));
  const methods=choices.map(k=>opt(k,k.split("-").map(label).join(" − "))).join("");
  const fuel=core.map(k=>opt("fuel/"+k,label(k)+tr(" · 部分共享 − 原分箱"," · Partial − original"))).join("");
  const select=$("pair");
  select.innerHTML=ui.alt?
    `<optgroup label="${tr("同一教师换分箱","Change fuel bins")}">${fuel}</optgroup>
     <optgroup label="${tr("部分共享下换教师","Teachers with partial sharing")}">${methods}</optgroup>`:methods;
  select.value=ui.pair;
}

function currentPair() {
  const block=ui.alt?data.alternate:study;
  const fuel=ui.pair.startsWith("fuel/");
  const key=fuel?ui.pair.slice(5):ui.pair;
  const scope=fuel?"sensitivity":block.number;
  return {
    stats:(fuel?data.sensitivity:block.comparisons)[key],
    effect:data.breakdown[scope][key]
  };
}

function areaNumber(value) {
  if (Math.abs(value)<.00005) return "0.0000";
  return (value>0?"+":"")+value.toFixed(4).replace("-","−");
}

function differenceBar(name, delta, limit) {
  const width=Math.abs(delta)*50/limit;
  const start=delta>=0?50:50-width;
  const side=delta<0?"below":"above";
  return `<span>${name}</span><i class="scale" aria-hidden="true">
    <i class="${side}" style="left:${start}%;width:${width}%"></i></i>
    <b>${areaNumber(delta)}</b>`;
}

function renderBreakdown() {
  const {stats,effect}=currentPair();
  const n=effect.rows.length;
  const count=stats.auc.wins;
  const selected=effect.rows.find(row=>row.seed===ui.detailSeed);
  $("positiveCount").textContent=tr(`${count}/${n} 对为正`,`${count}/${n} positive`);
  $("breakdownLead").textContent=tr(
    "补充分析取上方选项的左项减右项。中线为零，向右为正。每幅图单独定标，数值为归一化面积差。",
    "Exploratory check using left minus right. The center line marks zero. Positive values extend right. Each panel uses its own scale.");
  $("effectScope").textContent=selected?
    tr(`种子 ${selected.seed} 的分桶差`,`Seed ${selected.seed} by bucket`):
    tr("各桶面积差均值","Mean difference by bucket");
  $("allSeeds").disabled=!selected;
  const values=selected?selected.buckets:effect.buckets;
  const bucketLimit=Math.max(.0001,...values.map(Math.abs));
  $("effectBuckets").innerHTML=values.map((v,i)=>
    `<div class="effect-row">${differenceBar("B"+(i+1),v,bucketLimit)}</div>`).join("");
  const mean=areaNumber(selected?selected.auc:stats.auc.mean);
  $("effectNote").textContent=selected?
    tr(`这对种子五桶等权后的面积差为 ${mean}。从全样本中暂时移去该对，均值为 ${areaNumber(selected.without)}。`,
       `This seed's five-bucket difference is ${mean}. The mean among the other seeds is ${areaNumber(selected.without)}.`):
    tr(`五桶等权后的面积差为 ${mean}。选择任一种子可查看那对学生在各桶的差异。`,
       `Equal weighting gives a difference of ${mean}. Pick a seed to inspect that pair of students.`);
  const limit=Math.max(.0001,...effect.rows.map(r=>Math.abs(r.auc)));
  $("effectSeeds").innerHTML=effect.rows.map(r=>
    `<button class="effect-row" data-effect-seed="${r.seed}" aria-pressed="${ui.detailSeed===r.seed}"
       aria-label="${tr("种子 ","Seed ")}${r.seed}${tr("，面积差 ",", area difference ")}${areaNumber(r.auc)}">
      ${differenceBar(r.seed,r.auc,limit)}</button>`).join("");
  const lo=areaNumber(effect.low),hi=areaNumber(effect.high),med=areaNumber(effect.median);
  $("influence").textContent=tr(
    `中位差 ${med}。每次暂时移去一对，余下 ${n-1} 对的平均差在 ${lo} 至 ${hi} 之间。正式结果保留全部种子。`,
    `Median ${med}. Leaving out one pair at a time gives means from ${lo} to ${hi} across the remaining ${n-1} pairs. The study retains all seeds.`);
}

function bindBreakdown() {
  $("effectSeeds").onclick=e=>{
    const button=e.target.closest("button[data-effect-seed]");
    if (!button) return;
    const seed=Number(button.dataset.effectSeed);
    ui.detailSeed=ui.detailSeed===seed?null:seed;
    renderBreakdown();
    $("effectSeeds").querySelector(`[data-effect-seed="${seed}"]`).focus({preventScroll:true});
  };
  $("allSeeds").onclick=()=>{
    const old=ui.detailSeed;
    ui.detailSeed=null;
    renderBreakdown();
    $("effectSeeds").querySelector(`[data-effect-seed="${old}"]`)?.focus({preventScroll:true});
  };
}

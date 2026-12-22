// Study 042 has a separate roster, confidence level and interpretation.
const M=JSON.parse($("profileEvidence").textContent);
const profileView={bucket:4,window:9,comparison:"adaptive-matched"};
const profileMethods=["adaptive","matched","uniform"];
const profileNames={adaptive:["自适应 031","Adaptive 031"],matched:["时段课表","Fixed profile"],
  uniform:["按桶均匀","Uniform"],target:["历史设定","Historical target"]};
const profileColor={adaptive:"#007f72",matched:"#4660d4",uniform:"#b86b14",target:"#6c7b93"};
const profileName=m=>tr(...profileNames[m]);
const profileKey=m=>`<span class="method-id"><i aria-hidden="true" class="dot" style="--dot:${profileColor[m]}"></i>${profileName(m)}</span>`;

function profileEffect(metric,stat){
  const main=stat.primary;
  const a=stat[main?"adjusted_low":"low"];
  const b=stat[main?"adjusted_high":"high"];
  const val=v=>metric==="auc"?sign(v,5):sign(v*100,3);
  const scale=Math.max(1e-6,Math.abs(a),Math.abs(b))*1.08;
  const pos=v=>50+50*v/scale;
  const confidence=main?"97.5%":"95%";
  const verdict=main?(stat.verdict==="unresolved"?tr("尚不能区分","Inconclusive"):stat.verdict==="gain"?
    tr("稳定提高","Stable gain"):tr("稳定下降","Stable loss")):tr("描述性比较","Descriptive");
  return `<div class="m-effect">
    <div class="metric-line"><b>${describe(metric)}</b><small>${verdict}</small></div>
    <div class="m-point"><strong>${val(stat.mean)}</strong>${unit(metric)}
      <span>${tr("正向","Positive")} ${stat.positive} / ${stat.n}</span></div>
    <div class="band-track" aria-hidden="true">
      <i style="left:${pos(a)}%;width:${pos(b)-pos(a)}%"></i><em style="left:${pos(stat.mean)}%"></em>
    </div>
    <div class="m-caption"><span>${confidence} ${tr("区间","interval")} [${val(a)}, ${val(b)}]</span>
      <span>${tr("零点居中","Centered at zero")}</span></div>
  </div>`;
}
function profileDifference(){
  const p=profileView.comparison;
  const stats=M.comparisons[p];
  $("mEffects").innerHTML=profileEffect("auc",stats.auc)+profileEffect("end",stats.end);
  const verdict=M.primary_verdict;
  const note=verdict==="gain"?tr("两项指标都支持 031 胜过时段课表。","Both endpoints support 031 over the fixed profile."):
    verdict==="loss"?tr("两项指标都支持时段课表胜过 031。","Both endpoints favor the fixed profile over 031."):
      tr("实时反馈的额外收益尚未确立。当前结果也无法证明两种方法等效。",
        "An added benefit of live feedback was not established. The results also do not establish equivalence.");
  const secondary=tr("相对均匀训练的比较只描述这批新学生，未计入上方主实验的四项检验。",
    "Comparisons with uniform describe this additional cohort and fall outside the four earlier tests.");
  $("mConclusion").textContent=p==="adaptive-matched"?note:secondary;
}

function profileChart(){
  if(!M)return;
  const b=profileView.bucket, at=profileView.window;
  const methods=[...profileMethods,"target"];
  const series=m=>m==="target"?M.config.methods.matched.probabilities.map(row=>row[b]):
                               M.table[m].heat.map(row=>row[b]);
  const box=$("mCurve");
  const width=Math.max(270,Math.round(box.getBoundingClientRect().width));
  const left=42, right=width-15, top=15,bottom=172;
  const max=Math.max(.3,Math.ceil(10*Math.max(...methods.flatMap(series))+.2)/10);
  const x=t=>left+t*(right-left)/20;
  const y=v=>bottom-v/max*(bottom-top);
  const size=(right-left)/20;
  let body=`<rect x="${x(at)}" y="${top}" width="${size}" height="${bottom-top}" fill="#eff2fe"/>`;
  for(const t of [0,5,10,15,20]){
    const v=max*t/20;
    body+=`<path d="M${left} ${y(v)}H${right}" stroke="#dce4ed"/><text x="${left-8}" y="${y(v)+4}" text-anchor="end">${pct(v,Number.isInteger(v*100)?0:1)}</text>
      <text x="${x(t)}" y="${bottom+23}" text-anchor="middle">${t?t*2+"k":0}</text>`;
  }
  for(const m of [...methods].reverse()){
    const values=series(m);
    const d=values.map((v,j)=>`${j?"L":"M"}${x(j+.5)} ${y(v)}`).join(" ");
    const dash=m==="target"?"3 4":m==="matched"?"7 4":"none";
    body+=`<path d="${d}" fill="none" stroke="${profileColor[m]}" stroke-linejoin="round" stroke-width="${m==="adaptive"?2.7:2.1}" stroke-dasharray="${dash}"/>
      <circle cx="${x(at+.5)}" cy="${y(values[at])}" r="4" fill="${profileColor[m]}" stroke="white" stroke-width="1.3"/>`;
  }
  const hint=tr(`B${b+1} 各时段选题占比`,`B${b+1} draw shares by window`);
  box.innerHTML=`<svg viewBox="0 0 ${width} 207" role="img" aria-label="${hint}">${body}</svg>`;
  box.onclick=e=>{
    const position=(e.clientX-box.getBoundingClientRect().left)*width/box.getBoundingClientRect().width;
    profileView.window=Math.min(19,Math.max(0,Math.floor((position-left)/size)));
    profileChart();
  };
  $("mWindow").value=String(at);
  $("mTime").textContent=`${fmt(at*2000)} – ${fmt((at+1)*2000)}`;
  $("mWindow").setAttribute("aria-valuetext",$("mTime").textContent);
  $("mRead").innerHTML=methods.map(m=>`<div>${profileKey(m)}<b>${pct(series(m)[at])}</b></div>`).join("");
  const costs=m=>M.interaction_shares[m].share[b];
  const metric=tr(["方法","面积","末值","起点","步数"],["Method","Area","End","Draws","Steps"]);
  table("mTable",metric.map((k,i)=>i>2?`B${b+1} ${k}`:k),profileMethods.map(m=>
    [profileKey(m),fixed(M.table[m].auc.mean,5),pct(M.table[m].end.mean),pct(M.table[m].share[b]),pct(costs(m))]));
}

function renderProfile(){
  if(!M)return;
  $("profile").hidden=false;
  setSelect($("mContrast"),["adaptive-matched","matched-uniform","adaptive-uniform"],
    k=>k.split("-").map(profileName).join(" − "),profileView.comparison);
  setSelect($("mBucket"),[0,1,2,3,4],b=>"B"+(b+1),profileView.bucket);
  $("mLegend").innerHTML=[...profileMethods,"target"].map(m=>
    `<span><i class="line-${m}" style="--m-color:${profileColor[m]}"></i>${profileName(m)}</span>`).join("");
  const g=M.balance, p=M.config.plan;
  $("mMatch").textContent=g.adequate?tr("符合预设条件","Within limits"):tr("未达预设条件","Outside limits");
  $("mMatch").classList.toggle("outside",!g.adequate);
  const check=(label,value,limit)=>`<div><small>${label}</small><strong>${value}</strong><span>${tr("上限","Limit")} ${limit}</span></div>`;
  $("mGaps").innerHTML=check(tr("窗口平均总变差","Mean total variation"),fixed(g.mean_tv,4),fixed(p.max_mean_tv))+
    check(tr("B5 起点份额差","B5 draw gap"),fixed(g.b5_gap*100,3)+tr(" 个百分点"," pp"),fixed(p.max_B5_gap*100,1)+tr(" 个百分点"," pp"));
  $("mGapNote").textContent=tr("每个时段内，对五桶的选题占比差取绝对值、相加再减半。这里报告 20 个时段的均值。整体份额接近时，单个学生的选题仍可能不同。",
    "Total variation is half the sum of the five absolute share differences in a window. We average 20 windows. Similar group shares can hide individual differences.");
  const refs=M.comparisons["adaptive-uniform"];
  $("mBenchmark").textContent=tr(
    `本批学生中，031 相对按桶均匀的面积差为 ${sign(refs.auc.mean,5)}，末值差为 ${sign(refs.end.mean*100,2)} 个百分点。课表只使用历史训练选题次数。`,
    `In this cohort 031 gained ${sign(refs.auc.mean,5)} area and ${sign(refs.end.mean*100,2)} percentage points at the endpoint over uniform. The profile uses historical training counts only.`);
  table("mCost",tr(["方法","平均教师毫秒","平均训练秒","额外训练步","达标人数","高空末值"],
    ["Method","Teacher ms","Training s","Extra steps","Reached","High starts"]),profileMethods.map(m=>{
      const x=M.table[m];
      return [profileKey(m),fixed(x.teacher_s.mean*1000,1),fixed(x.training_s.mean,3),x.extra_steps.mean,
              `${x.reached} / ${x.n}`,pct(x.shift.mean)];
    }));
  profileDifference();profileChart();
}
$("mContrast").onchange=e=>{profileView.comparison=e.target.value;profileDifference();};
$("mBucket").onchange=e=>{profileView.bucket=Number(e.target.value);profileChart();};
$("mWindow").oninput=e=>{profileView.window=Number(e.target.value);profileChart();};

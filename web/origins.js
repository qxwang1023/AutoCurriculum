// Only paired, archived 041 outcomes enter this descriptive calculation.
const origins=D.origins;
const originMap=new Map((origins?.cells??[]).map(row=>[row.state.join(","),row]));
const requestedStart=params.get("flight")??params.get("origin");
const startView={
  state:originMap.has(requestedStart)?[...originMap.get(requestedStart).state]:[15,0,6],
  metric:accept(params.get("originMetric"),["auc","end"],"auc"),
  weight:20
};
const transposeGrid=matchMedia("(max-width: 610px)");
const startSigns={
  gain:["+","提高","Higher"],tie:["=","持平","Tied"],loss:["−","回落","Lower"],
  absent:["?","未覆盖","Untested"],outside:["","不可解","Infeasible"]
};
function direction(cell){
  if(!cell)return "outside";
  if(!cell.n)return "absent";
  const [m,n]=methodsFor(),i=startView.metric==="auc"?0:1;
  const delta=cell.totals[m][i]-cell.totals[n][i];
  return delta>0?"gain":delta<0?"loss":"tie";
}
function originValue(metric,value){
  return metric==="auc"?sign(value,5):sign(value*100,3)+unit(metric);
}
function renderWeight(){
  const effects=origins.effects[ui.comparison];
  $("oWeightValue").textContent=startView.weight+"%";
  $("oWeight").value=String(startView.weight);
  const w=startView.weight/100;
  $("oWeighted").innerHTML=["auc","end"].map(k=>{
    const b=effects[k].by_bucket;
    const delta=w*b[4]+(1-w)*(b[0]+b[1]+b[2]+b[3])/4;
    return `<div><span>${describe(k)}</span><strong class="${delta<0?"o-negative":""}">${originValue(k,delta)}</strong></div>`;
  }).join("");
}

function drawOriginGrid(){
  const [x,y,f]=startView.state;
  $("oFuel").value=String(f);
  $("oFuelValue").textContent=String(f);
  const at=(column,row)=>`style="--x:${column};--y:${row}"`;
  let html="";
  for(let h=1;h<=16;h++)html+=`<span ${at(h+1,1)}>${h}</span>`;
  for(let v=1;v>=-4;v--){
    html+=`<span ${at(1,3-v)}>${sign(v,0)}</span>`;
    for(let h=1;h<=16;h++){
      const cell=originMap.get([h,v,f].join(","));
      const name=direction(cell);
      const [symbol,zh,en]=startSigns[name];
      const selected=h===x&&v===y;
      const hint=tr(`高度 ${h}，速度 ${v}，燃料 ${f}`,`Height ${h}, speed ${v}, fuel ${f}`)+" · "+tr(zh,en);
      html+=`<button type="button" data-height="${h}" data-speed="${v}" title="${hint}" aria-label="${hint}"
         aria-pressed="${selected}" tabindex="${selected?0:-1}" class="o-cell o-${name}" ${at(h+1,3-v)}>${symbol}</button>`;
    }
  }
  $("oGrid").innerHTML=html;
  renderOriginCell();
}
function originMethodRow(cell,k){
  const [area,landed]=cell.totals[k],n=cell.n;
  return [colorDot(k)+label(k),fixed(area/(n*origins.denominator),5),pct(landed/n),landed+" / "+n];
}
function renderOriginCell(){
  const state=startView.state,cell=originMap.get(state.join(","));
  showOriginPairs(cell);
  const [h,v,f]=state,info=$("oReadout");
  const heading=tr(`高度 ${h}　速度 ${sign(v,0)}　燃料 ${f}`,`Height ${h} · Speed ${sign(v,0)} · Fuel ${f}`);
  const status=cell?"B"+(cell.b+1):tr("不可解","Infeasible");
  const badge=startSigns[direction(cell)];
  const [left,right]=methodsFor(),i=startView.metric==="auc"?0:1;
  const change=cell?.n ? originValue(startView.metric,(cell.totals[left][i]-cell.totals[right][i])/
    (cell.n*(i===0?origins.denominator:1))) : tr(badge[1],badge[2]);
  $("oCurrent").innerHTML=`<span>${vector(state)}</span><span>${change}</span>`;
  info.innerHTML=`<div class="o-heading"><h4>${heading}</h4><b>${status}</b></div>`;
  all("[data-start-pick]").forEach(btn=>active(btn,btn.dataset.startPick===state.join(",")));
  if(!cell?.n){
    info.insertAdjacentHTML("beforeend","<p>"+(cell?
      tr("这个起点可解，但 16 组均未将它分到封存池。没有分数，汇总时跳过。","This start is feasible. None of the 16 partitions tested it, so its score is missing and excluded."):
      tr("这个起点在规定时限和燃料下不可解，没有进入任务池。","This start falls outside the feasible pool at the given fuel and time limit."))+"</p>");
    return;
  }
  const [m,n]=methodsFor();
  const aid=tr(`${cell.splits.length} 组封存 · 每种方法 ${cell.n} 名学生`,
    `${cell.splits.length} held-out partition${cell.splits.length===1?"":"s"} · ${cell.n} students per method`);
  info.insertAdjacentHTML("beforeend",`<p>${aid}<br>${cell.splits.join(" · ")}</p>
    <div class="scroll-table" tabindex="0"><table id="oPair"></table></div>`);
  const size=cell.n,denom=size*origins.denominator;
  const a=cell.totals[m],b=cell.totals[n];
  table("oPair",tr(["方法","面积","末值","成功次数"],["Method","Area","Final","Landed"]),
    [originMethodRow(cell,m),originMethodRow(cell,n),[tr("配对差","Difference"),sign((a[0]-b[0])/denom,5),
    sign(100*(a[1]-b[1])/size)+tr(" 点"," pp"),sign(a[1]-b[1],0)]]);
}
function selectOrigin(h,v,focus=false){
  const grid=$("oGrid");
  const next=grid.querySelector(`[data-height="${h}"][data-speed="${v}"]`);
  if(!next)return;
  const old=grid.querySelector('[tabindex="0"]');
  old.tabIndex=-1;active(old,false);
  next.tabIndex=0;active(next,true);
  startView.state=[h,v,startView.state[2]];
  if(focus)next.focus({preventScroll:true});
  renderOriginCell();
}

// All starts have scored endpoint paths. Only the eight designated ranks have
// complete paths for earlier checkpoints, so only those enable the time slider.
function startIndex(cell,split){
  return D.replay[split].held[cell.b].findIndex(s=>s.every((v,i)=>v===cell.state[i]));
}
function showOriginPairs(cell){
  $("oReplay").hidden=!cell?.n;
  if(!cell?.n)return;
  const [right,left]=methodsFor();
  const choices=[];
  for(const split of cell.splits){
    const i=startIndex(cell,split),group=D.replay[split];
    for(const seed of cfg.splits[split]){
      const success=m=>trajectory(cell.state,group.seeds[seed][m].endpoints[cell.b][i]).at(-1).status==="soft";
      const a=success(left),b=success(right);
      choices.push({value:split+"-"+seed,distinct:a!==b,
        label:`${split} · ${seed}　A ${a?"✓":"×"}　B ${b?"✓":"×"}`});
    }
  }
  const same=startView.previous===cell.state&&startView.comparison===ui.comparison;
  const requested=same||ui.fromGrid&&ui.fromGrid===cell.state?startView.student:null;
  const first=choices.find(c=>c.value===requested)??choices.find(c=>c.distinct)??choices[0];
  startView.previous=cell.state;
  startView.comparison=ui.comparison;
  startView.student=first.value;
  $("oStudent").innerHTML=choices.map(c=>option(c.value,c.label)).join("");
  $("oStudent").value=first.value;
  $("oSides").textContent=`A ${label(left)}　B ${label(right)} · `+
    tr("✓ 软着陆，× 未成功。优先展示结局不同的学生对。","✓ landed, × missed. A pair with different outcomes is selected first when available.");
}
function leaveGridFlight(){
  ui.endpoint=null;
  ui.fromGrid=null;
  ui.fromIssue=false;
}
function setGridFlight(cell,split,seed){
  if(!cell?.n||!cell.splits.includes(split)||!cfg.splits[split].includes(Number(seed)))return false;
  const i=startIndex(cell,split);
  if(i<0)return false;
  const rank=D.replay[split].starts.findIndex(([b,index])=>b===cell.b&&index===i);
  ui.split=split;
  ui.seed=String(Number(seed));
  ui.cp=cfg.steps/cfg.stride;
  [ui.right,ui.left]=methodsFor();
  ui.fromGrid=cell.state;
  ui.fromIssue=false;
  ui.endpoint=rank<0?[cell.b,i,cell.state]:null;
  if(rank>=0)ui.task=rank;
  startView.student=split+"-"+ui.seed;
  return true;
}
$("oStudent").onchange=e=>{startView.student=e.target.value;};
function openRecordedFlight(cell,s,k,step=0){
  if(!setGridFlight(cell,s,k))return;
  startView.state=[...cell.state];
  ui.fromIssue=step>0;
  drawFlight(!step);
  if(step)jump(step);
  renderEvidence();renderBucketBars();
  $("flight").scrollIntoView({block:"start",behavior:"instant"});
  $("viewport").focus({preventScroll:true});
}
$("oPlay").onclick=()=>{
  const [s,k]=$("oStudent").value.split("-");
  openRecordedFlight(originMap.get(startView.state.join(",")),s,k);
};
$("replayIssue").onclick=()=>{
  const r=inspection.rows[inspection.at];
  if(!r)return;
  ui.comparison=comparisons.find(key=>key===r.method+"-"+r.peer||key===r.peer+"-"+r.method);
  openRecordedFlight(originMap.get(r.start.join(",")),r.split,r.seed,r.step);
};
if(params.has("flight")){
  const cell=originMap.get(params.get("flight"));
  if(cell?.n){
    const split=accept(params.get("split"),cell.splits,cell.splits[0]);
    const seed=accept(params.get("seed"),cfg.splits[split].map(String),String(cfg.splits[split][0]));
    setGridFlight(cell,split,seed);
  }
}
function originLegend(){
  const effect=origins.effects[ui.comparison][startView.metric];
  const numbers=[effect.positive,effect.tied,effect.negative,origins.appearances[0]];
  $("oLegend").innerHTML=Object.entries(startSigns).map(([k,[symbol,zh,en]],i)=>
    `<span><i class="o-${k}">${symbol}</i>${tr(zh,en)}${i<4?" "+fmt(numbers[i]):""}</span>`).join("");
}
function renderOrigins(){
  if(!origins){$("origins").hidden=true;return;}
  setSelect($("oContrast"),comparisons,compareLabel,ui.comparison);
  setSelect($("oMetric"),["auc","end"],describe,startView.metric);
  const n=origins.cells.length,none=origins.appearances[0],seen=n-none;
  const appearances=origins.appearances.reduce((s,c,i)=>s+i*c,0);
  const repeat=seen-origins.appearances[1];
  $("oIntro").textContent=tr(
    `${fmt(appearances)} 个封存位置覆盖了 ${fmt(n)} 个可解起点中的 ${fmt(seen)} 个。其中 ${fmt(repeat)} 个起点重复出现。按起点汇总时，先在同一起点上平均全部配对结果。未覆盖的 ${none} 个起点留空。`,
    `The ${fmt(appearances)} held-out slots cover ${fmt(seen)} of ${fmt(n)} feasible starts. Of these, ${fmt(repeat)} appear more than once. We average all paired results at each distinct start first. The ${none} untested starts have no score.`);
  const effect=origins.effects[ui.comparison];
  const names=tr(["原拆分等权","桶内起点同权","所有起点同权"],["Original split means","Unique within bucket","All unique starts"]);
  table("oWeights",tr(["汇总方式","面积差","末值差 · 点"],["Weighting","Area change","Final change · pp"]),
    ["original","distinct","flat"].map((k,i)=>[names[i],sign(effect.auc[k],5),sign(effect.end[k]*100,3)]));
  const picks=[[15,0,6],[15,1,6],[4,1,2],[14,-4,8]];
  const missing=origins.cells.find(c=>!c.n);
  if(missing)picks.push(missing.state);
  $("oPicks").innerHTML=picks.map((s,i)=>
    `<button type="button" data-start-pick="${s.join(",")}">${i===4?tr("未覆盖","Untested"):vector(s)}</button>`).join("");
  originLegend();
  drawOriginGrid();
  renderWeight();
}

$("oContrast").onchange=e=>{ui.comparison=e.target.value;renderEvidence();renderBucketBars();};
$("oWeight").oninput=e=>{startView.weight=Number(e.target.value);renderWeight();};
$("oReset").onclick=()=>{startView.weight=20;renderWeight();};
$("oMetric").onchange=e=>{startView.metric=e.target.value;originLegend();drawOriginGrid();};
$("oFuel").oninput=e=>{startView.state[2]=Number(e.target.value);drawOriginGrid();};
$("oPicks").onclick=e=>{
  const btn=e.target.closest("[data-start-pick]");
  if(btn){startView.state=btn.dataset.startPick.split(",").map(Number);drawOriginGrid();}
};
$("oGrid").onclick=e=>{
  const btn=e.target.closest("[data-height]");
  if(btn)selectOrigin(Number(btn.dataset.height),Number(btn.dataset.speed));
};
$("oGrid").onkeydown=e=>{
  const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
  if(!delta)return;
  e.preventDefault();
  const [h,v]=startView.state,[dx,dy]=delta;
  selectOrigin(h+(transposeGrid.matches?dy:dx),v-(transposeGrid.matches?dx:dy),true);
};

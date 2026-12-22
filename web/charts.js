function shownMethods() {
  return core.includes(ui.method) ? [...core] : [...core,ui.method];
}
function curveSeries(m) {
  const t=study.table[m];
  if (ui.metric==="forget") {
    if (ui.bucket<0) return t.forgetting;
    const values=Array(clock.length).fill(0);
    for(const student of study.rows[m]){
      let peak=0;
      student.by_bucket.forEach((b,i)=>{
        peak=Math.max(peak,b[ui.bucket]);
        values[i]+=(peak-b[ui.bucket])/study.rows[m].length;
      });
    }
    return values;
  }
  return ui.bucket<0 ? t.macro : t.buckets.map(row=>row[ui.bucket]);
}
function drawLegend() {
  const choices=shownMethods();
  if (choices.every(m=>ui.hidden.has(m))) ui.hidden.delete(ui.method);
  $("legend").innerHTML=choices.map(m=>
    `<button data-legend="${m}" aria-pressed="${!ui.hidden.has(m)}"><i class="swatch" style="--method:${colors[m]}"></i>${label(m)}</button>`).join("");
}
function curveValues(at) {
  const shown=shownMethods().filter(m=>!ui.hidden.has(m));
  const m=shown.includes(ui.method) ? ui.method : shown[0];
  const value=curveSeries(m)[at];
  const unit=ui.metric==="forget" ? (100*value).toFixed(2)+tr(" 个百分点"," pp") : pct(value,2);
  $("curveInfo").textContent=tr(`${fmt(clock[at])} 步 · `,`Step ${fmt(clock[at])} · `)+label(m)+" "+unit;
}
function drawCurve(at=ui.cp) {
  const chart=$("curve"), w=Math.max(254,chart.clientWidth), h=Math.max(190,chart.clientHeight);
  const loss=ui.metric==="forget";
  $("curveTitle").textContent=loss ? tr("从峰值回落","Loss from peak") : tr("未见起点成功率","Held-out success");
  $("curveNote").textContent=loss?
    tr("横轴为训练步，纵轴为遗忘百分点。各桶的历史最高成功率减去当前值，再按桶和种子取平均。越低越好。",
       "Training steps and loss in percentage points. Each bucket’s peak minus its current score, averaged over buckets and seeds. Lower is better."):
    tr("横轴为训练步。每点为 16 个配对种子的均值。点击曲线可切换回放检查点。","Each point averages 16 paired seeds. Select a training step on the horizontal axis to switch replay checkpoints.");
  const methods=shownMethods().filter(m=>!ui.hidden.has(m));
  const series=methods.map(m=>[m,curveSeries(m)]);
  const maxValue=Math.max(...series.flatMap(row=>row[1]));
  const ceiling=loss ? Math.max(.01,Math.ceil(maxValue*100)/100) : 1;
  const left=loss?43:40, top=14, right=w-11, floor=h-32;
  const x=i=>left+(right-left)*clock[i]/config.steps;
  const y=v=>floor-(floor-top)*v/ceiling;
  let content="";
  for(let i=0;i<=4;i++){
    const n=ceiling*i/4;
    content+=`<path d="M${left} ${y(n)}H${right}" stroke="#dce6ee" fill="none" stroke-dasharray="${i===0?"0":"3 4"}"/>
      <text x="${left-8}" y="${y(n)+4}" text-anchor="end">${loss?(100*n).toFixed(2):pct(n,0)}</text>`;
  }
  for(let i=0; i<clock.length; i+=5) {
    const xx = i===0 ? left : i===clock.length-1 ? right : x(i);
    const anchor=i===0?"start":i===clock.length-1?"end":"middle";
    content+=`<text x="${xx}" y="${h-8}" text-anchor="${anchor}">${w<390&&i>0?clock[i]/1000+"k":fmt(clock[i])}</text>`;
  }
  content+=`<line x1="${x(at)}" x2="${x(at)}" y1="${top-5}" y2="${floor}" stroke="#91a6b9" stroke-dasharray="4 4"/>`;
  const sequence=series.slice().sort(([a],[b])=>Number(a===ui.method)-Number(b===ui.method));
  for (const [m,values] of sequence) {
    const d=values.map((v,i)=>(i?"L":"M")+x(i).toFixed(2)+" "+y(v).toFixed(2)).join(" ");
    const stroke=m===ui.method ? 3.1 : 2.1;
    const pattern=m==="fixed"?"8 4":m==="rolling"?"3 4":"none";
    const point=`<circle class="focus-pin" cx="${x(at)}" cy="${y(values[at])}" r="${m===ui.method?4.8:3.6}" fill="${colors[m]}" stroke="white" stroke-width="1.6"/>`;
    content+=`<path d="${d}" fill="none" stroke="${colors[m]}" stroke-width="${stroke}" stroke-dasharray="${pattern}" stroke-linejoin="round" stroke-linecap="round"/>${point}`;
  }
  chart.setAttribute("viewBox",`0 0 ${w} ${h}`);
  chart.innerHTML=content;
  chart.setAttribute("aria-label",$("curveTitle").textContent+" · "+methods.map(m=>
    label(m)+" "+(loss?(100*curveSeries(m)[at]).toFixed(2)+tr(" 个百分点"," pp"):pct(curveSeries(m)[at],2))).join(" · "));
  curveValues(at);
}

function nearestPoint(event) {
  const box=$("curve").getBoundingClientRect(), a=ui.metric==="forget"?43:40;
  const frac=(event.clientX-box.left-a)/(box.width-a-11);
  return Math.min(clock.length-1,Math.max(0,Math.round(frac*(clock.length-1))));
}

function heatColor(value) {
  const stops=[[0,[237,245,250]],[.2,[120,206,208]],[.4,[50,142,170]],[1,[22,60,115]]];
  const upper=stops.findIndex(([s],idx)=>idx>0&&value<=s+.000001);
  const [a,low]=stops[upper-1], [b,high]=stops[upper];
  return "rgb("+low.map((v,i)=>Math.round(v+(high[i]-v)*(value-a)/(b-a))).join(",")+")";
}
function cellText(bucket,i){
  const share=study.table[ui.method].heat[i][bucket];
  const steps=fmt(clock[i])+"–"+fmt(clock[i+1]);
  return `B${bucket+1} · ${steps}${tr(" 步"," steps")} · ${pct(share,1)}`;
}
function highlightCell(b,i) {
  const heat=$("heat");
  heat.querySelector(".pinned")?.classList.remove("pinned");
  heat.querySelector(`[data-b="${b}"][data-i="${i}"]`)?.classList.add("pinned");
  $("cellInfo").textContent=cellText(b,i);
}
function drawHeat(){
  const heat=study.table[ui.method].heat;
  const slack=["≥14","9–13","5–8","2–4","0–1"];
  $("heatTeacher").textContent=label(ui.method);
  $("heatTeacher").style.setProperty("--method",colors[ui.method]);
  let out="";
  slack.forEach((fuel,b)=>{
    out+=`<div class="heat-row">B${b+1}<span>${fuel}</span></div>`;
    heat.forEach((row,i)=>{
      const text=cellText(b,i);
      const selected=b===ui.heatRow&&i===Math.max(0,ui.cp-1);
      out+=`<button style="background:${heatColor(row[b])}" data-b="${b}" data-i="${i}" aria-label="${text}" title="${text}" tabindex="${selected?0:-1}"></button>`;
    });
  });
  $("heat").innerHTML=out+'<div class="heat-axis"><span>0</span><span>10,000</span><span>20,000</span><span>30,000</span><span>40,000</span></div>';
  highlightCell(ui.heatRow,Math.max(0,ui.cp-1));
}

function renderTable(){
  const block=ui.alt?data.alternate:study;
  active($("mainTable"),!ui.alt);
  active($("altTable"),ui.alt);
  $("tableLead").textContent=ui.alt?
    tr("只替换燃料分箱，保留四位主教师和相同种子。此项为独立的敏感性检验。",
       "A separate sensitivity check changes only fuel pooling for the four main teachers, using the same seeds."):
    tr("训练内成绩包含探索。其余成功率来自 355 个未见初始条件，各桶等权。末值显示均值和种子间样本标准差。",
       "Training includes exploration. Other scores use 355 held-out starts with equal bucket weights. End values show mean ± sample SD over seeds.");
  const columns=[
    ["train_success","训练内","Train"],["auc","曲线面积","Area"],["end","封存末值","End ± SD"],["b5","B5 末值","B5"],
    ["worst","最差桶","Worst"],["forget","遗忘百分点","Loss, pp"],["restricted_steps","达标步数","To goal"],
    ["shift","高空偏移","Shift"],["length","回合步数","Length"],["teacher_s","教师毫秒","Teacher ms"]
  ];
  const lowIsGood=["forget","restricted_steps"];
  const best={};
  for(const [k] of columns){
    const samples=block.methods.map(m=>block.table[m][k].mean);
    best[k]=(lowIsGood.includes(k)?Math.min:Math.max)(...samples);
  }
  let table="<thead><tr><th scope='col'>"+tr("教师","Teacher")+"</th>"+columns.map(([key,a,b])=>'<th data-col="'+key+'" scope="col">'+tr(a,b)+"</th>").join("")+"</tr></thead><tbody>";
  for(const m of block.methods){
    const row=block.table[m];
    table+=`<tr class="${ui.method===m?"highlight":""}"><td><button data-teacher="${m}" style="--method:${colors[m]}">${label(m)}</button></td>`;
    for (const [k] of columns){
      const mean=row[k].mean;
      let value;
      if(k==="end") value=pct(mean,2)+`<span> ± ${(100*row[k].sd).toFixed(2)}</span>`;
      else if(k==="auc") value=mean.toFixed(4);
      else if(k==="restricted_steps") value=fmt(Math.round(mean));
      else if(k==="forget") value=(100*mean).toFixed(2);
      else if(k==="length") value=mean.toFixed(2);
      else if(k==="teacher_s") value=(1000*mean).toFixed(1);
      else value=pct(mean,2);
      const mark=mean===best[k]&&!["train_success","teacher_s","length"].includes(k);
      table+=`<td data-col="${k}" class="${mark?"best":""}">${value}</td>`;
    }
    table+="</tr>";
  }
  $("resultsTable").innerHTML=table+"</tbody>";
  chooseColumns();
  const n=block.methods.length*config.seeds.length;
  const met=block.methods.reduce((sum,m)=>sum+block.table[m].reached,0);
  $("tableNote").textContent=tr(
    `绿色为本表各项最优均值。连续三次达到 80% 才计为达标，${met}/${n} 人达标，未达标按 40,000 步计。高空偏移使用高度 17 至 20 的 415 个起点。`,
    `Green marks the best mean per column. ${met}/${n} students met 80% three times in a row. Non-attainment counts as 40,000 steps. Shift uses 415 starts at heights 17–20.`);
  const choices=ui.alt?Object.keys(block.comparisons):Object.keys(study.comparisons);
  if (!choices.includes(ui.pair)) ui.pair="progress-uniform";
  const pair=$("pair");
  for(const option of pair.options) option.disabled=!choices.includes(option.value);
  pair.value=ui.pair;
  renderPair();
}
function chooseColumns(){
  const visible={
    primary:["auc","end"],bucket:["b5","worst"],retention:["forget","restricted_steps"],
    practice:["train_success","length"],cost:["shift","teacher_s"]
  }[$("columns").value];
  $("resultsTable").classList.toggle("compact",!!visible);
  $("resultsTable").querySelectorAll("[data-col]").forEach(el=>
    el.classList.toggle("folded",!!visible&&!visible.includes(el.dataset.col)));
}
function renderPair(){
  const vals=(ui.alt?data.alternate:study).comparisons[ui.pair];
  const line=(name,stat,isArea)=>{
    const f=isArea ? v=>(v>0?"+":"")+v.toFixed(4).replace("-","−") : v=>points(v);
    const units=isArea?"":tr(" 个百分点"," pp");
    return `<div><span>${name}</span><b>${f(stat.mean)}${units}</b><span>95% [${f(stat.low)}, ${f(stat.high)}]</span></div>`;
  };
  const crossing=s=>s.low<=0 && s.high>=0;
  const text=crossing(vals.auc)&&crossing(vals.end)?tr("两项区间均含零，目前无法区分。","Both intervals contain zero. The differences remain unresolved."):
    crossing(vals.auc)?tr("面积差区间含零，学习速度尚不能区分。","The area interval includes zero. Learning speed remains unresolved."):
    crossing(vals.end)?tr("末值差区间含零，最终表现尚不能区分。","The end interval includes zero. Final performance remains unresolved."):
    tr("两项描述性区间都未跨零。","Neither descriptive interval crosses zero.");
  $("pairedText").innerHTML=line(tr("面积差","Area difference"),vals.auc,true)+
    line(tr("末值差","End difference"),vals.end,false)+
    `<p>${tr("按 16 个配对训练种子重采样 5,000 次。","5,000 resamples of 16 paired training seeds. ")}${text}</p>`;
}

function review(){
  const s=study.shock[ui.method];
  const f=s.block_steps.mean;
  $("reviewTitle").textContent=label(ui.method)+tr("的 B1 保持情况"," · B1 retention");
  $("phases").innerHTML=[config.shock.at,f,config.steps-config.shock.at-f].map(n=>
    `<i style="flex:${n}"></i>`).join("");
  const marks=[
    [tr("干预之前","Before"),s.pre.mean,tr("第 20,000 步","At step 20,000")],
    [tr("集中练习后","After block"),s.post.mean,tr("强制 256 课","256 B5 lessons")],
    [tr("恢复授课","Resumed"),s.easy_end.mean,tr("再练 6,000 步","6,000 steps later")]
  ];
  $("timeline").innerHTML=marks.map(([title,value,desc])=>
    `<div><span>${title}</span><b>${pct(value,2)}</b><small>${desc}</small></div>`).join("");
  $("interventionNote").textContent=tr(
    `同一种子按相同顺序练习 B5，该组平均用 ${fmt(Math.round(f))} 步。恢复后每 500 步检查一次，两次不低于干预前即确认恢复。平均确认时间 ${fmt(s.restricted_recovery.mean)} 步。`,
    `Matched seeds share identical B5 starts. Mean block length was ${fmt(Math.round(f))} steps. Recovery needs two checks at or above baseline, 500 steps apart. Mean confirmation took ${fmt(s.restricted_recovery.mean)} steps.`);
  const n=study.methods.length*study.config.seeds.length;
  const falls=Object.values(study.shock).reduce((k,x)=>k+x.declined,0);
  const intersections=Object.values(data.diagnostics.block_overlap).flat().filter(r=>r.intersection>0).length;
  $("dropRatio").textContent=falls+" / "+n;
  $("reviewFinding").textContent=tr(
    intersections===0 ? "开发集上，B1 试飞用到的 Q 表行与强制练习更新的行没有重叠。500 步是最短确认间隔，这里测到的是保持能力。"
      : `${intersections} 组的开发 B1 路径与强制更新有交集。500 步是最短确认间隔。`,
    `In ${intersections} of ${n} cases, the B1 development paths shared Q entries with hard-block updates. The 500-step minimum confirms retention. It does not measure relearning speed.`);
}

function drawResearch() {
  $("focus").value=ui.method;
  $("interventionTeacher").value=ui.method;
  const u=study.table.uniform.auc.mean.toFixed(4), f=study.table.fixed.auc.mean.toFixed(4), p=study.table.progress.auc.mean.toFixed(4);
  $("resultLead").textContent=tr(
    `同样训练 40,000 步，按桶均匀的曲线面积最高，为 ${u}。学习进展为 ${p}，固定课程为 ${f}。`,
    `With 40,000 steps, uniform sampling led on area at ${u}. Progress reached ${p} and fixed reached ${f}.`);
  drawLegend();
  drawCurve();
  drawHeat();
  renderTable();
  review();
}

function wireResearch(){
  const setMetric=(loss)=>{
    ui.metric=loss?"forget":"rate";
    active($("forgetMetric"),loss);
    active($("rateMetric"),!loss);
    drawCurve();
  };
  $("rateMetric").onclick=()=>setMetric(false);
  $("forgetMetric").onclick=()=>setMetric(true);
  $("legend").onclick=e=>{
    const button=e.target.closest("[data-legend]");
    if(!button) return;
    const m=button.dataset.legend;
    if(ui.hidden.has(m)) ui.hidden.delete(m);
    else if(shownMethods().filter(k=>!ui.hidden.has(k)).length>1) ui.hidden.add(m);
    active(button,!ui.hidden.has(m));
    drawCurve();
  };
  $("bucket").onchange=e=>{ui.bucket=Number(e.target.value);drawCurve();};
  $("curve").onpointermove=e=>{if (e.pointerType!=="touch") drawCurve(nearestPoint(e));};
  $("curve").onpointerleave=()=>drawCurve();
  $("curve").onclick=e=>selectStep(nearestPoint(e));
  $("heat").onpointerover=e=>{
    const cell=e.target.closest("button");
    if (cell) highlightCell(Number(cell.dataset.b),Number(cell.dataset.i));
  };
  $("heat").onpointerleave=()=>highlightCell(ui.heatRow,Math.max(0,ui.cp-1));
  $("heat").onclick=e=>{
    const cell=e.target.closest("button");
    if (!cell) return;
    ui.heatRow=Number(cell.dataset.b);
    $("heat").querySelectorAll("button").forEach(el=>el.tabIndex=el===cell?0:-1);
    ui.bucket=ui.heatRow; $("bucket").value=ui.bucket;
    setMetric(false);
    selectStep(Number(cell.dataset.i)+1);
  };
  $("heat").onkeydown=e=>{
    const movement={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
    if(!movement || !e.target.matches("button")) return;
    e.preventDefault();
    const i=Number(e.target.dataset.i)+movement[0], b=Number(e.target.dataset.b)+movement[1];
    const cell=$("heat").querySelector(`[data-b="${b}"][data-i="${i}"]`);
    if(cell){e.target.tabIndex=-1; cell.tabIndex=0;cell.focus();highlightCell(b,i);}
  };
  $("mainTable").onclick=()=>{ui.alt=false;renderTable();};
  $("altTable").onclick=()=>{ui.alt=true;renderTable();};
  $("resultsTable").onclick=e=>{
    const btn=e.target.closest("[data-teacher]");
    if (!btn) return;
    switchTeacher(btn.dataset.teacher);
    $("resultsTable").querySelector(`[data-teacher="${ui.method}"]`)?.focus({preventScroll:true});
  };
  $("pair").onchange=e=>{ui.pair=e.target.value;renderPair();};
  $("columns").onchange=chooseColumns;
  new ResizeObserver(()=>drawCurve()).observe($("plotArea"));
}

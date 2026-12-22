function table(id,columns,rows){
  const html=`<thead><tr>${columns.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(cells=>`<tr><th scope="row">${cells[0]}</th>${cells.slice(1).map(x=>`<td>${x}</td>`).join("")}</tr>`).join("")}</tbody>`;
  $(id).innerHTML=html;
}
function compareLabel(name){
  return name.split("-").map(label).join(" − ");
}
function deltaText(k,x,withSign=true){
  const fn=withSign?sign:fixed;
  return k==="auc" ? fn(x,4) : fn(100*x,2);
}
function unit(k){return k==="auc"?"":tr(" 个百分点"," pp");}
function describe(k){return k==="auc"?tr("学习曲线面积","Learning area"):tr("封存末值","Final success");}
const verdict = code=>tr(...({
  gain:["稳定提高","Stable gain"], loss:["稳定下降","Stable loss"],
  unresolved:["稳定性未确立","Inconclusive"], descriptive:["描述性比较","Descriptive"]
}[code??"descriptive"]));

function magnitude(x){
  const pow=10**Math.floor(Math.log10(x||1));
  return Math.ceil(x/pow*2)/2*pow;
}
function splitChart(metric,r){
  const fmtVal=x=>deltaText(metric,x);
  const values=Object.values(r.splits);
  const max=Math.max(0,...values),min=Math.min(0,...values);
  const top=max===0 ? (min===0?1:0) : magnitude(max*1.03);
  const bottom=min===0 ? 0 : -magnitude(-min*1.03);
  const y=v=>100*(v-bottom)/(top-bottom);
  const pos=y(0);
  const lo=r.primary?r.adjusted_low:r.low;
  const hi=r.primary?r.adjusted_high:r.high;
  const interval=r.primary?"98.75%":"95%";
  const verdictText=verdict(r.verdict);
  const bars=ids.map(id=>{
    const v=r.splits[id];
    const short=id.slice(1);
    const hint=`${id} · ${fmtVal(v)}${unit(metric)}`;
    return `<button class="bar-btn" data-split="${id}" data-metric="${metric}" aria-pressed="${id===ui.split}" title="${hint}" aria-label="${hint}">
      <span class="stem ${v<0?"negative":v===0?"tie":""}" style="bottom:${Math.min(pos,y(v))}%;height:${Math.abs(pos-y(v))}%"></span>
      <span class="bar-text"><span>S</span>${short}</span></button>`;
  }).join("");
  const limits=[top,bottom];
  if(bottom<0 && top>0 && pos>8 && pos<92)limits.push(0);
  return `<article class="effect effect-${metric}">
    <div class="metric-line"><h3>${describe(metric)}</h3><span class="verdict ${r.verdict??"extra"}">${verdictText}</span></div>
    <div class="effect-score"><strong>${fmtVal(r.mean)}</strong><span>${unit(metric)}</span>
      <span class="positive-count">${tr("正向","Positive")} <b>${r.positive} / ${r.n}</b></span></div>
    <p class="interval">${interval} ${tr("区间","interval")} <b>[${fmtVal(lo)}, ${fmtVal(hi)}]</b></p>
    <div class="bars" style="--origin:${pos}%">
      ${limits.map(x=>`<div class="h-guide" style="bottom:${y(x)}%"><small>${x===0?"0":deltaText(metric,x,false)}</small></div>`).join("")}
      <div class="h-guide axis" style="bottom:${pos}%"></div>
      <div class="h-guide mean-guide" style="bottom:${y(r.mean)}%"></div>
      ${bars}
    </div>
    <div class="split-info"><b data-read="${metric}"></b>
      <span>${tr("持平","Tied")} ${r.ties} · ${tr("负向","Negative")} ${r.negative}</span></div>
  </article>`;
}
function showSplit(key){
  all("[data-read]").forEach(read=>{
    const metric=read.dataset.read;
    read.textContent=key+"  "+deltaText(metric,D.comparisons[ui.comparison][metric].splits[key])+unit(metric);
  });
  all(".bar-btn").forEach(btn=>btn.classList.toggle("linked",btn.dataset.split===key));
}
function renderPairs(){
  const [left,right]=methodsFor();
  const source=D.replay[ui.split].seeds;
  $("pairs").innerHTML=cfg.splits[ui.split].map(k=>{
    const a=source[k][left],b=source[k][right];
    const one=metric=>{
      const x=a[metric]-b[metric];
      return `<span class="${x>0?"plus":x<0?"minus":""}">${deltaText(metric,x)}${metric==="end"?tr(" 点"," pp"):""}</span>`;
    };
    return `<button data-seed="${k}" aria-pressed="${ui.seed===String(k)}"><b>${k}</b>${one("auc")}${one("end")}</button>`;
  }).join("");
  $("splitHeading").textContent=ui.split+tr("   逐种子差值 · 面积与末值","   Seed differences · area and end");
  const metric=ui.metric;
  $("worst").textContent=tr("最小","Lowest ")+describe(metric)+tr("差  ","  ")+D.comparisons[ui.comparison][metric].worst+" →";
  showSplit(ui.split);
}
function renderEvidence(){
  setSelect($("contrast"),comparisons,compareLabel,ui.comparison);
  const terms=tr(["自适应教师","部分共享分箱","开关反馈"],["Teacher","Fuel sharing","Feedback"]);
  $("switches").innerHTML=comparisons.slice(0,3).map((key,i)=>{
    const c=D.comparisons[key];
    const gains=deltaText("auc",c.auc.mean)+" · "+deltaText("end",c.end.mean)+tr(" 点"," pp");
    return `<button data-compare="${key}" aria-pressed="${ui.comparison===key}">
      <b>${terms[i]}</b><span>${gains}</span></button>`;
  }).join("");
  const data=D.comparisons[ui.comparison];
  const more='<a href="#origins">'+tr("核对重复起点","Repeated starts")+'</a>'+
    (M?'<a href="#profile">'+tr("对照时段课表","Fixed profile")+' →</a>':"");
  $("switches").insertAdjacentHTML("beforeend",'<div class="profile-link">'+more+"</div>");
  const primary=data.auc.primary;
  const verdicts=[data.auc.verdict,data.end.verdict];
  const both=verdicts.every(v=>v==="gain");
  const reversed=verdicts.every(v=>v==="loss");
  const [m,n]=methodsFor();
  $("primaryCharts").innerHTML=splitChart("auc",data.auc)+splitChart("end",data.end);
  $("decision").textContent=primary?(
    both ? tr(`相对${label(n)}，${label(m)}的面积和末值均达到预定的稳定提升标准。`,`${label(m)} meets both criteria for a stable improvement over ${label(n)}.`) :
    reversed ? tr("两项指标都达到稳定下降标准。","Both endpoints meet the stable loss criteria.") :
    tr("两项指标未同时通过，不能判定整体稳定提升。","Both endpoints are required. An overall stable gain was not established.")
  ):tr("这是补充比较。区间描述拆分间波动，不参与四项主检验。","This secondary contrast is exploratory and falls outside the four primary tests.");
  const extra=primary?tr("主检验要求 98.75% 区间下界大于零，并且至少 12 组为正。","Each primary gain needs a positive 98.75% lower limit and at least 12 positive splits. "):"";
  $("adjustment").textContent=extra+tr("每条柱代表 8 对学生的平均差。虚线为 16 组均值。点选任一柱查看该组种子。","Bars show split means across eight pairs. The dashed line is the mean across 16 splits. Select a bar for its seeds.");
  renderSensitivity();
  renderOrigins();
  renderPairs();
}
function renderTable(){
  const scope=$("scope").value||"all";
  setSelect($("scope"),["all",...ids],id=>id==="all"?tr("全部拆分","All splits"):id,scope);
  const combined=scope==="all";
  const columns=tr(["方法","面积","末值 %","B5 %","最差桶 %","遗忘点","高空 %","训练内 %"],
                   ["Method","Area","End %","B5 %","Worst %","Drop pp","High %","Train %"]);
  const group=D.table;
  const rows=methods.map(m=>{
    const cell=(k,sd=false)=>{
      const rate=k==="auc"?1:100,digits=k==="auc"?4:2;
      const y=combined?group[m][k].mean:D.by_split[m][scope][k];
      const hint=combined&&sd?`<small> ± ${fixed(group[m][k].sd*rate,digits)}</small>`:"";
      return fixed(y*rate,digits)+hint;
    };
    return [methodTitle(m),cell("auc",true),cell("end",true),cell("b5"),cell("worst"),cell("forget"),cell("shift"),cell("train_success")];
  });
  table("methods",columns,rows);
  $("tableNotes").textContent=(combined?tr("± 表示 16 个拆分均值间的样本标准差。","± is the sample SD of 16 split means. "):
    tr("当前表格取该拆分的 8 个种子均值。","This table averages eight seeds within the selected partition. "))+
    tr("最差桶按学生分别取最低值。遗忘为五桶从各自峰值到末值的平均回落。高空起点的高度为 17 至 20。训练内成绩含探索。","Worst uses each student's lowest bucket. Drop is the mean decline from each bucket's peak. Higher starts use heights 17–20. Training includes exploration.");
  table("resources",tr(["方法","连续达标","达标步数","完成回合","平均步长","教师毫秒","训练秒","额外步数"],
    ["Method","Reached","Steps to target","Flights","Mean length","Teacher ms","Train s","Extra steps"]),
    methods.map(m=>{
      const g=group[m];
      return [methodTitle(m),g.reached+" / "+g.n,fmt(Math.round(g.restricted_steps.mean)),fmt(Math.round(g.episodes.mean)),
        fixed(g.length.mean),fixed(g.teacher_s.mean*1000,1),fixed(g.training_s.mean),g.extra_steps.mean];
    }));
  $("costNotes").textContent=tr(
    "成本表始终汇总全部拆分。连续 3 次宏平均成功率达到 80% 才确认达标，未达标计 40,000 步。时长为每名学生的实测墙钟均值，训练秒数已包含教师时间。回合与步长只统计完整飞行。",
    "Costs always use all splits. Attainment requires three consecutive macro scores of at least 80%. Non-attainment is charged 40,000 steps. Training wall time includes the teacher. Counts and durations use completed flights.");
}

function lineValue(name,i,loss){
  const m=D.table[name];
  return loss ? m.forgetting[i] : (ui.bucket===-1 ? m.macro[i] : m.buckets[i][ui.bucket]);
}
function lines(id,loss){
  const box=$(id);
  const w=Math.max(300,Math.round(box.getBoundingClientRect().width));
  const h=238, top=18, bottom=h-36, left=loss?54:46, right=w-15;
  const range=Array.from({length:21},(_,i)=>i);
  const names=methods.filter(m=>ui.shown.has(m));
  const max=loss?Math.max(.01,magnitude(Math.max(...names.flatMap(m=>D.table[m].forgetting))*1.07)):1;
  const x=i=>left+(right-left)*i/20;
  const y=v=>bottom-(bottom-top)*v/max;
  const text=loss?tr("遗忘","Drop"):tr("成功率","Success");
  const bands=Array.from({length:5},(_,i)=>i*max/4);
  let body=bands.map(v=>`<path d="M${left} ${y(v)}H${right}" stroke="#dfe7f0"/><text x="${left-9}" y="${y(v)+4}" text-anchor="end">${pct(v,loss?2:0)}</text>`).join("");
  body+=[0,5,10,15,20].map(t=>`<text x="${x(t)}" y="${bottom+24}" text-anchor="middle">${t===0?"0":t*2+"k"}</text>`).join("");
  body+=`<path d="M${x(ui.probe)} ${top}V${bottom}" stroke="#607894" stroke-width="1.4" stroke-dasharray="3 4"/>`;
  for(const m of [...names].reverse()){
    const d=range.map(i=>(i?"L":"M")+x(i)+" "+y(lineValue(m,i,loss))).join(" ");
    const dash=m==="static"?"5 4":m==="original"?"3 3":m==="progress"?"11 4":"none";
    body+=`<path d="${d}" stroke="${colors[m]}" fill="none" stroke-linejoin="round" stroke-dasharray="${dash}" stroke-width="${m==="adaptive"?2.9:2.1}"/>`;
    body+=`<circle cx="${x(ui.probe)}" cy="${y(lineValue(m,ui.probe,loss))}" r="4" stroke="white" stroke-width="1.3" fill="${colors[m]}"/>`;
  }
  box.innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${text} · ${names.map(label).join(", ")}">${body}</svg>`;
  box.onclick=e=>{
    const p=(e.clientX-box.getBoundingClientRect().left-left)/(right-left);
    ui.probe=Math.max(0,Math.min(20,Math.round(p*20)));
    renderLines();
  };
}
function renderLines(){
  $("metricName").textContent=ui.bucket===-1 ? tr("五桶等权成功率","Equal-bucket success") :
    "B"+(ui.bucket+1)+tr(" 成功率"," success");
  lines("curve",false);
  lines("forget",true);
  $("probe").value=ui.probe;
  const tick=fmt(ui.probe*cfg.stride)+tr(" 步"," steps");
  $("probeAt").textContent=tick;
  $("probe").setAttribute("aria-valuetext",tick);
  $("probeText").innerHTML=methods.filter(m=>ui.shown.has(m)).map(m=>
    `<div>${methodTitle(m)}<b>${pct(lineValue(m,ui.probe,false))}</b><span>${tr("回落 ","drop ")}${pct(lineValue(m,ui.probe,true))}</span></div>`).join("");
}
function renderBucketBars(){
  const [a,b]=methodsFor();
  const data=D.bucket_effects[ui.comparison].auc;
  const max=Math.max(...data.map(d=>Math.abs(d.mean)),.00001);
  $("bucketBars").innerHTML=`<p class="quiet">${compareLabel(ui.comparison)} · ${tr("各桶面积差","Area difference within bucket")}</p>`+
    data.map((row,i)=>{
      const length=Math.abs(row.mean/max)*50;
      return `<button class="bucket-bar" data-bucket="${i}" aria-pressed="${ui.bucket===i}">
        <span>B${i+1}</span><i><em style="left:${row.mean>=0?50:50-length}%;width:${length}%;background:${row.mean>=0?colors[a]:colors[b]}"></em></i>
        <b>${sign(row.mean,5)}</b></button>`;
    }).join("")+
    `<p class="quiet">${tr("五项取均值就是总面积差。点选桶查看上方曲线。","The mean of these five effects is the overall area gain. Choose a bucket to view its curve.")}</p>`;
}
function heatSource(){
  return ui.exposure==="steps"?D.interaction_shares[ui.heat]:D.table[ui.heat];
}
function heatCaption(i,b){
  const g=heatSource();
  const share=g.heat[i][b];
  const from=fmt(i*cfg.stride),to=fmt((i+1)*cfg.stride);
  const units=ui.exposure==="steps"?tr("交互步数","steps"):tr("起点","starts");
  return tr(`${from} 至 ${to} 步 · B${b+1} 占${units}的 ${pct(share)}，全程占 ${pct(g.share[b])}。`,
            `Steps ${from}–${to} · B${b+1} accounted for ${pct(share)} of ${units} here and ${pct(g.share[b])} overall.`);
}
function heatRead(i,b){
  $("heatDetail").textContent=heatCaption(i,b)+tr("每格取 128 名学生各自比例的平均值。"," Cells average the shares of 128 students.");
}
function renderHeat(){
  const g=heatSource();
  all("[data-exposure]").forEach(btn=>active(btn,btn.dataset.exposure===ui.exposure));
  $("heatHeading").textContent=ui.exposure==="steps" ? tr("各桶训练步数占比","Steps by bucket") :
    tr("各桶训练起点占比","Training starts by bucket");
  const start=pct(D.table[ui.heat].share[4]), charged=pct(D.interaction_shares[ui.heat].share[4]);
  $("chargeNote").textContent=tr(`${label(ui.heat)}的 B5 起点占 ${start}，使用了 ${charged} 的训练步数。跨越检查点的回合按动作所在窗口计费，末次截断也计入。`,
    `For ${label(ui.heat)}, B5 accounted for ${start} of starts and ${charged} of training steps. Each action counts in its own window, including the last partial flight.`);
  const cols=g.heat.length;
  let out=`<div class="matrix"><b></b>`;
  for(let i=1;i<=cols;i++)out+=`<small>${i*2}k</small>`;
  out+=`<small>${tr("全程","All")}</small>`;
  for(let b=0;b<5;b++){
    out+=`<b>B${b+1}</b>`;
    for(let i=0;i<cols;i++){
      const share=g.heat[i][b];
      const intensity=Math.sqrt(share);
      const bg=[231,245,247].map((c,j)=>Math.round(c*(1-intensity)+[0,100,101][j]*intensity));
      const color=bg[1]<145?"white":"#123844";
      const caption=heatCaption(i,b);
      out+=`<button data-col="${i}" data-row="${b}" style="background:rgb(${bg.join(",")});color:${color}" title="${caption}" aria-label="${caption}">${Math.round(share*100)}</button>`;
    }
    out+=`<strong>${pct(g.share[b],1)}</strong>`;
  }
  $("heatmap").innerHTML=out+"</div>";
  heatRead(Math.max(0,ui.probe-1),ui.bucket<0?4:ui.bucket);
  const failure=D.failures[ui.heat];
  const one=failure.cases[0];
  const content=one?`<div class="failure-focus">
      <div><small>${tr("失败次数最多的起点","Most frequent miss")}</small><strong>B${one.b+1} · ${vector(one.start)}</strong></div>
      <div><small>${tr("失败 / 出现","Misses / trials")}</small><strong>${one.misses} / ${one.trials}</strong></div>
    </div>
    <p class="quiet">${tr("同一起点在各组出现次数相同。下列数字是这个起点在各方法下的失败次数。","All methods saw this start equally often in evaluation. Counts below are misses at this one start.")}</p>
    <div class="case-list">${methods.map(m=>`<span>${methodTitle(m)}<b>${one.all_methods[m]}</b></span>`).join("")}</div>`:"";
  $("misses").innerHTML=`<p class="quiet">${label(ui.heat)} · ${tr(`全部 ${fmt(failure.count)} 次失败中，B5 有 ${fmt(failure.buckets[4])} 次。`,`${fmt(failure.buckets[4])} of ${fmt(failure.count)} misses were in B5.`)}</p>`+content;
}
function renderLearning(){
  setSelect($("bucket"),[-1,0,1,2,3,4],b=>b===-1?tr("五桶等权","All buckets"):"B"+(b+1),ui.bucket);
  setSelect($("heatMethod"),methods,label,ui.heat);
  $("legend").innerHTML=methods.map(m=>`<button data-series="${m}" aria-pressed="${ui.shown.has(m)}">${methodTitle(m)}</button>`).join("")+
        `<span>${tr("点选方法显示曲线","Toggle to compare")}</span>`;
  renderLines();renderBucketBars();renderHeat();
}

function renderSensitivity(){
  const extra=D.agreement[ui.comparison];
  $("supplement").hidden=!extra;
  if(!extra)return;
  const [m,n]=methodsFor();
  let summary=[];
  if(extra.influence){
    for(const metric of ["auc","end"]){
      const x=extra.influence[metric];
      const range=deltaText(metric,x.low)+" – "+deltaText(metric,x.high)+unit(metric);
      const worst=x.worst_pair;
      summary.push(tr(
        `${describe(metric)}差。每次暂时去掉一组，另外 15 组均值的范围为 ${range}。逐种子配对有 ${x.wins} 正、${x.ties} 平、${x.losses} 负。最小单对差为 ${deltaText(metric,worst.effect)}${unit(metric)}，来自 ${worst.split} 的种子 ${worst.seed}。`,
        `${describe(metric)} difference. Omitting each partition once yields a 15-split mean in ${range}. Among individual pairs, ${x.wins} are positive, ${x.ties} tied and ${x.losses} negative. The lowest is ${deltaText(metric,worst.effect)}${unit(metric)} on ${worst.split}, seed ${worst.seed}.`
      ));
    }
  }
  summary.push(tr("这是补充检查。以下是同一起点、同一训练种子的末次成败次数，各桶规模不同。主指标使用各桶成功率差的等权均值。",
      "Supplementary check. Counts pair exactly the same held-out start and training seed. Buckets have unequal sizes. The primary score equally weights bucket rate differences."));
  $("influence").innerHTML=summary.map(x=>`<p>${x}</p>`).join("");
  table("changes",tr(["任务桶","仅"+label(m)+"成功","仅"+label(n)+"成功","都成功","都失败","成功率差 · 点"],
    ["Bucket","Only "+label(m),"Only "+label(n),"Both","Neither","Δ end · pp"]),
    extra.buckets.map((c,i)=>["B"+(i+1),fmt(c.rescued),fmt(c.lost),fmt(c.both),fmt(c.neither),sign(c.rate*100)]));
  const prior=D.prior_case;
  $("priorCase").innerHTML="";
  if(ui.comparison==="uniform-original"){
    const pairs=["original","uniform"].map(key=>{
      const v=prior.methods[key];
      const path=v.paths.length?v.paths[0]:null;
      const mode=path?tr(`，最常见推力序列 ${[...path.actions].join(" ")}`,`, most common thrust sequence ${[...path.actions].join(" ")}`):"";
      return `${label(key)}  ${v.wins} / ${v.trials}${mode}`;
    });
    const lead=tr(`回看 007 的起点 4 · +1 · 2。它在 ${prior.splits.length} 组拆分中属于封存池。`,
                  `The 007 start 4 · +1 · 2 appeared in ${prior.splits.length} held-out partitions. `);
      $("priorCase").innerHTML=`<p><strong>${lead}</strong>${pairs.join(tr("。",". "))}${tr("。",".")}
        <a class="back-grid" href="?lang=${ui.en?"en":"zh-CN"}&flight=4,1,2&split=S07&contrast=uniform-original#flight">${tr("回放这对学生","Replay this pair")}</a></p>`;
  }
}

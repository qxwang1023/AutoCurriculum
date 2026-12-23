const contrasts={
 "live-yoked":["实时与同伴","Live and peer"],"live-clock":["实时与固定","Live and fixed"],
 "challenger-baseline":["089 与 048","089 and 048"],"baseline-legacy":["048 与 013","048 and 013"]
};
const outcomes={
 gain:["两项均稳定提升","Stable gains on both measures"],
 loss:["两项均稳定下降","Stable losses on both measures"],
 unresolved:["未能确认两项均提升","Joint gain unresolved"],
 unmatched:["练习份额未匹配","Exposure check failed"]
};
const resultLabel = r=>lang(({gain:["稳定提升","Stable gain"],loss:["稳定下降","Stable loss"],unresolved:["尚不能区分","Unresolved"]})[r.verdict]);
const fieldName = k=>lang(({auc:["学习曲线面积","Learning area"],end:["末次成功率","Final success"],strict:["明确误选减少","Fewer strict errors"]})[k]);
function fieldUnit(k){return k==="auc"?"":pp();}
function effectLabel(k,value,d=0){
  return signed(value*(k==="auc"?1:100),d||(k==="auc"?5:3));
}
function activeMetric(){return S.mode.startsWith("live-")?["auc","end"]:["strict","end"];}
function comparisonKey(metric){return metric==="strict"?S.mode.split("-").reverse().join("-"):S.mode;}
function effect(metric){return D.effects[comparisonKey(metric)][metric];}
function primaryText(){
  const [a,b]=S.mode.split("-");
  const verdict=D.verdict[S.mode];
  const note=!S.mode.startsWith("live-")?tr("固定时段课表，只换学生的燃料分箱。误选率按旧分箱减新分箱计算，正值表示错误减少。","The schedule is fixed. Only fuel grouping changes. A positive reduction means fewer strict errors with the newer bins."):
    S.mode==="live-yoked"?tr("同伴组逐题照用另一名学生的课表。两组差值检验根据本人经历调整练习是否有额外收益。","The peer follows another student’s ordered schedule. This comparison tests the benefit of using the recipient’s own feedback."):
      tr("两组使用相同的分箱与选桶概率。固定课表在桶内均匀抽题，实时教师根据已经完成的练习调整起点。","Fuel groups and bucket probabilities match. The fixed profile draws uniformly inside each bucket. Live feedback can change the choice of start.");
  const joint=verdict==="unresolved"?activeMetric().map(k=>fieldName(k)+" "+resultLabel(effect(k))).join(" · "):lang(outcomes[verdict]);
  const endpoint=effect("end");
  const shortfall=endpoint.adjusted_low>0&&endpoint.positive<27?tr(" 末次差值的校正区间高于零，但只有 "+endpoint.positive+" 组领先，少于预定的 27 组。",
    " The adjusted final interval is above zero. Only "+endpoint.positive+" partitions improved, short of the required 27."):"";
  setHTML("resultNote",`<strong>${title(a)} − ${title(b)}　${joint}</strong>${note}${shortfall}`);
  const wins=D.plan.primary.slice(0,4).filter(([x,y,m])=>D.effects[x+"-"+y][m].verdict==="gain").length;
  const verdicts={
    gain:["实时反馈的四项提升均通过检验","All four feedback gains passed"],
    unresolved:["尚未证实实时反馈能稳定提升两项成绩","The full feedback advantage remains unconfirmed"],
    loss:["实时组在四项检验中均落后","Live feedback fell behind on all four tests"],
    unmatched:["实际练习份额没有通过匹配","Practice shares failed the match"]
  };
  const ok=Object.values(D.match).filter(x=>x.adequate).length;
  setHTML("summaryPanel",`<strong>${lang(verdicts[D.verdict.feedback])}</strong><span>${tr("稳定提升 "+wins+" / 4　份额匹配 "+ok+" / 2",wins+" / 4 stable gains · "+ok+" / 2 exposure checks passed")}</span>`);
}
function forest(){
  const summary=activeMetric().map(k=>{
    const r=effect(k);
    const span=Math.max(Math.abs(r.adjusted_low),Math.abs(r.adjusted_high),1e-6)*1.25;
    const pos=v=>(v/span+1)*50;
    return `<button class="effect-tile" data-m="${k}" aria-pressed="${S.metric===k}">
      <span class="metric-name">${fieldName(k)} <em class="tag ${r.verdict}">${resultLabel(r)}</em></span>
      <span class="estimate">${effectLabel(k,r.mean)}<small>${fieldUnit(k)}</small></span>
      <span class="stem" aria-hidden="true"><i style="left:${pos(r.adjusted_low)}%;width:${pos(r.adjusted_high)-pos(r.adjusted_low)}%"></i><b style="left:${pos(r.mean)}%"></b></span>
      <span class="ends"><span>${tr("下降","Decrease")}</span><span>0</span><span>${tr("改善","Increase")}</span></span>
      <span class="interval">${tr("校正区间","Adjusted interval")} [${effectLabel(k,r.adjusted_low)}, ${effectLabel(k,r.adjusted_high)}]</span>
      <span class="votes">${tr("拆分","Partitions")}　${r.positive} ${tr("正","up")} · ${r.ties} ${tr("平","tied")} · ${r.negative} ${tr("负","down")}</span></button>`;
  });
  setHTML("forest",summary.join(""));
  all("#forest button").forEach(el=>el.addEventListener("click",()=>{
    S.metric=el.dataset.m;
    const id=el.dataset.m;
    plotResults();
    byId("forest").querySelector('[data-m="'+id+'"]').focus({preventScroll:true});
  }));
}
function plotResults(){
  rail("resultKind",Object.keys(contrasts),S.mode,k=>lang(contrasts[k]),k=>{
    S.mode=k;S.metric=activeMetric()[0];plotResults();
    byId("resultKind").querySelector('[data-key="'+k+'"]').focus({preventScroll:true});
  });
  primaryText();forest();
  select("endpoint",activeMetric().map(k=>[k,fieldName(k)]),S.metric);
  const k=S.metric, r=effect(k), vs=r.splits;
  const span=Math.max(...Object.values(vs).map(Math.abs),.00001);
  setText("diffTitle",tr("每组 8 对学生的平均差","Mean difference for eight student pairs"));
  const bars=splits.map(s=>{
    const label=s+" "+effectLabel(k,vs[s])+fieldUnit(k);
    return `<button data-split="${s}" class="difference" aria-pressed="${s===S.pick}" aria-label="${label}" title="${label}"><span>
      <i class="${vs[s]>=0?"plus":"minus"}" style="height:${48*Math.abs(vs[s])/span}%"></i></span><b>${s}</b></button>`;
  });
  setHTML("diffPlot",`<div class="diffScale"><span>${effectLabel(k,span,k==="auc"?4:2)}</span><span>0</span><span>${effectLabel(k,-span,k==="auc"?4:2)}</span></div><div class="bars">${bars.join("")}</div>`);
  all(".difference").forEach(btn=>btn.addEventListener("click",()=>{
    S.pick=btn.dataset.split;showPartition();
  }));
  showPartition();
  setHTML("protocol",tr(
   "<p>两种分箱的比较固定时段课表。明确误选是指在第一次失去软着陆机会时，已训练的状态行里只有一个合法动作分数最高。分母是全部试飞，按五桶等权，图中正值代表这种错误减少。</p><p>每组先平均 8 对学生的差值，再等权平均 36 组。整组有放回重采样 32,000 次，八项检验的双侧校正区间为 99.375%。下界大于零且至少 27 组为正才判断稳定提升。分箱改善须同时通过两项，实时反馈须通过四项检验和两类份额匹配。区间跨零不能证明等效。</p>",
   "<p>The bin comparison holds the time profile fixed. A strict error is a uniquely preferred legal action on a trained row at the first unrecoverable step. Use all held-out starts with equal bucket weight. A positive bar means fewer such errors.</p><p>Average eight paired differences per partition, then weight all 36 partitions equally. Resample whole partitions 32,000 times. Bonferroni gives eight two-sided 99.375% intervals. A stable gain requires a positive lower bound and at least 27 positive partitions. Both endpoints must pass for either bin change. A feedback claim requires all four tests and both exposure checks. An interval spanning zero does not establish equivalence.</p>"));
}
function showPartition(){
  const k=S.metric, name=comparisonKey(k),[a,b]=name.split("-"),v=effect(k).splits[S.pick];
  all(".difference").forEach(el=>el.setAttribute("aria-pressed",String(el.dataset.split===S.pick)));
  const ticks=cfg.splits[S.pick].map((seed,i)=>{
    const col={auc:2,end:3,strict:4}[k];
    const measure=m=>A.students[armName(m)].find(item=>item[0]===S.pick&&item[1]===seed)[col];
    const d=measure(a)-measure(b);
    return `<button data-slot="${i}" title="${tr("回放这对学生","View this student pair")}"><span>${seed}</span><strong class="${d>0?"up":d<0?"down":""}">${effectLabel(k,d)}</strong></button>`;
  });
  setHTML("partition",`<div class="pair-title"><strong>${S.pick}　${fieldName(k)} ${effectLabel(k,v)}${fieldUnit(k)}</strong>
    <span>${tr("点种子回放配对试飞","Select a seed to compare flights")}</span></div><div class="seed-grid">${ticks.join("")}</div>`);
  all("#partition button").forEach(el=>el.addEventListener("click",async()=>{
    const [left,right]=S.mode.split("-").map(armName),slot=+el.dataset.slot;
    const split=S.pick;
    unloadExample();
    await visit({split,slot,task:0,left,right,cp:20});
    if(S.loaded!==split||S.slot!==slot)return;
    if(k==="auc"){
      const gap=arm(left).flags.map((bits,cp)=>Array.from(bits).filter((x,i)=>x!==arm(right).flags[cp][i]).length);
      if(Math.max(...gap))S.cp=gap.indexOf(Math.max(...gap));
    }
    const flags=arm(left).flags[S.cp],opposite=arm(right).flags[S.cp];
    let task=Array.from(flags).findIndex((bit,i)=>bit!==opposite[i]);
    if(task<0){
      const x=arm(left).paths[S.cp].split("."),y=arm(right).paths[S.cp].split(".");
      task=x.findIndex((path,i)=>path!==y[i]);
    }
    S.task=Math.max(0,task);resetFlight(true);jump("flight");
  }));
}
let chartAt=20, chartStart=0;
function series(m){
  const data=D.table[m];
  if(S.chart==="macro"||S.chart==="forgetting")return data[S.chart];
  return data.by_bucket.map(r=>r[Number(S.chart)]);
}
function learningPlot(){
  const div=byId("learningPlot"),w=Math.max(264,Math.round(div.clientWidth)),h=w<550?236:268;
  const left=47,top=16,bottom=h-34,right=w-15;
  const xs=i=>left+(right-left)*(i-chartStart)/(20-chartStart);
  const visible=displayOrder.filter(k=>S.show.has(k));
  const samples=visible.flatMap(k=>series(k).slice(chartStart));
  const high=S.chart==="forgetting"?Math.max(.02,Math.ceil(Math.max(...samples)*100)/100):1;
  const low=chartStart&&high===1?Math.max(0,Math.min(.99,Math.floor(Math.min(...samples)*100)/100)):0;
  const ys=p=>bottom-(bottom-top)*(p-low)/(high-low);
  let markup="";
  for(let i=0;i<=4;i++){
    const value=low+(high-low)*i/4,y=ys(value);
    markup+=`<path d="M${left},${y}H${right}" class="gridline"/><text x="${left-8}" y="${y+4}" text-anchor="end">${pct(value,high-low<.2?1:0)}</text>`;
  }
  for(const i of [0,5,10,15,20]){
    if(i<chartStart)continue;
    markup+=`<text x="${xs(i)}" y="${bottom+22}" text-anchor="${i===20?"end":i===0?"start":"middle"}">${w<500&&i?i*2+"k":number(i*cfg.stride)}</text>`;
  }
  for(const m of [...visible].reverse()){
    const path=series(m).slice(chartStart).map((v,i)=>(i?"L":"M")+xs(i+chartStart).toFixed(2)+","+ys(v).toFixed(3)).join(" ");
    markup+=`<path stroke="${shades[m]}" stroke-width="${m==="live"?3:2.2}" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="${m==="live"?"none":m==="yoked"?"8 3":m===D.clock?"3 3":"6 2 1 2"}" d="${path}" fill="none"/>`;
  }
  markup+=`<path d="M${xs(chartAt)} ${top}V${bottom}" stroke="#6785a1" stroke-dasharray="4 4"/>`;
  for(const m of visible)markup+=`<circle cx="${xs(chartAt)}" cy="${ys(series(m)[chartAt])}" r="4" fill="${shades[m]}" stroke="white" stroke-width="1"/>`;
  div.innerHTML=`<svg viewBox="0 0 ${w} ${h}" aria-hidden="true">${markup}</svg>`;
  div.setAttribute("aria-valuenow",String(chartAt));
  div.setAttribute("aria-valuemin",String(chartStart));
  div.setAttribute("aria-valuetext",number(chartAt*cfg.stride)+tr(" 步"," steps"));
  setHTML("readout",`<strong>${number(chartAt*cfg.stride)} ${tr("步","steps")}</strong>`+
    visible.map(m=>`<span>${dot(m)} <b>${pct(series(m)[chartAt])}</b></span>`).join(""));
}
function learning(){
  const opts=[["macro",tr("五桶平均","Equal buckets")],["forgetting",tr("平均遗忘","Mean forgetting")],
              ...Array.from({length:5},(_,i)=>[String(i),"B"+(i+1)+tr(" 成功率"," success")])];
  select("curve",opts,S.chart);
  setHTML("legend",displayOrder.map(m=>
    `<button data-method="${m}" aria-pressed="${S.show.has(m)}">${dot(m)}</button>`).join(""));
  all("#legend button").forEach(el=>el.addEventListener("click",()=>{
    const m=el.dataset.method;
    if(!S.show.has(m))S.show.add(m);else if(S.show.size>1)S.show.delete(m);
    el.setAttribute("aria-pressed",String(S.show.has(m)));learningPlot();
  }));
  label("learningPlot",tr("用方向键查看不同检查点","Use arrow keys to inspect checkpoints"));
  const headers=tr(["方法","面积","末次","B5","最差桶","遗忘","高空","训练内","达标数","训练秒","教师毫秒"],
    ["Method","Area","Final","B5","Worst","Drop","Higher","Training","Reached","Seconds","Teacher ms"]);
  const rows=displayOrder.map(m=>{
    const x=D.table[m];
    return [dot(m),x.auc.mean.toFixed(5),...["end","b5","worst","forget","shift","train_success"].map(k=>pct(x[k].mean)),
      x.reached+"/"+x.n,x.training_s.mean.toFixed(3),(x.teacher_s.mean*1000).toFixed(1)];
  });
  setHTML("methodTable",table(headers,rows,tr("五种方法","Five policies")));
  setText("cost",tr(
    "面积按 21 个检查点的五桶等权成功率积分再归一化。遗忘是各桶从自身峰值到末次的平均回落。高空试飞从高度 17 至 20 出发。训练内成功率含探索。达标要求连续三次检查达到 80%。耗时是每位学生的平均值，教师用时包含在训练中。横轴为训练交互步数。",
    "Area integrates 21 equally weighted bucket averages over training steps, normalized by the full budget. Drop averages the decline from each bucket’s peak. Higher starts use heights 17–20. Training includes exploration. Reaching 80% requires three consecutive checks. Times are per student and training includes teacher time. The x-axis counts training steps."));
  learningPlot();
}
function listenPlots(){
  click("zoom",()=>{
    chartStart=chartStart===0?5:0;
    chartAt=Math.max(chartAt,chartStart);
    byId("zoom").setAttribute("aria-pressed",String(chartStart!==0));learningPlot();
  });
  change("endpoint",v=>{S.metric=v;plotResults();});
  change("curve",v=>{S.chart=v;learningPlot();});
  const plot=byId("learningPlot");
  plot.setAttribute("role","slider");plot.tabIndex=0;
  plot.setAttribute("aria-valuemin","0");plot.setAttribute("aria-valuemax","20");
  const move=e=>{
    const rect=plot.getBoundingClientRect();
    const t=Math.max(chartStart,Math.min(20,chartStart+Math.round((20-chartStart)*(e.clientX-rect.left-47)/(rect.width-62))));
    if(t!==chartAt){chartAt=t;learningPlot();}
  };
  plot.addEventListener("pointermove",move);plot.addEventListener("click",move);
  plot.addEventListener("keydown",e=>{
    const next={ArrowLeft:chartAt-1,ArrowDown:chartAt-1,ArrowRight:chartAt+1,ArrowUp:chartAt+1,Home:0,End:20}[e.key];
    if(next!==undefined){e.preventDefault();chartAt=Math.max(chartStart,Math.min(20,next));learningPlot();}
  });
  let timer;
  window.addEventListener("resize",()=>{clearTimeout(timer);timer=setTimeout(learningPlot,120);});
}

function phaseLabel(label){
  return label.split("-").map(caption).join(" − ");
}
function readBar(i){
  S.stepPlot=i;
  const name=phaseLabel(S.phase),v=D.progress[S.phase].difference[i];
  for(const el of all("#bars button"))el.setAttribute("aria-pressed",String(+el.dataset.key===i));
  html("read",`<span>${number(i*2000)}${tr(" 步"," steps")}</span><span>${name}　<b class="${tone(v)}">${signed(v*100,4)}${pp()}</b></span>`);
}
function phase(){
  const keys=["live-yoked","live-clock","yoked-clock"];
  rail("timelineMode",keys.map(key=>[key,phaseLabel(key)]),S.phase,k=>{S.phase=k;phase();});
  const a=D.progress[S.phase],series=a.difference;
  const hi=Math.max(.0001,...series.map(Math.abs));
  const max=Math.ceil(hi*1100)/1000;
  const caption=tr(" 步面积差"," step area difference");
  const cards=[["0–8,000"+caption,a.early],["8,000–40,000"+caption,a.late],[tr("总面积差","Total area difference"),a.early+a.late]];
  html("contributions",cards.map(([k,x])=>`<div><span>${k}</span><b class="${tone(x)}">${signed(x,6)}</b></div>`).join(""));
  html("axis",[max,0,-max].map((n,j)=>`<b style="top:${j*50}%">${j===1?"0":signed(n*100,1)}</b>`).join(""));
  html("bars",series.map((v,i)=>{
    const label=number(i*2000)+tr(" 步"," steps")+" · "+signed(v*100,4)+pp();
    const x=i%5===0?(i?2*i+"k":"0"):"";
    return `<button data-key="${i}" aria-label="${label}" title="${label}">
      <i class="${v===0?"zero":v>0?"plus":"minus"}" style="height:${50*Math.abs(v)/max}%"></i>
      <b>${x}</b></button>`;
  }).join(""));
  all("#bars button").forEach((el,i)=>{
    el.addEventListener("click",()=>readBar(i));
    el.addEventListener("focus",()=>readBar(i));
  });
  readBar(S.stepPlot);
}
function averageTable(){
  const heading=tr(["课表","面积","末次","B5","最差桶","明确误选","遗忘百分点","更高起点","训练内","达标人数"],
    ["Schedule","Area","Final","B5","Worst bucket","Strict errors","Drop, pp","Higher starts","Training","Reached"]);
  const rows=arms.map(m=>{
    const t=D.table[m];
    return [caption(m),t.auc.mean.toFixed(6),...[t.end,t.b5,t.worst,t.strict].map(x=>pct(x.mean)),
      (t.forget.mean*100).toFixed(3),pct(t.shift.mean),pct(t.train_success.mean),number(t.reached)];
  });
  html("averages",table(heading,rows));
  const times=arms.map(m=>caption(m)+" "+(D.table[m].teacher_s.mean*1000).toFixed(1)+" ms").join(" · ");
  text("cost",tr("训练内含探索，其他指标来自无探索的封存试飞。每种课表各 1,152 名学生，达标须连续三次五桶等权成功率至少 80%。更高起点只做迁移检查。每名学生平均授课用时为 ",
   "Training includes exploration. Other results are held out. Each schedule has 1,152 students. Reaching the target requires three successive checks of at least 80% equal-bucket success. Higher starts measure transfer only. Mean teacher times per student are ")+times+tr("。","."));
}
const yesNo=value=>value?tr("通过","Passed"):tr("未通过","Failed");
const shareTitle=()=>tr(["对照","时段平均总变差","全程最大桶差","选题和步数合判","逐组通过"],
 ["Control","Mean window TV","Largest bucket gap","Both units","Local passes"]);
function local(){
  select("local",splits.map(s=>[s,s]),S.local);
  const rows=others.map(k=>{
    const r=D.local.find(x=>x.split===S.local&&x.control===k);
    return [caption(k),pct(r[S.unit+"_tv"]),pct(r[S.unit+"_gap"]),yesNo(r.matched),
       format(r.auc,"auc"),format(r.end,"end")];
  });
  html("localData",table([...shareTitle().slice(0,4),tr("实时面积差","Live area lead"),tr("末次差百分点","Final gap, pp")],rows));
}
function exposure(){
  rail("unit",[["step",tr("实付步数","Paid steps")],["draw",tr("选题次数","Lesson draws")]],S.unit,k=>{S.unit=k;exposure();});
  const rows=others.map(m=>{
    const r=D.match[m][S.unit],passing=D.local.filter(x=>x.control===m&&x.matched).length;
    return [caption(m),pct(r.mean_tv),pct(r.max_gap),yesNo(D.match[m].adequate),passing+" / 36"];
  });
  rows.push([tr("门槛","Limit"),"≤ 3%","≤ 1.5%",tr("两项都要通过","Both must pass"),tr("仅供参考","Descriptive")]);
  html("thresholds",table(shareTitle(),rows));
  local();
  const x=D.match.yoked.peer,y=D.tail;
  const overlap=pct(x.overlap),variation=pct(x.task_tv);
  const gap=signed(y.groups.all.delta[2]*100,4);
  text("peer",tr("同伴课表还要求顺序一致，共同前缀平均至少 97%，具体起点分布的平均总变差至多 3%。实测为 "+overlap+" 和 "+variation+"。"+x.padded_runs+" 名学生用完同伴课表后重复末段，"+x.unused_runs+" 名学生提前用完预算。在无人重复末段的最后一次检查 "+number(y.checkpoint)+" 步时，实时组比同伴组高出的百分点为 "+gap+"。",
    "The peer must also follow the exact donor order. Mean prefix overlap must be at least 97% and mean variation by launch at most 3%. Observed values were "+overlap+" and "+variation+". "+x.padded_runs+" students reused the tail and "+x.unused_runs+" exhausted their budgets early. The live minus peer difference at "+number(y.checkpoint)+" steps, the last checkpoint before any tail reuse, was "+gap+" pp."));
  text("matched",tr("总变差为五桶份额差绝对值之和的一半，先按每 2,000 步为一段计算，再对 20 段取平均。判定采用全部 36 组。单组检查沿用相同门槛，不排除任何一组。份额匹配不能保证访问了完全相同的状态。",
    "Total variation is half the sum of absolute bucket-share gaps. Average the twenty windows of 2,000 steps. Decisions use all 36 partitions together. Local checks apply the same thresholds and exclude no partition. Share matching cannot ensure identical state visits."));
}

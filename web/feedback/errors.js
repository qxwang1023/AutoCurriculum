const allKinds=["strict","tie","unvisited"];
const bins=m=>[0,...cfg.arms[m].fuel.cuts].map((lo,i,a)=>{
  if(i===a.length-1)return lo+"+";
  return a[i+1]===lo+1?String(lo):lo+"–"+(a[i+1]-1);
});
function diagnosis(){
  const id=byId("incident").value;
  if(!id){
    setText("diagnosis",tr("这组没有对应的失误。","There are no matching errors."));
    return;
  }
  S.incident=Number(id);
  const e=incidents[S.incident];
  const chosen=e.action;
  const header=tr(["推力","学生分数 Q","仍可安全着陆","学生选择"],["Thrust","Student Q","Still recoverable","Chosen"]);
  const actions=[0,1,2].filter(a=>a<=e.state[2]).map(a=>{
    const feasible=e.possible.includes(a);
    return [a,e.row?`<span title="${e.row[a]}">${e.row[a].toFixed(6)}</span>`:"—",
      feasible?`<span class="up">${tr("可以","Yes")}</span>`:tr("不能","No"),
      chosen===a?`<strong class="down">${tr("已选","Chosen")}</strong>`:"—"];
  });
  const explanation=lang(({
    strict:["学生对这个动作的估值高于其他合法动作。","The student valued this action above all legal alternatives."],
    tie:["有多个动作并列最高分。学生选择耗油最少的那个。","Several actions tied for the highest score. The student chose the least costly one."],
    unvisited:["学生没有到过这一行，默认选择零推力。","This row was never visited. The default was zero thrust."]
  })[e.kind]);
  const path=Array.from(e.path).map((a,i)=>`<span class="${i+1===e.first?"bad":""}">${a}</span>`).join("");
  setHTML("diagnosis",`<div><h3>${tr("第 "+e.first+" 步失去机会","Unrecoverable at step "+e.first)}</h3>
    <div class="error-path" aria-label="${tr("推力记录","Thrust sequence")}">${path}</div>
    <p>${tr("动作前的高度、速度、燃料","Height, speed and fuel before the action")}　<b>${xyz(e.state)}</b></p>
    <p>${tr("燃料分箱","Fuel bin")}　<b>${bins(e.method)[e.group]}</b>　·　${kindName(e.kind)}</p>
    <p>${explanation}</p>
    <button id="watchError">${tr("定位到这一步","Replay this step")}</button></div>
    <div><div class="scroller">${table(header,actions)}</div>
    <p class="hint">${tr("可行性按当时剩余步数离线核对。学生与教师都看不到这些标签。表格显示六位小数，分类使用原始精度。","Recoverability is checked after scoring with the actual steps remaining. Neither the student nor the teacher sees these labels. Q is shown to six decimals. Classification uses full precision.")}</p></div>`);
  click("watchError",async()=>{
    const right=({live:"yoked",yoked:"live",clock:"legacy",legacy:"clock"})[e.method]||"live";
    unloadExample();
    await visit({split:e.split,slot:e.slot,task:e.task,cp:20,left:e.method,right},false,e.first);
    jump("flight");
  });
}
function chooseError(){
  const rows=[];
  for(const [i,e] of incidents.entries()){
    if(e.method===S.method&&(S.kind==="all"||S.kind===e.kind)){
      rows.push([i,`${e.split} · ${e.seed} · B${e.b+1} · ${xyz(e.start)}`]);
    }
  }
  const next=rows.find(([i])=>i===S.incident)||rows[0]||[null];
  select("incident",rows,next[0]);diagnosis();
}
function errors(){
  const pair=D.sensitivity.errors.pairs["clock-legacy"];
  const kinds=["all",...allKinds],method=S.method;
  const old="legacy",newer="clock";
  const labels=tr(["旧分箱","新分箱"],["Old bins","New bins"]);
  const rows=[old,newer].map((m,j)=>`<div class="bin-key"><strong>${labels[j]}</strong><div>${bins(m).map(b=>"<span>"+b+"</span>").join("")}</div></div>`);
  setHTML("fuelNote",tr(
   "新分箱合并所有剩油至少 6 的状态，仍然区分高度和速度。在同一时段课表下，新分箱有 "+number(pair.gained)+" 次由失败变为成功，"+number(pair.lost)+" 次从成功变为失败。每次试飞都按相同学生种子和起点配对。",
   "The new scheme pools fuel levels of 6 or more, keeping height and speed distinct. Under the same time profile, "+number(pair.gained)+" flights improved to a soft landing and "+number(pair.lost)+" changed to a miss. Flights are paired by seed and start."));
  select("errorMethod",names.map(m=>[m,title(m)]),method);
  const counts=D.table[method].counts;
  const total=Object.values(counts).reduce((a,b)=>a+b,0);
  select("kind",kinds.map(k=>[k,(k==="all"?tr("全部","All"):kindName(k))+" · "+number(k==="all"?total:counts[k])]),S.kind);
  const methods=Array.from(new Set([method,old,newer]));
  const header=[tr("方法","Method"),...allKinds.map(kindName),tr("明确误选率","Strict rate"),tr("失败总数","All misses")];
  const cells=methods.map(m=>{
    const r=D.table[m];
    return [dot(m),...allKinds.map(k=>number(r.counts[k])),pct(r.strict.mean,3),
            number(Object.values(r.counts).reduce((a,b)=>a+b,0))];
  });
  setHTML("fuelBins",rows.join("")+`<div class="scroller">${table(header,cells)}</div>
    <p class="hint">${tr("数量是末次试飞的原始计数。误选率以所有末次试飞为分母，各桶等权。可从下方任选一条失败记录。","Counts use final flights. The strict rate uses all final flights with equal bucket weight. Select any missed flight below.")}</p>`);
  chooseError();
}
function listenInspect(){
  change("recipient",showPair);
  change("errorMethod",m=>{S.method=m;S.kind="all";errors();});
  change("kind",k=>{S.kind=k;chooseError();});
  change("incident",diagnosis);
}

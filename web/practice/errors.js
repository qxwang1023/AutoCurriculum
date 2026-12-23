const allKinds=["strict","tie","unvisited"];
function binFor(m,h,v,f){
  const rule=cfg.arms[m].fuel;
  if(rule.kind==="bands")return rule.cuts.filter(c=>f>=c).length;
  if(rule.kind!=="energy")throw Error("Unknown fuel bin");
  if(f<rule.low)return f;
  return rule.low+Number((f+rule.offset)**2>=rule.height*h+rule.speed*v*v+rule.bias);
}
const fuelAxis=Array.from({length:25},(_,f)=>f);
function groupText(m,h,v,f){
  const code=binFor(m,h,v,f),indices=fuelAxis.filter(k=>binFor(m,h,v,k)===code);
  return indices.length===1?String(indices[0]):indices[0]+"–"+indices.at(-1);
}
function diagnosis(){
  const id=byId("incident").value;
  if(!id){
    setText("diagnosis",tr("这组没有对应的失误。","There are no matching errors."));
    return;
  }
  S.incident=Number(id);
  const e=incidents[S.incident];
  const chosen=e.action;
  const history=e.support;
  const header=tr(["推力","学生分数 Q","仍可安全着陆","学生选择","训练次数","随后成功"],["Thrust","Student Q","Recoverable","Chosen","Visits","Later landed"]);
  const actions=[0,1,2].filter(a=>a<=e.state[2]).map(a=>{
    const feasible=e.possible.includes(a);
    return [a,e.row?`<span title="${e.row[a]}">${e.row[a].toFixed(6)}</span>`:"—",
      feasible?`<span class="up">${tr("可以","Yes")}</span>`:tr("不能","No"),
      chosen===a?`<strong class="down">${tr("已选","Chosen")}</strong>`:"—",history.actions[a],history.soft[a]];
  });
  const explanation=lang(({
    strict:["学生对这个动作的估值高于其他合法动作。","The student valued this action above all legal alternatives."],
    tie:["有多个动作并列最高分。学生选择耗油最少的那个。","Several actions tied for the highest score. The student chose the least costly one."],
    unvisited:["学生没有到过这一行，默认选择零推力。","This row was never visited. The default was zero thrust."]
  })[e.kind]);
  const path=Array.from(e.path).map((a,i)=>`<span class="${i+1===e.first?"bad":""}">${a}</span>`).join("");
  const higher=e.opens===null?tr("保持当时的剩余步数，同箱加油也无法挽回该动作。","With the same time remaining, more fuel in this row cannot rescue this action."):
    tr("剩余步数不变时，同箱燃料至少为 "+e.opens+" 才能选推力 "+chosen+" 并有机会着陆。训练时在该行、该油量或更高油量下试过这个动作 "+e.higher_tried+" 次，其中 "+e.higher_soft+" 次随后软着陆。",
       "At the same horizon, thrust "+chosen+" would need at least "+e.opens+" fuel in this row. The student tried it "+e.higher_tried+" times with that much or more in the row and landed on "+e.higher_soft+" of those flights.");
  setHTML("diagnosis",`<div><h3>${tr("第 "+e.first+" 步失去机会","Unrecoverable at step "+e.first)}</h3>
    <div class="error-path" aria-label="${tr("推力记录","Thrust sequence")}">${path}</div>
    <p>${tr("动作前的高度、速度、燃料","Height, speed and fuel before the action")}　<b>${xyz(e.state)}</b></p>
    <p>${tr("燃料分箱","Fuel bin")}　<b>${groupText(e.method,...e.state)}</b>　·　${kindName(e.kind)}</p>
    <p>${explanation}</p>
    <p>${higher}</p>
    <p>${tr("这行训练过 "+history.visits+" 次，其中 "+history.same+" 次燃料完全相同，"+history.lower+" 次燃料更少。","Of "+history.visits+" visits to this row, "+history.same+" had the exact fuel and "+history.lower+" had less fuel.")}</p>
    <button id="binError">${tr("代入分箱图","Inspect fuel group")}</button>
    <button id="watchError">${tr("定位到这一步","Replay this step")}</button></div>
    <div><div class="scroller">${table(header,actions)}</div>
    <p class="hint">${tr("可行性按当时剩余步数离线核对。学生与教师都看不到这些标签。表格显示六位小数，分类使用原始精度。随后成功记录当次动作之后整次训练飞行成功的次数，未飞完的回合不计成功。","Recoverability is checked after scoring with the actual steps remaining. Neither the student nor the teacher sees these labels. Q is shown to six decimals. Classification uses full precision. Later landed counts visits in completed successful training flights.")}</p></div>`);
  click("binError",()=>{setFuelLab(e.state);jump("fuelLab");});
  click("watchError",async()=>{
    const right=({live:"yoked",yoked:"live",challenger:"baseline",baseline:"challenger",legacy:"baseline"})[e.method]||"live";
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
  const pair=D.sensitivity.errors.pairs["challenger-baseline"];
  const kinds=["all",...allKinds],method=S.method;
  setText("fuelNote",tr(
    "在同一时段课表下，从 048 换成 089 后，"+number(pair.gained)+" 次原先失败的试飞转为成功，另有 "+number(pair.lost)+" 次从成功转为失败。这里逐个配对同一种子、同一起点，推断仍按拆分进行。",
    "With the same fixed profile, changing from 048 to 089 recovered "+number(pair.gained)+" flights and lost "+number(pair.lost)+". Each comparison uses the same seed and launch. Inference still uses whole partitions."));
  select("errorMethod",names.map(m=>[m,title(m)]),method);
  const counts=D.table[method].counts;
  const total=Object.values(counts).reduce((a,b)=>a+b,0);
  select("kind",kinds.map(k=>[k,(k==="all"?tr("全部","All"):kindName(k))+" · "+number(k==="all"?total:counts[k])]),S.kind);
  const methods=displayOrder;
  const header=[tr("方法","Method"),...allKinds.map(kindName),tr("明确误选率","Strict rate"),tr("失败总数","All misses")];
  const cells=methods.map(m=>{
    const r=D.table[m];
    return [dot(m),...allKinds.map(k=>number(r.counts[k])),pct(r.strict.mean,3),
            number(Object.values(r.counts).reduce((a,b)=>a+b,0))];
  });
  const worst=D.sensitivity.errors.most_misses[method][0];
  const caseLabel=tr("查看 "+title(method)+" 失误最多的起点","Inspect the most missed start for "+title(method));
  setHTML("fuelBins",`<div class="scroller">${table(header,cells)}</div>
    <div class="worst-start"><button id="mostMissed">${caseLabel}</button>
    <b>${xyz(worst.start.slice(1))}</b><span>${tr(worst.tries+" 次试飞中失误 "+worst.count+" 次",worst.count+" misses in "+worst.tries+" flights")}</span></div>
    <p class="hint">${tr("数量是末次试飞的原始计数。误选率以所有末次试飞为分母，各桶等权。可从下方任选一条失败记录。","Counts use final flights. The strict rate uses all final flights with equal bucket weight. Select any missed flight below.")}</p>`);
  click("mostMissed",()=>{
    S.kind="all";byId("kind").value="all";
    S.incident=incidents.findIndex(e=>e.method===method&&e.b===worst.start[0]&&e.start.every((v,i)=>v===worst.start[i+1]));
    chooseError();setFuelLab(incidents[S.incident].state);jump("diagnosis");
  });
  chooseError();
}
function listenInspect(){
  change("recipient",showPair);
  change("errorMethod",m=>{S.method=m;S.kind="all";errors();});
  change("kind",k=>{S.kind=k;chooseError();});
  change("incident",diagnosis);
}

let reserveTable=[];
const sliders=["binH","binV","binF"];
function setFuelLab(state){
  sliders.forEach((key,i)=>{
    const node=byId(key),n=state[i];
    node.min=Math.min(+node.min,n);node.max=Math.max(+node.max,n);node.value=n;
  });
  fuelLab();
}
function fuelLab(){
  const [h,v,f]=sliders.map((key,j)=>{
    const field=byId(key);
    const value=+field.value;
    document.querySelector('output[for="'+key+'"]').value=j===1?withSign(value):String(value);
    return value;
  });
  const groups=["legacy","baseline","challenger"];
  setHTML("binGrid",groups.map(m=>{
    const active=binFor(m,h,v,f);
    const chips=fuelAxis.map(i=>{
      const here=binFor(m,h,v,i);
      const flag=(i!==0&&here!==binFor(m,h,v,i-1)?"boundary ":"")+(here===active?"shared ":"")+(i===f?"current":"");
      const range=groupText(m,h,v,i);
      return `<i class="${flag}" title="${range}">${i}</i>`;
    });
    return `<div class="reserve-grid" style="--tone:${shades[m]}"><span>${dot(m)}</span><div aria-hidden="true">${chips.join("")}</div>
      <strong aria-label="${tr("同组燃料","Same bin")} ${groupText(m,h,v,f)}">${groupText(m,h,v,f)}</strong></div>`;
  }).join(""));
  const left=(f+2)**2,right=4*h+2*v*v+1;
  const text=f<4?tr("燃料低于 4，单独保留。","Fuel below four gets its own row."):
    tr("比较 (f + 2)² 和 4h + 2v² + 1，当前为 ","Compare (f + 2)² with 4h + 2v² + 1. Here ")+left+(left>=right?" ≥ ":" < ")+right+tr("。",".");
  setText("binExplanation",tr("深色标出当前燃料，浅色是与它共享动作分数的燃料量。089 在燃料至少为 4 时按高度和速度分组。",
    "The dark mark is the selected fuel. The tint shows reserves sharing its action values. For fuel of four or more, 089 uses height and velocity. ")+text);
  const entry=reserveTable.find(r=>r.height===h&&r.velocity===v&&r.fuel===f);
  if(!entry){
    setText("reserveMoves",tr("此状态不在 1,782 个可解起点内。这里只展示分箱范围。","This state is outside the 1,782 feasible launches. Only the fuel groups are shown."));
    return;
  }
  const moves=bits=>Array.from(bits).flatMap((b,i)=>b==="1"?[i]:[]).join(" / ")||"—";
  const descriptions=groups.map(m=>[dot(m),entry[m+"_max"],moves(entry[m+"_extra"])]);
  const heads=tr(["固定课表分箱","本组最高燃料","额外可行推力"],["Fixed schedule bins","Highest fuel in row","Extra viable thrust"]);
  setHTML("reserveMoves",`<p>${tr("以当前状态为起点，24 步内有机会软着陆的首步推力为 ","Viable first thrusts with 24 steps remaining at this launch are ")}<strong>${moves(entry.feasible)}</strong></p>
    <div class="scroller">${table(heads,descriptions)}</div>
    <p class="hint">${tr("保持高度、速度和时限相同。若把燃料增加到本组上限，表格显示哪些推力才有机会软着陆。横线表示没有新增动作。这一诊断仅在评分后进行。","Keeping height, velocity and horizon fixed, increase fuel to the top of this row. A dash means no additional action permits a soft landing. This check runs only after scoring.")}</p>`);
}
function overlap(){
  const stats=D.sensitivity.coverage;
  const head=tr(["方法","中途见过","其中失败","全程未见","其中失败","误选发生在首步","误选行未见相同燃料","误选点火且可滑行"],
    ["Method","Seen on path","Missed","Never seen","Missed","Strict on step 1","No exact fuel","Burn with coast viable"]);
  const rows=displayOrder.map(m=>{
    const x=stats[m];
    return [dot(m),...[x.seen,x.seen_missed,x.new,x.new_missed,x.first,x.no_exact,x.avoidable_burn].map(number)];
  });
  setHTML("overlap",`<p>${tr("每名学生有 355 个封存起点。若训练途中曾在完全相同的高度、速度和燃料下实际做过动作，就记为中途见过。后三列只统计唯一最高分导致的不可恢复失误，可能重叠。","Each student has 355 held-out starts. Seen on path means an action was taken at exactly that height, velocity and fuel during a training flight. The last three columns cover strict errors only and can overlap.")}</p><div class="scroller">${table(head,rows)}</div>`);
  const head2=tr(["方法","起点占用行数","可行动作有差异的起点","明确误选","加油可行","曾在足量时试过","其中曾成功"],
    ["Method","Rows used","Launches with extra actions","Strict","Viable higher","Tried higher","Landed higher"]);
  const rows2=displayOrder.map(m=>{
    const g=D.sharing[m]||D.sharing.challenger,x=stats[m];
    return [dot(m),...[g.rows,g.starts,x.strict,x.opens,x.practiced,x.landed].map(number)];
  });
  byId("overlap").insertAdjacentHTML("beforeend",`<h3>${tr("多带燃料时，这个动作会变得可行吗？","Could more fuel make this action viable?")}</h3>
    <div class="scroller">${table(head2,rows2)}</div>
    <p class="hint">${tr("前两列统计全部 1,782 个可解起点。后四列逐步缩小到实际误选中，同箱多带燃料会变得可行、曾在足量时练过该动作、练过且整次飞行曾成功的个案。训练时剩余步数可能不同，不能据此归因。","The first two counts use all 1,782 feasible starts. The last four narrow from actual strict errors to moves made viable by more fuel in the same row, tried with that much fuel, and tried on a successful flight. Training horizons can differ. These counts do not establish causation.")}</p>`);
}
function teacherLog(){
  const r=D.records.reasons;
  const count=k=>r[k]||0;
  const row=(name,key)=>[name,...["fresh","link","unseen","counts"].map(t=>number(count(key+"_"+t)))];
  const h=tr(["训练步数","普通提案","可衔接","未练编号","滑行计数"],
    ["Steps","Uniform proposal","Link","New ID","Coast count"]);
  const a=D.sensitivity.alignment;
  const u=D.records.usage;
  setHTML("teacherLog",`<h3>${tr("实时教师选中了什么？","Which lessons did the live teacher choose?")}</h3>
    <div class="scroller">${table(h,[row("0–7,999","early"),row("8,000–39,999","late")])}</div>
    <p>${tr("在 "+number(u.draws)+" 次选题中，有 "+number(u.changed)+" 次改变了原本均匀抽到的起点。前 8,000 步优先练习有记录可衔接的状态，其次是未练过的编号，再比较滑行次数。后期去掉衔接条件。每次都留有 45% 的机会沿用普通提案。","In "+number(u.draws)+" draws, feedback changed "+number(u.changed)+" uniform proposals. Before step 8,000, a recorded link takes priority, then unopened IDs, then low coast counts. Later the link rule is removed. The uniform proposal has a 45% reserved chance throughout.")}</p>
    <p>${tr("一行在软着陆前做过最后一个动作，或曾走到已有成功信号的行，就获得成功信号。可衔接指这行自己还没有信号，但曾走到现在已有信号的下一行。只处理已结束的训练飞行。","Credit starts at the row of a soft landing’s last action. An observed step to a previously credited row also earns credit. A link means a row without credit previously reached a now-credited successor. Only completed training flights count.")}</p>
    <p>${tr("同一对学生共用选桶与提案随机流。按选题顺序对齐，两名实时学生在 "+number(a.same_bucket)+" 次同桶选题中有 "+pct(1-a.same_launch/a.same_bucket)+" 选了不同起点。此数只描述两人的差异。","Partners share the bucket and proposal random streams. Of "+number(a.same_bucket)+" same-bucket positions aligned by draw number, the two live students chose different starting conditions on "+pct(1-a.same_launch/a.same_bucket)+". This describes divergence only.")}</p>`);
}
let phaseComparison="live-yoked",phasePoint=1;
function showPhases(){
  const labels={...contrasts,"yoked-clock":["同伴与固定","Peer and fixed"]};
  const links=["live-yoked","live-clock","yoked-clock"];
  rail("phaseMode",links,phaseComparison,k=>lang(labels[k]),k=>{phaseComparison=k;showPhases();});
  const data=D.sensitivity.progress[phaseComparison];
  const values=data.points,hi=Math.max(.0001,...values.map(Math.abs));
  const left=title(phaseComparison.split("-")[0]),right=title(phaseComparison.split("-")[1]);
  const pair=left+" − "+right;
  const point=()=>{
    press("phaseBars",phasePoint);
    setText("phaseRead",number(phasePoint*cfg.stride)+tr(" 步　"," steps　")+pair+"　"+effectLabel("end",values[phasePoint])+pp());
  };
  const bars=values.map((v,i)=>{
    const caption=number(i*cfg.stride)+tr(" 步"," steps")+" · "+effectLabel("end",v)+pp();
    return `<button data-key="${i}" aria-label="${caption}" title="${caption}"><span>
      <i class="${v<0?"minus":"plus"}" style="height:${47*Math.abs(v)/hi}%"></i></span>
      <b>${i%5===0?(i?i*2+"k":"0"):""}</b></button>`;
  });
  const cards=[[0,8000,data.early],[8000,40000,data.late]].map(([a,b,n])=>
    `<span>${number(a)}–${number(b)}${tr(" 步"," steps")} <b class="${n<0?"down":"up"}">${effectLabel("auc",n,6)}</b></span>`);
  setHTML("phaseBody",`<div class="contributions">${cards.join("")}<span>${tr("总面积差","Total area difference")} <b>${effectLabel("auc",data.early+data.late,6)}</b></span></div>
    <div id="phaseBars">${bars.join("")}</div>
    <div id="phaseRead" aria-live="polite"></div>
    <p class="hint">${tr("柱高是当次五桶等权成功率差，横轴是训练步数。选择任一柱读数。两段面积按梯形积分，都除以 40,000 步。分段结果只用于解释。","Bar height shows equal-bucket success differences by training step. Select a bar for its value. Both areas use trapezoids divided by 40,000 steps. The breakdown is descriptive.")}</p>`);
  all("#phaseBars button").forEach((el,i)=>{
    const read=()=>{phasePoint=i;point();};
    el.addEventListener("click",read);el.addEventListener("focus",read);
  });
  point();
}
function localShares(){
  const grouped=D.sensitivity.local,split=byId("localSplit").value;
  const selected=grouped.filter(r=>r.split===split);
  const heading=tr(["对照","次数总变差","次数最大差","步数总变差","步数最大差","单组通过","通过组数"],
    ["Control","Draw TV","Draw gap","Step TV","Step gap","Local pass","Passing partitions"]);
  const output=selected.map(x=>{
    const n=grouped.filter(v=>v.control===x.control&&v.matched).length;
    return [dot(x.control),...[x.draw_tv,x.draw_gap,x.step_tv,x.step_gap].map(g=>pct(g,3)),
      x.matched?tr("通过","Yes"):tr("未通过","No"),n+" / "+splits.length];
  });
  setHTML("localRows",table(heading,output));
  setText("localCaution",tr(
    "这一项把相同门槛单独用在每组 8 对学生上。同伴比较还需通过起点与前缀检查。预注册判定使用全部拆分的汇总值，保留每一组。",
    "These descriptive checks apply the same limits to eight student pairs at a time. Peer checks also require tape and start matching. The registered decision uses the aggregate and retains every partition."));
}
function listenContext(){
  change("localSplit",localShares);
  for(const id of sliders)listen(id,"input",fuelLab);
  click("useLaunch",()=>setFuelLab(taskInfo().slice(1)));
}
function renderContext(){
  select("localSplit",splits.map(s=>[s,s]),byId("localSplit").value||S.pick);
  localShares();
  fuelLab();teacherLog();showPhases();overlap();updateFlightTools();

}

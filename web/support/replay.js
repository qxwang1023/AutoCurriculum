const focusLaunch = o=>o[1]===-4 && o[2]===8 && (o[0]===14||o[0]===15);
const examples = {
  feedback:["实时反馈领先","Live wins"],counter:["同伴领先","Partner wins"],
  h14:["同一学生 · 高度 14","Same student · 14"],h15:["同一学生 · 高度 15","Same student · 15"],
  map:["固定课表换分箱","Swap fuel map"],early:["查看学习过程","Learning in time"]
};
const filtered = new Map();
function locate(key) {
  const stress=key==="h14" || key==="h15";
  if(stress) {
    const h=key==="h14"?14:15;
    const ix=S.panel==="SC"?S.block:0, i=S.panel==="SC"?S.member:0;
    const p=D.replay.SC.roster[splitNames("SC")[ix]];
    return {panel:"SC",block:ix,member:i,origin:p.starts.findIndex(o=>focusLaunch(o)&&o[0]===h),
            left:S.panel==="SC"?S.left:"live",right:S.panel==="SC"?S.right:"joint",frame:20};
  }
  if(filtered.has(key))return filtered.get(key);
  const left=key==="map"?"cut":"live", right=["map","early"].includes(key)?"clock":"peer";
  const candidates=[];
  let total=0, matched=0;
  for(const [b,s] of splitNames("SH").entries()){
    const part=D.replay.SH.roster[s];
    for(const [i] of part.seeds.entries()){
      if(key==="early" && i!==0) continue;
      for(const [j,origin] of part.starts.entries()){
        const a=readTrace("SH",s,i,j,left,20), other=readTrace("SH",s,i,j,right,20);
        const ok=key==="early"?a[0]==="1" && readTrace("SH",s,i,j,left,1)[0]==="0":
          key==="counter"?a[0]==="0"&&other[0]==="1":a[0]==="1"&&other[0]==="0";
        total++;
        if(!ok)continue;
        matched++;
        candidates.push({panel:"SH",block:b,member:i,origin:j,left,right,frame:key==="early"?1:20,
                         priority:(i===0?4:0)+(focusLaunch(origin)?2:0)+(a[1]!==other[1]?1:0)});
      }
    }
  }
  candidates.sort((a,b)=>b.priority-a.priority);
  const result={...(candidates[0]||{panel:"SH",block:0,member:0,origin:0,left,right,frame:20}),matched,total};
  filtered.set(key,result);
  return result;
}
function preset(k, auto=true) {
  const r=locate(k);
  for(const f of ["panel","block","member","origin","left","right","frame"])S[f]=r[f];
  S.preset=k;
  S.tick=0;
  showReplay(auto);
}
function loadURL() {
  const p=params.get("panel"),s=params.get("split"),a=params.get("a"),b=params.get("b");
  if(!["SH","SC"].includes(p)||!splitNames(p).includes(s)||![a,b].every(m=>methodList(p).includes(m)))return false;
  const part=D.replay[p].roster[s];
  const i=part.seeds.indexOf(Number(params.get("seed"))), j=Number(params.get("origin"));
  const f=Number(params.get("frame")), moment=Number(params.get("tick"));
  if(i<0||![j,f,moment].every(Number.isInteger)||!part.starts[j]||f<0||f>20||moment<0||moment>24)return false;
  Object.assign(S,{panel:p,block:splitNames(p).indexOf(s), member:i, origin:j,left:a,right:b,
                   frame:i===0?f:20,tick:moment,preset:null});
  return true;
}
function updateSelector(key,value) {
  const was=S.panel;
  const chosen=launch().join("/");
  if(key==="panel"){
    S.panel=value;
    S.block=0; S.member=0;
    if(was!==value){
      S.left="live"; S.right=value==="SC"?"joint":"peer";
    }
    S.origin=roster().starts.findIndex(x=>chosen===x.join("/"));
    if(S.origin<0) S.origin=value==="SC"?roster().starts.findIndex(focusLaunch):0;
  }else if(key==="block"){
    S.block=+value;
    const same=roster().starts.findIndex(o=>o.join("/")===chosen);
    S.origin=same<0?0:same;
  }else if(["member","origin","frame"].includes(key)) S[key]=+value;
  else S[key]=value;
  S.preset=null;
  if(S.member!==0) S.frame=20;
  S.tick=0;
  showReplay(false);
}
function changeCheckpoint(v) {
  if(S.member!==0) return;
  S.preset=null;
  S.tick=0; S.frame=+v;
  pressed($("presets"),null);
  set("paid",number(S.frame*2000));
  sceneStart(false);
  opening();
}
function bothHeights(m) {
  const current=launch()[0], rows=[14,15].map(h=>{
    const j=roster().starts.findIndex(s=>s[0]===h&&focusLaunch(s));
    const trace=readTrace("SC",block(),S.member,j,m,20);
    const mask=Number(trace[1]), landed=trace[0]==="1";
    const firm=landed&&[1,2,4].includes(mask);
    const result=landed?txt("着陆","Landed"):txt("失败","Failed");
    const label=txt("高度 ","Height ")+h;
    const counts=D.panels.SC.cases[m].targets[String(h)];
    const evidence=txt("同组","Cohort")+" "+counts.firm+" / "+counts.n;
    return {firm,html:`<div class="heightLine ${current===h?"current":""}" data-height="${h}" data-trace="${trace}">
      <b>${label}</b><span>${actionName(action(mask))} · ${certainty(mask)} · ${result}</span>
      <span class="cohort">${evidence}</span></div>`};
  });
  const cohort=D.panels.SC.table[m], total=Math.round(cohort.both.mean*cohort.n);
  const met=rows.every(r=>r.firm);
  const decision=met?txt("这名学生两题都通过","Both passed"):txt("这名学生未同时通过","Did not pass both");
  return `<div class="twoHeight">${rows.map(r=>r.html).join("")}
   <p class="bothScore"><strong>${decision}</strong> · ${txt("全组同时通过","Both in cohort")} ${total} / ${cohort.n}</p></div>`;
}
function heightSwitch(detail){
  const area=$("pairedLaunch");
  area.hidden=!detail;
  if(!detail){area.replaceChildren();return;}
  const other=29-launch()[0];
  const explanation=txt(
    "每题通过都要求成功着陆，且起飞时有唯一首选。表中同组人数按这条规则统计。速度 −4、燃料 8 相同，从高度 14 必须先用推力 1，从高度 15 必须先滑行。",
    "Passing a start requires a landing with a unique first choice. Cohort counts use that rule. With velocity −4 and fuel 8, a landing requires thrust 1 from height 14 and a coast from 15.");
  html("pairedLaunch",`<p>${explanation}</p><button type="button" id="swapHeight">${txt("同一学生改看高度 ","Same student at height ")+other} ↑</button>`);
  $("swapHeight").onclick=()=>{
    preset("h"+other,false);
    $("moment").focus({preventScroll:true});
    $("scene").scrollIntoView({block:"center"});
  };
}
function firstPanel(rec, side, m) {
  const [h,v,f]=launch(), a=rec.moves[0], mask=rec.masks[0];
  let tag;
  if(mask===0){
    tag=txt("这行从未分配，默认滑行。","No row was allocated. The fallback action is to coast.");
  }else if(mask&(mask-1)){
    const actions=[0,1,2].filter(j=>mask&(1<<j)).join(" / ");
    tag=txt("动作 "+actions+" 的估计值并列，按规则选最小推力。",
            "Moves "+actions+" share the maximum. The smaller thrust wins the tie.");
  }else{
    tag=txt("首步只有一个最高估计值，实际动作是"+actionName(a)+"。","The only maximizer at launch is "+actionName(a).toLowerCase()+".");
  }
  const trace=rec.masks.map((value,j)=>`${j+1} · ${actionName(rec.moves[j])} · ${certainty(value)}`);
  let body=`<div class="line"><i class="pairMark ${side?"r":""}">${side?"B":"A"}</i><strong>${method(m)}</strong>
    <span class="quiet">${rec.hit?txt("软着陆","Soft landing"):txt("未着陆成功","Failed")}</span></div>
    <h3>${actionName(a)} · ${certainty(mask)}</h3><p>${tag}</p>`;
  if(S.panel==="SC"&&S.frame===20&&focusLaunch(launch())){
    body+=bothHeights(m);
    const [q,source]=roster().support[m][S.member][h-14];
    const count=(fn)=>source.reduce((n,row)=>n+(fn(row)?row[2]:0),0);
    const all=count(()=>true), exact=count(r=>r[0]===f), selected=count(r=>r[1]===a);
    body+=`<div class="actionValues">${[0,1,2].map(j=>`<div class="value ${j===a?"chosen":""}">
        <span>${actionName(j)} · Q</span><b>${qfmt(q&&q[j])}</b>
        <span>${number(count(r=>r[1]===j))} ${txt("次练习","attempts")}</span></div>`).join("")}</div>`;
    body+=`<p>${txt(`该行练习 ${all} 次，其中燃料恰为 ${f} 的有 ${exact} 次。首选动作在该行试过 ${selected} 次。`,
          `${all} visits to this row, ${exact} at fuel ${f}. The selected move was tried ${selected} times here.`)}</p>`;
    body+=updateProof(m,h,q,mask);
    if(all) {
      const fuels=[...new Set(source.map(r=>r[0]))].sort((q,r)=>q-r);
      const data=fuels.map(q=>[q,...[0,1,2].map(j=>count(r=>r[0]===q&&r[1]===j))]);
      const title=txt("按实际燃料查看练习次数","Attempts by actual reserve");
      body+=`<details><summary>${title}</summary>${tableWrap([txt("燃料","Fuel"),...[0,1,2].map(actionName)],data,title)}</details>`;
    }
  }
  const steps=[txt("步","Step"),txt("高度","H"),txt("速度","V"),txt("燃料","Fuel"),txt("推力","Thrust"),txt("动作偏好","Preference")];
  const rows=rec.moves.map((a,j)=>[j+1,...rec.states[j],a,certainty(rec.masks[j])]);
  rows.push([txt("终点","End"),...rec.states.at(-1),"—","—"]);
  const detail=txt("逐步记录","Step log")+" · "+trace.length;
  body+=`<details><summary>${detail}</summary>${tableWrap(steps,rows,detail)}</details>`;
  return `<div class="first">${body}</div>`;
}
function courseExplanation(name){
  if(name==="live"||name==="joint") {
    return txt("按本人已完成的训练记录复习，前段连接已有的成功经验，后段优先处理成功路径更短的其他动作。",
               "Reviews this student's completed flights. Early lessons connect to successes. Later reviews favor shorter successful alternatives.");
  }
  if(name==="peer"||name==="shadow") {
    return txt("按配对学生实际得到的题目顺序练习，授课时不读取本人的训练表现。",
               "Follows a partner's actual course without adapting it to this student's performance.");
  }
  if(name==="prior")return txt("旧教师优先复习当前首选会消耗燃料、滑行练习较少的行。",
               "The previous teacher favors rows that prefer thrust and have had less practice coasting.");
  return txt("按固定的分时比例选桶，桶内均匀抽题。",
             "A fixed time profile chooses the bucket, with uniform draws within it.");
}
function headlineLesson(m){
  if(m==="live"||m==="joint"){
    return S.frame<=4?txt("复习能接上已有成功路线的题","reviews links to previous successes"):
        txt("根据本人记录，优先复习有更短成功路线的题","reviews shorter successful routes from its own history");
  }
  if(m==="peer"||m==="shadow")return txt("沿用同伴实际练过的课表","follows its partner’s recorded course");
  if(m==="prior")return txt("优先复习可能过早点火的题","reviews possible early burns");
  return txt("按固定课表在桶内均匀抽题","uses a fixed schedule and uniform draws within each bucket");
}
function teachingNote(){
  const a=headlineLesson(S.left),b=headlineLesson(S.right);
  const pair=S.frame===0?txt("当前是尚未练习的初始策略。","This is the starting policy before any lessons."):a===b?txt("两人都"+a+"。","Each student "+a+"."):
    txt("A "+a+"，B "+b+"。","A "+a+". B "+b+".");
  set("flightIntro",txt("每人预算 40,000 步。","40,000 steps per student. ")+pair);
  const note=[...new Set([S.left,S.right].map(courseExplanation))];
  const lead=txt("教师在训练时如何选题？ ","Training rules · ");
  const text=note.length===1?note[0]:[S.left,S.right].map((m,i)=>(i?"B · ":"A · ")+courseExplanation(m)).join(" ");
  html("teachHint",lead+text+' <a href="#lessons">'+txt("查看真实选题","Inspect real lessons")+'</a>');
}
function opening(){
  teachingNote();
  html("launchDetails",firstPanel(flights[0],0,S.left)+firstPanel(flights[1],1,S.right));
  set("caseCode",block()+" · "+seed()+" · "+number(2000*S.frame));
  const detail=S.panel==="SC"&&S.frame===20&&focusLaunch(launch());
  heightSwitch(detail);
  set("supportNote",detail?
    txt("Q 是训练后对动作回报的估计，显示至五位小数。并列按原始精度判断。计数覆盖共享此行的所有燃料档，包括预算结束时未飞完的动作。",
        "Q estimates action return after training. Ties use the full stored precision. Counts include the final partial flight and all reserves in this row."):
    txt("能唯一选中某个动作，并不能证明在这个燃料量下试过它。选择双起点测试中的高度 14 或 15，并查看末次策略，即可核对估计值和实际练习次数。",
        "One maximizer does not prove practice at this fuel level. Choose 14 or 15 in the two-launch study at 40,000 steps for values and visit counts."));
  const note=[];
  if(S.preset&&!(S.preset==="h14"||S.preset==="h15")){
    const r=locate(S.preset);
    const label=S.preset==="early"?txt("首名学生在 2,000 步失败、40,000 步成功","First members failing at 2,000 steps and landing at 40,000"):
      S.preset==="counter"?txt("同伴着陆、实时失败","Partner lands, live fails"):
      S.preset==="map"?txt("新分箱着陆、原分箱失败","New map lands, original fails"):txt("实时着陆、同伴失败","Live lands, partner fails");
    note.push(`<strong>${label}</strong> · ${number(r.matched)} / ${number(r.total)} ${txt("次 B5 对照。","B5 comparisons.")} `);
    note.push(r.matched?txt("示例优先选有全程记录的学生和重点起点，不能代表全部结果。","Examples prioritize complete timelines and the named launches. They do not represent the panel average."):
                         txt("未找到此类案例，显示第一条普通记录。","No match. The first enrolled record is shown."));
  }else if(S.panel==="SC"){
    note.push(txt("同一名学生的训练起点中同时去掉了高度 14 和 15、速度 −4、燃料 8 这两题。可切换上方两个高度，核对首步是否改变。",
                  "Both launches at heights 14 and 15 with speed −4 and fuel 8 were withheld from this student. Switch heights to compare the first move."));
  }else{
    note.push(txt("选择一条从未作为训练起点的记录。相同状态可能出现在别的训练飞行途中。","This launch was absent from the training list. A training flight can still pass through the same state."));
  }
  if(S.left===S.right) note.push(txt(" 两侧为同一条记录。"," Both sides show the same record."));
  const shorter=Math.min(...flights.map(f=>f.moves.length));
  const step=range(shorter).find(i=>flights[0].moves[i]!==flights[1].moves[i]);
  if(step!==undefined){
    const state=point(flights[0].states[step]);
    const choices=flights.map(f=>actionName(f.moves[step])+" · "+certainty(f.masks[step]));
    const label=txt(`在第 ${step+1} 步分歧`,`First different move at step ${step+1}`);
    note.push(`<div class="barsDetail"><strong>${state}</strong> A · ${choices[0]}　 B · ${choices[1]}<button type="button" id="diverge">${label}</button></div>`);
  }else{
    note.push(txt(" 两次飞行的推力顺序完全相同。"," Both flights used exactly the same thrusts."));
  }
  html("selectedNote",note.join(""));
  if(step!==undefined)$("diverge").onclick=()=>{
    jump(step);
    $("moment").focus({preventScroll:true});
    $("scene").scrollIntoView({block:"center"});
  };
}
function showReplay(auto=false) {
  const data=roster();
  const names=splitNames(S.panel);
  const available=S.member===0;
  if(!available) S.frame=20;
  options("panel",["SH","SC"].map(p=>[p,audience(p)]),S.panel);
  options("split",names.map((name,j)=>[j,name]),S.block);
  options("member",data.seeds.map((s,i)=>[i,s+(i===0?" *":"")]),S.member);
  options("origin",data.starts.map((o,i)=>[i,ordinal(i+1)+" · "+point(o)+(focusLaunch(o)?"  ★":"")]),S.origin);
  const pairs=methodList(S.panel).map(m=>[m,method(m)]);
  options("sideA",pairs,S.left);
  options("sideB",pairs,S.right);
  set("nStudent",txt("学生 ","Member ")+(S.member+1)+" / "+data.seeds.length);
  set("launch","B5 · "+txt("高度 ","H ")+launch()[0]+"   "+txt("速度 ","V ")+fmt(launch()[1],0)+"   "+txt("燃料 ","Fuel ")+launch()[2]);
  $("checkpoint").disabled=!available;
  $("checkpoint").value=S.frame;
  set("paid",number(S.frame*2000));
  $("allFrames").hidden=available;
  set("availability",available?
    txt("* 每个拆分的首名学生保留 21 个回放时点。","* All 21 replays are available for the first student in each split."):
    txt("这名学生保留了末次动作和全部时点的成绩。","Final actions and scores at all checkpoints are available for this student."));
  pressed($("presets"),S.preset);
  sceneStart(auto);
  opening();
}
function saveCase() {
  const details=S.panel==="SC"&&focusLaunch(launch())&&S.frame===20;
  const records=[S.left,S.right].map((m,i)=>({method:m, fuelMap:maps[m], ...flights[i],
    contributions:contributions(m,launch()[0]),
    support:details?roster().support[m][S.member][launch()[0]-14]:null}));
  const file=`flight-${block()}-${seed()}-${S.origin+1}-${2000*S.frame}.json`;
  downloadJSON(file,{...caseState(), link:caseLink(), source:D.panels[S.panel].number, summary:D.digest, records});
}

function contributions(m, h){
  if(!D.attribution||S.panel!=="SC"||S.frame!==20||!focusLaunch(launch()))return null;
  return roster().contributions[m][S.member][h-14];
}
function signedValue(x){
  if(x===0)return "0";
  return (x>0?"+":"−")+(Math.abs(x)<.00001?Math.abs(x).toExponential(3):Math.abs(x).toFixed(6));
}
function updateProof(m, h, values, mask){
  const items=contributions(m,h);
  if(!items)return "";
  const route=txt(
    `若在训练途中以速度 −4 经过高度 ${h}，此前至少要飞 ${h-5} 步，且曾达到高度 ${h+10}。同一行中其他燃料的题目则可能直接从这里起飞。`,
    `To reach height ${h} at speed −4 in midflight takes at least ${h-5} prior moves and an earlier altitude of at least ${h+10}. A shared row may include other fuel levels assigned directly at launch.`);
  const [local,shared,components]=items;
  if(values===null){
    requireRecord(components.length===0&&local===null&&shared===null);
    return `<p>${txt("没有更新进入这行，因此没有首选差距可分解。","This row has no updates and no preference gap.")} ${route}</p>`;
  }
  const [a,b]=[0,1,2].sort((v,w)=>values[w]-values[v]);
  requireRecord(a===action(mask)&&Math.abs(local+shared-values[a]+values[b])<=2e-12);
  const grant=signedValue(local), loan=signedValue(shared);
  const tip=txt(
    `推力 ${a} 相对 ${b} 的估计差为 ${signedValue(values[a]-values[b])}。燃料 8 时的更新贡献 ${grant}，其他燃料贡献 ${loan}。`,
    `Thrust ${a} minus ${b} has a value gap of ${signedValue(values[a]-values[b])}. Updates at fuel 8 contributed ${grant} and other reserves contributed ${loan}.`);
  const label=txt("按燃料分解动作估计","Decompose action values by reserve");
  const explain=txt(
    "同一动作每更新一次，旧值只保留 82%。把每笔更新在末次估计中留下的数值按实际燃料相加。后续状态的回报估计也可能来自其他燃料，不能把这当作换分箱后的结果。",
    "Every update to the same action keeps 82% of its previous value. Sum the surviving terms by actual reserve. A target can also inherit values from other levels. These terms do not predict the result of changing maps.");
  const rows=components.map(([f,a,n,t,w,v,d,k,z])=>[f,actionName(a),n,number(t),fmt(w,5),signedValue(v),d,k??"—",z??"—"]);
  const start=components.reduce((n,r)=>n+r[6],0),mid=components.reduce((n,r)=>n+r[2]-r[6],0);
  const seen=txt(`起飞时更新 ${start} 次，飞行途中更新 ${mid} 次。表中前序步数和此前峰值各取途中记录的最小值，可能来自不同的飞行。`,
    `${start} updates at launch and ${mid} in midflight. Prefix and prior peak are separate minima over in-flight visits. They can refer to different flights.`);
  const headings=[txt("燃料","Fuel"),txt("动作","Action"),txt("次数","Count"),
    txt("末次步数","Last step"),txt("权重","Weight"),txt("贡献","Term"),txt("起飞次数","At launch"),
    txt("前序步数","Prefix"),txt("此前峰值","Prior peak")];
  return `<p class="gapNote">${tip}</p><details class="attribution"><summary>${label}</summary>
    <p>${seen}</p><p class="minor">${route} ${explain}</p>${tableWrap(headings,rows,label)}</details>`;
}
function timingInfo(){
  if(!D.speed)return;
  const speed=D.speed;
  const title=txt("同样的选题能否算得更快？","Could the same decisions be faster?");
  const headers=[txt("分箱","Map"),txt("抽题次数","Lessons"),txt("原教师秒","Original s"),txt("单次遍历秒","Single pass s"),
    txt("教师时间减少","Teacher saving"),txt("整段时间减少","Training saving"),txt("教师更快","Faster")];
  const stats=["live","joint"].map(m=>{
    const x=speed.metrics[m], q=x.teacher;
    return [maps[m],number(x.draws),fmt(q.reference_s,4),fmt(q.specialized_s,4),pct(q.median_saving),pct(x.training.median_saving),q.faster+" / "+x.n];
  });
  const note=txt(
    `每个拆分只取第一名学生，每个实现计时两次，交错排列。共 ${speed.replays} 次复现，核对教师选择、全部动作和 21 份学生数值。表中时间为每名学生的中位数，节省比例为先配对再取中位数。正式训练保留原实现。可选实现门槛${passText(speed.optional)}。`,
    `The first student in each split was timed twice per implementation, in counterbalanced order. All ${speed.replays} replays matched decisions, actions and 21 numerical checkpoints. Times and paired reductions are medians. The main training runs kept the original code. Optional-use check · ${passText(speed.optional)}.`);
  html("timed",`<details><summary>${title}</summary>${tableWrap(headers,stats,title)}<p class="sectionText quiet">${note}</p></details>`);
}

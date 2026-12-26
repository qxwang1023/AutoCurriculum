// The prices below were logged before the corresponding training flight.
const eventKinds={
  disagreement:["短程记录改变了选择","Shorter history changed the choice"],
  link:["早期练习衔接","Early credit link"],
  uniform:["接受均匀抽题","Uniform draw"],
  coverage:["按滑行次数复习","Review by coast count"]
};
const cues={
  unseen:["未见过的题","New lesson"], link:["可连接成功记录","Can link to success"],
  counts:["早期覆盖","Early coverage"], duration:["有更短成功记录","Shorter success"],
  residual:["首选消耗燃料","Prefers a burn"],coast:["首选滑行","Prefers to coast"]
};
const outcomes={
  soft:["软着陆","Soft landing"],crash:["坠毁","Crash"],timeout:["超时","Timeout"],escape:["越界","Out of bounds"]
};
function armInfo(){
  const [panel,m]=S.teaching.split("-");
  return D.panels[panel].lessons.arms[m];
}
function lesson(){
  return armInfo().examples[S.example];
}
function renderLessonFilters(keep=false){
  const list=["SH-live","SH-joint","SC-live","SC-joint"];
  options("teachingArm",list.map(k=>{
    const [p,m]=k.split("-");
    return [k,p+" · "+method(m)];
  }),S.teaching);
  const arm=armInfo(), types=Object.keys(eventKinds).filter(k=>has(arm.examples,k));
  if(!types.includes(S.example)) S.example=types[0];
  options("event",types.map(k=>[k,local(eventKinds[k])]),S.example);
  set("lessonIntro",txt(
    `这是每组第一名学生的真实训练记录，与上方的留出试飞分开。每个时段按固定比例选桶。抽到题后，教师 ${tID} 有 ${pct(spec.probability,0)} 的机会改从同桶 ${spec.late_candidates} 道候选题中挑选。它只知道已完成的训练回合。`,
    `These are actual training decisions for the first enrolled student, separate from the held-out flights. The bucket profile is fixed by time. Teacher ${tID} has a ${pct(spec.probability,0)} chance to review ${spec.late_candidates} options from that bucket. It sees only completed training flights.`));
  renderLesson(keep);
}
function teachingTrace(r){
  const title=txt("查看这次训练的动作","Inspect this training flight");
  const headers=[txt("步","Step"),txt("高度","Height"),txt("速度","Speed"),txt("燃料","Fuel"),
                 txt("推力","Thrust"),txt("选择方式","Selection")];
  let [h,v,f]=r.origin;
  const trace=[];
  for(const [j,a] of Array.from(r.actions,Number).entries()){
    const mode=(r.explored&(1<<j))?txt("探索","Explore"):txt("按当前估计","Greedy");
    trace.push([j+1,h,v,f,a,mode]);
    v+=a-1; f-=a; h=Math.max(0,h+v);
    requireRecord(f>=0 && (j===r.actions.length-1)===(h<=0||h>40||j===23));
  }
  const observed=h<=0?(v>=-1?"soft":"crash"):h>40?"escape":"timeout";
  requireRecord(observed===r.outcome);
  trace.push([txt("结束","End"),h,v,f,"—",local(outcomes[r.outcome])]);
  return `<details><summary>${title} · ${r.actions.length}</summary>${tableWrap(headers,trace,title)}</details>`;
}
function renderLesson(keep=false){
  const arm=armInfo(), r=lesson(), early=r.t<spec.until;
  const menu=r.menu, chosen=menu.findIndex(item=>item.index===r.index);
  const alt=menu.findIndex(item=>item.index===r.alternate);
  if(!keep||!menu[S.entry]) S.entry=chosen;
  requireRecord((!menu.length&&r.gate>=r.threshold&&r.proposed===r.index)||
    (r.gate<r.threshold && chosen===menu.findIndex(x=>x.cost===Math.min(...menu.map(y=>y.cost))) &&
    alt===menu.findIndex(x=>x.base===Math.min(...menu.map(y=>y.base)))));
  const id=txt("第 "+number(r.number)+" 题","Lesson "+number(r.number));
  const line=txt(
    `已训练 ${number(r.t)} 步，B${r.b+1} 桶原先抽到 #${r.proposed}。随机数 ${fmt(r.gate,5)} ${menu.length?"小于":"不小于"} ${fmt(r.threshold,2)}，${menu.length?"转入复习筛选":"沿用原题"}。`,
    `After ${number(r.t)} paid steps, the first draw for B${r.b+1} was #${r.proposed}. The gate ${fmt(r.gate,5)} was ${menu.length?"below":"at or above"} ${fmt(r.threshold,2)}, so the teacher ${menu.length?"considered a menu":"kept the original draw"}.`);
  const reason=early?
    txt("前 8,000 步，若练过的起点曾通往已有成功信号的下一行、自己却尚未记上成功信号，记 −2。未练过的起点记 −1。其他按已滑行次数计。",
        "Before 8,000 steps, a previously tried start with a link to a credited row but no credit of its own costs −2. Unseen starts cost −1. Others use their coast count."):
    txt("8,000 步后，未见的题记 −1。有其他动作留下更短的成功记录，或当前首选没有成功记录而其他动作有，就按滑行次数计。其余题的次数乘以 4。",
        "From 8,000 steps, new lessons cost −1. A shorter recorded success for another move, including when the preferred move has no recorded success, keeps the coast count. Other known lessons cost four times that count.");
  const selected=txt(
    `选中 #${r.index}，该回合起点为 ${point(r.origin)}。推力顺序 ${Array.from(r.actions).join(" · ")}，结果为${local(outcomes[r.outcome])}。`,
    `The teacher picked #${r.index}. The logged launch was ${point(r.origin)}. Thrust sequence ${Array.from(r.actions).join(" · ")}. ${local(outcomes[r.outcome])}.`);
  const titles=txt(
    "方格按抽取顺序排列，小号是桶内编号，大号是代价。选代价最小的第一题。点方格查看当时的证据。",
    "Tiles follow the draw order. Each shows an index and a cost. The first minimum wins. Select any tile to inspect its history.");
  const info=menu.length?`<p>${reason}</p>`:"";
  html("lessonText",`<div class="line"><strong>${arm.split} · ${arm.seed} · ${id}</strong>
    <span class="flag neutral">B${r.b+1} · #${r.index}</span></div>
    <p>${line}</p>${info}<p>${selected}</p>${teachingTrace(r)}
    ${menu.length?`<p class="quiet sectionText">${titles}</p>`:""}`);
  priceMenu(r,keep);
  html("historyResult",historyText(arm.method));
  set("exampleCount",txt(
    `这名学生一共抽题 ${number(arm.draws)} 次。在后段 ${number(arm.late_menus)} 次菜单中，只取消短程优先，会改变 ${number(arm.choices_changed)} 次选择。这是沿真实历史做的单次重排，不能推断换题后的学习成绩。`,
    `This student received ${number(arm.draws)} lessons. Removing only the shorter-success rule would change ${number(arm.choices_changed)} of ${number(arm.late_menus)} late menus on the observed history. These single-draw changes do not predict alternative training outcomes.`));
}
// Reprice the logged menu at one instant. The recorded flight and its outcome stay fixed.
function priceMenu(r,keep) {
  const other=pairedHistory(), menu=r.menu;
  const choices=[["actual",txt("本人历史","Original history")]];
  if(menu.length&&other)choices.push(["partner",txt("换同伴历史","Partner history")]);
  if(menu.length&&r.t>=spec.until)choices.push(["reduced",txt("取消短程优先","No shorter-route priority")]);
  if(!keep||!choices.some(x=>x[0]===S.pricing))S.pricing="actual";
  const enabled=choices.length>1;
  $("pricing").hidden=!enabled;
  $("pricing").replaceChildren();
  $("priceNote").hidden=!menu.length;
  if(!menu.length){
    set("priceNote","");
    $("menu").replaceChildren();
    showEvidence();
    return;
  }
  function select(key,keepEntry=false){
    S.pricing=key;
    const partner=key==="partner", actual=key==="actual";
    const costs=menu.map((item,j)=>partner?other.menu[j][1]:actual?item.cost:item.base);
    const winner=costs.indexOf(Math.min(...costs));
    const index=menu[winner].index;
    requireRecord(index===(partner?other.alternate:actual?r.index:r.alternate));
    const focus=txt("最小代价 ","Minimum cost ")+costs[winner];
    const selected=txt("第 "+(winner+1)+" 个候选","Candidate "+(winner+1));
    const what=actual?txt("实际选择","Actual choice"):txt("只改变这一次排序","This choice only");
    const note=actual?
      txt("绿色为实际选择，橙色为去掉短程优先后的备选。","Green marks the actual choice, orange the alternative without the shorter-route priority."):
      txt("蓝色为重新排序后的选择，✓ 标记真实选择。下方练习记录仍来自本人，未模拟另一条飞行。",
          "Blue marks the new choice. The check mark stays on the actual choice. The evidence below keeps the original student's record. No alternate flight was simulated.");
    set("priceNote",what+" · "+selected+" · #"+index+" · "+focus+txt("。",". ")+note);
    if(enabled)pressed($("pricing"),key);
    html("menu",menu.map((item,j)=>{
      const current=j===winner, played=item.index===r.index;
      const status=!actual&&current?"hypothetical":played?"chosen":actual&&item.index===r.alternate?"alternate":"";
      const marker=played?" ✓":current?" ◆":status==="alternate"?" *":"";
      const source=partner?other.menu[j][2]:item.cue;
      const annotation=key==="reduced"&&item.known?txt("按滑行次数","Coast count"):local(cues[source]);
      const hint=txt("顺位 ","Draw ")+(j+1)+" · #"+item.index+" · "+annotation+" · "+txt("代价 ","Cost ")+costs[j]+
        (played?txt(" · 实际选择"," · actual choice"):"")+(current?txt(" · 当前最优先"," · selected here"):"");
      return `<button type="button" title="${hint}" class="${status}" aria-label="${hint}"><span>#${item.index}${marker}</span><strong>${costs[j]}</strong></button>`;
    }).join(""));
    $("menu").querySelectorAll("button").forEach((el,j)=>el.onclick=()=>{S.entry=j;showEvidence();});
    if(!keepEntry||!menu[S.entry])S.entry=winner;
    showEvidence();
  }
  if(enabled)pillGroup("pricing",choices,S.pricing,select);
  select(S.pricing,keep);
}

function showEvidence(){
  const ev=lesson();
  const item=ev.menu[S.entry];
  $("menu").querySelectorAll("button").forEach((el,j)=>{
    el.classList.toggle("focus",j===S.entry);
    el.setAttribute("aria-pressed",String(j===S.entry));
  });
  if(!item) {
    set("evidence",txt("这次直接接受均匀抽取的题目，没有查看复习菜单。","The uniform draw was kept. No review menu was consulted."));
    return;
  }
  const title="#"+item.index+" · "+local(cues[item.cue]);
  const detail=ev.t<spec.until?
    txt("初期代价 ","Early cost ")+item.cost:
    txt(`代价 ${item.cost}。去掉短程优先后为 ${item.base}。`,`Cost ${item.cost}. Without the shorter-success rule, ${item.base}.`);
  let body=`<div class="line"><strong>${title}</strong><span>${detail}</span></div>`;
  if(!item.known){
    body+=txt("此前没有以这道题开始过完整的训练回合。教师看不到它的坐标。",
              "No earlier complete training episode began here. Its coordinates were unknown to the teacher.");
  }else{
    body+=txt(
      `起点 ${point(item.origin)}。该行已有 ${item.coasts} 次滑行，教师按自己的回报估计偏好${actionName(item.best)}。`,
      `Launch ${point(item.origin)}. With ${item.coasts} coast attempts on this row, the teacher’s estimates favor ${actionName(item.best).toLowerCase()}.`);
    body+=`<div class="values">${item.q.map((q,j)=>{
      const shortest=item.shortest[j];
      const history=shortest===null?txt("未成功","No win"):txt("最短 "+shortest+" 步","Best "+shortest+" steps");
      return `<span><b>${actionName(j)}</b> ${qfmt(q)} · ${history}</span>`;
    }).join("")}</div>`;
    body+=`<p class="minor">${txt("这些估计和最短剩余步数只用此前已结束的回合计算。同一行可能覆盖其他燃料量。","These return estimates and shortest remaining lengths use previously completed episodes. A row can span other fuel levels.")}</p>`;
  }
  const alternate=pairedHistory()?.menu[S.entry];
  if(alternate){
    requireRecord(alternate[0]===item.index);
    const peer=txt("使用同伴历史","Using partner history");
    body+=`<p class="historyCost"><strong>${peer}</strong> · ${local(cues[alternate[2]])} · ${txt("代价 ","Cost ")}${alternate[1]}</p>`;
  }
  html("evidence",body);
}

function factorial(){
  const {same_prefix:n,effects}=D.ablation;
  const label=txt("开发集双因素检验","Development factorial check");
  const text=txt(
    `SD 有 ${n} 名配对学生、8 个拆分。四组在前 8,000 步的选题桶计数、实际步数与检查点成绩完全相同。1122 同时使用短程和耗油优先，1124 只保留短程优先，1125 只保留耗油优先，1126 都不用。表中只切换一种规则，显示启用后减去关闭时的差值。短程优先来自已记录的成功回合。耗油优先指偏好推力的行更可能被复习。`,
    `SD uses ${n} paired students across eight splits. The four groups had identical bucket counts, paid windows and scores through 8,000 steps. 1122 uses both signals. 1124 keeps only the shorter-success signal. 1125 keeps only the burn signal. 1126 uses neither. Each contrast switches one rule on. Shorter successes come from observed flights. The burn rule favors rows that prefer thrust.`);
  const lines=effects.filter(row=>["auc","end"].includes(row[3])).map(([a,b,f,k,frac,v,win,tie,loss])=>[
    a+" − "+b,f==="suffix"?txt("短程","Shorter success"):txt("耗油","Burn"),metric(k),
    gain(v,4)+" "+pp(),win+" / "+tie+" / "+loss
  ]);
  const headers=[txt("组别","Arms"),txt("启用","Enabled"),txt("指标","Measure"),txt("差值","Difference"),
                 txt("正 / 平 / 负","Positive / tied / negative")];
  const validation=D.selection.teacher.validation;
  const selected=validation.find(v=>v.id===tID);
  const summary=txt(
    `独立筛选 ST 上，入围的 ${validation.length} 组教师有 ${validation.filter(v=>v.matched).length} 组同时通过两项练习匹配。按预注册规则仍需选出排名最高的 ${tID}，其相对固定课表的最大步数份额差为 ${fmt(selected.maximum_gap*100,4)} 个百分点。控制是否通过在 SH 上重新检查，分界保持不变。`,
    `On ST, ${validation.filter(v=>v.matched).length} of ${validation.length} finalists passed both practice checks. The registered rule still selects the highest-ranked challenger, ${tID}. Its maximum paid-share gap to fixed was ${fmt(selected.maximum_gap*100,4)} pp. SH uses fresh checks at the same thresholds.`);
  html("factorial",`<p>${text}</p>${tableWrap(headers,lines,label)}<p class="note">${summary}</p>`);
}
function records(){
  const v=D.accounting;
  timingInfo();
  const intro=txt(
    `本轮开发、筛选和两组封存训练合计 ${number(v.students)} 人次，${number(v.batches)} 个小批次，${number(v.steps)} 个环境步，额外探针 ${v.extra_steps} 步。最长批次 ${fmt(v.longest,2)} 秒，训练进程记录的峰值为 ${fmt(v.peak_training_bytes/1e6,1)} MB。所有正式比较均由已保存的观测重建。`,
    `Development, selection and both locked panels used ${number(v.students)} student runs in ${number(v.batches)} batches. They paid for ${number(v.steps)} steps and ${v.extra_steps} extra probe steps. The longest batch took ${fmt(v.longest,2)} seconds. Recorded peak training memory was ${fmt(v.peak_training_bytes/1e6,1)} MB. All formal comparisons use saved observations.`);
  set("accounting",intro);
  html("downloads",Object.entries(files).filter(([file])=>file.endsWith(".json")||D.downloads.includes(file)).map(([file,labels])=>
    has(D.attachments,file)?
      `<a class="download" href="${file}" target="_blank" rel="noopener" download="${file}">${local(labels)}<span>${file.endsWith(".csv")?"CSV":"JSON"} ↓</span></a>`:
      `<a class="download" href="${file}" target="_blank" rel="noopener">${local(labels)}<span>JSON ↗</span></a>`).join(""));
  set("replayHelp",txt(
    "表格中的比率使用 0 至 1。按拆分识别面板，用种子和方法关联。以下命令导出普通留出组第一名学生的真实练习顺序，随后断开教师，核对学生的 21 个时点。",
    "CSV rates use fractions from 0 to 1. Join by split, student seed and method. These commands export the first ordinary student's actual lessons, disconnect the teacher and check all 21 checkpoints."));
  const path="exports/support-first-live.json";
  set("commands",[
    "python run.py support export 1142 --method live --member A --file "+path,
    "python run.py support replay-course 1142 --file "+path,
    "python run.py support report --minutes 25"
  ].join("\n"));
}

function pairedHistory(){
  const [panel,m]=S.teaching.split("-");
  const seen=panel==="SH"&&D.history?.examples[m]?.[S.example];
  return seen||null;
}
function historyText(m){
  const evidence=D.history;
  if(!evidence||!S.teaching.startsWith("SH-"))return "";
  const x=pairedHistory(), t=evidence.totals[m].late;
  const header=txt("如果教师看到的是同伴的练习记录呢？","Would a different history change the lesson?");
  const aggregate=txt(
    `普通留出组的每个拆分各取第一对学生，共 36 对。在 ${method(m)} 的 ${number(t.menus)} 次后段复习中，改看同伴的历史会改变 ${number(t.different)} 次选择，占 ${pct(t.different/t.menus,2)}。其中有 ${number(t.both_known)} 次，两人都实际练过两道候选题。`,
    `Across the first pair in each of 36 splits, swapping histories for ${method(m)} changed ${number(t.different)} of ${number(t.menus)} late menu choices, ${pct(t.different/t.menus,2)}. In ${number(t.both_known)} changes, both students had previously practiced both chosen lessons.`);
  const same=x&&x.selected===x.alternate;
  const represented=x?txt(
    `把选题时间、桶和菜单保持不变。只给教师看另一名学生在第 ${number(x.paid)} 步时已经结束的 ${number(x.completed)} 回合，最后一回合在第 ${number(x.through)} 步结束。教师${same?"仍会选":"会改选"} #${x.alternate}。`,
    `Hold the paid time, bucket and menu fixed. At step ${number(x.paid)} the partner had completed ${number(x.completed)} flights through step ${number(x.through)}. Given that history the teacher would ${same?"still choose":"switch to"} #${x.alternate}.`):
    txt("这次没有复习菜单，换成另一名学生的记录也会沿用均匀抽题。","There is no menu here. Either history keeps the uniform draw.");
  const caveat=txt("这项检查只改当前一次选择的输入，不会沿另一道题继续训练。学习收益请看上面的真实课表互换试验。",
                  "This changes one input to one decision. The alternative lesson is never played. Learning effects come from the full course transfers above.");
  return `<div class="historyProof"><strong>${header}</strong><p>${represented}</p><p>${aggregate}</p><p class="minor">${caveat}</p></div>`;
}

const families={
  feedback:["反馈与原分箱","Feedback on 089"],joint:["反馈与新分箱","Feedback on "+fID],
  fuel:["固定课表换分箱","Fixed fuel comparisons"],stress:["两题同时留出","Both launches held out"]
};
const outcomeWords={
  gain:["提升","Gain"],loss:["下降","Loss"],unresolved:["尚不能区分","Unresolved"],unmatched:["未通过匹配","Unmatched"]
};
const passText=ok=>ok?txt("通过","Pass"):txt("未通过","Fail");
function verdict(tag){
  const color=tag==="gain"?"positive":tag==="loss"?"negative":"neutral";
  return `<span class="flag ${color}">${local(outcomeWords[tag])}</span>`;
}
const familyPanel = ()=>S.family==="stress"?"SC":"SH";
function activeTests(){
  const all=D.panels[familyPanel()].tests;
  return S.family==="feedback"?all.slice(0,6):S.family==="joint"?all.slice(6,10):S.family==="fuel"?all.slice(10):all;
}
function relation(a,b) {
  return method(a)+" − "+method(b);
}
function comparison(p, item) {
  const [a,b,k]=item, key=a+"-"+b;
  const study=D.panels[p];
  const balance=study.match[key]||study.match[b+"-"+a];
  const estimate=study.effects[key][k];
  const tag=p==="SH"&&["live","joint"].includes(a)&&!balance.adequate?"unmatched":estimate.verdict;
  return {a,b,k,key,estimate,balance,tag,deletion:study.deletion?.[key][k]};
}
function headline(){
  const sh=D.panels.SH, marks=sh.verdict;
  const words=txt("实时教师","Live teacher")+" "+tID;
  html("resultIntro",txt(
    `普通留出包含 36 个拆分，每种方法有 720 名学生。只交换同伴课表可以检验对本人训练记录作出反应的价值。${words} 需要同时领先固定课表与同伴课表，并通过练习匹配。`,
    `There are 720 students per method across 36 ordinary splits. The partner uses the other student's actual sequence, which tests the value of responding to one's own training. ${words} must beat both the fixed and transferred courses with matched practice.`)
    +`<div class="miniStats"><span>089 · ${verdict(marks.feedback089)}</span>
      <span>${fID} · ${verdict(marks.feedbackCut)}</span><span>${txt("两种分箱均成立","Both maps")} · ${verdict(marks.feedbackBoth)}</span></div>`);
}
function decisions(){
  const p=familyPanel(), tests=activeTests(), study=D.panels[p], cases=tests.map(t=>comparison(p,t));
  const stress=p==="SC";
  const titles={
    feedback:txt("用本人历史选题，能否学得更好？","Does feedback improve the student's own policy?"),
    joint:txt("换成 "+fID+" 后，反馈还有效吗？","Does feedback still help with map "+fID+"?"),
    fuel:txt("成功着陆时，学生真的偏好这个动作吗？","Does a landing reflect a clear action preference?"),
    stress:txt("同一名学生能否两题都做对？","Can one student land from both starts?")
  };
  set("question",titles[S.family]);
  const confidence=stress?"98.75%":"99.6875%";
  set("confidence",txt("校正区间 ","Adjusted interval ")+confidence+" · "+(stress?16:36)+" "+txt("个拆分","splits"));
  const bound=Math.max(...cases.map(t=>Math.max(Math.abs(t.estimate.adjusted_low),Math.abs(t.estimate.adjusted_high))))*100;
  const extent=Math.max(.01,Math.ceil(bound*(stress?1:20))/(stress?1:20));
  const pos=n=>(50+n*5000/extent).toFixed(4)+"%";
  const axis=`<div class="rowplot axis"><span>${txt("比较与指标","Contrast and measure")}</span><div class="plotScale"><span>−${fmt(extent,2)}</span><span>0</span><span>+${fmt(extent,2)}</span></div><span>${txt("差值与区间 · 百分点","Difference · pp")}</span><span>${txt("判定","Decision")}</span></div>`;
  const markup=cases.map((c,index)=>{
    const {a,b,k,estimate:r,tag}=c;
    const cls=r.adjusted_low>0?"positive":r.adjusted_high<0?"negative":"neutral";
    const pair=relation(a,b);
    return `<button type="button" class="rowplot" data-test="${index}">
      <span class="effectText"><b>${metric(k)}</b><small>${pair}</small></span>
      <span class="scale ${cls}" aria-hidden="true"><i style="left:${pos(r.adjusted_low)};right:${pos(-r.adjusted_high)}"></i><em style="left:${pos(r.mean)}"></em></span>
      <span class="measure"><b class="mono">${gain(r.mean)}</b><small class="mono">[${fmt(r.adjusted_low*100,3)}, ${fmt(r.adjusted_high*100,3)}]</small></span>
      <span class="dir">${verdict(tag)}</span></button>`;
  }).join("");
  html("plot",axis+markup);
  $("plot").querySelectorAll("button").forEach((b,j)=>b.onclick=()=>{S.contrast=j;S.activeSplit=0;selectedEffect();});
  const verdicts=study.verdict;
  const reports={
    feedback:[["feedback089",txt("反馈独立价值","Independent feedback")],["live-prior",txt("相对旧教师","Over teacher 1023")]],
    joint:[["feedbackCut",txt("反馈独立价值","Independent feedback")]],
    fuel:[["cut-clock",txt("相对 089","Over 089")],["path",txt("B5 全程唯一","Unique B5 path")],["cut-empirical",txt("相对 1011","Over 1011")]],
    stress:[]
  };
  const labels=reports[S.family].map(([key,label])=>`<span>${label} · ${verdict(verdicts[key])}</span>`).join("");
  const criterion=stress?
    txt("两题都成功且首步唯一才记 1。单列 16 组、每组 6 名学生，需要校正区间下限大于零且至少 12 组为正。结果不外推到普通留出。",
        "A student counts only if both landings have a unique opening action. In this separate study of 16 splits with six students each, a gain requires a positive adjusted lower bound and at least 12 positive splits."):
    txt("按整个拆分重采样 64,000 次。提升须校正下限大于零，且至少 27 个拆分为正。面积差也乘以 100 显示。选一行看各拆分结果。",
        "64,000 resamples of whole splits. A gain requires a positive adjusted lower bound and at least 27 positive splits. Area differences are also scaled by 100. Select a row for split details.");
  const extra=S.family==="fuel"?txt(" 唯一误选用原分箱减新分箱，正数表示误选减少。"," The strict-error contrast subtracts new errors from original errors, so positive means fewer mistakes."):"";
  html("conclusion",(labels?`<div class="miniStats">${labels}</div>`:"")+criterion+extra);
  options("contrast",cases.map((c,j)=>[j,metric(c.k)+" · "+relation(c.a,c.b)]),S.contrast);
  selectedEffect();
}
function selectedEffect(){
  $("plot").querySelectorAll("button").forEach((b,j)=>{
    b.classList.toggle("on",j===S.contrast);
    b.setAttribute("aria-pressed",String(j===S.contrast));
  });
  $("contrast").value=String(S.contrast);
  const p=familyPanel(), c=comparison(p,activeTests()[S.contrast]), r=c.estimate;
  const count=Object.keys(r.splits).length;
  set("splitTitle",txt("拆分之间的差别","Variation across splits"));
  const types=txt("正 / 平 / 负","Positive / tied / negative");
  set("splitInfo",types+" · "+r.positive+" / "+r.ties+" / "+r.negative+" · "+
    txt("学生配对 ","Student pairs ")+r.pair_positive+" / "+r.pair_ties+" / "+r.pair_negative+
    txt("。橙色底线标出单独未通过份额检查的拆分。",". An orange underline marks a split outside the practice limits."));
  const height=Math.max(1e-8,...Object.values(r.splits).map(Math.abs));
  html("splitBars",Object.entries(r.splits).map(([s,v],i)=>{
    const ok=c.balance.by_split[s].adequate;
    const title=s+" · "+gain(v,4)+" "+pp()+" · "+passText(ok);
    const cls=v>0?"positive":v<0?"negative":"neutral";
    return `<button type="button" title="${title}" aria-label="${title}" data-split="${i}" class="barCell ${ok?"ok":""} ${cls}"><div><i style="${v>0?"bottom":"top"}:50%;height:${Math.abs(v)*47/height}%"></i></div><span>${s.slice(-2)}</span></button>`;
  }).join(""));
  if(S.activeSplit>=count) S.activeSplit=0;
  $("splitBars").querySelectorAll("button").forEach((el,j)=>{
    el.onclick=()=>{S.activeSplit=j;readSplit(c);};
  });
  readSplit(c);
}
function readSplit(c) {
  const p=familyPanel(), r=c.estimate, name=Object.keys(r.splits)[S.activeSplit];
  const cost=c.balance.by_split[name], margin=r.omit_partition;
  $("splitBars").querySelectorAll("button").forEach((el,j)=>{
    el.classList.toggle("active",j===S.activeSplit);
    el.setAttribute("aria-pressed",String(j===S.activeSplit));
  });
  const left=r.splits[name];
  const lines=[
    `<div class="barsDetail"><strong>${name} · ${gain(left,4)} ${pp()}</strong>
    <span>${txt("步数最大差","Max step gap")} ${fmt(cost.step.max_gap*100,3)} ${pp()} · ${passText(cost.adequate)}</span>
    <button id="goSplit" type="button">${txt("回放该组首名学生 ↑","Replay first student ↑")}</button></div>`,
    txt(`未校正 95% 区间 [${gain(r.low)}, ${gain(r.high)}]。去掉任一拆分后均差范围 [${gain(margin[0])}, ${gain(margin[1])}]。`,
        `Unadjusted 95% interval [${gain(r.low)}, ${gain(r.high)}]. Mean after omitting any one split [${gain(margin[0])}, ${gain(margin[1])}].`),
    txt(`限制到单独匹配的 ${r.matched.n} 个拆分，平均差为 ${r.matched.n?gain(r.matched.mean):"—"} 个百分点。`,
        `Mean for the ${r.matched.n} matched splits is ${r.matched.n?gain(r.matched.mean):"—"} pp.`)
  ];
  if(c.deletion){
    const drop=c.deletion;
    const changes=drop.focus.map(f=>txt("去掉高度 ","Omit H")+f.launch[0]+" · "+gain(f.remaining)+" "+pp()).join("　");
    lines.push(txt(`从所有拆分中同时去掉同一个起点，平均差的范围为 [${gain(drop.low.remaining)}, ${gain(drop.high.remaining)}] 个百分点。`,
      `Omitting each physical launch everywhere gives a range of [${gain(drop.low.remaining)}, ${gain(drop.high.remaining)}] pp.`));
    if(changes)lines.push(changes);
  }
  if(r.no_recycling){
    const clean=r.no_recycling;
    lines.push(txt(`只保留未循环使用同伴课表尾部的 ${clean.n} 对学生，均差为 ${clean.n?gain(clean.mean):"—"} 个百分点。`,
                   `Among ${clean.n} student pairs without tail recycling the mean is ${clean.n?gain(clean.mean):"—"} pp.`));
  }
  lines.push(txt("敏感性检查不参与正式判定。回放展示一名学生，柱高是该拆分的平均差。","Sensitivity checks do not change the decision. The bar is a split mean. The replay is one student."));
  html("sensitivity",lines.map((x,j)=>j?`<div>${x}</div>`:x).join(""));
  $("goSplit").onclick=()=>{
    const i=splitNames(p).indexOf(name), data=D.replay[p].roster[name];
    const focus=data.starts.findIndex(focusLaunch);
    Object.assign(S,{panel:p,block:i,member:0,origin:Math.max(focus,0),frame:20,tick:0,preset:null,left:c.a,right:c.b});
    showReplay(false);
    $("flight").scrollIntoView();
    $("play").focus({preventScroll:true});
  };
}

function scoreTable(){
  const p=S.table, study=D.panels[p], stress=p==="SC";
  const label=txt("末次和学习过程","Final outcomes and learning");
  const x=stress?["both","auc","end","firm","path","b5","strict"]:["auc","end","firm","strict","path","b5"];
  x.push("worst","forget","shift");
  const rows=study.methods.map(m=>{
    const r=study.table[m];
    return [method(m),...x.map(k=>`${pct(r[k].mean,3)}<small>± ${fmt(r[k].sd*100,3)}</small>`)];
  });
  html("outcomes",tabulate([txt("课表 · 分箱","Course · map"),...x.map(metric)],rows,label));
  set("metricNote",txt(
    `每种方法 ${study.table.clock.n} 人。表中给出各拆分的均值和标准差，单位为百分点。五桶等权，学习面积按 0 到 40,000 步的曲线积分并归一。唯一误选表示首次使软着陆变得不可能的动作恰好是唯一首选。退步量按各桶自身峰值算。高度偏移另测 415 个起点。`,
    `${study.table.clock.n} students per method. Means and standard deviations across splits in percentage points. All five buckets have equal weight. Area is normalized over 0 to 40,000 steps. A strict error is the first irreversible mistake at a unique maximum. Forgetting uses each bucket’s own peak. The shift uses 415 higher starts.`));
  const trainingTitle=txt("训练表现、成本与达标","Training, costs and attainment");
  const heads=[txt("课表 · 分箱","Course · map"),txt("训练着陆","Training wins"),txt("回合步数","Steps per flight"),
    txt("完成回合","Completed flights"),txt("不同练习题","Distinct lessons"),txt("教师秒","Teacher s"),txt("训练秒","Training s"),
    txt("达标人数","Reached"),txt("达标步数","Steps to target")];
  const stats=study.methods.map(m=>{
    const x=study.table[m];
    return [method(m),pct(x.train_success.mean),fmt(x.length.mean,3),fmt(x.episodes.mean,1),fmt(x.distinct.mean,1),
      fmt(x.teacher_s.mean,4),fmt(x.training_s.mean,4),x.reached+" / "+x.n,number(Math.round(x.restricted_steps.mean))];
  });
  const explain=txt(
    "训练成功率和长度按已结束的训练回合计算。各列为每名学生均值，训练时间包含教师。连续三个检查点达到 80% 才达标。未达标学生一律按 40,000 步计入平均值。",
    "Training success and length use completed episodes. Times are per student and training time includes the teacher. Attainment requires three consecutive checkpoints at 80% or above. Students missing the target count at 40,000 steps.");
  const errors=txt("错误来自哪类动作？","Which choices caused failures?");
  const kinds=[txt("课表 · 分箱","Course · map"),txt("唯一误选","Unique"),txt("其中可滑行","Could coast"),txt("并列","Ties"),txt("缺行","Absent row"),txt("合计","All failures")];
  const err=study.methods.map(m=>{
    const r=study.table[m], c=r.counts;
    return [method(m),c.strict,r.burn,c.tie,c.unvisited,c.strict+c.tie+c.unvisited];
  });
  const burn=txt(
    "按原始失败次数计，每次只记录第一个无法挽回的动作。可滑行是唯一误选中本可不耗燃料、却选择加推力的次数。上表的唯一误选率按桶等权。",
    "Raw counts use just the first irreversible move per failure. Could coast is the subset of strict errors that used fuel while coasting still left a path to a landing. The rates above weight buckets equally.");
  let challenge="";
  if(stress) {
    const title=txt("两个起点的首步证据","Opening evidence at the two launches");
    const columns=[txt("课表 · 分箱","Course · map"),txt("高度","Height"),txt("着陆","Landed"),txt("唯一且着陆","Firm"),
      txt("其中从未试过该动作","Chosen move untried"),txt("其中未见原燃料","No exact visits"),
      txt("并列","Ties"),txt("缺行","No row"),txt("推力 0 / 1 / 2","Thrust 0 / 1 / 2")];
    const lines=study.methods.flatMap(m=>[14,15].map(h=>{
      const c=study.cases[m].targets[h];
      return [method(m),h,c.wins+" / "+c.n,c.firm,c.unsupported_firm,c.borrowed_firm,c.ties,c.absent,
        [c.action0,c.action1,c.action2].join(" / ")];
    }));
    const note=txt(
      "每行 96 名学生。两个“其中”均以唯一首选且成功的学生为范围，可能重叠。未试过指整行没有该动作记录，未见原燃料指训练途中也没在燃料 8 时到达这一状态。一次成功不保证学过对应动作。",
      "Each row covers 96 students. The two subsets of firm landings can overlap. An untried move has no attempts in that row. No exact visits means the physical state at fuel 8 was never visited in training. A successful choice can have zero attempts.");
    challenge=`<h3>${title}</h3>${tableWrap(columns,lines,title)}<p class="quiet sectionText">${note}</p>`;
  }
  html("stressSummary",challenge+`<details><summary>${errors}</summary>${tableWrap(kinds,err,errors)}
    <p class="quiet sectionText">${burn}</p></details>
    <details><summary>${trainingTitle}</summary>${tableWrap(heads,stats,trainingTitle)}
    <p class="quiet sectionText">${explain}</p></details>`);
}
function family(key){
  S.family=key;
  S.activeSplit=S.contrast=0;
  S.table=familyPanel();
  $("scorePanel").value=S.table;
  pressed($("families"),key);
  decisions();
  scoreTable();
}
const practiceKeys=["live-peer","live-clock","live-prior","joint-shadow","joint-cut","cut-clock","cut-empirical"];
const trainingStudy=()=>D.panels.SH;
const practiceMethods=()=>S.practice.split("-");
const practiceMetric=key=>key==="macro"?txt("五桶等权成功率","Macro success"):
  key==="difference"?txt("五桶成功率之差 · A 减 B","Macro difference · A minus B"):
  key==="forgetting"?txt("相比历史峰值的退步","Drop from peak"):
  key+" "+txt("成功率","success");
const practiceText=key=>key==="step"?txt("实际交互步数","Paid steps"):txt("选题次数","Lesson starts");
function series(){
  return practiceMethods().map(m=>{
    const r=trainingStudy().table[m];
    return S.curve.startsWith("B")?r.by_bucket.map(t=>t[+S.curve[1]-1]):r[S.curve==="difference"?"macro":S.curve];
  });
}
function drawCurves(){
  const width=Math.max(236,$("curve").clientWidth),height=$("curve").clientHeight||255;
  const [a,b]=series(), drop=S.curve==="forgetting";
  const difference=S.curve==="difference";
  const delta=a.map((v,k)=>v-b[k]);
  const compact=width<520;
  const x0=difference?55:compact?46:55, x1=width-20, y0=22, y1=height-38;
  const scale=difference?Math.max(.002,Math.ceil(Math.max(...delta.map(Math.abs))*500)/500):drop?Math.max(.002,Math.ceil(Math.max(...a,...b)*500)/500):1;
  const x=j=>x0+j*(x1-x0)/20;
  const y=v=>difference?(y0+y1)/2-v*(y1-y0)/(2*scale):y1-v*(y1-y0)/scale;
  const label=practiceMetric(S.curve);
  const markup=[`<title>${label} · ${practiceMethods().map(method).join(" / ")}</title>`];
  for(const j of range(5)){
    const value=difference?scale*(j-2)/2:scale*j/4;
    markup.push(`<path d="M${x0} ${y(value)}H${x1}" stroke="#d6e3e9"/>
      <text x="${x0-7}" y="${y(value)+4}" text-anchor="end">${drop||difference?fmt(value*100,2):pct(value,0)}</text>`);
  }
  for(const j of (compact?[0,5,10,15,20]:[0,2,4,6,8,10,12,14,16,18,20])){
    markup.push(`<text x="${x(j)}" y="${y1+20}" text-anchor="middle">${j===0?"0":j*2+"k"}</text>`);
  }
  markup.push(`<path d="M${x(S.ind)} ${y0}V${y1}" stroke="#3f7188" stroke-dasharray="4 3"/>`);
  const colors=["#006b60","#ac4819"];
  if(difference)pairedCurve(markup,delta,x,y,x0,x1,y0,y1);
  else [a,b].forEach((seq,i)=>{
    const d=seq.map((v,k)=>(k?"L":"M")+x(k)+" "+y(v)).join(" ");
    markup.push(`<path d="${d}" stroke="${colors[i]}" fill="none" stroke-width="2.8" stroke-linejoin="round" ${i?'stroke-dasharray="7 4"':""}/>`);
  });
  if(!difference)[a,b].forEach((seq,i)=>{
    markup.push(`<circle cx="${x(S.ind)}" cy="${y(seq[S.ind])}" r="${i?3.3:6.2}" fill="${colors[i]}" stroke="#fff" stroke-width="1.2"/>`);
  });
  html("curve",`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${label}">${markup.join("")}</svg>`);
  $("curve").onclick=e=>{
    const offset=e.clientX-$("curve").getBoundingClientRect().left;
    moveCursor(clamp(Math.round(20*(offset-x0)/(x1-x0)),1,20));
  };
  const j=S.ind;
  const current=val=>drop?fmt(val*100,4)+" "+pp():pct(val,4);
  const names=practiceMethods().map(method);
  html("chartRead",`<span>${names[0]} <b>${current(a[j])}</b></span><span>${names[1]} <b>${current(b[j])}</b></span>
      <span>${txt("前者减后者","First minus second")} <b>${gain(a[j]-b[j],4)} ${pp()}</b></span>`);
  if(difference){
    const splitCounts=trainingStudy().diagnostics.comparisons[S.practice].checkpoint_signs[j];
    $("chartRead").insertAdjacentHTML("beforeend",`<span>${txt("正 / 平 / 负拆分","Split signs")} <b>${splitCounts.join(" / ")}</b></span>`);
  }
  set("windowEnd",number(j*2000));
  $("window").value=j;
  $("window").setAttribute("aria-valuetext",number(j*2000)+" "+txt("步","steps"));
}

function heatValue(course, bucket, windowIndex){
  return trainingStudy().table[course][S.unit+"_windows"][windowIndex-1][bucket];
}
function readHeat(){
  const [a,b]=practiceMethods(), i=S.ind, bucket=S.heatBucket;
  const x=heatValue(a,bucket,i), y=heatValue(b,bucket,i);
  const times=number((i-1)*2000)+" – "+number(i*2000);
  const gap=trainingStudy().match[S.practice][S.unit].windows[i-1];
  set("heatRead",txt(
    `${times} 步 · B${bucket+1}。${method(a)} 占 ${pct(x,3)}，${method(b)} 占 ${pct(y,3)}，相差 ${gain(x-y)} 个百分点。该窗口五桶总变差为 ${pct(gap,3)}。`,
    `Steps ${times} · B${bucket+1}. ${method(a)} ${pct(x,3)}, ${method(b)} ${pct(y,3)}, a gap of ${gain(x-y)} pp. Total variation across buckets is ${pct(gap,3)} for this window.`));
  for(const node of $("heat").querySelectorAll("button")){
    const selected=+node.dataset.win===i&&+node.dataset.bucket===bucket;
    node.classList.toggle("selected",selected);
    node.setAttribute("aria-pressed",String(selected));
    node.tabIndex=selected?0:-1;
  }
}
function moveCursor(win, bucket=S.heatBucket){
  S.ind=win; S.heatBucket=bucket;
  drawCurves();
  readHeat();
  const element=$("heat").querySelector("button.selected");
  const scroll=$("heat").querySelector(".hscroll");
  if(element&&scroll){
    const rect=element.getBoundingClientRect(),visible=scroll.getBoundingClientRect();
    if(rect.left<visible.left+35||rect.right>visible.right)scroll.scrollLeft+=rect.left-visible.left-visible.width*.5;
  }
}
function drawHeat(){
  const heat=practiceMethods().map((m,side)=>{
    const rows=range(5).map(b=>{
      const cells=range(20).map(index=>{
        const j=index+1, v=heatValue(m,b,j);
        const hint=method(m)+" · B"+(b+1)+" · "+number(index*2000)+" – "+number(j*2000)+" · "+pct(v,3);
        const t=Math.min(1,v/.30), base=side?[152,66,20]:[4,98,91];
        const rgb=base.map(k=>Math.round(248*(1-t)+k*t));
        const bg=`rgb(${rgb.join(",")})`;
        return `<button type="button" data-win="${j}" data-bucket="${b}" style="--cell:${bg};--celltext:${cellInk(rgb)}" title="${hint}" aria-label="${hint}">${Math.round(100*v)}</button>`;
      });
      return `<span>B${b+1}</span>${cells.join("")}`;
    });
    const heading=`<span>${txt("千步","k")}</span>${range(20).map(j=>`<span>${2*j+2}</span>`).join("")}`;
    return `<h4>${side?"B":"A"} · ${method(m)}</h4><div class="heatGrid" role="group" aria-label="${method(m)}">${heading}${rows.join("")}</div>`;
  });
  const tip=txt("每格是此前 2,000 步的份额，数字为整数百分比。深色代表占比更高，30% 起同色。点格子或用方向键查看精确值。",
                "Cells show the previous 2,000 steps, rounded to whole percentages. Darker colors mean higher shares and saturate at 30%. Select any cell or use arrow keys for details.");
  html("heat",`<p class="minor">${tip}</p><div class="hscroll">${heat.join("")}</div><p id="heatRead" aria-live="polite"></p>`);
  for(const box of $("heat").querySelectorAll(".heatGrid")){
    box.onclick=e=>{
      const b=e.target.closest("button");
      if(b) moveCursor(+b.dataset.win,+b.dataset.bucket);
    };
    box.onkeydown=e=>{
      const a={ArrowDown:[0,1],ArrowUp:[0,-1],ArrowRight:[1,0],ArrowLeft:[-1,0]}[e.key];
      if(!a||!e.target.matches("button"))return;
      e.preventDefault();
      moveCursor(clamp(+e.target.dataset.win+a[0],1,20),clamp(+e.target.dataset.bucket+a[1],0,4));
      box.querySelector("button.selected").focus();
    };
  }
  readHeat();
}
function gateInfo(){
  const study=trainingStudy(), r=study.match[S.practice], limit=D.assignment.limits, q=r.peer;
  const p=r[S.unit], balance=r.adequate?txt("整体匹配","Overall match"):txt("整体未匹配","Overall mismatch");
  const lines=[`<strong>${balance}</strong> · ${r.matched_splits} / 36 ${txt("个拆分单独通过","splits pass individually")}`];
  lines.push(txt(
    `按${practiceText(S.unit)}计算，20 个窗口平均总变差 ${pct(p.mean_tv,3)}，全程单桶最大差 ${fmt(p.max_gap*100,3)} 个百分点。`,
    `By ${practiceText(S.unit).toLowerCase()}, mean variation over 20 windows is ${pct(p.mean_tv,3)}. The largest whole-course bucket gap is ${fmt(p.max_gap*100,3)} pp.`));
  if(q) {
    lines.push(txt(
      `与实际授课者的平均共同长度占比 ${pct(q.overlap,3)}，任务总变差 ${pct(q.task_tv,3)}。${q.padded_runs} 人用到循环尾部，共计 ${number(q.tail_steps)} 步。另有 ${q.unused_runs} 人用完预算时还没走完整张课表。`,
      `Mean overlap with each actual donor is ${pct(q.overlap,3)}. Task variation is ${pct(q.task_tv,3)}. ${q.padded_runs} students recycled the tail for ${number(q.tail_steps)} paid steps in total. ${q.unused_runs} students stopped before the end of the transferred course.`));
  }
  const explanation=explainShares();
  if(S.unit==="step") lines.push(explanation);
  html("matched",lines.join(" "));
  const info=txt(
    `每个窗口的总变差是五桶份额差绝对值之和的一半。按选题次数和实际交互步数分别计算，要求平均总变差不超过 ${pct(limit.max_mean_tv,0)}，全程各桶的最大差不超过 ${fmt(limit.max_gap*100,1)} 个百分点。互换时须完全遵守同伴的选题顺序，平均共同长度占比较长课表至少 ${pct(limit.min_overlap,0)}，平均任务总变差至多 ${pct(limit.max_task_tv,0)}。任务不足时循环最后 256 题，同伴已在实时组训练，单独生成一张同伴课表会多用 40,000 步。`,
    `Total variation is half the sum of absolute bucket-share gaps. Both lesson counts and paid steps must have mean variation ≤ ${pct(limit.max_mean_tv,0)} and whole-course gaps ≤ ${fmt(limit.max_gap*100,1)} pp in every bucket. The partner follows the exact order, with a mean shared fraction of the longer course ≥ ${pct(limit.min_overlap,0)} and mean task variation ≤ ${pct(limit.max_task_tv,0)}. Short courses recycle their last 256 lessons. Donors are in the live arm. A standalone donor would cost 40,000 extra steps.`);
  const label=txt("分组份额检查","Practice checks by split");
  const heads=[txt("拆分","Split"),txt("匹配","Match"),txt("次数均差 TV","Draw TV"),txt("次数最大差","Draw gap"),
    txt("步数均差 TV","Step TV"),txt("步数最大差","Step gap")];
  if(q) heads.push(txt("共同长度","Overlap"),txt("任务 TV","Task TV"));
  const rows=[[txt("整体","Panel"),r],...Object.entries(r.by_split)].map(([n,x])=>{
    const entries=[n,passText(x.adequate),pct(x.draw.mean_tv,3),pct(x.draw.max_gap,3),pct(x.step.mean_tv,3),pct(x.step.max_gap,3)];
    if(q)entries.push(pct(x.peer.overlap,3),pct(x.peer.task_tv,3));
    return entries;
  });
  html("gates",`<p class="quiet sectionText">${info}</p>${tableWrap(heads,rows,label)}`);
}
function renderPractice(){
  const list=practiceMethods().map(method);
  set("studyNote",txt(
    "普通留出组每 2,000 步记录一次。上方曲线显示留出起点的成功率或退步，热图展示相同时段内的实际训练。已截断的最后一回合也计入练习。",
    "Ordinary holdout scores were recorded every 2,000 steps. The lines show held-out success or forgetting. The grids show actual practice including the final partial episode."));
  html("legend",list.map((v,i)=>`<span><i></i>${i?"B":"A"} · ${v}</span>`).join("")+
    `<span>${txt("横轴为训练步数","Training steps")} · ${["forgetting","difference"].includes(S.curve)?pp():"%"}</span>`);
  if(S.curve==="difference"){
    set("legend","A · "+list[0]+" − B · "+list[1]+"　"+txt("差值单位为百分点，横轴为训练步数","Difference in pp by paid steps"));
  }
  drawCurves();
  drawHeat();
  gateInfo();
  renderContribution();
}
function prepareAnalysis(){
  headline();
  options("scorePanel",["SH","SC"].map(p=>[p,audience(p)]),S.table);
  pillGroup("families",Object.entries(families).map(([key,value])=>[key,local(value)]),S.family,family);
  decisions();
  scoreTable();
  options("practicePair",practiceKeys.map(key=>[key,key.split("-").map(method).join(" / ")]),S.practice);
  options("curveMode",["macro","difference","forgetting","B1","B2","B3","B4","B5"].map(k=>[k,practiceMetric(k)]),S.curve);
  options("practiceUnit",["step","draw"].map(k=>[k,practiceText(k)]),S.unit);
  renderPractice();
}

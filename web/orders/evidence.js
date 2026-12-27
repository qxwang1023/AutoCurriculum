/* All displayed estimates refer to the chosen paired contrast and a common rule. */
"use strict";
globalThis.OrdersEvidence = function(ui){
  const {s,R,D,P,T,$,text,html,region,pairs,members,metric,scopes,kind,order,pct,pp,unit,ratio,number,name,arm}=ui;
  const E=globalThis.OrdersFlight, stress=region(), list=D[s.panel.toLowerCase()];
  const data=pairs()[s.comparison], sheet=data[s.scope], [a,b]=members();
  const j=E.ORDERS.indexOf(s.order), row=sheet.rows[j], joint=data.both.rows[j];
  const n=stress?96:D.denominator, fixed=a==="joint", primary=s.comparison==="live-peer";
  const title=fixed?T("1104 对 089，固定教师 1127","1104 vs 089 under teacher 1127"):
                    T(`1127 对${name(b)}，固定分箱 089`,`1127 vs ${name(b)} on map 089`);
  const metricLabel=stress?metric(s.comparison):T("五桶等权着陆率","Equal-bucket landing rate");
  const verdict=sheet.all_supported===true, measured=!!row.interval;
  const wt=x=>x.join(" / ");
  const wtl=T("胜 / 平 / 负","Win / tie / loss");
  const fmt=x=>pp(x,n);
  const rate=x=>stress?x+"/96":pct(x,n);
  const md=x=>x<0?"neg":x>0?"pos":"neutral";
  const signed=(x,den=n)=>`<strong class="${md(x)}">${pp(x,den)}</strong>`;
  const summary=(heading,body)=>`<div><h4>${heading}</h4><p>${body}</p></div>`;
  const table=(title,cols,body,selected=-1)=>`<div class="scroll" tabindex="0" role="region" aria-label="${title}"><table>
    <thead><tr>${cols.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead><tbody>${body.map((cells,i)=>
    `<tr ${i===selected?'class="chosen"':""}>${cells.map((v,z)=>z?`<td>${v}</td>`:`<th scope="row">${v}</th>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  const link=(href,label)=>`<a href="${href}" data-case="${href}">${label}</a>`;
  const formatted=x=>x.toLocaleString("en-US");
  const w=sheet.worst.map(order).join(T("、",", "));
  function conclusion(){
    text("question",stress?T("两个起点，哪种分箱更稳？","Which fuel map holds up on both starts?"):
        fixed?T("固定教师后，分箱排名会变吗？","Does the fuel map ranking change under one teacher?"):
        T("换一种动作顺序，教师还领先吗？","Does the teacher still lead if action priority changes?"));
    if(stress){
      text("answer",T("压力组单独比较 1127 的两种分箱。每个分箱都是相同的 96 名学生。","The stress test compares two fuel maps under 1127, paired on the same 96 students."));
    }else if(fixed && measured){
      const d=data.both;
      html("answer",T(`固定教师换分箱时，${d.reversals.join("、")} 下点估计反转，区间都跨零。保留 <b>1127 × 089</b>。`,
        `For 1127, the 1104 vs 089 estimate turns negative under ${d.reversals.join(" and ")}. Both intervals cross zero. Keep <b>1127 × 089</b>.`));
    }else if(!measured){
      const wins=Math.min(...sheet.rows.map(r=>r.signs[0]));
      text("answer",T(`${scopes()[s.scope]}时，六个点估计从 ${fmt(sheet.minimum)} 至 ${fmt(sheet.maximum)} 个百分点，最少 ${wins}/36 个拆分为正。仅作机制分析。`,
          `${scopes()[s.scope]}. Gaps range from ${fmt(sheet.minimum)} to ${fmt(sheet.maximum)} pp. Minimum wins ${wins}/36. Descriptive only.`));
    }else if(verdict){
      html("answer",T(`固定 089，1127 相对${name(b)}在六种共同规则下均有支持。最小优势 <b>${fmt(sheet.minimum)} 个百分点</b>。`,
          `On 089, all six orders support 1127 over the ${name(b).toLowerCase()}. Minimum lead <b>${fmt(sheet.minimum)} pp</b>.`));
    }else{
      text("answer",T("六个平均差都为正。与 1023 相比，每个顺序的获胜拆分数都不足 27。","All six means are positive. No order reaches 27 winning partitions against 1023."));
    }
    text("chartLabel",title+T("。"," · ")+metricLabel+T("，末次 40,000 步。"," at 40,000 steps."));
  }
  function forest(){
    const axis=sheet.rows.flatMap(r=>r.interval||[r.delta]).map(x=>x*100/n);
    const magnitude=Math.max(...axis.map(Math.abs))||1;
    const base=10**Math.floor(Math.log10(magnitude));
    const off=Math.ceil(magnitude/base*5)/5*base;
    let low=Math.min(...axis)<0?-off:0, high=Math.max(...axis)>0?off:0;
    if(low===high) {low=-1; high=1;}
    const pos=n=>100*(n-low)/(high-low);
    const pc=x=>x*100/n;
    const where=x=>pos(pc(x));
    const scale=[low,low===0 || high===0?(low+high)/2:0,high];
    const ticks=scale.map(x=>`<span style="left:${pos(x)}%">${Number(x.toFixed(4))}</span>`).join("");
    const lines=sheet.rows.map((r,i)=>{
      const [left,right]=r.interval||[r.delta,r.delta];
      const desc=T(`${order(r.order)}，差 ${fmt(r.delta)} 个百分点`,`${order(r.order)}, ${fmt(r.delta)} percentage points`)+
           (r.interval?` [${fmt(left)}, ${fmt(right)}]`:"");
      const bar=measured?`<i class="whisker" style="left:${where(left)}%;width:${where(right)-where(left)}%"></i>`:
        `<i class="stem" style="left:${Math.min(where(0),where(left))}%;width:${Math.abs(where(left)-where(0))}%"></i>`;
      return `<button class="orderRow ${md(r.delta)}" data-order="${r.order}" aria-pressed="${i===j}" title="${desc}" aria-label="${desc}">
        <span>${order(r.order)}</span><span class="track"><i class="zero" style="left:${pos(0)}%"></i>${bar}
        <i class="mark" style="left:${where(r.delta)}%"></i></span><b>${fmt(r.delta)}</b></button>`;
    }).join("");
    html("forest",lines+`<div class="orderAxis"><div>${ticks}</div></div>`);
    html("metricSummary",`<div><span>${fixed?"1104":name(a)}</span><strong>${rate(row.a)}</strong></div>
      <div><span>${fixed?"089":name(b)}</span><strong>${rate(row.b)}</strong></div>
      <div><span>${T("拆分","Split")} ${wtl}</span><strong>${wt(row.signs)}</strong></div>`);
    if(measured) {
      const bound=fmt(sheet.lower);
      text("supported",T(`横线为六项同时区间。最低下界 ${bound}，最少 ${Math.min(...sheet.rows.map(r=>r.signs[0]))}/36 个拆分为正。`,
        `Bars show simultaneous intervals. Lowest bound ${bound} pp. Minimum wins ${Math.min(...sheet.rows.map(r=>r.signs[0]))}/36.`));
    } else {
      text("supported",T("显示观测配对差，未给这个切片作同时推断。横线从零连至点估计。","Descriptive paired differences only. Lines connect zero to the observed estimate."));
    }
  }
  function deployment(){
    const panel=$("deployment");
    panel.hidden=stress || !measured || j===0;
    if(panel.hidden){
      html("mixControls","");
      return;
    }
    const base=sheet.rows[0],knots=E.mixtureKnots(base,row);
    const describe=x=>[...(x.mean?[T("总体","Mean")]:[]),...x.partitions.map(k=>list[k])].join(" · ");
    const title=T(`每次有多大概率改用 ${order(s.order)}？`,`Chance of using ${order(s.order)} this time`);
    html("mixControls",`<p>${T("事后诊断。每次为所有拆分和两组学生共同抽一次。其余情况用 012，航程中途不再抽。下方拆分图与上方飞行仍按选定的固定顺序显示。",
      "Post hoc check. Draw once for the whole panel. Otherwise use 012. Keep the draw for both arms and every step. The flight and partition map still show the selected fixed order.")}</p>
      <div class="mixLabel"><label for="mixSeek">${title}</label><output for="mixSeek" id="mixValue"></output></div>
      <div class="mixLine"><button id="mixZero">0%</button><input type="range" id="mixSeek" min="0" max="10000" step="1"><button id="mixFull">100%</button></div>
      <dl id="mixStats" aria-live="polite"></dl>
      <p id="mixChanges"></p>
      <p class="muted">${T("单次胜数的期望先按整次规则数胜场，再加权。期望差的胜平负先对每一拆分加权，再判断正负。区间按相同比例加权两条同时区间的端点。",
        "Expected wins average the win counts of two whole deployments. Signs of expected gaps average each partition first. The bounds blend the endpoints of the two simultaneous intervals.")}</p>
      ${knots.length?`<h4>${T("精确定位持平时刻","Jump to an exact tie")}</h4><div class="mixKeys">${knots.map((x,k)=>
        `<button data-knot="${k}"><b>${pct(x.n,x.d,4)}</b> ${describe(x)}</button>`).join("")}</div>`:""}
      <p class="muted">${T("滑杆步长为 0.01%。按钮按精确分数计算，省略全程持平项。",
        "Slider steps are 0.01%. Buttons use exact fractions and omit persistent ties.")}</p>`);
    const slider=$("mixSeek"),keys=panel.querySelectorAll("[data-knot]");
    const draw=(u,v)=>{
      const mix=E.mixture(base,row,u,v);
      const exact=knots.find(x=>BigInt(x.n)*BigInt(v)===BigInt(u)*BigInt(x.d));
      const value=exact?`${pct(u,v,6)}  (${exact.n}/${exact.d})`:pct(u,v,2);
      slider.value=Math.round(10000*u/v);slider.setAttribute("aria-valuetext",value);
      text("mixValue",value);
      panel.dataset.fraction=`${u}/${v}`;panel.dataset.source=s.comparison+"."+s.order;
      const datum=(title,str)=>`<div><dt>${title}</dt><dd>${str}</dd></div>`;
      html("mixStats",datum(T("平均差，百分点","Mean gap, pp"),pp(mix.delta,n,6))+
        datum(T("加权同时区间，百分点","Weighted bounds, pp"),mix.interval.map(x=>pp(x,n,5)).join(" … "))+
        datum(T("单次胜数的期望","Expected wins"),number(mix.expected,3))+
        datum(T("期望差的胜 / 平 / 负","Signs of expected gaps, W / T / L"),wt(mix.signs)));
      const symbol=x=>x>0?"+":x<0?"−":"0";
      const variations=mix.bySplit.map((x,i)=>[list[i],symbol(base.split[i]),symbol(x)])
        .filter(([k,x,y])=>x!==y).map(([k,x,y])=>`<span>${k}　${x} → ${y}</span>`);
      html("mixChanges",variations.length?
        `<b>${T("相对 012 胜平负有变化的拆分","Partitions with a different sign from 012")}</b>${variations.join("")}`:
        T("各拆分的期望差与 012 同号，平局也保持。","Every partition keeps its 012 sign, including ties."));
      keys.forEach((el,k)=>el.setAttribute("aria-pressed",String(knots[k]===exact)));
    };
    keys.forEach((el,k)=>el.addEventListener("click",()=>draw(knots[k].n,knots[k].d)));
    $("mixZero").onclick=()=>draw(0,1);
    $("mixFull").onclick=()=>draw(1,1);
    slider.oninput=()=>draw(Number(slider.value),10000);
    const saved=panel.dataset.source===s.comparison+"."+s.order?panel.dataset.fraction:"1/2";
    draw(...saved.split("/").map(Number));
  }
  function tableSection(){
    const supporting=measured?(primary?T("预登记主比较","Registered primary family"):T("独立的次要比较","Separate secondary family")):T("描述性切片","Descriptive slice");
    text("estimand",T(`${supporting}。${title}，${scopes()[s.scope]}。${stress?"分母均为 96，按 16 个拆分配对。":"同一学生和起点先配对，每桶等权，再对 720 人、36 个拆分等权平均。"}`,
      `${supporting}. ${title}. ${scopes()[s.scope]}. ${stress?"All 96 students in 16 paired partitions.":"Pair on student and launch, then average equally over buckets, 720 students and 36 partitions."}`));
    const cols=[T("顺序","Order"),fixed?"1104":name(a),fixed?"089":name(b),T("差值（百分点）","Difference (pp)")];
    if(measured)cols.push(T("同时区间（百分点）","Simultaneous interval (pp)"));
    cols.push(T("拆分","Split")+" "+wtl);
    html("table",table(title,cols,sheet.rows.map(r=>[order(r.order),rate(r.a),rate(r.b),signed(r.delta),
      ...(r.interval?[`[${fmt(r.interval[0])}, ${fmt(r.interval[1])}]`]:[]),wt(r.signs)]),j));
    const e=sheet.epsilon;
    const note={
      crosses:()=>T(`整次以 ${pct(e[0],e[1],3)} 的概率改用最差顺序时，原优势归零。`,
        `Switching once per deployment to the worst order with probability ${pct(e[0],e[1],3)} erases the baseline lead.`),
      positive_throughout:()=>T("从原序整次切换到最差顺序，任意混合概率下平均优势均为正。","The mean remains positive for every mixture of the baseline and worst whole-deployment rules."),
      tie_at_one:()=>T("只有每次均用最差规则时才持平。","A tie occurs only if every deployment uses the worst rule."),
      not_applicable:()=>T("原序未领先，不计算优势归零点。","No baseline lead. The break-even calculation does not apply.")
    };
    const reversals=sheet.reversals.join(T("、",", "))||T("无","none");
    const zeros=sheet.zero.join(T("、",", "))||T("无","none");
    text("mixture",T(`最小 ${fmt(sheet.minimum)}（${w}），最大 ${fmt(sheet.maximum)}。相对原序最大变化 ${number(sheet.movement*100/n)} 个百分点。严格反转 ${reversals}，平局 ${zeros}。`,
       `Minimum ${fmt(sheet.minimum)} (${w}), maximum ${fmt(sheet.maximum)}. Largest change from 012 is ${number(sheet.movement*100/n)} pp. Reversals ${reversals}. Ties ${zeros}. `)+note[sheet.deployment]());
    text("partitionTitle",T(`${order(s.order)} 的拆分差值`,`Partition differences for ${order(s.order)}`));
    text("partitionUnits",T("按百分点显示。选择拆分定位个例。","Percentage points. Select a partition to inspect a flight."));
    const den=n/list.length;
    const max=Math.max(1,...row.split.map(Math.abs));
    html("splitMap",row.split.map((d,i)=>
      `<button data-split="${list[i]}" class="box ${md(d)}" aria-pressed="${list[i]===s.split}" style="--opacity:${.045+.16*Math.abs(d)/max}">
      <span>${list[i]}</span><b>${pp(d,den,3)}</b></button>`).join(""));
    const weak=row.split.indexOf(Math.min(...row.split));
    const changes=primary&&measured?T(`相对原序严格反转 ${row.reversed_splits.join("、")||"0 个拆分"}。逐一删去一个拆分，平均差最低 ${pp(ratio(row.omit_split[0]))}。跨拆分删去同一物理起点并在桶内重新等权，最低 ${pp(ratio(row.omit_launch.low.effect))}，对应起点 (${row.omit_launch.low.origin.join(", ")})。`,
      `${row.reversed_splits.join(", ")||"No partitions"} changed sign from 012. The smallest leave-one-partition-out mean is ${pp(ratio(row.omit_split[0]))} pp. Removing a single repeated launch everywhere and reweighting its bucket gives a minimum of ${pp(ratio(row.omit_launch.low.effect))} pp for (${row.omit_launch.low.origin.join(", ")}).`):"";
    text("fragility",T(`最小拆分差为 ${pp(row.split[weak],den)} 个百分点，${list[weak]} 达到该值。`,
      `Minimum partition difference ${pp(row.split[weak],den)} pp, attained by ${list[weak]}. `)+changes);
    let detail=table(T("学生配对","Paired students"),[T("顺序","Order"),T("学生胜","Student wins"),T("平","Ties"),T("负","Losses")],
                       sheet.rows.map(r=>[r.order,...r.students]),j);
    if(!stress) {
      const q=R.buckets[s.comparison][j];
      detail+=`<p>${T("分桶贡献固定同时改变空行与并列。下表的净着陆次数按每桶容量换算，贡献相加即共同规则差值。",
        "Bucket contributions always use both changes. Net landings are scaled by each bucket size. Contributions add to the paired difference.")}</p>`;
      detail+=table("Buckets",[T("题桶","Bucket"),T("人次","Flights"),T("净着陆次数","Net landings"),T("贡献（百分点）","Contribution (pp)")],
             q.map((d,i)=>["B"+(i+1),formatted(d.n),d.net,signed(d.contribution)]));
      const cases=R.individual[s.comparison][j].crossings;
      const overlap=R.overlap[s.comparison], g=overlap.partitions;
      const agree=g.positive.length, cross=g.mixed.length, people=overlap.students;
      detail+=`<h3>${T("六序下获胜的是同一批拆分吗？","Are the same partitions positive under all six?")}</h3>
          <p>${T(`共同改变时，${agree}/36 个拆分在六种顺序下都领先，${cross}/36 个拆分在不同顺序下既有领先也有落后。个人层面相应为 ${people.positive}/720 和 ${people.mixed}/720。原判据逐个顺序检查胜数。`,
           `With both changes, ${agree}/36 partitions lead under all six orders. Another ${cross}/36 take both signs. The corresponding student counts are ${people.positive}/720 and ${people.mixed}/720. The registered rule counts wins within each order.`)}</p>`;
      const categories={positive:T("六序全胜","Always ahead"),with_wins:T("有胜有平","Wins and ties"),
        tied:T("六序全平","Always tied"),with_losses:T("有平有负","Ties and losses"),
        negative:T("六序全负","Always behind"),mixed:T("有胜有负","Both signs")};
      detail+=table(T("六序重叠","Overlap"),[T("六序表现","Across orders"),T("拆分数","Partitions"),T("学生数","Students")],
          Object.entries(categories).map(([k,label])=>[label,g[k].length,people[k]]));
      const links=cases.slice(0,5).map(r=>{
        const url=new URLSearchParams({split:r.split,arm:r.arm,seed:r.seed,b:r.bucket,i:r.index,frame:20,scope:"both",order:s.order,cmp:s.comparison});
        return link("orders.html#"+url,r.split+" · "+r.seed);
      });
      detail+=`<p>${T(`共同改变时，${cases.length} 名学生的五桶配对差相对 012 严格变号，平局未计入。`,
        `Under both changes, ${cases.length} students switch signs relative to 012. Ties do not count as reversals.`)}
        ${links.length?T("选链接看促成反转的一个起点，可展开个人配对结果。","Select a contributing launch and expand the student comparison."):""}</p>
        <div class="earlyLinks" id="studentLinks">${links.join("")}</div>`;
      const open=R.openings.pairs[s.comparison][j];
      const opening=T("SH 中哪些起点贡献了差值？","Which SH launches contribute to the gap?");
      const where={h14:"(14, −4, 8)",h15:"(15, −4, 8)",
            single:T("其余仅一种可行首步","Other, one viable first thrust"),
            several:T("其余有多种可行首步","Other, several viable first thrusts")};
      const groupRows=Object.entries(where).map(([k,label])=>{
        const meta=R.openings.groups[k];
        return [label,formatted(meta.unique),formatted(meta.slots),signed(open.components[k])];
      });
      detail+=`<h3>${opening}</h3><p>${T(`事后拆解，只用 SH 和整段 ${s.order}，同时改变空行与并列。保留原题桶的权重。前两行的坐标也用于压力测试，这里没有引入 SC 的学生。`,
          `Post hoc breakdown within SH, changing both types throughout under ${s.order}. It retains original bucket weights. The first two rows name the same coordinates as the stress test. Only SH students enter these counts.`)}</p>`+
        table(opening,[T("物理起点","Physical start"),T("不同起点","Distinct"),T("拆分内题位","Launch slots"),T("贡献（百分点）","Contribution (pp)")],groupRows)+
        `<p>${T(`敏感性检查同时拿掉两个指定起点，在相应拆分内重算原题桶均值。剩余差为 ${pp(ratio(open.without_both))} 个百分点，拆分胜平负 ${wt(open.remaining_signs)}。主检验保留两题。`,
            `Omitting both named starts and reweighting the affected buckets leaves a gap of ${pp(ratio(open.without_both))} pp and ${wt(open.remaining_signs)} wins, ties and losses. The primary analysis keeps both starts.`)}</p>`;
    }
    html("students",detail);
  }

  function interactionCases(){
    const dest=$("interactionCases");
    dest.replaceChildren();
    dest.hidden=stress;
    if(stress)return;
    // Flips are measured against the same 012 bit. Its sign is immaterial when
    // deciding whether a position has nonzero interaction.
    const slots=E.SCOPES.map(scope=>1<<E.ruleID(scope,s.order));
    const types=new Map(),nPeople=new Set();
    let count=0;
    for(const split of list){
      const packet=P.partitions[split],size=packet.starts.length;
      for(const k of [a,b]){
        for(const [offset,,flips] of packet.events[k]){
          const [e,t,joint]=slots.map(bit=>Number(!!(flips&bit)));
          if(joint===e+t)continue;
          const code=""+e+t+joint;
          const seed=packet.seeds[Math.floor(offset/size)];
          const [bucket,index,...start]=packet.starts[offset%size];
          const tag=k+"-"+code;
          if(!types.has(tag))types.set(tag,{k,code,split,seed,bucket,index,start,n:0});
          types.get(tag).n++;
          count++;
          nPeople.add(split+"-"+seed);
        }
      }
    }
    dest.dataset.count=String(count);
    if(!count){
      dest.innerHTML=`<p class="muted">${T("逐项核对两组的每个起点，均无交互余项。","The interaction is zero on every individual launch in both arms.")}</p>`;
      return;
    }
    const title=T(`交互余项来自 ${count} 个组内起点记录，涉及 ${nPeople.size} 人`,
      `Nonzero interaction on ${count} arm-specific ${count===1?"launch":"launches"} across ${nPeople.size} ${nPeople.size===1?"student":"students"}`);
    const how=T("分别看两组中的每名学生和每个起点。每类展示第一个个例，链接切换到相应重放。计数未按桶加权。",
      "Each count is for one student and launch within an arm, before weighting. Links show the first example of each pattern.");
    const rows=[...types.values()].map(x=>{
      const values=x.code.split("").map(v=>v==="1"?T("改变","Flips"):T("不变","Same"));
      const describe=x.code==="111"?T("两种单改都足够","Either alone suffices"):
        x.code==="001"?T("两类都改才生效","Requires both types"):T("后续抵消","Effects cancel");
      const buttons=E.SCOPES.map(scope=>{
        const url=new URLSearchParams({split:x.split,arm:x.k,seed:x.seed,b:x.bucket,i:x.index,
          frame:20,scope,order:s.order,cmp:s.comparison});
        return link("orders.html#"+url,scopes()[scope]);
      });
      return [arm(x.k),...values,describe,x.n,`${x.split} · ${x.seed} · (${x.start.join(", ").replaceAll("-","−")})<div class="earlyLinks">${buttons.join("")}</div>`];
    });
    const cols=[T("配置","Arm"),T("空行","Missing"),T("并列","Ties"),T("共同","Both"),T("原因","Pattern"),T("数量","Count"),T("同一题的三种回放","Three replays of one launch")];
    html("interactionCases",`<details><summary>${title}</summary><p>${how}</p>${table(title,cols,rows)}</details>`);
  }

  function decomposition() {
    interactionCases();
    const base=data.both.d0;
    const parts=["empty","tie","both"].map(k=>data[k].rows[j].delta-base);
    parts.push(joint.interaction);
    const labels=[scopes().empty,scopes().tie,scopes().both,T("交互余项","Interaction")];
    text("attribution",T(`以 012 为参照，固定顺序 ${order(s.order)}。这里同时列出三套干预。交互余项等于共同改变的变化量，减去两种单独改变的变化量。`,
       `Relative to 012, hold ${order(s.order)} fixed. The interaction subtracts both single-intervention changes from the joint change.`));
    const max=Math.max(...parts.map(Math.abs),1);
    html("contributions",`<h3>${T("相对原序的变化（百分点）","Change from baseline (pp)")}</h3>`+
      parts.map((x,i)=>{
        const span=Math.abs(x/max)*48;
        return `<div class="component ${md(x)}"><span>${labels[i]}</span>
           <div><i style="width:${span}%;left:${x<0?50-span:50}%"></i></div><b>${fmt(x)}</b></div>`;
      }).join(""));
    if(!stress) {
      const m=joint.mechanism;
      html("causes",`<h3>${T("共同改变时的两种拆法","Two views of the joint change")}</h3>`+
        `<p>${T(`按首次分歧归类，空行贡献 ${fmt(m.empty)}，并列贡献 ${fmt(m.tie)} 个百分点。`,
          `By first divergence, missing rows contribute ${fmt(m.empty)} pp and ties ${fmt(m.tie)} pp.`)}</p>
        <p>${T(`只改分歧那一步再恢复原序，差值变化 ${fmt(m.once)}。后续选择再贡献 ${fmt(m.later)} 个百分点。两种拆法各自加总，不相互累加。`,
          `Change the first differing action only and restore 012. That gives ${fmt(m.once)} pp. Later choices add ${fmt(m.later)} pp. These two decompositions describe the same movement.`)}</p>`);
    } else {
      html("causes",`<h3>${T("为什么还要看首选唯一","Why check unique choices?")}</h3><p>${T(
        "完整策略里查无这行时，默认动作也能恰好成功。并列意味着多个合法动作同为最大估计。首选是否唯一由该行决定，改变顺序无法补上一条缺失记录。",
        "An unallocated row may land by chance. A tie means several legal actions maximize the estimate. The first choice is unique only when the saved row says so. Priority cannot create a row.")}</p>`);
    }
    const lines=[a,b].map(k=>{
      const v=D.flow[s.panel+"-"+k][E.ruleID("both",s.order)];
      return [arm(k),...["depart","empty","tie","gain","loss","one_suffices","only_later","cancelled"].map(x=>v[x]||0)];
    });
    const title=T("共同改变下的航迹计数","Flight counts under both changes");
    const longer=[];
    if(!stress){
      for(const k of [a,b]){
        const seek=priority=>Object.entries(R.catalogue.examples).find(([code])=>
          code.startsWith("SH-"+k+"-both-"+priority+"-") && code.endsWith("-later"));
        const entry=seek(s.order) || (k==="live" && primary?seek("102"):null);
        if(!entry)continue;
        const [code,href]=entry;
        const label=code.split("-")[3];
        longer.push(link(href+"&cmp="+s.comparison,T(`查看 ${arm(k)} 在 ${label} 下需两次改变的个例`,
          `See a two-change case for ${arm(k)} under ${label}`)));
      }
    }
    html("flow",`<h3>${title}</h3>`+
      table(title,[T("配置","Arm"),T("分歧","Changed"),T("始于空行","Missing first"),T("始于并列","Tie first"),
        T("转为成功","Gains"),T("转为失败","Losses"),T("改一次即足够","First sufficient"),T("后续才改变","Later needed"),T("后续抵消","Cancelled")],lines)+
      `<p class="muted">${T(`每组 ${formatted(stress?192:255600)} 条航迹。${stress?"这里两题按单次飞行计。":""}后续抵消指只改第一次分歧会改变成败，而整段改规则后与原来同为成功或同为失败。`,
       `Each arm has ${formatted(stress?192:255600)} flights. ${stress?"Both questions count separately here. ":""}Cancellation means changing the first differing action alone flips success, but applying the rule throughout restores the original binary outcome.`)}</p>`+
       (longer.length?`<p class="examples">${longer.join("　")}</p>`:""));
    const stochastic=R.uniform[s.panel][s.comparison];
    text("samplingNote",T("空行在全部合法动作中均匀选，并列只在最大动作中均匀选。每次都重新抽取，以完整状态和剩余时间递推。整次只抽一次顺序则取六条共同规则的等权均值。",
                           "At each missing row draw uniformly over legal actions. At a tie draw over maximizers. Recurse on full state and time. A single priority draw instead averages the six whole-flight rules.")+
       (stress?T("双题的逐步抽取使用相互独立的随机流。"," The two per-step streams are independent across launches."):""));
    const example=R.uniform.examples[s.panel+"-"+a]||R.uniform.examples[s.panel+"-"+b];
    let button="";
    if(example) {
      const {split,seed,bucket,index,arm:k}=example;
      const href="orders.html#"+new URLSearchParams({split,arm:k,seed,b:bucket,i:index,frame:20,order:s.order,scope:"both",cmp:s.comparison});
      button=link(href,T("查看两种概率不同的学生","Inspect a student with different probabilities"));
    }
    html("random",`<dl>
      <div><dt>${T("逐步独立","Fresh draws")}</dt><dd>${signed(ratio(stochastic.delta),1)}</dd></div>
      <div><dt>${T("整次共同","Whole order")}</dt><dd>${signed(ratio(stochastic.global_mean),1)}</dd></div>
      <div><dt>${T("相差（百分点）","Gap (pp)")}</dt><dd>${signed(ratio(stochastic.difference),1)}</dd></div></dl>${button}`);
    const credits=R.randomness?.terms[s.comparison];
    $("probabilityProof").hidden=!credits;
    if(credits){
      const lead=T("事后核对。第一次有多个候选动作时，六种顺序对每个候选的选择次数相等。之后能到达同一状态的顺序可能更少。沿每条真实航迹，把当前状态的逐步随机着陆概率减去下一状态的概率，再对六序取平均。将这些差值沿航程相加，恰好得到逐步随机与整次抽序之差。",
        "Post hoc check. At the first choice with multiple options, the six orders select each option equally often. Fewer orders may reach a later state. For each actual step, subtract the fresh-draw probability at the next state from the current probability. Average over six orders and sum over steps to recover the gap.");
      const role=k=>k==="E"?T("空行","Missing"):T("并列","Tie");
      const lines=Object.entries(credits).map(([k,q])=>[role(k[0]),role(k[1]),pp(ratio(q),1,7)]);
      const figures=[a,b].map(k=>{
        const key=s.panel+"-"+k+(stress?"-"+s.comparison:"");
        const v=R.randomness.counts[key]||{};
        return [arm(k),v.flexible||0,v.repeated||0,v.positive||0,v.negative||0];
      });
      const n=T("逐步独立与整次随机","Fresh and whole-order draws");
      html("probabilityEffect",`<p>${lead}</p>`+table(n,[T("首次多选","First choice"),T("当前多选","Current choice"),T("配对差的变化（百分点）","Change in paired gap (pp)")],lines)+
        `<p>${T("下表逐个起点计数。同一次飞行在任一共同顺序下经过两处以上多选，就计为多次。所有起点都保留在均值分母中。","Counts below are per launch. A launch has repeated choices when at least one order encounters more than one nontrivial choice. Means retain every launch.")}</p>`+
        table(n,[T("配置","Arm"),T("有多选","Any choice"),T("多次","Repeated"),T("逐步较高","Fresh higher"),T("逐步较低","Fresh lower")],figures));
    }
  }
  function leadCurve(sec,sel){
    const paths=E.ORDERS.map((_,k)=>sec.curves[a][k].map((v,t)=>v-sec.curves[b][k][t]));
    const low=paths[0].map((_,t)=>Math.min(...paths.map(p=>p[t])));
    const high=paths[0].map((_,t)=>Math.max(...paths.map(p=>p[t])));
    const mixed=low.flatMap((v,t)=>v<0 && high[t]>0?[t]:[]);
    const bot=Math.min(...low),top=Math.max(...high),pad=(top-bot||1)*.1;
    const x=i=>78+630*i/20,y=v=>146-(v-bot+pad)*132/(top-bot+2*pad);
    const pts=path=>path.map((v,i)=>x(i)+","+y(v));
    const band=pts(low).concat(pts(high).reverse()).join(" ");
    const scale=[bot,0,top].filter((v,i,all)=>v===0?i===1:Math.abs(y(v)-y(0))>16);
    const lines=scale.map(v=>`<path d="M78 ${y(v)} H708" stroke="${v?"#cedbea":"#55708d"}" stroke-dasharray="${v?"2 4":"0"}"/>
       <text x="69" y="${y(v)+5}" text-anchor="end">${pp(v,n,3)}</text>`).join("");
    const steps=[0,5,10,15,20].map(i=>`<text x="${x(i)}" y="166" text-anchor="middle">${i*2}k</text>`).join("");
    const rings=mixed.map(t=>`<circle cx="${x(t)}" cy="${y(0)}" r="7" fill="none" stroke="#b44936" stroke-width="2.1"/>`).join("");
    const label=T("配对差随训练步数的变化（百分点）","Paired difference by training step (pp)");
    const note=mixed.length?T(`有正也有负的检查点为 ${mixed.map(t=>formatted(2000*t)).join("、")} 步，图中用空心圆标出。`,
       `Open circles show checkpoints with both signs at ${mixed.map(t=>formatted(2000*t)).join(", ")} steps.`):
       T("没有检查点同时出现正负两种方向。","No checkpoint shows both signs.");
    html("leadCurve",`<h3>${label}</h3><div class="curveChart">
       <svg viewBox="0 0 755 180" role="img" aria-label="${label}. ${note}">
       <polygon fill="#ccdfef" points="${band}"/>${lines}${steps}
       <path d="M${x(sel)} 6V150" stroke="#758597" stroke-dasharray="2 4"/>
       <polyline points="${pts(paths[j]).join(" ")}" stroke="#185b95" fill="none" stroke-width="2.4"/>
       ${rings}<circle cx="${x(sel)}" cy="${y(paths[j][sel])}" r="4.6" fill="#185b95" stroke="white"/>
       </svg></div><p class="muted">${T(`实线用 ${s.order}，浅蓝带为六个点估计的范围。${formatted(sel*2000)} 步的范围是 ${fmt(low[sel])} 至 ${fmt(high[sel])} 个百分点。`,
        `Solid line for ${s.order}. The shaded band spans six point estimates, ranging from ${fmt(low[sel])} to ${fmt(high[sel])} pp at ${formatted(sel*2000)} steps. `)}${note}</p>`);
  }
  function followup(){
    $("followup").hidden=!primary || !R.history;
    if(!primary || !R.history)return;
    const h=R.history, early=h.frames[3];
    const heading=T("6,000 步的反例","The step 6,000 counterexample");
    const note=T("事后追查。先在 21 个检查点看到排名反转，再用同一批学生追查原因。各列以百分点计，后四列为相对 012 的变化量。末次主比较仍按 40,000 步判定。",
       "Post hoc. After finding this crossing in the 21 checkpoints, we examined its mechanism in the same students. Values in pp. The last four columns are changes from 012. The primary test stays at 40,000 steps.");
    const names={gain:T("转为着陆","Gained landing"),loss:T("转为失败","Lost landing"),later:T("后续选择才改变结局","Later choices required")};
    const links=Object.entries(h.examples).map(([k,r])=>{
      const url=new URLSearchParams({split:r.split,arm:r.arm,seed:r.seed,b:r.bucket,i:r.index,
        frame:r.frame,scope:r.scope,order:r.order,cmp:"live-peer"});
      return link("orders.html#"+url,names[k]+" · "+r.split);
    });
    const focus=early.rows[5];
    const story=T(`在 210 下，按首个分歧归类，空行贡献 ${fmt(focus.by_empty)}，并列贡献 ${fmt(focus.by_tie)}。按先后拆分，只改分歧一步贡献 ${fmt(focus.once)}，后续贡献 ${fmt(focus.later)}。两种拆法分别加总。`,
       `Under 210, missing rows first account for ${fmt(focus.by_empty)} pp and ties first for ${fmt(focus.by_tie)} pp. Changing the first different action alone gives ${fmt(focus.once)} pp. Later choices add ${fmt(focus.later)} pp. Each breakdown describes the same total.`);
    html("followup",`<h3>${heading}</h3><p>${note}</p>`+table(heading,[T("顺序","Order"),T("配对差","Gap"),wtl,
       T("只改空行","Missing only"),T("只改并列","Ties only"),T("交互余项","Interaction"),T("共同改变","Both")],
       early.rows.map(r=>[order(r.order),signed(r.delta),wt(r.signs),signed(r.empty),signed(r.tie),signed(r.interaction),signed(r.change)]),j)+
       `<p>${story}</p><div class="earlyLinks"><button id="earlyStep">${T("曲线定位到 6,000 步 · 210","Show step 6,000 · 210")}</button>${links.join("")}</div>`);
  }
  function freshHistory(sel){
    const data=R.fresh_history;
    $("freshStudy").hidden=!primary || !data;
    if(!primary || !data)return;
    if(!data.post_hoc || data.contrast!==s.comparison || data.rows.length!==23 ||
       data.rows[sel].label!==2000*sel)throw new Error("fresh history");
    const heading=T("每步重抽，有没有机会挽回失败？","Can fresh choices rescue a failed landing?");
    const t=T("时间或燃料","Step or fuel");
    const fields=[t,"012",T("整次共同","Whole order"),T("逐步独立","Fresh draws"),T("逐步胜 / 平 / 负","Fresh W / T / L")];
    const arms=[name(a),name(b)];
    const current=data.rows[sel];
    const gap=(row,label)=>[label,...["base","whole","fresh"].map(k=>signed(ratio(row[k]),1)),wt(row.fresh_signs)];
    const when=i=>i<21?formatted(i*2000):i===21?T("燃料 −1","Fuel −1"):T("燃料 +1","Fuel +1");
    const caption=T("事后核验 1127 与同伴在 089 下的差值，单位为百分点。两种随机方式都处理空行和并列，整次抽一个顺序给所有人，或在每步独立均匀抽取。胜平负按拆分的期望差计。",
      "Post hoc gaps in pp for 1127 vs peer on 089. Both lotteries handle missing rows and ties. Either use one random order for everyone or draw afresh at each step. Wins, ties and losses use expected differences by partition.");
    const subtitle=T(`${when(sel)} 步，每组 ${formatted(data.positions)} 个学生和起点组合。下表保留所有组合。只要存在一条允许的路径，逐步均匀抽取就有正概率走到。`,
      `At ${when(sel)} steps, each arm includes ${formatted(data.positions)} student–launch pairs. Each permitted path has positive probability under fresh uniform draws.`);
    const cols=[T("配置","Arm"),T("逐步着陆率","Fresh landing rate"),T("012 失败但可能成功","012 loss can turn to win"),T("012 成功但可能失败","012 win can turn to loss")];
    const row=(x,i)=>gap(x,when(i)).concat(...[a,b].map(k=>[formatted(x[k].recoverable),formatted(x[k].vulnerable)]));
    let last=20;
    while(last>=0 && [a,b].every(k=>data.rows[last][k].recoverable===0))last--;
    const boundary=last>=0 && last<20?`<p>${T(`从 ${when(last+1)} 步至 40,000 步的 ${20-last} 个存档时点，两组都没有可挽回的原序失败。这不涵盖两个时点之间的训练过程。`,
      `Neither arm has a recoverable 012 loss at any of the ${20-last} saved checkpoints from ${when(last+1)} to 40,000 steps. This does not cover the intervening steps.`)}</p>
      <button data-frame="${last}" id="lastRescue" aria-pressed="${sel===last}">${T(`定位到 ${when(last)} 步`,`Go to ${when(last)} steps`)}</button>`:"";
    const rescued=data.rescues||[];
    const links=[a,b].map(k=>{
      const list=rescued.filter(x=>x.arm===k);
      if(!list.length)return "";
      const f=list[0].frame;
      if(list.length!==data.rows[f][k].recoverable || list.some(x=>x.frame!==f))throw Error("rescue coverage");
      const person=x=>`${x.split} · ${x.seed}`;
      const same=list.every(x=>person(x)===person(list[0]));
      const options=list.map(x=>{
        const url=new URLSearchParams({split:x.split,arm:x.arm,seed:x.seed,b:x.bucket,i:x.index,
          frame:x.frame,scope:"both",order:x.hits[0]||"012",cmp:"live-peer"});
        const state=`(${x.origin.join(", ").replaceAll("-","−")})`;
        return link("orders.html#"+url,`${same?"":person(x)+" · "}B${x.bucket} · ${state} · ${x.hits[0]||T("仅逐步","Fresh only")}`);
      });
      return `<p><b>${arm(k)} · ${when(f)} ${T("步","steps")}${same?" · "+person(list[0]):""}</b></p><div class="earlyLinks">${options.join("")}</div>`;
    }).join("");
    const noOrder=rescued.some(x=>!x.hits.length)?T("若六序全失败，保留 012。"," If all six orders fail, the link keeps 012."):"";
    const examples=links?`<details id="rescueCases"><summary>${T("查看各组最后仍可挽回的失败","Inspect the last recoverable losses in each arm")}</summary>
      <p>${T("核对 12,000 至 40,000 步的存档。每条链接标出桶号、起点和第一种能着陆的共同顺序。个例的六序表下方列出最少要改的动作。",
        "Across the saved checkpoints from 12,000 to 40,000 steps, each link shows the bucket, launch and first common order that lands. The fewest changes needed appear below the flight’s six-order table.")}${noOrder}</p>${links}</details>`:"";
    html("freshPoint",`<h3>${heading}</h3><p>${caption}</p>`+
      table(heading,fields,[gap(current,when(sel)),gap(data.area,T("学习面积","Learning area"))],0)+
      `<p>${subtitle}</p>`+
      table(subtitle,cols,[a,b].map((k,i)=>[arms[i],pct(ratio(current[k].fresh)),formatted(current[k].recoverable),formatted(current[k].vulnerable)]))+boundary+examples);
    const expanded=fields.concat(...arms.map(k=>[k+T(" 可挽回"," can gain"),k+T(" 可失去"," can lose")]));
    html("freshTable",table(heading,expanded,data.rows.map(row),sel)+
      `<p class="muted">${T("最后两行只改末次起始燃料，保留原桶与重复题位。可挽回、可失去都是组合数，不能直接相减得到五桶等权差。",
        "The last two rows shift initial fuel at the final checkpoint. Buckets and repeated positions stay fixed. Gain and loss counts are unweighted. The gap gives each bucket equal weight.")}</p>`);
  }
  function learning(){
    $("trajectory").hidden=stress;
    if(stress)return;
    const sec=R.secondary;
    const metrics=sec.effects[s.comparison];
    const lines=[a,b].map(k=>sec.curves[k][j].map(x=>x/n));
    const end=20;
    const x=i=>58+656*i/end, y=v=>20+172*(1-v);
    const grid=[0,.25,.5,.75,1].map(v=>`<path d="M58 ${y(v)} H714" stroke="#cfdae5"/><text x="48" y="${y(v)+5}" text-anchor="end">${v*100}%</text>`).join("");
    const periods=[0,5,10,15,20].map(i=>`<text x="${x(i)}" y="217" text-anchor="middle">${i*2}k</text>`).join("");
    const sel=s.frame;
    const points=lines.map((path,k)=>`<polyline points="${path.map((v,i)=>x(i)+","+y(v)).join(" ")}"
      stroke="${k?"#725092":"#087666"}" fill="none" stroke-width="3" ${k?'stroke-dasharray="6 5"':""}/>
      <circle cx="${x(sel)}" cy="${y(path[sel])}" r="${k?3.8:6.5}" fill="${k?"#725092":"#087666"}" stroke="white"/>`).join("");
    text("curveNote",T(`只看 SH 空行与并列共同改变，${order(s.order)} 贯穿 21 个检查点。面积用各相邻两点间的梯形求和并除以 40,000。最差桶先对每位学生取最低值。`,
        `SH only, changing both types with order ${order(s.order)} throughout 21 checkpoints. Trapezoidal area is divided by 40,000. The weakest bucket is taken per student before averaging.`));
    const t=T("训练步数","Training steps");
    html("curve",`<div class="curveChart"><svg viewBox="0 0 755 230" aria-label="${t}" role="img">${grid}${periods}
       <path d="M${x(sel)} 14V195" stroke="#758597" stroke-width="1.5" stroke-dasharray="2 4"/>${points}</svg></div>
      <div class="curveSide"><strong>${t} ${formatted(sel*2000)}</strong>
      ${lines.map((path,k)=>`<div class="line${k}"><span>${arm(k?b:a)}</span><b>${pct(path[sel])}</b></div>`).join("")}
      <p>${T("配对差","Difference")} ${signed(sec.curves[a][j][sel]-sec.curves[b][j][sel])}${unit()}</p>
      <label>${T("检查点","Checkpoint")}<input id="curveSeek" type="range" min="0" max="20" value="${sel}"></label>
      <button data-frame="${sel}">${T("回放这个时点","Replay this checkpoint")}</button></div>`);
    $("curveSeek").addEventListener("change",e=>{
      // Route checkpoint changes through the main selector so the path and chart agree.
      $("frame").value=e.target.value;
      $("frame").dispatchEvent(new Event("change",{bubbles:true}));
      $("curveSeek").focus({preventScroll:true});
    });
    leadCurve(sec,sel);followup();freshHistory(sel);
    const labels={auc:T("学习面积","Area"),worst:T("最差桶","Worst bucket"),
                  before:T(`同伴尾段复用前 ${sec.before_step} 步`,`Before peer reuse, step ${sec.before_step}`),
                  lower:T("燃料 −1","Fuel −1"),higher:T("燃料 +1","Fuel +1")};
    const diag=Object.entries(labels).map(([key,label])=>{
      const entry=metrics[key], r=entry.rows[j], den=entry.denominator;
      return [label,signed(r.delta,den),pp(entry.minimum,den),pp(entry.maximum,den),wt(r.signs)];
    });
    const q=sec.diagnostic;
    html("diagnostics",`<h3>${T("学习与燃料压力","Learning and fuel stress")}</h3>`+table(T("次要诊断","Diagnostics"),[T("次要指标","Secondary measure"),
          s.order+T(" 差值"," gap"),T("六序最小","Minimum"),T("六序最大","Maximum"),wtl],diag)+
      `<p class="muted">${T(`差值单位均为百分点。偏移后燃料限制在 0 到 24，保留原题桶与重复项。每个方向 ${formatted(q[0].slots)} 个题位，依次为减 1、加 1。无解 ${q[0].impossible} / ${q[1].impossible}，未变 ${q[0].clipped} / ${q[1].clipped}，拆分内重复 ${q[0].duplicate_slots} / ${q[1].duplicate_slots}，落入练习池 ${q[0].practice} / ${q[1].practice}。只作压力分析。`,
        `All gaps in pp. Clip launch fuel to 0–24 and retain buckets and multiplicity. Across ${formatted(q[0].slots)} slots per direction (−1 / +1), ${q[0].impossible} / ${q[1].impossible} are impossible, ${q[0].clipped} / ${q[1].clipped} unchanged, ${q[0].duplicate_slots} / ${q[1].duplicate_slots} duplicated and ${q[0].practice} / ${q[1].practice} in practice. Stress diagnostic only.`)}</p>`);
  }

  function sc(){
    const q=D.pressure, lo=R.original["SC-live"].stats, high=R.original["SC-joint"].stats;
    const keys=["h14","h15","both","firm"];
    text("stressNote",T(`SC 独立于 SH。相同的 96 名学生，教师固定 1127，起点为 (14, −4, 8) 和 (15, −4, 8)。这里同时改变空行与并列。每格依次列 1104 与 089 成功人数。`,
        `SC is separate from SH. Teacher 1127, the same 96 students and starts (14, −4, 8) and (15, −4, 8). Both changes apply. Each cell lists counts on 1104 then 089.`));
    const rows=E.ORDERS.map((o,i)=>[order(o),...keys.map(k=>{
      const v=q[k].both.rows[i];return v.a+" / "+v.b;
    })]);
    html("stressResults",table(T("压力组","Stress panel"),[T("顺序","Order"),...keys.map(metric)],rows,j));
    html("stressControl",`<div><h3>${T("只改高度 15 的首步空行","Only a missing first row at height 15")}</h3>
      <p>${T(`只有第一步滑行还有机会着陆。把首步空行的默认推力从 0 改成 1，保留并列和其余步骤。1104 原来的 ${high.h15} 次成功中有 ${high.h15_hit_empty} 次靠空行，只剩 ${high.control}/96。089 仍为 ${lo.control}/96。这项对照只验证局部机制。`,
       `Only coasting preserves reachability at the first step. Change thrust 0 to 1 on a missing first row only and leave all other choices untouched. Of ${high.h15} original successes on 1104, ${high.h15_hit_empty} relied on a missing row, leaving ${high.control}/96. Map 089 stays at ${lo.control}/96. A local control only.`)}</p></div>
      <button data-demo="SC">${T("查看该对照","Open this control")}</button>`);
  }
  function methods(){
    const cov=D.coverage, p=D.practice["live-peer"];
    const main=D.effects["live-peer"].both;
    html("methodText",[
      summary(T("比较范围","Scope"),T(`SH 有 36 个拆分，每组 20 人，每人 355 个起点，覆盖 ${cov.covered}/${cov.available} 个不同起点。同一拆分内，留出起点和练习起点分开。练习途中可能经过留出状态，起点也可跨拆分重复。无新训练。建议仍为 1127 × 089。`,
        `SH has 36 partitions of 20 per arm and 355 starts per student, covering ${cov.covered}/${cov.available} distinct launches. Held-out and practice starts are disjoint within each partition. A practice flight can pass through a held-out state. Starts can recur across partitions. No new training. Retain 1127 × 089.`)),
      summary(T("动作规则","Action choice"),T("顺序贯穿两组、所有学生和所有时刻。空行从合法动作中选，并列只从最大合法动作中选。每步重查新状态。落地速度至少 −1 算着陆，越过高度 40 或 24 步耗尽都失败。",
        "Each order is common across arms, students and steps. On a missing row choose among legal actions. For a tie use only legal maximizers. Query every new state. Touchdown requires velocity ≥ −1. Height above 40 or running out of 24 steps is a failure.")),
      summary(T("共同下界","Simultaneous bounds"),T("主比较固定 089，1127 对同伴课表，同时改两类。整拆分配对有放回重采样 64,000 次，种子 2612271148。六项双侧 Bonferroni 同时区间，名义覆盖 95%，取排序后从零开始第 266 与 63,733 位。有限拆分的近似区间。",
       "The primary comparison is 1127 vs peer under 089, both changes. Draw 64,000 paired samples of whole partitions with replacement, seed 2612271148. Six two-sided Bonferroni percentile intervals with nominal 95% family coverage use zero-based ranks 266 and 63,733. Approximate with 36 partitions.")),
      summary(T("如何判定","Decision"),T(`六个同时下界均为正、每项至少 27 个拆分为正且练习份额匹配才通过。主比较最低下界 ${fmtMain(main.lower)}，练习份额匹配 ${p.matched_splits}/36。次要比较各用独立的六项区间，不合并推断。`,
        `Require six positive lower bounds, at least 27 winning partitions per order and adequate practice balance. The primary minimum lower bound is ${fmtMain(main.lower)} pp. Practice matches in ${p.matched_splits}/36 partitions. Other six-order intervals are separate descriptive families.`))
    ].join(""));
    const exact=R.numerical.rows.map((r,i)=>[r.order,main.rows[i].interval.map(fmtMain).join(" … "),r.endpoints.map(fmtMain).join(" … ")]);
    const gates=Object.entries(D.practice).map(([k,x])=>[k,pct(x.step.mean_tv),pct(x.step.max_gap),pct(x.draw.mean_tv),
      pct(x.draw.max_gap),x.matched_splits+"/36",x.adequate?T("是","Yes"):T("否","No")]);
    html("precision",`<p>${T("精度检查按重复次数计算全部 36³⁶ 个经验重采样序列的边缘分布，取 1/240 与 239/240 分位。它只检查有限次数模拟的误差，判定仍按登记区间。",
      "The precision check counts all 36³⁶ ordered empirical resamples with multiplicity and takes marginal quantiles 1/240 and 239/240. It assesses simulation error only. The registered intervals determine the decision.")}</p>`+
      table("Quantiles",[T("顺序","Order"),T("登记重采样","Registered bootstrap"),T("经验分布精确分位","Exact empirical quantiles")],exact)+
      `<p>${T("练习份额按付费步数和抽题次数分别比较 20 个窗口，平均总变差至多 3%，全程任一桶的份额差至多 1.5 个百分点。1104 上与固定课表的匹配不足，历史同伴对照和固定对照分列。",
        "Compare 20 windows by paid steps and draws. Mean total variation ≤ 3% and each whole-run share gap ≤ 1.5 pp. Practice on 1104 fails against its fixed schedule. The historical peer and fixed controls remain separate.")}</p>`+
      table("Practice",[T("比较","Pair"),T("步数变差","Step TV"),T("步数差","Step gap"),T("抽题变差","Draw TV"),T("抽题差","Draw gap"),T("拆分匹配","Splits"),T("整体匹配","Pooled")],gates)+
      `<p class="muted">${T("live 为 1127 × 089，peer 为同伴，clock 为固定课表，prior 为 1023。joint、shadow、cut 依次为 1104 上的 1127、同伴与固定。","Live is 1127 on 089, peer is the matched schedule, clock is fixed and prior is 1023. Joint, shadow and cut are 1127, peer and fixed on 1104.")}</p>`);
    const files=[
      ["orders.json",T("完整结果","Results JSON")],["orders_effects.csv",T("全部效应","All effects")],
      ["orders_splits.csv",T("拆分原数","Partitions")],["orders_mechanism.csv",T("分歧计数","Flight counts")],
      ["orders_cases.csv",T("所有分歧个例","Changed flights")],["orders_uniform.csv",T("精确概率","Probabilities")],
      ["orders_curves.csv",T("学习曲线","Learning curves")],["orders_diagnostics.csv",T("压力诊断","Diagnostics")],
      ["orders_history.csv",T("各时点机制","Mechanisms by checkpoint")],
      ["orders_random_paths.csv",T("逐步随机个例","Randomization by flight")]
    ];
    const refs=[["../configs/orders.json",T("预登记","Registration")],["../docs/orders-protocol.md",T("协议","Protocol")],
      ["../runs/1142/config.json","SH · 1142"],["../runs/1143/config.json","SC · 1143"],
      ["../runs/1148/replay/index.json",T("重放摘要","Replay receipt")],["../docs/orders-followup.md",T("事后分析","Follow-up design")],
      ["../docs/orders-randomness.md",T("随机方式分解","Randomization identity")],
      ["../docs/orders-mixtures.md",T("整次切换","Deployment mixtures")],
      ["../docs/orders-synchronized.md",T("同一步共用顺序","Shared priorities by step")],
      ["../docs/orders-separated.md",T("空行与并列分设顺序","Separate missing and tie orders")],
      ["../docs/orders-margins.md",T("均值与胜数","Means and win counts")],
      ["../docs/orders-crossing.md",T("早期反转","Early reversal")],
      ["../docs/orders-shortcuts.md",T("最少改动","Fewest overrides")],
      ["../docs/orders-fresh-results.md",T("逐步随机历史","Fresh draws over time")],
      ["../docs/orders-rescues.md",T("失败与可达性","Failed landings")],
      ["../docs/orders-guide.zh-CN.md",T("复核指南","Verification notes (Chinese)")]];
    html("files",`<h3>${T("本地表格与配置","Local data and configuration")}</h3><div>${files.map(([f,x])=>`<a href="${f}" data-export="${f}" download="${f}">${x} ↓</a>`).join("")}</div>
      <p id="saveNote" class="muted" role="status"></p>
      <p><a id="checksums" href="orders_index.json" target="_blank" rel="noopener">${T("打开校验清单","Open checksums")} ↗</a></p>
      <div>${refs.map(([f,x])=>`<a href="${f}">${x}</a>`).join("")}</div>
      <p class="muted">${T("页面内含航迹、结果 JSON 和九张 CSV。导出前核对字节数和 SHA-256。校验清单含本页的摘要，单独保存在报告目录。配置和说明需保留项目目录结构。","The viewer includes flight data, the results JSON and nine CSVs. It checks length and SHA-256 before saving. The separate checksum file covers this page too. Keep the project folders together for the reference links.")}</p>`);
    function fmtMain(x){return pp(x,D.denominator);}
  }
  conclusion();forest();tableSection();deployment();decomposition();OrdersSynchronized(ui);learning();sc();methods();
};

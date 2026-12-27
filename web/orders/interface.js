"use strict";
(() => {
  const $=id=>document.getElementById(id), E=OrdersFlight, scene=OrdersScene;
  const R=JSON.parse($("findings").textContent), P=JSON.parse($("catalogue").textContent);
  const D=R.analysis, parts=P.partitions;
  const s={lang:"zh",panel:"SH",comparison:"live-peer",scope:"both",order:"201",
           arm:"live",split:"SH01",seed:0,pos:0,frame:20,once:false};
  const T=(cn,en)=>s.lang==="en"?en:cn;
  const text=(id,str)=>{$(id).textContent=str;};
  const html=(id,str)=>{$(id).innerHTML=str;};
  const finite=(n)=>{if(!Number.isFinite(n))throw new Error("unavailable result"); return n;};
  const ratio=value=>{
    const [num,den=1]=String(value).split("/").map(Number);
    return finite(num/den);
  };
  const number=(n,places=4)=>finite(n).toFixed(places).replace("-","−");
  const pp=(delta,total=1,p=4)=>`${delta>0?"+":""}${number(delta/total*100,p)}`;
  const pct=(n,total=1,p=4)=>number(n/total*100,p)+"%";
  const unit=()=>T(" 个百分点"," pp");
  const order=o=>o.split("").join("→");
  const ended=id=>({soft:T("着陆","Landed"),crash:T("硬着陆","Crash"),timeout:T("超时","Timeout"),escape:T("越界","Escape")})[id];
  const region=()=>s.panel==="SC";
  const singleStress=()=>region() && (s.comparison==="h14" || s.comparison==="h15");
  const stressMetric=pos=>pos===0?"h14":"h15";
  const pairs=()=>region()?D.pressure:D.effects;
  const members=()=>region()?["joint","live"]:s.comparison.split("-");
  const source=()=>parts[s.split];
  const metric=name=>({h14:T("高度 14 着陆","Landed from 14"),h15:T("高度 15 着陆","Landed from 15"),
                       both:T("同人双题均着陆","Both landings"),firm:T("双题均着陆且首选唯一","Both with unique first choices")})[name];
  const teachers=()=>({live:T("1127 实时","1127 live"),peer:T("同伴课表","Peer schedule"),
                        clock:T("固定课表","Fixed schedule"),prior:T("1023 实时","1023 live")});
  const name=a=>a==="joint"?teachers().live:teachers()[a];
  const fuel=a=>a==="joint"?"1104":"089";
  const arm=a=>`${name(a)} × ${fuel(a)}`;
  const scopes=()=>({both:T("空行与并列","Missing and tied rows"),empty:T("只改空行","Missing rows only"),tie:T("只改并列","Tied rows only")});
  const kind=k=>({empty:T("空行","Missing"),tie:T("并列","Tie"),strict:T("唯一","Unique")})[k];
  const comparisons=()=>region()?Object.fromEntries(["h15","h14","both","firm"].map(k=>[k,metric(k)])):
        {"live-peer":T("1127 对同伴课表 · 089","1127 vs peer · 089"),
         "live-clock":T("1127 对固定课表 · 089","1127 vs fixed schedule · 089"),
         "live-prior":T("1127 对 1023 · 089","1127 vs 1023 · 089"),
         "joint-live":T("1104 对 089 · 教师 1127","1104 vs 089 · Teacher 1127")};
  const context={s,R,D,P,T,$,text,html,region,pairs,members,metric,scopes,kind,order,pct,pp,unit,ratio,number,name,arm,fuel};
  const all=()=>D[s.panel.toLowerCase()];
  const make=(id,entries,current)=>{
    const el=$(id);
    el.replaceChildren(...entries.map(([v,label])=>new Option(label,v)));
    el.value=String(current);
    if(el.selectedIndex<0) throw new Error("selection "+id);
  };
  const icon=(d)=>`<svg width="17" height="17" viewBox="0 0 20 20" aria-hidden="true"><path d="${d}" fill="currentColor"/></svg>`;
  function mark(id,active){$(id).setAttribute("aria-pressed",String(active));}
  function speak(id,b){$(id).title=b; $(id).setAttribute("aria-label",b);}
  function resetLaunch(split) {
    s.split=split; s.seed=source().seeds[0];
    s.pos=region() && s.comparison!=="h14"?1:0;
  }
  function setArm(a) {
    s.arm=a;
    if(!region() && !members().includes(a)){
      s.comparison=a==="joint"?"joint-live":"live-"+a;
    }
  }
  function defaults(panel) {
    s.panel=panel;
    s.comparison=region()?"h15":"live-peer";
    s.order=region()?"102":"201"; s.scope="both"; s.arm=region()?"joint":"live"; s.frame=20;
    resetLaunch(all()[0]);
    find("flip",false);
  }
  function address() {
    const [b,i]=source().starts[s.pos];
    return new URLSearchParams({split:s.split,arm:s.arm,seed:s.seed,b,i,frame:s.frame,
      scope:s.scope,order:s.order,cmp:s.comparison,lang:s.lang,once:Number(s.once)}).toString();
  }
  function updateAddress(){
    try {history.replaceState(null,"","#"+address());} catch { /* Some local viewers restrict history. */ }
  }
  function navigate(hash,keepLanguage=false) {
    const p=new URLSearchParams(hash.split("#").pop());
    const split=p.get("split"), arm=p.get("arm");
    if(!keepLanguage && ["zh","en"].includes(p.get("lang")))s.lang=p.get("lang");
    if(!split && !arm) {defaults("SH");return;}
    const catalog=Object.hasOwn(parts,split)?parts[split]:null;
    if(!catalog||!catalog.arms.includes(arm)) throw new Error("unknown partition or arm");
    for (const key of ["seed","b","i","frame"]) {
      if(!/^\d+$/.test(p.get(key)??""))throw new Error("incomplete location");
    }
    const seed=Number(p.get("seed")), frame=Number(p.get("frame"));
    const pos=catalog.starts.findIndex(([b,i])=>b===Number(p.get("b")) && i===Number(p.get("i")));
    if(pos<0 || !catalog.seeds.includes(seed) || frame>20)throw new Error("unknown launch");
    E.ruleID(p.get("scope"),p.get("order"));
    s.panel=split.slice(0,2);
    const cmp=p.get("cmp");
    s.comparison=Object.hasOwn(comparisons(),cmp)?cmp:region()?stressMetric(pos):"live-peer";
    if(singleStress())s.comparison=stressMetric(pos);
    Object.assign(s,{split,seed,pos,frame,scope:p.get("scope"),order:p.get("order"),once:p.get("once")==="1"});
    setArm(arm);
  }
  function locations(mode) {
    const picks=[], bit=1<<E.ruleID(s.scope,s.order);
    for(const split of all()){
      const a=parts[split];
      for(const [idx,different,flip,missing,later,cancel] of a.events[s.arm]) {
        if(!(({flip,different,missing,tie:different & ~missing,later,cancel})[mode]&bit))continue;
        const seed=a.seeds[Math.floor(idx/a.starts.length)], pos=idx%a.starts.length;
        if(singleStress() && stressMetric(pos)!==s.comparison)continue;
        picks.push({split,seed,pos});
      }
    }
    return picks;
  }
  function find(mode,next=true) {
    const hits=locations(mode);
    if(!hits.length)return false;
    const at=hits.findIndex(r=>r.split===s.split && r.seed===s.seed && r.pos===s.pos);
    const chosen=hits[next?(at+1)%hits.length:0];
    Object.assign(s,chosen,{frame:20});
    return true;
  }
  function showSplit(split) {
    resetLaunch(split);
    const target=locations("flip").find(x=>x.split===split) || locations("different").find(x=>x.split===split);
    if(target)Object.assign(s,target);
    s.frame=20;
  }
  function translate() {
    const lang=s.lang==="en";
    document.documentElement.lang=lang?"en":"zh-CN";
    document.title=T("动作顺序与教师排名","Action priority and teacher ranking")+" · AutoCurriculum";
    for(const e of document.querySelectorAll("[data-en]")){
      if(!e.hasAttribute("data-zh")) e.dataset.zh=e.textContent;
      e.textContent=lang?e.dataset.en:e.dataset.zh;
    }
    for(const e of document.querySelectorAll("[data-aria-en]")){
      if(!e.hasAttribute("data-aria-zh"))e.dataset.ariaZh=e.getAttribute("aria-label");
      e.setAttribute("aria-label",lang?e.dataset.ariaEn:e.dataset.ariaZh);
    }
    mark("en",lang);mark("zh",!lang);mark("SH",!region());mark("SC",region());
  }
  function controls() {
    const a=source();
    text("comparisonTitle",region()?T("压力指标 · 1104 对 089","Stress metric · 1104 vs 089"):T("同条件比较","Matched comparison"));
    make("comparison",Object.entries(comparisons()),s.comparison);
    make("scope",Object.entries(scopes()),s.scope);
    make("order",E.ORDERS.map(x=>[x,order(x)+(x==="012"?T("  原序","  original"):"")]),s.order);
    make("teacher",Object.entries(teachers()).filter(([key])=>!region()||key==="live"),s.arm==="joint"?"live":s.arm);
    make("map",[["089","089"],["1104","1104"]],fuel(s.arm));
    $("map").options[1].disabled=!["live","joint"].includes(s.arm);
    make("split",all().map(x=>[x,x]),s.split);
    make("seed",a.seeds.map(x=>[x,x]),s.seed);
    const bucket=a.starts[s.pos][0];
    make("bucket",[...new Set(a.starts.map(x=>x[0]))].map(x=>[x,"B"+x]),bucket);
    make("origin",a.starts.map(([b,i,h,v,f],k)=>[k,`${h} / ${v} / ${f}   (#${i+1})`,b]).filter(x=>x[2]===bucket),s.pos);
    make("frame",Array.from({length:21},(_,j)=>[j,(j*2000).toLocaleString("en-US")]),s.frame);
    const chips={flip:T("结局改变","Outcome flip"),missing:T("空行分歧","Missing row"),tie:T("并列分歧","Tie"),
                 later:T("后续才改变","Later effect"),cancel:T("后续抵消","Cancellation")};
    html("jumpCases",`<span>${T("下一个末次个例","Next final case")}</span>`+Object.entries(chips).map(([k,v])=>{
      const n=locations(k).length;
      return `<button data-event="${k}" ${n?"":"disabled"}>${v} <small>${n}</small></button>`;
    }).join("")+`<button data-demo="home">${T("主比较实例","Primary example")}</button><button data-demo="SC">${T("单步对照","One-step control")}</button>`);
    const [b,i,h,v,f]=a.starts[s.pos];
    text("caseName",`${arm(s.arm)}　${s.split} · ${s.seed}　(${h}, ${v}, ${f}) · ${(s.frame*2000).toLocaleString("en-US")}${T(" 步"," steps")}`);
    text("lhs",T("原序 ","Original ")+"012");
    $("once").checked=s.once;
    html("previous",icon("M3 3h2v14H3ZM17 3v14L6 10Z"));
    html("next",icon("M15 3h2v14h-2ZM3 3v14l11-7Z"));
    speak("previous",T("后退一步","Previous step"));
    speak("next",T("前进一步","Next step"));
    $("copyFallback").hidden=true;text("message","");
  }

  let cached=null, active=null, shown=null, seq=0, timer=0, tick=0;
  function pause() {
    clearInterval(timer);timer=0;
    scene.settle();
    html("play",icon("M5 2L18 10 5 18Z"));
    speak("play",T("播放两次飞行","Play both flights"));
  }
  function go(t,animate=false) {
    if(!active)return;
    tick=Math.max(0,Math.min(t,shown.max));
    if(tick===shown.max)pause();
    $("scrub").value=tick;
    $("scrub").setAttribute("aria-valuetext",T(`第 ${tick} 步，共 ${shown.max} 步`,`Step ${tick} of ${shown.max}`));
    text("tick",tick+" / "+shown.max);
    $("previous").disabled=!tick;$("next").disabled=tick===shown.max;
    scene.draw(shown.paths,tick,active.first,T,animate);
    const last=""+tick;
    document.querySelectorAll("#traces [data-tick]").forEach(e=>e.setAttribute("aria-current",String(e.dataset.tick===last)));
  }
  function play() {
    if(!active)return;
    if(timer){pause();return;}
    if(tick===shown.max || tick===active.first)go(0);
    html("play",icon("M4 3h4v14H4ZM12 3h4v14h-4Z"));
    speak("play",T("暂停","Pause"));
    timer=setInterval(()=>go(tick+1,true),window.matchMedia("(prefers-reduced-motion: reduce)").matches?1300:860);
  }
  function showPaths() {
    const {original,changed,once,first}=active;
    const alternate=s.once && once?once:changed;
    const paths=[original,alternate];
    shown={paths,max:Math.max(...paths.map(p=>p.moves.length))};
    $("scrub").max=shown.max;
    $("once").disabled=!first;
    $("jump").disabled=!first;
    text("rhs",s.once && once?T("只改一次","One change"):T("重飞 ","Replay ")+s.order);
    for (const [i,p] of paths.entries()){
      const node=$("out"+i);
      node.className=p.terminal==="soft"?"safe":"unsafe";
      node.textContent=ended(p.terminal)+" · "+p.moves.length+T(" 步",p.moves.length===1?" step":" steps");
    }
    if(first){
      const a=original.moves[first-1],b=alternate.moves[first-1];
      const when=alternate.lost===null?T("仍可着陆","Lands"):
        T(`第 ${alternate.lost} 步失去着陆机会`,`No landing possible after step ${alternate.lost}`);
      text("why",T(`第 ${first} 步 · ${kind(a.evidence)} · 推力 ${a.action} → ${b.action}。${when}。`,
                   `Step ${first} · ${kind(a.evidence)} · Thrust ${a.action} → ${b.action}. ${when}.`));
    }else{
      text("why",T("全程动作相同，两次飞行的结局一致。","No change in actions or outcome on this flight."));
    }
    traceRows(paths,first);
    go(first || 0);
  }
  function traceRows(paths,first) {
    text("traceHint",T("第 1 步从起点开始。掩码按推力 0、1、2 分别计 1、2、4，再将它们相加。空行表示该时点没有这条记录。可着陆动作由物理模型事后计算。表格点行可定位。",
                       "Step 1 starts at launch. Thrusts 0, 1 and 2 contribute 1, 2 and 4 to the mask. A missing row has no record at this checkpoint. Reachability is checked after flight. Select a step to locate it."));
    const heads=[T("步","Step"),T("剩余","Left"),T("高度 / 速度 / 燃料","H / V / F"),T("合法","Legal"),T("掩码","Mask"),T("候选","Choices"),T("可着陆","Viable"),T("推力","Thrust"),T("动作后","After")];
    html("traces",paths.map((p,j)=>{
      const rows=p.moves.map(m=>{
        const cells=[m.left,m.state.join(" / "),m.legal.join(" "),kind(m.evidence)+" "+(m.mask||"∅"),m.eligible.join(" "),m.viable.join(" ")||"∅",`<b>${m.action}</b>`,
                     m.after.join(" / ")+(m.end?" · "+ended(m.end):"")];
        return `<tr data-tick="${m.tick}" class="${m.tick===first?"contrast":""} ${m.tick===p.lost?"unreachable":""}">
          <th scope="row"><button data-go="${m.tick}">${m.tick}</button></th>${cells.map(x=>`<td>${x}</td>`).join("")}</tr>`;
      }).join("");
      const decision=p.lost?T(`第 ${p.lost} 步后不再可达`,`Unreachable after step ${p.lost}`):T("完成着陆","Landed");
      return `<h4>${$(j?"rhs":"lhs").textContent} · ${decision}</h4><div class="scroll" tabindex="0"><table>
        <thead><tr>${heads.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
    }).join(""));
  }
  const totalPaths=6n**24n;
  function chance(x){
    if(x>0n && x*200000n<totalPaths)return T("低于 0.001%","Below 0.001%");
    if(x<totalPaths && (totalPaths-x)*200000n<totalPaths)return T("高于 99.999%","Above 99.999%");
    return pct(Number(x)/Number(totalPaths),1,3);
  }
  function outcomeGrid(read,start) {
    const rows=E.outcomes(read,start);
    if(rows[0].both!==active.original.terminal ||
       rows.find(x=>x.order===s.order)[s.scope]!==active.changed.terminal)
      throw new Error("intervention cells do not match the replay");
    active.outcomes=rows;
    const title=T("选择结局，用相应的规则重飞。每一格都从当前起点出发，按整段航程计算。",
                  "Select an outcome to replay that rule. Each cell uses this start for the entire flight.");
    const heads=[T("顺序","Order"),T("只改空行","Missing only"),T("只改并列","Ties only"),
                 T("两类都改","Both"),T("交互","Interaction")];
    const body=rows.map(row=>{
      const cells=E.SCOPES.map(scope=>{
        const current=row.order===s.order && s.scope===scope, result=ended(row[scope]);
        const label=order(row.order)+" · "+scopes()[scope]+" · "+result;
        return `<td><button data-cell="${scope}" data-priority="${row.order}" aria-label="${label}" aria-pressed="${current}" class="${row[scope]==="soft"?"win":"loss"}">${result}</button></td>`;
      });
      return `<tr><th scope="row">${order(row.order)}</th>${cells.join("")}<td>${row.interaction>0?"+":""}${number(row.interaction,0)}</td></tr>`;
    });
    const note=T("这里的交互按单次着陆计 1，其他结局计 0。计算方法是两类都改 − 只改空行 − 只改并列 + 原序。这一格用来识别重叠和抵消，不代表全组的百分点变化。",
      "For this flight a landing counts as 1 and any other outcome as 0. Interaction equals both − missing only − ties only + original. This shows overlap or cancellation on a single launch, in binary outcome units.");
    const byScope=E.SCOPES.map(scope=>({scope,freshNumerator:E.probability(read,start,scope).toString(),
      wholeHits:rows.filter(x=>x[scope]==="soft").length}));
    const both=byScope.find(x=>x.scope==="both");
    active.uniform={freshNumerator:both.freshNumerator,freshDenominator:totalPaths.toString(),wholeHits:both.wholeHits,orders:6,byScope};
    const hit=active.original.terminal==="soft";
    const alternative=E.eligibleWitness(read,start,!hit);
    const p=BigInt(both.freshNumerator);
    if((alternative!==null)!==(hit?p<totalPaths:p>0n) || alternative?.length===0)
      throw new Error("inconsistent fresh witness");
    active.uniform.opposite=alternative;
    const outcome=hit?T("转为失败","change a landing into a loss"):T("转为着陆","rescue a landing");
    const proof=alternative?
      T(`允许每步在合法候选中重选，最少改 ${alternative.length} 步就能${outcome}。其余步骤用 012。这个例子可能需要不同的优先顺序。`,
        `With a fresh eligible choice at each step, ${alternative.length} ${alternative.length===1?"change can":"changes can"} ${outcome}. This is the minimum. Use 012 elsewhere. The choices may require different priorities.`):
      hit?T("只要选择仍在允许集合内，原序的这次着陆就不会变成失败。","Every permitted choice sequence preserves this landing."):
          T("逐步重选也无法挽回这次失败。空行可选全部合法动作，并列只可选并列最大动作中的一个。","No permitted sequence rescues this failure. Missing rows allow all affordable thrusts. Ties allow maximizing actions only.");
    const rowsUsed=(alternative||[]).map(([tick,state,m,base,action])=>
      `<li>${T("第 "+tick+" 步","Step "+tick)}　(${state.join(", ")})　${m?T("并列","Tie")+" "+m:T("空行","Missing")}　<b>${base} → ${action}</b></li>`).join("");
    let atLoss="";
    if(!hit){
      const m=active.original.moves[active.original.lost-1];
      const usable=m.eligible.filter(x=>m.viable.includes(x));
      atLoss=T(`原序在第 ${m.tick} 步失去着陆机会。物理上可保留机会的推力为 {${m.viable.join(", ")}}，其中策略允许的为 ${usable.length?"{"+usable.join(", ")+"}":"空集"}。`,
        `The 012 flight first loses physical reachability on step ${m.tick}. Thrusts {${m.viable.join(", ")}} preserve a physical path. The policy allows ${usable.length?"{"+usable.join(", ")+"}":"none of them"}.`);
    }
    const foot=(label,fmt)=>`<tr><th scope="row">${label}</th>${byScope.map(x=>`<td>${fmt(x)}</td>`).join("")}<td>—</td></tr>`;
    const rates=foot(T("整次抽取","Whole-order draw"),x=>pct(x.wholeHits,6,3))+
      foot(T("逐步抽取","Fresh each step"),x=>chance(BigInt(x.freshNumerator)));
    const rule=T("末两行是这个起点的着陆概率。每列只在该列指定的行上改变选择，其余行始终用 012。",
      "The last two rows give landing probabilities on this launch. Each column changes just the indicated decisions. Other choices stay at 012.");
    html("outcomeGrid",`<p>${title}</p><div class="scroll"><table><thead><tr>${heads.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead><tbody>${body.join("")}</tbody><tfoot>${rates}</tfoot></table></div><p class="muted">${note} ${rule}</p>
      <h4>${T("空行和并列都能重选，能改变原序成败吗？","Can a fresh draw on missing rows and ties change the 012 result?")}</h4>
      <p id="eligibleProof">${atLoss} ${proof}</p>${rowsUsed?`<ul id="eligiblePath">${rowsUsed}</ul>`:""}`);
    return rows;
  }
  function prefixDetail(read){
    active.prefixes=E.prefixes(read,active);
    $("prefixes").hidden=active.prefixes.length===0;
    if(!active.prefixes.length){$("prefixDetail").replaceChildren();return;}
    const intro=T("每行沿新规则飞到该步，下一步起按 012 重新查表。只列在新状态上与 012 选择不同的步骤。点步数查看全程新规则下的位置。",
      "Follow the new rule through each listed step, then use 012 from the resulting state. Only decisions that differ from 012 on that state appear. Select a step to see it on the full replay.");
    const columns=[T("步数","Step"),T("当时状态","State"),T("行与掩码","Row and mask"),T("012 → 新推力","012 → new thrust"),T("随后恢复 012","Resume 012"),T("着陆变化","Landing change")];
    const body=active.prefixes.map(x=>{
      const label=x.mask?T("并列 ","Tie ")+x.mask:T("空行","Missing");
      const outcome=x.difference===1?T("转为成功","Gain"):x.difference===-1?T("转为失败","Loss"):T("不变","Same");
      const style=x.difference===1?"pos":x.difference===-1?"neg":"neutral";
      return `<tr><th scope="row"><button data-prefix="${x.tick}">${x.tick}</button></th><td>(${x.state.join(", ")})</td>
        <td>${label}</td><td>${x.base} → ${x.action}</td><td>${ended(x.terminal)}</td><td class="${style}">${outcome}</td></tr>`;
    });
    const base=T("变化相对上一行，第一行与全程 012 比较。","Changes compare adjacent rows. The first row compares with 012 throughout.");
    html("prefixDetail",`<p>${intro}</p><div class="scroll" tabindex="0"><table><thead><tr>${columns.map(c=>`<th scope="col">${c}</th>`).join("")}</tr></thead>
      <tbody>${body.join("")}</tbody></table></div><p class="muted">${base}</p>`);
  }
  function details(read,start) {
    prefixDetail(read);
    const {first,original,changed,once}=active;
    outcomeGrid(read,start);
    const u=BigInt(active.uniform.freshNumerator),k=active.uniform.wholeHits;
    const bits=first?original.moves[first-1]:null;
    const local=first?T(`两次飞行在第 ${first} 步首次选了不同动作。`,`Priorities first differ at step ${first}.`):"";
    const explanation=first?T(`${local}当时状态为 (${bits.state.join(", ")})，剩 ${bits.left} 步，合法动作 {${bits.legal.join(", ")}}。${kind(bits.evidence)}${bits.mask?"，掩码 "+bits.mask:"，无存档行"}。只改这一步再恢复 012，结果为${ended(once.terminal)}。全程用所选规则则为${ended(changed.terminal)}。`,
        `${local} State (${bits.state.join(", ")}), ${bits.left} ${bits.left===1?"step":"steps"} remaining, legal actions {${bits.legal.join(", ")}}. ${kind(bits.evidence)}${bits.mask?", mask "+bits.mask:" row"}. Changing only that decision yields ${ended(once.terminal)}. Whole rule yields ${ended(changed.terminal)}.`):
        original.moves.every(m=>m.evidence==="strict")?
          T("全程首选唯一。这是一条负对照，改变优先级也不会改变动作。","Every choice is unique. This is a negative control."):
          T("两条路径相同。没有发生会改变动作的优先级分歧。","The two priorities yield the same actions on this path.");
    const pc=chance(u);
    const freshness=T(`这个起点同时处理空行与并列时，每步独立随机的着陆概率为 ${pc}。整次等概率选择一条规则，六种中有 ${k} 种能着陆。`,
              `At this launch, with both kinds of choice varied, fresh draws yield ${pc} landing probability. A whole-flight draw lands in ${k} of 6 orders.`);
    const frame=s.frame<20 ? `<p class="warning">${T("此处是早期检查点的个例。六种规则的主图仍是末次 40,000 步。","This flight uses an earlier frame. The main comparison stays at 40,000 training steps.")}</p>`:"";
    const at=bits||original.moves[0], physical=E.continuations(at.state,at.left);
    if(physical.actions.join()!==at.viable.join())throw new Error("inconsistent reachability");
    active.continuations={tick:at.tick,...physical};
    const seq=physical.counts.map((v,j)=>`${j} → ${v.toLocaleString("en-US")}`).join("　  ");
    const label=first?T("首次分歧前","At the first divergence"):T("起点处","At launch");
    const explanation2=T(`${label}，按下一步推力列出物理上可着陆的动作序列数。${seq}。这里枚举所有合法后续，学生仍只读取冻结策略。`,
       `${label}, the number of physically safe sequences for each next thrust is ${seq}. This diagnostic considers all legal continuations. The student still consults only the frozen policy.`);
    let witness="";
    active.minimum=[];
    if((original.terminal==="soft")!==(changed.terminal==="soft")){
      const picks=E.minimum(read,start,s.scope,s.order,changed.terminal==="soft");
      if(!picks?.length || picks[0][0]<first)throw new Error("unavailable flip witness");
      active.minimum=picks;
      const list=picks.map(([t,a])=>T(`第 ${t} 步用推力 ${a}`,`thrust ${a} on step ${t}`)).join(T("、",", "));
      witness=`<p id="witness">${T(`改变成败最少需切换 ${picks.length} 次。${list}，其余步骤重新按 012 查表。`,
        `Flipping the result takes at least ${picks.length} ${picks.length===1?"action change":"action changes"}. Use ${list}. Follow 012 at every other step.`)}</p>`;
    }
    html("caseDetail",frame+`<p>${explanation}</p>${witness}<p class="muted" id="physicalWays">${explanation2}</p><p class="muted">${freshness}</p>`);
  }
  function oneStudent(slate,index){
    const metricKey=region()?s.comparison:"landing", rows=[], arms=members();
    for(const k of arms){
      const table=cached.rows[2*slate.arms.indexOf(k)+index%2];
      const read=E.policy(table,E.fuelKey(P.fuel[k==="joint"?"joint":"live"]),s.frame);
      const base=E.scoreStudent(read,slate.starts,"both","012",metricKey,s.pos);
      const test=E.scoreStudent(read,slate.starts,s.scope,s.order,metricKey,s.pos);
      if(k===s.arm && (base.current!==active.original.terminal || test.current!==active.changed.terminal))
        throw new Error("paired outcome mismatch");
      rows.push({arm:k,base,test});
    }
    const delta=side=>rows[0][side].score-rows[1][side].score;
    const weight=rows[0].base.scale;
    const field=region()?metric(metricKey):T("355 题五桶等权","355 starts, five equal buckets");
    const labels=[T("配置","Arm"),T("本题 012","This launch, 012"),T("本题 ","This launch, ")+s.order,
        T("个人 012","Student, 012"),T("个人 ","Student, ")+s.order];
    const tally=x=>region()?String(x.score):pct(x.score,x.scale);
    const body=rows.map(r=>`<tr><th scope="row">${arm(r.arm)}</th><td>${ended(r.base.current)}</td><td>${ended(r.test.current)}</td>
       <td>${tally(r.base)}</td><td>${tally(r.test)}</td></tr>`).join("");
    const diff=side=>region()?String(delta(side)):pp(delta(side),weight)+unit();
    const note=T(`${s.split} · ${s.seed}，${field}。个人配对差按上行减下行，从 ${diff("base")} 变为 ${diff("test")}。`,
       `${s.split} · ${s.seed}. ${field}. The upper row minus the lower changes from ${diff("base")} to ${diff("test")}.`);
    const other=arms.find(k=>k!==s.arm);
    // For this launch alone the whole-order change can cancel between arms.
    // Do not substitute a two-start stress score or the first-change animation.
    const short=k=>arms.includes("joint")?fuel(k):name(k);
    const state=side=>{
      const landed=rows.filter(r=>r[side].current==="soft");
      if(!landed.length)return T("两组都失败","Neither lands");
      if(landed.length===2)return T("两组都着陆","Both land");
      const k=short(landed[0].arm);
      return T(`仅 ${k} 着陆`,`${k} alone lands`);
    };
    const line=T(`本题全程 · 012 → ${s.order}`,`This launch · Full 012 → ${s.order}`);
    const change=state("base")===state("test")?T(`${state("base")}，结果不变`,`${state("base")}, unchanged`):
        `${state("base")} → ${state("test")}`;
    html("pairLine",`<div><span>${line}</span><strong>${change}</strong></div>
      <button type="button" data-partner="${other}">${T("查看","View")} ${short(other)} ↔</button>`);
    html("pairedDetail",`<p>${note}</p><div class="scroll" tabindex="0">
       <table><thead><tr>${labels.map(t=>`<th scope="col">${t}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table>
       </div><p class="muted">${T("这里用整个航程的共同规则。只改首次分歧的开关仅控制动画。切换配置保留学生、起点和检查点。",
       "Both rows use whole-flight priorities. The first-change switch affects playback only. Switching arms keeps the student, launch and checkpoint.")}</p>
       <button data-partner="${other}">${T("查看","View")} ${arm(other)} →</button>`);
    return {metric:metricKey,comparison:s.comparison,rows};
  }
  function clearFlight(){
    scene.clear();
    $("prefixes").hidden=true;
    for(const id of ["traces","traceHint","caseDetail","prefixDetail","outcomeGrid","pairedDetail","pairLine","why","out0","out1","rhs"])
      $(id).replaceChildren();
    for(const id of ["out0","out1"])$(id).className="";
    tick=0;
    $("scrub").value=0;
    text("tick","—");
  }
  async function loadCase() {
    pause();active=null;shown=null;
    const ticket=++seq;
    const scope=s.scope, o=s.order;
    for(const id of ["jump","play","previous","next","once","scrub","download"])$(id).disabled=true;
    $("unknown").hidden=true;$("viewer").setAttribute("aria-busy","true");
    try {
      const slate=source(), index=slate.seeds.indexOf(s.seed);
      const group=Math.floor(index/2), packet=slate.packets[group];
      if(!cached || cached.packet!==packet) {
        clearFlight();
        text("why",T("正在核对所选学生的策略…","Checking the selected policy…"));
        await E.authenticate(packet);
        if(ticket!==seq)return;
        const rows=E.decode(packet.data,2*slate.arms.length);
        cached={packet,rows};
      }
      const rows=cached.rows[2*slate.arms.indexOf(s.arm)+index%2];
      const spec=P.fuel[s.arm==="joint"?"joint":"live"];
      const read=E.policy(rows,E.fuelKey(spec),s.frame);
      const start=slate.starts[s.pos].slice(2);
      active=E.compare(read,start,scope,o);
      active.paired=oneStudent(slate,index);
      if(!active.first && s.once){s.once=false;$("once").checked=false;updateAddress();}
      if(s.frame===20){
        const id=index*slate.starts.length+s.pos;
        const event=slate.events[s.arm].find(x=>x[0]===id);
        const bit=1<<E.ruleID(scope,o);
        const changed=Boolean((event?.[1]||0)&bit);
        const flipped=Boolean((event?.[2]||0)&bit);
        if(changed!==!!active.first || flipped!==((active.original.terminal==="soft")!==(active.changed.terminal==="soft"))){
          throw new Error("index and flight disagree");
        }
      }
      for(const id of ["play","scrub","download"])$(id).disabled=false;
      showPaths();
      details(read,start);
    }catch(err){
      if(ticket===seq){active=null;cacheError(err);}
    }finally{
      if(ticket===seq)$("viewer").setAttribute("aria-busy","false");
    }
  }
  function cacheError(err) {
    cached=null;clearFlight();
    for(const id of ["jump","play","previous","next","once","scrub","download"])$(id).disabled=true;
    $("unknown").hidden=false;
    text("unknown",T("这条航迹未知。无法完整验证策略，未代入默认动作。请检查文件或使用支持本地 SHA-256 的浏览器。","Unknown flight. Policy verification failed. No fallback action was used. Check the file or use a browser with local SHA-256 support.")+" ["+err.message+"]");
  }

  function render(restoreFocus="") {
    translate();controls();OrdersEvidence(context);updateAddress();loadCase();
    if(restoreFocus) document.querySelector(restoreFocus)?.focus({preventScroll:true});
  }
  function scroll(id) {
    $(id)?.scrollIntoView({block:"start",behavior:"instant"});
  }
  function downloadBlob(blob,name) {
    const href=URL.createObjectURL(blob), a=document.createElement("a");
    a.href=href;a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(href),1000);
  }
  async function exportFile(name) {
    text("saveNote",T("核验中…","Verifying…"));
    try{
      const item=JSON.parse($("attachments").textContent)[name];
      if(!/^orders(?:_[a-z_]+\.csv|\.json)$/.test(name)||!Number.isSafeInteger(item?.bytes)||
         item.bytes<1||item.bytes>40000000||item.deflate.length>54000000)throw Error();
      const packed=Uint8Array.from(atob(item.deflate),x=>x.charCodeAt(0));
      const reader=new Blob([packed]).stream().pipeThrough(new DecompressionStream("deflate")).getReader();
      let used=0;
      const bytes=new Uint8Array(item.bytes);
      while(true){
        const {value,done}=await reader.read();
        if(done)break;
        if(used+value.length>bytes.length){await reader.cancel();throw Error();}
        bytes.set(value,used);used+=value.length;
      }
      const digest=await crypto.subtle.digest("SHA-256",bytes);
      const sha=Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,"0")).join("");
      if(used!==item.bytes||sha!==item.sha256)throw Error();
      const type=name.endsWith(".csv")?"text/csv;charset=utf-8":"application/json";
      downloadBlob(new Blob([bytes],{type}),name);
      text("saveNote",T(`已核对 ${name}，共 ${used} 字节。`,`Verified ${name} (${used} bytes).`));
    }catch{
      text("saveNote",T("无法核验内嵌文件，已停止导出。请用校验清单核对报告目录中的同名文件。",
                        "Could not verify the embedded data. Download stopped. Check the local file against the separate checksums."));
    }
  }
  function save() {
    if(!active)return;
    const [b,i,...origin]=source().starts[s.pos];
    const record={source:R.digest,location:"orders.html#"+address(),split:s.split,arm:s.arm,
                  seed:s.seed,origin,bucket:b,index:i,steps:s.frame*2000,scope:s.scope,order:s.order,...active};
    downloadBlob(new Blob([JSON.stringify(record,null,2)+"\n"],{type:"application/json"}),
                 `${s.split}-${s.seed}-${s.arm}-${s.order}.json`);
  }
  async function copy() {
    const href=location.href.split("#")[0]+"#"+address();
    try {
      await navigator.clipboard.writeText(href);
      text("message",T("已复制本机链接。","Link for this computer copied."));
    }catch {
      const input=$("copyFallback");input.hidden=false;input.value=href;input.select();
      text("message",T("请复制下方本机链接。","Copy the local link below."));
    }
  }
  function chooseControl() {
    const q=R.catalogue.examples["SC-joint-empty-102-empty-control"];
    if(!q)throw new Error("missing first-step SC control");
    navigate(q,true);
    s.once=true;
  }
  function fromLink(key) {
    $("fatal").hidden=true;
    try {navigate(key,true);}
    catch {defaults("SH");warnLink();}
  }
  function warnLink(){
    $("fatal").hidden=false;
    text("fatal",T("链接未能定位到存档。已显示主比较实例。","The link did not match a saved case. Showing the primary example."));
  }
  document.addEventListener("change",event=>{
    const el=event.target,v=el.value;
    if(el.id==="once"){
      s.once=el.checked;pause();updateAddress();showPaths();return;
    }
    if(el.tagName!=="SELECT")return;
    s.once=false;
    switch(el.id) {
      case "comparison":
        s.comparison=v;
        if(!members().includes(s.arm))s.arm=members()[0];
        if(region() && (v==="h14"||v==="h15"))s.pos=v==="h14"?0:1;
        break;
      case "scope":s.scope=v;break;
      case "order":s.order=v;break;
      case "teacher":setArm(v);break;
      case "map":setArm(v==="1104"?"joint":"live");break;
      case "split":resetLaunch(v);break;
      case "seed":s.seed=Number(v);break;
      case "bucket":s.pos=source().starts.findIndex(a=>a[0]===Number(v));break;
      case "origin":s.pos=Number(v);break;
      case "frame":s.frame=Number(v);break;
      default:return;
    }
    if(singleStress())s.comparison=stressMetric(s.pos);
    render();
  });
  document.addEventListener("click",event=>{
    const el=event.target.closest("button,a,[data-tick]");
    if(!el)return;
    const d=el.dataset;
    if(d.export){event.preventDefault();exportFile(d.export);return;}
    if(d.to){
      event.preventDefault();scroll(d.to);
      const target=$(d.to);
      if(target){
        target.tabIndex=-1;
        target.focus({preventScroll:true});
      }
      return;
    }
    if(d.go || d.tick){pause();go(Number(d.go||d.tick));scroll("viewer");return;}
    if(d.prefix && active){
      pause();
      if(s.once){s.once=false;$("once").checked=false;updateAddress();showPaths();}
      go(Number(d.prefix));scroll("viewer");$("scrub").focus({preventScroll:true});return;
    }
    if(d.cell){
      s.scope=d.cell;s.order=d.priority;s.once=false;render();scroll("viewer");$("play").focus({preventScroll:true});return;
    }
    if(d.order){
      s.once=false;s.order=d.order;render(`#forest [data-order="${d.order}"]`);return;
    }
    if(d.split){showSplit(d.split);s.once=false;render();scroll("viewer");return;}
    if(d.partner){setArm(d.partner);s.once=false;render();scroll("viewer");return;}
    if(d.frame){
      s.frame=Number(d.frame);s.once=false;
      const here=el.id==="lastRescue";
      render(here?"#lastRescue":"");scroll(here?"freshStudy":"viewer");return;
    }
    if(d.event){
      if(find(d.event)){
        s.once=false;render(`[data-event="${d.event}"]`);scroll("viewer");
      }
      return;
    }
    if(d.case){
      event.preventDefault();
      const overlap=!!el.closest("#interactionCases");
      fromLink(d.case);render();
      if(overlap)$("caseOutcomes").open=true;
      scroll("viewer");return;
    }
    if(d.demo){
      s.once=false;
      if(d.demo==="home")defaults("SH");else chooseControl();
      render();scroll("lab");return;
    }
    switch(el.id) {
      case "earlyStep":
        s.frame=3;s.order="210";s.scope="both";s.once=false;render("#curveSeek");scroll("trajectory");break;
      case "zh":case "en":s.lang=el.id;render();break;
      case "SC":case "SH":
        if(s.panel!==el.id){s.once=false;defaults(el.id);render();}break;
      case "play":play();break;
      case "previous":pause();go(tick-1);break;
      case "next":pause();go(tick+1);break;
      case "jump":pause();go(active?.first||0);break;
      case "download":save();break;
      case "permalink":copy();break;
    }
  });
  $("scrub").addEventListener("input",()=>{pause();go(Number($("scrub").value));});
  window.addEventListener("hashchange",()=>{
    if(location.hash.includes("split=") && location.hash.slice(1)!==address()){
      fromLink(location.hash);render();
    }
  });
  document.addEventListener("visibilitychange",()=>{if(document.hidden)pause();});
  if("ResizeObserver" in window)new ResizeObserver(()=>scene.refresh()).observe($("sky"));
  else window.addEventListener("resize",scene.refresh);
  if(new URLSearchParams(location.search).get("lang")==="en") s.lang="en";
  try {navigate(location.hash);}catch {defaults("SH");warnLink();}
  render();
})();

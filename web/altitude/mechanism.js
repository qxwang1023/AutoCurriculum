/* Denominators matter. Raw flights, a fractional account of failures and earliest exhaustion
   per position answer three different questions. Keep the labels visible with every table. */
function altitudeMechanism(ctx) {
  "use strict";
  const {ui:u,panel,cohort,state:s,change,settings} = ctx;
  const {t,id,labels,arm,arms,name,n,pct,pp,div,span,p,b,h3,tag,heading,tabs,select,table,disclosure} = u;
  const band = panel.bands[s.band], account=band.accounts;
  const d=account.denominator, full=account.mass_denominator, places=account.positions;
  const rowLabel=t("类别","Class");
  const pointLabel=t("对差值贡献（点）","Gap contribution (pp)");
  const rate=(units,den=full)=>pct(units,den,5);
  const contrast=(value,den=full)=>span(u.sign(value),pp(value,den,6));
  const controls=tabs("loss-band",t("归因范围","Loss analysis band"),labels.map(k=>[k,name(k)]),
    s.band,v=>change({band:v}));

  function paired() {
    const counts=account.paired;
    const columns=[rowLabel,t("人题数","Positions"),t("五桶加权占比","Weighted share"),pointLabel];
    const summary=["both","live_only","peer_only","neither"].map(k=>{
      const row=counts[k];
      return [name(k),n(row.n),rate(row.weight,d),contrast(row.live_weight-row.peer_weight,d)];
    });
    const common=counts.neither;
    const extra=t("其中两臂在所有顺序下都失败的有 ","Within the neither group, both missed all six orders on ");
    const text=t("两臂均未全成的位置保留在分母里，对两臂差值的净贡献为零。",
      "Positions where neither passes remain in the denominator and contribute zero to the gap. ");
    return div("paired-summary",h3(t("同一人、同一起点","One student and one launch")),
      table(t("成败配对","Paired all-six outcomes"),columns,summary),
      p("note",text,extra,b(n(common.both_zero)),t(" 个位置，"," positions, "),
        t("五桶加权占全部位置的 ","equivalent to "),b(rate(common.both_zero_weight,d)),
        t("。"," of the full weighted panel.")));
  }

  function spectrum() {
    const title=t("一题在六种顺序里成功几次？","How many of the six priorities succeed?");
    const summaries=arms.map(side=>{
      const bins=Array.from({length:7},()=>[0,0]);
      const masks=account.arms[side].masks;
      if (masks.length!==64) throw new Error("order masks");
      for (const [bits,[count,weight]] of masks.entries()) {
        let k=0;
        for (let j=0;j<6;j++) k+=(bits>>j)&1;
        bins[k][0]+=count;
        bins[k][1]+=weight;
      }
      const mean=bins.reduce((sum,pair,k)=>sum+k*pair[1],0);
      const mixed=bins.slice(1,6).reduce((sum,pair,i)=>sum+(i+1)*pair[1],0);
      if (bins.reduce((sum,x)=>sum+x[0],0)!==places || bins.reduce((sum,x)=>sum+x[1],0)!==d
          || !Number.isSafeInteger(6*d) || mean!==Object.values(band.orders).reduce((a,r)=>a+r[side],0)
          || mean-mixed!==6*band.overall[side]) throw new Error("order accounting");
      return {bins,mean,mixed,all:6*band.overall[side]};
    });
    const [live,peer]=summaries;
    const rows=live.bins.map(([count,w],k)=>{
      const [other,z]=peer.bins[k];
      return [String(k),n(count),rate(w,d),n(other),rate(z,d),contrast(w-z,d)];
    });
    const part=(key,label)=>[label,rate(live[key],6*d),rate(peer[key],6*d),contrast(live[key]-peer[key],6*d)];
    const accounting=t("从六序平均到六序全成","From average success to all-six success");
    return disclosure("priority-counts",title,
      p("note",t("按同一学生和起点计数。0 表示六次全败，1 至 5 表示顺序不同会改变成败，6 表示全成。每臂的七类占比加起来是 100%。",
        "Count each student and start once per arm. Zero means six failures, 1 to 5 means the outcome depends on priority and 6 means all six succeed. Each arm sums to 100%.")),
      table(title,[t("成功次数","Successes"),t("实时人题数","Live count"),t("实时占比","Live share"),
        t("同伴人题数","Peer count"),t("同伴占比","Peer share"),t("占比差（点）","Share gap (pp)")],rows),
      h3(accounting),
      table(accounting,[t("计法","Measure"),arm("live"),arm("peer"),t("差值（点）","Gap (pp)")],[
        part("mean",t("六序平均","Average over priorities")),
        part("mixed",t("其中部分成功的贡献","Contribution from 1 to 5")),
        part("all",t("六序全成","All six"))
      ]),
      p("note",t("举例说，成功四次时，该位置在平均值里贡献 4/6，在全成率里贡献 0。第一行减第二行得到第三行。三行使用相同的五桶权重。",
        "For example, four successful orders contribute 4/6 to the average and zero to the all-six rate. Subtract row two from row one to get row three. All three use the same bucket weights.")));
  }

  function totals() {
    const rows=arms.map(side=>{
      const a=account.arms[side];
      const loss=a.failed.weighted_units;
      if (a.weighted_success*account.unit+loss!==full) throw new Error("mass");
      return [arm(side),n(a.success),n(a.failed_positions),n(a.failed.flights),
        rate(a.weighted_success,d),rate(loss)];
    });
    return div("totals",h3(t("全分母核对","Accounting for all positions")),
      table(t("全成和未全成","Passes and failures"),[t("课表","Arm"),t("全成位置","Passes"),
        t("未全成位置","Misses"),t("失败飞行","Failed flights"),t("加权全成","Weighted pass"),
        t("加权未全成","Weighted miss")],rows),
      p("note",t("每臂 ","Per arm, "),b(n(places)),t(" 个人题位置和 "," positions and "),b(n(6*places)),
        t(" 条飞行。每条失败飞行只记一次首失。"," flights. A failed flight has one first loss.")));
  }

  function tableOfLosses(info,caption,describe) {
    const rows=Object.entries(info).sort(([a],[b])=>a.localeCompare(b,"en",{numeric:true})).map(([k,row])=>
      [describe(k),n(row.live.flights),n(row.peer.flights),rate(row.live.weighted_units),
        rate(row.peer.weighted_units),contrast(row.net_units)]);
    const totals=Object.values(info).reduce((v,r)=>v+r.net_units,0);
    if (totals!==account.delta*account.unit) throw new Error("loss attribution");
    const failures=arms.map(k=>account.arms[k].failed);
    rows.push({cls:"emphasis",cells:[t("合计","Total"),...failures.map(f=>n(f.flights)),
      ...failures.map(f=>rate(f.weighted_units)),contrast(totals)]});
    return table(caption,[rowLabel,t("实时失败飞行","Live flights lost"),t("同伴失败飞行","Peer flights lost"),
      t("实时损失占比","Live loss share"),t("同伴损失占比","Peer loss share"),pointLabel],rows,"loss-table");
  }

  function ledger() {
    const fields=settings.values.partition;
    const input=select("partition",t("按什么划分","Break down by"),
      fields.map(k=>[k,name(k)]),s.partition,key=>change({partition:key}));
    const title=t("每个未全成位置只计一次","Each missed position counts once");
    const explain=t("某一人题位置有 k 个失败顺序，就把这一次损失等分给它们。每个顺序分得 60/k 个单位，乘上该桶权重后除以完整分母。同伴损失占比减实时损失占比，恰好还原全成率差。",
      "If k priorities fail on one position, each receives 60/k loss units. Weight those units by bucket and divide by the full denominator. Peer loss minus live loss recovers the pass-rate gap.");
    const body=tableOfLosses(account.by[s.partition],title,key=>key.split("/").map(name).join(" · "));
    return div("loss-account",div("row between",h3(title),input),
      p("note",explain),body,p("note",t("损失占比的分母含成功位置。每次切换都是同一批失败的另一种划分，跨表不能相加。",
        "Shares include successful positions in the denominator. Each view groups the same failures. Do not add across views.")));
  }

  function attrition() {
    const schedule=band.timing.arms;
    const first=arms.map(side=>schedule[side].ticks[1][1]);
    const early=band.opportunity.physical_first["1"]?.[1]??0;
    const subtitle=t("至少一个顺序在首步失效的人题占比","Positions losing at least one order on the first action");
    const firsts=div("time-summary",...arms.map((side,i)=>div("",
      span("key "+side,arm(side)),b(rate(first[i],d)))),
      div("",span("muted",t("物理上限","Physical upper bound")),b(rate(early,d))));
    const rows=[];
    let ceiling=0;
    const cumulative=[0,0];
    for (let j=1;j<=24;++j) {
      ceiling+=band.opportunity.physical_first[String(j)]?.[1]??0;
      const col=arms.map(side=>schedule[side].ticks[j]);
      col.forEach(([,weight],i)=>{ cumulative[i]+=weight; });
      if (cumulative.some(k=>k>ceiling)) throw new Error("physical timing bound");
      rows.push([j,...col.map(([n1])=>n(n1)),...cumulative.map(v=>rate(v,d)),rate(ceiling,d)]);
    }
    const captions=[t("步","Act"),t("实时新增位置","New live misses"),t("同伴新增位置","New peer misses"),
      t("实时累计","Cumulative live"),t("同伴累计","Cumulative peer"),t("物理上限","Physical bound")];
    return div("early",div("row",tag(t("补充","Supplement"),"plum"),h3(subtitle)),firsts,
      p("note",t("这里对六个顺序取最早时刻，每个人题位置只出现一次。物理上限允许任一合法动作，与课表无关。",
        "Use the earliest loss across six orders, counting each position once. The physical upper bound allows any affordable action, independent of teaching.")),
      disclosure("timing-table",t("按步查看累计损失","Cumulative loss by action"),
        table(subtitle,captions,rows),
        p("note",t("新增列是原始位置数，累计列与物理上限均为五桶等权的全分母占比。",
          "New misses are raw counts. Cumulative values and the physical bound are shares of the full panel with equal bucket weights."))));
  }

  function launch() {
    const title=t("起点在练习中出现过吗？","Was the launch state practiced?");
    const rows=Object.entries(account.launch).map(([key,row])=>[...key.split("/").map(name),n(row.n),
      rate(row.weight,d),row.weight ? rate(row.live_weight,row.weight) : "—",
      row.weight ? rate(row.peer_weight,row.weight) : "—",contrast(row.live_weight-row.peer_weight,d)]);
    return disclosure("contact-table",title,p("note",
      t("练过同一状态须在一次计费动作前见过相同的高度、速度和燃料。共享指只见过其他燃料值，但落在同一张策略表的同一行。两臂都按自己的练习记录分类。",
        "Exact practice means a paid action started at that exact height, speed and fuel. Shared means another fuel value reached the same row. Each arm uses its own history.")),
      table(title,[t("实时接触","Live practice"),t("同伴接触","Peer practice"),t("人题数","Positions"),
        t("加权占比","Weighted share"),t("组内实时全成","Live within cell"),t("组内同伴全成","Peer within cell"),pointLabel],rows),
      p("note",t("起点成为一道练习题、练习中途到达和共享表行是三个不同事件。",
        "An assigned start, a state reached during practice and a shared row are distinct events.")));
  }

  function neither() {
    const label={
      same_prefix:t("有相同最早顺序、时刻和前缀","Shared earliest order, time and prefix"),
      different_prefixes:t("有相同最早顺序和时刻，前缀不同","Shared earliest order and time, different prefixes"),
      different_times:t("有相同最早顺序，时刻不同","Shared earliest order, different times"),
      different_earliest_orders:t("共同失效顺序存在，最早顺序不同","An order fails on both sides, earliest orders differ"),
      disjoint_failures:t("没有共同失效顺序","No order fails on both sides")
    };
    const caption=t("都未全成时，两边是否走了相同路径？","When neither passes, do the paths coincide?");
    const rows=Object.keys(label).map(key=>{
      const r=band.timing.neither[key];
      return [label[key],n(r.positions),rate(r.weight,d)];
    });
    return disclosure("paired-timing",caption,table(caption,[t("首次失效","Earliest loss"),
      t("人题数","Positions"),t("全分母占比","Full-panel share")],rows),
      p("note",t("前缀包括失效动作。多个顺序同时最早失效时，只要存在相同前缀，就归入第一行。",
        "Prefixes include the fatal action. A single matching prefix among shared earliest orders suffices for the first row.")));
  }

  function shared() {
    if (s.band!=="high") return null;
    const {by,neither}=panel.exploration.shared;
    const title=t("高空共同失败的顺序与时刻","Shared high-start failures by order and time");
    const labels={
      empty_prefix:t("同序同动作，至首失两边全是空行","Same actions through loss, both prefixes entirely absent"),
      same_action:t("同序同动作，至少一边遇过已建行","Same actions through loss, allocated row on at least one side"),
      boundary_split:t("到首失这一步才分叉","First differing action at the earlier loss"),
      early_split:t("每个共同失败顺序都在首失前分叉","All shared failures diverge before either loss"),
      disjoint:t("没有同一顺序共同失败","No priority fails on both sides")
    };
    const row=([count,w,zero,z])=>[n(count),rate(w,d),n(zero),rate(z,d)];
    const rows=Object.entries(labels).map(([key,label])=>[label,...row(by.prefix[key])]);
    rows.push([b(t("都未全成","Neither passes")),...row(neither)]);
    const time=[];
    for (let i=1;i<=24;i++) {
      const cells=["live_tick","peer_tick","either_tick","same_tick","empty_tick"].map(key=>by[key][i]);
      if (cells.some(x=>x[0])) time.push([String(i),...cells.map(x=>rate(x[1],d)),rate(cells[2][3],d)]);
    }
    return disclosure("shared-loss",title,
      p("note",t("探索项。只看两臂均未全成的位置，检查所有共同失败顺序，按下表从上至下归入首个符合的类别。每个位置只记一次。零成功列要求两臂的十二次飞行全部失败。",
        "Exploratory. Inspect every priority that fails on both arms. Assign each position where neither passes to the first applicable row, once. Joint zero means all twelve flights failed.")),
      table(title,[t("共同轨迹","Common path"),t("人题数","Positions"),t("全分母占比","Full share"),
        t("零成功数","Joint zero"),t("零成功占全部","Zero / full")],rows),
      h3(t("这种情况最早出现在第几步？","When does each event first occur?")),
      p("note",t("各列分别取最早一步，分母为全部高空人题的五桶权重和。同动作、全空行两列只在存在相应顺序时计入。最后一列只在两臂零成功的位置取两边较早一步。",
        "Each column uses its own first tick and the full weighted high grid. Matching and blank prefixes count only when present. The last column takes the earlier loss in positions with joint zero.")),
      time.length ? table(title,[t("步","Tick"),arm("live"),arm("peer"),t("任一臂","Either arm"),
        t("同动作","Same actions"),t("全空行","Both absent"),t("零成功且任一臂","Either, joint zero")],time)
        : p("note",t("没有两臂都未全成的位置。","No position failed on both arms.")));
  }

  function locations() {
    if (s.band!=="high") return null;
    const {sites,shared}=panel.exploration;
    const title=t("两边都没通过，最早错在哪里？","Where did each arm first lose its chance?");
    const zero=t("两臂十二次全败","All twelve flights failed");
    const missing=t("两臂均未全成","Neither passed all six");
    const header=[t("课表","Schedule"),t("步","Tick"),t("高度","Height"),t("速度","Speed"),
      t("燃料","Fuel"),t("推力","Thrust"),t("占此组","Group share"),t("占全部","Full share")];
    if (sites.unit!==60 || full!==60*d) throw new Error("location scale");
    function leaders(offset,label) {
      const mass=60*shared.neither[1+offset];
      const rows=[];
      for (const [i,key] of arms.entries()) {
        const k=5+i+offset;
        const ordered=sites.rows.filter(r=>r[k]>0).sort((a,b)=>b[k]-a[k]
          || a[0]-b[0] || a[1]-b[1] || a[2]-b[2] || a[3]-b[3] || a[4]-b[4]);
        if (ordered.reduce((acc,r)=>acc+r[k],0)!==mass) throw new Error("missing loss location");
        for (const r of ordered.slice(0,5)) rows.push([arm(key),...r.slice(0,5).map(String),rate(r[k],mass),rate(r[k])]);
      }
      return rows.length ? table(label,header,rows) : p("note",t("此组没有位置。","No positions in this group."));
    }
    const exposure=t("最早出错时的表行，按全部高空人题计","Row at the earliest loss, as a share of all high positions");
    const labels=Object.entries(sites.by_row).sort(([a],[b])=>a<b?-1:a>b?1:0)
      .map(([key,values])=>[key.split("/").map(name).join(" · "),...values.map(x=>rate(x))]);
    return disclosure("joint-sites",title,
      p("note",t("探索项。每臂单独找第一个失去机会的时刻，两边可以是不同顺序。同一步有多个顺序出错就平分这份权重。高度、速度和燃料取自动作前的实际状态。",
        "Exploratory. Find the earliest loss separately on each arm. Priorities can differ across arms. Split the weight equally among orders tied at that tick. Height, speed and fuel are measured just before the action.")),
      p("note",t("每臂按五桶权重列出前五处，等重时依次按步数、高度、速度、燃料和推力从小到大。下表的第二组包含在第一组内。完整位置表见 JSON。",
        "The five largest shares per arm use bucket weights. Ties use ascending tick, height, speed, fuel, then thrust. The second group is a subset of the first. The JSON includes every location.")),
      h3(missing),leaders(0,missing),h3(zero),leaders(2,zero),
      ...(labels.length ? [h3(exposure),table(exposure,[rowLabel,arm("live"),arm("peer"),
        t("全败实时","Zero, live"),t("全败同伴","Zero, peer")],labels)] : []));
  }

  function barriers() {
    const caption=t("物理约束如何切断机会？","Which constraint removes the last route?");
    return disclosure("barrier-table",caption,p("note",
      t("探索性分解。先辨认触地、越界和来不及减速等几何限制，再检查时间和燃料。另用最短可行时长复算每个判断。",
        "Exploratory breakdown. Identify contact, ceiling or braking constraints first, then check time and fuel. Shortest feasible durations independently verify these categories.")),
      tableOfLosses(band.opportunity.by.barrier,caption,key=>u.barriers[key]),
      h3(t("失效时的推力","Thrust at the loss")),
      p("note",t("推力 0 不消耗时间与燃料允许的高度余量，但仍可能触地或来不及制动。推力 2 能保留制动空间，却可能耗尽余量或触及上界。",
        "Thrust 0 preserves the descent allowed by time and fuel but may hit the ground or leave too little braking space. Thrust 2 preserves braking room but can exhaust the margin or exceed the ceiling.")),
      tableOfLosses(band.opportunity.by.thrust_barrier,caption,key=>{
        const [a,why]=key.split("/");
        return name("thrust")+" "+a+" · "+u.barriers[why];
      }));
  }

  const intro=t("用动作后的剩余时间和燃料检查下一状态。第一次从可解变为无解，或直接进入失败终点，记作首失。",
    "Check the successor with the remaining time and fuel. The first action that leaves no successful continuation, including direct failure, is the first loss.");
  const warning=t("练习接触和建行情况在训练后才知道。这些分组帮助定位差异，不能用于因果推断。",
    "Practice exposure and row allocation are known only after training. These groups locate differences but cannot establish causation.");
  id("causes").replaceChildren(heading("03  /  "+cohort,t("第一次失去机会","The first irreversible action"),intro,"loss-title"),
    div("paper",div("row between",h3(t("位置与轨迹","Positions and flights")),controls),
      paired(),spectrum(),totals(),ledger(),p("notice",warning),attrition(),launch(),neither(),shared(),locations(),barriers()));
}

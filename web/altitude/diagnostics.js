/* The exploratory controls operate on frozen policies after the confirmatory comparison. */
function altitudeDiagnostics(ctx) {
  "use strict";
  const {ui:u,state:s,panel,cohort,compact,change} = ctx;
  const {t,id,name,arm,arms,n,pct,pp,div,span,p,b,h3,button,svg,legend,select,table,
    disclosure,heading,priorities,range} = u;
  const info=panel.exploration;
  const {curves,variations,support}=info;
  const high=panel.bands.high;
  const d=high.overall.denominator;
  const share=v=>pct(v,d,5);
  const pair=(live,peer)=>[share(live),share(peer),span(u.sign(live-peer),pp(live-peer,d,6))];

  function chart() {
    const w=compact?340:820, h=compact?205:244, bottom=h-31, top=19;
    const left=43, dx=(w-left-17)/20;
    const x=i=>left+dx*i;
    const snap=s.step/2000;
    const peak=Math.max(1,...arms.flatMap(side=>curves[side].frames.map(row=>100*row.all_six/d)));
    const cap=peak<5 ? 5 : peak<10 ? 10 : Math.ceil(peak/20)*20;
    const y=percent=>bottom-(bottom-top)*percent/cap;
    const title=t("高空全成率随练习步数变化","High-start pass rate across checkpoints");
    const plot=svg("svg",{viewBox:"0 0 "+w+" "+h,class:"graph curve-plot",role:"img","aria-label":title});
    plot.append(svg("title",{},title));
    for (let j=0;j<=4;j++) {
      const v=j*cap/4;
      plot.append(svg("path",{d:"M"+left+" "+y(v)+"H"+x(20),class:j?"guide":"zero-line"}),
        svg("text",{"text-anchor":"end",x:left-5,y:y(v)+4},v+"%"));
    }
    plot.append(svg("rect",{x:x(snap)-dx/2,y:top,width:dx,height:bottom-top,class:"selected-col"}));
    for (let j=0;j<=20;j+=compact?5:2) {
      plot.append(svg("text",{x:x(j),y:bottom+21,"text-anchor":"middle"},(j*2)+(j?"k":"")));
    }
    for (const side of arms) {
      const points=curves[side].frames.map((row,i)=>[x(i),y(100*row.all_six/d)]);
      plot.append(svg("path",{d:"M"+points.map(r=>r.join(" ")).join("L"),class:"line "+side}));
      points.forEach(([cx,cy],i)=>{
        const r=snap===i ? 4.8 : 2.6;
        plot.append(side==="live"?svg("circle",{cx,cy,r,class:"dot live"}):
          svg("rect",{x:cx-r,y:cy-r,width:2*r,height:2*r,class:"dot peer"}));
      });
    }
    for (let j=0;j<=20;++j) {
      const tip=n(j*2000)+" · "+arms.map(side=>arm(side)+" "+share(curves[side].frames[j].all_six)).join(" / ");
      plot.append(svg("rect",{class:"hit",x:x(j)-dx/2,y:top,width:dx,height:bottom-top,
        onclick:()=>change({step:2000*j})},svg("title",{},tip)));
    }
    return plot;
  }

  function history() {
    const selected=s.step/2000;
    const points=curves.live.frames.map((left,i)=>{
      const right=curves.peer.frames[i];
      return {cls:selected===i?"emphasis":"",cells:[
        button("frame-"+i,n(left.step),()=>change({step:left.step}),{class:"link"}),
        ...pair(left.all_six,right.all_six),share(left.gain),share(left.loss),share(right.gain),share(right.loss)]};
    });
    const title=t("同一批学生的 21 个检查点","21 checkpoints for the same students");
    return div("curves",div("row between",h3(title),
      select("curve-step",name("step"),range(0,40000,2000).map(k=>[k,n(k)]),s.step,value=>change({step:Number(value)}))),
      p("note",t("每 2,000 步冻结一次。图中纵轴为高空六序全成率，横轴为每名学生的计费步数。起点为未练习的空表。",
        "Freeze every 2,000 paid actions. Vertical axis, high-start all-six pass rate. Horizontal axis, practice steps per student. The first checkpoint is the empty policy.")),
      legend(),chart(),div("row between",p("curve-point",b(n(s.step))," · ",...arms.map(side=>
        span("key "+side,arm(side)+" "+share(curves[side].frames[selected].all_six)))),
        button("inspect-frame",t("回放所选帧","Replay this checkpoint"),()=>ctx.go("explorer"),{class:"quiet"})),
      disclosure("curve-table",t("每一帧的变化","Changes from checkpoint to checkpoint"),
        table(title,[name("step"),...u.columns.slice(0,3),
          t("实时新增","Live gained"),t("实时失去","Live lost"),t("同伴新增","Peer gained"),t("同伴失去","Peer lost")],
        points,"medium-table"),p("note",t("新增和失去按相邻帧的同一人题位置计算，分母包括全部位置。改变此处步数会同步回放。",
          "Gains and losses compare the same positions at adjacent checkpoints using the full denominator. A selection here also updates the replay."))));
  }

  function pairedChanges() {
    const title=t("优势本身改变了多少？","How much did the gap change?");
    const labels={live:t("实时全成率","Live pass rate"),peer:t("同伴全成率","Peer pass rate"),
      gap:t("两臂差值","Live minus peer"),fifth_contribution:t("B5 对差值的贡献","B5 contribution to gap"),
      without_fifth:t("去掉 B5 后的差值","Gap excluding B5")};
    const rows=["original","bridge"].flatMap(band=>Object.keys(labels).map(key=>{
      const row=info.changes.against[band][key];
      return {cls:key==="gap"?"emphasis":"",cells:[name(band),labels[key],u.delta(row,6),u.limits(row,6),u.wtl(row)]};
    }));
    return disclosure("paired-changes",title,p("note",
      t("逐拆分算高空值减参照值，再按同一批 64,000 组索引重抽整拆分。差值变化为负，表示实时相对同伴的优势缩小或劣势扩大。三项差值都按实时减同伴。",
        "Subtract the reference value from the high value within each split. Resample whole splits with the same 64,000 index draws. A negative change in the gap means the live advantage shrank or its disadvantage grew. Each gap uses live minus peer.")),
      table(title,[t("参照","Reference"),t("变化项","Measure"),t("高空减参照（点）","High minus reference (pp)"),
        t("95% 区间（点）","95% interval (pp)"),t("增 / 平 / 减","Up / Equal / Down")],rows,"medium-table"),
      p("note",t("B5 贡献包含五分之一权重。去掉 B5 后四桶等权。这些区间未经多重比较校正，不增加确认检验。",
        "B5 includes its one-fifth weight. Dropping B5 gives equal weight to four buckets. Intervals are exploratory with no multiplicity adjustment.")));
  }

  function matchedHeights() {
    const matched=info.matched;
    const share=v=>pct(v,matched.denominator,4);
    const caption=t("同一名学生从更高处出发","Higher launches for the same student");
    const modes=[["fuel",t("保持燃料量","Hold fuel fixed")],["slack",t("保持燃料余量","Hold spare fuel fixed")]];
    const method=t("从高度 24 的 98 题出发，每人每题在高度 17 到 24 各评一次。初速度不变。第一种对照保留原燃料，第二种随最低需求调整燃料，使余量不变。权重始终取高度 24 的五个桶，各占五分之一。",
      "Start with all 98 launches at height 24. Follow the same student at heights 17 to 24 with the same initial velocity. Keep fuel fixed or adjust it with the minimum required to preserve spare fuel. Use the five equally weighted buckets at 24 throughout.");
    const series=modes.map(([key,label])=>{
      const row=matched[key];
      const rows=row.live.heights.map((left,i)=>{
        const right=row.peer.heights[i];
        const delta=left.success-right.success;
        const transitions=z=>i ? [share(z.gained),share(z.lost)] : ["—","—"];
        return {cls:left.height===21?"emphasis":"",cells:[left.height,share(left.success),share(right.success),
          span(u.sign(delta),pp(delta,matched.denominator,5)),...transitions(left),...transitions(right)]};
      });
      return div("matrix",h3(label),table(label,[name("height"),...u.columns.slice(0,3),
        t("实时新增","Live gained"),t("实时失去","Live lost"),
        t("同伴新增","Peer gained"),t("同伴失去","Peer lost")],rows,"medium-table"));
    });
    const summary=t("沿八个高度观察同一人题","Patterns across eight heights");
    const rows=modes.flatMap(([key,label])=>arms.map(side=>{
      const q=matched[key][side];
      return [label+" · "+arm(side),...["never","always","falls_once","any_rise"].map(field=>share(q[field]))];
    }));
    return disclosure("height-pairs",caption,p("",method),
      p("note",t("从上一个高度到当前高度，新增为从未全成到全成，失去则反向。两列均除以全部加权位置。高度 17–20 只作过渡参照。此处的 98 题对照与主分析 394 题的分母不同。",
        "Gains and losses track switches into and out of all-six success from the previous height. Both use the full weighted denominator. Heights 17–20 provide a bridge. These 98 reference launches differ from the 394 in the primary comparison.")),
      series,h3(summary),table(summary,[t("对照与课表","Control and arm"),t("一直未全成","Never pass"),
        t("一直全成","Always pass"),t("只下降一次","One drop only"),t("出现过上升","Any rise")],rows),
      p("note",t("上升指至少一次从未全成变为全成，包括多次来回。四类互斥。按高度排列的八次起飞各自重新开始。它们不是一次飞行的八步。",
        "Any rise means passing just after a lower launch failed the criterion. This includes multiple switches. The four categories are disjoint. Each height starts a fresh flight.")));
  }

  function alternatives() {
    const title=t("空行和并列各用一套顺序","Separate priorities for missing rows and ties");
    const names={
      must:t("任意逐步选择都成功","Every allowed sequence succeeds"),
      all36:t("36 种组合都成功","All 36 priority pairs succeed"),
      all6:t("原六序全成","All original six succeed"),
      any6:t("原六序至少一条成功","At least one original priority succeeds"),
      any36:t("36 种组合至少一条成功","At least one of 36 priority pairs succeeds"),
      can:t("至少一条允许的动作路径成功","At least one allowed sequence succeeds")
    };
    const comparison=Object.keys(names).map(key=>({cls:key==="all6"?"emphasis":"",
      cells:[names[key],...pair(...arms.map(side=>variations[side].priorities[key]))]}));
    const info=t("原始六种顺序对应下表对角线。固定空行顺序后，横向改变并列顺序。逐步选择放宽到每一行都能重新选择合法候选。",
      "The original orders occupy the diagonal. A row holds the missing-row priority fixed while columns vary the tie rule. The broadest condition allows a new choice among the offered actions at every step.");
    const cells=arms.map(side=>{
      const matrix=variations[side].matrix;
      const rows=priorities.map((order,i)=>[order,...matrix[i].map((v,j)=>span(i===j?"diagonal":"",share(v)))]);
      const caption=arm(side)+" · "+t("行为空行，列为并列","Rows for missing rows, columns for ties");
      return div("matrix",h3(caption),table(caption,[t("空行 / 并列","Missing / Tie"),...priorities],rows));
    });
    return disclosure("priorities",title,p("",info),table(title,
      [t("成功要求","Success criterion"),...u.columns.slice(0,3)],comparison),cells);
  }

  function repairs() {
    const title=t("只改首次失效动作，之后还能着陆吗？","Can one change at the first loss save the flight?");
    const names={
      fixed0:t("统一改为推力 0","Use thrust 0 for all failed orders"),
      fixed1:t("统一改为推力 1","Use thrust 1 for all failed orders"),
      fixed2:t("统一改为推力 2","Use thrust 2 for all failed orders"),
      common:t("每个人题位置可选一种共同替换","One shared alternative per position"),
      per_order_eligible:t("各失败顺序仅换成原候选","Separate alternatives, within original choices"),
      per_order:t("各失败顺序可换任一合法推力","Separate alternatives, any affordable thrust")
    };
    const rows=Object.entries(names).map(([key,label])=>[label,...pair(...arms.map(side=>variations[side].repaired[key]))]);
    rows.unshift({cls:"emphasis",cells:[t("保留实际动作","Original actions"),...pair(high.overall.live,high.overall.peer)]});
    const note=t("表内给出假设替换后的全成率。原有成功保留，每条失败轨迹只干预一次，之后按原顺序查询新状态。只有六序最终都成功才算通过。",
      "These hypothetical pass rates retain every original success. Change just one thrust in each failed flight, then follow the original rule on the new states. All six orders must finish softly.");
    return disclosure("repairs",title,p("",note),table(title,[t("替换范围","Replacement rule"),...u.columns.slice(0,3)],rows),
      p("note",t("共试过的其他合法推力次数 ","Affordable alternatives tested "),
        arms.map(side=>arm(side)+" "+n(variations[side].attempts)).join(" · ")));
  }

  function supportCheck() {
    const caption=t("只经过空行就失去机会","Losses reached entirely on unallocated rows");
    const rows=arms.map(side=>{
      const a=support.arms[side].total;
      return [arm(side),n(a.forced_empty),share(a.forced_empty_weight),n(a.forced_by_support),share(a.forced_by_support_weight)];
    });
    return disclosure("forced-prefix",caption,
      p("",t("若某顺序到首次失效为止始终没有已建表行，那么只改现有行上的最高值也无法让该位置六序全成。再看各拆分练习题能否在任一合法路径上建出这些行。",
        "If a priority uses only unallocated rows through the first loss, changing values on existing rows cannot make that position pass. We also check whether any legal practice trajectory from that split could reach those rows.")),
      table(caption,[t("课表","Arm"),t("实际空行前缀","Actual empty prefixes"),t("位置占比","Weighted share"),
        t("练习不可达前缀","Unreachable in practice"),t("不可达占比","Weighted unreachable")],rows),
      p("note",t("单位是完整人题位置。只需六序中有一条满足条件。检查同一表行是否可达时，必须把其他燃料值也考虑进去。",
        "Each position counts at most once. One qualifying order suffices. Testing row reachability includes different fuel values that share a row.")));
  }
  id("diagnostics").replaceChildren(heading("05  /  "+cohort,t("适用范围与规则变化","Limits and alternative rules"),
    t("以下探索用于解释高空表现。主指标和判定保持不变，所有策略保持冻结。",
      "These exploratory checks help explain performance at altitude. The registered decision stands and the policies remain frozen."),"further-title"),
    div("paper",history(),pairedChanges(),matchedHeights(),alternatives(),repairs(),supportCheck()));
}

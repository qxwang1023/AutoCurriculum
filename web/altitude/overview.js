/* Registered decision first, then separate descriptive profiles of either cohort. */
function altitudeOverview(ctx) {
  "use strict";
  const {ui:u,state:s,data,cohort,panel,change,chooseCohort,go} = ctx;
  const {t,id,arms,arm,labels,name,unit,pct,pp,rate,gap,limits,wtl,el,svg,div,span,p,b,h3,button,heading,
    legend,tabs,select,table,disclosure,comparison,columns,delta,tag,n} = u;

  function verdict(primary) {
    const cases = {
      replicated:t("高空仍支持实时优势","The live advantage persists at altitude"),
      opposite_direction:t("高空支持相反方向","The evidence favors the peer curriculum at altitude"),
      mean_only_no_replication:t("均差为正，胜数未达门槛","Positive mean gap, too few wins"),
      negative_mean_only:t("均差为负，实时落后的拆分少于 27 个","Negative mean gap, too few losses"),
      inconclusive:t("高空未能确认优势","The high starts leave the advantage unresolved")
    };
    if (!primary.matched || !Object.hasOwn(cases,primary.reason)) throw new Error("decision");
    return cases[primary.reason];
  }

  function findings() {
    const x = data.primary;
    const prior = data.panels.NH.bands.original.overall;
    const title = t(["起点升高后，",el("br",{}),"实时课表还占优吗？"],
      "Does a live curriculum still help from higher up?");
    const blurb = t("同一名学生从同一起点出发，按六种固定的动作顺序都要软着陆，才算全成。",
      "One student, one launch. A pass requires a soft landing under all six fixed action priorities.");
    const answer = verdict(x);
    const metric = (side) => div("meter "+side, div("meter-top",span("key "+side,arm(side)),
      b(rate(x,side,6))),div("rail",el("span",{style:"width:"+rate(x,side,7)})));
    const signClass = x.decision === "gain" ? "positive" : x.decision === "loss" ? "negative" : "flat";
    const block = div("result",
      div("row between",h3(t("高空全成率","High-start pass rate")),tag(t("高度 21–24","Heights 21–24"),"sky")),
      arms.map(metric),
      div("gap-line",span("muted",t("实时减同伴","Live minus peer")),span("main-number "+signClass,
        gap(x,6),el("small",{},unit))),
      div("numbers",div("",span("",t("95% 区间（点）","95% interval (pp)")),b(limits(x,6))),
        div("",span("",t("拆分胜 / 平 / 负","Split W / T / L")),b(wtl(x)))),
      x.no_variation ? p("notice",t("所有拆分的差值相同。","Every split has the same gap.")) : null);
    const comparison = t("同一批学生在原留出题上的差值为 ","For the same students on their original holdouts, the gap was ");
    const note = t("只改变起点分布，沿用原策略、动力学和 24 步时限。",
      "The launch distribution changes. Policies, dynamics and the 24-action limit stay fixed.");
    const intro = div("intro",
      p("kicker",t("唯一主检验","Primary test"),"  /  NH · 1151"),
      el("h1",{id:"title"},title),
      p("lead",b(answer),t("。",". "),blurb),
      p("description",comparison,b(gap(prior,6)+" "+unit),t("。",". "),note),
      div("actions",button("jump-flight",t("查看首次失效","Trace a first loss"),()=>go("explorer"),{class:"solid"}),
        button("jump-method",t("计分和证据","Scoring and evidence"),()=>go("materials"),{class:"quiet"})));
    const facts = [
      [t("配对学生","Paired students"),"720"],
      [t("可解高空题","Feasible high starts"),"394 / 600"],
      [t("练习步数 / 人 / 臂","Practice steps per arm per student"),"40,000"],
      [t("练习匹配的拆分","Splits matched"),x.matched_splits+" / 36"],
      [t("整拆分重抽","Whole-split draws"),"64,000"]
    ];
    id("findings").replaceChildren(div("hero",intro,block),
      el("dl",{class:"facts"},facts.map(([what,how])=>el("div",{},el("dt",{},what),el("dd",{},how)))),
      p("rule",t("五桶等权。实时优势须同时满足练习匹配、95% 区间下界大于零和至少 27 个拆分获胜。相反方向同理。",
        "The five buckets have equal weight. A live advantage requires matched practice, a lower 95% bound above zero and wins in at least 27 splits. The reverse rule is symmetric.")));
  }

  function plot(points) {
    const differences = s.chart === "gap";
    const narrow = ctx.compact;
    const w = narrow ? 344 : 772, h = narrow ? 224 : 284;
    const left = differences ? (narrow ? 49 : 64) : (narrow ? 42 : 54);
    const top = 36, base = h-30, right = w-12;
    const cell = (right-left)/24;
    const x = v => left + (v-.5)*cell;
    let maximum = 100;
    if (differences) {
      const amount = Math.max(.001, ...points.filter(r=>!r.unavailable)
        .map(r=>Math.abs(100*Number(r.delta)/Number(r.denominator))));
      const step = 10**Math.floor(Math.log10(amount));
      maximum = Math.ceil(amount/step)*step;
    }
    const floor = differences ? -maximum : 0;
    const y = value => base-(value-floor)/(maximum-floor)*(base-top);
    const unitText = differences ? t("点","pp") : "%";
    const decimals = Math.max(0,Math.ceil(-Math.log10(maximum/2))) + (maximum<10?1:0);
    const tick = value => (value<0?"−":"")+String(Number(Math.abs(value).toFixed(decimals)))+unitText;
    const caption = differences ? t("逐高度实时减同伴，单位为百分点","Gap by height in percentage points")
      : t("逐高度全成率。实线为实时，虚线为同伴。","Pass rates by height. Solid for live, dashed for peer.");
    const drawing = svg("svg",{viewBox:"0 0 "+w+" "+h,class:"graph height-plot",role:"img","aria-label":caption});
    drawing.append(svg("title",{},caption));
    const regions = [[1,16,t("原题","Original")],[17,4,t("过渡","Bridge")],[21,4,t("高空","High")]];
    regions.forEach(([first,span,title],j)=>{
      drawing.append(svg("rect",{x:left+(first-1)*cell,y:top-4,width:span*cell,height:base-top+4,
        class:"region r"+j}),svg("text",{x:x(first+span/2-.5),y:19,"text-anchor":"middle",class:"region-name"},title));
    });
    drawing.append(svg("rect",{class:"selected-col",x:x(s.height)-cell/2,y:top-4,width:cell,height:base-top+4}));
    for (let j=0;j<=4;++j) {
      const v = floor+j*(maximum-floor)/4;
      drawing.append(svg("path",{d:"M"+left+" "+y(v)+"H"+right,class:v===0?"zero-line":"guide"}),
        svg("text",{x:left-6,y:y(v)+4,"text-anchor":"end"},tick(v)));
    }
    for (const r of points) {
      if (!narrow || [1,4,8,12,16,20,24].includes(r.value)) {
        drawing.append(svg("text",{x:x(r.value),y:base+20,"text-anchor":"middle"},r.value));
      }
    }
    for (const key of differences?["delta"]:arms) {
      for (const [first,count] of regions) {
        let path = "", last = 0;
        const markers = [];
        for (const row of points.slice(first-1,first-1+count)) {
          if (row.unavailable) continue;
          const cx = x(row.value), cy = y(100*Number(row[key])/Number(row.denominator));
          if (differences) {
            const width = Math.min(16,.62*cell);
            markers.push(svg("rect",{x:cx-width/2,y:Math.min(cy,y(0)),width,
              height:Math.max(.8,Math.abs(cy-y(0))),class:"bar "+u.sign(row.delta)}));
          } else {
            path += (last && last+1===row.value?" L":" M")+cx+" "+cy;
            last = row.value;
            const size = row.value===s.height ? (narrow?3.6:5) : (narrow?2.1:3);
            markers.push(key==="live" ? svg("circle",{cx,cy,r:size,class:"dot live"}) :
              svg("rect",{x:cx-size,y:cy-size,width:2*size,height:2*size,class:"dot peer"}));
          }
        }
        if (path) drawing.append(svg("path",{d:path,class:"line "+key}));
        drawing.append(...markers);
      }
    }
    for (const r of points) {
      const text = name("height")+" "+r.value+" · "+(r.unavailable ? name(r.unavailable)
        : arm("live")+" "+rate(r,"live",5)+" / "+arm("peer")+" "+rate(r,"peer",5)+" / "+gap(r,6)+" "+unit);
      drawing.append(svg("rect",{x:x(r.value)-cell/2,y:top-5,width:cell,height:base-top+7,class:"hit",
        onclick:()=>change({height:r.value})},svg("title",{},text)));
    }
    return drawing;
  }

  function heightCard(row) {
    const denominator = row.cells.reduce((k,x)=>k+x[0],0);
    const list = div("height-values",
      arms.map(a=>div("row between",span("key "+a,arm(a)),b(rate(row,a,5)))),
      div("row between",span("",t("差值（点）","Gap (pp)")),delta(row,6)));
    return div("height-detail", select("choose-height",t("查看高度","Inspect height"),u.range(1,24),s.height,
      value=>change({height:Number(value)})),
      row.unavailable ? p("notice",name(row.unavailable)) : list,
      p("note",t("实际人题位置 ","Student–launch pairs "),b(n(denominator)),el("br"),
        t("五桶位置数 ","Positions by bucket "),row.cells.map(a=>n(a[0])).join(" / ")),
      button("selected-flight",t("在此高度回放","Replay at this height"),()=>go("explorer"),{class:"quiet"}));
  }

  function heights() {
    const points = labels.flatMap(label=>panel.bands[label].conditions.height);
    if (points.length!==24 || points.some((r,i)=>r.value!==i+1)) throw new Error("height coverage");
    const pick = tabs("cohort",t("学生样本","Student cohort"),
      ["NH","SH"].map(k=>[k,u.cohortName(k)]),cohort,chooseCohort);
    const explanation = t("以下各节使用所选样本。两组学生分开计算。原高度使用每个拆分自己的留出题，过渡和高空使用各自的完整可解网格。",
      "All sections below use the selected cohort. The two cohorts stay separate. Original heights use each split’s own holdout. The two higher bands use every feasible launch.");
    const rows = labels.map(label=>{
      const item = panel.bands[label];
      return {cells:[name(label),item.widths.reduce((a,b)=>a+b,0),...comparison(item.overall,6)],
        cls:label==="high"?"emphasis":""};
    });
    const header = div("row between title-tools",heading("01  /  "+cohort,
      t("高度与全成率","How success changes with height"),explanation,"height-title"),pick);
    const selected = points[s.height-1];
    const head = div("row between",s.chart==="rates" ? legend() : p("note",t("正值有利于实时","Positive favors live")),
      tabs("profile",t("纵轴","Y axis"),[["rates",t("全成率","Rates")],["gap",t("差值","Gap")]],
        s.chart,value=>change({chart:value})));
    const chart = div("chart-side",head,plot(points),p("note",
      t("点击柱列或选择高度。先在该高度内汇总各桶的人题位置，再对五桶等权平均。无完整五桶时不连线。",
        "Select a height on the plot or in the menu. Rates pool positions within each bucket at that height, then weight the five buckets equally. A missing bucket leaves a gap.")));
    const portrait = div("chart-combo",chart,heightCard(selected));
    const matrix = table(t("三段高度","Three height bands"),[t("范围","Band"),t("题 / 组","Starts per split"),...columns],rows);
    const byHeight = disclosure("all-heights",t("全部 24 个高度的分母与得分","Denominators and rates at all 24 heights"),
      table(t("逐高度","By height"),[name("height"),"B1","B2","B3","B4","B5",...columns.slice(0,3)],
        points.map(row=>[row.value,...row.cells.map(cell=>n(cell[0])),...comparison(row,6).slice(0,3)])),
      p("note",t("B1 至 B5 为人题位置数。没有该桶的高度显示为破折号。",
        "B1–B5 give student–launch counts. A dash means a bucket was unavailable.")));
    const scope = cohort==="SH" ? t("SH 只作历史复核，不改变 NH 主结论。","SH is a historical check and does not alter the NH decision.")
      : t("NH 的高空比较是唯一主项。","The NH high comparison is the only primary test.");
    id("heights").replaceChildren(header,div("paper",portrait,matrix,p("note",scope),byHeight));
  }
  return {findings,heights};
}

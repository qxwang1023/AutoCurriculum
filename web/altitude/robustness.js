/* Descriptive scope, support and leave-one analyses. No decision rule is applied here. */
function altitudeRobustness(ctx) {
  "use strict";
  const {ui:u,panel,cohort,state:s,settings,change} = ctx;
  const {t,id,arms,name,n,unit,pct,pp,rate,gap,wtl,limits,div,span,p,b,h3,button,select,table,
    heading,disclosure,comparison,columns,delta,priorities} = u;
  const high=panel.bands.high;
  const contribution=row=>pp(row.delta,BigInt(row.denominator)*5n,6);
  function show(value) {
    if (Array.isArray(value)) return value.map((k,j)=>j===1 ? u.plus(k) : k).join(" / ");
    return String(value);
  }
  function buckets() {
    const caption=t("最紧的一桶贡献了多少？","How much comes from the tightest fuel bucket?");
    const rows=u.labels.map(k=>{
      const block=panel.bands[k], tight=block.buckets[4];
      return [name(k),delta(block.overall,6),delta(tight.only,6),contribution(tight.only),
        delta(tight.without,6),limits(tight.without,6),wtl(tight.without)];
    });
    const ranges=["≥14","9–13","5–8","2–4","0–1"];
    const pieces=high.buckets.map(row=>["B"+row.bucket,ranges[row.bucket-1],row.width,
      rate(row.only,"live",5),rate(row.only,"peer",5),delta(row.only,6),contribution(row.only)]);
    return div("bucket-ledger",h3(caption),
      p("note",t("B5 指燃料只比最低需求多 0 或 1。它的贡献等于桶内差值的五分之一。删去它后，其余四桶重新等权。所有差值单位均为百分点。",
        "B5 has zero or one unit of spare fuel. Its contribution is one fifth of its within-bucket gap. Omitting it gives each remaining bucket a quarter of the weight. All gaps are in percentage points.")),
      table(caption,[t("高度带","Band"),t("总差","Full gap"),t("B5 桶内","B5 gap"),t("B5 贡献","B5 share of gap"),
        t("删 B5 后","Without B5"),t("删后 95% 区间","95% interval after omission"),columns[4]],rows),
      disclosure("all-buckets",t("高空五桶的绝对成绩和贡献","High starts by bucket"),
        table(t("五桶","All five buckets"),[name("bucket"),name("slack"),t("题数","Starts"),
          ...columns.slice(0,3),t("贡献（点）","Contribution (pp)")],pieces)));
  }

  function rangeOfUse() {
    const caption=t("有多少起点能让所有人全成？","How many launches work for everyone?");
    const rows=u.labels.flatMap(k=>arms.map((side,i)=>{
      const {coordinates,unassigned,coverage}=panel.bands[k].coverage;
      const hits=coverage[side];
      return [name(k)+" · "+u.arm(side),n(coordinates-unassigned),n(hits.none),n(hits.some),n(hits.all),n(unassigned)];
    }));
    return div("range-summary",h3(caption),
      table(caption,[t("范围与课表","Band and arm"),t("出现题数","Observed starts"),
        t("无人","None"),t("部分人","Some"),t("所有人","Everyone"),t("未留出","Unassigned")],rows),
      p("note",t("上表数的是不同起点。原题中的“所有人”仅指拿到该留出题的学生。过渡和高空的每个起点都有 720 名学生。",
        "Counts are distinct starts. For original heights, everyone means all students assigned that holdout. Each bridge and high start has 720 students.")));
  }

  function conditions() {
    const field=s.condition;
    const title=t("按条件查看高空成绩","High-start performance by condition");
    const input=select("condition",t("条件","Condition"),settings.values.condition.map(v=>[v,name(v)]),
      field,k=>change({condition:k}));
    const rows=high.conditions[field].map(r=>{
      const mark=r.unavailable ? name(r.unavailable) : null;
      const coord=r.coordinates;
      const info=[r.value].flat();
      const replay=["height","velocity","fuel","height_velocity"].includes(field);
      const value=replay ? button("view-"+field+"-"+info.join("-"),show(r.value),()=>{
        const patch={height:Math.max(s.height,21)};
        if (field==="velocity") patch.speed=info[0];
        else if (field==="fuel") patch.fuel=info[0];
        else {
          patch.height=info[0];
          if (info.length===2) patch.speed=info[1];
        }
        change(patch,"explorer");
      }, {class:"link"}) : show(r.value);
      return [value,n(coord),rate(r,"live",5),rate(r,"peer",5),mark || delta(r,6),
        ...arms.map(arm=>["none","some","all"].map(v=>r.coverage[arm][v]).join(" / "))];
    });
    const detail=["fuel","slack"].includes(field)
      ? t("保留原来每个位置的设计权重，再在该条件内归一化。","Keep original position weights and normalize within the condition.")
      : t("条件内先汇总各桶，再对五桶等权。空桶不补算。","Pool within each bucket under this condition, then weight all five equally. Missing buckets remain unavailable.");
    return div("condition-panel",div("row between",h3(title),input),p("note",detail," ",
      t("点击条件数字可改变回放设置，其他输入保持原值。","Select a linked value to set the matching replay controls.")),
      table(title,[name(field),t("题数","Starts"),...columns.slice(0,3),
        t("实时 · 无 / 部分 / 全","Live · None / Some / All"),t("同伴 · 无 / 部分 / 全","Peer · None / Some / All")],rows,
        "medium-table"));
  }

  function omissionRows(field) {
    if (field==="bucket") return high.buckets.map(r=>({key:"B"+r.bucket,row:r.without,removed:r.width}));
    if (field==="other_map_cutoffs") {
      const row=high.omissions[field];
      return [{key:name(field),row,removed:row.removed}];
    }
    return high.omissions[field].map(row=>({
      key:field==="dyad" ? row.split+" / "+row.dyad : show(row.value),
      row,removed:row.removed??"—"}));
  }
  function omissions() {
    const field=s.omit;
    const selectAxis=select("omit",t("一次删去","Leave out one"),
      settings.values.omit.map(k=>[k,name(k)]),field,key=>change({omit:key}));
    const items=omissionRows(field);
    function compare(a,b) {
      const left=BigInt(a.row.delta)*BigInt(b.row.denominator);
      const right=BigInt(b.row.delta)*BigInt(a.row.denominator);
      return left<right ? -1 : left===right?0:1;
    }
    const valid=items.filter(i=>!i.row.unavailable);
    const extremes=valid.length ? [valid.reduce((a,b)=>compare(a,b)<=0?a:b),
      valid.reduce((a,b)=>compare(a,b)>=0?a:b)] : [];
    const effect=q=>span("",b(q.key)," · ",delta(q.row,6)," "+unit);
    const bounds=extremes.length ? div("extremes",
      div("",span("muted",t("删后最小差","Smallest gap")),effect(extremes[0])),
      div("",span("muted",t("删后最大差","Largest gap")),effect(extremes[1])),
      div("",span("muted",t("可计算","Available")),b(valid.length+" / "+items.length))) : null;
    const rows=items.map(({key,row,removed},i)=>{
      const target=field==="coordinate" ? button("omit-row-"+i,key,()=>{
        const [height,speed,fuel]=row.value;
        change({height,speed,fuel},"explorer");
      },{class:"link"}) : key;
      return [target,removed,...comparison(row,6)];
    });
    const caveat=field==="dyad" ? t("剔除同一对互换学生，该拆分内其余 18 人等权，原拆分权重不变。",
      "Remove both members of one reciprocal pair. The remaining 18 students share their split’s original weight.")
      : field==="split" ? t("用余下 35 个拆分等权平均。","Average the remaining 35 splits with equal weights.")
      : field==="bucket" ? t("整桶删去后，余下四桶各占四分之一。","The remaining four buckets receive a quarter each.")
      : field==="other_map_cutoffs" ? t("一次删去旧分箱配置中作为阈值出现的 18 个坐标。它们从未作为旧题单的起点。",
        "Remove the 18 coordinates appearing as thresholds in earlier maps. They were not assigned historical launches.")
      : t("每次在所有拆分中删去相同坐标。受影响桶内重新分配权重，删去 0 题会保留原值。",
        "Drop the same coordinates in every split. Reweight within affected buckets. Dropping zero launches leaves the original estimate.");
    const title=t("删去哪一项最影响结论？","How sensitive is the gap to each omission?");
    return div("omissions",div("row between",h3(title),selectAxis),p("note",caveat),
      bounds,table(title,[name(field),t("删去题数","Starts dropped"),...columns],rows,"medium-table"),
      p("note",t("所有行都展示删减后结果。破折号表示该项未定义或没有预定区间。这里不重复作确认判断。",
        "Each row shows the result after one omission. A dash marks a missing estimate or an interval outside the plan. These checks leave the primary decision unchanged.")));
  }
  function orders() {
    const caption=t("单个动作顺序的着陆率","Landing rates for single priorities");
    const rows=priorities.map(order=>[order,...comparison(high.orders[order],6)]);
    rows.push({cls:"emphasis",cells:[t("六序全成","All six"),...comparison(high.overall,6)]});
    return disclosure("orders-table",caption,table(caption,[name("order"),...columns],rows),
      p("note",t("单序成绩和六序交集的分母相同。全成必须是同一人在同一道题上的六次成功。",
        "Single priorities and the intersection have the same denominator. A pass needs six successes on the same student–launch pair.")));
  }
  id("robustness").replaceChildren(
    heading("04  /  "+cohort,t("适用范围与敏感性","Coverage and sensitivity"),
      t("先看两臂能成功多少，再看差值受哪些条件影响。除注明高度带的表外，本节均为高空末帧。",
        "Read absolute success before interpreting the gap. Except for tables labeled by band, this section uses high starts at the final checkpoint."),"robust-title"),
    div("paper",rangeOfUse(),buckets(),conditions(),omissions(),orders()));
}

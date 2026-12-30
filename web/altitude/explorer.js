/* The active path is always a completed, pairing-checked observation or a labeled intervention. */
function altitudeExplorer(ctx) {
  "use strict";
  const {ui:u,state:s,panel,cohort,record:x,at,actual,shown,trial,settings,change,compact} = ctx;
  const {t,id,arms,arm,kinds,range,name,n,pct,pp,el,svg,div,span,p,b,h3,code,tag,button,position,
    isWin,maskText,tabs,select,heading,table,disclosure,priorities,plus} = u;
  const other=s.arm==="live"?"peer":"live";
  const edge=shown.steps[at-1];
  const explanation=altitudeClearance(edge);
  if (edge.lost && !trial && explanation.barrier!==actual.pressure?.barrier) {
    throw new Error("inconsistent explanations");
  }
  const last=shown.steps.length;
  const none=t("无","None");
  const number=(i)=>i===null ? none : String(i);
  const turn=i=>t("第 "+i+" 步","Action "+i);
  const affordable=row=>(1<<(Math.min(row.before[2],2)+1))-1;
  const offered=row=>row.mask || affordable(row);

  function examples() {
    const keys=kinds.map(key=>{
      const stored=settings.named(cohort,key);
      const suffix=stored && stored.band!=="high" ? " · "+name(stored.band) : "";
      return button("example-"+key,name(key)+suffix,()=>change(settings.example(cohort,key)),{
        "aria-pressed":String(key===s.example),disabled:!stored,
        title:stored ? name(stored.band)+" · "+stored.split+" · "+position(stored.start) :
          t("三个高度带均未观察到","Absent across all bands")});
    });
    const intro=t("示例按末帧的六序结果选定。单个顺序仍可能让两边都成功。",
      "Examples are selected by all-six status at the final checkpoint. One particular order can still pass on both sides.");
    return div("example-bar",div("example-list",keys),p("note",intro));
  }

  function inputs() {
    const splits=Object.keys(panel.enrollment).sort();
    const controls=[
      select("split",name("split"),splits,s.split,value=>change({split:value})),
      select("student",name("student"),range(1,20),s.student,value=>change({student:Number(value)})),
      select("step",name("step"),range(0,40000,2000).map(v=>[v,n(v)]),s.step,value=>change({step:Number(value)})),
      select("height",name("height"),range(1,24),s.height,value=>change({height:Number(value)})),
      select("speed",name("velocity"),range(-4,1).map(v=>[v,plus(v)]),s.speed,value=>change({speed:Number(value)})),
      select("fuel",name("fuel"),range(0,24),s.fuel,value=>change({fuel:Number(value)}))
    ];
    const role=!x.possible ? t("该起点无可行路径，不归因于某一步，也不计分。",
      "No soft landing is possible. This start is unscored and no action is blamed.")
      : x.primary ? t("属于 NH 主项，单序回放仅用于解释。","Included in the NH primary grid. Each single order is illustrative.")
      : s.step!==40000 ? t("训练中间帧只作探索。","Earlier checkpoints are exploratory.")
      : x.band==="outside_holdout" ? t("该题不在本拆分的留出题单内。","This launch was outside this split’s holdout.")
      : t("描述性对照，单列计算。","Descriptive comparison, calculated separately.");
    const slack=x.possible ? s.fuel-x.need : null;
    const bucket=x.possible ? 1+[14,9,5,2].filter(v=>slack<v).length : null;
    const cost=x.need===null ? t("时限内无解","No route in time") : x.need;
    return div("launch-form",div("fields",controls),
      div("launch-meta",tag(name(x.band),x.possible?"sky":"rust"),
        x.possible ? tag("B"+bucket+" · "+name("slack")+" "+slack) : null,
        span("",t("最低燃料 ","Minimum fuel "),b(cost)),
        x.possible ? span("",t("物理上最早可失效 ","Earliest possible loss "),b(number(x.first_physical))) : null),
      p(x.possible?"note":"notice",role));
  }

  function orderList() {
    const rows=arms.map(side=>{
      const a=x[side], passed=a.all_six;
      const label=!x.possible ? "—" : passed ? t("全成","All pass") : t("未全成","Not all");
      const teacher=button("teacher-"+side,[span("key "+side,arm(side)),span("pass-label",label)],
        ()=>change({arm:side}),{"aria-pressed":String(side===s.arm),class:"teacher-choice "+side});
      const choices=priorities.map((rule,i)=>{
        const win=isWin(a.mark,i), lost=a.losses[i];
        const detail=win ? t("软着陆","Soft landing") : lost ? t("失效于第 "+lost+" 步","Lost at action "+lost)
          : name("infeasible");
        const tip=arm(side)+" · "+rule+" · "+detail;
        return button("order-"+side+"-"+rule,[span("order-id",rule),
          span("order-status",!x.possible?"—":win?"✓":"×"+lost)],()=>change({arm:side,order:rule}),
          {"aria-label":tip,title:tip,class:"order-choice "+(!x.possible?"":win?"ok":"miss")+(s.order===rule?" same":""),
            "aria-pressed":String(s.arm===side && s.order===rule)});
      });
      return div("order-strip",teacher,choices);
    });
    return div("orders",div("row between",h3(t("两条课表，六个顺序","Two curricula, six priorities")),
      span("note",t("✓ 软着陆　× 数字为首失步","✓ Soft landing   × First loss at this action"))),
      div("order-matrix",rows),
      p("note",t("点选任一格切换课表和顺序。以 021 为例，并列时先选 0，再选 2，最后选 1。空行在全部合法动作中使用同一顺序。",
        "Choose a cell to switch arm and priority. For 021, ties prefer 0, then 2, then 1. A missing row uses that order over all affordable actions.")));
  }

  function chart() {
    const w=compact?340:760, h=compact?238:292;
    const left=compact?32:45,right=w-16,top=23,base=h-30;
    const paths=[x[other],actual,...(trial?[trial]:[])];
    const end=Math.max(...paths.map(a=>a.steps.length));
    const max=Math.max(s.height,...paths.flatMap(a=>a.steps.map(r=>r.after[0])));
    const cap=Math.max(5,Math.ceil(max/5)*5);
    const px=k=>left+(right-left)*k/end;
    const py=y=>base-(base-top)*y/cap;
    const description=t("横轴为已执行步数，纵轴为高度。背景色标记所选动作。",
      "Height versus completed actions. The shaded band marks the selected action.");
    const graph=svg("svg",{viewBox:"0 0 "+w+" "+h,class:"graph replay-chart",role:"img","aria-label":description});
    graph.append(svg("title",{},description));
    graph.append(svg("rect",{x:px(at-1),y:top,width:px(1)-left,height:base-top,class:"selected-col"}));
    for (let y=0; y<=cap; y+=(cap>30?10:cap===5?1:5)) {
      graph.append(svg("path",{d:"M"+left+" "+py(y)+"H"+right,class:y===0?"zero-line":"guide"}),
        svg("text",{x:left-7,y:py(y)+4,"text-anchor":"end"},y));
    }
    const stride = Math.max(1,Math.ceil(end/(compact?9:17)));
    for (let tick=0;tick<=end;++tick) {
      if (tick===end || (tick%stride===0 && tick<=end-stride)) {
        graph.append(svg("text",{x:px(tick),y:base+21,"text-anchor":"middle"},tick));
      }
    }
    if (cap>40) graph.append(svg("path",{d:"M"+left+" "+py(40)+"H"+right,class:"ceiling"}));
    graph.append(svg("text",{x:left,y:13,class:"axis-title"},t("高度","Height")),
      svg("text",{x:right,y:13,"text-anchor":"end",class:"axis-title"},t("已执行步数","Completed actions")));
    function drawPath(armCode, record, highlight) {
      const points=[[px(0),py(s.height)],...record.steps.map(row=>[px(row.tick),py(row.after[0])])];
      graph.append(svg("path",{d:"M"+points.map(row=>row.join(" ")).join("L"),
        class:"line "+armCode+(highlight?" focus":" faded")}));
      if (highlight) {
        graph.append(svg("path",{d:"M"+points[at-1].join(" ")+"L"+points[at].join(" "),
          class:"segment"+(edge.lost?" lost":"")}));
        for (const [i,[cx,cy]] of points.entries()) {
          graph.append(svg("circle",{cx,cy,r:i===at?5:i===at-1?4:2.6,class:"point "+armCode}));
        }
        if (record.first_loss!==null) {
          const k=record.first_loss;
          const cx=(px(k-1)+px(k))/2, cy=py((record.steps[k-1].before[0]+record.steps[k-1].after[0])/2);
          graph.append(svg("path",{d:"M"+cx+" "+(cy-6)+"l6 6-6 6-6-6Z",class:"loss-gem"},
            svg("title",{},t("首次失效","First loss")+" · "+turn(k))));
        }
      }
    }
    drawPath(other,x[other],false);
    drawPath(s.arm,actual,!trial);
    if (trial) drawPath("trial",trial,true);
    for (let j=1;j<=last;++j) {
      graph.append(svg("rect",{x:px(j-1),y:top,width:px(j)-left,height:base-top,class:"hit",
        onclick:()=>change({tick:j})},svg("title",{},turn(j)+" · "+name("thrust")+" "+shown.steps[j-1].action)));
    }
    return graph;
  }

  function timeline() {
    const buttons=shown.steps.map(r=>button("tick-"+r.tick,r.tick,()=>change({tick:r.tick}),
      {class:"tick"+(r.lost?" fatal":"")+(trial && r.tick===actual.first_loss?" edited":""),
        "aria-pressed":String(r.tick===at),"aria-label":turn(r.tick)+(r.lost?t(" · 首失"," · First loss"):"")}));
    const shortcuts=div("row wrap-actions",
      button("prev-tick",t("上一步","Previous"),()=>change({tick:at-1}),{disabled:at===1}),
      button("next-tick",t("下一步","Next"),()=>change({tick:at+1}),{disabled:at===last}),
      button("first-loss",t("定位首失","First loss"),()=>change({tick:shown.first_loss}),
        {disabled:shown.first_loss===null,class:"loss-button"}),
      button("first-diff",t("两臂首次分歧","First divergence"),()=>change({tick:x.first_difference,trial:-1}),
        {disabled:x.first_difference===null}));
    return div("timeline",div("tick-rail",buttons),shortcuts);
  }

  function display() {
    function status(side) {
      const trip=x[side];
      const flag=trip.first_loss ? t("首失 "+trip.first_loss,"Loss "+trip.first_loss) : null;
      return span("path-label",span("key "+side,arm(side)),name(trip.outcome),flag?span("critical",flag):null);
    }
    const sub=trial ? span("key trial",t("单步替换","One change")," · "+name(trial.outcome)) : null;
    return div("screen",
      div("row between",h3(arm(s.arm)+" · "+s.order+" · "+position(x.start)),
        tag(t("首次分歧 ","First divergence ")+number(x.first_difference))),
      div("path-legend",arms.map(status),sub),
      chart(),timeline(),
      p("note",t("色带标出这一步，菱形标出所选轨迹首次失去软着陆机会的动作。首次分歧只比较原来的两条轨迹。",
        "The band marks the selected action. The diamond marks the first loss on the selected path. First divergence compares the two original paths.")));
  }

  function failureText() {
    if (!x.possible) return name("infeasible");
    if (edge.lost) return u.barriers[explanation.barrier];
    if (!edge.viable) return t("此前已经无解","Already unrecoverable");
    return edge.end==="soft"?name("soft"):t("仍有软着陆路径","A soft landing is still possible");
  }

  function physicalDetail() {
    const {pre,post,barrier,needTime,needFuel,charge}=explanation;
    const line=(label,q,point,left)=>{
      const [h,v,f]=point;
      const height=v<0?t("制动所需高度至少 "+q.boundary,"Minimum braking height "+q.boundary):
        t("不越界的最高起点 "+q.boundary,"Highest start below the ceiling "+q.boundary);
      const geometry=t("，当前高度 "+h+"。",", current height "+h+".");
      const reach=q.blocked?t("即使不限步数和燃料也无解。","No route even with unlimited time and fuel."):
        t("最短 "+q.time+" 步，至少用油 "+q.fuel+"。尚有 "+left+" 步和 "+f+" 单位燃料。",
          "Shortest route "+q.time+" actions, minimum fuel "+q.fuel+". Available "+left+" actions and "+f+" fuel.");
      return p("note",b(label)," · ",height,geometry," ",reach);
    };
    const penalty=needTime===null?null:p("note",b(t("缺口","Shortfall"))," · ",
      t("时间 "+needTime+" 步，燃料 "+needFuel+"。","Time "+needTime+" actions, fuel "+needFuel+"."));
    const balance=charge===null||!post?null:p("note",b(t("高度余量","Height slack"))," · ",
      code(pre.clearance+" − "+charge+" = "+String(post.clearance).replace("-","−")),". ",
      t("只计算时间和燃料允许的下降距离。还要满足制动和上界条件。",
        "This distance uses the time and fuel limits. Braking space and the ceiling still matter."));
    return disclosure("physical-detail",t("逐步核对物理限制","Check the physical limits"),
      line(t("动作前","Before"),pre,edge.before,edge.left),
      post?line(t("动作后","After"),post,edge.after,edge.left-1):p("note",name(edge.end)),
      penalty,balance,barrier?p("note",b(u.barriers[barrier])):null);
  }

  function telemetry() {
    const item=(label,value)=>el("div",{},el("dt",{},label),el("dd",{},value));
    const cost=edge.need===null ? "—" : edge.need;
    const next=edge.end ? name(edge.end) : edge.next_need===null ? t("无解","None") : edge.next_need;
    const burn=span("burn",name("thrust")+" ",b(edge.action));
    const changed=trial && at===actual.first_loss;
    const record=[item(t("剩余步数","Actions left"),edge.left+" → "+(edge.left-1)),
      item(t("最低燃料","Minimum fuel"),cost+" → "+next),
      item(t("练习接触","Practice exposure"),name(edge.exposure)),
      item(t("表行","Table row"),name(edge.row)+" · G"+edge.group),
      item(t("合法动作","Affordable"),maskText(affordable(edge))),
      item(t("策略候选","Policy options"),maskText(offered(edge))),
      item(t("保留机会的动作","Actions keeping a path"),maskText(edge.viable))];
    return el("aside",{class:"telemetry"+(edge.lost?" loss-now":""),id:"step-detail","aria-live":"polite","aria-atomic":"true"},
      div("row between",h3(turn(at)+" / "+last),tag(changed ? t("假设替换","Override") : name(shown.outcome),
        changed?"sky":shown.outcome==="soft"?"mint":"rust")),
      p("state-order",t("高度、速度、燃料","Height, speed, fuel")),
      div("transition",code(position(edge.before)),burn,code(position(edge.after))),
      p(edge.lost?"boundary":"boundary plain",edge.lost ? t("首次失效 · ","First loss · ") : "",failureText()),
      el("dl",{class:"telemetry-list"},record),
      physicalDetail(),
      p("note",t("可解性在飞完后检查，不参与选动作。","Feasibility is checked after the flight and never selects an action.")));
  }

  function intervention() {
    if (!actual.first_loss) return null;
    const k=actual.first_loss;
    const lost=actual.steps[k-1];
    const original=button("actual-path",t("原路径","Actual path"),()=>change({trial:-1,tick:k}),
      {"aria-pressed":String(!trial)});
    const choices=actual.replacements.map(alt=>{
      const extra=alt.offered?t("候选内","Offered"):t("候选外","Outside options");
      return button("replace-"+alt.thrust,[b(lost.action+" → "+alt.thrust)," · "+extra+" · "+name(alt.outcome)],
        ()=>change({trial:alt.thrust,tick:k}),{"aria-pressed":String(s.trial===alt.thrust)});
    });
    return div("experiment",div("row",tag(t("探索","Exploratory"),"plum"),
      h3(t("只替换首失动作","Replace just the first loss"))),
      p("",turn(k)+" · "+position(lost.before)+" · "+name(lost.exposure)+" · "+name(lost.row)+" · "+
        u.barriers[actual.pressure.barrier]),
      p("note",t("在同一状态换成另一合法推力，再按原策略查询后续新状态。此假设不改变任何原成绩。",
        "Force one other affordable thrust there, then consult the original policy at every new state. These trials never change any recorded score.")),
      div("row wrap-actions",original,choices),
      trial ? p("intervention-status",t("图中选中替换路径 ","The selected path is hypothetical "),
        code(trial.actions)," · ",name(trial.outcome)," · ",t("替换后首失 ","New first loss "),number(trial.first_loss)) : null);
  }

  function details() {
    const flags=t("选中轨迹的全部动作","Every action on the selected path");
    const order=table(flags,[t("步","Act"),t("动作前","Before"),name("thrust"),t("动作后","After"),
      t("余时","Time left"),t("候选","Options"),t("保留机会","Preserve"),t("表行","Row"),t("接触","Exposure"),
      t("结果","Result")],
    shown.steps.map(r=>({cls:r.tick===at?"emphasis":r.lost?"loss-row":"",
      cells:[button("step-row-"+r.tick,r.tick,()=>change({tick:r.tick}),{class:"link"}),position(r.before),r.action,
        position(r.after),r.left,maskText(offered(r)),maskText(r.viable),name(r.row),name(r.exposure),
        r.lost ? t("首次失效","First loss") : r.end ? name(r.end) : r.keeps ? t("可解","Feasible") : t("无解","Lost")]})));
    const request=s.example ? "--panel "+cohort+" --example "+s.example :
      "--split "+s.split+" --student "+s.student+" --start "+x.start.join(" ");
    const command="python -S -B run.py altitude case "+request+" --step "+s.step+" --order "+s.order+" --replacements --json";
    const key=[s.split,"s"+s.student,"h"+s.height,"v"+s.speed,"f"+s.fuel,"t"+s.step,s.order].join("-");
    const delivery=button("export-case",t("下载两臂路径 JSON","Download paired paths (JSON)"),()=>{
      u.download("altitude-"+key+".json",JSON.stringify(x,null,2)+"\n","application/json");
    },{class:"solid"});
    const trace=div("case-proof",
      p("",t("这条命令会重建一个双人组，在核对练习记录和 21 帧后回放。路径文件包含两臂原结果及全部单步替换。",
        "Reconstruct one student pair and check all 21 checkpoints before replay. The file contains both original paths and every one-action trial.")),
      el("pre",{tabindex:0},code(command)),p("note",t("学生种子 ","Student seed "),code(x.seed),
        t(" · 练习 SHA-256 "," · Practice SHA-256 "),code(x.binding)));
    return div("path-details",disclosure("full-path",flags,order),
      div("row between",delivery,span("note",t("地址栏可保留当前组合。","The URL preserves the current selection."))),
      disclosure("case-command",t("命令与练习校验值","Command and practice digest"),trace));
  }

  function fuelMap() {
    const title=t("同高度、同初速度，改变燃料","Hold height and speed fixed, vary fuel");
    if (s.height<21) return div("fuel-map",h3(title),
      p("note",t("逐起点人数只统计高度 21–24 的可解网格。","Counts for individual starts cover the feasible grid at heights 21–24.")),
      button("to-high",t("改为高度 21","Set height to 21"),()=>change({height:21})));
    const points=panel.bands.high.coordinates.rows;
    const line=new Map(points.filter(row=>row[0]===s.height && row[1]===s.speed).map(row=>[row[2],row]));
    const chosen=line.get(s.fuel);
    if (Boolean(chosen)!==x.possible) throw new Error("grid entry");
    const choices=[["live",arm("live")],["peer",arm("peer")],["delta",t("人数差","Gap in students")],
      ["neither",name("neither")],["both_zero",name("both_zero")]];
    const cells=range(0,24).map(f=>{
      const row=line.get(f);
      let hits=null, shade="", text="—";
      if (row) {
        const [, , , , ,total,left,right,both,zero] = row;
        hits=({live:left,peer:right,delta:left-right,neither:total-left-right+both,both_zero:zero})[s.grid];
        const level=hits===0?0:Math.min(5,Math.ceil(5*Math.sqrt(Math.abs(hits)/total)));
        shade=(s.grid==="delta" ? (hits<0?"down":"up") : s.grid==="peer"?"blue":"up")+" tone-"+level;
        text=s.grid==="delta"?plus(hits):String(hits);
      }
      return button("fuel-"+f,[span("fuel-label",f),b(text)],()=>change({fuel:f}),
        {class:"fuel-cell "+(row?shade:"unavailable"),"aria-pressed":String(f===s.fuel),
          "aria-label":name("fuel")+" "+f+" · "+(row?text:name("infeasible"))});
    });
    let message=name("infeasible");
    if (chosen) {
      const [, , , , ,total,l,r,both,zero]=chosen;
      message=[arm("live")+" "+l+" / "+total+" ("+pct(l,total,2)+")",
        arm("peer")+" "+r+" / "+total+" ("+pct(r,total,2)+")",name("both")+" "+both,
        name("neither")+" "+(total-l-r+both),name("both_zero")+" "+zero].join(" · ");
    }
    return div("fuel-map",div("row between",h3(title),
      select("grid-metric",t("人数口径","Count"),choices,s.grid,v=>change({grid:v}))),
      p("note",cohort,t(" · 每格为末帧 720 名学生中的人数或人数差。上行为燃料，下行为人数。破折号表示无解，0 表示可解且计数为零。",
        " · Final checkpoint, 720 students. Fuel above, count or count difference below. A dash indicates infeasibility. Zero is an observed count.")),
      div("fuel-strip",cells),p("selected-fuel",b(position(x.start)+" · "),message));
  }

  const header=heading("02  /  "+cohort,t("软着陆机会在哪一步消失？","Which action closes the last path to a soft landing?"),
    t("沿同一人的两条轨迹逐步对照。即使机会已经消失，仍按原策略飞到终点。",
      "Follow one student under both curricula. Even after recovery becomes impossible, the original policy runs to termination."),
    "explorer-title");
  const label=div("row between",h3(t("按末帧结果选例","Final-checkpoint examples")),
    tabs("flight-cohort",t("回放样本","Replay cohort"),["NH","SH"].map(v=>[v,v]),cohort,ctx.chooseCohort));
  id("explorer").replaceChildren(header,div("paper replay",label,examples(),inputs(),orderList(),
    div("cockpit",display(),telemetry()),intervention(),details(),fuelMap()));
}

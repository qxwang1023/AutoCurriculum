/* Reproduction notes and exact local downloads. CSV strings are hashed before first display. */
function altitudeMaterials(ctx) {
  "use strict";
  const {ui:u,data,resources,reportText,reportHash} = ctx;
  const {t,id,n,arm,el,div,p,h3,code,button,table,heading,disclosure} = u;
  const primary=data.primary;
  function design() {
    const rows=[
      [t("策略","Policies"),t("教师 1127，燃料分箱 089。同一人接收实时课表和相邻同伴的课表，原有学生保持不变。",
        "Teacher 1127, fuel grouping 089. Each existing student follows a live curriculum and one from the adjoining partner.")],
      [t("高空网格","High grid"),t("高度 21–24，初速度 −4 至 +1，燃料 0–24。全部整数笛卡尔积 600 题，394 题可解。每个学生按相同次序评这些题。",
        "Heights 21–24, velocities −4 through +1, fuel 0–24. Of 600 integer combinations, 394 are feasible. Everyone faces the same ordered grid.")],
      [t("动力学","Dynamics"),t("扣推力 a，速度增加 a−1，高度加新速度。先判触地，速度不小于 −1 为软着陆。然后检查高度是否超过 40，最后判第 24 步超时。",
        "Spend thrust a, add a−1 to velocity, then add the new velocity to height. Contact comes first. Speed of −1 or higher is soft. Next check height above 40, then timeout at action 24.")],
      [t("五桶等权","Equal buckets"),t("按起始燃料减最低燃料，在 14、9、5、2 处分桶。每人先在桶内平均，再等权平均五桶、20 人和 36 个拆分。",
        "Bucket initial fuel minus minimum fuel at 14, 9, 5 and 2. Average within a bucket first, then equally across five buckets, 20 students and 36 splits.")],
      [t("规则","Action rule"),t("同一顺序用于空行和并列最高值。不同路径逐步查询各自的新状态。推力不得高于剩余燃料。",
        "Use one priority for both empty rows and tied maxima. Each branch queries its own new states. A thrust cannot exceed the remaining fuel.")],
      [t("不确定性","Uncertainty"),t("按拆分配对重抽 64,000 次，排序后取从零开始的 1,599 和 62,400 项。只用 36 个拆分，区间描述此网格下的跨拆分变异。",
        "Resample 36 intact paired splits 64,000 times. Sort and take zero-based ranks 1,599 and 62,400. The interval describes split variation for this fixed grid.")],
      [t("复核边界","Scope"),t("旧 SH 独立列出。原题和过渡高度有旧研究。网格作为起点的新颖性不能推出所有中间状态都未访问过。",
        "Historical SH stays separate. Earlier work covered the original and bridge heights. A novel launch need not be an unseen intermediate state.")]
    ];
    return disclosure("method",t("如何从起点得到主成绩","From launch to primary endpoint"),
      el("dl",{class:"method"},rows.map(([key,value])=>el("div",{},el("dt",{},key),el("dd",{},value)))));
  }

  function practice() {
    const title=t("原练习匹配检查","Practice matching checks");
    const fields=[
      [t("发题 · 平均总变差","Draws · mean total variation"),"≤ 0.030"],
      [t("发题 · 最大桶差","Draws · largest bucket gap"),"≤ 0.015"],
      [t("计费步 · 平均总变差","Steps · mean total variation"),"≤ 0.030"],
      [t("计费步 · 最大桶差","Steps · largest bucket gap"),"≤ 0.015"],
      [t("课表长度比","Schedule length ratio"),"≥ 0.970"],
      [t("题目总变差","Task total variation"),"≤ 0.030"]
    ];
    const summary=["NH","SH"].map(c=>data.panels[c].controls.practice.peer);
    const rows=fields.map(([what,limit],i)=>[what,limit,...summary.map(x=>x.values[i].toFixed(9))]);
    return disclosure("matching",title,
      p("",t("比较前不舍入。实时与同伴的练习匹配通过拆分数为 ","Passes before rounding, live versus peer "),
        summary.map((x,i)=>(i?"SH ":"NH ")+x.matched_splits+" / 36").join(" · ")),
      table(title,[t("全样本量","Pooled measure"),t("标准","Limit"),"NH","SH"],rows),
      p("note",t("先重建全部 NH 练习记录，核对旧的 355 题、21 帧和 16 套动作规则，之后才允许评估高空。重建不新增计费步数。",
        "Recover all NH practice histories, then check 355 original holdouts across 21 checkpoints and 16 rules before high starts are scored. Replay adds no new paid practice.")),
      el("p",{id:"page-replays",class:"note","data-pairs":ctx.completedPairs},
        t("本次打开页面以来，双人组重建次数 ","Pair reconstructions since opening this page "),n(ctx.completedPairs),
        t("，共重演 "," · "),n(160000*ctx.completedPairs),t(" 步。"," replay steps.")));
  }

  function splits() {
    const title=t("NH 主项的 36 个拆分","All 36 primary NH splits");
    const rows=primary.rows.map(row=>[row.split,...u.comparison({...row,denominator:primary.split_denominator},6).slice(0,3),
      n(row.delta)]);
    return disclosure("split-table",title,table(title,[u.name("split"),...u.columns.slice(0,3),
      t("差值分子","Gap numerator")],rows,"medium-table"),
      p("note",t("每个拆分的整数分母为 ","Integer denominator per split "),n(primary.split_denominator),
        t("，总分母为 "," · pooled denominator "),n(primary.denominator)));
  }

  function downloads() {
    const descriptions={
      rates:t("成绩与分层","Rates and strata"),omissions:t("各项删减","Omissions"),
      coordinates:t("394 个高空起点","394 high starts"),losses:t("首失分解","Loss contributions"),
      pairs:t("配对与接触","Pairs and exposure"),curves:t("21 帧变化","21 checkpoints")
    };
    const files=Object.keys(descriptions).map(key=>{
      const file="altitude_"+key+".csv", value=resources.tables[file];
      return button("download-"+key,[u.b(descriptions[key]),u.span("muted","CSV · "+n(value.rows)+t(" 行"," rows"))],
        ()=>u.download(file,value.text,"text/csv"),{class:"file"});
    });
    const all=button("download-report",[u.b(t("完整汇总","Full report")),u.span("muted","JSON · 1151")],
      ()=>u.download("altitude.json",reportText,"application/json"),{class:"file primary"});
    return div("downloads",h3(t("离线导出","Offline downloads")),div("file-grid",all,files),
      p("note",t("CSV 含整数分子、分母或原始计数。空单元格表示该项不适用或没有预定区间。优先顺序用 P012 等标识，以保留前导零。",
        "CSV files preserve integer totals or counts. Blank cells mark inapplicable quantities or intervals outside the plan. Prefixes such as P012 preserve leading zeroes.")));
  }

  function evidence() {
    const facts=[
      [t("程序标识","Program ID"),data.program],
      [t("封存索引提交","Index commit"),data.release.index_commit],
      [t("原始证据 SHA-256","Evidence SHA-256"),data.release.sha256],
      [t("重抽下标 SHA-256","Resampling indices SHA-256"),primary.bootstrap.indices],
      [t("完整汇总文件 SHA-256","Report file SHA-256"),reportHash]
    ];
    return disclosure("evidence",t("复现命令与摘要","Reproduction and digests"),
      p("",t("在含原始材料的项目根目录运行。前两条核对主项和页面，最后一条重建两组学生，耗时较长。",
        "Run at the project root with the archived inputs. The first two commands verify the endpoint and page. The last reconstructs both complete cohorts and takes longer.")),
      el("pre",{tabindex:0},code(["python -S -B run.py altitude summary",
        "python -S -B run.py altitude render --check",
        "python -S -B run.py altitude report --check --minutes 480"].join("\n"))),
      el("dl",{class:"method"},facts.map(([key,value])=>el("div",{},el("dt",{},key),el("dd",{},code(value))))));
  }
  id("materials").replaceChildren(heading("06  /  1151",t("定义、证据与复算","Definitions, evidence and reproduction"),
    t("页面在本机运行，无需联网。下载的表格和汇总在显示前已核对 SHA-256。",
      "The report runs locally without a network. Table and report downloads are checked against their SHA-256 digests before display."),"materials-title"),
    div("paper",downloads(),design(),practice(),splits(),evidence()));
  id("footer").replaceChildren(u.span("","AutoCurriculum · 034 / 1151"),
    u.span("",t("合成环境 · 仅限此次起点变化","Synthetic environment · This launch shift only")),
    button("back-top",t("返回顶部 ↑","Back to top ↑"),()=>ctx.go("top"),{class:"link"}));
}

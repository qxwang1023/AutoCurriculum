/* Supporting evidence. Changing these views cannot change the primary result. */
"use strict";
globalThis.ReplicationResults = (() => {
  const { $, T, text, el, table, arm, arms, fixed, rate, pp, delta, interval, ratio,
          integer, unit, tally, triple } = ReplicationLocale;
  const WTL = () => T("胜 / 平 / 负", "W / T / L");
  const pointUnit = () => T("差 · 百分点", "Gap · pp");
  const svgNS = "http://www.w3.org/2000/svg";

  function svg(name, attrs, content) {
    const x = document.createElementNS(svgNS, name);
    for (const [key, value] of Object.entries(attrs)) x.setAttribute(key, String(value));
    if (content !== undefined) x.textContent = content;
    return x;
  }

  function plot(data, active) {
    const box = $("plot");
    const width = Math.max(245, box.clientWidth), height = 220;
    const values = data.analysis.curves;
    const types = ["J", "S"];
    const gap = row => 100*row.delta/row.denominator;
    const rates = values.flatMap(v => types.map(key => gap(v[key])));
    const base = Math.min(0, ...rates);
    const ceiling = Math.max(0, ...rates);
    const rough = Math.max(1e-6, (ceiling-base)/4);
    const magnitude = 10**Math.floor(Math.log10(rough));
    const step = [1, 2, 2.5, 5, 10].map(x => x*magnitude).find(x => x >= rough);
    const lo = Math.floor(base/step), hi = Math.max(lo+1, Math.ceil(ceiling/step));
    const px = t => 46+t*(width-64)/20;
    const py = x => 15+(hi-x/step)*(height-45)/(hi-lo);
    const chart = svg("svg", {viewBox:"0 0 "+width+" "+height, role:"img",
      "aria-label":T("从零到四万步，实时减同伴的当帧和持续全成率差。用下方滑块读数。",
        "Current and sustained live minus peer gaps from 0 to 40,000 steps. Read values with the slider.")});
    const decimals = Math.max(0, -Math.floor(Math.log10(step))) + (step/magnitude === 2.5 ? 1 : 0);
    for (let g = lo; g <= hi; g++) {
      chart.append(svg("line", {x1:px(0), x2:px(20), y1:py(g*step), y2:py(g*step), class:g ? "grid" : "zero"}),
        svg("text", {x:38, y:py(g*step)+4, "text-anchor":"end"}, g ? fixed(g*step, decimals) : "0"));
    }
    for (let i = 0; i <= 20; i += 5) {
      chart.append(svg("text", {x:px(i), y:height-6, "text-anchor":"middle"}, i ? 2*i+"k" : "0"));
    }
    chart.append(svg("line", {x1:px(active), x2:px(active), y1:15, y2:height-30, class:"guide"}));
    for (const key of types) {
      const points = values.map((v, i) => px(i)+","+py(gap(v[key])));
      chart.append(svg("polyline", {class:"line-"+key, points:points.join(" "), fill:"none"}));
    }
    for (const key of types) {
      chart.append(svg("circle", {cx:px(active), cy:py(gap(values[active][key])),
        r:key === "J" ? 6 : 3.5, class:"dot-"+key}));
    }
    box.replaceChildren(chart);
  }

  function lessons(data, index) {
    const kind = $("lessonUnit").value;
    const rows = [], start = integer(2000*(index-1)), end = integer(2000*index);
    text("lessonRange", index ? T("练习窗口从 "+start+" 步到 "+end+" 步。右列为 "+end+" 步时的六序全成率。",
      "Practice from "+start+" to "+end+" steps. The last column shows the all-six rate at "+end+" steps.") :
      T("尚未开始练习。右列按初始策略计算。", "Before practice. The last column uses the initial policy."));
    function bar(x, key) {
      const cell = el("span", "lesson-bar "+key, rate(x,1,2));
      cell.style.setProperty("--share", 100*x+"%");
      return cell;
    }
    for (const [b,n] of ReplicationMath.widths.entries()) {
      for (const key of arms) {
        const series = data.practice.course[key];
        rows.push(["B"+(b+1)+" · "+arm(key),index ? bar(series[kind][index-1][b],key) : "–",
          bar(series.J[index][b]/(720*n),key)]);
      }
    }
    const share = kind==="draw" ? T("题目占比","Draw share") : T("步数占比","Step share");
    $("lessons").replaceChildren(table(T("分桶练习与留出成功率","Practice and test results by bucket"),
      [T("桶与组别","Bucket"),share,T("六序全成","All six")],rows,"lessons"));
  }

  function frame(data, index) {
    const point = data.analysis.curves[index];
    $("frame").value = String(index);
    $("frame").setAttribute("aria-valuetext", integer(point.steps) + T(" 步", " steps"));
    text("frameValue", integer(point.steps));
    const cells = row => ["J", "S"].map((key, i) => {
      const r = row[key], title = i ? T("持续", "Held") : T("当帧", "Now");
      return [title, rate(r.a, r.denominator, 4), rate(r.b, r.denominator, 4),
              delta(r.delta, r.denominator, 4)];
    });
    const labels = [T("六序", "All six"), ...arms.map(arm), pointUnit()];
    $("atFrame").replaceChildren(table(T("NH 选中检查点", "NH selected checkpoint"), labels, cells(point)));
    const old = data.historical.curves[index];
    $("shAtFrame").replaceChildren(table(T("SH 同一检查点", "SH at the same checkpoint"), labels, cells(old)));
    text("shStep", "SH · "+integer(old.steps)+T(" 步。两批学生和拆分不同，不能按编号配对。",
      " steps. The two samples use different students and splits. Their indices do not identify pairs."));
    lessons(data,index);
    plot(data, index);
  }

  function history(data, index) {
    const a = data.analysis;
    const area = a.areas.S;
    const old = data.historical.areas.S;
    text("shArea", T("旧 SH 的持续全成面积差为 ", "Prior SH sustained area gap ")+
      pp(old.delta,old.denominator)+unit()+" · 95% "+interval(data.historical.bootstrap.area_S,old.denominator));
    const value = pp(area.delta, area.denominator) + unit();
    const band = interval(a.bootstrap_S.interval, area.denominator);
    text("area", T("持续全成的归一化梯形面积差为 "+value+"。描述性 95% 区间 "+band+"。未达者保留在分母里。",
      "Normalized trapezoid area gap for sustained success "+value+". Descriptive 95% interval "+band+
      ". Nonattainers remain in the denominator."));
    const meanings = [
      ["ever", T("曾全成", "Ever passed all six")], ["lost", T("成功后丢失", "Later lost")],
      ["recovered", T("丢失后恢复", "Recovered")], ["lost_again", T("恢复后再失", "Lost again")],
      ["never", T("从未全成", "Never passed all six")], ["unattained", T("末帧未全成", "Missed at the end")]
    ];
    const rows = meanings.map(([key, label]) =>
      [label, ...arms.map(arm => integer(a.events[arm][key].total))]);
    $("events").replaceChildren(table(T("丢失与恢复次数", "Losses and recoveries"),
      [T("事件", "Event"), ...arms.map(arm)], rows));
    frame(data, index);
  }

  function orders(data, scope) {
    $("scope").value = scope;
    const [early, end] = data.analysis.margins.map(row => row.scopes[scope]);
    const rows = ReplicationMath.orders.map((name, i) => {
      const x = early.orders[i], y = end.orders[i];
      return [name, delta(x.delta, x.denominator), delta(y.delta, y.denominator),
              early.rank[i]+" → "+end.rank[i]];
    });
    rows.push([T("全成", "All six"), delta(early.joint.delta, early.joint.denominator),
               delta(end.joint.delta, end.joint.denominator), "–"]);
    const labels = [T("顺序", "Order"), "6k · pp", "40k · pp", T("排名", "Rank")];
    $("orderTable").replaceChildren(table(T("NH 单序差值与排名", "NH priority gaps and ranks"),
      labels, rows, "order-table"));
    const old = data.historical;
    const rank = (v, i) => 1 + v.deltas.filter(d => d > v.deltas[i]).length;
    const legacy = old.orders.map((name,i) => [name,
      ...old.margins.map(v => delta(v.deltas[i],old.primary.denominator)),
      old.margins.map(v => rank(v,i)).join(" → ")]);
    legacy.push([T("全成", "All six"), ...[3,20].map(i => delta(old.curves[i].J.delta,old.primary.denominator)), "–"]);
    $("shOrders").replaceChildren(table(T("SH 单序差值与排名", "SH priority gaps and ranks"),
      labels, legacy, "order-table"));
    const flips = data.analysis.reversals.filter(row => row.scope === scope && row.flipped).map(r => r.order);
    const flipped = flips.length ?
      T("从 6,000 步到末帧，差值变号的顺序为 ", "Orders with a sign reversal between 6,000 steps and the end include ")+
        flips.join(", ")+T("。", ".") :
      T("从 6,000 步到末帧，没有单序差值严格变号。", "No single-order gap changed strictly from one sign to the other.");
    text("orderTip", flipped+" "+T("只有空行与并列同时变化时的末帧全成属于主检验。",
      "Only the final intersection with both empty rows and ties varied is primary."));
    const [x, y] = data.choices.checkpoints.map(row => row.measures);
    const sizes = x.missed_by_210.raw, final = y.missed_by_210.raw;
    text("oneOrder", T("同时改变空行与并列时，210 成功但至少另一序失败的组合数，6,000 步时实时和同伴分别为 ",
      "With both row types varied, the numbers passing 210 while missing another order were ")+
      sizes.join(" / ")+T(" 个，末帧为 ", " at 6,000 steps and ")+final.join(" / ")+
      T(" 个。相等也不保证其他样本相等。", " at the end, live then peer. Equality here would be sample-specific."));
    const missTypes = [
      ["mixed", T("有成有败", "Some orders land")],
      ["divergent_miss", T("全败，路径不同", "All fail, paths differ")],
      ["unique_miss", T("全败，同路且每步唯一", "All fail, same path, unique best")],
      ["forced_miss", T("全败，同路且遇到空行", "All fail, same path, empty row")]
    ];
    const counts = missTypes.map(([kind, label]) => [label,
      ...arms.map(key => integer(data.independent.classifications[key].final[kind] ?? 0))]);
    counts.push([T("未全成合计", "Total with at least one miss"), ...y.six.raw.map(v=>integer(255600-v))]);
    $("missKinds").replaceChildren(table(T("NH 末帧未全成位置", "Final NH positions with a miss"),
      [T("六序表现", "Six-order outcome"), ...arms.map(arm)], counts));
    text("choices", T("允许每步重新选择优先级后，末帧六序都成功却仍存在失败路径的组合数为 ",
      "With a new priority allowed at every tick, final slots passing all six yet vulnerable to a failure numbered ")+
      y.adaptive_loss.raw.join(" / ")+T("。六序都失败但仍有成功路径的组合数为 ",
      ". Slots failing all six but still capable of landing numbered ")+y.adaptive_rescue.raw.join(" / ")+T("。", "."));
  }

  function omissionSummary(label, source, name) {
    const item = source[name];
    const span = ratio(item.least.final.value) + " " + T("到", "to") + " " + ratio(item.greatest.final.value);
    return T("删去任一"+label+"，差值为 "+span+" 个百分点。", "Omit one "+label+" and the gap ranges from "+span+" pp.");
  }

  function bucketEffects(data) {
    const rows = data.analysis.buckets.map(({bucket, width, final}) => {
      const dropped = data.grouped.bucket[bucket-1];
      return {bucket, width, dropped, count:final.delta, size:5*final.denominator};
    });
    const biggest = rows.reduce((a,b) => Math.abs(a.count)*b.size >= Math.abs(b.count)*a.size ? a : b);
    const label = "B"+biggest.bucket;
    const contribution = pp(biggest.count,biggest.size);
    const residual = ratio(biggest.dropped.value);
    const votes = tally(biggest.dropped.signs);
    const wins = biggest.dropped.signs[0];
    text("bucketLink", T("去掉 "+label+" 后，实时组赢 "+wins+" / 36 个拆分。逐桶查看 ↓",
      "Without "+label+", live wins "+wins+" of 36 splits. See each bucket ↓"));
    text("bucketEffect", T(label+" 对总差值的贡献绝对值最大，为 "+contribution+
      " 个百分点。若只看其余四桶，差值为 "+residual+" 个百分点，胜 / 平 / 负为 "+votes+"。",
      label+" made the largest contribution in absolute terms ("+contribution+
      " pp). With the other four buckets alone the gap is "+residual+" pp, with "+votes+" wins / ties / losses."));
    $("bucketOmissions").replaceChildren(table(T("四桶等权检查","Four-bucket comparisons"),
      [T("去掉","Omit"), T("每人题数","Starts per student"), T("净次数","Net passes"),
       T("原贡献","Contribution"), T("去掉后差值","Gap after omission"), WTL()],
      rows.map(({bucket,width,count,size,dropped}) => [
        "B"+bucket, String(width), String(count), delta(count,size),
        delta(...dropped.value), tally(dropped.signs)
      ]), "bucket-table"));
  }

  function sensitivity(data) {
    bucketEffects(data);
    const overlap = data.overlap;
    const n = integer(overlap.distinct);
    text("overlap", T("每个拆分里，355 个留出起点均未作为本组的练习起点。合计 12,780 个分配位置只涉及 "+n+
      " 个物理坐标，均在旧 SH 留出清单中出现过。新的是学生种子和题目分配，物理题库相同。",
      "Within each split, none of the 355 test launches starts a practice episode. The 12,780 assignments cover "+n+
      " distinct coordinates, all seen in prior SH tests. The student seeds and assignments are new. The physics are unchanged."));
    const metrics = data.concentration.final;
    const examples = [[15, 1, 6], [15, -4, 8], [4, 1, 3]];
    const base = data.primary;
    const rows = [[T("未删除", "Full"), "–", delta(base.delta, base.denominator), tally(base.signs)]];
    for (const [j, start] of examples.entries()) {
      const item = data.prior.find(row => ReplicationMath.equal(row.start, start));
      const name = "prior_"+(j+1);
      if (!item) {
        rows.push([triple(start), "0", "–", "–"]);
        continue;
      }
      const link = el("button", "text", triple(start));
      link.dataset.example = name;
      link.disabled = !Object.hasOwn(data.examples, name);
      rows.push([link, String(item.splits.length), el("span", "number", ratio(item.final.value)), tally(item.final.signs)]);
    }
    $("prior").replaceChildren(table(T("逐一删除先验起点", "Prior coordinate omissions"),
      [T("高 速 燃", "H V F"), T("次数", "Copies"), pointUnit(), WTL()], rows, "prior-table"));
    const trio = metrics.prior_together;
    text("together", T("三处一同删除后，差值为 ", "Removing all three together gives ")+
      ratio(trio.value)+unit()+" · "+WTL()+" "+tally(trio.signs)+T("。", "."));
    const single = metrics.coordinate;
    const few = single.fewest_wins;
    text("dropOne", omissionSummary(T("坐标", "coordinate"), metrics, "coordinate")+" "+
      T("最少 "+few.final.signs[0]+" 胜，一个这样的坐标为 ", "The fewest wins were "+few.final.signs[0]+", for example after dropping ")+
      triple(few.start)+T("。", "."));
    const pairs = data.coordinate_pairs;
    text("dropTwo", T("任意去掉两个坐标，共 ", "Across all ")+integer(pairs.n)+
      T(" 种组合，其中 ", " two-coordinate omissions, ")+integer(pairs.below_27)+
      T(" 种少于 27 胜，", " left fewer than 27 wins and ")+integer(pairs.nonpositive)+
      T(" 种均差不为正。", " left a nonpositive gap."));
    text("breadth", T("极值来自新样本内部搜索。删减结果只用于检查敏感性，原判据只应用于完整样本。",
      "Extremes are selected within the sample. Omissions measure sensitivity. Only the full panel is used for the registered decision."));
    const levels = [["student",T("学生","Student")], ["dyad",T("双人组","Pair")],
                    ["split",T("拆分","Split")], ["coordinate",T("坐标","Start")]];
    $("mass").replaceChildren(table(T("净贡献分布", "Net contributions"),
      [T("单位", "Unit"), T("正 / 零 / 负", "+ / 0 / −"), T("占正贡献一半", "Half of gains")],
      levels.map(([k, word]) => {
        const q = metrics.concentration[k];
        return [word, tally(q.signs), q.positive.half+" / "+q.positive.units];
      })));
    text("otherDrops", omissionSummary(T("拆分", "split"), metrics, "split")+" "+
      omissionSummary(T("双人组", "pair"), metrics, "dyad"));
  }

  function practice(data) {
    const p = data.primary;
    const rules = [
      ["draw_tv", T("抽题平均总变差", "Mean draw variation"), 0.03],
      ["step_tv", T("步数平均总变差", "Mean step variation"), 0.03],
      ["draw_gap", T("抽题最大桶差", "Largest draw gap"), 0.015],
      ["step_gap", T("步数最大桶差", "Largest step gap"), 0.015],
      ["overlap", T("供体平均重叠", "Mean donor overlap"), 0.97],
      ["task_tv", T("题目平均总变差", "Mean task variation"), 0.03]
    ];
    const rows = rules.map(([key, label, bound]) => {
      const x = p.practice[key], floor = key === "overlap";
      const pass = floor ? x >= bound : x <= bound;
      return [label, fixed(x, 6), (floor ? "≥ " : "≤ ")+bound,
        el("span", pass ? "positive" : "negative", pass ? T("通过","Pass") : T("未过","Fail"))];
    });
    const gate = table(T("全体练习匹配", "Pooled practice checks"),
      [T("检查项", "Measure"), T("实测", "Value"), T("门槛", "Limit"), T("判定", "Check")], rows);
    const summary = T("单独检查时，"+p.matched_splits+" 个拆分通过全部门槛。", p.matched_splits+
      " of 36 splits met all limits when checked separately.");
    $("gate").replaceChildren(gate, el("p", "", summary));
    const paid = data.practice.cost;
    const count = integer(paid.live.steps+paid.peer.steps);
    text("practiceCost", T("每人每臂 40,000 步，主比较共 "+count+
      " 步。实时训练同时生成要交换的课表，额外供体和探测均为零。验证重放另计。",
      "Each arm used 40,000 steps per student, "+count+" steps in total. Live practice generated the tapes. No extra donor or probe steps. Replays are accounted for separately."));
    const tape = data.practice.pooled.peer;
    text("padding", T("供体题目不够时循环使用末尾 256 题。发生在 "+tape.padded_runs+" 人，共 "+
      integer(paid.peer.total_tail_steps)+" 步。长课表未使用的题目共 "+integer(tape.unused)+" 个。",
      "When a donor tape ran short, the last 256 draws cycled. This affected "+tape.padded_runs+
      " students for "+integer(paid.peer.total_tail_steps)+" steps. Longer tapes left "+integer(tape.unused)+" draws unused."));
    const counts = [0, 0];
    for (const row of data.exposure.visits) {
      row.label.split("/").forEach((level, j) => { if (level === "exact") counts[j] += row.slots.total; });
    }
    text("visits", T("255,600 个留出位置中，实时组曾在练习中到达并做出动作的有 "+integer(counts[0])+
      " 个，同伴组有 "+integer(counts[1])+" 个。未用作起点的状态仍可能在途中出现。",
      "Of 255,600 test slots, "+integer(counts[0])+" live and "+integer(counts[1])+
      " peer slots were visited as decision states in practice. An unseen launch can occur during a training flight."));
    const h = el("h3", "", T("附加对照 · 固定课表", "Exploratory fixed course"));
    const c = data.clock;
    $("clockDetails").hidden = !c;
    if (!c) {
      $("fixed").replaceChildren(h, el("p", "", T("未完成。", "Incomplete.")));
      return;
    }
    const v = c.analysis.curves[20].J;
    const value = pp(v.delta, v.denominator)+unit();
    const ci = interval(c.bootstrap_J.interval, v.denominator);
    const pool = c.practice.pooled;
    const check = pool.adequate ? T("总体匹配通过。", "Pooled practice matched.") :
      T("总体匹配未通过。", "Pooled practice did not meet the limits.");
    const n = c.practice.matched_splits, control = rate(v.b,v.denominator);
    $("fixed").replaceChildren(h, el("p", "", T(
      "同一批学生另练 2,880 万步。固定课表末帧成功率为 "+control+"，实时减固定为 "+value+
      "，描述性 95% 区间 "+ci+"，"+WTL()+" 为 "+tally(v.signs)+"。"+check+
      "单独检查时有 "+n+" / 36 个拆分通过。这项探索不参与主判定。",
      "A separate 28.8 million steps on the same students gave a final fixed-course rate of "+control+
      ". The live minus fixed gap was "+value+" with a descriptive 95% interval of "+ci+
      " and W / T / L of "+tally(v.signs)+". "+check+" Checked individually, "+n+
      " of 36 splits met the limits. This comparison is outside the primary test.")));
    const one = (name, gap, values, ok) => [name, gap, ...values.map(x=>fixed(x,8)),
      el("span", ok ? "positive" : "negative", ok ? T("通过","Pass") : T("未过","Fail"))];
    const aggregate = [pool.draw.mean_tv,pool.draw.max_gap,pool.step.mean_tv,pool.step.max_gap];
    const bySplit = c.practice.by_split.map((r,i)=>one(r.split,
      delta(v.split[i],ReplicationMath.splitDenominator),r.values,r.matched));
    $("clockRows").replaceChildren(table(T("固定课表比较与四项匹配","Fixed course and four practice checks"),
      [T("拆分","Split"),pointUnit(),T("发题总变差","Draw TV"),T("发题桶差","Draw gap"),
        T("步数总变差","Step TV"),T("步数桶差","Step gap"),T("匹配","Match")],
      [one(T("总体","All"),delta(v.delta,v.denominator),aggregate,pool.adequate), ...bySplit], "clock-table"));
  }

  function evidence(data) {
    const entries = [
      ["json", T("完整结果", "Full results")], ["splits", T("拆分与匹配", "Splits and gates")],
      ["curves", T("曲线与面积", "Curves and areas")], ["orders", T("六种顺序", "Six priorities")],
      ["students", T("学生与供体", "Students and donors")], ["buckets", T("五个桶", "Five buckets")],
      ["events", T("丢失与恢复", "Loss and recovery")], ["coordinates", T("逐坐标删除", "Drop a start")],
      ["omissions", T("拆分与双人组", "Drop a split or pair")], ["exposure", T("练习接触", "Practice exposure")],
      ["cases", T("示例索引", "Case index")]
    ];
    $("fileButtons").replaceChildren(...entries.map(([key, title]) => {
      const b = el("button", "", title, el("span", "", key === "json" ? "JSON" : "CSV"));
      b.dataset.file = key;
      return b;
    }));
    const rows = [
      [T("训练与评分程序", "Study program"), data.program],
      [T("入组名单", "Enrollment"), data.enrollment],
      [T("主比较索引", "Primary index"), data.primary.evidence["index.bin"]]
    ];
    if (data.independent) {
      const n = data.independent.totals;
      text("pathCensus", T("独立核验范围为 "+integer(n.flights)+" 条飞行、"+integer(n.steps)+" 次动作。",
        "Independent audit coverage was "+integer(n.flights)+" flights and "+integer(n.steps)+" actions."));
      rows.push([T("主比较路径", "Primary paths"), data.independent.path_index]);
    } else text("pathCensus", T("无完整路径复核记录。", "Full path receipt unavailable."));
    $("digests").replaceChildren(...rows.flatMap(([key, value]) => [
      el("dt", "", key+" · SHA-256"), el("dd", "", value)
    ]));
  }

  function all(data, state) {
    history(data, state.frame);
    orders(data, state.scope);
    sensitivity(data);
    practice(data);
    evidence(data);
  }
  return Object.freeze({ plot, frame, orders, lessons, all });
})();

/* Show the predeclared mean and breadth criteria on distinct scales. */
"use strict";
globalThis.ReplicationOverview = (() => {
  const L = ReplicationLocale;
  const { $, T, el, text, radio, tone, pp, interval, rate, unit, tally, delta, table } = L;

  function title(reason) {
    const titles = {
      replicated: T("新学生复现了实时教师的六序优势", "The live teacher’s six-order advantage replicated"),
      mean_only_no_replication: T("平均差为正，获胜拆分不足 27 个", "Positive mean, fewer than 27 winning splits"),
      negative_mean_only: T("实时教师的平均成绩更低", "The live teacher had the lower mean"),
      opposite_direction: T("同伴课表在新学生中占优", "The peer course led with new students"),
      inconclusive: T("区间包含零，尚不能确定谁领先", "The interval includes zero. The direction remains uncertain"),
      inadequate_control: T("练习覆盖不匹配，复现证据不足", "Insufficient evidence because practice coverage differed")
    };
    if (!Object.hasOwn(titles, reason)) throw new Error("unknown decision");
    return titles[reason];
  }

  function forest(main, old) {
    const entries = [
      [T("新 NH", "New NH"), main, main.bootstrap.interval],
      [T("旧 SH", "Prior SH"), old, old.interval]
    ];
    const bounds = entries.flatMap(([, p, band]) => [...band, p.delta].map(x => 100*x/p.denominator));
    const lo = Math.min(0, ...bounds);
    const hi = Math.max(0, ...bounds);
    const pad = Math.max(0.0001, hi - lo) * 0.08;
    const left = lo - pad, right = hi + pad;
    const pos = x => 100 * (x - left) / (right - left);
    const target = $("intervals");
    target.replaceChildren();
    for (const [name, point, band] of entries) {
      const d = point.denominator;
      const [start, end, center] = [...band, point.delta].map(n => pos(100*n/d));
      const bar = el("div", "interval-bar");
      bar.setAttribute("aria-hidden", "true");
      const bandLine = el("i", "band");
      bandLine.style.left = start + "%";
      bandLine.style.width = (end-start) + "%";
      const dot = el("i", "estimate");
      dot.style.left = center + "%";
      bar.append(bandLine, dot);
      const caption = el("div", "band-label", el("strong", "", name),
        el("b", "number", pp(point.delta, d)), el("span", "number", interval(band, d)));
      target.append(el("div", "band-row", caption, bar));
    }
    target.style.setProperty("--zero", pos(0) + "%");
  }

  function votes(p, old) {
    const root = $("votes");
    root.replaceChildren();
    for (const [sample, result] of [["NH", p], ["SH", old]]) {
      const box = el("div", "voteline");
      const [w, t, l] = result.signs;
      const track = el("div", "vote-track");
      track.setAttribute("aria-hidden", "true");
      for (const [n, symbol, key] of [[w, "+", "positive"], [t, "=", "neutral"], [l, "−", "negative"]]) {
        for (let i = 0; i < n; ++i) track.append(el("i", key, symbol));
      }
      const label = T(w+" 胜 "+t+" 平 "+l+" 负", w+" W · "+t+" T · "+l+" L");
      box.append(el("b", "sample", sample), track, el("span", "count", label));
      root.append(box);
    }
    const guide = el("div", "threshold", el("span", "", T("27 胜门槛", "27-win cutoff")));
    root.append(guide);
    const passed = p.reason === "replicated";
    const summary = el("strong", passed ? "positive" : "caution", passed ?
      T("达到复现标准", "Replication criteria met") : T("未达到复现标准", "Replication criteria unmet"));
    const matched = p.matched ? T("练习匹配", "practice matched") : T("练习未匹配", "practice mismatch");
    const lower = T("下界 ", "lower bound ") + pp(p.bootstrap.interval[0], p.denominator);
    const wins = T(p.signs[0]+" 胜，需 27 胜", p.signs[0]+" wins, 27 required");
    $("criteria").replaceChildren(summary, " · ", [matched, lower, wins].join(" · "));
  }

  function headline(data) {
    const p = data.primary;
    const old = data.historical.primary;
    text("headline", title(p.reason));
    text("gap", pp(p.delta, p.denominator));
    $("gap").className = "number " + tone(p.delta);
    $("rates").replaceChildren(T("实时 ", "Live "), el("b", "number", rate(p.live, p.denominator)),
      "   ·   ", T("同伴 ", "Peer "), el("b", "number", rate(p.peer, p.denominator)));
    forest(p, old);
    votes(p, old);
  }

  function inspectPair(data, people, split, number) {
    const p = data.primary;
    const index = p.rows.findIndex(row => row.split === split);
    const j = 20*index + 2*(number-1), d = p.split_denominator/20;
    const pair = people.slice(j, j+2), row = p.rows[index];
    const gap = person => person.live.final-person.peer.final;
    const net = gap(pair[0])+gap(pair[1]);
    const local = row.delta-net;
    const total = (p.delta-row.delta)*9 + local*10;
    const counts = p.signs.slice();
    counts[1-Math.sign(row.delta)]--;
    counts[1-Math.sign(local)]++;
    const title = split + T(" · 第 "+number+" 对", " · Pair "+number);
    const header = el("h3", "line", title, delta(net, 2*d));
    const cols = [T("学生种子", "Student seed"), T("实时", "Live"), T("同伴", "Peer"), T("差", "Gap")];
    const scores = table(title, cols, pair.map(person => [String(person.seed), rate(person.live.final,d,4),
      rate(person.peer.final,d,4), delta(gap(person),d,4)]), "pair-scores");
    const reading = T("去掉这一对后，"+split+" 差值为 "+pp(local,18*d)+unit()+"，整体为 "+
      pp(total,9*p.denominator)+unit()+"。拆分胜 / 平 / 负为 ",
      "Omitting this pair gives "+pp(local,18*d)+unit()+" in "+split+" and "+pp(total,9*p.denominator)+
      unit()+" overall. Split W / T / L   ");
    const note = el("p", "pair-impact", reading, el("strong", "", tally(counts)), T("。", "."));
    $("pairDetail").replaceChildren(header, scores, note);
    for (const [key, item] of Object.entries(data.examples)) {
      const address = item.selection;
      if (address.split !== split || !pair.some(person => person.seed === address.seed)) continue;
      const link = el("button", "text", T("回放 ", "Replay ") + address.seed + " · " + L.exampleName(key));
      link.dataset.example = key;
      link.setAttribute("aria-controls","replay");
      $("pairDetail").append(link);
    }
    $("pairGrid").querySelectorAll("input").forEach(e => { e.checked = Number(e.value) === number; });
  }

  function pairs(data, people, split, number) {
    const p = data.primary, root = $("pairGrid");
    const start = 20*p.rows.findIndex(r => r.split === split);
    text("pairsTitle", split + T(" · 查看 20 名学生和 10 对课表交换", " · Inspect 20 students in 10 pairs"));
    root.replaceChildren();
    for (let i = 0; i < 10; i++) {
      const a = people[start+2*i], b = people[start+2*i+1];
      const diff = a.live.final+b.live.final-a.peer.final-b.peer.final;
      const content = el("span", "pair-score", el("b", "", String(i+1)), delta(diff,p.split_denominator/10,4));
      const description = T("第 "+(i+1)+" 对", "Pair "+(i+1)) + " · " + pp(diff,p.split_denominator/10) + unit();
      root.append(radio("pair", i+1, i+1 === number, content, description));
    }
    inspectPair(data, people, split, number);
  }

  function inspect(data, split, people, pair) {
    const p = data.primary;
    const point = p.rows.find(r => r.split === split);
    if (!point) throw new Error("split not found");
    const i = p.rows.indexOf(point), d = p.split_denominator;
    const label = point.delta > 0 ? T("实时领先", "Live leads") :
                  point.delta < 0 ? T("同伴领先", "Peer leads") : T("精确平局", "Exact tie");
    const title = el("h3", "line", point.split+" · "+label, delta(point.delta, d));
    const detail = table(T("拆分结果", "Split results"),
      [T("训练步", "Steps"), T("实时", "Live"), T("同伴", "Peer")],
      [["40,000", rate(point.live, d), rate(point.peer, d)]]);
    const balance = el("p", "", T("学生胜 / 平 / 负　", "Students W / T / L   "), el("b", "", tally(point.signs)));
    const early = data.analysis.curves[3].J, area = data.analysis.areas.S;
    const rows = [
      [T("6,000 步全成", "All six at 6,000"), delta(early.split[i], d)],
      [T("40,000 步全成", "All six at 40,000"), delta(point.delta, d)],
      [T("持续全成面积", "Sustained area"), delta(area.split[i], area.denominator / 36)]
    ];
    const changes = table(T("拆分差值", "Split differences"), [T("实时减同伴", "Live minus peer"), T("百分点", "pp")], rows);
    const check = point.matched ? T("本拆分练习匹配", "Practice matched in this split") :
                                  T("本拆分练习未匹配", "Practice unmatched in this split");
    const status = el("p", "note", el("strong", "", check), " · ",
      T("主判定使用全体匹配。", "The primary decision uses the full panel."));
    $("splitDetail").replaceChildren(title, detail, balance, changes, status);
    $("splitGrid").querySelectorAll("input").forEach(e => { e.checked = e.value === split; });
    pairs(data, people, split, pair);
  }

  function splits(data, split, people, pair) {
    const p = data.primary, root = $("splitGrid");
    root.replaceChildren();
    const bound = Math.max(1, ...p.rows.map(r => Math.abs(r.delta)));
    for (const row of p.rows) {
      const signed = pp(row.delta, p.split_denominator);
      const bar = el("span", "mini-track", el("i"));
      bar.setAttribute("aria-hidden", "true");
      bar.firstChild.style.width = 50 * Math.abs(row.delta) / bound + "%";
      const overview = el("span", "mini " + tone(row.delta),
        el("b", "", row.split), el("span", "number", pp(row.delta, p.split_denominator, 4)), bar);
      const description = row.split + " " + signed + unit() + T("，学生胜平负 ", ", student wins, ties, losses ") + tally(row.signs);
      root.append(radio("split", row.split, row.split === split, overview, description));
    }
    inspect(data, split, people, pair);
  }
  return Object.freeze({headline, splits, inspect, inspectPair});
})();

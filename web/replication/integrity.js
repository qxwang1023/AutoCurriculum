/* Cross-check the unrounded data before rendering any decision or replay. */
"use strict";
globalThis.ReplicationChecks = (() => {
  const M = ReplicationMath;
  const {ensure, equal, signs, denominator, orders, bootstrap} = M;
  const digest = x => typeof x === "string" && /^[0-9a-f]{64}$/.test(x);
  const sum = xs => xs.reduce((a, b) => a + b, 0);
  const integer = Number.isSafeInteger;

  function difference(r, d = denominator) {
    ensure(r.denominator === d && [r.a,r.b].every(n => integer(n) && n >= 0 && n <= d) &&
      r.delta === r.a-r.b && r.split.length === 36 &&
      r.split.every(x => integer(x) && Math.abs(x) <= d/36) &&
      sum(r.split) === r.delta && equal(r.signs, signs(r.split)), "unpaired rates");
    if (Object.hasOwn(r, "both")) {
      ensure([r.a_only, r.b_only, r.both, r.neither].every(x => integer(x) && x >= 0) &&
        r.both+r.a_only === r.a && r.both+r.b_only === r.b &&
        r.a+r.b_only+r.neither === d, "mismatched overlap");
    }
  }

  function timeline(analysis) {
    const grid = analysis.curves;
    ensure(grid.length === 21, "checkpoint count");
    for (const [i, row] of grid.entries()) {
      ensure(row.steps === 2000*i, "checkpoint steps");
      difference(row.J);
      difference(row.S);
      for (const k of ["a","b"]) {
        ensure(row.S[k] <= row.J[k] && (!i || row.S[k] >= grid[i-1].S[k]) &&
          (i < 20 || row.S[k] === row.J[k]), "sustained rates");
      }
    }
    for (const key of ["J","S"]) {
      const area = analysis.areas[key];
      difference(area, denominator*40);
      const integral = f => sum(grid.map((v,i) => (i && i < 20 ? 2 : 1) * f(v[key])));
      for (const k of ["a","b","delta"]) ensure(area[k] === integral(row => row[k]), "integrated rate");
      ensure(area.split.every((x,j) => x === integral(row => row.split[j])), "integrated split");
    }
  }

  function measures(analysis) {
    timeline(analysis);
    ensure(equal(bootstrap(analysis.areas.S.split), analysis.bootstrap_S.interval),
      "area resampling");
    for (const key of analysis.arms) {
      const evt = analysis.events[key];
      ensure(evt.ever.total + evt.never.total === 255600 &&
        evt.ever.total >= evt.lost.total && evt.lost.total >= evt.recovered.total &&
        evt.recovered.total >= evt.lost_again.total &&
        evt.unattained.total === 255600 - analysis.unweighted_counts[key==="live" ? "a" : "b"],
        "event totals");
    }
    ensure(analysis.margins.length === 2, "order checkpoints");
    for (const [j, frame] of analysis.margins.entries()) {
      ensure(frame.steps === [6000,40000][j], "order checkpoint");
      for (const key of ["empty","tie","both"]) {
        const set = frame.scopes[key];
        difference(set.joint);
        ensure(equal(set.orders.map(r => r.order),orders), "order labels");
        for (const [i,r] of set.orders.entries()) {
          difference(r);
          ensure(set.rank[i] === 1+set.orders.filter(x => x.delta > r.delta).length &&
            r.a >= set.joint.a && r.b >= set.joint.b, "order ranks");
        }
      }
      const actual = frame.scopes.both.joint;
      const expected = analysis.curves[j ? 20 : 3].J;
      ensure(actual.a === expected.a && actual.b === expected.b &&
        equal(actual.split,expected.split), "intersection differs from curve");
    }
  }

  function course(practice, analysis, gate) {
    const material = practice.course, names = ["live","peer"];
    for (const [i,arm] of names.entries()) {
      const track = material[arm], side = i ? "b" : "a";
      for (const key of ["draw","step","J","S"]) {
        const rows = track[key];
        ensure(rows.length===21 && rows.every(row=>row.length===5),"incomplete practice display");
        for (const [t,row] of rows.entries()) {
          if (key==="draw" || key==="step") {
            ensure(row.every(x=>Number.isFinite(x) && x>=0 && x<=1) &&
              Math.abs(sum(row)-1)<1e-12,"course shares");
            continue;
          }
          ensure(row.every((x,b)=>integer(x) && x>=0 && x<=720*M.widths[b]) &&
            sum(row.map((x,b)=>x*(M.unit/M.widths[b])))===analysis.curves[t][key][side],
            "course counts");
          if (key==="S") ensure(row.every((x,b)=>x<=track.J[t][b] && (!t || x>=rows[t-1][b]) &&
            (t!==20 || x===track.J[t][b])),"sustained bucket counts");
        }
      }
      for (const [b,row] of analysis.buckets.entries()) {
        ensure(row.early[side]===track.J[3][b] && row.final[side]===track.J[20][b] &&
          row.width===M.widths[b],"displayed bucket rates");
        for (const key of ["J","S"]) {
          const area = sum(track[key].map((r,i)=>r[b]*(i && i<20 ? 2 : 1)));
          ensure(area===row["area_"+key][side],"displayed bucket area");
        }
      }
    }
    for (const key of ["draw","step"]) {
      const gaps = material.live[key].map((row,t)=>row.map((x,b)=>x-material.peer[key][t][b]));
      const full = gaps.pop();
      const tvs = gaps.map(r=>sum(r.map(Math.abs))/2);
      const measure = practice.pooled[key];
      ensure(full.every((x,b)=>Math.abs(x-measure.gaps[b])<1e-12) &&
        tvs.every((x,t)=>Math.abs(x-measure.windows[t])<1e-12) &&
        Math.abs(sum(tvs)/20-gate[key+"_tv"])<1e-12 &&
        Math.abs(Math.max(...full.map(Math.abs))-gate[key+"_gap"])<1e-12,"practice window gates");
    }
  }

  function example(label, record, main, memo) {
    M.validateCase(record, memo);
    const s = record.selection;
    const row = main.rows.find(x => x.split === s.split);
    ensure(row && row.history === record.outcomes && digest(record.outcomes) &&
      integer(s.member) && s.member > 0 && s.member <= 20 &&
      integer(s.seed) && integer(s.partner) && s.seed !== s.partner && s.frame === 20 &&
      s.scope === "both", "case link");
    const a = record.arms.live, b = record.arms.peer;
    if (label === "live_only") ensure(a.J[20] && !b.J[20], "live example");
    else if (label === "peer_only") ensure(!a.J[20] && b.J[20], "peer example");
    else if (label === "unique_failure") {
      const item = record.arms[record.strict_arm];
      ensure(item && orders.every(o => item.paths[o].strict && item.paths[o].terminal !== "soft" &&
        !item.relative_to_012[o]), "unique example");
    } else {
      const coordinates = {prior_1:[15,1,6], prior_2:[15,-4,8], prior_3:[4,1,3]};
      ensure(Object.hasOwn(coordinates, label) && equal(s.start, coordinates[label]), "prior case");
    }
  }

  function fixedPractice(practice, names) {
    const limits = [.03,.015,.03,.015];
    function within(values) {
      ensure(values.length===4 && values.every(x => Number.isFinite(x) && x>=0 && x<=1),
        "fixed course measurements");
      return values.every((x,i)=>x<=limits[i]);
    }
    const checks = practice.by_split;
    ensure(names.length===36 && equal(checks.map(r=>r.split),names) &&
      checks.every(r=>r.matched===within(r.values)) &&
      practice.matched_splits===checks.filter(r=>r.matched).length,"fixed course splits");
    const pool = practice.pooled;
    const values = [];
    for (const key of ["draw","step"]) {
      const {windows,gaps,mean_tv,max_gap} = pool[key];
      ensure(windows.length===20 && windows.every(x=>Number.isFinite(x) && x>=0 && x<=1) &&
        gaps.length===5 && gaps.every(x=>Number.isFinite(x) && Math.abs(x)<=1) &&
        Math.abs(sum(gaps))<1e-12 && Math.abs(sum(windows)/20-mean_tv)<1e-12 &&
        Math.max(...gaps.map(Math.abs))===max_gap, "fixed course distribution");
      values.push(mean_tv,max_gap);
    }
    ensure(pool.adequate===within(values), "fixed course pooled match");
  }

  function validate(data) {
    ensure(data.study === "1150" && data.schema === 1 && data.version === "033" &&
      digest(data.program) && digest(data.enrollment), "study identity");
    const p = data.primary, old = data.historical.primary;
    M.validatePrimary(p);
    ensure(Object.values(p.evidence).every(digest) && digest(p.evidence["index.bin"]), "index");
    measures(data.analysis);
    const end = data.analysis.curves[20].J;
    ensure(end.a === p.live && end.b === p.peer && equal(end.split,p.rows.map(row => row.delta)),
      "endpoint curve");
    difference(old);
    timeline(data.historical);
    const earlier = data.historical;
    ensure(equal(earlier.orders, orders) && earlier.margins.length === 2 &&
      equal(earlier.bootstrap.area_S, bootstrap(earlier.areas.S.split)), "032 reference tables");
    for (const [j,entry] of earlier.margins.entries()) {
      const row = earlier.curves[j ? 20 : 3];
      const [live, peer] = entry.ordered;
      ensure(entry.steps === row.steps && entry.deltas.length === 6 && live.length === 6 && peer.length === 6 &&
        entry.deltas.every((v,i) => integer(live[i]) && integer(peer[i]) &&
          live[i] >= row.J.a && peer[i] >= row.J.b &&
          live[i] <= denominator && peer[i] <= denominator && v === live[i]-peer[i]), "032 order table");
    }
    ensure(old.a === 4498126912425 && old.b === 4491832114195 && equal(old.signs,[27,2,7]) &&
      equal(old.interval, [3726845096,9065591264]) && equal(bootstrap(old.split),old.interval) &&
      equal(data.historical.curves[20].J.split, old.split), "032 reference");
    ensure(data.overlap.distinct === 1780 && data.overlap.launches === 12780 &&
      data.overlap.distinct_in_old_sh.sealed === data.overlap.distinct, "overlap");
    const practice = data.practice;
    course(practice,data.analysis,p.practice);
    ensure(practice.pooled.adequate === p.matched && p.matched_splits === practice.matched_splits &&
      practice.cost.live.steps === 28800000 && practice.cost.peer.steps === 28800000 &&
      !practice.extra_schedule_steps && !practice.extra_donors && !practice.probes, "practice cost");
    ensure(data.coordinate_pairs.n === 1780*1779/2 && data.concentration.final.coordinate.n === 1780 &&
      data.prior.length === 3 && data.prior.every(q => q.splits.length === 7 && sum(q.final.signs) === 36),
      "omission coverage");
    if (data.clock !== null) {
      measures(data.clock.analysis);
      const {analysis, practice:course, bootstrap_J:draws} = data.clock;
      const final = analysis.curves[20].J;
      ensure(final.a===p.live && digest(data.clock.index) &&
        analysis.curves.every((r,i)=>["J","S"].every(k=>r[k].a===data.analysis.curves[i][k].a)) &&
        course.cost.clock.steps===28800000 && course.cost.clock.students===720 &&
        !course.extra_schedule_steps && !course.extra_donors && !course.probes, "different clock panel");
      ensure(draws.draws===64000 && draws.indices===p.bootstrap.indices &&
        equal(draws.ranks,[1599,62400]) && equal(bootstrap(final.split),draws.interval),
        "fixed course resampling");
      fixedPractice(course,p.rows.map(r=>r.split));
    }
    const memo = new Map();
    const examples = Object.entries(data.examples);
    ensure(examples.length > 0 && examples.length <= 6, "missing examples");
    for (const [key, item] of examples) example(key, item, p, memo);
    return true;
  }

  return Object.freeze({ validate, timeline, difference, fixedPractice });
})();

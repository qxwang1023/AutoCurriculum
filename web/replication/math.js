/* Deterministic local checks. Pure JavaScript, shared between the offline page and Node. */
(function (global) {
  "use strict";
  const orders = Object.freeze(["012", "021", "102", "120", "201", "210"]);
  const widths = Object.freeze([107, 89, 71, 53, 35]);
  const gcd = (a, b) => b === 0 ? a : gcd(b, a % b);
  const unit = widths.reduce((a, b) => a * (b / gcd(a, b)), 1);
  const splitDenominator = unit * 100;
  const denominator = splitDenominator * 36;
  const safe = Number.isSafeInteger;
  const sum = values => values.reduce((a, b) => a + b, 0);
  const equal = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
  const signs = list => [1, 0, -1].map(s => list.filter(x => Math.sign(x) === s).length);

  function ensure(ok, label) {
    if (!ok) throw new Error(label);
  }

  // CPython seeds the generator with the low-to-high 32-bit limbs of a positive
  // integer. The registered bootstrap seed fits in a single unsigned limb.
  function randomSource(seed) {
    ensure(safe(seed) && seed > 0 && seed < 2 ** 32, "draw seed");
    const words = new Uint32Array(624);
    const mixed = x => x ^ (x >>> 30);
    words[0] = 19650218;
    for (let i = 1; i < 624; ++i) {
      words[i] = Math.imul(1812433253, mixed(words[i - 1])) + i;
    }
    let cursor = 1;
    for (const stage of [0, 1]) {
      const multiplier = stage ? 1566083941 : 1664525;
      for (let k = 0; k < 624 - stage; ++k) {
        const p = mixed(words[cursor - 1]);
        words[cursor] = (words[cursor] ^ Math.imul(multiplier, p)) + (stage ? -cursor : seed);
        if (++cursor === 624) {
          words[0] = words[623];
          cursor = 1;
        }
      }
    }
    words[0] = 0x80000000;
    cursor = 624;
    function next() {
      if (cursor === 624) {
        for (let i = 0; i < 624; ++i) {
          const value = (words[i] & 0x80000000) | (words[(i + 1) % 624] & 0x7fffffff);
          words[i] = words[(i + 397) % 624] ^ (value >>> 1) ^ (value & 1 ? 0x9908b0df : 0);
        }
        cursor = 0;
      }
      let x = words[cursor++];
      x ^= x >>> 11;
      x ^= (x << 7) & 0x9d2c5680;
      x ^= (x << 15) & 0xefc60000;
      return (x ^ (x >>> 18)) >>> 0;
    }
    return () => ((next() >>> 5) * 67108864 + (next() >>> 6)) / 9007199254740992;
  }

  function bootstrap(values, witness) {
    ensure(values.length === 36 && values.every(x => safe(x) && Math.abs(x) <= 40 * splitDenominator),
      "split sum range");
    const sample = randomSource(2612281149);
    const results = new Float64Array(64000);
    for (let draw = 0; draw < results.length; ++draw) {
      let total = 0;
      for (let j = 0; j < 36; ++j) {
        const index = Math.floor(sample() * 36);
        if (witness) witness[draw * 36 + j] = index;
        total += values[index];
      }
      results[draw] = total;
    }
    results.sort();
    return [results[1599], results[62400]];
  }

  function matched(gate) {
    const fields = ["draw_tv", "draw_gap", "step_tv", "step_gap", "overlap", "task_tv"];
    ensure(fields.every(k => Number.isFinite(gate[k]) && gate[k] >= 0 && gate[k] <= 1),
      "practice fields");
    return gate.draw_tv <= 0.03 && gate.draw_gap <= 0.015 &&
           gate.step_tv <= 0.03 && gate.step_gap <= 0.015 &&
           gate.overlap >= 0.97 && gate.task_tv <= 0.03;
  }

  function decide(interval, tally, adequate) {
    const [low, high] = interval;
    const [wins, , losses] = tally;
    ensure(safe(low) && safe(high) && low <= high && tally.length === 3 &&
      tally.every(x => safe(x) && x >= 0) && sum(tally) === 36 && typeof adequate === "boolean",
      "decision inputs");
    if (!adequate) return ["unresolved", "inadequate_control"];
    if (low > 0) return wins >= 27 ? ["gain", "replicated"] : ["unresolved", "mean_only_no_replication"];
    if (high < 0) return losses >= 27 ? ["loss", "opposite_direction"] : ["unresolved", "negative_mean_only"];
    return ["unresolved", "inconclusive"];
  }

  function validatePrimary(main, recompute = true) {
    ensure(main.rows.length === 36 && main.denominator === denominator &&
      main.split_denominator === splitDenominator, "panel size");
    const checkStudents = tally => tally.length === 3 && tally.every(x => safe(x) && x >= 0) && sum(tally) === 20;
    main.rows.forEach((row, j) => {
      ensure(row.split === "NH" + String(j + 1).padStart(2, "0") && checkStudents(row.signs),
        "split identifiers or student signs");
      ensure([row.live, row.peer].every(x => safe(x) && x >= 0 && x <= splitDenominator) &&
        row.delta === row.live - row.peer && row.matched === matched(row.gate), "paired evidence");
    });
    const totals = ["live", "peer", "delta"].map(k => sum(main.rows.map(row => row[k])));
    const studentSigns = [0, 1, 2].map(j => sum(main.rows.map(row => row.signs[j])));
    const vector = main.rows.map(row => row.delta);
    const tally = signs(vector);
    ensure(equal(totals, [main.live, main.peer, main.delta]) && equal(tally, main.signs) &&
      equal(studentSigns, main.student_signs) &&
      main.matched_splits === main.rows.filter(x => x.matched).length, "aggregate totals");
    const passed = matched(main.practice);
    const drawing = main.bootstrap;
    ensure(passed === main.matched && drawing.draws === 64000 &&
      equal(drawing.ranks, [1599, 62400]), "practice or interval specification");
    const interval = recompute ? bootstrap(vector) : drawing.interval;
    ensure(equal(interval, drawing.interval) &&
      equal(decide(interval, tally, passed), [main.decision, main.reason]), "registered decision");
    return { interval, tally, totals, passed };
  }

  function choose(mask, fuel, order, scope = "both") {
    ensure(orders.includes(order) && ["both", "empty", "tie"].includes(scope), "order rule");
    ensure(safe(mask) && safe(fuel) && fuel >= 0 && fuel <= 24 && mask >= 0 &&
      mask < (2 << Math.min(fuel, 2)), "illegal decision mask");
    if ((scope === "empty" && mask) || (scope === "tie" && !mask)) order = "012";
    return [...order].map(Number).find(a => a <= fuel && (!mask || (mask & (1 << a))));
  }

  function transition(state, thrust, left) {
    const [h, v, fuel] = state;
    ensure(state.length === 3 && [h, v, fuel, thrust, left].every(safe) &&
      h > 0 && h <= 40 && v >= -32 && v <= 31 && fuel >= 0 && fuel <= 24 &&
      thrust >= 0 && thrust <= Math.min(fuel, 2) && left > 0 && left <= 24, "illegal step");
    const speed = v + thrust - 1;
    const height = h + speed;
    let result = "";
    if (height <= 0) result = speed >= -1 ? "soft" : "crash";
    else if (height > 40) result = "escape";
    else if (left === 1) result = "timeout";
    return { after: [Math.max(height, 0), speed, fuel - thrust], end: result };
  }

  function options(state, left, memo) {
    const key = [...state, left].join("/");
    if (memo.has(key)) return memo.get(key);
    const viable = [];
    for (let a = 0; a <= Math.min(state[2], 2); ++a) {
      const { after, end } = transition(state, a, left);
      if (end === "soft" || (!end && options(after, left - 1, memo).length)) viable.push(a);
    }
    memo.set(key, viable);
    return viable;
  }

  function firstDifferent(first, second) {
    const a = first.moves, b = second.moves;
    for (let j = 0; j < Math.min(a.length, b.length); ++j) {
      ensure(equal(a[j].state, b[j].state), "prefix state");
      if (a[j].action !== b[j].action) return j + 1;
    }
    ensure(a.length === b.length && first.terminal === second.terminal, "prefix terminal");
    return null;
  }

  function validateCase(item, memo = new Map()) {
    const at = item.selection;
    ensure(orders.includes(item.order) && safe(at.frame) && at.frame >= 0 && at.frame <= 20 &&
      at.step === at.frame * 2000 && safe(at.bucket) && at.bucket > 0 && at.bucket <= 5 &&
      safe(at.index) && at.index >= 0 && at.index < widths[at.bucket - 1], "example address");
    for (const arm of ["live", "peer"]) {
      const side = item.arms[arm];
      const rows = side.paths;
      let hits = 0;
      for (const order of orders) {
        const trace = rows[order];
        ensure(trace.moves.length > 0 && trace.moves.length <= 24, "empty trajectory");
        let state = at.start, fatal = null, strict = true;
        for (let i = 0; i < trace.moves.length; ++i) {
          const m = trace.moves[i];
          ensure(m.tick === i + 1 && equal(state, m.state) &&
             choose(m.mask, state[2], order, at.scope) === m.action, "flight decision");
          const { after, end } = transition(state, m.action, 24 - i);
          ensure(equal(after, m.after) && end === m.end &&
            Boolean(end) === (i === trace.moves.length - 1), "trajectory ending");
          if (end) ensure(end === trace.terminal, "terminal class");
          const feasible = options(state, 24 - i, memo);
          ensure(equal(feasible, m.safe), "viable actions");
          ensure((feasible.length > 0) === (fatal === null), "feasibility changed without a decision");
          if (fatal === null && !feasible.includes(m.action)) fatal = i + 1;
          strict = strict && [1, 2, 4].includes(m.mask);
          state = after;
        }
        ensure(strict === trace.strict && fatal === trace.fatal &&
          (fatal === null) === (trace.terminal === "soft"), "first irreversible decision");
        hits += Number(trace.terminal === "soft");
        ensure(side.relative_to_012[order] === firstDifferent(rows["012"], trace), "order divergence");
      }
      ensure(side.success_count.length === 21 && side.success_count[at.frame] === hits &&
        side.J.length === 21 && side.S.length === 21, "case history");
      let prior = 1;
      for (let i = 20; i >= 0; --i) {
        const n = side.success_count[i];
        ensure(safe(n) && n >= 0 && n <= 6 && side.J[i] === Number(n === 6), "six-way event");
        prior &= side.J[i];
        ensure(side.S[i] === prior, "suffix event");
      }
      const first = side.J.indexOf(1), held = side.S.indexOf(1);
      const losses = [], recoveries = [];
      for (let j = 1; j < 21; ++j) {
        if (side.J[j] < side.J[j-1]) losses.push(j);
        if (side.J[j] > side.J[j-1] && j !== first) recoveries.push(j);
      }
      ensure(side.first === (first < 0 ? null : first) && side.durable === (held < 0 ? null : held) &&
        equal(losses,side.losses) && equal(recoveries,side.recoveries), "case milestones");
    }
    for (const order of orders) {
      ensure(item.first_between[order] === firstDifferent(item.arms.live.paths[order],
        item.arms.peer.paths[order]), "between-arm divergence");
    }
    return true;
  }

  global.ReplicationMath = Object.freeze({
    orders, widths, unit, splitDenominator, denominator, ensure, equal, signs, randomSource,
    bootstrap, matched, decide, validatePrimary, validateCase, choose, transition, options, firstDifferent
  });
})(globalThis);

/* Reconstruct one reciprocal pair in memory. The report builder inserts the exact
   033 sampler, population and practice sources at the three markers below. */
function altitudeTrainer(guard) {
  "use strict";
  if (!guard) guard = () => {};

  function assert(value, reason = "practice") {
    if (!value) throw new Error(reason);
  }
  assert.deepEqual = (left, right) => assert(JSON.stringify(left) === JSON.stringify(right), "training widths");

  async function sha(text) {
    assert(globalThis.crypto && globalThis.crypto.subtle, "Web Crypto");
    const digest = await globalThis.crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
    return Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("");
  }

  /* SAMPLER_033 */

  function shuffled(spec) {
    // The population solver is confined to original task generation, outside the learner.
    /* POPULATION_033 */

    const rng = new Sampler(spec.seed);
    return population().map(source => {
      rng.shuffle(source);
      return source;
    });
  }

  const order = (a, b) => a[0]-b[0] || a[1]-b[1] || a[2]-b[2];
  async function exerciseList(spec) {
    const train = shuffled(spec).map(source => source.slice(2 * Math.floor(source.length / 5)).sort(order));
    assert(await sha(JSON.stringify(train) + "\n") === spec.train, "practice list");
    return train;
  }

  async function exerciseStreams(first, second) {
    const entries = new Map();
    const roles = ["gate", "feedback", "teacher", "start-0", "start-1", "start-2", "start-3", "start-4"];
    for (const seed of [first, second]) {
      for (const role of seed === first ? ["student", ...roles] : ["student"]) {
        const description = JSON.stringify([seed, role]);
        entries.set(description, BigInt("0x" + await sha(description)));
      }
    }
    return function (seed, role) {
      const key = JSON.stringify([seed, role]);
      assert(entries.has(key), "unregistered stream");
      return new Sampler(entries.get(key));
    };
  }

  function courses(tasks, profile, first, second, stream) {
    /* PRACTICE_033 */

    const ids = [first, second];
    const live = ids.map(s => train(tasks, profile, "live", s, first));
    const tapes = live.map(s => s.records.map(([b, n]) => [b, n]));
    const peer = ids.map((s, j) => train(tasks, profile, "peer", s, first, tapes[1-j]));
    return [...live, ...peer];
  }

  function physical(h, v, f) {
    return 25 * (64*h + v + 32) + f;
  }

  function address(h, v, f) {
    const g = f < 4 ? f : (f+2)**2 >= 4*h + 2*v*v + 1 ? 5 : 4;
    return 512*h + 8*(v+32) + g;
  }

  function decisions(snapshot, i) {
    assert(snapshot.step === i * 2000 && (snapshot.q.length === 0) === (i === 0), "snapshot");
    let previous = 0;
    return snapshot.q.map(([h, v, g, q0, q1, q2]) => {
      const row = 512*h + 8*(v+32) + g;
      assert(row > previous && g >= 0 && g <= 5, "row order");
      previous = row;
      const values = [q0, q1, q2].slice(0, g+1);
      const best = Math.max(...values);
      const mask = values.reduce((bits, q, action) => q === best ? (bits | (1 << action)) : bits, 0);
      assert(mask > 0 && mask < 8, "maximizers");
      return row * 8 + mask;
    });
  }

  function detach(student, tasks) {
    const seen = new Map(), firstRow = new Map();
    let step = 0;
    for (const [bucket, task, commands, terminal] of student.records) {
      let [h, v, f] = tasks[bucket][task];
      let end = "";
      for (const code of commands) {
        assert(!end && /^[012]$/.test(code) && Number(code) <= f, "action");
        const id = physical(h, v, f), row = address(h, v, f);
        ++step;
        if (!seen.has(id)) seen.set(id, step);
        if (!firstRow.has(row)) firstRow.set(row, step);
        const a = Number(code);
        v += a-1;
        h += v;
        f -= a;
        if (h <= 0) end = v === -1 ? "soft" : "crash";
        else if (h > 40) end = "escape";
      }
      if (!end && commands.length === 24) end = "timeout";
      assert((end || step === 40000) && end === terminal && commands.length <= 24, "episode end");
    }
    assert(step === 40000 && student.steps === step && student.snapshots.length === 21, "incomplete practice");
    const frames = student.snapshots.map(decisions);
    const tables = frames.map((entries, i) => {
      const table = new Map(entries.map(word => [Math.floor(word / 8), word % 8]));
      for (const [row, when] of firstRow) {
        assert(table.has(row) === (when <= 2000*i), "unexplained row");
      }
      return table;
    });
    assert(firstRow.size === tables[20].size, "unexpected final row");
    const paid = [...seen.keys()].sort((a,b) => a-b);
    const proof = [student.seed, student.method, student.records, frames, paid];

    function inspect(state, frame = 20) {
      const [h, v, f] = state;
      assert(state.length === 3 && state.every(Number.isInteger)
        && h >= 1 && h <= 40 && v >= -32 && v <= 31 && f >= 0 && f <= 24
        && Number.isInteger(frame) && frame >= 0 && frame <= 20, "unqueryable state");
      const table = tables[frame];
      const row = address(h, v, f);
      const mask = table.get(row) ?? 0;
      const exact = (seen.get(physical(h, v, f)) ?? Infinity) <= 2000*frame;
      assert((!exact || mask) && (mask >> (Math.min(f, 2)+1)) === 0, "illegal row");
      return {mask, exposure: exact ? "exact" : mask ? "alias" : "absent", group: row % 8};
    }
    return {proof, member: Object.freeze({seed: student.seed, arm: student.method, inspect})};
  }

  async function restore(name, spec, profile, dyad) {
    guard();
    const pilot = name === "PT01";
    assert(pilot || /^(NH|SH)(0[1-9]|[12]\d|3[0-6])$/.test(name), "split");
    assert(spec.seeds.length === (pilot ? 2 : 20) && spec.seeds.every(Number.isSafeInteger)
      && new Set(spec.seeds).size === spec.seeds.length && Number.isSafeInteger(spec.seed), "people");
    assert(Number.isInteger(dyad) && dyad >= 0 && dyad < spec.seeds.length/2 && spec.seals.length === spec.seeds.length/2,
      "pair");
    assert(profile.length === 20 && profile.every(row => row.length === 5
      && row.every(p => Number.isFinite(p) && p >= 0) && Math.abs(row.reduce((a,b)=>a+b)-1) < 1e-12), "profile");
    const [first, second] = spec.seeds.slice(2*dyad, 2*dyad+2);
    const tasks = await exerciseList(spec);
    const stream = await exerciseStreams(first, second);
    guard();
    const students = courses(tasks, profile, first, second, stream).map(s => detach(s, tasks));
    const seal = await sha(JSON.stringify(["AutoCurriculum/1151/review/1", name, first, second,
      students.map(s => s.proof)]));
    assert(seal === spec.seals[dyad], "practice commitment");
    guard();
    return Object.freeze(students.map(s => s.member));
  }

  // Presentation only. The trainer and simulator never see these membership queries.
  restore.holdout = async function (name, spec, digest) {
    guard();
    assert(/^(NH|SH)(0[1-9]|[12]\d|3[0-6])$/.test(name) && Number.isSafeInteger(spec.seed), "panel");
    const items = shuffled(spec).map(list => list.slice(0, Math.floor(list.length / 5)).sort(order));
    assert(await sha(JSON.stringify(items) + "\n") === digest, "original holdout");
    const members = new Set(items.flat().map(s => physical(...s)));
    assert(members.size === 355, "holdout size");
    return state => members.has(physical(...state));
  };
  return Object.freeze(restore);
}

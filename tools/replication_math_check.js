/* Offline verification of the empirical draws, sufficient counts and case trajectories. */
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
require("../web/replication/math.js");
require("../web/replication/integrity.js");
require("../web/replication/crosscheck.js");
const M = globalThis.ReplicationMath;
const checks = globalThis.ReplicationChecks;
const root = path.resolve(__dirname, "..");
const start = Date.now();
const seconds = Number(process.env.AC_CHECK_SECONDS || "90");
const read = file => fs.readFileSync(path.join(root, file));
const json = file => JSON.parse(read(file).toString("utf8"));
const digest = data => crypto.createHash("sha256").update(data).digest();

function guard() {
  assert(!fs.existsSync(path.join(root, "STOP_REQUESTED")), "STOP_REQUESTED preserved");
  assert((Date.now() - start) / 1000 < Math.min(145, seconds), "timing bound");
  assert(process.memoryUsage().rss < 900 * 1024 ** 2, "memory bound");
}

// Each layer starts before a thrust, including paths that have already lost
// the ability to land. Send every state and its feasible set to the parent.
function physicalOptions() {
  let states = new Map();
  const key = ([h,v,f]) => (64*h+v+32)*25+f;
  for (let h=1;h<=16;h++) for (let v=-4;v<=1;v++) for (let f=0;f<=24;f++) {
    states.set(key([h,v,f]), [h,v,f]);
  }
  const rows = [], cache = new Map();
  for (let left=24;left;left--) {
    guard();
    const block = Buffer.alloc(4*states.size), next = new Map();
    let i = 0;
    for (const id of Array.from(states.keys()).sort((a,b)=>a-b)) {
      const state = states.get(id), [h,v,f] = state;
      const bits = M.options(state,left,cache).reduce((x,a)=>x | (1<<a),0);
      block.set([h,v+32,f,bits],i);
      i += 4;
      for (let a=0;a<=Math.min(f,2);a++) {
        const {after,end} = M.transition(state,a,left);
        if (!end) next.set(key(after),after);
      }
    }
    rows.push(block.toString("base64"));
    states = next;
  }
  guard();
  assert.equal(states.size,0);
  return rows;
}

function reference() {
  const source = "report/retention.json";
  const manifest = json("versions/032/manifest.json");
  assert.equal(digest(read(source)).toString("hex"), manifest.outputs[source]);
  const old = json(source).summary;
  checks.timeline(old);
  checks.difference(old.primary);
  const sequence = Buffer.alloc(64000 * 36);
  const actual = M.bootstrap(old.primary.split, sequence);
  assert.deepEqual(actual, old.primary.interval);
  assert.equal(digest(sequence).toString("hex"),
    "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f");
  assert.deepEqual(M.signs(old.primary.split), [27, 2, 7]);
  assert.equal(M.denominator, old.primary.denominator);
  assert.deepEqual(M.bootstrap(old.areas.S.split), old.bootstrap.area_S);
  assert.deepEqual(M.decide(actual, [27, 2, 7], true), ["gain", "replicated"]);
  assert.deepEqual(M.decide(actual, [26, 3, 7], true), ["unresolved", "mean_only_no_replication"]);
  assert.deepEqual(M.decide([0, 1], [36, 0, 0], true), ["unresolved", "inconclusive"]);
  assert.deepEqual(M.decide([1, 1], [36, 0, 0], false), ["unresolved", "inadequate_control"]);
  assert.deepEqual(M.decide([-1, -1], [0, 0, 36], true), ["loss", "opposite_direction"]);
  assert.deepEqual(M.decide([-1, -1], [0, 12, 24], true), ["unresolved", "negative_mean_only"]);
  assert.throws(() => M.bootstrap([0]));
  assert.throws(() => M.matched({}));
  console.log("032 paired indices, both bootstrap intervals and decision boundaries agree.");
}

function hand() {
  const start = [1, 0, 2];
  assert.deepEqual(M.orders.map(o => M.choose(5, 2, o)), [0, 0, 0, 2, 2, 2]);
  assert.deepEqual(M.options(start, 24, new Map()), [0, 1]);
  assert.deepEqual(M.transition(start, 0, 1), { after: [0, -1, 2], end: "soft" });
  assert.deepEqual(M.transition([1, -1, 0], 0, 1), { after: [0, -2, 0], end: "crash" });
  assert.equal(M.transition([40, 0, 2], 2, 1).end, "escape");
  assert.equal(M.transition([40, 0, 2], 1, 1).end, "timeout");
  assert.throws(() => M.transition(start, 3, 1));
  assert.throws(() => M.choose(2, 0, "012"));
  assert.throws(() => M.choose(1, 0, "100"));
  assert.equal(M.choose(0, 2, "210", "tie"), 0);
  assert.equal(M.choose(0, 2, "210", "empty"), 2);
  assert.equal(M.choose(1, 0, "210"), 0);
  assert.equal(M.choose(0, 0, "210"), 0);
  const {layerGraph,path:trace} = require("./replication_branching");
  const ties = new Map([["2/0/3",3],["2/0/2",3],["2/0/1",1],
    ["1/-1/3",2],["1/-1/1",2],["1/-1/2",1]]);
  const check = (initial, lookup, expected, wanted, actions) => {
    const land = M.orders.map(order=>{
      let state = initial;
      for (let left=24;left>0;--left) {
        const next = M.transition(state,M.choose(lookup(...state),state[2],order),left);
        if (next.end) return Number(next.end==="soft");
        state = next.after;
      }
      assert.fail("missing terminal");
    });
    assert.deepEqual(land,expected);
    const node = layerGraph([initial],lookup,guard).keys[0];
    const moves = trace(node,wanted);
    assert.deepEqual(moves.map(m=>m.action),actions);
    return node;
  };
  check([2,0,2],()=>0,[0,0,0,0,0,0],"land",[0,1]);
  check([2,0,3],(...p)=>ties.get(p.join("/")) || 0,[1,1,1,1,1,1],"miss",[1,0,0]);
  check([1,-1,1],()=>3,[0,0,1,1,0,1],"land",[1]);
  const final = check([1,0,23],(h,v,f)=>f?2:0,[1,1,1,1,1,1],"land",[...Array(23).fill(1),0]);
  assert.throws(()=>trace(final,"miss"));
  const hover = check([1,0,24],()=>2,[0,0,0,0,0,0],"miss",Array(24).fill(1));
  assert.equal(trace(hover,"miss").at(-1).end,"timeout");
  assert.throws(()=>layerGraph([[1,0,0]],()=>2));
  assert.throws(()=>layerGraph([[0,0,0]],()=>0));
  const {compare} = require("./replication_decisions");
  function fixture(points) {
    const table = new Uint8Array(41*64*8);
    for (const [h,v,f,mask] of points) table[h*512+(v+32)*8+f] = mask;
    return table;
  }
  const good = fixture([[2,0,3,1],[1,-1,3,2]]);
  const poor = fixture([[2,0,3,2],[2,0,2,1],[1,-1,2,1]]);
  for (const order of M.orders) {
    assert.deepEqual(compare(good,poor,[2,0,3],order,new Map()), [1,3,1,-1,2,0,1,6,0,"crash"]);
  }
  for (const mask of [0,1,3,5]) {
    assert.deepEqual(compare(fixture([[1,-2,2,4]]),fixture([[1,-2,2,mask]]),[1,-2,2],"012",new Map()),
      [1,1,1,-2,2,0,mask,4,mask===1?0:2,"crash"]);
  }
  assert.deepEqual(compare(fixture([[1,0,2,1]]),fixture([[1,0,2,4]]),start,"210",new Map()),
    [1,1,1,0,2,2,4,3,1,"crash"]);
  assert.throws(()=>compare(good,good,[2,0,3],"012",new Map()));
  console.log("Hand paths, scopes, empty rows, final-tick priority and invalid masks checked.");
}

function deletions() {
  const {prepare,pairs} = require("./replication_deletions");
  const sections = Array.from({length:36},(_,j)=>{
    const groups = M.widths.map((n,b)=>Array.from({length:n},(_,i)=>
      [b+1,Math.floor(i/10)-5,i%10,0]));
    // One contribution in the first split. Two starts in the same bucket
    // never appear together. All remaining starts occur in every split.
    groups[0][0] = [10+j%2,0,10,Number(j===0)];
    const people = Array(20).fill(0);
    if (!j) people[0] = M.unit/107;
    return {groups,people};
  });
  const sample = prepare({sections});
  const census = pairs(sample);
  assert.equal(sample.rows.length,356);
  assert.equal(census.n,356*355/2);
  assert.equal(census.nonpositive,355);
  assert.equal(census.below_27,census.n);
  assert.deepEqual(census.histogram,[[0,36,0,355],[1,35,0,census.n-355]]);
  const digest = crypto.createHash("sha256"), record = Buffer.alloc(14);
  for (const [j,left] of sample.rows.entries()) {
    for (const right of sample.rows.slice(j+1)) {
      const drop = [left,right];
      const a = M.widths[left.b]-1, b = M.widths[right.b]-1;
      const shared = left.b===right.b && !(left.key[0]===10 && right.key[0]===11);
      const scale = a*(shared?a-1:b);
      const hit = !drop.some(q=>q.key[0]===10);
      const n = 107-drop.filter(q=>q.b===0 && q.key[0]!==11).length;
      const x = BigInt(M.unit)*BigInt(scale)*BigInt(hit);
      assert.equal(x%BigInt(n),0n);
      record.writeBigInt64BE(x/BigInt(n));
      record.writeUInt32BE(scale,8);
      record[12] = Number(hit);
      record[13] = 36-record[12];
      digest.update(record);
    }
  }
  assert.equal(census.digest,digest.digest("hex"));
  sections[0].groups[0][1] = sections[0].groups[0][2];
  assert.throws(()=>prepare({sections}),/repeated start/);
  console.log("All 63,190 synthetic two-start deletions agree, including non-overlapping assignments.");
}

function rawPanel(report) {
  const {primary:main, program, clock} = report;
  const base = "runs/1150/";
  const roster = json("configs/replication-roster.json");
  assert.equal(roster.identity, report.enrollment);
  const students = [];
  let previous = Buffer.alloc(32);
  const identity = Buffer.from(program, "hex");
  assert.equal(identity.length, 32);
  function take(file, label, size) {
    guard();
    const data = read(base + file);
    assert.equal(data.length, size);
    const mark = typeof label === "string" ? Buffer.from(label) : Buffer.from([label]);
    assert.deepEqual(data.subarray(0, mark.length), mark);
    const body = data.subarray(0, -32);
    previous = digest(Buffer.concat([Buffer.from("AutoCurriculum/1150/1\0"), identity,
      Buffer.from(file + "\0"), previous, body]));
    assert.deepEqual(previous, data.subarray(-32));
    return body.subarray(mark.length);
  }
  function gate(data, actual) {
    const keys = ["draw_tv", "draw_gap", "step_tv", "step_gap", "overlap", "task_tv"];
    keys.forEach((key, j) => assert.equal(data.readDoubleBE(8 * j), actual[key]));
  }
  function link(name) {
    assert.equal(previous.toString("hex"), main.evidence[name]);
  }
  assert.deepEqual(take("manifest.bin", "R150", 68), identity);
  const trained = [], outputs = [], transcripts = [];
  for (let i = 1; i <= 36; ++i) {
    const key = String(i).padStart(2, "0");
    const record = take("T" + key + ".bin", i, 113);
    transcripts.push(record.subarray(0, 32));
    gate(record.subarray(32), main.rows[i-1].gate);
    trained.push(previous);
  }
  assert.deepEqual(take("training.bin", "T150", 68), digest(Buffer.concat(trained)));
  link("training.bin");
  const seal = take("verified.bin", "V150", 116);
  assert.deepEqual(seal.subarray(0, 32), digest(Buffer.concat(transcripts)));
  gate(seal.subarray(32), main.practice);
  link("verified.bin");
  for (let i = 1; i <= 36; ++i) {
    const observed = main.rows[i-1];
    const file = "Y" + String(i).padStart(2, "0") + ".bin";
    const raw = take(file, i, 265);
    outputs.push(previous);
    assert.equal(raw.subarray(0, 32).toString("hex"), observed.history);
    const counts = raw.subarray(32);
    let live = 0, peer = 0;
    const totals = M.widths.map(() => [0,0]);
    const differences = [];
    for (let j = 0; j < 20; j++) {
      const person = {seed:roster.splits[observed.split].seeds[j], live:0, peer:0};
      for (let b = 0; b < 5; b++) {
        const index = j * 10 + 2 * b, n = M.widths[b], factor = M.unit / n;
        assert(counts[index] <= n && counts[index+1] <= n);
        totals[b][0] += counts[index];
        totals[b][1] += counts[index+1];
        person.live += factor * counts[index];
        person.peer += factor * counts[index+1];
      }
      differences.push(person.live-person.peer);
      students.push(person);
      live += person.live;
      peer += person.peer;
    }
    for (const [b,[a,c]] of totals.entries()) {
      assert.equal(a-c, report.analysis.buckets[b].final.split[i-1]);
    }
    assert.equal(live, observed.live);
    assert.equal(peer, observed.peer);
    assert.deepEqual(M.signs(differences), observed.signs);
  }
  assert.deepEqual(take("index.bin", "Y150", 68), digest(Buffer.concat(outputs)));
  link("index.bin");
  console.log("All 76 primary records, 3,600 count pairs and individual signs agree.");
  if (clock) {
    const trainedClock = [], clockTags = [];
    for (let i=1; i<=6; i++) {
      const group = take("F0"+i+".bin", i, 225);
      trainedClock.push(group);
      clockTags.push(previous);
    }
    assert.deepEqual(take("clock.bin", "C150", 68), digest(Buffer.concat(clockTags)));
    const verified = take("clock-verified.bin", "D150", 100);
    assert.deepEqual(verified.subarray(0,32), digest(Buffer.concat(trainedClock)));
    const pool = clock.practice.pooled;
    for (const [k,u] of ["draw","step"].entries()) {
      assert.equal(verified.readDoubleBE(32+16*k),pool[u].mean_tv);
      assert.equal(verified.readDoubleBE(40+16*k),pool[u].max_gap);
    }
    const scored = take("clock-index.bin", "F150", 88);
    for (const [b,row] of clock.analysis.buckets.entries()) {
      assert.equal(scored.readUInt32BE(32+4*b),row.final.b);
    }
    assert.equal(previous.toString("hex"), clock.index);
    assert.deepEqual(M.bootstrap(clock.analysis.curves[20].J.split),clock.bootstrap_J.interval);
    console.log("Nine fixed-course records, verified training, coverage, five counts and interval agree.");
  }
  return students;
}

function validateReport(report) {
  guard();
  checks.validate(report);
  const learners = rawPanel(report);
  guard();
  const memo = new Map();
  for (const [label, item] of Object.entries(report.examples)) {
    M.validateCase(item, memo);
    const broken = JSON.parse(JSON.stringify(item));
    broken.arms.live.paths["210"].moves[0].action = 7;
    assert.throws(() => M.validateCase(broken, memo));
    const changed = JSON.parse(JSON.stringify(item));
    changed.arms.peer.losses.push(21);
    assert.throws(() => M.validateCase(changed, memo), /case milestones/);
    console.log(label, "both policies and twelve paths checked");
    guard();
  }
  for (const mutate of [
    m => m.rows.pop(), m => m.rows[4].delta++, m => m.rows.reverse(),
    m => m.bootstrap.interval[0]--, m => m.matched = !m.matched, m => m.practice.step_tv = null,
    m => m.signs[1]++, m => m.student_signs[0]++, m => m.reason = "unknown"
  ]) {
    const item = JSON.parse(JSON.stringify(report.primary));
    mutate(item);
    assert.throws(() => M.validatePrimary(item));
  }
  console.log("NH arithmetic, bootstrap and nine report corruption controls passed.");
  return learners;
}

if (require.main === module && process.argv.length === 3 && process.argv[2] === "--viability") {
  process.stdout.write(JSON.stringify(physicalOptions()));
} else if (require.main === module) {
  guard();
  const args = process.argv.slice(2);
  assert(args.length === 0 || (args.length === 1 && ["--old-only","--preview"].includes(args[0])));
  reference();
  hand();
  deletions();
  if (args[0] !== "--old-only") {
    const folder = args.length ? ".work/replication-browser/preview/" : "report/";
    const data = json(folder+"replication.json");
    const learners = validateReport(data);
    const index = json(folder+"replication_index.json");
    assert.equal(index.program,data.program);
    assert.equal(index.enrollment,data.enrollment);
    assert.equal(index.evidence,data.primary.evidence["index.bin"]);
    assert.equal(index.clock,data.clock?.index ?? null);
    for (const [name,entry] of Object.entries(index.outputs)) {
      assert(/^replication(_[a-z]+)?\.(json|csv|html)$/.test(name));
      assert.equal(digest(read(folder+name)).toString("hex"),entry.sha256);
    }
    const names = Object.keys(index.outputs).filter(k => /^replication_[a-z]+\.csv$/.test(k));
    const tables = Object.fromEntries(names.map(k => [k,read(folder+k).toString("utf8")]));
    const audit = globalThis.ReplicationTables.validate;
    const students = audit(data,tables);
    assert.equal(students.length,720);
    assert.deepEqual(students.map(r=>({seed:r.seed, live:r.live.final, peer:r.peer.final})),learners);
    for (const mutate of [
      row => { row.occurrences--; },
      row => { row.signs[0]--; row.signs[1]++; },
      row => { row.value[0]++; }
    ]) {
      const bucket = structuredClone(data.grouped.bucket);
      mutate(bucket[4]);
      assert.throws(() => audit({...data, grouped:{...data.grouped,bucket}},tables), /omission/);
    }
    console.log("Rejected incorrect bucket coverage, split votes and a changed omission gap.");
    for (const mutate of [
      counts => { delete counts.unique_miss; },
      counts => { counts.unique_miss--; counts.mixed++; },
      counts => { counts.unique_land--; counts.unique_miss++; },
      counts => { counts.invalid = counts.unique_miss; delete counts.unique_miss; }
    ]) {
      const independent = structuredClone(data.independent);
      mutate(independent.classifications.peer.final);
      assert.throws(() => audit({...data,independent},tables), /flight/);
    }
    console.log("Rejected missing, substituted and miscounted flight classes.");
    if (data.clock) {
      for (const mutate of [
        p => { p.by_split.reverse(); },
        p => { p.by_split[7].values.pop(); },
        p => { p.by_split[8].matched = !p.by_split[8].matched; },
        p => { p.pooled.adequate = !p.pooled.adequate; },
        p => { p.pooled.step.windows[5] += .001; },
        p => { p.pooled.draw.max_gap += .001; },
        p => { p.matched_splits--; }
      ]) {
        const practice = structuredClone(data.clock.practice);
        mutate(practice);
        assert.throws(()=>checks.fixedPractice(practice,data.primary.rows.map(r=>r.split)),/fixed course/);
      }
      console.log("Rejected seven inconsistencies in fixed-course matching.");
    }
    assert.throws(() => audit(data,{...tables,"replication_curves.csv":"stale\n"}));
    // A changed integer must still fail when row and column counts look right.
    const fields = {students:"peer_final", splits:"early_delta", events:"slots", exposure:"live_only",
      cases:"ticks", curves:"delta_18", buckets:"control", omissions:"remaining_delta",
      coordinates:"area_S_denominator", orders:"wins"};
    for (const [table,field] of Object.entries(fields)) {
      guard();
      const file = "replication_"+table+".csv";
      const rows = tables[file].split("\n");
      const column = rows[0].split(",").indexOf(field);
      assert(column>=0);
      const row = rows[1].split(",");
      row[column] = String(BigInt(row[column])+1n);
      rows[1] = row.join(",");
      assert.throws(() => audit(data,{...tables,[file]:rows.join("\n")}));
    }
    console.log("Rejected a short file and ten single-cell corruptions.");
    console.log("Cross-checked all ten tables, the student panel and the omission fractions.");
  }
  guard();
  console.log("Elapsed ms", Date.now() - start, "Node peak KiB", process.resourceUsage().maxRSS);
}

module.exports = { validateReport };

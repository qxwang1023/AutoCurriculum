/* Offline verification of the empirical draws, sufficient counts and case trajectories. */
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
require("../web/replication/math.js");
const M = globalThis.ReplicationMath;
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

function reference() {
  const source = "report/retention.json";
  const manifest = json("versions/032/manifest.json");
  assert.equal(digest(read(source)).toString("hex"), manifest.outputs[source]);
  const old = json(source).summary;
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
  console.log("Hand paths, scopes, empty rows, final-tick priority and invalid masks checked.");
}

function rawPanel(main, program) {
  const base = "runs/1150/";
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
    const differences = [];
    for (let j = 0; j < 20; j++) {
      let d = 0;
      for (let b = 0; b < 5; b++) {
        const index = j * 10 + 2 * b, n = M.widths[b], factor = M.unit / n;
        assert(counts[index] <= n && counts[index+1] <= n);
        live += factor * counts[index];
        peer += factor * counts[index+1];
        d += factor * (counts[index] - counts[index+1]);
      }
      differences.push(d);
    }
    assert.equal(live, observed.live);
    assert.equal(peer, observed.peer);
    assert.deepEqual(M.signs(differences), observed.signs);
  }
  assert.deepEqual(take("index.bin", "Y150", 68), digest(Buffer.concat(outputs)));
  link("index.bin");
  console.log("All 76 primary records, 7,200 count pairs and individual signs agree.");
}

function validateReport(report) {
  guard();
  M.validatePrimary(report.primary);
  rawPanel(report.primary, report.program);
  guard();
  const memo = new Map();
  for (const [label, item] of Object.entries(report.examples)) {
    M.validateCase(item, memo);
    const broken = JSON.parse(JSON.stringify(item));
    broken.arms.live.paths["210"].moves[0].action = 7;
    assert.throws(() => M.validateCase(broken, memo));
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
}

if (require.main === module) {
  guard();
  const args = process.argv.slice(2);
  assert(args.length === 0 || (args.length === 1 && args[0] === "--old-only"));
  reference();
  hand();
  if (!args.length) validateReport(json("report/replication.json"));
  guard();
  console.log("Elapsed ms", Date.now() - start, "Node peak KiB", process.resourceUsage().maxRSS);
}

module.exports = { validateReport };

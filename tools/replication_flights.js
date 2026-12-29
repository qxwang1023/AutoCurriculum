/* One split per blocking invocation. Optional observations use only the parent's in-memory pipe. */
"use strict";

const fs = require("node:fs");
const crypto = require("node:crypto");
const zlib = require("node:zlib");
const path = require("node:path");
const choices = require("./replication_branching");
const decisions = require("./replication_decisions");
require("../web/replication/math.js");
const { orders, unit, widths, choose, ensure } = globalThis.ReplicationMath;

const started = Date.now();
const deadline = started + Number(process.env.AC_CHECK_SECONDS || 120) * 1000;
const root = path.resolve(__dirname, "..");
const guard = () => {
  ensure(!fs.existsSync(path.join(root, "STOP_REQUESTED")), "STOP_REQUESTED preserved");
  ensure(Date.now() < deadline, "time budget reached");
  ensure(process.memoryUsage().rss < 800 * 1024 * 1024, "RSS limit");
};
const rules = [["both", "012"]];
for (const scope of ["empty", "tie", "both"]) {
  for (const order of orders.slice(1)) rules.push([scope, order]);
}
const action = rules.map(([scope, order]) => {
  const table = new Int8Array(24).fill(-1);
  for (let fuel = 0; fuel <= 2; ++fuel) {
    for (let m = 0; m < (2 << fuel); ++m) table[8*fuel + m] = choose(m, fuel, order, scope);
  }
  return table;
});
const size = 41 * 64 * 8;

function frames(text) {
  const compressed = Buffer.from(text, "base64");
  ensure(text === compressed.toString("base64"), "noncanonical input");
  const decoded = zlib.inflateSync(compressed, { maxOutputLength: 400000, info: true });
  ensure(decoded.engine.bytesWritten === compressed.length, "extraneous data");
  const input = decoded.buffer, out = new Uint8Array(size * 21);
  let p = 0, last = 0;
  function next() {
    if (p >= input.length) throw Error("policy cut short");
    return input[p++];
  }
  while (p < input.length) {
    let key = last;
    while (input[p] === 255) { key += 255; ++p; }
    key += next();
    const group = key % 8;
    ensure(key > last && key >= 512 && key < size && group < 6, "unqueryable key");
    let current = 0, tick = 0;
    for (;;) {
      const code = next();
      if (code === 0) break;
      const target = tick + Math.floor(code / 8), mask = code % 8;
      ensure(target > tick && target <= 20 && mask > 0 && mask !== current &&
        mask < (2 << Math.min(2, group)), "policy maximizer");
      while (tick < target) out[(tick++) * size + key] = current;
      current = mask;
    }
    ensure(current !== 0, "empty allocation");
    while (tick <= 20) out[(tick++) * size + key] = current;
    last = key;
  }
  ensure(last > 0, "missing policy");
  return out;
}

function result() {
  return {
    J: Array(21).fill(0), S: Array(21).fill(0), events: Array(6).fill(0),
    kinds: {all: {}, final: {}}, counts: [0, 0, 0, 0, 0], byStart: Array(355).fill(0),
    branching: {6000:choices.summary(),40000:choices.summary()},
    buckets: {J:Array.from({length:21},()=>Array(5).fill(0)),
              S:Array.from({length:21},()=>Array(5).fill(0))}
  };
}

function add(table, key) { table[key] = (table[key] || 0) + 1; }

function verify(packet) {
  const outcome = crypto.createHash("sha256");
  const paths = crypto.createHash("sha256");
  const bucket = widths.flatMap((n, i) => Array(n).fill(i));
  const raw = Buffer.alloc(355 * 2);
  const wire = Buffer.alloc(355 * 16 * 25);
  const members = packet.members;
  const stats = Object.fromEntries(packet.arms.map(k => [k, result()]));
  const launches = packet.starts;
  const observations = packet.project === true ? [] : null;
  const failures = observations && packet.arms.includes("peer") ? [] : null;
  const physical = new Map();
  ensure(launches.length === 355 && new Set(launches.map(x => x.join("/"))).size === 355, "geometry");
  ensure(members.length === 20 && new Set(members.map(x => x[0])).size === 20, "roster");
  const endpoint = [];
  let totalFlights = 0, totalSteps = 0;
  for (const [member, [seed, ...policies]] of members.entries()) {
    ensure(policies.length === packet.arms.length, "missing classroom");
    const cells = [], pair = [];
    for (const [k, name] of packet.arms.entries()) {
      guard();
      const summary = stats[name], counts = [0, 0, 0, 0, 0];
      const masks = frames(policies[k]);
      const header = JSON.stringify([packet.name, seed, name]);
      outcome.update(header);
      paths.update(header);
      const slots = Array.from({length: 355}, () => new Uint8Array(21));
      const series = observations && Buffer.alloc(21*raw.length);
      let uniqueMiss = null;
      for (let t = 0; t < 21; ++t) {
        if (t % 5 === 0) guard();
        let p = 0;
        for (let s = 0; s < 355; ++s) {
          const origin = launches[s];
          let word = 0, ambiguous = false, absent = false;
          for (let lane = 0; lane < 16; ++lane) {
            const dispatch = action[lane];
            let h = origin[0], v = origin[1], f = origin[2];
            let label = 131;
            for (let left = 24; left > 0; --left) {
              const g = f < 4 ? f : ((f+2)*(f+2) >= 4*h + 2*v*v + 1 ? 5 : 4);
              const m = masks[t*size + h*512 + (v+32)*8 + g];
              const thrust = dispatch[Math.min(f, 2)*8 + m];
              if (thrust < 0 || thrust > f || thrust === undefined) throw Error("illegal thrust");
              if (lane === 0) {
                if (!m) absent = true;
                if (m ? m & (m - 1) : f > 0) ambiguous = true;
              }
              wire[p++] = m * 4 + thrust;
              h = h + v + thrust - 1;
              v = v + thrust - 1;
              f -= thrust;
              if (h < 1) { label = v >= -1 ? 128 : 129; break; }
              if (h > 40) { label = 130; break; }
            }
            wire[p++] = label;
            if (label === 128) word += 2 ** lane;
          }
          raw.writeUInt16BE(word, 2*s);
          const six = word & 0xf801;
          const passed = six === 0xf801;
          slots[s][t] = Number(passed);
          if (passed && t === 20) {
            counts[bucket[s]]++;
            summary.byStart[s]++;
          }
          const kind = six && !passed ? "mixed" :
            (ambiguous ? "divergent_" : absent ? "forced_" : "unique_") + (passed ? "land" : "miss");
          add(summary.kinds.all, kind);
          if (t === 20) {
            add(summary.kinds.final, kind);
            if (kind === "unique_miss" && uniqueMiss === null) uniqueMiss = s;
          }
        }
        totalFlights += 355 * 16;
        totalSteps += p - 355 * 16;
        outcome.update(raw);
        if (series) raw.copy(series, t*raw.length);
        paths.update(wire.subarray(0, p));
        if ((t===3 || t===20) && name!=="clock") {
          choices.add(summary.branching[t*2000],launches,masks.subarray(t*size,(t+1)*size),raw,seed);
        }
      }
      for (let s = 0; s < slots.length; ++s) {
        const sequence = slots[s], weight = unit / widths[bucket[s]];
        const first = sequence.indexOf(1);
        const lastMiss = sequence.lastIndexOf(0);
        let loss = 0, recovery = 0;
        for (let t = 0; t < 21; ++t) {
          if (sequence[t]) {
            summary.J[t] += weight;
            summary.buckets.J[t][bucket[s]]++;
          }
          if (t > lastMiss) {
            summary.S[t] += weight;
            summary.buckets.S[t][bucket[s]]++;
          }
          if (t && sequence[t-1] > sequence[t]) loss++;
          if (t && sequence[t-1] < sequence[t] && t !== first) recovery++;
        }
        const events = [first >= 0, loss > 0, recovery > 0, loss > 1, first < 0, lastMiss === 20];
        events.forEach((flag, i) => { if (flag) summary.events[i]++; });
      }
      counts.forEach((x, i) => { summary.counts[i] += x; });
      if (series) observations.push([seed, name, series.toString("base64"), uniqueMiss]);
      if (failures && name !== "clock") {
        ensure(name === ["live","peer"][pair.length], "decision arm order");
        pair.push({policy: masks.slice(20*size), words: Buffer.from(raw)});
      }
      cells.push(counts);
    }
    for (let b = 0; b < 5; ++b) for (const count of cells) endpoint.push(count[b]);
    if (failures) decisions.collect(failures, member, launches, pair, physical, guard);
  }
  guard();
  return {name: packet.name, digest: outcome.digest("hex"), paths: paths.digest("hex"),
    counts: Buffer.from(endpoint).toString("hex"), stats, totalFlights, totalSteps, observations, failures,
    milliseconds: Date.now() - started, peak: process.resourceUsage().maxRSS * 1024};
}

if (require.main === module) {
  guard();
  const input = fs.readFileSync(0);
  ensure(input.byteLength > 0 && input.byteLength <= 4000000, "split input length");
  process.stdout.write(JSON.stringify(verify(JSON.parse(input.toString("utf8")))));
}

module.exports = { frames, verify };

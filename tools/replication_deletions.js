/* Sensitivity only. Reuse the same 64,000 draws for each complete paired panel.
   No case is excluded from the original estimate. No observations are written. */
"use strict";
const fs = require("node:fs");
const crypto = require("node:crypto");
const {guard} = require("./orders_limits");
require("../web/replication/math.js");
const {widths,unit,signs,ensure,equal,bootstrap,splitDenominator} = globalThis.ReplicationMath;
const number = Number.isSafeInteger;
const draws = 64000;
const missing = 99; // Separate from the possible signed totals -20 through 20.
const weight = widths.map(n => unit/n);
const sum = a => a.reduce((x,y)=>x+y,0);

function prepare(packet) {
  const positions = new Map(), totals = [], base = [];
  ensure(packet.sections.length===36, "split population");
  for (const [j,section] of packet.sections.entries()) {
    guard();
    const row = [];
    ensure(section.groups.length===5 && section.people.length===20,"split coverage");
    for (const [b,starts] of section.groups.entries()) {
      ensure(starts.length===widths[b],"wrong bucket width");
      let effect = 0;
      for (const [h,v,f,value] of starts) {
        ensure([h,v,f,value].every(number) && Math.abs(value)<=20,"bad start totals");
        const id = [h,v,f].join("/");
        if (!positions.has(id)) {
          positions.set(id,{key:[h,v,f],b,net:new Int8Array(36).fill(missing),where:[]});
        }
        const item = positions.get(id);
        ensure(item.b===b && item.net[j]===missing,"repeated start");
        item.net[j] = value;
        item.where.push(j);
        effect += value;
      }
      row.push(effect);
    }
    totals.push(row);
    const value = sum(row.map((v,b)=>v*weight[b]));
    ensure(value===sum(section.people) && section.people.every(x=>number(x) && Math.abs(x)<=unit*5),
      "wrong split contribution");
    base.push(value);
  }
  const rows = [...positions.values()].sort((a,b) => a.key[0]-b.key[0] ||
    a.key[1]-b.key[1] || a.key[2]-b.key[2]);
  return {rows,totals,base};
}

function intervals(packet, study) {
  // Multiplicities for each ordered resample. Omission costs depend only on
  // the modified splits. The counts and totals stay exactly representable.
  const {rows,totals,base} = study;
  const bytes = new Uint8Array(draws*36);
  const original = bootstrap(base,bytes);
  ensure(crypto.createHash("sha256").update(bytes).digest("hex") ===
    "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f","draw stream");
  const column = base.map(()=>new Uint8Array(draws)), baseline = new Float64Array(draws);
  for (let i=0;i<draws;i++) {
    for (let p=i*36;p<(i+1)*36;p++) {
      column[bytes[p]][i]++;
      baseline[i]+=base[bytes[p]];
    }
  }
  const sampled = new Float64Array(draws);
  function check(factor, vector) {
    const changed = [];
    for (let i=0;i<draws;i++) sampled[i] = factor*baseline[i];
    for (const [j,gap] of vector.entries()) {
      ensure(number(gap) && Math.abs(gap)<=splitDenominator*factor,"invalid numerator");
      if (Math.sign(gap)!==Math.sign(base[j])) changed.push(j);
      const d = gap-factor*base[j];
      if (d) {
        const freq = column[j];
        for (let i=0;i<draws;i++) sampled[i]+=d*freq[i];
      }
    }
    // 36 * 106 * splitDenominator is below 2^53. Each update replaces the
    // entire old resampled block by the new one at its original multiplicity.
    sampled.sort();
    return {factor,net:sum(vector),signs:signs(vector),changed,
      interval:[sampled[1599],sampled[62400]]};
  }
  ensure(equal(check(1,base).interval,original),"frequency resampling");
  const coordinates = [];
  for (const [offset,{b,key,where,net}] of rows.entries()) {
    if (offset%16===0) guard();
    const factor = widths[b]-1;
    const vector = base.map(x=>factor*x);
    for (const j of where) {
      const retained = totals[j][b]-net[j];
      vector[j] = (base[j]-weight[b]*totals[j][b])*factor + retained*unit;
    }
    coordinates.push({key,...check(factor,vector)});
  }
  const dyads = [];
  for (const [j,section] of packet.sections.entries()) {
    guard();
    for (let i=0;i<20;i+=2) {
      const vector = base.map(v=>v*18);
      vector[j] = 20*sum(section.people.filter((_,k)=>k!==i && k!==i+1));
      dyads.push({key:[j+1,i/2+1],...check(18,vector)});
    }
  }
  return {base,original,coordinates,dyads};
}

function pairs({rows,base,totals}) {
  // Rebuild each affected bucket directly from retained totals. The scale
  // matches the 14-byte Python verification record, including co-occurrence.
  const hash = crypto.createHash("sha256");
  const bytes = Buffer.alloc(14*4096);
  let count = 0, at = 0, nonpositive = 0, below = 0;
  const histogram = new Map();
  for (let i=0;i<rows.length;i++) {
    if (i%8===0) guard();
    const a = rows[i], w = widths[a.b];
    for (let j=i+1;j<rows.length;j++) {
      const c = rows[j], u = widths[c.b];
      const shared = a.b===c.b && a.where.some(k=>c.net[k]!==missing);
      const scale = (w-1)*(shared ? w-2 : u-1);
      const oneA = unit*(scale/(w-1)), oneC = unit*(scale/(u-1));
      const twice = shared ? unit*(w-1) : 0;
      let wins = 0, ties = 0, delta = 0;
      for (let s=0;s<36;s++) {
        const x = a.net[s], y = c.net[s];
        const d = totals[s][a.b], e = totals[s][c.b];
        let scaled = base[s]*scale;
        if (shared && x!==missing && y!==missing) {
          scaled -= d*weight[a.b]*scale;
          scaled += (d-x-y)*twice;
        } else {
          if (x!==missing) {
            scaled -= d*weight[a.b]*scale;
            scaled += (d-x)*oneA;
          }
          if (y!==missing) {
            scaled -= e*weight[c.b]*scale;
            scaled += (e-y)*oneC;
          }
        }
        delta += scaled;
        if (!number(scaled) || !number(delta)) throw new Error("unsafe pair sum");
        if (scaled>0) wins++;
        if (scaled===0) ties++;
      }
      const key = [wins,ties,36-wins-ties].join("/");
      histogram.set(key,(histogram.get(key)||0)+1);
      if (delta<=0) nonpositive++;
      if (wins<27) below++;
      count++;
      at = bytes.writeBigInt64BE(BigInt(delta),at);
      at = bytes.writeUInt32BE(scale,at);
      bytes[at++] = wins;
      bytes[at++] = ties;
      if (at===bytes.length) { hash.update(bytes); at = 0; }
    }
  }
  hash.update(bytes.subarray(0,at));
  const cells = [...histogram].map(([k,n])=>[...k.split("/").map(Number),n])
    .sort((a,b)=>a[0]-b[0] || a[1]-b[1]);
  return {n:count,nonpositive,below_27:below,histogram:cells,digest:hash.digest("hex")};
}

if (require.main===module) {
  const bytes = fs.readFileSync(0);
  ensure(bytes.length<1000000,"panel size");
  const packet = JSON.parse(bytes.toString("utf8"));
  const study = prepare(packet);
  const results = packet.pairs ? pairs(study) : intervals(packet,study);
  guard();
  process.stdout.write(JSON.stringify(results));
}

module.exports = {prepare,intervals,pairs};

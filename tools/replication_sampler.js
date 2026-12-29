/* Independent CPython-compatible draws and a minimum-cost solver for the registered 1150 tasks. */
"use strict";
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");

function hex(text) {
  return createHash("sha256").update(text).digest("hex");
}

class Sampler {
  constructor(value) {
    if (typeof value !== "bigint") {
      assert(Number.isSafeInteger(value));
      value = BigInt(value);
    }
    assert(value >= 0n);
    const limbs = [];
    do {
      limbs.push(Number(value & 0xffffffffn));
      value >>= 32n;
    } while (value);
    this.state = new Uint32Array(624);
    const q = this.state;
    const upper = x => (x >>> 30)^x;
    q[0] = 19650218;
    for (let t=1; t<q.length; ++t) q[t] = Math.imul(upper(q[t-1]),1812433253)+t;
    let j = 1;
    function mix(factor, offset) {
      q[j] = (q[j]^Math.imul(upper(q[j-1]),factor))+offset;
      if (++j === 624) {
        q[0] = q[623];
        j = 1;
      }
    }
    for (let i=0; i<Math.max(q.length,limbs.length); ++i) {
      const k = i % limbs.length;
      mix(1664525,limbs[k]+k);
    }
    for (let i=0; i<623; ++i) mix(1566083941,-j);
    q[0] = 0x80000000;
    this.next = 624;
  }

  word() {
    if (this.next === 624) {
      const s = this.state;
      for (let i=0; i<624; i++) {
        const packed = (s[i]&0x80000000) | (s[(i+1)%624]&0x7fffffff);
        const other = i<227 ? s[i+397] : s[i-227];
        s[i] = other ^ (packed>>>1) ^ ((packed&1) ? 0x9908b0df : 0);
      }
      this.next = 0;
    }
    let x = this.state[this.next++];
    x ^= x>>>11;
    x ^= (x<<7)&0x9d2c5680;
    x ^= (x<<15)&0xefc60000;
    return (x^(x>>>18))>>>0;
  }

  uniform() {
    return ((this.word()>>>5)*67108864+(this.word()>>>6))*2**-53;
  }

  below(n) {
    if (!Number.isInteger(n) || n<=0 || n>=2**31) throw new RangeError("invalid proposal count");
    const unused = Math.clz32(n);
    for (;;) {
      const draw = this.word()>>>unused;
      if (draw < n) return draw;
    }
  }

  shuffle(pool) {
    for (let i=pool.length-1; i>=1; --i) {
      const j = this.below(i+1);
      [pool[i],pool[j]] = [pool[j],pool[i]];
    }
  }

  menu(n) {
    // For k=24 the registered CPython sampler switches from a shrinking
    // array to rejection without replacement above 21+4^4 possible items.
    if (![108,161,214,267,322].includes(n)) throw new RangeError("unexpected menu width");
    if (n>277) {
      const distinct = new Set();
      while (distinct.size<24) distinct.add(this.below(n));
      return [...distinct];
    }
    // Only the replaced indices matter. An absent entry denotes its own index.
    const swaps = new Map(), order = [];
    for (let left=n; left>n-24; --left) {
      const index = this.below(left);
      order.push(swaps.get(index) ?? index);
      swaps.set(index,swaps.get(left-1) ?? left-1);
    }
    return order;
  }
}

function stream(seed, role) {
  return new Sampler(BigInt("0x"+hex(JSON.stringify([seed,role]))));
}

function population() {
  // Find the least possible total burn, allowing at most 24 commands.
  // Earlier contact precludes a later continuation even when it crashes.
  const memo = new Map();
  function cost(h,v,remaining) {
    if (h<=0) return v>=-1 ? 0 : Infinity;
    if (h>40 || remaining===0) return Infinity;
    const key = (remaining*41+h)*64+v+32;
    if (!memo.has(key)) {
      let best = Infinity;
      for (const next of [v-1,v,v+1]) {
        const needed = next-v+1 + cost(h+next,next,remaining-1);
        if (best>needed) best = needed;
      }
      memo.set(key,best);
    }
    return memo.get(key);
  }
  const lists = Array.from({length:5},()=>[]);
  for (let h=1;h<=16;h++) {
    for (let v=-4;v<=1;v++) {
      const minimum = cost(h,v,24);
      for (let f=minimum;f<=24;f++) {
        const spare = f-minimum;
        const bucket = [14,9,5,2,0].findIndex(limit=>spare>=limit);
        lists[bucket].push([h,v,f]);
      }
    }
  }
  assert.deepEqual(lists.map(a=>a.length),[536,445,356,267,178]);
  return lists;
}

function assignment(split, lists) {
  const order = (p,q) => p[0]-q[0] || p[1]-q[1] || p[2]-q[2];
  const random = new Sampler(split.seed);
  const blocks = {train:[],dev:[],sealed:[]};
  for (const source of lists) {
    const bucket = source.slice();
    random.shuffle(bucket);
    const m = Math.floor(bucket.length/5);
    blocks.train.push(bucket.slice(2*m).sort(order));
    blocks.dev.push(bucket.slice(m,2*m).sort(order));
    blocks.sealed.push(bucket.slice(0,m).sort(order));
  }
  for (const [role,items] of Object.entries(blocks)) {
    assert.equal(hex(JSON.stringify(items)+"\n"),split.files[role],role+" assignment");
  }
  return blocks;
}

function enrollment(roster, lists, check) {
  const random = new Sampler(2612291150), numbers = new Set();
  while (numbers.size<756) numbers.add(5300000000+random.below(1000000000));
  const panel = [...numbers];
  const seen = new Set();
  for (let i=0;i<36;i++) {
    check();
    const name = "NH"+String(i+1).padStart(2,"0");
    const split = roster.splits[name];
    assert.equal(split.seed,panel[i]);
    assert.deepEqual(split.seeds,panel.slice(36+20*i,56+20*i));
    const roles = assignment(split,lists);
    for (const start of roles.sealed.flat()) seen.add(start.join(","));
  }
  assert.equal(seen.size,1780);
  assert.equal(Object.keys(roster.splits).length,36);
  assignment(roster.pilot,lists);
  return panel;
}

module.exports = {Sampler, stream, hex, population, assignment, enrollment};

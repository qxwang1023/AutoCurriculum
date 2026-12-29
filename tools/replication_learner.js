/* Independent implementation of the frozen 089 student and 1127 teacher.
   Receive one enrolled pair and its training split. Do not read any
   policy, score or reference trace. Return only the practice transcript. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {guard} = require("./orders_limits");
const {stream, population, assignment} = require("./replication_sampler");
const energy = Object.freeze({kind:"energy",low:4,minimum:4,offset:2,height:4,speed:2,bias:1});

function key(h,v,f) {
  const bin = f<4 ? f : ((f+2)**2 > 4*h+2*v*v ? 5 : 4);
  return h*512+(v+32)*8+bin;
}

function decode(address) {
  return [Math.floor(address/512),Math.floor(address/8)%64-32,address%8];
}

function argmax(values, available) {
  let pick = 0;
  for (let i=1; i<=available; i++) if (values[i]>values[pick]) pick=i;
  return pick;
}

// The review map uses completed episodes only. It cannot read the learner's map.
class Teacher {
  constructor(widths) {
    this.origins = widths.map(n => Array(n).fill(null));
    this.rows = new Map();
    this.support = new Set();
  }

  completed(bucket,index,origin,text,landed,begin) {
    let [h,v,f] = origin;
    this.origins[bucket][index] = key(h,v,f);
    const first = begin < 8000;
    for (let t=0; t<text.length; t++) {
      const address = key(h,v,f);
      if (!this.rows.has(address)) {
        const width = Math.min(f+1,3);
        this.rows.set(address, {value:Array(width).fill(0), coasts:0, edges:new Set(),
          shortest:Array(width).fill(25)});
      }
      const row = this.rows.get(address);
      const a = Number(text[t]);
      if (a===0) row.coasts++;
      if (landed) row.shortest[a] = Math.min(row.shortest[a],text.length-t);
      v = v-1+a;
      h += v;
      f -= a;
      let target;
      if (t+1 === text.length) {
        target = landed ? 1 : -1;
        if (first && landed) this.support.add(address);
      } else {
        const successor = key(h,v,f);
        if (first) {
          row.edges.add(successor);
          if (this.support.has(successor)) this.support.add(address);
        }
        const next = this.rows.get(successor);
        target = next ? Math.max(...next.value)*0.97 : 0;
      }
      row.value[a] += (target-row.value[a])*0.18;
    }
  }

  cost(address, early) {
    if (address===null) return [-1,early ? "bridge" : "unseen"];
    const row = this.rows.get(address);
    if (early) {
      if (!this.support.has(address)) {
        for (const target of row.edges) if (this.support.has(target)) return [-2,"bridge"];
      }
      return [row.coasts,"bridge"];
    }
    const best = argmax(row.value,row.value.length-1);
    // gain=1. A duration conflict reduces the coast-count cost by four.
    if (Math.min(...row.shortest)<row.shortest[best]) return [row.coasts,"duration"];
    return [4*row.coasts,best===0 ? "coast" : "residual"];
  }

  propose(b,spent,rng) {
    const pool = this.origins[b];
    let selected, reason, minimum = Infinity;
    for (const i of rng.menu(pool.length)) {
      const [cost,tag] = this.cost(pool[i],spent<8000);
      if (minimum>cost) [minimum,reason,selected] = [cost,tag,i];
    }
    return [selected,reason,[24,minimum]];
  }
}

function schedule(shared, sizes, profile, teacher) {
  const proposal = sizes.map((_,i) => stream(shared,"start-"+i));
  const buckets = stream(shared,"teacher"), open = stream(shared,"gate"), menu = stream(shared,"feedback");
  return spent => {
    const window = Math.floor(spent/2000);
    const p = profile[window];
    let value = buckets.uniform(), b = p.findLastIndex(x=>x>0);
    for (let j=0;j<p.length;j++) {
      value -= p[j];
      if (value<0) { b=j; break; }
    }
    const candidate = proposal[b].below(sizes[b]);
    if (!teacher) return [spent,b,candidate,"profile",p[b],[window]];
    const gate = open.uniform(), notes = [window,candidate,gate,0.55];
    if (gate>=0.55) return [spent,b,candidate,"fresh",p[b],notes];
    const [item,reason,extra] = teacher.propose(b,spent,menu);
    notes.push(extra);
    return [spent,b,item,reason,p[b],notes];
  };
}

function exchange(tape) {
  let count = 0;
  const n = tape.length, last = Math.min(n,256);
  if (last===0) throw new RangeError("no donor");
  return spent => {
    const t = count++;
    const i = t<n ? t : n-last+(t-n)%last;
    return [spent,...tape[i],t<n ? "peer" : "tail",1,[t,n]];
  };
}

function learner(seed) {
  const values = new Map(), exploration = stream(seed,"student");
  function choose(h,v,f,tick) {
    const mix = Math.min(1,tick/39999);
    const epsilon = 0.8*(1-mix)+0.05*mix;
    const width = Math.min(2,f)+1;
    if (exploration.uniform()<epsilon) return exploration.below(width);
    const q = values.get(key(h,v,f));
    return q ? argmax(q,width-1) : 0;
  }
  function learn(address,a,h,v,f,end) {
    if (!values.has(address)) values.set(address,[0,0,0]);
    const row = values.get(address);
    let target = end==="soft" ? 1 : -1;
    if (!end) {
      const q = values.get(key(h,v,f));
      target = q ? q[argmax(q,Math.min(f,2))]*0.97 : 0;
    }
    row[a] += 0.18*(target-row[a]);
  }
  function snapshot(step) {
    const q = [...values.keys()].sort((a,b)=>a-b).map(k=>[...decode(k),...values.get(k)]);
    return {step,label:"regular",q};
  }
  return {choose,learn,snapshot};
}

function train(tasks,profile,method,seed,first,tape=null) {
  const sizes = tasks.map(pool=>pool.length);
  assert.deepEqual(sizes,[322,267,214,161,108]);
  assert(["live","peer","clock"].includes(method) && (tape!==null)===(method==="peer"));
  const teacher = method==="live" ? new Teacher(sizes) : null;
  const pick = tape ? exchange(tape) : schedule(first,sizes,profile,teacher);
  const model = learner(seed);
  const records = [], decisions = [null], snapshots = [model.snapshot(0)];
  let steps = 0;
  while (steps<40000) {
    if (records.length%256===0) guard();
    const decision = pick(steps);
    const [begin,b,i] = decision;
    const origin = tasks[b][i];
    let [h,v,f] = origin, text = "", end = "";
    do {
      const address = key(h,v,f);
      const a = model.choose(h,v,f,steps);
      text += String(a);
      v = v+a-1;
      h += v;
      f -= a;
      if (f<0) throw new Error("illegal burn");
      if (h<=0) end = v< -1 ? "crash" : "soft";
      else if (h>40) end = "escape";
      else if (text.length===24) end = "timeout";
      model.learn(address,a,h,v,f,end);
      if (++steps%2000===0) {
        snapshots.push(model.snapshot(steps));
        decisions.push(decision);
      }
    } while (!end && steps<40000);
    records.push([b,i,text,end]);
    if (teacher && end) teacher.completed(b,i,origin,text,end==="soft",begin);
  }
  guard();
  return {seed,method,steps,fuel:energy,snapshots,decisions,records};
}

function practice({profile,first,second,split,clock}) {
  assert(Number.isSafeInteger(first) && Number.isSafeInteger(second) && first!==second);
  assert(typeof clock==="boolean" && profile.length===20 && profile.every(row=>
    row.length===5 && row.every(x=>Number.isFinite(x) && x>=0) &&
    Math.abs(row.reduce((a,b)=>a+b)-1)<1e-12));
  const pool = assignment(split,population()).train;
  const students = [first,second];
  if (clock) return students.map(seed=>train(pool,profile,"clock",seed,first));
  const donors = students.map(seed=>train(pool,profile,"live",seed,first));
  const tapes = donors.map(item => item.records.map(([b,i])=>[b,i]));
  return [...donors, ...students.map((seed,j)=>train(pool,profile,"peer",seed,first,tapes[1-j]))];
}

if (require.main===module) {
  guard();
  const inputs = JSON.parse(fs.readFileSync(0,"utf8"));
  const raw = practice(inputs);
  guard();
  process.stdout.write(JSON.stringify(raw));
}

module.exports = {energy, key, decode, exchange, practice};

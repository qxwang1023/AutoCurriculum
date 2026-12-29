/* Check the six-order event against the full set of affordable greedy choices.
   Expand the whole decision graph forward, then mark terminals backward.
   Each graph is specific to one student, arm and frozen checkpoint. */
"use strict";
const { guard } = require("./orders_limits");
require("../web/replication/math.js");
const { ensure, widths, unit } = globalThis.ReplicationMath;
const terminals = new Set(["soft", "crash", "escape", "timeout"]);
const fields = ["sure", "six", "some", "possible", "210", "default", "missed_by_210",
  "adaptive_loss", "adaptive_rescue", "default_rescue", "default_vulnerable"];
const charges = widths.flatMap((n,b)=>Array.from({length:n},(_,i)=>[b+1,i,unit/n]));

function layerGraph(starts, lookup, check = guard) {
  const layers = Array.from({length:24},()=>new Map());
  const keys = [];
  let nodes = 0;
  function enroll(depth, state) {
    const [h,v,f] = state;
    ensure(state.length===3 && state.every(Number.isInteger) && h>0 && h<=40 &&
           v>=-32 && v<=31 && f>=0 && f<=24 && depth<24,"branch state");
    const id = ((h*64+v+32)*25)+f;
    const level = layers[depth];
    if (!level.has(id)) {
      if (nodes%2048===0) check();
      const mask = lookup(h,v,f);
      ensure(Number.isInteger(mask) && mask>=0 && mask<(2<<Math.min(f,2)),"branch row");
      level.set(id,{state,mask,edges:[],land:false,miss:false});
      ++nodes;
    }
    return level.get(id);
  }
  for (const state of starts) keys.push(enroll(0,state));
  for (const [depth,layer] of layers.entries()) {
    for (const node of layer.values()) {
      const [h,v,f] = node.state;
      for (let a=0;a<=Math.min(2,f);a++) {
        if (node.mask && !(node.mask&(1<<a))) continue;
        const speed = v-1+a, height = h+speed;
        const after = [Math.max(0,height),speed,f-a];
        let end = "";
        if (height<=0) end = speed< -1 ? "crash" : "soft";
        else if (height>40) end = "escape";
        else if (depth===23) end = "timeout";
        const target = end ? {land:end==="soft", miss:end!=="soft"} : enroll(depth+1,after);
        node.edges.push({action:a,after,end,target});
      }
    }
  }
  for (let depth=23;depth>=0;--depth) {
    for (const node of layers[depth].values()) {
      node.land = node.edges.some(edge=>edge.target.land);
      node.miss = node.edges.some(edge=>edge.target.miss);
      ensure(node.land || node.miss,"empty support");
    }
  }
  return {keys,nodes};
}

function path(node, outcome) {
  const steps = [];
  ensure(outcome==="land" || outcome==="miss","requested outcome");
  for (let i=0;i<24;i++) {
    const best = node.edges.find(edge=>edge.target[outcome]);
    ensure(best,"unreachable branch");
    const {action,after,end} = best;
    steps.push({state:node.state,mask:node.mask,action,after,end});
    if (end) {
      ensure(terminals.has(end) && (end==="soft")===(outcome==="land"),"branch witness");
      return steps;
    }
    node = best.target;
  }
  throw Error("unterminated choice path");
}

function summary() {
  const counts = Object.fromEntries(fields.map(k=>[k,[0,0]]));
  return {counts,nodes:0,max:0,examples:{},students:0};
}

function add(record, starts, masks, raw, seed) {
  ensure(starts.length===355 && raw.length===710 && masks.length===41*64*8,"choice frame");
  const graph = layerGraph(starts,(h,v,f)=>{
    const band = f<4 ? f : ((f+2)**2>4*h+2*v*v ? 5 : 4);
    return masks[(h*64+v+32)*8+band];
  });
  record.nodes += graph.nodes;
  record.max = Math.max(record.max,graph.nodes);
  for (const [i,node] of graph.keys.entries()) {
    const [bucket,index,weight] = charges[i];
    const word = raw.readUInt16BE(2*i);
    const set = word&0xf801;
    const six = set===0xf801, some = set!==0;
    const last = word>=32768, initial = (word%2)===1;
    const sure = !node.miss, possible = node.land;
    ensure((!sure || six) && (!some || possible),"fixed orders outside attainable set");
    const flags = [sure,six,some,possible,last,initial,last&&!six,six&&!sure,possible&&!some,
                   possible&&!initial,initial&&!sure];
    for (let j=0;j<flags.length;j++) if (flags[j]) {
      const cell = record.counts[fields[j]];
      cell[0]++;
      cell[1]+=weight;
    }
    if (flags[7] || flags[8]) {
      const name = flags[7] ? "loss" : "rescue";
      if (!Object.hasOwn(record.examples,name)) {
        record.examples[name] = {seed,member:record.students,position:i,index,bucket,
          start:starts[i],fixed_passes:flags[7]?6:0,path:path(node,flags[7]?"miss":"land")};
      }
    }
  }
  record.students++;
}

module.exports = {layerGraph,path,summary,add};

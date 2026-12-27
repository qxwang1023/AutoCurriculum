/* Supplementary 6k audit. Accumulate per-launch and per-dyad integer counts. */
"use strict";
const assert=require("node:assert/strict");
const crypto=require("node:crypto");
const {guard,batch,option}=require("./orders_limits");
const hash=()=>crypto.createHash("sha256");
const add=(a,b)=>a.map((v,i)=>v+b[i]);
const sub=(a,b)=>a.map((v,i)=>v-b[i]);
const zeros=()=>Array(6).fill(0);
const big=()=>Array(6).fill(0n);
const byPoint=([a,b,c],[x,y,z])=>a-x||b-y||c-z;

module.exports=({E,stats,priority,columns,common,proofOfMinimum})=>{
  const cases=hash(),check=hash(),groups=new Map(),locations=new Map();
  const scale=columns.reduce((p,x)=>p*BigInt(x-1),9n);
  function init(ctx){
    const buckets=columns.map(w=>Array.from({length:w},zeros));
    const dyads=Array.from({length:10},()=>columns.map(zeros));
    const part={buckets,dyads,seeds:ctx.p.seeds,n:0};
    groups.set(ctx.name,part);
    for(const [b,i,...s] of ctx.p.starts){
      if(!locations.has(s.join()))locations.set(s.join(),{s,occ:[]});
      locations.get(s.join()).occ.push([part,b-1,i]);
    }
    return part;
  }
  function record(ctx,arm,seed,rows,key){
    const read=E.policy(rows,key,3);
    const part=groups.get(ctx.name)||init(ctx);
    const pair=part.dyads[Math.floor(ctx.p.seeds.indexOf(seed)/2)];
    const live=arm==="live"?1:-1;
    for(const [b,i,...s] of ctx.p.starts){
      if(i%32===0)guard();
      const base=E.fly(read,s).terminal==="soft";
      for(const [j,o] of priority.entries()){
        const hit=j===0?base:E.fly(read,s,"both",o).terminal==="soft";
        stats.flights++;
        if(hit){
          part.buckets[b-1][i][j]+=live;
          pair[b-1][j]+=live;
        }
        if(base===hit)continue;
        const both=E.compare(read,s,"both",o);
        const first=E.prefixes(read,both).findIndex(m=>(m.terminal==="soft")===hit)+1;
        const path=E.minimum(read,s,"both",o,hit);
        assert(path && path.length && path.length<=first);
        const plan=path.map(x=>x.join("=")).join(" ");
        proofOfMinimum(read,s,"both",o,{27:path.length,28:plan},hit);
        cases.update(JSON.stringify([ctx.name,arm,seed,b,i,s,j,Number(hit),first,path]));
        stats.flips++;
      }
    }
    part.n++;
  }
  function weight(row,n){
    const factor=scale*common/BigInt(n);
    assert.equal(factor*BigInt(n),scale*common);
    return row.map(x=>BigInt(x)*factor);
  }
  function keep(kind,key,values){
    check.update(JSON.stringify([kind,key,values.map(String)]));
  }
  function verify(summary){
    assert.equal(stats.flips,12942);
    assert.equal(stats.flights,3067200);
    assert.equal(groups.size,36);
    assert.equal(locations.size,1782);
    const parts=Array.from(groups.values());
    for(const part of parts){
      guard();
      assert.equal(part.n,40);
      part.values=part.buckets.map((pool,b)=>weight(pool.reduce(add,zeros()),columns[b]));
      part.full=part.values.reduce(add,big());
      part.pairs=part.dyads.map(set=>set.map((row,b)=>weight(row,columns[b])).reduce(add,big()));
      assert.deepEqual(part.pairs.reduce(add,big()),part.full);
    }
    const grand=parts.map(p=>p.full).reduce(add,big());
    assert.deepEqual(grand,summary.history.frames[3].rows.map(r=>BigInt(r.delta)*scale));
    for(const [name,part] of groups){
      part.others=parts.filter(p=>p!==part).map(p=>p.full).reduce(add,big());
      keep("partition",name,part.others);
    }
    for(const [name,part] of groups){
      guard();
      for(let d=0;d<10;d++){
        const set=part.pairs.filter((_,i)=>i!==d).reduce(add,big());
        const score=set.map(x=>x*20n/18n);
        assert.deepEqual(score.map(x=>x*18n),set.map(x=>x*20n));
        keep("dyad",[name,...part.seeds.slice(2*d,2*d+2)],add(part.others,score));
      }
    }
    batch();
    let slots=0;
    const sorted=Array.from(locations.values()).sort((a,b)=>byPoint(a.s,b.s));
    for(const {s,occ} of sorted){
      guard();
      let total=grand;
      const touched=new Set();
      for(const [part,b,i] of occ){
        const label=parts.indexOf(part)+"/"+b;
        assert(!touched.has(label),"same coordinate repeated in one bucket");
        touched.add(label);
        const retained=part.buckets[b].filter((_,j)=>j!==i);
        assert.equal(retained.length,columns[b]-1);
        total=add(sub(total,part.values[b]),weight(retained.reduce(add,zeros()),retained.length));
        slots++;
      }
      keep("launch",s,total);
    }
    assert.equal(slots,36*355);
    for(const [name,actual] of [["shortcuts",cases],["omissions",check]]){
      const digest=actual.digest("hex"),expected=option(name+"-digest","");
      console.log("Early "+name,digest);
      if(expected)assert.equal(digest,expected,"cross-reader "+name+" mismatch");
    }
  }
  return {record,verify};
};

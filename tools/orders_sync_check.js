/* Enumerate disjoint path constraints in the actual page engine, independently
   of the reduced outcome graphs. One mask bit for each possible priority. */
"use strict";
const assert=require("node:assert/strict"),crypto=require("node:crypto");
const {guard,batch,option}=require("./orders_limits");
const digest=()=>crypto.createHash("sha256");
const encode=JSON.stringify;
const hash=x=>digest().update(encode(x)).digest("hex");
const labels=["live-peer","live-clock","live-prior","joint-live"];
const size=6n**24n;
const pop=Array.from({length:64},(_,m)=>BigInt(m.toString(2).replaceAll("0","").length));
const mass=masks=>masks.reduce((n,m)=>n*pop[m],1n);
const intersect=(a,b)=>a.map((m,j)=>m&b[j]);
const compare=(a,b)=>!a?b:!b?a:(a[0]<b[0]||a[0]===b[0]&&a[1]<b[1])?a:b;
const whole=(codes,j)=>codes.every(m=>m&(1<<j));

function fraction(n,d){
  let a=n,b=d;
  while(b)[a,b]=[b,a%b];
  return d===a?(n/a).toString():String(n/a)+"/"+String(d/a);
}
function cheapest(masks){
  // Keep the best priority word at each of the six possible final symbols.
  let best=Array(6).fill([0,""]);
  for(const m of masks){
    best=best.map((_,j)=>{
      if(!(m&(1<<j)))return null;
      let candidate=null;
      for(const [prev,v] of best.entries()){
        if(v)candidate=compare(candidate,[v[0]+Number(v[1].length>0&&prev!==j),v[1]+String(j)]);
      }
      return candidate;
    });
  }
  return best.reduce(compare,null);
}
function launches(E,priority,read,start){
  let visits=0;
  function walk(s,t){
    visits++;
    if(visits%256===0)guard();
    assert(visits<=50000,"path expansion guard");
    const m=read(...s),sets=new Map();
    priority.forEach((o,j)=>{
      const a=E.select(m,s[2],"both",o);
      sets.set(a,(sets.get(a)||0)|(1<<j));
    });
    const solutions=[];
    for(const [a,mask] of sets){
      const [next,end]=E.step(...s,a,25-t);
      const children=end?[{hit:Number(end==="soft"),codes:Array(24).fill(63)}]:walk(next,t+1);
      for(const u of children){
        u.codes[t-1]=mask;
        solutions.push(u);
      }
    }
    if(solutions.every(x=>x.hit===solutions[0].hit)){
      return [{hit:solutions[0].hit,codes:Array(24).fill(63)}];
    }
    return solutions;
  }
  const paths=walk(start,1);
  assert.equal(paths.reduce((n,r)=>n+mass(r.codes),0n),size);
  return paths;
}
function trace(E,priority,read,start,word){
  let state=start;
  const moves=[];
  for(let t=0;t<24;t++){
    const mask=read(...state),a=E.select(mask,state[2],"both",priority[Number(word[t])]);
    const [after,end]=E.step(...state,a,24-t);
    moves.push({tick:t+1,left:24-t,state,mask,action:a,after,end});
    if(end){
      const path=E.diagnose({moves,terminal:end});
      return [moves.map(m=>[m.tick,m.state,m.mask,m.eligible,m.action]),end,path.lost];
    }
    state=after;
  }
  throw Error("terminal expected");
}
function separate(E,priority,proof,examples,name,label,point,a,b){
  const joint=[0n,0n,0n,0n],best=[null,null,null,null];
  const fixed=priority.map((_,j)=>2*a.hits[j]+b.hits[j]);
  for(const u of a.paths)for(const v of b.paths){
    const k=2*u.hit+v.hit;
    const masks=intersect(u.codes,v.codes);
    if(masks.includes(0))continue;
    joint[k]+=mass(masks);
    if(!fixed.includes(k))best[k]=compare(best[k],cheapest(masks));
  }
  assert.equal(joint.reduce((x,y)=>x+y),size);
  assert.equal(joint[2]+joint[3],a.p);
  assert.equal(joint[1]+joint[3],b.p);
  const {seed,bucket,i,start}=point;
  proof.update(encode([label,name,seed,bucket,i,fixed,joint.map(String)]));
  for(let k=0;k<4;k++){
    if(!joint[k]||fixed.includes(k))continue;
    const [n,word]=best[k],switches=[];
    for(let t=0;t<24;t++)if(word[t]!==word[t-1])switches.push([t+1,priority[Number(word[t])]]);
    assert.equal(n+1,switches.length);
    const logs=[a,b].map(side=>trace(E,priority,side.read,start,word));
    assert.equal(2*Number(logs[0][1]==="soft")+Number(logs[1][1]==="soft"),k);
    examples.push([label,name,seed,bucket,i,start,fixed,k,fraction(joint[k],size),switches,...logs]);
  }
}
function tableSignature(counter){
  const rows=Array.from(counter.entries()).sort((a,b)=>a[0]-b[0]);
  assert.equal(rows.reduce((s,[,n])=>s+n,0n),size);
  return hash(rows.map(([v,n])=>[v,String(n)]));
}
function verifyDigest(name,proof){
  console.log(name,proof);
  const selected=option(name+"-digest","");
  if(selected)assert.equal(proof,selected,name+" mismatch");
}

module.exports=({E,stats,priority,columns,common})=>{
  const proof=digest(),examples=[],partitions=new Map(),freq=new Map();
  let pairs=0,maxPaths=0;
  function record(ctx,arm,seed,read){
    if(!partitions.has(ctx.name))partitions.set(ctx.name,{items:new Map(),arms:{}});
    const {items,arms}=partitions.get(ctx.name);
    const info=arms[arm]??={base:0,paths:[],n:0};
    const index=ctx.p.seeds.indexOf(seed);
    let pos=index*355;
    for(const [bucket,i,...start] of ctx.p.starts){
      if(i%24===0)guard();
      const p=E.probability(read,start),w=Number(common)/columns[bucket-1];
      const misses=ctx.arm[arm].fail.get(pos)||0;
      const bits=[0,11,12,13,14,15].map(t=>1-((misses>>t)&1));
      if(p===0n||p===size){
        assert(bits.every(x=>x===Number(p===size)));
        if(p===size)info.base+=w;
      }else{
        assert.equal(Math.max(...bits)-Math.min(...bits),1);
        const paths=launches(E,priority,read,start);
        maxPaths=Math.max(maxPaths,paths.length);
        const hits=priority.map((_,j)=>{
          const list=paths.filter(x=>whole(x.codes,j));
          assert.equal(list.length,1);
          return list[0].hit;
        });
        assert.deepEqual(hits,bits);
        const winning=paths.filter(x=>x.hit);
        assert.equal(winning.reduce((n,x)=>n+mass(x.codes),0n),p);
        if(!items.has(pos))items.set(pos,{seed,bucket,i,start,group:index>>1});
        items.get(pos)[arm]={paths,hits,p,read};
        for(const row of winning){
          const id=row.codes.join("-");
          const term=freq.get(id)||{codes:row.codes,id:freq.size};
          freq.set(id,term);
          info.paths.push([term.id,w]);
        }
        stats.mixed++;
      }
      pos++;stats.flights++;
    }
    info.n++;
  }
  function finished(name){
    const {items,arms}=partitions.get(name);
    const list=Array.from(items.values()).sort((a,b)=>a.group-b.group||a.seed-b.seed||a.bucket-b.bucket||a.i-b.i);
    for(const p of list){
      guard();
      for(const label of labels){
        const [a,b]=label.split("-");
        if(!p[a]||!p[b])continue;
        separate(E,priority,proof,examples,name,label,p,p[a],p[b]);
        pairs++;
      }
    }
    for(const side of Object.values(arms))assert.equal(side.n,20);
    items.clear(); // Release policy closures before the next partition.
    batch();
  }
  function verify(){
    assert.equal(partitions.size,36);
    assert.equal(stats.flights,1278000);
    assert.equal(pairs,1107);
    verifyDigest("paired",proof.digest("hex"));
    verifyDigest("sequences",hash(examples));
    console.log("Joint",pairs,"new outcomes",examples.length,"largest path set",maxPaths);
    const codes=Array.from(freq.values(),x=>x.codes);
    const parts=Array.from(partitions.values(),p=>p.arms);
    const proofs=[];
    for(const label of labels){
      const [a,b]=label.split("-");
      const tables=parts.map(x=>[x[a],x[b]]);
      const laws=integrate(codes,tables);
      for(const [i,metric] of ["gap","wins"].entries()){
        const value=tableSignature(laws[i]);
        console.log(label,metric,laws[i].size,value);
        proofs.push([label,metric,value]);
      }
      batch();
    }
    verifyDigest("laws",hash(proofs.sort()));
  }
  return {record,finished,verify};
};

function integrate(codes,tables){
  const keep=new Map(),base=[];
  function add(id,i,w){
    if(!keep.has(id))keep.set(id,Array(36).fill(0));
    keep.get(id)[i]+=w;
  }
  for(const [i,[a,b]] of tables.entries()){
    base.push(a.base-b.base);
    for(const [id,w] of a.paths)add(id,i,w);
    for(const [id,w] of b.paths)add(id,i,-w);
  }
  const initial=Array.from(keep.keys()).filter(id=>keep.get(id).some(Boolean));
  const ticks=Array.from({length:24},(_,t)=>[t,initial.filter(id=>codes[id][t]!==63).length])
    .filter(x=>x[1]).sort((a,b)=>b[1]-a[1]).map(x=>x[0]);
  const result=[new Map(),new Map()];
  let visits=0,leaves=0;
  console.log("Preflight",initial.length,"distinct weighted path conditions, ordered ticks",ticks.map(x=>x+1));
  function expand(depth,ids,n){
    if(!(++visits%128))guard();
    if(visits%4096===0)batch();
    assert(visits<=3000000,"path combination work bound");
    if(depth===ticks.length){
      const splits=base.slice();
      for(const id of ids){
        const row=keep.get(id);
        for(let i=0;i<36;i++)splits[i]+=row[i];
      }
      const panel=[splits.reduce((x,y)=>x+y),splits.filter(x=>x>0).length];
      panel.forEach((x,k)=>{
        assert(Number.isSafeInteger(x));
        result[k].set(x,(result[k].get(x)||0n)+n);
      });
      leaves++;
      return;
    }
    const t=ticks[depth],options=new Map();
    for(let j=0;j<6;j++){
      const next=ids.filter(id=>(codes[id][t]>>j)&1);
      const key=next.join(",");
      if(!options.has(key))options.set(key,{next,n:0n});
      options.get(key).n+=n;
    }
    for(const branch of options.values())expand(depth+1,branch.next,branch.n);
  }
  expand(0,initial,6n**BigInt(24-ticks.length));
  console.log("Completed",visits,"branches,",leaves,"groups of compatible paths");
  return result;
}

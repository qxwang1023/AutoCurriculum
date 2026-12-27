/* Cross-language parity, optional. One dyad at a time in one Node process. */
"use strict";
const fs=require("node:fs"), path=require("node:path"), assert=require("node:assert/strict");
const crypto=require("node:crypto"), zlib=require("node:zlib");
const {root,report,guard,batch,finish,flag,option}=require("./orders_limits");
require("../web/orders/engine.js");
const E=globalThis.OrdersFlight;
const priority=["012","021","102","120","201","210"];
const rules=[["both","012"],...["empty","tie","both"].flatMap(k=>priority.slice(1).map(o=>[k,o]))];
const choices=["masks","baseline","endpoint","uniform","curve","history","fresh","crossing","shortcuts","sync","separated","add-ties"];
const mode=option("stage","endpoint"),pilot=flag("pilot");
assert(choices.includes(mode),"choose --stage "+choices.join(" | "));
const hash=()=>crypto.createHash("sha256"), sha=x=>hash().update(x).digest("hex");
const json=(...pieces)=>JSON.parse(fs.readFileSync(path.join(...pieces),"utf8"));
const compressed=(...p)=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(...p))));
const products=json(report,"orders_index.json");
for(const [name,receipt] of Object.entries(products.outputs)){
  guard();
  assert(name.startsWith("orders") && path.basename(name)===name);
  const content=fs.readFileSync(path.join(report,name));
  assert.equal(content.length,receipt.bytes);assert.equal(sha(content),receipt.sha256);
}
function application(){
  const html=fs.readFileSync(path.join(report,"orders.html"),"utf8");
  const payload=id=>html.split(`<script type="application/json" id="${id}">`)[1].split("</script>")[0];
  const engine=fs.readFileSync(path.join(root,"web/orders/engine.js"),"utf8").replaceAll("\r\n","\n");
  assert(html.includes("<script>"+engine+"</script>"),"embedded engine differs");
  const summary=JSON.parse(payload("findings"));
  assert.deepEqual(summary,json(report,"orders.json"));
  const book=JSON.parse(payload("catalogue"));
  assert.equal(sha(JSON.stringify(book)),summary.catalogue.digest,"changed data block");
  assert.deepEqual(summary.analysis.rules,rules);
  return {book,summary};
}
let {book,summary}=application();
const primaryOnly=["history","fresh","crossing","shortcuts","add-ties"].includes(mode);
const ordinary=mode==="curve" || mode==="sync" || primaryOnly;
const names=Object.keys(book.partitions).filter(s=>!ordinary||s.startsWith("SH"));
assert.equal(names.length,ordinary?36:52);
const begin=names.indexOf(option("first",names[0])),last=names.indexOf(option("last",names.at(-1)));
assert(begin>=0 && begin<=last,"invalid range");
const work=pilot?names.filter(s=>s.endsWith("01")):names.slice(begin,last+1);
const runs=path.join(root,"runs");
const old={SC:path.join(runs,"1143"),SH:path.join(runs,"1142")};
const stats={pairs:0,students:0,flights:0,events:0,flips:0,rows:0,mixed:0,changed:0,forced:0,paths:0};
const record=(method,name)=>{
  const buf=fs.readFileSync(path.join(runs,"1148",method,name+".bin"));
  const pos=buf.indexOf(10),head=JSON.parse(buf.subarray(0,pos));
  const raw=zlib.inflateSync(buf.subarray(pos+1));
  assert.equal(head.split,name);assert.equal(sha(raw),head.sha);
  return JSON.parse(raw);
};
const fileCases=mode==="endpoint"?fs.readFileSync(path.join(report,"orders_cases.csv"),"utf-8").trimEnd().split("\n").slice(1):[];
const emit=x=>JSON.stringify(x),soft=x=>x.terminal==="soft";
const cutoffs=new Map(),scoped=[],failures=[];
const columns=[107,89,71,53,35], size=355;
function frameProof(rows){
  const out=hash(), counts=Buffer.allocUnsafe(4), buf=Buffer.allocUnsafe(4*rows.size);
  for(let i=0;i<=20;i++){
    let offset=0;
    for(const [key,history] of rows){
      const mask=history[i];
      if(!mask)continue;
      buf[offset++]=key>>9;
      buf[offset++]=((key>>3)&63)-32;
      buf[offset++]=key&7;
      buf[offset++]=mask;
    }
    counts.writeUInt32BE(offset/4);
    stats.rows+=offset/4;
    out.update(counts).update(buf.subarray(0,offset));
  }
  return out.digest("hex");
}
function sameRows(left,right){
  assert.equal(left.size,right.size);
  for(const [k,history] of left){
    const actual=right.get(k);
    assert(actual && actual.length===22);
    for(let j=0;j<22;j++)assert.equal(history[j],actual[j],"projection mask");
  }
}
function checkAllOld(p,name,dyad,keys,config,actual,proof,starts){
  const roster=p.seeds.slice(2*dyad,2*dyad+2);
  const prefix=[name,...roster].join("-");
  const dir=old[name.slice(0,2)];
  const raw=compressed(dir,"batches",prefix+".json.gz");
  const original=compressed(dir,"sealed",prefix+".json.gz").results;
  const tables=E.decode(raw.stream,2*config.order.length);
  for(let t=0;t<tables.length;t++){
    const rows=tables[t], arm=config.order[t>>1], seed=roster[t%2];
    const index=p.arms.indexOf(arm);
    if(index>=0) sameRows(rows,actual[2*index+t%2]);
    stats.students++;
    if(mode==="masks"){
      proof.update(emit([name,arm,seed,frameProof(rows)]));
    } else {
      const [flags,,,tapes]=original[t];
      assert.equal(flags.length,21*size);
      let loc=0;
      for(let tick=0;tick<=20;tick++){
        guard();
        const read=E.policy(rows,keys[arm],tick);
        for(const [b,i,...s] of starts){
          const result=E.fly(read,s);
          assert.equal(soft(result),Number(flags[loc++])===1);
          if(b===5 && (tapes.length===21 || tick===20)){
            assert.equal(result.moves.map(x=>x.mask).join(""),tapes[tapes.length===21?tick:0][i]);
            stats.paths++;
          }
          stats.flights++;
        }
      }
    }
    guard();
  }
}
function proofOfMinimum(read,start,scope,order,row,goal) {
  // Independent forward search over override budgets, used only after both outcomes.
  const expected=Number(row[27]);
  assert(expected>0);
  const trace=new Map(row[28].split(" ").map(pair=>pair.split("=").map(Number)));
  assert.equal(trace.size,expected);
  let state=start, n=0, end="";
  for(let tick=1;tick<=24&&!end;tick++){
    const m=read(...state), f=state[2];
    let a=E.select(m,f,"both","012");
    if(trace.has(tick)){
      const chosen=trace.get(tick);
      assert.notEqual(a,chosen);
      assert.equal(E.select(m,f,scope,order),chosen);
      a=chosen;n++;
    }
    [state,end]=E.step(...state,a,25-tick);
  }
  assert.equal(n,expected);assert.equal(end==="soft",goal);
  if(n===1)return;
  let layer=[[start,0]];
  for(let left=24;left>0 && layer.length;left--){
    const next=new Map();
    for(const [p,cost] of layer){
      const mask=read(...p), f=p[2];
      const a=E.select(mask,f,"both","012"), b=E.select(mask,f,scope,order);
      for(const take of a===b?[a]:[a,b]){
        const budget=cost+Number(take!==a);
        if(budget>=n)continue;
        const [post,status]=E.step(...p,take,left);
        if(status)assert.notEqual(status==="soft",goal,"shorter witness exists");
        else if((next.get(post.join())?.[1]??Infinity)>budget)next.set(post.join(),[post,budget]);
      }
    }
    layer=[...next.values()];
  }
  stats.forced++;
}
function failedOriginal(ctx,arm,seed,frame,b,i,s,read,old,hits){
  const path=E.eligibleWitness(read,s,true);
  if(!path)assert(hits.every(x=>!x));
  E.diagnose(old);
  const r=old.moves[old.lost-1];
  assert(r.viable.length && !r.viable.includes(r.action));
  if(path)assert(path.length && path[0][0]<=r.tick);
  failures.push(emit([ctx.name,arm,seed,frame,b,i,s,hits,r.tick,r.state,r.mask,
                      r.eligible,r.viable,path||[]]));
  return path;
}
function endpointRecord(ctx,arm,seed,read,point,pos) {
  const [bucket,i,...origin]=point, idx=ctx.p.seeds.indexOf(seed)*ctx.p.starts.length+pos;
  const old=E.fly(read,origin);
  const moves=x=>x.moves.map(m=>m.action),tags=x=>x.moves.map(m=>m.mask);
  const base=moves(old),proof=ctx.arm[arm],terminals=[old.terminal];
  proof.orig.update(Buffer.from([base.length,Number(soft(old)),...base,...tags(old)]));
  let lost=Number(!soft(old)), flags=[0,0,0,0,0];
  for(let j=1;j<rules.length;j++){
    const [scope,o]=rules[j], fresh=E.fly(read,origin,scope,o);
    terminals.push(fresh.terminal);
    lost|=Number(!soft(fresh))<<j;
    const different=fresh.moves.findIndex((m,t)=>m.action!==base[t]);
    if(different<0){
      assert.equal(old.moves.length,fresh.moves.length);
      assert.equal(old.terminal,fresh.terminal);
      continue;
    }
    const before=old.moves[different], after=fresh.moves[different];
    const tick=different+1, m=before.mask;
    assert.deepEqual(after.state,before.state);assert.equal(after.mask,m);
    E.diagnose(old);E.diagnose(fresh);
    const physical=E.continuations(before.state,before.left);
    assert.deepEqual(physical.actions,before.viable,"physical duration bound");
    assert.equal(!!physical.counts[before.action],!old.lost || old.lost>tick);
    assert.equal(!!physical.counts[after.action],!fresh.lost || fresh.lost>tick);
    const once=E.diagnose(E.fly(read,origin,"both","012",after));
    const item=[idx,j,tick,before.state,m,Math.min(before.state[2],2),before.action,after.action,
      old.lost,fresh.lost,once.lost,old.terminal,fresh.terminal,once.terminal];
    proof.events.update(emit(item)).update(Buffer.from([fresh.moves.length,...moves(fresh),...tags(fresh)]));
    const changed=soft(old)!==soft(fresh), first=soft(old)!==soft(once);
    [true,changed,!m,changed&&!first,first&&!changed].forEach((found,t)=>{if(found)flags[t]|=1<<j;});
    stats.events++;
    const line=ctx.csv[ctx.cursor++].split(",");
    assert.equal(line.length,30);
    const sequence=E.prefixes(read,{original:old,changed:fresh,first:tick,once});
    assert(sequence.length>0);
    const identity=line[29].trim();
    assert(!cutoffs.has(identity));
    cutoffs.set(identity,sequence.map(x=>[x.tick,x.mask,x.state,x.base,x.action,x.terminal]));
    const expected=[ctx.name,arm,seed,bucket,i,...origin,scope,o,tick,25-tick,...before.state,
      E.kind(m),m,before.legal.join(" "),before.eligible.join(" "),before.action,after.action,
      old.lost,fresh.lost,once.lost,old.terminal,fresh.terminal,once.terminal];
    assert.deepEqual(line.slice(0,27),expected.map(x=>x===null?"":String(x)));
    const query=new URLSearchParams({split:ctx.name,arm,seed,b:bucket,i,frame:20,scope,order:o});
    assert.equal(line[29],"orders.html#"+query);
    if(changed){
      const best=E.minimum(read,origin,scope,o,soft(fresh));
      assert.equal(best.length,Number(line[27]));
      assert.equal(best.map(v=>v.join("=")).join(" "),line[28],"earliest shortest proof");
      proofOfMinimum(read,origin,scope,o,line,soft(fresh));stats.flips++;
    }else{
      assert.equal(line[27],"");assert.equal(line[28],"");
    }
  }
  if(flags[0]){
    const outcomes=E.outcomes(read,origin);
    assert.deepEqual(outcomes.map(x=>x.order),priority);
    for(const row of outcomes){
      for(const k of ["empty","tie","both"]){
        const j=row.order==="012"?0:rules.findIndex(([scope,o])=>scope===k && o===row.order);
        assert.equal(row[k],terminals[j]);
      }
      const hit=scope=>Number(row[scope]==="soft");
      assert.equal(row.interaction,hit("both")-hit("empty")-hit("tie")+Number(soft(old)));
    }
  }
  stats.flights+=16;
  if(!soft(old))failedOriginal(ctx,arm,seed,20,bucket,i,origin,read,old,
      [0,11,12,13,14,15].map(j=>Number(terminals[j]==="soft")));
  assert.equal(proof.fail.get(idx)||0,lost,"miss mask");
  if(flags[0]){assert.deepEqual(proof.flags.get(idx),flags);stats.changed++;}
  else assert(!proof.flags.has(idx));
}

function probability(ctx,arm,seed,read){
  const digest=hash(), word=Buffer.allocUnsafe(8);
  let idx=ctx.p.seeds.indexOf(seed)*ctx.p.starts.length;
  for(const [b,i,...s] of ctx.p.starts){
    const v=E.probability(read,s);
    assert(v>=0n && v<=6n**24n);
    if(v>0n && v<6n**24n)stats.mixed++;
    if(ctx.arm[arm].flags.has(idx++)){
      const values=[E.probability(read,s,"empty"),E.probability(read,s,"tie"),v];
      const units=values.map(x=>x.toString(16).padStart(16,"0"));
      scoped.push(emit([ctx.name,arm,seed,b-1,i,...units]));
    }
    word.writeBigUInt64BE(v);digest.update(word);stats.flights++;
  }
  ctx.proof.update(emit([ctx.name,arm,seed,digest.digest("hex")]));
}
// Supplemental expectations. Compare every probability, original result and
// counter to the sealed binary record, then compare the exact table to the page.
const base85="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~";
function unpackFresh(value){
  assert.equal(value.length,960);
  const buf=Buffer.allocUnsafe(768);
  for(let i=0;i<192;i++){
    let word=0;
    for(let j=0;j<5;j++){
      const x=base85.indexOf(value[i*5+j]);
      assert(x>=0 && x<85);word=85*word+x;
    }
    buf.writeUInt32BE(word,i*4);
  }
  return buf;
}
const M=6n**24n,common=columns.reduce((acc,x)=>acc*BigInt(x),1n);
const short=mode==="shortcuts"?require("./orders_shortcuts")({E,stats,priority,columns,common,proofOfMinimum}):null;
const sync=mode==="sync"?require("./orders_sync_check")({E,stats,priority,columns,common,summary}):null;
function freshTotals(){
  return Object.fromEntries(["live","peer"].map(k=>[k,Array.from({length:23},()=>[0n,0,0])]));
}
const freshPanel=freshTotals(),initial=new Map(),rescued=[];
function fresh(ctx,arm,seed,rows,key){
  const bytes=Buffer.allocUnsafe(9*size);
  ctx.proof.update(emit([ctx.name,arm,seed]));
  for(let frame=0;frame<23;frame++){
    guard();
    const delta=frame===21?-1:frame===22?1:0,read=E.policy(rows,key,Math.min(frame,20));
    const sums=ctx.total[arm][frame];
    if(!frame)for(const a of rows.values())assert(a[0]===0 && a[21]>0);
    let offset=0;
    for(const [b,i,h,v,f] of ctx.p.starts){
      const s=[h,v,Math.min(24,Math.max(0,f+delta))];
      if(i%64===0)guard();
      const old=E.fly(read,s),ok=Number(soft(old));
      const coordinate=frame===0?s.join():"";
      let p=frame===0?initial.get(coordinate):undefined;
      if(p===undefined){
        p=E.probability(read,s);
        if(!frame)initial.set(coordinate,p);
      }
      assert(0n<=p && p<=M && (ok?p>0n:p<M));
      if(!ok && frame>=6 && frame<=20){
        const hits=priority.map(o=>Number(soft(E.fly(read,s,"both",o))));
        if(frame<20){
          const path=failedOriginal(ctx,arm,seed,frame,b,i,s,read,old,hits);
          assert.equal(!!path,p>0n,"eligible recovery vs exact probability");
        }
        if(p>0n)rescued.push({split:ctx.name,arm,frame,seed,bucket:b,index:i,origin:s,
                              hits:priority.filter((_,j)=>hits[j]),units:p.toString()});
      }
      bytes.writeBigUInt64BE(p,offset);bytes[offset+8]=ok;
      offset+=9;
      sums[0]+=(common/BigInt(columns[b-1]))*p;
      sums[1]+=Number(!ok && p>0n);
      sums[2]+=Number(ok && p<M);
      stats.mixed+=Number(0n<p && p<M);
      stats.flights++;
    }
    assert.equal(offset,bytes.length);ctx.proof.update(bytes);
  }
}
function validateFresh(ctx){
  const buf=unpackFresh(record("fresh",ctx.name));
  assert.equal(ctx.proof.digest("hex"),buf.subarray(0,32).toString("hex"),"probability or 012 mismatch");
  let offset=32;
  for(const arm of ["live","peer"])for(let f=0;f<23;f++){
    const word=(buf.readBigUInt64BE(offset)<<64n)+buf.readBigUInt64BE(offset+8);
    offset+=16;
    const row=ctx.total[arm][f];
    assert.deepEqual(row,[word>>26n,Number((word>>13n)%8192n),Number(word%8192n)]);
    for(let j=0;j<3;j++)freshPanel[arm][f][j]+=row[j];
  }
  assert.equal(offset,buf.length);
}
function checkFreshTable(){
  const table=summary.fresh_history;
  assert(table.post_hoc && table.contrast==="live-peer" && table.panel==="SH");
  assert.equal(summary.seals.fresh,json(runs,"1148","fresh","index.json").science);
  assert.equal(table.rows.length,23);
  const check=(text,units,scale=1n)=>{
    const [n,d=1n]=text.split("/").map(BigInt);
    assert(d>0n);assert.equal(n*3600n*common*M*scale,units*d);
  };
  let area=0n;
  for(let i=0;i<23;i++){
    const row=table.rows[i];
    assert.equal(row.label,i<21?2000*i:i===21?"fuel-1":"fuel+1");
    for(const a of ["live","peer"]){
      const [score,gain,loss]=freshPanel[a][i];
      check(row[a].fresh,score);
      assert.equal(row[a].recoverable,gain);assert.equal(row[a].vulnerable,loss);
    }
    const delta=freshPanel.live[i][0]-freshPanel.peer[i][0];
    check(row.fresh,delta);
    if(i<=20)area+=delta*(i===0 || i===20?1n:2n);
  }
  check(table.area.fresh,area,40n);
  const last=rescued.filter(x=>x.frame===freshPanel[x.arm].slice(0,21).findLastIndex(row=>row[1]>0));
  const compare=(a,b)=>a.split.localeCompare(b.split) || a.arm.localeCompare(b.arm) ||
                       a.seed-b.seed || a.bucket-b.bucket || a.index-b.index;
  assert.deepEqual(last.sort(compare),[...table.rescues].sort(compare),"last recoverable losses");
}
function curve(ctx,arm,seed,rows,key) {
  let s=ctx.p.starts;
  const words=Buffer.allocUnsafe(size);
  ctx.proof.update(emit([ctx.name,arm,seed]));
  for(let i=0;i<23;i++){
    const delta=i===21?-1:i===22?1:0;
    const read=E.policy(rows,key,Math.min(i,20));
    for(let k=0;k<size;k++){
      const [b,idx,h,v,f]=s[k];
      const launch=[h,v,Math.min(24,Math.max(f+delta,0))];
      let flags=0;
      for(let j=0;j<priority.length;j++) flags|=Number(soft(E.fly(read,launch,"both",priority[j])))<<j;
      words[k]=flags;
    }
    ctx.proof.update(words);
    stats.flights+=size*6;guard();
  }
}
function history(ctx,arm,seed,rows,key){
  ctx.proof.update(emit([ctx.name,arm,seed]));
  for(let frame=0;frame<=20;frame++){
    guard();
    const read=E.policy(rows,key,frame);
    const raw=Buffer.allocUnsafe(size*53);
    let offset=0;
    for(const [b,i,...s] of ctx.p.starts){
      const old=E.fly(read,s);
      const begin=offset;
      offset+=3;
      let hits=Number(soft(old)),mask=0;
      for(let k=1;k<16;k++){
        const next=E.fly(read,s,...rules[k]);
        hits|=Number(soft(next))<<k;
        if(k<11)continue;
        const at=next.moves.findIndex((m,j)=>m.action!==old.moves[j]?.action);
        if(at<0){
          assert.equal(old.moves.length,next.moves.length);
          assert.equal(soft(old),soft(next));continue;
        }
        mask|=1<<(k-11);stats.events++;
        if(soft(old)!==soft(next))stats.flips++;
        const left=old.moves[at],right=next.moves[at];
        assert.equal(left.mask,right.mask);
        E.diagnose(old);E.diagnose(next);
        const one=E.diagnose(E.fly(read,s,"both","012",right));
        const [h,v,f]=left.state;
        raw.set([at+1,h,v+32,f,left.mask,left.action,right.action,
                 old.lost||0,next.lost||0,one.lost||0],offset);
        offset+=10;
      }
      raw.writeUInt16BE(hits,begin);raw[begin+2]=mask;
      stats.flights+=16;
    }
    ctx.proof.update(raw.subarray(0,offset));
  }
}
// Cross-check the 6k prefix scan. The independent reader reruns 25 elapsed cutoffs.
// This version uses the viewer's actual marked suffixes and reconstructs both clocks.
const earlyHash=hash(),endNames=["soft","crash","escape","timeout"];
const profile=()=>Array.from({length:25},()=>Array(6).fill(0));
const earlyTicks=profile(),earlyMarks=profile();
function crossing(ctx,arm,seed,rows,key){
  ctx.proof.update(emit([ctx.name,arm,seed]));
  const read=E.policy(rows,key,3);
  const buffer=Buffer.allocUnsafe(size*6*(3+8*24));
  let length=0;
  for(const [b,i,...s] of ctx.p.starts){
    if(i%32===0)guard();
    const factor=(arm==="live"?1:-1)*Number(common)/columns[b-1];
    assert(Number.isSafeInteger(factor));
    for(let j=0;j<6;j++){
      const flight=E.compare(read,s,"both",priority[j]);
      const marks=E.prefixes(read,flight);
      const end=endNames.indexOf(flight.changed.terminal);
      assert(end>=0);
      buffer[length++]=end;
      buffer[length++]=flight.changed.lost||0;
      buffer[length++]=marks.length;
      const base=Number(soft(flight.original));
      earlyMarks[0][j]+=factor*base;
      earlyTicks[0][j]+=factor*base;
      if(marks.length)stats.events++;
      for(const [k,m] of marks.entries()){
        const [h,v,f]=m.state,code=endNames.indexOf(m.terminal);
        assert(code>=0);
        buffer.set([m.tick,h,v+32,f,m.mask,m.base,m.action,code],length);
        length+=8;
        earlyMarks[k+1][j]+=factor*m.difference;
        earlyTicks[m.tick][j]+=factor*m.difference;
        stats.paths++;
        if(m.difference)stats.flips++;
      }
      stats.flights++;
    }
  }
  ctx.proof.update(buffer.subarray(0,length));
}
function checkCrossing(){
  const sealed=summary.history.frames[3].rows;
  assert.equal(stats.flights,1440*355*6);
  const audit=[];
  for(const [mode,c] of [["tick",earlyTicks],["mark",earlyMarks]]){
    for(let j=0;j<6;j++){
      let n=0;
      const series=c.map(row=>n+=row[j]);
      assert(series.every(Number.isSafeInteger));
      assert.equal(series[0],sealed[0].delta);
      assert.equal(n,sealed[j].delta);
      if(mode==="mark")assert.equal(series[1]-series[0],sealed[j].once);
      audit.push(series);
      console.log(priority[j],mode,"early signs",series.map(x=>x>0?"+":x<0?"-":"0").join(""));
    }
  }
  const digest=earlyHash.digest("hex");
  console.log("Early digest",digest,"profiles",sha(emit(audit)));
  const expected=option("early-digest","");
  if(expected)assert.equal(digest,expected,"early prefix evidence mismatch");
  const profileDigest=option("profiles-digest","");
  if(profileDigest)assert.equal(sha(emit(audit)),profileDigest,"two clocks mismatch");
}
// A distinct launch loop for each pair of missing and tie priorities.
// Use numeric addition to preserve all 36 bits, including positions 32 through 35.
const gridProof=[];
function gridFlights(ctx,k,seed,read) {
  const buf=Buffer.alloc(ctx.p.starts.length*5);
  for(let i=0;i<ctx.p.starts.length;i++){
    if(i%32===0)guard();
    const origin=ctx.p.starts[i].slice(2);
    let bits=0;
    for(let w=0;w<36;w++){
      const empty=priority[Math.floor(w/6)],tie=priority[w%6];
      let state=origin,end="";
      for(let left=24;left>0;left--){
        const mask=read(...state);
        const move=E.select(mask,state[2],"both",mask===0?empty:tie);
        [state,end]=E.step(...state,move,left);
        if(end)break;
      }
      assert(end);
      if(end==="soft")bits+=2**w;
      stats.flights++;
    }
    buf.writeUIntLE(bits,i*5,5);
  }
  gridProof.push([ctx.name,k,seed,sha(buf)]);
}
// Compare a new fallback with the same fallback plus a new tie priority.
// The isolated first tie restores the new fallback, including off-prefix rows.
const tieProof=hash();
function addTies(ctx,k,seed,read){
  const digit=trip=>Number(soft(trip));
  const tape=trip=>trip.moves.map(t=>t.action).join("");
  const person=ctx.p.seeds.indexOf(seed);
  assert(person>=0);
  for(const [rank,o] of priority.entries()){
    const flags=["","",""],events=[];
    for(const [z,[bucket,j,...origin]] of ctx.p.starts.entries()){
      if(!(z%64))guard();
      const first=E.fly(read,origin,"empty",o),last=E.fly(read,origin,"both",o);
      const lost=ctx.arm[k].fail.get(person*size+z)||0;
      assert.equal(soft(first),!(lost&(1<<rank)));
      assert.equal(soft(last),!(lost&(1<<(rank?10+rank:0))));
      const move=last.moves.find((r,i)=>first.moves[i]?.action!==r.action);
      let centre=first;
      if(move){
        assert.equal(E.kind(move.mask),"tie");
        assert.deepEqual(move.state,first.moves[move.tick-1].state);
        centre=E.fly(read,origin,"empty",o,move);
        const all=[first,centre,last];
        const event=[all.map(digit),move.tick,move.state,move.mask,all.map(tape),
                     all.map(path=>E.diagnose(path).lost)];
        events.push([ctx.name,k,seed,o,bucket,j,origin,event]);
        stats.events++;
        stats.flips+=Number(digit(first)!==digit(last));
      }else{
        assert.equal(first.moves.length,last.moves.length);
        assert.equal(first.terminal,last.terminal);
      }
      flags[0]+=digit(first);flags[1]+=digit(centre);flags[2]+=digit(last);
      stats.flights+=2+Number(!!move);
    }
    tieProof.update(emit([ctx.name,k,seed,o,flags]));
    for(const entry of events)tieProof.update(emit(entry));
  }
}
async function runSplit(name) {
  const p=book.partitions[name], kind=name.slice(0,2);
  const cfg=json(old[kind],"config.json");
  assert.deepEqual(p.seeds,cfg.splits[name]);
  const pools=compressed(runs,"1100",name,"sealed.json.gz");
  assert.deepEqual(pools.map(x=>x.length),columns);
  const all=pools.flatMap((group,b)=>group.map((x,i)=>[b+1,i,...x]));
  if(kind==="SH")assert.deepEqual(p.starts,all);
  else{
    assert.deepEqual(p.starts.map(x=>x.slice(2)),[[14,-4,8],[15,-4,8]]);
    for(const [b,i,...s] of p.starts)assert.deepEqual(pools[b-1][i],s);
  }
  const keys=Object.fromEntries(cfg.order.map(k=>[k,E.fuelKey(cfg.arms[k].fuel)]));
  for(const k of p.arms)assert.deepEqual(book.fuel[k==="joint"?"joint":"live"],cfg.arms[k].fuel);
  const replay=record("replay",name);
  assert.deepEqual(Object.keys(replay).sort(),[...p.arms].sort());
  const ctx={name,p,proof:hash(),csv:fileCases.filter(r=>r.startsWith(name+",")),cursor:0,arm:{}};
  if(mode==="fresh")ctx.total=freshTotals();
  for(const k of p.arms)ctx.arm[k]={orig:hash(),events:hash(),fail:new Map(replay[k].misses),
      flags:new Map(p.events[k].map(([key,...flags])=>[key,flags]))};
  assert.equal(p.packets.length,p.seeds.length/2);
  batch();
  const start=performance.now();
  for(let group=0;group<(pilot?1:p.packets.length);group++){
    const packet=p.packets[group];
    await E.authenticate(packet);
    const actual=E.decode(packet.data,p.arms.length*2);
    if(mode==="masks"||mode==="baseline")checkAllOld(p,name,group,keys,cfg,actual,ctx.proof,all);
    else for(let a=0;a<actual.length;a++){
      guard();
      const k=p.arms[a>>1],seed=p.seeds[group*2+a%2], rows=actual[a];
      if(primaryOnly && k!=="live" && k!=="peer")continue;
      const read=E.policy(rows,keys[k],20);
      if(mode==="endpoint"){
        for(let z=0;z<p.starts.length;z++)endpointRecord(ctx,k,seed,read,p.starts[z],z);
      }else if(mode==="uniform")probability(ctx,k,seed,read);
      else if(mode==="history")history(ctx,k,seed,rows,keys[k]);
      else if(mode==="fresh")fresh(ctx,k,seed,rows,keys[k]);
      else if(mode==="crossing")crossing(ctx,k,seed,rows,keys[k]);
      else if(mode==="shortcuts")short.record(ctx,k,seed,rows,keys[k]);
      else if(mode==="sync")sync.record(ctx,k,seed,read);
      else if(mode==="separated")gridFlights(ctx,k,seed,read);
      else if(mode==="add-ties")addTies(ctx,k,seed,read);
      else curve(ctx,k,seed,rows,keys[k]);
      stats.students++;
    }
    stats.pairs++;batch();
  }
  if(!pilot){
    switch(mode){
      case "masks":assert.equal(ctx.proof.digest("hex"),record("audit",name).masks);break;
      case "endpoint":
        for(const k of p.arms){
          assert.equal(ctx.arm[k].orig.digest("hex"),replay[k].original);
          assert.equal(ctx.arm[k].events.digest("hex"),replay[k].events);
        }
        assert.equal(ctx.cursor,ctx.csv.length);break;
      case "curve":assert.equal(ctx.proof.digest("hex"),record("extension",name).paths);break;
      case "history":assert.equal(ctx.proof.digest("hex"),record("history",name).paths);break;
      case "fresh":validateFresh(ctx);break;
      case "crossing":earlyHash.update(ctx.proof.digest());break;
      case "sync":sync.finished(name);break;
      case "uniform":assert.equal(ctx.proof.digest("hex"),record("uniform",name).digest);break;
    }
  }
  console.log(pilot?"timing only":"verified",name,mode,"s",((performance.now()-start)/1000).toFixed(3));
  guard();
}
async function main(){
  console.log("Local page parity",mode,summary.digest);
  for(const name of work)await runSplit(name);
  if(!pilot && work.length===names.length){
    const enrolled=mode==="curve"||mode==="sync"?3600:primaryOnly?1440:mode==="baseline"||mode==="masks"?6240:3792;
    assert.equal(stats.students,enrolled);
    if(mode==="fresh" || mode==="endpoint"){
      const digest=sha(failures.sort().join("\n"));
      console.log("Failures",mode,failures.length,digest);
      const expected=option("failure-digest","");
      if(expected)assert.equal(digest,expected,"failure witnesses differ");
    }
    if(mode==="endpoint"){
      assert.equal(stats.events,fileCases.length);
      assert.equal(stats.flights,1278384*16);
      assert.equal(stats.flips,Object.values(summary.catalogue.totals).reduce((s,x)=>s+x.flips,0));
      assert.equal(cutoffs.size,stats.events);
      const ordered=Array.from(cutoffs.keys()).sort().map(k=>[k,cutoffs.get(k)]);
      const prefixHash=sha(emit(ordered));
      console.log("Prefix audit",cutoffs.size,"departures",ordered.reduce((a,[,b])=>a+b.length,0),"marks",prefixHash);
      const expected=option("prefix-digest","");
      if(expected)assert.equal(prefixHash,expected,"prefix cutoffs differ");
    }
    if(mode==="baseline")assert.equal(stats.flights,6240*355*21);
    if(mode==="uniform"){
      assert.equal(stats.flights,1278384);
      assert.equal(scoped.length,2995);
      const result=sha(scoped.sort().join("\n"));
      const expected=option("scope-digest","");
      console.log("Scoped probability digest",scoped.length,result);
      if(expected)assert.equal(result,expected,"stepwise scopes differ");
    }
    if(mode==="curve")assert.equal(stats.flights,3600*23*355*6);
    if(mode==="crossing")checkCrossing();
    if(mode==="shortcuts")short.verify(summary);
    if(mode==="sync")sync.verify();
    if(mode==="add-ties"){
      assert.equal(stats.flights-stats.events,2*1440*355*6);
      const digest=tieProof.digest("hex"),expected=option("tie-digest","");
      console.log("Additional tied choices",stats.events,stats.flips,digest);
      if(expected)assert.equal(digest,expected,"new fallback and isolated tied decisions");
    }
    if(mode==="separated"){
      assert.equal(stats.flights,1278384*36);
      assert.equal(gridProof.length,3792);
      gridProof.sort((x,y)=>x[0]<y[0]?-1:x[0]>y[0]?1:x[1]<y[1]?-1:x[1]>y[1]?1:x[2]-y[2]);
      const digest=sha(emit(gridProof)),expected=option("grid-digest","");
      console.log("Separated orders",digest);
      if(expected)assert.equal(digest,expected,"off-diagonal joint outcomes");
    }
    if(mode==="fresh"){
      assert.equal(stats.flights,1440*23*355);checkFreshTable();
    }
    if(mode==="history"){
      assert.equal(stats.flights,1440*21*355*16);
      assert.equal(stats.events,summary.history.moved);
      assert.equal(stats.flips,summary.history.flipped);
    }
  }
  console.log("Coverage",JSON.stringify(stats));
  finish();
}
main().catch(err=>{console.error(err);process.exitCode=1;});

/* Compare the actual offline decoder against signed 031 policies and 1149 word commitments. */
"use strict";
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const crypto=require("node:crypto");
const {root,flag,option,guard,batch,finish}=require("./orders_limits");
require("../web/orders/engine.js");
require("../web/retention/model.js");
const F=globalThis.OrdersFlight, M=globalThis.RetentionModel;
const sha=raw=>crypto.createHash("sha256").update(raw).digest("hex");
const read=(key)=>fs.readFileSync(path.join(root,key));
const folder=flag("preview")?".work/round7/preview/":"report/";
const modes=["model","files","catalogue","pilot","all"];
const mode=option("mode","files");
assert(modes.includes(mode),"unknown test");
const keys=["SH","SC"].flatMap((panel,index)=>Array.from({length:index?16:36},(_,i)=>panel+String(i+1).padStart(2,"0")));
function block(page,key,verified=true) {
  const open='<script type="application/json" id="'+key+'">';
  const text=page.split(open);
  assert.equal(text.length,2,"missing block "+key);
  const raw=text[1].split("</script>",1)[0];
  if(verified)assert(page.includes('<meta name="'+key+'-sha256" content="'+sha(raw)+'">'));
  return JSON.parse(raw);
}
function illustrativeFlights() {
  // Synthetic decision rows in the hand examples. The blank initial policy
  // and the same later policy at every saved frame are both valid histories.
  const key=(h,v,f)=>(64*h+v+32)*8+Math.min(f,5);
  const table=rows=>new Map(rows.map(([h,v,f,mask])=>
    [key(h,v,f),Uint8Array.from([0,...Array(20).fill(mask),1])]));
  const result=(rows,start,scope="both")=>M.history(table(rows),key,{start,scope,frame:20,order:"210"});
  const starts=[[1,-1,2],[1,0,5],[1,0,2]];
  const first=[[1,0,4,4],[2,1,2,4],[2,1,3,1],[2,0,3,1],[1,-1,3,2]];
  const second=[...first,[1,-1,2,2],[1,0,5,2],[1,0,2,4]];
  const words=rows=>starts.map(start=>result(rows,start).masks[20]);
  assert.deepEqual(words(first),[60,51,15]);
  assert.deepEqual(words(second),[63,0,0]);
  for(const [rows,expected] of [
    [[[1,0,4,5],[1,-1,2,2]],[true,true,false]],
    [[[1,0,3,1],[2,1,2,1],[2,0,2,1],[1,-1,2,5]],[false,true,true]]
  ]){
    const actual=["empty","tie","both"].map(scope=>result(rows,[1,0,4],scope).J[20]===1);
    assert.deepEqual(actual,expected);
  }
  // 012 stops before the corrupt row. A different priority reaches it.
  const broken=table([[2,1,2,1]]);
  broken.get(key(2,1,2))[20]=0;
  const lookup=F.policy(broken,key,20);
  assert.equal(F.fly(lookup,[1,0,4],"both","012").terminal,"soft");
  assert.throws(()=>F.fly(lookup,[1,0,4],"both","210"),/corrupt row/);
  assert.throws(()=>M.history(broken,key,{start:[1,0,4],scope:"both",order:"012",frame:20}));
}
function elementary() {
  illustrativeFlights();
  assert.deepEqual(M.timeline([0,...Array(20).fill(63)]).durable,1);
  const example=[63,31,63,62,63,...Array(16).fill(0)];
  const event=M.timeline(example);
  assert.deepEqual(event.losses,[1,3,5]);
  assert.deepEqual(event.recoveries,[2,4]);
  assert.equal(event.durable,null);
  assert.equal(event.last_loss,5);
  for(const seq of [[],Array(21).fill(64),Array(21).fill(null),Array(20).fill(0)])assert.throws(()=>M.timeline(seq));
  for(const address of ["#foo=no","#lang=de","#lang=en&lang=en","#split=SH01","#seed=10z","#seed=-1"]) {
    assert.throws(()=>M.parse(address));
  }
  const sample={split:"SH01",seed:123,b:1,i:0,arm:"peer",vs:"peer",frame:20,scope:"both",order:"210"};
  assert.deepEqual(M.parse(M.fragment(sample,"en")),{item:sample,lang:"en"});
  const key=F.fuelKey({kind:"energy"});
  const item={...sample,start:[1,0,2]};
  const history=M.history(new Map(),key,item);
  assert.deepEqual(history.masks,Array(21).fill(15));
  assert.equal(history.first_order,1);
  assert.equal(history.first_selected,1);
  assert.deepEqual(M.history(new Map(),key,{...item,scope:"tie"}).masks,Array(21).fill(63));
  const zero=M.history(new Map(),key,{...item,start:[1,0,0]});
  assert.equal(zero.first_order,null);
  assert.deepEqual(zero.S,Array(21).fill(1));
  const damaged=new Map([[key(1,0,2),new Uint8Array(22)]]);
  assert.throws(()=>M.history(damaged,key,item));
  assert.throws(()=>M.change(history.paths["012"],zero.paths["012"]));
  console.log("Three-launch reversal, two interactions, damaged branch, zero fuel, address and transitions OK");
}
function load() {
  const page=read(folder+"retention.html").toString("utf8");
  const index=JSON.parse(read(folder+"retention_index.json"));
  assert.equal(sha(page),index.outputs["retention.html"].sha256);
  for(const file of ["orders/engine.js","retention/model.js","orders/scene.js","retention/style.css",
                     "retention/locale.js","retention/view.js","retention/results.js","retention/app.js"]){
    const raw=read("web/"+file).toString("utf8").replaceAll("\r\n","\n");
    assert(page.includes(raw),"stale asset "+file);
  }
  const data=block(page,"findings"),book=block(page,"catalogue"),downloads=block(page,"downloads");
  M.checkCatalogue(book);
  assert.equal(sha(M.stable(book)),data.catalogue);
  assert.equal(index.catalogue,data.catalogue);
  assert.deepEqual(data,JSON.parse(read(folder+"retention.json")));
  assert.deepEqual(Object.keys(downloads).sort(),Object.keys(index.outputs).filter(k=>k!=="retention.html").sort());
  assert.deepEqual(data.summary.evidence,JSON.parse(read("runs/1149/index.json")));
  return {book,data,index,downloads};
}
async function examples({book,data,index,downloads}) {
  // Reject duplicate students or physical launches in otherwise valid JSON.
  const section=book.partitions.SH01;
  const pretend=change=>({partitions:{...book.partitions,SH01:{...section,...change}}});
  const starts=section.starts, seeds=section.seeds;
  assert.throws(()=>M.checkCatalogue(pretend({seeds:[seeds[1],...seeds.slice(1)]})),/students/);
  for(const entry of [starts[1],[...starts[0].slice(0,2),...starts[1].slice(2)],
                      [...starts[0].slice(0,2),0,0,0]]){
    assert.throws(()=>M.checkCatalogue(pretend({starts:[entry,...starts.slice(1)]})),/launch/);
  }
  const play=M.reader(book);
  for(const [name,receipt] of Object.entries(downloads)){
    guard();
    const raw=await M.unpack(receipt);
    assert.deepEqual(Buffer.from(raw),read(folder+name));
    assert.equal(raw.length,index.outputs[name].bytes);
    assert.equal(sha(raw),index.outputs[name].sha256);
    batch();
  }
  const item=downloads["retention_cases.csv"];
  await assert.rejects(()=>M.unpack({...item,bytes:item.bytes+1}));
  await assert.rejects(()=>M.unpack({...item,sha256:"e".repeat(64)}));
  let checked=0;
  for(const [label,address] of Object.entries(data.diagnostics.examples)){
    const result=await play(address);
    const proof=data.diagnostics.case_checks[label];
    assert.equal(sha(M.stable(result)),proof.sha256,"named case "+label);
    assert.equal(proof.link,"retention.html"+M.fragment(result.selection));
    assert.equal(result.first_between,proof.first_between);
    assert.equal(M.caseCsv(result).trim().split("\n").length,43);
    checked++;batch();
  }
  const valid=data.diagnostics.examples.help;
  for(const invalid of [{i:2000},{seed:-1},{b:8},{start:[0,0,0]},{vs:"joint"},{order:"123"},
                       {frame:21},{scope:"once"},{split:"SH37"}])await assert.rejects(()=>play({...valid,...invalid}));
  const packet=book.partitions[valid.split].packets[0];
  await assert.rejects(()=>F.authenticate({...packet, data:packet.data.slice(2)}));
  console.log(Object.keys(downloads).length,"embedded downloads and",checked,"complete example digests OK");
}
async function catalogue({book}) {
  const old=block(read("report/orders.html").toString("utf8"),"catalogue",false);
  assert.deepEqual(book.fuel,old.fuel);
  let groups=0,members=0,policies=0;
  for(const name of keys) {
    const a=book.partitions[name], b=old.partitions[name];
    assert.deepEqual(a.seeds,b.seeds);
    assert.deepEqual(a.starts,b.starts);
    assert.equal(a.packets.length,b.packets.length);
    for(let i=0;i<a.packets.length;i++){
      guard();
      await F.authenticate(a.packets[i]);await F.authenticate(b.packets[i]);
      const rows=F.decode(a.packets[i].data,a.arms.length*2);
      const orig=F.decode(b.packets[i].data,b.arms.length*2);
      for(let j=0;j<rows.length;j++){
        const row=orig[2*b.arms.indexOf(a.arms[j>>1])+(j%2)];
        assert.deepEqual(rows[j],row);
        members++;
        policies+=21;
      }
      groups++;batch();
    }
  }
  assert.equal(groups,408);
  assert.equal(members,2352);
  console.log("031 projected unchanged",groups,"dyads",members,"members",policies,"frames");
}
const CODES=[["both","012"],...["empty","tie","both"].flatMap(s=>F.ORDERS.slice(1).map(o=>[s,o]))];
// A different time representation from the Python code. Each column of
// 21 landings becomes one integer. Changes of bit value locate the events.
const TICKS=(1<<21)-1;
const firstBit=x=>x?31-Math.clz32(x&-x):21;
const lastBit=x=>x?31-Math.clz32(x):21;
function events(bits){
  const change=bits^((bits<<1)&TICKS), downs=change&~bits, ups=change&bits;
  return {
    first:firstBit(bits), first_loss:firstBit(downs), last_loss:lastBit(downs),
    first_recovery:firstBit(ups&(ups-1)), durable:32-Math.clz32(TICKS^bits)
  };
}
function verifyEvents(){
  for(let length=0;length<=8;length++){
    for(let digits=0;digits<2**length;digits++){
      for(const tail of [0,TICKS&~((1<<length)-1)]){
        const bits=digits|tail;
        const row=M.timeline(Array.from({length:21},(_,j)=>bits&(1<<j)?63:31));
        assert.deepEqual(events(bits),{first:row.first??21,first_loss:row.losses[0]??21,
          last_loss:row.last_loss??21,first_recovery:row.recoveries[0]??21,durable:row.durable??21});
      }
    }
  }
}
function observationCheck(data){
  const counts={}, coarse={}, paired=new Map(), full=data.summary.denominator;
  const scales=[107,89,71,53,35].map(n=>full/(720*5*n));
  const grids=[2,5].map(stride=>{
    const times=Array.from({length:20/stride+1},(_,i)=>i*stride);
    return {stride,times,bits:times.reduce((m,t)=>m|(1<<t),0)};
  });
  for(const arm of ["live","peer","clock"]){
    counts[arm]=Object.fromEntries(Object.keys(events(0)).map(k=>[k,Array.from({length:22},()=>[0,0])]));
    coarse[arm]=Object.fromEntries(grids.map(g=>[g.stride,{n:0,w:0,over:g.times.map(()=>0)}]));
  }
  function add(table,launches){
    for(let i=0;i<launches.length;i++){
      const weight=scales[launches[i][0]-1];
      const times={};
      for(const key of ["live","peer","clock"]){
        const number=table[key][i], missing=TICKS^number;
        const record=events(number);
        times[key]=record;
        for(const kind in record){
          const row=counts[key][kind][record[kind]];
          row[0]++;row[1]+=weight;
        }
        for(const grid of grids) {
          const observed=32-Math.clz32(missing&grid.bits);
          if(observed===record.durable)continue;
          const q=coarse[key][grid.stride];
          let inflated=false;
          grid.times.forEach((t,k)=>{
            if(t>=observed && t<record.durable){q.over[k]+=weight;inflated=true;}
          });
          if(inflated){q.n++;q.w+=weight;}
        }
      }
      for(const kind of ["first","durable"]){
        const k=[kind,times.live[kind],times.peer[kind]].join("/");
        if(!paired.has(k))paired.set(k,[0,0]);
        const row=paired.get(k);
        row[0]++;row[1]+=weight;
      }
    }
  }
  function check(){
    const d=data.diagnostics;
    assert.deepEqual(counts,d.attainment);
    assert.equal(paired.size,d.paired_onset.length);
    for(const [kind,i,j,n,w] of d.paired_onset)assert.deepEqual(paired.get([kind,i,j].join("/")),[n,w]);
    for(const row of d.grid)for(const [arm,measured] of Object.entries(row.arms)){
      const result=coarse[arm][row.stride];
      assert.deepEqual(result,{n:measured.slots,w:measured.units,over:measured.by_time});
      const sums=result.over;
      assert.equal(row.stride*(2*sums.reduce((u,v)=>u+v,0)-sums[0]-sums.at(-1)),measured.areas.hidden);
    }
    console.log("Independent 21-bit event, paired onset and checkpoint thinning counts OK");
  }
  return {add,check};
}
function flyAll(rows,key,start,tick){
  const query=F.policy(rows,key,tick);
  let word=0;
  for(let j=0;j<CODES.length;j++){
    const [scope,order]=CODES[j];
    const result=F.fly(query,start,scope,order);
    if(result.terminal==="soft")word+=2**j;
  }
  return word;
}
async function direct({book,data},pilot) {
  const from=keys.indexOf(option("first","SH01")), to=keys.indexOf(option("last","SC16"));
  assert(from>=0 && to>=from,"invalid range");
  const fuel={live:F.fuelKey(book.fuel.live),joint:F.fuelKey(book.fuel.joint)};
  let positions=0, cells=0;
  const hashes={}, observed=observationCheck(data);
  for(const name of pilot?["SH01","SC01"]:keys.slice(from,to+1)){
    const begin=performance.now(), start=positions;
    const view=book.partitions[name], count=pilot?1:view.packets.length;
    const starts=view.starts.map(s=>s.slice(2));
    const proof=crypto.createHash("sha256");
    const binary=read("runs/1149/"+name+".bin");
    assert.equal(sha(binary),data.summary.evidence.files[name+".bin"]??data.summary.evidence.files[name]);
    assert.equal(sha(binary.subarray(0,-32)),binary.subarray(-32).toString("hex"));
    const expected=binary.subarray(40,72).toString("hex");
    const pack=Buffer.alloc(starts.length*2);
    for(let g=0;g<count;g++){
      guard();
      await F.authenticate(view.packets[g]);
      const rows=F.decode(view.packets[g].data,view.arms.length*2);
      for(let j=0;j<2;j++){
        const seed=view.seeds[2*g+j];
        const table={};
        for(let arm=0;arm<view.arms.length;arm++){
          const label=view.arms[arm],key=fuel[label==="joint"?"joint":"live"];
          const outcomes=new Uint32Array(starts.length);
          table[label]=outcomes;
          const member=rows[2*arm+j];
          proof.update(JSON.stringify([name,seed,label]));
          const witness=(2*g+j+arm)%starts.length;
          const checks=M.history(member,key,{start:starts[witness],scope:"both",frame:20,order:"210"});
          for(let t=0;t<=20;t++){
            guard();
            for(let i=0;i<starts.length;i++){
              const word=flyAll(member,key,starts[i],t);
              if((word&63489)===63489)outcomes[i]|=1<<t;
              if(i===witness)assert.equal((word&1)|((word>>10)&62),checks.masks[t]);
              pack.writeUInt16BE(word,i*2);
            }
            positions+=starts.length;
            cells++;
            proof.update(pack);
          }
          batch();
        }
        if(name.startsWith("SH"))observed.add(table,view.starts);
      }
    }
    const actual=proof.digest("hex");
    if(!pilot){
      assert.equal(actual,expected,"all sixteen outcomes at "+name);
      hashes[name]=actual;
    }
    console.log(pilot?"timing only":"verified",name,(positions-start)*16,"flights",
                ((performance.now()-begin)/1000).toFixed(3),"s");
  }
  if(!pilot && from===0 && to===51){
    assert.equal(positions,16110864);
    assert.equal(sha(M.stable(hashes)),data.summary.evidence.masks);
    observed.check();
  }
  console.log(cells,"frame rows",positions,"positions",positions*16,"flights",pilot?"timing only":"verified");
}
(async()=>{
  elementary();
  verifyEvents();
  if(mode!=="model"){
    const source=load();
    batch();
    if(mode==="catalogue")await catalogue(source);
    else if(mode==="files")await examples(source);
    else await direct(source,mode==="pilot");
  }
  finish();
})().catch(e=>{console.error(e);process.exitCode=1;});

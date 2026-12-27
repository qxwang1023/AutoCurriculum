/* Node's standard library only. Corrupt records must never be read as empty rows. */
"use strict";
const assert = require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
for(const file of ["interface", "scene", "engine", "evidence"].map(x=>"web/orders/"+x+".js")
               .concat(["check_orders","orders_page_check","orders_physics","orders_limits"].map(x=>"tools/"+x+".js"))){
  new vm.Script(fs.readFileSync(path.join(__dirname,"..",file),"utf-8"),{filename:file});
}
require("../web/orders/engine.js");
const E=globalThis.OrdersFlight;
const key=E.fuelKey({kind:"energy"});
const base=E.policy(new Map(),key,20);
assert.equal(base(15,-4,8),0);
assert.throws(()=>base(15,-4,-1));
assert.throws(()=>E.decode("",2));
assert.throws(()=>E.decode("AIAAAB8=",2));
assert.throws(()=>E.policy(undefined,key,20));
assert.throws(()=>E.policy(new Map(),key,21));
const marks=new Uint8Array(22), address=key(1,0,1);
marks[21]=7;
const read=E.policy(new Map([[address,marks]]),key,20);
assert.throws(()=>read(1,0,1)); // stored zero
marks[20]=4;
assert.throws(()=>read(1,0,1)); // fuel below two
marks[20]=3;
assert.equal(read(1,0,1),3);
assert.equal(E.select(3,1,"empty","210"),0);
assert.equal(E.select(3,1,"tie","210"),1);
assert.equal(E.select(0,0,"both","210"),0);
assert.equal(E.select(0,1,"both","201"),0);
assert.equal(E.select(0,1,"both","210"),1);
assert.equal(E.select(4,2,"both","012"),2);
assert.deepEqual(E.step(1,0,0,0,1),[[0,-1,0],"soft"]);
assert.deepEqual(E.step(2,0,0,0,1),[[1,-1,0],"timeout"]);
assert.deepEqual(E.step(40,1,2,2,1),[[42,2,0],"escape"]);
assert.throws(()=>E.step(5,-2,1,2,22));
assert.throws(()=>E.eligible(0, -1));
assert.throws(()=>E.eligible(0, 1.25));
for (const order of E.ORDERS) {
  assert.notEqual(E.fly(base,[2,0,2],"both",order).terminal,"soft");
  for (let f=0; f<=4; f++) for (let m=0; m<2**(Math.min(f,2)+1); m++) {
    const eligible=[0,1,2].filter(x=>x<=f && (!m || ((m>>x)&1)));
    const alt=Array.from(order,Number).find(x=>eligible.includes(x));
    assert.equal(E.select(m,f,"both",order),alt);
    assert.equal(E.select(m,f,"tie",order),m?alt:0);
    assert.equal(E.select(m,f,"empty",order),m?eligible[0]:alt);
  }
}
assert.equal(E.probability(base,[2,0,2]),11n*6n**22n);
const two=E.compare(base,[15,-4,8],"empty","102");
assert.equal(two.first,1);
assert.equal(two.changed.lost,1);
assert.deepEqual(two.original.moves[0].viable,[0]);
assert.deepEqual(E.compare(base,[14,-4,8],"tie","210").original.moves[0].viable,[1]);
assert.equal(E.compare(base,[3,-2,0],"empty","210").first,null);
assert.equal(E.ruleID("both","201"),14);
assert.throws(()=>E.ruleID("empty","011"));
const widths=[107,89,71,53,35], denominator=5*widths.reduce((x,y)=>x*y);
const groups=widths.flatMap((n,b)=>Array.from({length:n},(_,i)=>[b+1,i,1,0,0]));
const perfect=E.scoreStudent(base,groups,"both","012","landing",1);
assert.deepEqual(perfect,{hits:widths,score:denominator,scale:denominator,current:"soft"});
groups[354]=[5,34,2,-1,2];
assert.equal(E.scoreStudent(base,groups,"both","012","landing",354).score,denominator-denominator/175);
assert.equal(E.scoreStudent(base,groups,"both","102","landing",354).score,denominator);
assert.throws(()=>E.scoreStudent(base,groups.slice(0,-1),"both","102","landing",0));
assert.throws(()=>E.scoreStudent(base,groups,"both","102","landing",355));
const sc=[[5,0,14,-4,8],[5,1,15,-4,8]];
const brakes=(h,v,f)=>h===15?0:(h===14 || (h===10 && v===-4))?2:f>=2?4:1;
assert.deepEqual(E.scoreStudent(brakes,sc,"both","012","both",1).hits,[1,1]);
assert.equal(E.scoreStudent(brakes,sc,"both","012","firm",1).score,0);
assert.equal(E.scoreStudent(brakes,sc,"both","102","both",1).score,0);
assert.equal(E.scoreStudent(brakes,sc,"both","102","h14",0).score,1);
assert.throws(()=>E.scoreStudent(brakes,sc.toReversed(),"both","102","h14",0));
assert.throws(()=>E.scoreStudent(brakes,sc,"both","102","unknown",0));
assert.deepEqual(E.continuations([15,-4,8],24).actions,[0]);
assert.deepEqual(E.continuations([14,-4,8],24).actions,[1]);
assert.deepEqual(E.continuations([15,-4,7],24).actions,[]);
assert.deepEqual(E.continuations([1,0,0],1),{counts:[1],total:1,times:2,actions:[0]});
assert.deepEqual(E.continuations([2,-1,2],1).actions,[]);
assert.deepEqual(E.continuations([2,-1,2],2).actions,[1]);
assert.throws(()=>E.continuations([5,-2,1],25));
assert.throws(()=>E.continuations([4,0,-1],12));
assert.deepEqual(E.minimum(base,[2,-1,2],"both","102",true),[[1,1],[2,1]]);
assert.deepEqual(E.minimum(base,[1,-1,1],"empty","102",true),[[1,1]]);
assert.deepEqual(E.minimum(base,[1,0,0],"empty","102",true),[]);
assert.equal(E.minimum(base,[1,0,0],"empty","102",false),null);
const bothNeeded=(h,v,f)=>h===1&&v===-1&&f===1?3:0;
const cut=E.compare(bothNeeded,[2,-1,2],"both","102");
assert.deepEqual(E.prefixes(bothNeeded,cut),[
  {tick:1,state:[2,-1,2],mask:0,base:0,action:1,terminal:"crash",difference:0},
  {tick:2,state:[1,-1,1],mask:3,base:0,action:1,terminal:"soft",difference:1}
]);
assert.deepEqual(E.prefixes(base,E.compare(base,[1,0,0],"both","210")),[]);
assert.throws(()=>E.prefixes(bothNeeded,{...cut,first:2}));
const effects=E.outcomes(bothNeeded,[2,-1,2]);
assert.deepEqual(effects.map(x=>x.order),E.ORDERS);
assert.deepEqual(effects[0],{order:"012",empty:"crash",tie:"crash",both:"crash",interaction:0});
assert.deepEqual(effects[2],{order:"102",empty:"crash",tie:"crash",both:"soft",interaction:1});
assert.equal(E.probability(bothNeeded,[2,-1,2],"empty"),0n);
assert.equal(E.probability(bothNeeded,[2,-1,2],"tie"),0n);
assert(E.probability(bothNeeded,[2,-1,2],"both")>0n);
assert.throws(()=>E.probability(bothNeeded,[2,-1,2],"missing"));
assert.deepEqual(E.eligibleWitness(bothNeeded,[2,-1,2],true),
                 [[1,[2,-1,2],0,0,1],[2,[1,-1,1],3,0,1]]);
assert.deepEqual(E.eligibleWitness(bothNeeded,[2,-1,2],false),[]);
assert.equal(E.eligibleWitness(()=>1,[2,-1,2],true),null);
assert.equal(E.eligibleWitness(()=>0,[1,0,0],false),null);
assert(E.outcomes(base,[1,0,0]).every(r=>r.interaction===0 && r.both==="soft"));
const small=(h,v,f)=>({"1,0,1":3,"2,-1,2":5,"3,0,3":6})[[h,v,f].join()]||0;
function strings(start,scope,order){
  const results=[[],[]];
  function visit(state,t,used) {
    const [h,v,f]=state, m=small(h,v,f);
    const first=E.select(m,f,"both","012"), other=E.select(m,f,scope,order);
    for (const a of new Set([first,other])){
      const w=v+a-1, y=h+w;
      const next=a===first?used:used.concat([[t,a]]);
      if (y<1 || y>40 || t===24) results[Number(y<1 && w>=-1)].push(next);
      else visit([y,w,f-a],t+1,next);
    }
  }
  visit(start,1,[]);
  const encode=x=>x.map(([t,a])=>String(t).padStart(2,"0")+" "+a).join(",");
  return results.map(rows=>rows.sort((x,y)=>x.length-y.length||encode(x).localeCompare(encode(y)))[0]??null);
}
for(let h=1;h<=4;h++)for(let v=-2;v<=0;v++)for(let f=0;f<=3;f++){
  const start=[h,v,f];
  for (const [s,o] of [["both","201"],["both","102"],["empty","210"],["tie","120"]]){
    const expected=strings(start,s,o);
    for(let i=0;i<=1;i++)assert.deepEqual(E.minimum(small,start,s,o,Boolean(i)),expected[i]);
    const test=E.compare(small,start,s,o);
    const changes=E.prefixes(small,test);
    assert.equal(changes.reduce((t,m)=>t+m.difference,0),
      Number(test.changed.terminal==="soft")-Number(test.original.terminal==="soft"));
  }
}
{
  const a={delta:6,split:[7,-1,0,0],interval:[2,10]};
  const b={delta:-3,split:[-2,-4,3,0],interval:[-8,2]};
  assert.deepEqual(E.mixtureKnots(a,b),[
    {n:0,d:1,mean:false,partitions:[2]},{n:2,d:3,mean:true,partitions:[]},
    {n:7,d:9,mean:false,partitions:[0]}]);
  const x=E.mixture(a,b,2,3);
  assert.deepEqual(x.bySplit,[1,-1,1,0]);assert.equal(x.delta,0);
  assert.deepEqual(x.signs,[2,1,1]);assert.equal(x.expected,1);
  assert.deepEqual(E.mixture(b,a,1,3),x);
  assert.deepEqual(E.mixture(a,b,7,9).signs,[1,2,1]);
  assert.deepEqual(E.mixtureKnots(a,a),[]);
  for(const bad of [[0,0],[3,2],[-1,1],[.5,1]])assert.throws(()=>E.mixture(a,b,...bad));
  assert.throws(()=>E.mixture({...a,delta:7},b,1,2));
  const scale=10**11;
  const huge={delta:7*scale+1,split:[7*scale+1],interval:[-2,4]};
  const small={delta:-2*scale,split:[-2*scale],interval:[-4,2]};
  assert.deepEqual(E.mixture(huge,small,huge.delta,huge.delta-small.delta).signs,[0,1,0]);
}
console.log("Offline engine checks passed");

/* Node's standard library only. Corrupt records must never be read as empty rows. */
"use strict";
const assert = require("node:assert/strict");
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
console.log("Offline engine checks passed");

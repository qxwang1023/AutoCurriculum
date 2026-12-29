/* Check all identities and role checksums. Only PT01 supplies the practice-stream test seeds. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const crypto = require("node:crypto");
const path = require("node:path");
const {root,guard} = require("./orders_limits");
const {Sampler,stream,population,enrollment} = require("./replication_sampler");
const {key,decode,exchange} = require("./replication_learner");
const roster = JSON.parse(fs.readFileSync(path.join(root,"configs/replication-roster.json")));
const ids = enrollment(roster,population(),guard);
assert.equal(ids.length,756);
assert(roster.pilot.seeds.every(k=>!ids.includes(k)));
const digest = crypto.createHash("sha256");
const buffer = Buffer.alloc(8);
const put32 = n => {
  buffer.writeUInt32BE(n);
  digest.update(buffer.subarray(0,4));
};
for (const seed of [0,1,2**32-1,2**32,...roster.pilot.seeds]) {
  guard();
  const direct = new Sampler(seed);
  for (let i=0; i<2048; i++) put32(direct.word());
  const rng = stream(seed,"feedback");
  for (let i=0; i<512; i++) {
    buffer.writeDoubleBE(rng.uniform());
    digest.update(buffer);
    for (const n of [1,2,3,4,255,256,257,1000000000]) put32(rng.below(n));
    for (const n of [108,161,214,267,322]) digest.update(Buffer.from(rng.menu(n).flatMap(v=>[v>>>8,v&255])));
  }
}
assert.throws(()=>new Sampler(1).below(0));
assert.throws(()=>exchange([]));
for (const n of [1,2,255,256,257,513,1201]) {
  guard();
  const tape = Array.from({length:n},(_,i)=>[i%5,i]);
  const read = exchange(tape);
  const tail = tape.slice(-256);
  for (let i=0;i<n+3*tail.length;i++) {
    const entry = i<n ? tape[i] : tail[(i-n)%tail.length];
    assert.deepEqual(read(i*3),[3*i,...entry,i<n?"peer":"tail",1,[i,n]]);
  }
}
for (let h=1;h<=40;h++) {
  for (let v=-32;v<32;v++) {
    for (let f=0;f<=24;f++) {
      const g = f<4 ? f : 4+Number((f+2)**2 >= 4*h+2*v*v+1);
      assert.deepEqual(decode(key(h,v,f)), [h,v,g]);
    }
  }
  guard();
}
process.stdout.write(digest.digest("hex"));

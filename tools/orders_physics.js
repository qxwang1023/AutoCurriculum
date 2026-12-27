/* Compare the fuel-free duration bound to direct reachability on the complete domain. */
"use strict";
const fs=require("node:fs"),path=require("node:path"),zlib=require("node:zlib"),crypto=require("node:crypto");
const assert=require("node:assert/strict");
const {root,flag,option,guard,batch,finish}=require("./orders_limits");
require("../web/orders/engine.js");
const E=globalThis.OrdersFlight;
const pilot=flag("pilot"), target=option("expect",null);
const hash=()=>crypto.createHash("sha256");
function read(key,sha){
  guard();
  const raw=fs.readFileSync(path.join(root,key));
  if(sha)assert.equal(hash().update(raw).digest("hex"),sha,key);
  return JSON.parse(key.endsWith(".gz")?zlib.gunzipSync(raw):raw);
}
const pack=(h,v,f)=>((h*64+v+32)*25+f);
const unpack=k=>[Math.floor(k/(25*64)),Math.floor(k/25)%64-32,k%25];
const registered=read("configs/orders.json");
const roster=read("runs/1100/manifest.json",registered.enrollment).splits;
const layers=Array.from({length:25},()=>new Set());
for(const panel of ["SC","SH"]){
  const spec=registered.panels[panel];
  const splits=read(`runs/${spec.run}/config.json`,spec.config).splits;
  for(const name of Object.keys(splits)){
    if(pilot && !name.endsWith("01"))continue;
    const pools=read(`runs/1100/${name}/sealed.json.gz`,roster[name].archives.sealed);
    for(const [h,v,f] of pools.flat()){
      if(panel==="SC"){
        if(v===-4 && f===8 && [14,15].includes(h))layers[24].add(pack(h,v,f));
      }else for(const d of [-1,0,1])layers[24].add(pack(h,v,Math.min(24,Math.max(0,f+d))));
    }
    guard();
  }
}
batch();
let transitions=0;
for(let remaining=24;remaining>0;remaining--){
  for(const k of layers[remaining]){
    const state=unpack(k);
    for(let a=0;a<=Math.min(state[2],2);a++){
      if(++transitions%2048===0)guard();
      const [next,end]=E.step(...state,a,remaining);
      if(!end){
        assert(next[1]>=-32 && next[1]<=31);
        layers[remaining-1].add(pack(...next));
      }
    }
  }
  batch();
}
assert.equal(layers[0].size,0);
const sha=hash(), buf=Buffer.alloc(14);
let vertices=0;
for(let left=1;left<=24;left++){
  for(const key of [...layers[left]].sort((x,y)=>x-y)){
    if(++vertices%1024===0)guard();
    const s=unpack(key);
    const {total,times,actions}=E.continuations(s,left);
    const mask=actions.reduce((m,a)=>m|1<<a,0);
    buf.set([left,s[0],s[1]+32,s[2],mask]);
    buf.writeUIntBE(total,5,5);buf.writeUInt32BE(times,10);
    sha.update(buf);
  }
  batch();
}
const proof=sha.digest("hex");
console.log(pilot?"test launches":"all launches",vertices,"vertices",transitions,"edges",proof);
if(target)assert.equal(proof,target,"independent state-count proof");
finish();

/* Local caps for optional tests. A unit is a dyad or one short UI scenario. */
"use strict";
const fs=require("node:fs"), path=require("node:path");
const root=path.resolve(__dirname,"..");
const start=performance.now();
const total=1000*Number(process.env.AC_CHECK_SECONDS||1800);
let last=start, longest=0, batches=0;
const statePath=path.join(root,"STATE.json"), stop=path.join(root,"STOP_REQUESTED");
const flag=x=>process.argv.includes("--"+x);
const option=(key,fallback)=>{
  const pos=process.argv.indexOf("--"+key);
  if(pos===-1)return fallback;
  if(!process.argv[pos+1])throw new Error("missing "+key);
  return process.argv[pos+1];
};
const historical=fs.existsSync(statePath)?JSON.parse(fs.readFileSync(statePath,"utf-8")):{};
const boundary=["active","acceptance"].includes(historical.status)?Date.parse(historical.deadline):Infinity;
function guard(){
  if(fs.existsSync(stop))throw new Error("STOP_REQUESTED preserved");
  if(performance.now()-start>total || Date.now()+1000>=boundary)throw new Error("time limit");
  if(performance.now()-last>=160000)throw new Error("batch time exceeded");
  if(process.resourceUsage().maxRSS>=800*1024)throw new Error("node memory guard");
}
function batch(){
  guard();
  const now=performance.now();
  longest=Math.max(longest,now-last);
  batches++;last=now;
  guard();
}
function finish(){
  batch();
  const rss=process.resourceUsage().maxRSS*1024;
  console.log(`${batches} units, longest ${(longest/1000).toFixed(3)}s, node peak ${rss} bytes, elapsed ${((performance.now()-start)/1000).toFixed(3)}s`);
}
guard();
const report=path.join(root,flag("preview")?".work/round6/preview":"report");
module.exports={root,report,guard,batch,finish,flag,option};

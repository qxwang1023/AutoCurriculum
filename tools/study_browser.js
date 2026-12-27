"use strict";
/* Optional UI checks in an already installed browser. All test files stay here. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const root=path.resolve(__dirname,".."),report=path.join(root,process.argv.includes("--fixture")?".work/fixture":"report");
const dir=path.join(root,".work","browser");
const flag=s=>process.argv.includes("--"+s);
function check(){
  if(fs.existsSync(path.join(root,"STOP_REQUESTED")))throw Error("STOP_REQUESTED");
  const record=path.join(root,"STATE.json");
  if(fs.existsSync(record)){
    const state=JSON.parse(fs.readFileSync(record,"utf8"));
    if(["active","acceptance"].includes(state.status)&&Date.parse(state.deadline)<Date.now()+5000)
      throw Error("time limit");
  }
}
check();
fs.mkdirSync(dir,{recursive:true});
for(const key of ["TEMP","TMP","TMPDIR"])process.env[key]=dir;
for(const key of ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","MKL_NUM_THREADS","UV_THREADPOOL_SIZE"])
  process.env[key]="1";
const {chromium}=require("playwright");
const exe=process.env.AC_BROWSER||(process.platform==="win32" ? (flag("edge")?
  path.join(process.env["ProgramFiles(x86)"],"Microsoft","Edge","Application","msedge.exe"):
  path.join(process.env.ProgramFiles,"Google","Chrome","Application","chrome.exe")):undefined);
const flags=["--disable-gpu","--disable-background-networking","--disable-extensions","--no-first-run",
  "--no-default-browser-check","--disable-logging","--no-pings","--disable-breakpad","--num-raster-threads=1",
  "--renderer-process-limit=1","--js-flags=--single-threaded","--disk-cache-size=1048576",
  "--disable-features=OptimizationHints,MediaRouter,Translate"];
async function browserTest(run,extraFlags=[]){
  const browser=await chromium.launch({headless:true,executablePath:exe,args:[...flags,...extraFlags]});
  const errors=[];
  try{
    console.log(flag("edge")?"Edge":"Chrome",browser.version(),"| synthetic, local | CPU");
    const context=await browser.newContext({offline:true,serviceWorkers:"block",acceptDownloads:true,
      reducedMotion:"no-preference",locale:"zh-CN",viewport:{width:1366,height:768}});
    const page=await context.newPage();
    page.setDefaultTimeout(9000);
    page.on("pageerror",e=>{errors.push(e.message);console.error(e.message);});
    page.on("request",req=>{if(/^https?:/i.test(req.url()))errors.push(req.url());});
    page.on("console",m=>{if(m.type()==="error")errors.push(m.text());});
    await run(page);
    assert.deepEqual(errors,[]);
    await context.close();
    console.log("No network requests or page errors");
  }finally{await browser.close();}
}

const settle=page=>page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
module.exports={root,report,dir,flag,check,browserTest,settle};

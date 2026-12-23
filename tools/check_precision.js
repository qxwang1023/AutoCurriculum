"use strict";
/* Optional UI checks in an already installed browser. All test files stay here. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const root=path.resolve(__dirname,".."),report=path.join(root,process.argv.includes("--fixture")?".work/fixture":"report");
const url=pathToFileURL(path.join(report,"precision.html")).href;
const dir=path.join(root,".work","browser");
const flag=s=>process.argv.includes("--"+s);
if(flag("help")){
  console.log("node tools/check_precision.js [--edge] [--screenshots] [--guide-images] [--fixture]");
  process.exit(0);
}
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
async function browserTest(run){
  const browser=await chromium.launch({headless:true,executablePath:exe,args:flags});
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
async function ready(page){
  await page.waitForFunction(()=>!document.querySelector("#notice").hidden||
    (document.querySelector("#scene").getAttribute("aria-busy")==="false"&&document.querySelector("#files button")));
  assert.equal(await page.locator("#notice").textContent(),"");
  await settle(page);
}
async function open(page,query=""){
  check();
  await page.goto(url+query);
  await ready(page);
}
async function capture(page,label){
  if(flag("screenshots"))await page.screenshot({path:path.join(dir,(flag("fixture")?"fixture-":"precision-")+label+".png")});
}
async function checkLayout(page,width,lang){
  check();
  await page.setViewportSize({width,height:width>850?900:844});
  await settle(page);
  const data=await page.evaluate(()=>{
    const errors=[];
    const fit=(el,id)=>{
      if(el.scrollWidth>el.clientWidth+2)errors.push([id,el.scrollWidth,el.clientWidth]);
    };
    fit(document.documentElement,"page");
    const selectors=["header",".bar","nav",".hero",".paper",".switch",".estimate",".grid-row",".counts",
      "#locator",".shortcuts",".filters","#strips",".strip-row",".strip-row button","#instant",
      "#disagreements",".incident",".plot","#bars",".reading",".files","footer"];
    for(const sel of selectors)for(const el of all(sel))if(!el.hidden)fit(el,sel);
    for(const el of all(".cell")){
      if(el.clientWidth<14||el.clientHeight<20)errors.push(["cell",el.clientWidth,el.clientHeight]);
    }
    if(get("matrix").querySelectorAll("button.cell").length!==columns*7)errors.push("matrix");
    if(![6,12,18,36].includes(columns))errors.push("column count");
    if(get("matrix").querySelectorAll('[aria-pressed=true]').length!==1)errors.push("selection");
    if(all("#strips button").length!==63)errors.push("checkpoint count");
    if(!get("estimate").textContent.includes(format(current().mean)))errors.push("estimate");
    if(!get("instant").textContent.includes(landed(result("live",S.cp))))errors.push("reading");
    if(!all(".grid-row button.cell").every(el=>{
      const n=rowData()[+el.dataset.level].splits[el.dataset.split];
      return el.textContent===symbol(n)&&el.classList.contains(marker(n));
    }))errors.push("cell binding");
    return errors.slice(0,10);
  });
  assert.deepEqual(data,[],lang+" width="+width+" "+JSON.stringify(data));
  if([320,390,768,1366].includes(width))await capture(page,lang+"-"+width);
}
async function layouts(page){
  const widths=[320,360,375,390,414,480,520,550,600,650,720,768,820,900,980,1024,1110,1220,1280,1366];
  for(const lang of ["zh","en"]){
    await open(page,"?lang="+lang);
    for(const w of widths)await checkLayout(page,w,lang);
    if(flag("guide-images")){
      assert.ok(!flag("fixture"));
      const h=await page.evaluate(()=>Math.ceil(get("locator").getBoundingClientRect().bottom)+22);
      await page.screenshot({clip:{x:0,y:0,width:1366,height:h},path:path.join(root,"docs","precision-"+lang+".png")});
    }
    if(flag("screenshots")){
      for(const section of ["starts","course","shares","data"]){
        await page.evaluate(id=>get(id).scrollIntoView(),section);await settle(page);await capture(page,lang+"-"+section);
      }
    }
  }
  console.log(2*widths.length,"precision layouts in two languages passed");
}
async function interact(page){
  await open(page);
  const click=async sel=>page.locator(sel).first().click();
  const choose=async(sel,v)=>{await page.locator(sel).selectOption(String(v));await ready(page);};
  const state=()=>page.evaluate(()=>[S.split,S.slot,S.task,S.cp,S.base,S.metric]);
  const original=await state();
  await click("#lang");
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  for(const base of ["clock","yoked"])for(const k of ["auc","end"]){
    await click("#controls [data-key="+base+"]");await click("#measures [data-key="+k+"]");
    assert.equal(await page.evaluate(([a,b])=>S.base===a&&S.metric===b&&
      get("estimate").textContent.includes(format(D.effects["live-"+a][b].adjusted_low)),[base,k]),true);
  }
  await click("#matrix [data-level='0'][data-split=Z11]");
  await page.keyboard.press("ArrowDown");await page.keyboard.press("ArrowRight");
  assert.deepEqual(await page.evaluate(()=>[S.pick,S.level]),["Z12",1]);
  await click("#subset summary");
  assert.equal(await page.locator("#subset .subset-rate").count(),3);
  assert.equal(await page.evaluate(()=>get("subsetView").textContent.includes("12,870")&&get("subsetView").textContent.includes("Z12")),true);
  await click("#loadBlock");await ready(page);
  assert.deepEqual((await state()).slice(0,2),["Z12",8]);
  await choose("#split","Z26");await choose("#seed",26);
  await choose("#bucket","1");await choose("#task",119);
  await click("#strips [data-at='4']");
  assert.deepEqual((await state()).slice(0,4),["Z26",26,119,4]);
  await page.locator("#time").evaluate(el=>{el.value=13;el.dispatchEvent(new Event("input"));});
  assert.equal(await page.locator("#step").textContent(),"26,000");
  await click("#strips [data-at='0']");
  assert.equal(await page.locator("#findDiff").isDisabled(),true);
  await click("#strips [data-at='1']");
  const expected=await page.evaluate(()=>{
    const tasks=scene.starts.map((_,i)=>i).filter(i=>student().live.flags[1][i]!==student()[S.base].flags[1][i]);
    return tasks.find(i=>i>S.task)??tasks[0];
  });
  if(expected!==undefined&&expected!==119){
    await click("#findDiff");await ready(page);
    assert.deepEqual((await state()).slice(0,4),["Z26",26,expected,1]);
    assert.equal(await page.evaluate(()=>result("live",1)!==result(S.base,1)&&+get("task").value===S.task),true);
  }else assert.equal(await page.locator("#findDiff").isDisabled(),true);
  await click("#strips [data-at='13']");
  const target=await state();
  const link=await page.evaluate(()=>locationForStudent());
  assert.ok(link.startsWith(url+"?"));
  await open(page,link.slice(url.length));
  assert.deepEqual(await state(),target);
  const keys=await page.evaluate(()=>all("#examples button").map(el=>el.dataset.case));
  for(const key of keys){
    await click("#examples [data-case="+key+"]");await ready(page);
    assert.equal(await page.evaluate(k=>{
      const a=cases[k];
      if(S.split!==a.split||S.slot!==a.slot||S.task!==a.task||S.cp!==20)return false;
      return arms.filter(m=>!result(m,20)).length===all("#failures .incident").length;
    },key),true);
  }
  await click("#timelineMode [data-key=yoked-clock]");
  await click("#bars [data-key='3']");
  assert.equal(await page.evaluate(()=>S.phase==="yoked-clock"&&S.stepPlot===3&&get("read").textContent.includes("6,000")),true);
  await click("#unit [data-key=draw]");await choose("#local","Z29");
  assert.equal(await page.evaluate(()=>get("localData").textContent.includes(pct(D.local.find(r=>r.split==="Z29"&&r.control==="clock").draw_tv))),true);
  await page.setViewportSize({width:360,height:740});await settle(page);
  await click("#windows [data-key='0']");await click("#matrix [data-level='6'][data-split=Z06]");
  await page.keyboard.press("ArrowRight");
  assert.equal(await page.evaluate(()=>S.pick==="Z07"&&pageStart===6&&document.activeElement.dataset.split==="Z07"),true);
  await page.setViewportSize({width:1366,height:900});await settle(page);
  check();
  const files=await page.locator("#files button").all();
  assert.equal(files.length,14);
  for(const el of files){
    const [download]=await Promise.all([page.waitForEvent("download"),el.click()]);
    const name=download.suggestedFilename();
    assert.equal(name,await el.getAttribute("data-file"));
    const bytes=fs.readFileSync(await download.path());
    const expected=fs.readFileSync(path.join(report,name));
    assert.ok(bytes.equals(expected),"different bytes "+name);
    await download.delete();
  }
  await open(page,"?split=wrong&cp=-5&seed=wrong&task=355&metric=bad");
  assert.deepEqual(await state(),original);
  console.log("Matrix, arrows, nested blocks, subset census, seed and start selection, timeline, gates, URLs and all 14 byte-identical downloads passed");
}
browserTest(async page=>{
  await layouts(page);
  await interact(page);
}).catch(err=>{console.error(err);process.exitCode=1;});

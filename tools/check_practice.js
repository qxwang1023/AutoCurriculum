"use strict";
/* Optional UI checks in an already installed browser. All test files stay here. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const root=path.resolve(__dirname,".."),report=path.join(root,"report");
const url=pathToFileURL(path.join(report,"practice.html")).href;
const dir=path.join(root,".work","browser");
const flag=s=>process.argv.includes("--"+s);
if(flag("help")){
  console.log("node tools/check_practice.js [--edge] [--screenshots] [--guide-images] [--layout-only]");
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
const wait=page=>page.waitForFunction(()=>!!document.querySelector("#files button")&&!document.querySelector("[aria-busy=true]")||!byId("notice").hidden);
const clicked=(page,selector)=>page.locator(selector).first().click();
const choose=(page,selector,value)=>page.locator(selector).selectOption(String(value));
const range=(page,selector,n)=>page.locator(selector).evaluate((el,n)=>{
  el.value=n;el.dispatchEvent(new Event("input",{bubbles:true}));
},n);
const view=async(page,query="")=>{
  check();
  await page.goto(url+query,{waitUntil:"load"});
  await wait(page);
  assert.equal(await page.locator("#notice").textContent(),"");
};
const capture=async(page,label)=>{
  if(flag("screenshots"))await page.screenshot({path:path.join(dir,"practice-"+label+".png"),animations:"disabled"});
};
async function layouts(page){
  await page.emulateMedia({reducedMotion:"reduce"});
  const bad=[];
  for(const lang of ["zh","en"]){
    await view(page,"?lang="+lang);
    await page.evaluate(()=>{all("details").forEach(el=>el.open=true);});
    for(const width of [1366,1600,1190,1090,1024,966,900,821,820,768,680,651,640,480,390,360,320]){
      check();
      await page.setViewportSize({width,height:width===1366?768:890});
      await page.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>{learningPlot();requestAnimationFrame(()=>ok());})));
      const issues=await page.evaluate(()=>{
        const problems=[];
        if(document.documentElement.scrollWidth>innerWidth+1)problems.push("document");
        const rect=sel=>document.querySelector(sel).getBoundingClientRect();
        for(const key of ["header",".intro",".rail",".settings",".studio",".vessel",".meters",".transport",".timeline",
                 ".lesson",".chosen-start",".footline",".section-title",".frame",".effect-tile",".file-grid",".seed-grid",
                 ".filters",".reserve-grid",".map","#phaseBody",".flight-lab","#phaseMode","#binGrid",".fuel-controls",".summary-panel","#learningPlot","#partition","#diagnosis",".scroller+.hint"]){
          for(const el of all(key))if(el.scrollWidth>el.clientWidth+2)problems.push([key,el.clientWidth,el.scrollWidth]);
        }
        for(const side of ["#port","#starboard"]){
          const ship=rect(side+" .vehicle");
          if(ship.top<rect(side+" .meters").bottom-1)problems.push(["overlap",side]);
          if(ship.bottom>rect(side+" .platform").top+2)problems.push(["surface",side]);
        }
        if(/NaN|undefined|Infinity/.test(document.body.innerText))problems.push("numbers");
        if(S.playing||byId("verdictA").textContent!==tr("待起飞","Ready"))problems.push("reduced motion");
        return problems;
      });
      if(issues.length)bad.push([lang,width,issues]);
      if([320,390,820,1024,1366].includes(width))await capture(page,lang+"-"+width);
    }
    await page.setViewportSize({width:1366,height:864});
    await range(page,"#tick",3);
    await page.evaluate(()=>scrollTo(0,0));
    await capture(page,lang+"-pair");
    if(flag("guide-images")){
      const h=await page.locator(".cockpit").evaluate(el=>Math.ceil(el.getBoundingClientRect().bottom)+1);
      await page.screenshot({clip:{x:0,y:0,width:1366,height:h},path:path.join(root,"docs","practice-"+lang+".png")});
    }
    if(flag("screenshots"))for(const id of ["effects","learning","match","errors","records"]){
      await page.evaluate(id=>new Promise(done=>{
        byId(id).scrollIntoView({block:"start"});
        requestAnimationFrame(()=>requestAnimationFrame(()=>done()));
      }),id);
      await capture(page,lang+"-"+id);
    }
  }
  assert.deepEqual(bad,[]);
  console.log("34 desktop and mobile layouts, reduced motion, numbers and geometry passed");
}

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
browserTest(async page=>{
  if(!flag("layout-only"))await interactions(page);
  await layouts(page);
}).catch(err=>{console.error(err);process.exitCode=1;});

async function interactions(page){
  await view(page);
  const state=()=>page.evaluate(()=>[S.split,studentSeed(),S.task,S.cp,S.left,S.right]);
  const initial=await state();
  const checkFlight=async()=>{
    await wait(page);
    assert.equal(await page.evaluate(()=>flights.every((f,i)=>{
      const k=lanes[i],m=[S.left,S.right][i],s=f.frames[Math.min(S.tick,f.text.length)];
      return f.text===arm(m).paths[S.cp].split(".")[S.task]&&
        f.text===all("#strip"+k+" button").map(e=>e.textContent).join("")&&
        s.h===Number(byId("value"+k+"0").textContent)&&
        s.f===Number(byId("value"+k+"2").textContent);
    })),true);
  };
  assert.equal(await page.evaluate(()=>S.playing),true);
  await clicked(page,"#play");
  assert.equal(await page.evaluate(()=>S.playing),false);
  await page.emulateMedia({reducedMotion:"reduce"});
  await checkFlight();
  assert.equal((await state())[3],1);
  const a=await state();
  if(await page.locator("#nextDifferent").isEnabled()){
    await clicked(page,"#nextDifferent");await checkFlight();
    assert.notEqual((await state())[2],a[2]);
    assert.notEqual(...await page.evaluate(()=>flights.map(f=>f.outcome==="soft")));
  }
  await clicked(page,"#examples [data-key=gain]");
  await checkFlight();
  assert.equal(await page.locator("#lesson .menu-row").count(),8);
  assert.equal(await page.evaluate(()=>{
    const opts=arm("live").options[S.cp];
    return opts.reduce((a,b)=>a[2]<=b[2]?a:b)[0]===arm("live").decisions[S.cp][2];
  }),true);
  await clicked(page,"#jumpError");
  assert.equal(await page.evaluate(()=>incidents[S.incident].method===S.right&&incidents[S.incident].task===S.task),true);
  await range(page,"#tick",24);
  assert.deepEqual(await page.evaluate(()=>flights.map(f=>f.outcome==="soft")),[true,false]);
  await clicked(page,"#before");await clicked(page,"#after");await checkFlight();
  await clicked(page,"#stripA button:nth-child(4)");
  assert.equal(await page.evaluate(()=>S.tick),3);
  await clicked(page,"#compareTime");assert.equal((await state())[3],1);
  await range(page,"#point",0);
  assert.equal(await page.locator("#lesson .empty").count(),1);
  await range(page,"#point",20);
  await clicked(page,"#examples [data-key=miss]");await checkFlight();
  assert.deepEqual(await page.evaluate(()=>flights.map(f=>f.outcome==="soft")),[false,true]);
  await clicked(page,"#examples [data-key=fuel]");await checkFlight();
  assert.deepEqual(await page.evaluate(()=>flights.map(f=>f.outcome==="soft")),[true,false]);
  await choose(page,"#split","R36");await wait(page);
  await choose(page,"#seed","7");await choose(page,"#bucket","0");
  await choose(page,"#origin","10");
  for(const m of await page.evaluate(()=>names)){
    check();
    await choose(page,"#left",m);
    await range(page,"#point",9);await checkFlight();await range(page,"#point",20);
    assert.equal((await state())[4],m);
    assert.notEqual((await state())[5],m);
  }
  await choose(page,"#left","yoked");await clicked(page,"#seePeer");
  assert.equal(await page.evaluate(()=>Number(byId("recipient").value)===studentSeed()),true);
  await clicked(page,"#viewDonor");await checkFlight();
  assert.equal((await state())[1],await page.evaluate(()=>cfg.splits.R36[6]));
  await clicked(page,"#viewRecipient");await checkFlight();
  assert.equal(await page.evaluate(()=>S.focus),1);
  const copied=await page.evaluate(()=>permalink());
  const linkState=await state();
  await page.goto(copied);await wait(page);
  assert.deepEqual(await state(),linkState);
  await clicked(page,"#lang");
  assert.equal(await page.evaluate(()=>document.documentElement.lang),"en");
  assert.deepEqual(await state(),linkState);
  await checkFlight();
  await clicked(page,"#resultKind [data-key=live-clock]");
  await clicked(page,"#forest [data-m=end]");
  for(const label of ["live-yoked","live-clock","baseline-legacy","challenger-baseline"]){
    await clicked(page,"#resultKind [data-key="+label+"]");
    assert.equal(await page.evaluate(()=>all(".effect-tile").every(el=>{
      const k=el.dataset.m;
      return el.querySelector(".tag").classList.contains(effect(k).verdict)&&
        el.textContent.includes(effectLabel(k,effect(k).mean));
    })),true);
    assert.equal(await page.locator("#diffPlot .difference").count(),36);
  }
  await choose(page,"#endpoint","end");
  await clicked(page,"[data-split=R05]");
  await clicked(page,"#partition [data-slot='2']");await checkFlight();
  assert.equal((await state())[0],"R05");
  for(const mode of ["forgetting","4","macro"]){
    await choose(page,"#curve",mode);
    await page.locator("#learningPlot").press("Home");
    await page.locator("#learningPlot").press("ArrowRight");
    assert.equal(await page.evaluate(()=>chartAt),1);
    await clicked(page,"#zoom");
    assert.equal(await page.evaluate(()=>chartAt),5);
    await clicked(page,"#zoom");
  }
  await clicked(page,"#legend [data-method=live]");
  assert.equal(await page.evaluate(()=>S.show.has("live")),false);
  await clicked(page,"#units [data-key=draw]");
  await clicked(page,'#heat [data-window="12"]');
  assert.equal(await page.evaluate(()=>S.window===12&&S.units==="draw"),true);
  await choose(page,"#localSplit","R36");
  assert.equal(await page.evaluate(()=>byId("localRows").textContent.includes(
    pct(D.sensitivity.local.find(r=>r.split==="R36"&&r.control==="clock").step_gap,3))),true);
  await clicked(page,"#phaseMode [data-key=yoked-clock]");
  await clicked(page,"#phaseBars button[data-key='7']");
  assert.equal(await page.evaluate(()=>phasePoint===7&&phaseComparison==="yoked-clock"),true);
  await range(page,"#binH",14);await range(page,"#binV",-3);await range(page,"#binF",7);
  assert.equal(await page.evaluate(()=>all(".reserve-grid").map(el=>el.querySelector("strong").textContent).join(",")),"6–8,6–24,7–24");
  assert.equal(await page.evaluate(()=>reserveTable.length),1782);
  assert.equal(await page.locator("#reserveMoves table").count(),1);
  assert.equal(await page.locator("#overlap table").count(),2);
  await range(page,"#binF",6);
  assert.equal(await page.evaluate(()=>all(".reserve-grid")[2].querySelector("strong").textContent),"4–6");
  assert.equal(await page.locator("#reserveMoves table").count(),0);
  await clicked(page,"#useLaunch");
  assert.deepEqual(await page.evaluate(()=>sliders.map(id=>Number(byId(id).value))),await page.evaluate(()=>taskInfo().slice(1)));
  await choose(page,"#errorMethod","legacy");
  await clicked(page,"#mostMissed");
  assert.deepEqual(await page.evaluate(()=>incidents[S.incident].start),[15,-4,8]);
  assert.equal(await page.evaluate(()=>byId("kind").value),"all");
  for(const type of ["tie","unvisited","strict"]){
    await choose(page,"#kind",type);
    await clicked(page,"#binError");
    assert.deepEqual(await page.evaluate(()=>sliders.map(id=>Number(byId(id).value))),await page.evaluate(()=>incidents[S.incident].state));
    await clicked(page,"#watchError");await checkFlight();
    assert.equal(await page.evaluate(()=>{
      const e=incidents[S.incident];
      return e.method===S.left&&studentSeed()===e.seed&&S.tick===e.first&&
        e.action===flights[0].frames[S.tick].a&&e.path===flights[0].text;
    }),true);
  }
  console.log("Playback, menus, five policies, phase decomposition, fuel inspector, charts, filters, reciprocal schedules and deep links passed");
  check();
  await clicked(page,"#download");
  assert.equal(await page.locator("#downloads button").count(),17);
  for(const el of await page.locator("#downloads button").all()){
    const [file]=await Promise.all([page.waitForEvent("download"),el.click()]);
    const name=file.suggestedFilename(),raw=fs.readFileSync(await file.path());
    if(name.endsWith(".csv"))assert.ok(raw.equals(fs.readFileSync(path.join(report,name))));
    else if(name==="practice.json")assert.deepEqual(JSON.parse(raw),JSON.parse(fs.readFileSync(path.join(report,name))));
    else{
      const obj=JSON.parse(raw);
      assert.equal(obj.seed,(await state())[1]);
      assert.deepEqual(obj.methods.map(k=>k.flight.text),await page.evaluate(()=>flights.map(f=>f.text)));
    }
    await file.delete();
  }
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("dialog").isVisible(),false);
  await view(page,"?task=-1&cp=21&left=bad&seed=bad&split=wrong");
  assert.deepEqual(await state(),initial);
  console.log("Fifteen CSV files and two JSON downloads, modal keyboard and URL fallback passed");
}

"use strict";
/* Optional offline UI acceptance test. Requires a local Playwright + Chromium. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const root = path.resolve(__dirname, "..");
const dir = path.join(root, ".work", "browser");
const url = pathToFileURL(path.join(root, "report", "index.html")).href;

if (process.argv.includes("--help")) {
  console.log("node tools/check_browser.js [--screenshots] [--edge] [--guide-images]\nUses a pre-installed local browser. Set AC_BROWSER to its executable if needed.");
  process.exit(0);
}
fs.mkdirSync(dir, {recursive:true});
for (const key of ["TEMP","TMP","TMPDIR"]) process.env[key]=dir;
for (const key of ["OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","UV_THREADPOOL_SIZE"])
  process.env[key]="1";
const {chromium}=require("playwright");
const edge = process.argv.includes("--edge");
const snapshots=process.argv.includes("--screenshots");
const guideImages=process.argv.includes("--guide-images");
const candidate = process.env.AC_BROWSER || (process.platform==="win32" ?
  (edge ? path.join(process.env["ProgramFiles(x86)"],"Microsoft","Edge","Application","msedge.exe") :
          path.join(process.env.ProgramFiles,"Google","Chrome","Application","chrome.exe")) : null);
const executablePath=candidate&&fs.existsSync(candidate)?candidate:undefined;
const args=["--disable-gpu","--disable-component-update","--disable-background-networking","--disable-sync",
  "--no-first-run","--no-default-browser-check","--disable-extensions","--disable-breakpad","--disable-logging",
  "--no-pings","--num-raster-threads=1","--renderer-process-limit=1","--js-flags=--single-threaded",
  "--disk-cache-size=1048576","--disable-features=OptimizationHints,MediaRouter,Translate"];

async function primary(page){
  const text = id=>page.locator("#"+id).innerText();
  const click = id=>page.locator("#"+id).click();
  const attr = (id,key)=>page.locator("#"+id).getAttribute(key);
  const values=async()=>Promise.all(["altitude","speed","fuel","burn"].map(text));
  const commands=async()=>page.locator("#commands button").allTextContents().then(r=>r.join(""));
  await page.goto(url,{waitUntil:"networkidle"});
  assert.equal(await attr("flightStatus","data-state"),"play");
  await page.waitForFunction(()=>document.getElementById("frameNumber").innerText.startsWith("01"));
  await click("play");
  assert.equal(await attr("flightStatus","data-state"),"pause");
  const before=await text("frameNumber");
  // Wait past a full flight tick, proving that pause cancels the timer.
  await page.waitForTimeout(900);
  assert.equal(await text("frameNumber"),before);
  await click("prev");
  assert.deepEqual(await values(),["16","+1","12","–"]);
  await click("next");
  assert.deepEqual(await values(),["16","0","12","0"]);
  await page.locator('[data-frame="4"]').click();
  assert.equal((await values())[3],"1");
  await page.locator("#rate").selectOption("2");
  await click("repeat");
  assert.equal(await attr("flightStatus","data-state"),"play");
  await page.waitForFunction(()=>document.getElementById("flightStatus").dataset.state==="soft");
  assert.deepEqual((await values()).slice(0,2),["0","−1"]);
  assert.equal(await commands(),"0001102202");
  assert.match(await text("reason"),/35,157/);
  assert.match(await text("drawOdds"),/23.1%/);
  await click("actual");
  assert.match(await text("flightTag"),/课堂实录/);
  await click("actual");
  await click("play");
  assert.match(await text("flightTag"),/快照试飞/);
  await page.locator("#checkpoint").press("Home");
  assert.equal(await commands(),"0000000");
  assert.equal(await page.locator("#actual").isDisabled(),true);
  await page.locator("#checkpoint").press("End");
  assert.equal(await commands(),"0001102202");
  for (const teacher of ["uniform","fixed","rolling","progress"]){
    const button=page.locator('[data-method="'+teacher+'"]');
    await button.click();
    assert.equal(await button.getAttribute("aria-pressed"),"true");
    assert.equal(await page.locator("#focus").inputValue(),teacher);
    assert.deepEqual((await values()).slice(0,3),["16","+1","12"]);
  }
  for (const other of ["preview","deficit","positive","middle","no_review","task"]){
    await page.locator("#extras").selectOption(other);
    assert.equal(await page.locator("#interventionTeacher").inputValue(),other);
    assert.equal(await page.locator("#legend button").count(),5);
  }
  await page.locator('[data-method="progress"]').click();
  await page.locator("#seed").selectOption("521");
  await page.locator("#seed").selectOption("503");
  await page.locator("#case").selectOption("2");
  await click("early");
  await click("play");
  assert.equal(await commands(),"00221");
  await page.locator("#viewport").press("End");
  assert.equal(await attr("flightStatus","data-state"),"soft");
  await page.locator("#checkpoint").press("ArrowRight");
  await page.locator("#checkpoint").press("ArrowRight");
  assert.match(await text("stepLabel"),/6,000/);
  await page.locator("#viewport").press("End");
  assert.equal(await attr("flightStatus","data-state"),"crash");
  await click("late");
  await click("play");
  assert.equal(await commands(),"10022");

  const integrity = await page.evaluate(()=>{
    const ids=Array.from(document.querySelectorAll("[id]"),el=>el.id);
    const anonymous=Array.from(document.querySelectorAll("button")).filter(b=>!b.textContent.trim()&&!b.getAttribute("aria-label"));
    const record=JSON.parse(document.getElementById("data").textContent);
    let flights=0,lessons=0;
    for(const students of Object.values(record.replay.students)){
      for(const student of Object.values(students)){
        student.flights.forEach((list,i)=>{
          for(const steps of list){
            simulate(record.replay.cases[i].state,steps);
            flights++;
          }
          for(const [,seq] of student.draws[i]){
            simulate(record.replay.cases[i].state,seq);
            lessons++;
          }
        });
      }
    }
    return {duplicate:ids.filter((id,i)=>ids.indexOf(id)!==i),anonymous:anonymous.length,flights,lessons};
  });
  assert.deepEqual(integrity.duplicate,[]);
  assert.equal(integrity.anonymous,0);
  assert.equal(integrity.flights,13440);
  assert.ok(integrity.lessons>1000);
  console.log("Flight controls, teacher changes and recorded traces OK",integrity);
}

async function charts(page){
  const val=id=>page.locator("#"+id).inputValue();
  const click=id=>page.locator("#"+id).click();
  await page.locator("#focus").selectOption("fixed");
  const grid=page.locator("#heat button");
  assert.equal(await grid.count(),100);
  const view=await grid.first().boundingBox();
  assert.ok(view.width>5&&view.height>18);
  assert.match(await grid.first().getAttribute("title"),/100\.0%/);
  assert.match(await grid.last().getAttribute("title"),/100\.0%/);
  await grid.first().click();
  assert.equal(await val("checkpoint"),"1");
  assert.equal(await val("bucket"),"0");
  await grid.first().press("ArrowDown");
  await page.keyboard.press("Enter");
  assert.equal(await val("bucket"),"1");
  await click("forgetMetric");
  assert.match(await page.locator("#curveTitle").innerText(),/回落/);
  await page.locator("#bucket").selectOption("-1");
  assert.ok((await page.locator("#curve path[stroke-width]").count())>=4);
  await page.locator('[data-legend="fixed"]').click();
  assert.equal(await page.locator("#curve path[stroke-width]").count(),3);
  await page.locator('[data-legend="fixed"]').click();
  await click("rateMetric");
  const shape=await page.locator("#curve").boundingBox();
  await page.locator("#curve").click({position:{x:40+(.5*(shape.width-51)),y:shape.height/2}});
  assert.equal(await val("checkpoint"),"10");
  await click("altTable");
  assert.equal(await page.locator("#resultsTable tbody tr").count(),4);
  assert.match(await page.locator("#resultsTable").innerText(),/0.9384/);
  assert.equal(await val("pair"),"fuel/uniform");
  assert.match(await page.locator("#pairedText").innerText(),/\+0.0671/);
  await page.locator("#breakdown>summary").click();
  assert.equal(await page.locator("#effectBuckets .effect-row").count(),5);
  assert.equal(await page.locator("#effectSeeds button").count(),16);
  assert.match(await page.locator("#positiveCount").innerText(),/16\/16/);
  await page.locator("#pair").selectOption("progress-uniform");
  assert.match(await page.locator("#positiveCount").innerText(),/5\/16/);
  await click("mainTable");
  assert.equal(await page.locator("#resultsTable tbody tr").count(),10);
  assert.match(await page.locator("#positiveCount").innerText(),/7\/16/);
  assert.match(await page.locator("#influence").innerText(),/−0\.0101.+−0\.0064/);
  assert.equal(await page.locator("#effectBuckets i.below").count(),5);
  const mean=await page.locator("#effectBuckets").innerText();
  const seed503=page.locator('[data-effect-seed="503"]');
  await seed503.click();
  assert.match(await page.locator("#effectScope").innerText(),/503/);
  assert.notEqual(await page.locator("#effectBuckets").innerText(),mean);
  await click("allSeeds");
  assert.equal(await page.locator("#effectBuckets").innerText(),mean);
  if(snapshots) await page.locator("#breakdown").screenshot({path:path.join(dir,"buckets.png"),animations:"disabled"});
  await page.locator("#pair").selectOption("preview-rolling");
  assert.match(await page.locator("#pairedText").innerText(),/0.0847|0.0846/);
  assert.match(await page.locator("#positiveCount").innerText(),/16\/16/);
  await page.locator("#interventionTeacher").selectOption("rolling");
  assert.match(await page.locator("#dropRatio").innerText(),/0 \/ 160/);
  if (await page.locator("#stress").isVisible()) {
    assert.match(await page.locator("#stressText").innerText(),/23\/32/);
    await click("stressWorst");
    assert.match(await page.locator("#stressText").innerText(),/47/);
    assert.match(await page.locator("#stressNumber").innerText(),/34\.58/);
    await click("stressAll");
  }
  await click("comparePlay");
  await page.waitForFunction(()=>document.querySelectorAll("#comparison .result-tag").length===2);
  assert.deepEqual(await page.locator("#comparison .case-heading b").allTextContents(),["0/64","63/64"]);
  await page.locator("#methods>summary").click();
  assert.ok(await page.locator("#methodCopy").isVisible());
  console.log("Heatmap, point selection, tables, intervention and paired failure replay OK");
}

async function downloads(page){
  const kinds=await page.locator("[data-export]").evaluateAll(items=>items.map(k=>k.dataset.export));
  assert.equal(kinds.length,9);
  for(const kind of kinds){
    await page.locator("#downloads summary").click();
    const event=page.waitForEvent("download");
    await page.locator('[data-export="'+kind+'"]').click();
    const download=await event;
    assert.match(download.suggestedFilename(),new RegExp("^autocurriculum-"+kind));
    const stream=await download.createReadStream();
    const chunks=[];
    for await(const buf of stream) chunks.push(buf);
    const csv=Buffer.concat(chunks).toString("utf8").trim();
    if (kind==="all"){
      const json=JSON.parse(csv);
      assert.equal(json.main.methods.length,10);
      assert.equal(json.alternate.config.seeds.length,16);
    } else if (kind==="replay") {
      assert.ok(csv.includes("flight_step"));
      assert.ok(csv.includes("rolling,503,checkpoint,20000"));
    } else {
      const file=fs.readFileSync(path.join(root,"report",kind+".csv"),"utf8").trim();
      const parse=raw=>{
        const [header,...rows]=raw.split(/\r?\n/);
        const normalized=rows.map(row=>JSON.stringify(row.split(",").map((cell,i)=>
          i===0||cell===""||!Number.isFinite(Number(cell))?cell:Number(cell))));
        return [header,...normalized.sort()];
      };
      assert.deepEqual(parse(csv),parse(file),kind+" values differ from the published CSV");
    }
    await download.delete();
  }
  console.log("Nine offline downloads checked, all seven table exports match published cells");
}

async function captureGuide(page){
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.setViewportSize({width:1280,height:800});
  for(const lang of ["zh-CN","en"]){
    await page.goto(url+"?lang="+lang,{waitUntil:"networkidle"});
    await page.locator('[data-frame="5"]').click();
    await page.mouse.move(0,0);
    const bottom=await page.locator(".flight-foot").evaluate(e=>Math.ceil(e.getBoundingClientRect().bottom+18));
    await page.screenshot({path:path.join(root,"docs","flight-"+lang+".png"),
      clip:{x:0,y:0,width:1280,height:bottom},animations:"disabled"});
    if(lang==="zh-CN"){
      await page.locator("#stress").screenshot({path:path.join(dir,"stress.png"),animations:"disabled"});
    }
  }
  console.log("Bilingual guide photographs of the live offline page saved.");
}

async function layouts(page){
  await page.emulateMedia({reducedMotion:"reduce"});
  for(const section of ["learning","review","failure"]){
    await page.goto(url+"#"+section,{waitUntil:"networkidle"});
    await page.waitForFunction(id=>{
      const box=document.getElementById(id).querySelector("h2").getBoundingClientRect();
      const top=document.querySelector(".mast").getBoundingClientRect().bottom;
      return box.top>=top-1&&box.bottom<=innerHeight;
    },section);
    assert.equal(await page.locator("#flightStatus").getAttribute("data-state"),"ready");
  }
  await page.goto(url+"?teacher=progress&task=low&step=6000&seed=503&lang=en",{waitUntil:"networkidle"});
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  assert.equal(await page.locator("#case").inputValue(),"2");
  assert.equal(await page.locator("#checkpoint").inputValue(),"3");
  assert.equal(await page.locator("#flightStatus").getAttribute("data-state"),"ready");
  await page.goto(url,{waitUntil:"networkidle"});
  await page.locator("#breakdown>summary").click();
  await page.locator('[data-effect-seed="503"]').click();
  await page.evaluate(()=>window.scrollTo({top:0,behavior:"instant"}));
  for (const lang of ["zh-CN","en"]){
    if(lang==="en") await page.locator("#language").click();
    for (const [width,height] of [[320,680],[360,800],[390,844],[540,720],[600,860],[721,900],[768,1024],[920,740],[921,750],[1024,768],[1140,740],[1366,768],[1440,900]]){
      await page.setViewportSize({width,height});
      const errors=await page.evaluate(async()=>{
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
        const rect=sel=>document.querySelector(sel).getBoundingClientRect();
        const issues=[];
        if (document.body.scrollWidth>window.innerWidth+1) issues.push("body overflow");
        if(rect("#ship").top<rect("#scene").top-1) issues.push("cropped antenna");
        if(rect("#scene").bottom>rect(".transport").top+1) issues.push("transport overlap");
        if(rect("#heat button").height<20||rect("#heat button").width<4) issues.push("heatmap missing");
        for (const selector of [".teacher-choices",".section-head",".panel-line",".decision-box",".scenario-options",".transport",".title-line",".nav",".mast-inner",".lesson-panel",".plot-title",".early-late",".effect-row",".effect-layout","#breakdown"]){
          for(const el of document.querySelectorAll(selector))
            if(el.scrollWidth>el.clientWidth+2) issues.push(selector+" clipped");
        }
        return issues;
      });
      assert.deepEqual(errors,[],lang+" "+width+" "+errors.join(","));
      if(snapshots && [390,1366].includes(width))
        await page.screenshot({path:path.join(dir,`${lang}-${width}.png`),animations:"disabled"});
      if(width===390){
        if(snapshots) await page.locator("#breakdown").screenshot({
          path:path.join(dir,`buckets-${lang}-390.png`), animations:"disabled"});
        await page.locator("#columns").selectOption("retention");
        assert.equal(await page.locator("#resultsTable tbody tr:first-child td:visible").count(),3);
        assert.ok(await page.locator('#resultsTable th[data-col="forget"]').isVisible());
        await page.locator("#columns").selectOption("full");
        assert.equal(await page.locator("#resultsTable tbody tr:first-child td:visible").count(),11);
        await page.locator("#columns").selectOption("primary");
      }
    }
  }
  console.log("26 localized layouts from 320 to 1440 px, section links, checkpoint link and reduced motion OK");
}

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath,args});
  const problems=[];
  try{
    console.log(edge?"Edge":"Chromium",browser.version());
    const context=await browser.newContext({offline:true,viewport:{width:1366,height:768},acceptDownloads:true,
      deviceScaleFactor:1,locale:"zh-CN",reducedMotion:"no-preference",serviceWorkers:"block"});
    const page=await context.newPage();
    page.setDefaultTimeout(10000);
    page.on("pageerror",e=>problems.push(e.message));
    page.on("console",m=>{if(m.type()==="error") problems.push(m.text());});
    page.on("request",r=>{if(r.url().startsWith("http")) problems.push("external request");});
    await primary(page);
    await charts(page);
    await downloads(page);
    await layouts(page);
    if(guideImages) await captureGuide(page);
    assert.deepEqual(problems,[]);
    await context.close();
    console.log("Offline acceptance passed with zero external requests and no page errors.");
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});

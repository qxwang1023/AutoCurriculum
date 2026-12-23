"use strict";
/* Optional UI checks in an already installed browser. All test files stay here. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
if(process.argv.includes("--help")){
  console.log("node tools/check_precision.js [--edge] [--screenshots] [--guide-images] [--fixture | --links-only]");
  process.exit(0);
}
const {root,report,dir,flag,check,browserTest,settle}=require("./study_browser");
const url=pathToFileURL(path.join(report,"precision.html")).href;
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
      "#disagreements",".incident",".plot","#bars",".reading",".bulk",".files","footer"];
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
  await click("#support summary");
  assert.equal(await page.locator("#omissions tbody tr").count(),4);
  assert.equal(await page.locator("#directions tbody tr").count(),3);
  assert.equal(await page.evaluate(()=>get("omissions").textContent.includes(
    format(D.support.contrasts["live-yoked"].end.equal,"end"))),true);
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
  const [bulk]=await Promise.all([page.waitForEvent("download"),page.click("#allFiles")]);
  assert.equal(bulk.suggestedFilename(),"precision_tables.zip");
  assert.ok(fs.readFileSync(await bulk.path()).equals(Buffer.from(await page.locator("#bundle").textContent(),"base64")));
  await bulk.delete();
  for(const el of files){
    check();
    const file=await el.getAttribute("data-file");
    let download;
    try{
      // Distinct press/release actions keep repeated clicks at a human cadence.
      [download]=await Promise.all([page.waitForEvent("download"),el.click({delay:160})]);
    }catch(e){
      const observed=await page.evaluate(()=>({notice:get("notice").textContent,
        active:document.activeElement?.dataset.file,visibility:document.visibilityState}));
      throw new Error("Download failed for "+file+" "+JSON.stringify(observed),{cause:e});
    }
    const name=download.suggestedFilename();
    assert.equal(name,file);
    const bytes=fs.readFileSync(await download.path());
    const expected=fs.readFileSync(path.join(report,name));
    assert.ok(bytes.equals(expected),"different bytes "+name);
    await download.delete();
  }
  await open(page,"?split=wrong&cp=-5&seed=wrong&task=355&metric=bad");
  assert.deepEqual(await state(),original);
  console.log("Matrix, arrows, subsets, launches, omissions, timeline, gates, URLs, ZIP and all 14 byte-identical downloads passed");
}
async function linkedExamples(page,english){
  const file=english?"README.md":"README.zh-CN.md";
  const doc=fs.readFileSync(path.join(root,file),"utf8");
  const table=doc.split("<!-- precision-examples-begin -->")[1].split("<!-- precision-examples-end -->")[0];
  const [header,,...rows]=table.trim().split(/\r?\n/).map(line=>line.slice(1,-1).split("|"));
  assert.equal(rows.length,2);
  for(const [position,...cells] of rows){
    const xyz=position.split("/").map(Number);
    let fixed=0;
    assert.equal(cells.length,3);
    for(let i=0;i<2;i++){
      const [,label,query]=cells[i].match(/^\[(.+?)\]\(report\/precision\.html(\?.+?#starts)\)$/);
      await open(page,query);
      const selected=await page.evaluate(()=>({
        split:get("split").value,seed:seed(),en:S.en,step:get("step").textContent,
        launch:scene.starts[+get("task").value].slice(1),base:S.base,
        outcomes:all("#instant b").map(node=>node.textContent)
      }));
      assert.equal(selected.seed,Number(header[i+1]));
      assert.equal(selected.en,english);
      assert.equal(selected.split,"Z01");
      assert.equal(selected.step,"40,000");
      assert.equal(selected.base,"yoked");
      assert.deepEqual(selected.launch,xyz);
      const yes=english?"Landed":"软着陆",no=english?"Missed":"失败";
      assert.equal(selected.outcomes.length,3);
      const [live,peer,clock]=selected.outcomes;
      assert.deepEqual([live,peer].sort(),[yes,no].sort());
      assert.equal(label,english?(live===yes?"Live wins":"Peer wins"):(live===yes?"实时胜出":"同伴胜出"));
      assert.ok([yes,no].includes(clock));
      fixed+=Number(clock===yes);
    }
    assert.equal(cells[2],fixed+"/2");
  }
  console.log(file,"four published links opened with the expected seed, coordinates and visible outcomes");
}

(async()=>{
  assert.ok(!(flag("links-only")&&flag("fixture")),"Published examples require the archived Z report");
  if(!flag("links-only"))await browserTest(async page=>{
    await layouts(page);
    await interact(page);
  });
  if(!flag("fixture"))for(const english of [false,true]){
    check();
    await browserTest(page=>linkedExamples(page,english));
  }
})().catch(err=>{console.error(err);process.exitCode=1;});

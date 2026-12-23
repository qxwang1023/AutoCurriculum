"use strict";
/* Optional local browser tests. No server or network is required. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const root=path.resolve(__dirname,"..");
const folder=path.join(root,"report");
const url=pathToFileURL(path.join(folder,"multisplit.html")).href;
const dir=path.join(root,".work","browser");
const snap=process.argv.includes("--screenshots");
const guide=process.argv.includes("--guide-images");
const edge=process.argv.includes("--edge");
if(process.argv.includes("--help")){
  console.log("node tools/check_multisplit.js [--screenshots] [--edge] [--guide-images] [--layout-only]");
  process.exit(0);
}
fs.mkdirSync(dir,{recursive:true});
for(const name of ["TEMP","TMP","TMPDIR"])process.env[name]=dir;
for(const k of ["OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","UV_THREADPOOL_SIZE"])
  process.env[k]="1";
const {chromium}=require("playwright");
const exe=process.env.AC_BROWSER || (process.platform==="win32" ?
  (edge ? path.join(process.env["ProgramFiles(x86)"],"Microsoft","Edge","Application","msedge.exe") :
    path.join(process.env.ProgramFiles,"Google","Chrome","Application","chrome.exe")) : undefined);
const flags=["--disable-gpu","--disable-background-networking","--disable-extensions","--no-first-run",
  "--no-default-browser-check","--disable-logging","--no-pings","--disable-breakpad","--num-raster-threads=1",
  "--renderer-process-limit=1","--js-flags=--single-threaded --max-old-space-size=192","--disk-cache-size=1048576",
  "--disable-features=OptimizationHints,MediaRouter,Translate"];
const frames=async page=>page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true)))));
const click=(page,selector)=>page.locator(selector).first().click();
const setRange=async(page,id,n)=>page.locator(id).evaluate((e,n)=>{
  e.value=n;e.dispatchEvent(new Event("input",{bubbles:true}));
},n);
const select=(page,id,z)=>page.locator(id).selectOption(String(z));
const value=(page,id)=>page.locator(id).first().inputValue();
async function validNumbers(page){
  const body=await page.locator("body").innerText();
  assert.doesNotMatch(body,/NaN|undefined|Infinity/);
  for(const rate of body.matchAll(/(\d+(?:\.\d+)?)%/g)){
    assert.ok(Number(rate[1])<=100,"displayed percentage out of range "+rate[0]);
  }
  const probabilities=await page.evaluate(()=>[ui.left,ui.right].map(m=>{
    const rec=D.replay[ui.split].seeds[ui.seed][m].lessons[ui.cp];
    return rec ? (rec[5]*100).toFixed(1)+"%" : null;
  }));
  for(const [i,p] of probabilities.entries()){
    const text=await page.locator("#reason"+i+" small").textContent();
    if(p)assert.ok(text.endsWith(p),text+" expected "+p);
    else assert.doesNotMatch(text,/%/);
  }
}
const capture=(page,file)=>page.screenshot({path:path.join(dir,"split-"+file+".png"),animations:"disabled"});
const move=async(page,id)=>{await page.locator("#"+id).evaluate(e=>e.scrollIntoView({block:"start",behavior:"instant"}));await frames(page);};

async function flight(page){
  await page.goto(url,{waitUntil:"load"});
  assert.equal(await page.evaluate(()=>typeof DecompressionStream),"function");
  await page.waitForFunction(()=>ui.playing&&ui.frame>=1);
  await click(page,"#play");
  await validNumbers(page);
  const step=await page.evaluate(()=>ui.frame);
  await page.waitForTimeout(870);
  assert.equal(await page.evaluate(()=>ui.frame),step);
  await click(page,"#prev");
  assert.equal(await page.evaluate(()=>ui.frame),step-1);
  await click(page,"#next");
  assert.equal(await page.evaluate(()=>ui.frame),step);
  assert.equal(await value(page,"#lane0 .method"),"uniform");
  assert.equal(await value(page,"#lane1 .method"),"adaptive");
  await select(page,"#rate","2");
  await click(page,"#repeat");
  await page.waitForFunction(()=>!ui.playing && ui.frame===track.end);
  assert.notEqual(await page.locator("#lane0 .result").textContent(),"软着陆");
  assert.equal(await page.locator("#lane1 .result").textContent(),"软着陆");
  await page.locator("#viewport").press("Home");
  assert.equal(await page.evaluate(()=>ui.frame),0);
  await page.locator("#viewport").press("ArrowRight");
  assert.equal(await page.evaluate(()=>ui.frame),1);
  await page.locator("#viewport").press("End");
  assert.equal(await page.evaluate(()=>ui.frame===track.end),true);
  await page.emulateMedia({reducedMotion:"reduce"});
  await click(page,'[data-case="miss"]');
  await page.locator("#viewport").press("End");
  const [a,b]=await page.locator(".result").allTextContents();
  assert.equal(a,"软着陆");assert.notEqual(b,"软着陆");
  for(const name of ["fuel","signal","gain"]){
    await click(page,'[data-case="'+name+'"]');
    assert.equal(await page.evaluate(()=>ui.playing),false);
    await page.locator("#viewport").press("End");
    assert.equal(await page.locator("#lane1 .result").textContent(),"软着陆");
    assert.notEqual(await page.locator("#lane0 .result").textContent(),"软着陆");
  }
  const getBurn=()=>page.locator("#burns [data-lane='1']").allTextContents().then(v=>v.join(""));
  const late=await getBurn();
  await setRange(page,"#checkpoint",0);
  assert.notEqual(await getBurn(),late);
  assert.match(await page.locator("#reason1").innerText(),/尚未训练/);
  await validNumbers(page);
  for(const name of ["fixed","rolling","progress","static","original","adaptive"]){
    await select(page,"#lane1 .method",name);
    assert.equal(await value(page,"#lane1 .method"),name);
    await setRange(page,"#checkpoint",7);
    assert.match(await page.locator("#reason1").innerText(),/训练起点/);
    await validNumbers(page);
    assert.equal(await getBurn(),await page.evaluate(()=>D.replay[ui.split].seeds[ui.seed][ui.right].actions[7][ui.task]));
  }
  await click(page,"#lane1 .method");
  await page.keyboard.press("Escape");
  await select(page,"#splitID","S16");
  await select(page,"#launch","4");
  const chosen=await page.evaluate(()=>cfg.splits.S16[7]);
  await select(page,"#seedID",chosen);
  await click(page,'[data-at="10"]');
  await click(page,'[data-lane="0"][data-frame="1"]');
  assert.equal(await page.evaluate(()=>ui.frame),1);
  assert.deepEqual(await page.evaluate(()=>[ui.split,ui.seed,ui.cp,ui.task]),["S16",String(chosen),10,4]);
  const matches=await page.evaluate(()=>{
    const txt=s=>document.querySelector(s).textContent;
    for(let i=0;i<2;i++){
      const f=track.paths[i][1];
      for(const [selector,expected] of [[".altitude",f.h],[".v",sign(f.v,0)],[".fuel",f.f],[".cmd",f.a]]){
        if(txt("#lane"+i+" "+selector)!==String(expected))return false;
      }
    }
    return true;
  });
  assert.ok(matches);
  console.log("Synchronized replay, all seven teachers, timing, keyboard, fuel, speed and frame controls passed.");
}

async function plots(page){
  for(const name of ["uniform-original","adaptive-static","adaptive-uniform"]){
    await click(page,`[data-compare="${name}"]`);
    assert.equal(await value(page,"#contrast"),name);
    assert.equal(await page.locator(".bar-btn").count(),32);
    assert.equal(await page.locator('[data-split="S16"]').count(),2);
    assert.equal(await page.locator("#primaryCharts .verdict").count(),2);
    const interval=(await page.locator(".interval").first().textContent());
    assert.ok(interval.includes(name.endsWith("static")?"95%":"98.75%"));
  }
  await select(page,"#contrast","adaptive-fixed");
  await click(page,'[data-split="S06"][data-metric="end"]');
  assert.equal(await value(page,"#splitID"),"S06");
  assert.equal(await page.locator("#pairs button").count(),8);
  await click(page,"#worst");
  assert.equal(await value(page,"#splitID"),await page.evaluate(()=>D.comparisons[ui.comparison].end.worst));
  await click(page,'[data-compare="uniform-original"]');
  await click(page,"#supplement summary");
  assert.match(await page.locator("#priorCase").innerText(),/007/);
  assert.equal(await page.locator("#changes tbody tr").count(),5);
  await select(page,"#contrast","adaptive-fixed");
  await click(page,"#pairs button:nth-child(2)");
  assert.equal(await value(page,"#lane0 .method"),"fixed");
  assert.equal(await value(page,"#lane1 .method"),"adaptive");
  await select(page,"#scope","S03");
  assert.equal(await page.locator("#methods tbody tr").count(),7);
  assert.ok(!(await page.locator("#methods").innerText()).includes("±"));
  await select(page,"#scope","all");
  assert.ok((await page.locator("#methods").innerText()).includes("±"));
  await click(page,".totals summary");
  assert.equal(await page.locator("#resources tbody tr").count(),7);
  const paths=await page.locator("#curve path[fill=none]").count();
  await click(page,'[data-series="progress"]');
  assert.equal(await page.locator("#curve path[fill=none]").count(),paths+1);
  await setRange(page,"#probe",12);
  assert.match(await page.locator("#probeAt").textContent(),/24,000/);
  await select(page,"#heatMethod","fixed");
  await validNumbers(page);
  assert.equal(await page.locator("#heatmap button").count(),100);
  await click(page,'[data-col="5"][data-row="1"]');
  assert.equal(await value(page,"#bucket"),"1");
  assert.equal(await value(page,"#probe"),"6");
  await click(page,'[data-bucket="4"]');
  assert.equal(await value(page,"#bucket"),"4");
  await click(page,"#allDesign summary");
  assert.equal(await page.locator("#designTable tbody tr").count(),18);
  assert.equal(await page.locator(".chosen").count(),1);
  await click(page,"#language");
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  assert.equal(await value(page,"#scope"),"all");
  assert.equal(await value(page,"#probe"),"6");
  assert.match(await page.locator("#policyHeading").innerText(),/031/);
  console.log("Paired charts, seed links, method scope, heatmap, legends, all designs and language switch passed.");
}

async function inspectionChecks(page){
  await page.goto(url+"?example=gain#allocation",{waitUntil:"load"});
  await page.waitForFunction(()=>document.querySelector("#allocation").open);
  assert.equal(await page.locator(".alloc-cell").count(),5);
  assert.match(await page.locator(".drawn strong").innerText(),/B3/);
  assert.match(await page.locator(".drawn .active-rate b").innerText(),/19\.2%/);
  const checks=await page.evaluate(()=>{
    let checked=0;
    for(const replay of Object.values(D.replay)){
      for(const pair of Object.values(replay.seeds)){
        for(const r of pair.adaptive.lessons.slice(1)){
          const {on,off}=lessonRates(r);
          if(Math.min(...on)<.02||Math.abs(on.reduce((a,b)=>a+b,0)-1)>1e-12)throw Error("mix floor");
          const cap=r[0]<8000?.2:.02+.9*1.5/5.5;
          if(Math.abs(off[4]-cap)>1e-12)throw Error("clock shift");
          checked++;
        }
      }
    }
    for(const r of D.misses){
      const track=trajectory(r.start,r.actions);
      const other=trajectory(r.start,r.peer_actions);
      const previous=track[r.step-1];
      if(track.at(-1).status!==r.outcome||(other.at(-1).status==="soft")!==r.peer_soft||
        [previous.h,previous.v,previous.f].join()!==r.state.join()||track[r.step].a!==r.action)throw Error("first error mismatch");
    }
    return [checked,D.misses.length];
  });
  assert.deepEqual(checks,[2560,2464]);
  await setRange(page,"#checkpoint",0);
  assert.equal(await page.locator(".alloc-cell").count(),0);
  await setRange(page,"#checkpoint",3);
  assert.equal(await page.locator(".alloc-cell").count(),5);
  await select(page,"#lane1 .method","rolling");
  assert.ok(await page.locator("#allocation").isHidden());
  await select(page,"#lane1 .method","adaptive");
  assert.equal(await page.locator(".alloc-cell").count(),5);
  await click(page,'[data-exposure="steps"]');
  assert.match(await page.locator(".matrix strong").last().innerText(),/38\.5%/);
  const window=await page.locator('[data-col="9"][data-row="4"]').getAttribute("title");
  await click(page,'[data-exposure="draws"]');
  assert.match(await page.locator(".matrix strong").last().innerText(),/41\.3%/);
  assert.notEqual(await page.locator('[data-col="9"][data-row="4"]').getAttribute("title"),window);
  await click(page,'[data-loss-example="common"]');
  assert.match(await page.locator("#lossStart").innerText(),/14 · −4 · 8/);
  assert.equal(await page.locator(".safe-thrust").count(),1);
  assert.equal(await page.locator(".chosen-thrust small").innerText(),"推力 0");
  assert.match(await page.locator("#lossCounts").innerText(),/386/);
  await click(page,'[data-path="1"][data-tick="2"]');
  assert.match(await page.locator("#lossReading").innerText(),/第 2 步/);
  await click(page,'[data-kind="strict"]');
  assert.equal(await page.locator("#lossPick option").count(),246);
  await click(page,"#lossNext");
  assert.equal(await value(page,"#lossPick"),"1");
  await click(page,"#lossPrev");
  assert.equal(await value(page,"#lossPick"),"0");
  await select(page,"#lossPick",8);
  await click(page,'[data-loss-example="s08"]');
  assert.equal(await value(page,"#lossSplit"),"S08");
  assert.match(await page.locator("#lossCounts").innerText(),/50/);
  assert.match(await page.locator("#lossCounts").innerText(),/19/);
  assert.equal(await page.locator("#lossFlights .soft").count(),1);
  await click(page,'[data-loss-example="fuel"]');
  assert.match(await page.locator("#qReading").innerText(),/同箱/);
  for(const m of ["static","uniform","adaptive","original"]){
    await select(page,"#lossMethod",m);
    assert.equal(await page.locator("#lossPick option").count(),await page.evaluate(m=>D.failures[m].count,m));
    await validNumbers(page);
  }
  await select(page,"#lossSplit","S16");
  await click(page,"#lossDefinition summary");
  const total=await value(page,"#lossPick");
  await click(page,"#language");
  assert.equal(await value(page,"#lossPick"),total);
  assert.equal(await value(page,"#lossMethod"),"original");
  assert.match(await page.locator("#frequentCase").innerText(),/11222|1 1 2 2 2/);
  await validNumbers(page);
  console.log("2,560 probability vectors, both budget views and 2,464 saved decision pairs passed.");
}

async function downloads(page){
  const links=await page.locator("#downloads a").evaluateAll(els=>els.map(el=>el.getAttribute("href")));
  assert.equal(links.length,8);
  for(const key of ["#exportFlight",...links,"#exportAll"]){
    await click(page,"#downloads summary");
    const event=page.waitForEvent("download");
    await click(page,key.startsWith("#")?key:`#downloads a[href="${key}"]`);
    const dl=await event;
    const chunks=[];
    for await (const block of await dl.createReadStream())chunks.push(block);
    const buf=Buffer.concat(chunks);
    if(key==="#exportAll"){
      const doc=JSON.parse(buf.toString());
      assert.equal(Object.keys(doc.replay).length,16);
      assert.equal(doc.table.adaptive.n,128);
      if(fs.existsSync(path.join(folder,"matched.json")))assert.equal(doc.matched.table.adaptive.n,80);
    }else if(key==="#exportFlight"){
      const lines=buf.toString().trim().split(/\r?\n/);
      assert.ok(lines[0].includes("flight_step"));
      assert.equal(lines.length,await page.evaluate(()=>1+track.paths[0].length+track.paths[1].length));
    }else{
      assert.equal(dl.suggestedFilename(),key);
      assert.ok(fs.readFileSync(path.join(folder,key)).equals(buf),"download differs "+key);
    }
    await dl.delete();
  }
  console.log("Ten downloads verified, including exact copies of all eight main CSV tables.");
}

async function profileChecks(page){
  if(!fs.existsSync(path.join(folder,"matched.json")))return;
  await page.goto(url+"?lang=en#profile",{waitUntil:"load"});
  await page.waitForFunction(()=>document.querySelector("#profile h3").getBoundingClientRect().bottom<innerHeight);
  assert.equal(await page.locator("#mMatch").textContent(),"Within limits");
  assert.equal(await page.locator("#mTable tbody tr").count(),3);
  assert.match(await page.locator("#mGaps").innerText(),/0\.0208/);
  assert.match(await page.locator("#mEffects").innerText(),/97\.5%/);
  assert.match(await page.locator("#mConclusion").innerText(),/not established/);
  assert.equal(await page.locator("#mCurve path[fill=none]").count(),4);
  await select(page,"#mContrast","matched-uniform");
  assert.doesNotMatch(await page.locator("#mEffects").innerText(),/97\.5%/);
  assert.match(await page.locator("#mEffects").innerText(),/95%/);
  await select(page,"#mContrast","adaptive-uniform");
  assert.ok((await page.locator("#mEffects").innerText()).includes("16 / 16"));
  for(const bucket of [0,1,2,3,4]){
    await select(page,"#mBucket",bucket);
    await setRange(page,"#mWindow",bucket*4+1);
    const data=await page.evaluate(()=>M.table.adaptive.heat[profileView.window][profileView.bucket]);
    assert.equal(await page.locator("#mRead b").first().textContent(),(100*data).toFixed(2)+"%");
  }
  await click(page,"#profileDownloads summary");
  const files=await page.locator("#profileDownloads a[download]").evaluateAll(ls=>ls.map(a=>a.getAttribute("href")));
  assert.equal(files.length,6);
  for(const name of files){
    const event=page.waitForEvent("download");
    await click(page,`#profileDownloads a[href="${name}"]`);
    const dl=await event,parts=[];
    for await(const block of await dl.createReadStream())parts.push(block);
    assert.ok(Buffer.concat(parts).equals(fs.readFileSync(path.join(folder,name))),name);
    await dl.delete();
  }
  await click(page,"#language");
  assert.equal(await value(page,"#mContrast"),"adaptive-uniform");
  await validNumbers(page);
  console.log("Independent cohort, interval controls, five bucket views and six more file downloads passed.");
}

async function originsChecks(page){
  await page.setViewportSize({width:1366,height:850});
  await page.goto(url+"?lang=en&origin=15,0,6#origins",{waitUntil:"load"});
  const text=id=>page.locator(id).innerText();
  assert.equal(await page.locator("#oGrid button").count(),96);
  assert.match(await text("#oIntro"),/1,741 of 1,782/);
  assert.match(await text("#oWeights"),/\+0\.00569/);
  assert.match(await text("#oWeights"),/\+0\.00181/);
  assert.match(await text("#oLegend"),/709/);
  assert.match(await text("#oReadout"),/32 students per method/);
  assert.match(await text("#oPair"),/26 \/ 32/);
  assert.match(await text("#oPair"),/81\.25%/);
  assert.match(await text("#oPair"),/37\.50%/);
  assert.match(await text("#oPair"),/\+43\.75 pp/);
  const cursor="#oGrid [tabindex='0']";
  await page.locator(cursor).press("ArrowUp");
  assert.match(await text("#oReadout"),/S08/);
  assert.match(await text("#oPair"),/−37\.50 pp/);
  assert.match(await text("#oPair"),/75\.00%/);
  assert.match(await text("#oPair"),/37\.50%/);
  await select(page,"#oMetric","end");
  assert.match(await text("#oLegend"),/1,652/);
  await setRange(page,"#oWeight",0);
  assert.match(await text("#oWeighted"),/−0\.00178/);
  await setRange(page,"#oWeight",100);
  assert.match(await text("#oWeighted"),/\+3\.713 pp/);
  await click(page,"#oReset");
  assert.equal(await value(page,"#oWeight"),"20");
  await click(page,"#oPicks button:last-child");
  assert.match(await text("#oReadout"),/score is missing/);
  await setRange(page,"#oFuel",0);
  await click(page,"#oGrid [data-height='16'][data-speed='-4']");
  assert.match(await text("#oReadout"),/outside the feasible/);
  await select(page,"#oContrast","uniform-original");
  assert.equal(await value(page,"#contrast"),"uniform-original");
  await click(page,"[data-start-pick='4,1,2']");
  assert.match(await text("#oPair"),/\+100\.00 pp/);
  assert.match(await text("#oPair"),/100\.00%/);
  assert.match(await text("#oPair"),/\s0\.00%/);
  assert.equal(await value(page,"#oFuel"),"2");
  const states=await page.evaluate(()=>{
    let n=0,seen=0,wrong=0;
    for(let fuel=0;fuel<=24;fuel++){
      startView.state[2]=fuel;drawOriginGrid();
      for(const el of all("#oGrid [data-height]")){
        const cell=originMap.get([el.dataset.height,el.dataset.speed,fuel].join(","));
        if(cell)n++;
        if(cell?.n)seen++;
        const symbol=!cell?"":!cell.n?"?":
          ["−","=","+"][1+Math.sign(cell.totals.uniform[1]-cell.totals.original[1])];
        if(el.innerText!==symbol)wrong++;
      }
    }
    return {n,seen,wrong};
  });
  assert.deepEqual(states,{n:1782,seen:1741,wrong:0});
  await page.setViewportSize({width:360,height:800});
  await click(page,"[data-start-pick='15,0,6']");
  await page.locator(cursor).press("ArrowLeft");
  assert.match(await text("#oReadout"),/Speed \+1/);
  await page.locator(cursor).press("ArrowDown");
  assert.match(await text("#oReadout"),/Height 16/);
  const previous=await page.locator("#oReadout").innerText();
  await page.goto(url+"?lang=en&origin=15,0,6#atlas",{waitUntil:"load"});
  assert.equal(await page.locator("#oReadout").innerText(),previous,"fragment navigation should retain the selected cell");
  await validNumbers(page);
  console.log("Origin weights, missingness, 2,400 map positions and both keyboard layouts passed.");
}

async function endpointChecks(page){
  await page.setViewportSize({width:1366,height:860});
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.goto(url+"?lang=en&origin=15,0,6&originMetric=auc#atlas",{waitUntil:"load"});
  const census=await page.evaluate(()=>{
    let paths=0,rows=0;
    for(const cell of origins.cells){
      if(!cell.n)continue;
      for(const m of cfg.order){
        let count=0,success=0;
        for(const s of cell.splits){
          const group=D.replay[s],i=startIndex(cell,s);
          for(const key of cfg.splits[s]){
            const commands=group.seeds[key][m].endpoints[cell.b][i];
            const end=trajectory(cell.state,commands).at(-1);
            success+=Number(end.status==="soft");count++;
          }
        }
        const [,area,percent,ratio]=originMethodRow(cell,m);
        if(count!==cell.n || ratio!==success+" / "+count || !(Number(area)>=0&&Number(area)<=1)
          || percent!==(success/count*100).toFixed(2)+"%")throw Error("wrong rate "+[cell.state,m,percent,ratio].join(" "));
        rows++;paths+=count;
      }
    }
    return {rows,paths};
  });
  assert.deepEqual(census,{rows:1741*7,paths:318080});
  console.log("Recounted every visible end rate from 318,080 archived flight paths.");
  assert.equal(await page.locator("#oStudent option").count(),32);
  const key=await page.evaluate(()=>{
    const cell=originMap.get("15,0,6");
    for(const s of cell.splits){
      if(!D.replay[s].starts.some(([,,x])=>x.join(",")==="15,0,6")){
        return s+"-"+cfg.splits[s][0];
      }
    }
  });
  assert.ok(key);
  await select(page,"#oStudent",key);
  await click(page,"#oPlay");
  const [s,seed]=key.split("-");
  assert.equal(await value(page,"#splitID"),s);
  assert.equal(await value(page,"#seedID"),seed);
  assert.equal(await page.locator("#endpointNote").isVisible(),true);
  assert.equal(await page.locator("#checkpoint").isDisabled(),true);
  assert.equal(await page.locator("#launch option").count(),9);
  const check=async()=>{
    const good=await page.evaluate(()=>{
      const [b,i,state]=flightStart();
      const data=D.replay[ui.split].seeds[ui.seed];
      return ui.cp===20&&state.join(",")==="15,0,6"&&[ui.left,ui.right].every((m,j)=>
        data[m].endpoints[b][i]===track.paths[j].slice(1).map(f=>f.a).join(""));
    });
    assert.equal(good,true);
  };
  await check();
  if(snap){await frames(page);await capture(page,"en-endpoint");}
  await select(page,"#lane1 .method","fixed");
  const next=await page.locator("#seedID option").nth(1).getAttribute("value");
  await select(page,"#seedID",next);
  await click(page,"#language");
  await check();
  await click(page,"#downloads summary");
  const saving=page.waitForEvent("download");
  await click(page,"#exportFlight");
  const dl=await saving,chunks=[];
  for await(const block of await dl.createReadStream())chunks.push(block);
  const content=Buffer.concat(chunks).toString().trim().split(/\r?\n/).slice(1).map(row=>row.split(","));
  const [b,i]=await page.evaluate(()=>flightStart().slice(0,2));
  assert.ok(content.every(r=>r[2]===s&&r[3]===next&&Number(r[4])===b+1&&Number(r[5])===i&&r[6]==="40000"));
  assert.deepEqual(content[0].slice(8,11),["15","0","6"]);
  await dl.delete();
  await page.setViewportSize({width:360,height:800});
  await frames(page);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=360));
  if(snap)await capture(page,"zh-CN-small-endpoint");
  await click(page,"#returnTimeline");
  assert.equal(await page.locator("#launch option").count(),8);
  assert.equal(await page.locator("#checkpoint").isEnabled(),true);
  await setRange(page,"#checkpoint",2);
  assert.equal(await page.evaluate(()=>ui.cp),2);
  await page.goto(url+"?lang=en&flight=15,0,6&split="+s+"&seed="+seed+"&step=0#flight",{waitUntil:"load"});
  await check();
  await click(page,".back-grid");
  await click(page,"#oPicks button:last-child");
  assert.equal(await page.locator("#oReplay").isVisible(),false);
  const reserved=await page.evaluate(()=>D.replay.S01.starts[0][2].join(","));
  await page.goto(url+"?flight="+reserved+"&split=S01#flight",{waitUntil:"load"});
  assert.equal(await page.locator("#checkpoint").isEnabled(),true);
  assert.equal(await page.evaluate(()=>ui.task),0);
  await page.locator("#oContrast").selectOption("uniform-original");
  await click(page,"[data-start-pick='4,1,2']");
  await click(page,"#oPlay");
  assert.deepEqual(await page.evaluate(()=>[ui.left,ui.right,...track.paths.map(p=>p.at(-1).status==="soft")]),
    ["original","uniform",false,true]);
  await click(page,"[data-case='gain']");
  assert.equal(await page.locator("#checkpoint").isEnabled(),true);
  await click(page,"[data-loss-example='s08']");
  await click(page,"#replayIssue");
  assert.equal(await page.evaluate(()=>{
    const issue=inspection.rows[inspection.at];
    return ui.split===issue.split&&String(ui.seed)===String(issue.seed)&&!ui.playing&&
      ui.frame===issue.step&&flightStart()[2].join(",")===issue.start.join(",")&&
      [ui.left,ui.right].every((m,n)=>track.paths[n].slice(1).map(f=>f.a).join("")===
        (m===issue.method?issue.actions:issue.peer_actions));
  }),true);
  assert.equal(await page.locator("#presets .back-grid").getAttribute("href"),"#failures");
  await click(page,"#presets .back-grid");
  await select(page,"#contrast","uniform-original");
  if(!(await page.locator("#supplement").evaluate(e=>e.open)))await click(page,"#supplement summary");
  await click(page,"#priorCase a");
  await page.waitForURL(u=>u.searchParams.get("flight")==="4,1,2"&&u.searchParams.get("split")==="S07",{waitUntil:"load"});
  await page.waitForFunction(()=>typeof ui!=="undefined"&&ui.split==="S07"&&flightStart()[2].join(",")==="4,1,2");
  assert.deepEqual(await page.evaluate(()=>track.paths.map(p=>p.at(-1).status==="soft")),[false,true]);
  await validNumbers(page);
  console.log("Arbitrary endpoint selection, CSV provenance, direct links and return to full history passed.");
}

async function layouts(page){
  await page.emulateMedia({reducedMotion:"reduce"});
  const sizes=[[320,710],[360,800],[390,844],[540,800],[610,860],[720,920],[768,1024],
               [875,795],[876,795],[960,730],[1024,768],[1190,740],[1366,768],[1440,900]];
  const problems=[];
  for(const lang of ["zh-CN","en"]){
    await page.goto(url+"?lang="+lang,{waitUntil:"load"});
    await page.waitForFunction(()=>typeof ui!=="undefined" && track.paths.length===2);
    await click(page,"#allDesign summary");
    await click(page,"#allocation summary");
    await click(page,'[data-loss-example="s08"]');
    await validNumbers(page);
    await move(page,"flight");
    for (const [width,height] of sizes){
      await page.setViewportSize({width,height});
      await frames(page);
      const issues=await page.evaluate(()=>{
        const bad=[];
        const rect=sel=>document.querySelector(sel).getBoundingClientRect();
        if(document.documentElement.scrollWidth>innerWidth+1)bad.push("page overflow");
        const planet=rect(".planet circle:nth-child(2)");
        if(planet.bottom>rect(".scale span:last-child").top || planet.top<rect("#scene").top)bad.push("planet cropped");
        for(const selector of [".mast-inner",".nav",".scenario-options",".lane-top",".dual-bar",".transport-buttons",".pair-controls",
          ".reason",".presets",".section-head",".effect-score",".split-info","#pairs",".legend",".finalist",".short-table",".compare-links",
          ".inspect-browse",".inspect-controls","#lossKinds","#actionValues>div",".alloc-cell","#allocationPlot",".heat-title",
            ".profile-head",".profile-body",".m-effect",".m-probe","#mRead","#mGaps",".m-downloads",
            ".o-atlas",".o-two",".o-map-head","#oWeighted","#oGrid","#oLegend","#oPicks",".o-what","#oReadout",
            ".o-replay-controls","#oReplay"]){
          for(const el of document.querySelectorAll(selector)){
            if(el.scrollWidth>el.clientWidth+2)bad.push(selector+" overflow");
          }
        }
        for(const i of [0,1]){
          const lane="#lane"+i;
          const ship=rect(lane+" .ship");
          if(ship.top<rect(lane+" .lane-top").bottom-2)bad.push("lander near label");
          const data=rect(lane+" .lane-data");
          if(i===0 && ship.left<data.right-1 || i===1 && ship.right>data.left+1)bad.push("instrument overlap");
          if(ship.bottom>rect(lane+" .deck").bottom)bad.push("ship below surface");
        }
        if(rect(".matrix button").width<26)bad.push("missing heatmap");
        if(rect("#curve svg").width>rect(".learning-sheet").width)bad.push("chart too wide");
        if(document.querySelector("#lane1 .result").textContent!==(ui.en?"Ready":"待起飞"))bad.push("motion preference");
        return bad;
      });
      if(issues.length)problems.push([lang,width,...issues]);
      if(snap && [360,390,876,1024,1366].includes(width))await capture(page,lang+"-"+width);
    }
    if(snap||guide){
      await click(page,"#allocation summary");
      await page.setViewportSize({width:1366,height:860});
      await frames(page);
      await page.evaluate(()=>jump(Math.min(3,track.end-1)));
      await page.mouse.move(0,0);
      await move(page,"flight");
      if(snap)await capture(page,lang+"-pair");
      if(guide){
        const bottom=await page.locator("#presets").evaluate(e=>Math.floor(e.getBoundingClientRect().bottom));
        await page.screenshot({path:path.join(root,"docs","pair-"+lang+".png"),clip:{x:0,y:0,width:1366,height:bottom},animations:"disabled"});
      }
      if(snap){
        for(const section of ["splits","learning","selection","origins"]){
          await move(page,section);await capture(page,lang+"-"+section);
        }
        await move(page,"failures");await capture(page,lang+"-loss");
        if(await page.locator("#profile").isVisible()){
          await move(page,"profile");await capture(page,lang+"-profile");
        }
        await click(page,"#allocation summary");
        await move(page,"allocation");await capture(page,lang+"-probabilities");
        await page.setViewportSize({width:390,height:844});
        await move(page,"splits");await capture(page,lang+"-small-results");
        await move(page,"atlas");await capture(page,lang+"-small-origins");
        await move(page,"failures");await capture(page,lang+"-small-loss");
        if(await page.locator("#profile").isVisible()){
          await move(page,"profile");await capture(page,lang+"-small-profile");
        }
      }
    }
  }
  assert.deepEqual(problems,[],"responsive layout errors "+JSON.stringify(problems));
  console.log("Two languages at",sizes.length,"viewport sizes and reduced motion passed.");
}

async function deepLinks(page){
  await page.setViewportSize({width:1280,height:800});
  await page.goto(url+"?lang=en&split=S08&task=7&step=8000&right=progress&left=rolling&contrast=uniform-original#splits",{waitUntil:"load"});
  await page.waitForFunction(()=>document.querySelector("#splits h2").getBoundingClientRect().bottom<innerHeight);
  assert.equal(await value(page,"#checkpoint"),"4");
  assert.equal(await value(page,"#splitID"),"S08");
  assert.equal(await value(page,"#launch"),"7");
  assert.equal(await value(page,"#contrast"),"uniform-original");
  assert.equal(await value(page,"#lane0 .method"),"rolling");
  assert.equal(await value(page,"#lane1 .method"),"progress");
  assert.equal(await page.evaluate(()=>ui.playing),false);
  await page.goto(url+"?step=-5&split=oops&seed=bad&task=99&left=missing",{waitUntil:"load"});
  assert.equal(await page.locator(".method").count(),2);
  assert.equal(await page.evaluate(()=>ui.cp>=0 && ui.cp<=20 && track.paths.length===2),true);
  console.log("Direct links and invalid parameter fallback passed.");
}

function boundary(){
  if(fs.existsSync(path.join(root,"STOP_REQUESTED")))throw Error("STOP_REQUESTED");
  const local=path.join(root,"STATE.json");
  if(fs.existsSync(local)){
    const s=JSON.parse(fs.readFileSync(local,"utf8"));
    if(["active","acceptance"].includes(s.status)&&Date.now()+5000>=Date.parse(s.deadline))
      throw Error("time limit");
  }
}

// Retire the renderer with its decoded flight archive between independent checks.
async function batch(checks,motion="reduce"){
  boundary();
  const browser=await chromium.launch({headless:true,executablePath:exe,args:flags});
  const errors=[];
  try{
    console.log(edge?"Edge":"Chrome",browser.version(),"| synthetic, file-only | CPU");
    const context=await browser.newContext({offline:true,serviceWorkers:"block",locale:"zh-CN",acceptDownloads:true,
      reducedMotion:motion,viewport:{width:1366,height:768},deviceScaleFactor:1});
    const page=await context.newPage();
    page.setDefaultTimeout(16000);
    page.on("pageerror",e=>{errors.push(e.message);console.error(e.message);});
    page.on("request",r=>{if(/^https?:/i.test(r.url()))errors.push("external request");});
    page.on("console",m=>{if(m.type()==="error")errors.push(m.text());});
    for(const check of checks){
      boundary();
      await check(page);
    }
    assert.deepEqual(errors,[]);
    await context.close();
    console.log("No network requests or page errors.");
  }finally{await browser.close();}
}

(async()=>{
  if(!process.argv.includes("--layout-only")){
    await batch([flight,plots,downloads,inspectionChecks,profileChecks],"no-preference");
    await batch([originsChecks]);
    await batch([endpointChecks]);
  }
  await batch([layouts,deepLinks]);
})().catch(e=>{console.error(e);process.exitCode=1;});

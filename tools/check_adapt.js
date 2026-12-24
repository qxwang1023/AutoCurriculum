"use strict";
/* Optional offline checks. Requires an existing browser and Playwright installation. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const crypto=require("node:crypto");
if(process.argv.includes("--help")){
  console.log("node tools/check_adapt.js [--edge] [--screens] [--fallback] [--full-sweep | --links-only | --charts-only | --replay-only | --examples-only]");
  process.exit(0);
}
const {root,report,dir,flag,check,browserTest,settle}=require("./study_browser");
const url=pathToFileURL(path.join(report,"adapt.html")).href;
const view=JSON.parse(fs.readFileSync(path.join(report,"adapt.json"),"utf8"));
const sha=data=>crypto.createHash("sha256").update(data).digest("hex");
const out=(...parts)=>path.join(dir,"adapt-"+(flag("edge")?"edge":"chrome")+"-"+parts.join("-"));
const fallback=flag("fallback");
async function ready(page) {
  check();
  await page.waitForFunction(()=>document.querySelector("#flight").getAttribute("aria-busy")==="false");
  await settle(page);
  const message=await page.locator("#notice").textContent();
  if(fallback)assert.match(message,/浏览器|decompression/);
  else assert.equal(message,"");
  assert.equal(await page.locator("#thrusts .thrust-line").count(),2);
  assert.equal(await page.locator("#allEffects tbody tr").count(),12);
  assert.equal(await page.locator("#bars button").count(),36);
  assert.equal(await page.locator("#heatmap button").count(),200);
  assert.equal(await page.locator("#mainTable tbody tr").count(),7);
  assert.equal(await page.locator("#menu tbody tr").count(),8);
  assert.equal(await page.locator("#late").isVisible(),Boolean(view.exports["adapt_window.json"]));
}
async function visit(page,query=""){
  check();
  await page.goto(url+query,{waitUntil:"load"});
  await ready(page);
}
async function shot(page,name,locator=null) {
  if(!flag("screens"))return;
  check();
  const item=locator?page.locator(locator):page;
  await item.screenshot({path:out(name+".png"),animations:"disabled"});
}
async function fit(page,width,lang){
  check();
  await page.setViewportSize({width,height:width>800?860:844});
  await settle(page);
  const problems=await page.evaluate(()=>{
    const errors=[];
    const test=(el,label)=>{
      if(el.clientWidth&&el.scrollWidth>el.clientWidth+2)errors.push([label,el.scrollWidth,el.clientWidth]);
    };
    test(document.documentElement,"viewport");
    for(const el of document.querySelectorAll(".hero,.meta,.readout,.filters,.clock,.transport,.actions,.instruments,.panel,.stage,.lead,.insight,.segment,.heatcells,.title-row,.thrust-line,.caps,.wrap,.local,.why,.inline-actions,.subhead")){
      test(el,el.id||el.className);
    }
    for(const el of document.querySelectorAll("button,select,input[type=range]")){
      if(!el.getClientRects().length)continue;
      if(!el.innerText.trim()&&!el.labels?.length&&!el.getAttribute("aria-label")&&!el.title)errors.push(["unnamed",el.id]);
    }
    const markers=[...document.querySelectorAll(".craft")].map(el=>el.getBoundingClientRect());
    if(markers[0].right>=markers[1].left)errors.push(["vehicle overlap"]);
    const sky=document.querySelector(".stage").getBoundingClientRect();
    if(markers.some(item=>item.top<sky.top-1||item.bottom>sky.bottom))errors.push(["offstage"]);
    if(document.querySelectorAll(".reads .readout").length!==2)errors.push(["missing decisions"]);
    return errors;
  });
  assert.deepEqual(problems,[],"layout "+lang+" "+width+" "+JSON.stringify(problems));
}
async function download(page,button){
  const d=page.waitForEvent("download");
  await page.click(button);
  const file=await d;
  const data=fs.readFileSync(await file.path());
  await file.delete();
  return data;
}
function verifyFlight(file) {
  assert.equal(file.scores,view.hashes.scores);
  assert.equal(file.flights.length,2);
  assert.ok(view.config.splits[file.split].includes(file.seed));
  const assignment=JSON.parse(fs.readFileSync(path.join(root,"runs/1000",file.split,"sealed.json")));
  assert.deepEqual(file.origin,assignment[4][file.index_zero_based]);
  for(const f of file.flights){
    let [h,v,fuel]=file.origin;
    assert.deepEqual(f.states[0],file.origin);
    assert.equal(f.actions.length,f.masks.length);
    assert.equal(f.states.length,1+f.actions.length);
    for(let i=0;i<f.actions.length;i++){
      const action=f.actions[i];
      assert.ok(action<=fuel);
      assert.equal(action,[0,1,2].find(a=>f.masks[i]&(1<<a))??0);
      fuel-=action;v+=action-1;h+=v;
      assert.deepEqual(f.states[i+1],[Math.max(h,0),v,fuel]);
      assert.equal(h<=0||h>40||i===23,i===f.actions.length-1);
    }
    assert.equal(f.raw_end_height,h);
    assert.equal(f.landed,h<=0&&v>=-1);
  }
  return file;
}
async function flight(page){
  const position=Number(await page.inputValue("#tick"));
  const sample=verifyFlight(JSON.parse(await download(page,"#exportFlight")));
  for(const [j,side] of ["A","B"].entries()){
    const f=sample.flights[j];
    const t=Math.min(position,f.actions.length);
    const labels=await page.locator("#meters"+side+" strong").allTextContents();
    assert.deepEqual(labels,[...f.states[t].map(String),t?String(f.actions[t-1]):"–"]);
    assert.equal(await page.locator("#method"+side).inputValue(),f.method);
  }
  return sample;
}
async function range(page,id,v){
  await page.locator(id).evaluate((el,val)=>{el.value=val;el.dispatchEvent(new Event("input",{bubbles:true}));},v);
  await ready(page);
}
async function link(page,name){
  if(flag("links-only")){
    await visit(page,"?case="+encodeURIComponent(name));
  }else{
    await page.selectOption("#example",name);
    await ready(page);
  }
  const item=await flight(page), c=view.flights.examples[name];
  assert.equal(await page.inputValue("#example"),name);
  assert.equal(item.split,c.split);
  assert.equal(item.index_zero_based,c.task);
  assert.equal(item.seed,view.config.splits[c.split][c.slot]);
  assert.equal(item.flights[0].step,c.frame*2000);
  assert.equal(item.flights[0].method,c.a);
  assert.equal(item.flights[1].method,c.b);
  if(name.endsWith("_won")||name==="focus_gain")assert.deepEqual(item.flights.map(f=>f.landed),[true,false]);
  if(name.endsWith("_lost"))assert.deepEqual(item.flights.map(f=>f.landed),[false,true]);
  if(name.startsWith("focus"))assert.deepEqual(item.origin,[15,-4,8]);
  if(name==="height14"||name==="braking")assert.deepEqual(item.origin,[14,-4,8]);
  console.log("Link",name,item.split,item.seed,item.origin.join("/"),item.flights.map(f=>f.actions.join("")).join(" / "));
}
async function nav(page){
  await page.click("#more");
  await page.selectOption("#split","LH36");await ready(page);
  await page.selectOption("#seed","31");await ready(page);
  await page.selectOption("#task","34");await ready(page);
  for(const m of view.config.order){
    check();
    await page.selectOption("#methodA",m);await ready(page);
    assert.equal(await page.inputValue("#methodA"),m);
  }
  await page.selectOption("#methodB","joint");await ready(page);
  const value=await flight(page);
  assert.equal(value.seed,view.config.splits.LH36[31]);
  assert.equal(value.index_zero_based,34);
  await page.click("#more");
  const query="?lang=en&split=LH36&seed="+value.seed+"&task=35&a=joint&b=live&step=8000&right=40000&tick=1";
  await visit(page,query);
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  const file=await flight(page);
  assert.deepEqual(file.flights.map(f=>[f.method,f.step]),[["joint",8000],["live",40000]]);
  assert.equal(await page.inputValue("#tick"),"1");
  assert.ok(!await page.isChecked("#linked"));
}
async function charts(page){
  await page.click('#resultsMode button[data-show="training"]');
  assert.match(await page.locator("#mainTable th").nth(1).textContent(),/训练|practice/);
  await page.click('#resultsMode button[data-show="learn"]');
  await page.click("#comparison details > summary");
  const labels=await page.locator("#allEffects [data-test]").evaluateAll(buttons=>
    buttons.map(b=>[b.innerText.trim(),b.getAttribute("aria-label")]));
  assert.equal(labels.length,12);
  for(const [shown,name] of labels)assert.ok(shown.length&&shown===name);
  await page.click("#comparison details > summary");
  for(let j=0;j<12;j++){
    await page.selectOption("#contrast",String(j));
    const [a,b,m]=view.plan.primary[j];
    const x=view.analysis.effects[a+"-"+b][m];
    assert.equal(await page.locator("#votes").textContent(),[x.positive,x.ties,x.negative].join(" · "));
  }
  await page.locator("#bars button").nth(11).click();
  await page.keyboard.press("ArrowRight");
  assert.match(await page.locator("#partition").textContent(),/LH13/);
  if(!fallback){
    await page.click("#openSplit");await ready(page);
    assert.equal(await page.inputValue("#split"),"LH13");
  }
  await page.selectOption("#practicePair","joint-shadow");
  const before=await page.locator("#balance").textContent();
  await page.click('#units button[data-unit="draw"]');
  assert.notEqual(await page.locator("#balance").textContent(),before);
  const selected=page.locator(".heat").first().locator('[data-window="4"][data-bucket="1"]');
  await selected.click();
  assert.equal(await page.inputValue("#measure"),"B2");
  assert.equal(await page.inputValue("#at"),"5");
  await page.keyboard.press("ArrowDown");
  assert.equal(await page.inputValue("#measure"),"B3");
  await page.keyboard.press("ArrowRight");
  assert.equal(await page.inputValue("#at"),"6");
  await page.selectOption("#measure","difference");
  assert.equal(await page.locator("#lines polyline").count(),1);
  await page.selectOption("#measure","forget");
  assert.equal(await page.locator("#lines polyline").count(),2);
  await page.locator("#at").press("Home");
  assert.equal(await page.inputValue("#at"),"0");
  if(view.exports["adapt_window.json"]){
    const panel=JSON.parse(fs.readFileSync(path.join(report,"adapt_window.json"),"utf8"));
    assert.equal(await page.locator("#lateChart polyline").count(),1);
    assert.equal(await page.locator("#lateTable tbody tr").count(),5);
    await page.click("#lateAudit > summary");
    assert.equal(await page.locator("#lateTapes tbody tr").count(),3);
    for(const [a,b] of panel.plan.comparisons){
      await page.selectOption("#latePair",a+"-"+b);
      const data=panel.effects[a+"-"+b];
      const counts=["post_area","end"].map(k=>[data[k].positive,data[k].ties,data[k].negative].join(" / "));
      assert.deepEqual(await page.locator("#lateSensitivity tbody td:nth-child(2)").allTextContents(),counts);
      const active=[a,b].filter(id=>Object.hasOwn(panel.transfers,id));
      assert.equal(await page.locator("#lateTapes tr.featured").count(),active.length);
      await page.click("#lateSwitch");
      assert.equal(await page.inputValue("#lateAt"),"4");
      if(b==="late"||b==="prior")assert.match(await page.locator("#lateReadout strong").textContent(),/^0\.0000/);
      await page.locator("#lateAt").press("End");
      assert.equal(await page.inputValue("#lateAt"),"20");
      const text=await page.locator("#lateReadout strong").textContent();
      const expected=100*panel.effects[a+"-"+b].end.mean;
      assert.ok(Math.abs(parseFloat(text.replace("−","-"))-expected)<.000051);
    }
  }
  await page.selectOption("#fuelState","15,-4");
  assert.match(await page.locator("#fuelDetail").textContent(),/15/);
  await page.locator("#courseAt").press("Home");
  assert.equal(await page.inputValue("#courseAt"),"1");
  await page.locator("#courseAt").press("End");
  assert.match(await page.locator("#courseResult").textContent(),/40,000/);
  await page.click("#originLesson");
  assert.equal(Number(await page.inputValue("#courseAt")),view.lesson.number);
  assert.equal(sha(await download(page,"#downloadCourse")),view.hashes.course);
  console.log("All 12 tests, keyboard plots, gates, course and fuel records");
}
async function testLaunches(page){
  await page.click("#launchEvidence > summary");
  assert.equal(await page.inputValue("#launchChoice"),"15,-4,8");
  assert.match(await page.locator("#defaultNote").textContent(),/123/);
  const order=["clock","cut","live","joint","peer","shadow","bridge"];
  assert.equal(await page.locator("#launchChoice option").count(),view.launches.length);
  for(const [key,expected] of [["15,-4,8",[3,151,6,190]],["14,-4,8",[89,78,167,147]]]){
    await page.selectOption("#launchChoice",key);
    const selected=view.launches.find(r=>r.state.join(",")===key);
    const cells=await page.locator("#launchTable tbody tr").evaluateAll(rows=>
      rows.map(tr=>Array.from(tr.querySelectorAll("td"),td=>td.textContent)));
    assert.deepEqual(cells,order.map(m=>{
      const r=selected.arms[m];
      return [r.landings+" / "+r.attempts,String(r.strict_success),String(r.tie_success),
        String(r.unvisited_success),String(r.unique_path_success),[r.coast,r.one,r.two].join(" / ")];
    }));
    assert.deepEqual(cells.slice(0,4).map(row=>Number(row[0].split(" ")[0])),expected);
  }
  await fit(page,320,"launch");
  await fit(page,1336,"launch");
  await shot(page,"launch","#launchEvidence");
  await page.click("#seeMatches");
  assert.equal(await page.inputValue("#filterState"),"14,-4,8");
  const locations=new Map();
  for(const s of view.launches.find(r=>r.state.join(",")==="14,-4,8").splits){
    const starts=JSON.parse(fs.readFileSync(path.join(root,"runs/1000",s,"sealed.json")))[4];
    locations.set(s,starts.findIndex(r=>r.join(",")==="14,-4,8"));
  }
  const list=view.flights.differences["cut-clock"].filter(e=>locations.get(e.split)===e.task);
  assert.equal(await page.locator("#findPair option").count(),list.length);
  assert.deepEqual((await page.locator("#differenceTable tbody tr td:nth-child(2)").allTextContents()).map(Number),
    [list.filter(e=>e.won).length,list.filter(e=>!e.won).length]);
  await page.selectOption("#filterState","all");
  console.log("Launch masks, strict paths and paired records grouped by physical start");
}
async function testDifferences(page){
  await testLaunches(page);
  const all=view.flights.differences;
  for(const [pair,items] of Object.entries(all)){
    await page.selectOption("#evidencePair",pair);
    const cols=await page.locator("#differenceTable tbody tr td:nth-child(2)").allTextContents();
    const parse=x=>Number(x.replaceAll(",",""));
    assert.deepEqual(cols.map(parse),[items.filter(e=>e.won).length,items.filter(e=>!e.won).length]);
  }
  await page.selectOption("#evidencePair","cut-clock");
  await page.selectOption("#winsWhich","a");
  await page.selectOption("#winsHow","unique");
  const found=all["cut-clock"].filter(e=>e.won&&[1,2,4].includes(e.left[1]));
  assert.equal(await page.locator("#findPair option").count(),Math.max(found.length,1));
  if(found.length){
    const row=found[found.length-1];
    await page.selectOption("#findPair",String(found.length-1));
    assert.ok((await page.locator("#pairWhere").textContent()).includes(String(view.config.splits[row.split][row.slot])));
    if(!fallback){
      await page.click("#openPair");await ready(page);
      const sample=await flight(page);
      assert.equal(sample.split,row.split);
      assert.equal(sample.seed,view.config.splits[row.split][row.slot]);
      assert.equal(sample.index_zero_based,row.task);
      assert.equal(+await page.inputValue("#tick"),row.first);
      for(const [i,f] of sample.flights.entries()){
        assert.equal(f.step,40000);
        assert.deepEqual(f.states[row.first-1],row.state);
        assert.deepEqual([f.actions[row.first-1],f.masks[row.first-1]],i?row.right:row.left);
      }
    }
  }
  if(fallback)assert.ok(!await page.isVisible("#openPair"));
  await fit(page,320,"differences");
  await fit(page,1336,"differences");
  await shot(page,"difference","#differentMoves");
  console.log("All six discordant pair selectors and first differing moves");
}
async function replay(page) {
  const initial=await flight(page);
  await page.click("#restart");
  await page.waitForFunction(()=>+document.querySelector("#tick").value>=1);
  await page.click("#play");
  const t=await page.inputValue("#tick");
  await page.waitForTimeout(850); // A deliberate pause assertion spanning one full playback interval.
  assert.equal(await page.inputValue("#tick"),t);
  await page.click("#prev");
  assert.equal(+await page.inputValue("#tick"),Number(t)-1);
  await page.click("#next");
  assert.equal(await page.inputValue("#tick"),t);
  await page.locator("#tick").press("End");await flight(page);
  await page.locator("#tick").press("Home");await flight(page);
  await page.locator("#thrusts button").first().click();
  assert.equal(await page.inputValue("#tick"),"1");
  if(!await page.locator("#gotoChange").isDisabled())await page.click("#gotoChange");
  await range(page,"#frame",0);
  assert.equal(await page.inputValue("#example"),"custom");
  const untrained=await flight(page);
  assert.ok(untrained.flights.every(f=>!f.masks.some(Boolean)&&f.step===0));
  assert.notDeepEqual(untrained.flights,initial.flights);
  await page.click("#same");await ready(page);
  assert.equal(await page.inputValue("#example"),"custom");
  const retest=await flight(page);
  assert.equal(retest.flights[0].method,retest.flights[1].method);
  assert.deepEqual(retest.flights.map(v=>v.step),[4000,40000]);
  await range(page,"#rightFrame",10);
  assert.equal((await flight(page)).flights[1].step,20000);
  await page.check("#linked");await ready(page);
  const tied=await flight(page);
  assert.deepEqual(tied.flights[0],tied.flights[1]);
  console.log("Recorded dynamics, playback, pause, travel and synchronized clocks");
}
async function run(page,scope){
  if(fallback)await page.addInitScript(()=>Object.defineProperty(window,"DecompressionStream",{value:undefined}));
  await visit(page);
  if(flag("links-only")){
    const content=fs.readFileSync(path.join(root,"MORNING.md"),"utf8");
    const names=Array.from(new Set([...content.matchAll(/\]\(report\/adapt\.html\?case=([a-z0-9_-]+)/g)].map(m=>m[1])));
    assert.ok(names.length>=2);
    for(const name of names)await link(page,name);
    return;
  }
  if(flag("full-sweep")){
    await page.click("#more");
    for(const name of Object.keys(view.config.splits)){
      check();
      await page.selectOption("#split",name);await ready(page);
      assert.match(await page.locator("#identity").textContent(),new RegExp(name));
    }
    console.log("36 native flight packets opened");
    return;
  }
  if(scope==="replay"){
    await replay(page);
    return;
  }
  if(scope==="examples"){
    for(const letter of ["early","live-peer_strict_won","live-peer_lost","braking","focus_gain","cut-clock_lost"]){
      if(view.flights.examples[letter])await link(page,letter);
    }
    return;
  }
  for(const lang of ["zh","en"]){
    if(lang==="en"){await page.click("#language");await ready(page);}
    for(const w of [1366,1024,890,640,390,320]){
      await fit(page,w,lang);
      if([1366,390].includes(w))await shot(page,lang+"-"+w);
    }
  }
  await fit(page,1336,"en");
  await page.click("#language");await ready(page);
  await page.emulateMedia({reducedMotion:"reduce"});
  if(flag("screens"))for(const id of ["results","comparison","practice","lesson","fuel","late"]){
    if(await page.isVisible("#"+id))await shot(page,id,"#"+id);
  }
  if(!fallback)await nav(page);
  else assert.equal(await page.isDisabled("#split"),true);
  await charts(page);
  await testDifferences(page);
  if(!fallback){
    const packet=await download(page,"#downloadFlights");
    assert.equal(sha(packet),view.exports["adapt_flights.json"]);
    const summary=JSON.parse(await download(page,"#downloadSummary"));
    assert.deepEqual(summary,view);
    const bundle=await download(page,"#downloadZip");
    const embedded=await page.locator("#bundle").textContent();
    assert.equal(sha(bundle),sha(Buffer.from(embedded,"base64")));
    assert.equal(bundle.readUInt32LE(0),0x04034b50);
    console.log("Download checks",packet.length,bundle.length);
  }
  console.log("Passed mobile and desktop layout, bilingual controls and action matching");
}
async function verify(){
  // Separate short checks for the examples, playback and larger table downloads.
  // Close each context and browser before starting the next one.
  const scopes=flag("links-only")||flag("full-sweep")?["direct"]:
               flag("replay-only")?["replay"]:flag("examples-only")?["examples"]:
               flag("charts-only")?["charts"]:["charts","replay","examples"];
  for(const scope of scopes){
    check();
    await browserTest(page=>run(page,scope));
  }
}
verify().catch(e=>{console.error(e);process.exitCode=1;});

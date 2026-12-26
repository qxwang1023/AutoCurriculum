"use strict";
/* Offline viewer checks. Use an already installed Playwright and Chromium browser. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const crypto=require("node:crypto");
if(process.argv.includes("--help")){
  console.log("node tools/check_support.js [--edge] [--screens] [--links-only | --charts-only | --replay-only | --examples-only]");
  process.exit(0);
}
const {root,report,dir,flag,check,browserTest,settle}=require("./study_browser");
const owner=flag("edge")?"edge":"chrome";
const url=pathToFileURL(path.join(report,"support.html")).href;
const read=base=>fs.readFileSync(path.join(report,base));
const gunzip=require("node:zlib").gunzipSync;
const sha=bytes=>crypto.createHash("sha256").update(bytes).digest("hex");
const published=JSON.parse(read("support_ready.json"));
const summary=JSON.parse(read("support.json"));
const html=read("support.html").toString("utf8");
assert.equal(sha(html),published.files["support.html"]);
const payload=JSON.parse(html.split('<script id="payload" type="application/json">')[1].split("</script>")[0]);
assert.equal(payload.digest,summary.digest);

async function shot(page,name,selector){
  if(!flag("screens"))return;
  check();
  const target=selector?page.locator(selector):page;
  await target.screenshot({path:path.join(dir,"support-"+owner+"-"+name+".png"),animations:"disabled"});
}
async function ready(page,query=""){
  check();
  await page.goto(url+query,{waitUntil:"load"});
  await settle(page);
  assert.equal(await page.locator("#warning").isVisible(),false);
  assert.equal(await page.locator("html").getAttribute("data-ready"),"true");
  for(const [selector,n] of [["#thrusts .ribbon",2],["#scene [id^=ship]",2],["#meterA b,#meterB b",6],
    ["#launchDetails .first",2],["#splitBars button",36],["#outcomes tbody tr",8],["#heat button",200],
    ["#menu button",24],["#downloads a",summary.downloads.length+2]]){
    assert.equal(await page.locator(selector).count(),n,selector);
  }
  const ids=await page.locator("[id]").evaluateAll(items=>items.map(e=>e.id));
  assert.equal(new Set(ids).size,ids.length);
}
async function download(page,selector){
  check();
  const isLink=selector.startsWith("#downloads");
  let file;
  try{
    [file]=await Promise.all([
      page.waitForEvent("download"),
      page.locator(selector).click({delay:isLink?180:0})
    ]);
  }catch(error){
    throw Error("Download failed for "+selector+" at "+page.url().split("/").at(-1),{cause:error});
  }
  const bytes=fs.readFileSync(await file.path());
  assert.ok(bytes.length>0);
  const name=file.suggestedFilename();
  await file.delete();
  return [name,bytes];
}
function verifyView(body){
  const {panel,split,seed,source,checkpoint,launch,records}=body;
  assert.equal(source,summary.panels[panel].number);
  assert.equal(body.summary,summary.digest);
  assert.equal(records.length,2);
  const atlas=payload.replay[panel], roster=atlas.roster[split], i=roster.seeds.indexOf(seed);
  const pool=JSON.parse(gunzip(fs.readFileSync(path.join(root,"runs","1100",split,"sealed.json.gz"))));
  assert.deepEqual(roster.starts,pool[4]);
  const j=roster.starts.findIndex(x=>x.join()===launch.join());
  assert.ok(j>=0&&i>=0);
  records.forEach((f,side)=>{
    assert.equal(f.method,side?body.right:body.left);
    const data=roster.flights[f.method][i];
    if(i)assert.equal(checkpoint,40000);
    const entry=atlas.dictionary[data[i?0:checkpoint/2000][j]];
    assert.equal(f.record,entry);
    assert.equal(f.hit,entry[0]==="1");
    const masks=Array.from(entry.slice(1),Number);
    assert.deepEqual(f.masks,masks);
    const moves=masks.map(mask=>mask===0?0:[0,1,2].find(k=>mask&(2**k)));
    assert.deepEqual(f.moves,moves);
    assert.deepEqual(f.states[0],launch);
    let [h,v,reserve]=launch;
    for(const [k,a] of moves.entries()){
      assert.ok(a<=reserve&&a>=0);
      reserve-=a;v+=a-1;h=Math.max(0,h+v);
      assert.equal(k===moves.length-1,h===0||h>40||k===23);
      assert.deepEqual(f.states[k+1],[h,v,reserve]);
    }
    assert.equal(f.hit,h===0&&v>=-1);
    if(panel==="SC"&&checkpoint===40000&&[14,15].includes(launch[0])&&launch[1]===-4&&launch[2]===8){
      assert.deepEqual(f.support,roster.support[f.method][i][launch[0]-14]);
      if(summary.attribution)assert.deepEqual(f.contributions,roster.contributions[f.method][i][launch[0]-14]);
    }else{
      assert.equal(f.support,null);
      assert.equal(f.contributions,null);
    }
  });
}
async function view(page){
  const [name,bytes]=await download(page,"#copyCase");
  const data=JSON.parse(bytes);
  verifyView(data);
  assert.ok(name.startsWith("flight-"+data.split+"-"+data.seed+"-"));
  assert.equal(+await page.inputValue("#moment"),data.tick);
  return data;
}
async function fit(page,width,lang){
  check();
  await page.setViewportSize({width,height:width>=800?870:855});
  await settle(page);
  const issues=await page.evaluate(()=>{
    const out=[];
    function line(element){
      if(element.clientWidth&&element.scrollWidth>element.clientWidth+2)
        out.push([element.id||element.className||element.tagName,element.scrollWidth,element.clientWidth]);
    }
    line(document.documentElement);
    for(const e of document.querySelectorAll(".wrap,.topline,.intro,.cockpit,.board,.boardTop,.pills,.viewport,.meters,.lanes,.picker,.splitSelect,.transport,.ribbon,.moves,.two,.first,.value,.twoHeight,.heightLine,.attribution,.card,.rowplot,.effectText,.measure,.legend,.barCell,.lineFilters,.subhead,.annotation,#heat,#curve,#lessonText,#menu,#menu button,.chapter,.files,.download")){
      line(e);
    }
    for(const b of document.querySelectorAll("button,select,input[type=range]")){
      if(!b.getClientRects().length)continue;
      if(!b.innerText.trim()&&!b.labels?.length&&!b.getAttribute("aria-label")&&!b.title)out.push(["unnamed",b.id]);
    }
    const rect=id=>document.querySelector(id).getBoundingClientRect();
    const a=rect("#ship0"),b=rect("#ship1"),sky=rect(".viewport");
    if(a.right>=b.left||a.left<sky.left||b.right>sky.right)out.push(["craft overlap"]);
    if(Math.min(a.top,b.top)<sky.top-1||Math.max(a.bottom,b.bottom)>sky.bottom+1)out.push(["offstage"]);
    const labelBase=Math.max(rect("#laneA").bottom,rect("#laneB").bottom);
    if(Math.min(a.top,b.top)<labelBase+2)out.push(["labels cover craft",labelBase,a.top,b.top]);
    const text=document.body.innerText;
    if(/undefined|NaN|\bnull\b/.test(text))out.push(["missing data"]);
    return out;
  });
  assert.deepEqual(issues,[],"layout "+lang+" "+width+" "+JSON.stringify(issues));
}
function signedField(x){
  if(x===0)return "0";
  return (x>0?"+":"−")+(Math.abs(x)<.00001?Math.abs(x).toExponential(3):Math.abs(x).toFixed(6));
}
async function compareHeights(page,v){
  const cohort=payload.replay.SC.roster[v.split], place=cohort.seeds.indexOf(v.seed);
  const cards=page.locator("#launchDetails .twoHeight");
  assert.equal(await cards.count(),2);
  for(const [i,name] of [v.left,v.right].entries()){
    const card=cards.nth(i);
    let passed=true;
    for(const h of [14,15]){
      const j=cohort.starts.findIndex(s=>s.join()===h+",-4,8");
      const saved=payload.replay.SC.dictionary[cohort.flights[name][place].at(-1)[j]];
      const line=card.locator('[data-height="'+h+'"]');
      assert.equal(await line.getAttribute("data-trace"),saved);
      assert.equal((await line.getAttribute("class")).includes("current"),v.launch[0]===h);
      const count=summary.panels.SC.cases[name].targets[String(h)].firm;
      assert.ok((await line.textContent()).includes(count+" / 96"));
      passed=passed&&saved[0]==="1"&&"124".includes(saved[1]);
    }
    const txt=await card.locator(".bothScore").textContent();
    const n=Math.round(summary.panels.SC.table[name].both.mean*96);
    assert.ok(txt.includes(n+" / 96"));
    assert.equal(txt.includes("两题都通过"),passed);
  }
  await page.click("#swapHeight");
  const other=await view(page);
  assert.deepEqual(other.launch,[29-v.launch[0],-4,8]);
  for(const f of ["seed","split","left","right","checkpoint"])assert.equal(other[f],v[f]);
  await page.click("#swapHeight");
  assert.deepEqual(await view(page),v);
}
async function verifyAttribution(page,v){
  const first=page.locator("#launchDetails .first");
  for(const [i,flight] of v.records.entries()){
    const row=first.nth(i);
    const [q,counts]=flight.support;
    const stats=await row.locator(".actionValues .value b").allTextContents();
    assert.deepEqual(stats,q?q.map(x=>x.toFixed(5).replace("-","−")):["—","—","—"]);
    const details=row.locator(".attribution");
    if(!q||!summary.attribution){
      assert.equal(await details.count(),0);
      continue;
    }
    const [local,other,terms]=flight.contributions;
    const ranking=[...q].sort((a,b)=>b-a);
    const gap=ranking[0]-ranking[1];
    assert.ok(Math.abs(gap-local-other)<2e-12);
    const heading=await row.locator(".gapNote").textContent();
    for(const num of [gap,local,other])assert.ok(heading.includes(signedField(num)));
    await details.locator("summary").click();
    const entries=await details.locator("tbody tr").evaluateAll(rr=>rr.map(r=>[...r.cells].map(c=>c.textContent)));
    assert.equal(entries.length,terms.length);
    for(const [j,[fuel,action,n,t,w,x,d,k,z]] of terms.entries()){
      const cells=entries[j];
      assert.equal(+cells[0],fuel);
      assert.equal(+cells[2],n);
      assert.equal(+cells[3].replaceAll(",",""),t);
      assert.equal(cells[4],w.toFixed(5));
      assert.equal(cells[5],signedField(x));
      assert.deepEqual(cells.slice(6),[String(d),String(k??"—"),String(z??"—")]);
      if(k!==null)assert.ok(k>=v.launch[0]-5&&z>=v.launch[0]+10);
      assert.equal(n,counts.find(a=>a[0]===fuel&&a[1]===action)[2]);
    }
  }
}
async function verifyDifferences(page,pair){
  const [a,b]=pair.split("-");
  const study=summary.panels.SH;
  const delta=study.table[a].macro.map((v,j)=>v-study.table[b].macro[j]);
  await page.selectOption("#curveMode","difference");
  const dots=await page.locator("#curve circle").evaluateAll(nodes=>nodes.map(el=>[
    el.querySelector("title").textContent,el.getAttribute("fill"),+el.getAttribute("cx"),+el.getAttribute("cy")
  ]));
  assert.equal(dots.length,21);
  for(const [j,[title,fill,x,y]] of dots.entries()){
    const diff=delta[j];
    if(j)assert.ok(x>dots[j-1][2]);
    assert.ok(title.includes((diff*100).toFixed(5).replace("-","−")));
    assert.equal(fill,diff>0?"#006b60":diff<0?"#ac4819":"#456074");
    if(Math.abs(diff)>1e-10)assert.equal(y<dots[0][3],diff>0);
  }
  const i=+await page.inputValue("#window");
  const shown=await page.locator("#chartRead b").allTextContents();
  assert.equal(shown.length,4);
  assert.ok(Math.abs(parseFloat(shown[2].replace("−","-"))-100*delta[i])<.00005001);
  assert.equal(shown[3],study.diagnostics.comparisons[pair].checkpoint_signs[i].join(" / "));
}
async function playback(page){
  await ready(page);
  const auto=await page.getAttribute("#play","aria-pressed");
  assert.equal(auto,"true");
  await page.waitForFunction(()=>+document.querySelector("#moment").value>0);
  if(await page.getAttribute("#play","aria-pressed")==="true")await page.click("#play");
  assert.equal(await page.getAttribute("#play","aria-pressed"),"false");
  await page.click("#restart");
  await page.keyboard.press("Escape");
  await page.focus("#moment");
  await page.keyboard.press("Home");
  assert.equal(await page.inputValue("#moment"),"0");
  await page.click("#next");
  assert.equal(await page.inputValue("#moment"),"1");
  await page.click("#back");
  const initial=await view(page);
  assert.equal(initial.tick,0);
  const sample=initial.records;
  const num=x=>+x.replace("−","-");
  const limit=Math.max(...sample.map(r=>r.moves.length));
  for(let step=0;step<=limit;step++){
    if(step)await page.click("#next");
    for(const [i,side] of ["A","B"].entries()){
      const readout=await page.locator("#meter"+side+" b").allTextContents();
      const entry=sample[i].states[Math.min(step,sample[i].moves.length)];
      assert.deepEqual(readout.map(num),entry);
    }
  }
  assert.equal(await page.isDisabled("#next"),true);
  await page.click("#pathA button");
  assert.equal(await page.inputValue("#moment"),"1");
  await page.emulateMedia({reducedMotion:"reduce"});
  for(const lang of ["zh","en"]){
    if(lang==="en")await page.click("#language");
    assert.equal(await page.locator("html").getAttribute("lang"),lang==="en"?"en":"zh-CN");
    await page.click('[data-key="feedback"]');
    await fit(page,1440,lang);
    await page.evaluate(()=>window.scrollTo(0,0));
    await shot(page,lang+"-reference");
    await page.click('[data-key="h15"]');
    await page.locator("#opening .attribution summary").first().click();
    await page.evaluate(()=>window.scrollTo(0,0));
    for(const w of [1440,1280,1040,870,760,650,430,390,360,320]){
      await fit(page,w,lang);
      if([1440,390].includes(w))await shot(page,lang+"-"+w);
    }
  }
  await fit(page,1360,"en");
  await page.click("#language");
  for(const key of ["feedback","counter","h14","h15","map","early"]){
    check();
    await page.click('[data-key="'+key+'"]');
    await settle(page);
    assert.equal(await page.getAttribute("#play","aria-pressed"),"false");
    const v=await view(page),[one,two]=v.records;
    if(key==="h14"||key==="h15"){
      assert.deepEqual(v.launch,[+key.slice(1),-4,8]);
      assert.equal(await page.locator(".actionValues .value").count(),6);
      await compareHeights(page,v);
      await verifyAttribution(page,v);
    }
    assert.equal(await page.isVisible("#pairedLaunch"),key==="h14"||key==="h15");
    if(key==="feedback"||key==="map")assert.ok(one.hit&&!two.hit);
    if(key==="counter")assert.ok(!one.hit&&two.hit);
    if(key==="early")assert.equal(v.checkpoint,2000);
    if(key==="h14"){
      assert.equal(await page.locator("#opening .attribution[open]").count(),2);
      await fit(page,1360,"zh");
      await shot(page,"evidence","#opening");
      for(const w of [870,760,390,320,1360])await fit(page,w,"zh");
    }
  }
  await page.selectOption("#member","2");
  assert.equal(await page.isDisabled("#checkpoint"),true);
  assert.equal((await view(page)).checkpoint,40000);
  await page.click("#allFrames");
  assert.equal(await page.inputValue("#member"),"0");
  await page.focus("#checkpoint");
  await page.keyboard.press("Home");
  assert.equal((await view(page)).checkpoint,0);
  assert.ok((await page.textContent("#flightIntro")).includes("初始策略"));
  for(let j=1;j<=20;j++){
    check();
    await page.focus("#checkpoint");
    await page.keyboard.press("ArrowRight");
    assert.equal(+await page.inputValue("#checkpoint"),j);
    const t=await view(page);
    assert.equal(t.checkpoint,2000*j);
    assert.ok((await page.textContent("#flightIntro")).includes(j<5?"接上已有成功路线":"更短成功路线"));
  }
  for(const panel of ["SC","SH"]){
    await page.selectOption("#panel",panel);
    const splits=Object.keys(payload.replay[panel].roster);
    await page.selectOption("#split",String(splits.length-1));
    const part=payload.replay[panel].roster[splits.at(-1)];
    await page.selectOption("#member",String(part.seeds.length-1));
    await page.selectOption("#origin",String(part.starts.length-1));
    const names=summary.panels[panel].methods;
    for(const [j,m] of names.entries()){
      await page.selectOption("#sideA",m);
      await page.selectOption("#sideB",names[names.length-1-j]);
      const current=await view(page);
      assert.equal(current.left,m);
      assert.equal(current.right,names[names.length-1-j]);
      assert.deepEqual(current.launch,part.starts.at(-1));
    }
  }
  console.log("Verified discrete steps, controls, both languages, ten widths, six presets, all methods and 21 checkpoints");
}

async function charts(page){
  await page.emulateMedia({reducedMotion:"reduce"});
  await ready(page);
  let total=0;
  for(const [key,p,start,n] of [["feedback","SH",0,6],["joint","SH",6,4],["fuel","SH",10,6],["stress","SC",0,4]]){
    check();
    await page.click('#families [data-key="'+key+'"]');
    const study=summary.panels[p];
    assert.equal(await page.locator("#plot button").count(),n);
    assert.equal(await page.locator("#outcomes tbody tr").count(),study.methods.length);
    for(let i=0;i<n;i++){
      const [a,b,k]=study.tests[start+i];
      const item=study.effects[a+"-"+b][k];
      const btn=page.locator("#plot button").nth(i);
      if(i%2) await page.selectOption("#contrast",String(i));
      else await btn.click();
      assert.equal(await btn.getAttribute("aria-pressed"),"true");
      const raw=await btn.locator(".measure b").textContent();
      assert.ok(Math.abs(+raw.replace("−","-")-100*item.mean)<=.00050001);
      const count=Object.keys(item.splits).length;
      assert.equal(await page.locator("#splitBars button").count(),count);
      for(const j of [count-1,0]){
        await page.locator("#splitBars button").nth(j).click();
        const name=Object.keys(item.splits)[j];
        assert.ok((await page.textContent("#sensitivity")).includes(name));
        assert.equal(await page.getAttribute('#splitBars [data-split="'+j+'"]',"aria-pressed"),"true");
      }
      total++;
    }
    await page.click("#goSplit");
    assert.equal(await page.inputValue("#panel"),p);
    assert.equal(await page.inputValue("#split"),"0");
    assert.equal(await page.inputValue("#sideA"),study.tests[start+n-1][0]);
    assert.equal(await page.inputValue("#sideB"),study.tests[start+n-1][1]);
    if(key==="feedback"||key==="stress")await shot(page,key,"#results");
  }
  assert.equal(total,20);
  assert.equal(await page.locator("#stressSummary>div.scroll tbody tr").count(),10);
  for(const id of ["SH","SC"]){
    await page.selectOption("#scorePanel",id);
    const panels=summary.panels[id];
    assert.equal(await page.locator("#outcomes tbody tr").count(),panels.methods.length);
    const expanded=page.locator("#stressSummary details");
    for(const item of await expanded.all()){
      await item.locator("summary").click();
      assert.equal(await item.locator("tbody tr").count(),panels.methods.length);
    }
  }
  const pairs=await page.locator("#practicePair option").evaluateAll(items=>items.map(e=>e.value));
  assert.deepEqual([...pairs].sort(),Object.keys(summary.panels.SH.match).sort());
  for(const [i,name] of pairs.entries()){
    check();
    const m=name.split("-")[0], ref=summary.panels.SH.table[m];
    await page.selectOption("#practicePair",name);
    assert.equal(await page.locator("#gates tbody tr").count(),37);
    for(const unit of ["step","draw"]){
      await page.selectOption("#practiceUnit",unit);
      assert.equal(await page.locator("#heat button").count(),200);
      const w=i+1, b=i%5;
      const cell=page.locator(`.heatGrid button[data-bucket="${b}"][data-win="${w}"]`).first();
      await cell.click();
      const expected=ref[unit+"_windows"][w-1][b];
      assert.equal(await page.inputValue("#window"),String(w));
      assert.ok((await page.textContent("#heatRead")).includes((100*expected).toFixed(3)+"%"));
      await cell.press("ArrowRight");
      assert.equal(+await page.inputValue("#window"),w+1);
      assert.equal(await page.locator("#heat button.selected").count(),2);
      const gap=summary.panels.SH.match[name][unit].max_gap;
      assert.ok((await page.textContent("#matched")).includes((100*gap).toFixed(3)));
    }
    const payments=await page.locator("#composition tbody tr").evaluateAll(rr=>rr.map(r=>[...r.cells].map(c=>c.textContent)));
    assert.equal(payments.length,5);
    for(const [j,cells] of payments.entries()){
      const xs=cells.slice(1).map(z=>parseFloat(z.replace("−","-")));
      const record=summary.panels.SH.diagnostics.comparisons[name].buckets[j];
      assert.ok(Math.abs(xs[0]-xs[1]-xs[4])<.000151);
      for(const [k,field] of ["draw_contribution","length_contribution","step_gap"].entries()){
        assert.ok(Math.abs(xs[2+k]-100*record[field])<.00005001);
      }
    }
    await verifyDifferences(page,name);
  }
  for(const mode of ["macro","difference","forgetting","B1","B2","B3","B4","B5"]){
    await page.selectOption("#curveMode",mode);
    await page.focus("#window");
    await page.keyboard.press("End");
    const stat=summary.panels.SH.table.cut;
    const f=mode.startsWith("B")?stat.by_bucket[20][+mode[1]-1]:stat[mode==="difference"?"macro":mode][20];
    assert.ok((await page.textContent("#chartRead")).includes((f*100).toFixed(4)));
    assert.equal(await page.textContent("#windowEnd"),"40,000");
    await page.focus("#window");
    await page.keyboard.press("Home");
    assert.equal(await page.textContent("#windowEnd"),"2,000");
  }
  await page.selectOption("#practicePair","live-peer");
  await page.selectOption("#curveMode","macro");
  await page.selectOption("#practiceUnit","step");
  await page.click("#curve",{position:{x:390,y:140}});
  assert.ok(+await page.inputValue("#window")>1);
  await shot(page,"practice","#practice");
  await page.click("#contribution summary");
  assert.equal(await page.locator("#contribution table").count(),2);
  assert.equal(await page.locator("#contribution tbody tr").count(),7);
  for(const button of await page.locator("#contribution [data-turn]").all()){
    const direction=await button.getAttribute("data-turn");
    await button.click();
    await page.click("#diverge");
    const sample=await view(page);
    const [one,two]=sample.records;
    assert.equal(one.hit,direction==="gain");
    assert.equal(two.hit,direction==="loss");
    assert.equal(sample.tick,one.moves.findIndex((a,j)=>a!==two.moves[j]));
  }
  await page.locator("#contribution+details summary").click();
  await page.click("#language");
  for(const w of [1366,760,375,320])await fit(page,w,"en");
  console.log("All 20 comparisons, split links, seven practice contrasts, two share definitions and eight curve modes agree");
}
async function verifyRepricing(page,entry,alternate){
  const prices={actual:entry.menu.map(x=>x.cost)};
  if(alternate)prices.partner=alternate.menu.map(x=>x[1]);
  if(entry.t>=8000&&entry.menu.length)prices.reduced=entry.menu.map(x=>x.base);
  const target=page.locator("#pricing");
  assert.equal(await target.isVisible(),Object.keys(prices).length>1);
  if(Object.keys(prices).length===1)return;
  const original=await page.textContent("#lessonText");
  for(const key of [...Object.keys(prices).slice(1),"actual"]){
    const button=target.locator('[data-key="'+key+'"]');
    await button.click();
    assert.equal(await button.getAttribute("aria-pressed"),"true");
    const offered=prices[key], j=offered.indexOf(Math.min(...offered));
    const selected=entry.menu[j].index;
    const values=await page.locator("#menu button strong").allTextContents();
    assert.deepEqual(values.map(Number),offered);
    const tile=page.locator("#menu button").nth(j);
    assert.equal(await tile.getAttribute("aria-pressed"),"true");
    assert.ok((await page.textContent("#priceNote")).includes("#"+selected+" "));
    assert.ok((await page.textContent("#evidence")).includes("#"+selected+" "));
    assert.equal(await page.textContent("#lessonText"),original);
    assert.equal(await page.locator("#menu button.hypothetical").count(),key==="actual"?0:1);
    if(key==="partner"&&entry.index===99)await shot(page,"history-swap","#lessons");
  }
}
async function lessons(page){
  await page.emulateMedia({reducedMotion:"reduce"});
  await ready(page);
  let total=0;
  for(const p of ["SH","SC"]){
    for(const m of ["live","joint"]){
      check();
      await page.selectOption("#teachingArm",p+"-"+m);
      const arm=summary.panels[p].lessons.arms[m];
      const items=Object.entries(arm.examples);
      assert.equal(await page.locator("#event option").count(),items.length);
      for(const [key,entry] of items){
        await page.selectOption("#event",key);
        const actual=await page.textContent("#lessonText");
        assert.ok(actual.includes("#"+entry.index));
        assert.equal(await page.locator("#menu button").count(),entry.menu.length);
        const alternate=p==="SH"&&summary.history?.examples[m]?.[key];
        const note=await page.textContent("#historyResult");
        if(p==="SH"&&summary.history){
          const t=summary.history.totals[m].late;
          for(const n of [t.menus,t.different,t.both_known])assert.ok(note.includes(n.toLocaleString("en-US")));
          if(alternate){
            assert.equal(alternate.paid,entry.t);
            assert.ok(alternate.through<=entry.t);
            assert.equal(alternate.menu.length,entry.menu.length);
            assert.ok(note.includes("#"+alternate.alternate));
            assert.ok(note.includes(alternate.completed.toLocaleString("en-US")));
          }
        }else assert.equal(note,"");
        await verifyRepricing(page,entry,alternate);
        await page.click("#lessonText summary");
        assert.equal(await page.locator("#lessonText tbody tr").count(),entry.actions.length+1);
        const info=await page.locator("#menu button").evaluateAll(nodes=>nodes.map(b=>[
          b.firstElementChild.textContent,b.lastElementChild.textContent,b.classList.contains("chosen"),b.classList.contains("alternate")
        ]));
        for(const [j,item] of entry.menu.entries()){
          const [a,b,select,alternate]=info[j];
          assert.ok(a.startsWith("#"+item.index));
          assert.equal(+b,item.cost);
          assert.equal(select,item.index===entry.index);
          assert.equal(alternate,item.index===entry.alternate&&entry.alternate!==entry.index);
          total++;
        }
        if(entry.menu.length){
          for(const j of [...new Set([0,23,entry.menu.findIndex(it=>it.index===entry.index)])]){
            await page.locator("#menu button").nth(j).click();
            assert.ok((await page.textContent("#evidence")).includes("#"+entry.menu[j].index+" "));
            if(alternate){
              const peer=alternate.menu[j];
              assert.equal(peer[0],entry.menu[j].index);
              assert.ok((await page.textContent("#evidence .historyCost")).endsWith(" "+peer[1]));
            }
          }
        }
        if(key==="disagreement"&&p==="SH"&&m==="live")await shot(page,"lesson","#lessons");
      }
    }
  }
  await page.click("#lessons details.card summary");
  assert.equal(await page.locator("#factorial tbody tr").count(),8);
  for(const lang of ["zh","en"]){
    if(lang==="en")await page.click("#language");
    for(const w of [1440,700,375,320])await fit(page,w,lang);
  }
  console.log("Checked",total,"actual candidates, training trajectories, choices with and without the priority rule, and ablations");
}
async function linked(page){
  await page.emulateMedia({reducedMotion:"reduce"});
  await ready(page);
  if(summary.speed){
    await page.click("#timed summary");
    assert.equal(await page.locator("#timed tbody tr").count(),2);
  }
  const entries=await page.locator("#downloads a").evaluateAll(nodes=>nodes.map(x=>x.getAttribute("href")));
  assert.deepEqual(entries.sort(),[...summary.downloads,"support.json","support_ready.json"].sort());
  let bytes=0;
  const receipt=page.locator('#downloads a[href="support_ready.json"]');
  assert.equal(await receipt.getAttribute("download"),null);
  const [tab]=await Promise.all([page.context().waitForEvent("page"),receipt.click()]);
  await tab.waitForLoadState("domcontentloaded");
  assert.equal(tab.url(),new URL("support_ready.json",url).href);
  assert.deepEqual(JSON.parse(await tab.locator("pre").first().innerText()),published);
  await tab.close();
  const attachments=entries.filter(s=>s!=="support_ready.json");
  for(const src of attachments){
    const [file,result]=await download(page,'#downloads a[href="'+src+'"]');
    assert.equal(file,src);
    assert.equal(sha(result),sha(read(file)));
    assert.equal(sha(result),published.files[file]);
    assert.equal(new URL(page.url()).pathname,new URL(url).pathname);
    bytes+=result.length;
  }
  for(const key of ["feedback","counter","h15","early"]){
    await page.click('[data-key="'+key+'"]');
    await page.click("#next");
    const data=await view(page);
    const target=new URL(data.link,url);
    assert.equal(target.pathname,new URL(url).pathname);
    await ready(page,target.search);
    assert.deepEqual(await view(page),data);
  }
  await ready(page,"?lang=zh&panel=SH&split=SH02&seed=6067133438&origin=4&a=cut&b=empirical&frame=20&tick=0");
  const lost=await view(page);
  assert.deepEqual(lost.launch,[3,1,2]);
  assert.deepEqual(lost.records.map(x=>[x.method,x.hit,x.moves[0],x.masks[0]]),[
    ["cut",false,1,2],["empirical",true,0,1]
  ]);
  await ready(page,"?lang=en&panel=SH&split=__proto__&a=constructor&b=invalid&seed=0&origin=1");
  assert.equal(await page.getAttribute("html","lang"),"en");
  assert.equal(await page.inputValue("#sideA"),"live");
  console.log("Verified",attachments.length,"downloads,",bytes,"bytes, receipt, five deep links and invalid input fallback");
}
async function verify(){
  const tasks={"replay-only":playback,"charts-only":charts,"examples-only":lessons,"links-only":linked};
  const selected=Object.keys(tasks).filter(flag);
  for(const key of selected.length?selected:Object.keys(tasks)){
    check();
    await browserTest(tasks[key]);
  }
}
verify().catch(e=>{console.error(e);process.exitCode=1;});

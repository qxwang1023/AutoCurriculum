/* Local file:// acceptance, using the project's installed Chromium harness. */
"use strict";
const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
const assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url");
const {root,report,batch,guard,finish,flag,option}=require("./orders_limits");
const {browserTest,settle}=require("./study_browser");
// Keep this release's transient Chromium profiles separate from older screenshots.
const scratch=path.join(root,".work","orders-browser");
fs.mkdirSync(scratch,{recursive:true});
assert(fs.realpathSync(scratch).startsWith(root+path.sep));
for(const key of ["TEMP","TMP","TMPDIR"])process.env[key]=scratch;
const machine=flag("edge")?"edge":"chrome";
const base=pathToFileURL(path.join(report,"orders.html")).href;
const modes=option("mode","basic").split(",");
const screenDir=path.join(root,".work","round6","screens");
const read=f=>fs.readFileSync(path.join(report,f));
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
const reportIndex=JSON.parse(read("orders_index.json"));
const summary=JSON.parse(read("orders.json"));
assert.equal(sha(read("orders.html")),reportIndex.outputs["orders.html"].sha256);
assert.equal(summary.digest,reportIndex.results);
const labels=["012","021","102","120","201","210"];
const checkNames=["basic","cases","matrix","responsive","downloads","language","failures","playback","guide","timeline","mixtures","interactions","synchronized","portable"];
assert(modes.length && modes.every(k=>checkNames.includes(k)),"unknown mode");
assert.equal(modes.length,new Set(modes).size,"duplicate mode");
const part=option("part","1/1");
assert(/^[1-9]\d*\/[1-9]\d*$/.test(part),"case part");
const [piece,totalPieces]=part.split("/").map(Number);
assert(piece<=totalPieces && totalPieces<=20,"case part outside range");
if(totalPieces!==1)assert(modes.includes("cases"),"only case links may be partitioned");
function expect(label,ok){assert.ok(ok,label);}
async function snap(page,part,selector=""){
  if(!flag("screens"))return;
  guard();
  assert(fs.realpathSync(path.dirname(screenDir)).startsWith(root));
  fs.mkdirSync(screenDir,{recursive:true});
  const target=selector?page.locator(selector):page;
  const name=path.join(screenDir,`orders-${machine}-${part}.png`);
  await target.screenshot({path:name,animations:"disabled"});
}
async function ready(page){
  guard();
  await page.waitForSelector('#viewer[aria-busy="false"]',{state:"attached"});
  await settle(page);
  const fail=await page.locator("#unknown").isVisible();
  assert(!fail,await page.locator("#unknown").textContent());
  assert.equal(await page.locator("#forest button").count(),6);
  assert.equal(await page.locator("#positions use").count(),2);
  assert.equal(await page.locator("#traceHint").textContent().then(x=>!!x),true);
  assert.equal(await page.locator("#traces table").count(),2);
  guard();
}
async function go(page,fragment=""){
  guard();
  await page.goto(base+fragment,{waitUntil:"load"});
  await ready(page);
}
async function action(page,selector,value=null){
  guard();
  if(value===null)await page.locator(selector).click();
  else await page.locator(selector).selectOption(value);
  await ready(page);
}
async function save(page,selector){
  guard();
  const [download]=await Promise.all([page.waitForEvent("download"),page.locator(selector).click()]);
  const bytes=fs.readFileSync(await download.path()),name=download.suggestedFilename();
  assert(bytes.length>0);
  await download.delete();
  return [name,bytes];
}
function coordinates(url){
  return Object.fromEntries(new URL(url).hash.slice(1).split("&").map(x=>x.split("=")));
}
async function checkTrace(page){
  const [name,bytes]=await save(page,"#download"), value=JSON.parse(bytes);
  const ref=coordinates(page.url());
  assert.equal(value.source,summary.digest);
  assert.equal(value.seed,Number(ref.seed));assert.equal(value.arm,ref.arm);
  assert.equal(value.bucket,Number(ref.b));assert.equal(value.index,Number(ref.i));
  assert.equal(value.steps,2000*Number(ref.frame));assert.equal(value.split,ref.split);
  assert.equal(value.scope,ref.scope);assert.equal(value.order,ref.order);
  assert.deepEqual(value.outcomes.map(x=>x.order),labels);
  assert.equal(value.outcomes[0].both,value.original.terminal);
  assert.equal(value.outcomes.find(x=>x.order===value.order)[value.scope],value.changed.terminal);
  assert.equal(value.uniform.wholeHits,value.outcomes.filter(x=>x.both==="soft").length);
  const q=BigInt(value.uniform.freshNumerator);
  assert.equal(BigInt(value.uniform.freshDenominator),6n**24n);
  assert(q>=0n && q<=6n**24n);
  const path=value.uniform.opposite;
  assert.equal(path!==null,value.original.terminal==="soft"?q<6n**24n:q>0n);
  assert.equal(await page.locator("#eligiblePath li").count(),path?.length||0);
  if(path)for(const [t,[h,v,f],m,b,a] of path){
    assert(t>=1 && t<=24 && h>0 && h<=40 && v>=-32 && v<=31);
    const choices=[0,1,2].filter(x=>x<=f && (!m || (m & 1<<x)));
    assert(choices.includes(a) && choices[0]===b && a!==b);
  }
  assert.deepEqual(value.uniform.byScope.map(x=>x.scope),["empty","tie","both"]);
  const foot=await page.locator("#outcomeGrid tfoot tr").all();
  assert.equal(foot.length,2);
  for(const [i,branch] of value.uniform.byScope.entries()){
    assert.equal(branch.wholeHits,value.outcomes.filter(x=>x[branch.scope]==="soft").length);
    const p=BigInt(branch.freshNumerator);
    assert(p>=0n && p<=6n**24n);
    if(i===2)assert.equal(q,p);
    const ordered=await foot[0].locator("td").nth(i).textContent();
    const fresh=await foot[1].locator("td").nth(i).textContent();
    assert.equal(ordered,(branch.wholeHits/6*100).toFixed(3)+"%");
    const z=Number(p)/Number(6n**24n)*100;
    if(z>.0005 && z<99.9995 || !p || p===6n**24n)assert.equal(fresh,z.toFixed(3)+"%");
    else assert(!["0.000%","100.000%"].includes(fresh));
  }
  const scores=value.paired, sc=value.split.startsWith("SC");
  assert.equal(scores.comparison,ref.cmp);
  if(sc && ["h14","h15"].includes(ref.cmp))assert.equal(ref.cmp,"h"+value.origin[0]);
  assert.deepEqual(scores.rows.map(x=>x.arm),sc?["joint","live"]:ref.cmp.split("-"));
  const selected=scores.rows.find(x=>x.arm===value.arm);
  const display=await page.locator("#pairLine").evaluate(el=>({
    other:el.querySelector("button").dataset.partner,
    note:el.querySelector("span").textContent, transition:el.querySelector("strong").textContent
  }));
  assert.equal(display.other,scores.rows.find(x=>x.arm!==value.arm).arm);
  assert(display.note.endsWith("012 → "+value.order));
  const hit=(r,key)=>r[key].current==="soft";
  const anyChange=scores.rows.some(r=>hit(r,"base")!==hit(r,"test"));
  assert.equal(display.transition.includes("→"),anyChange);
  if(scores.rows.every(r=>hit(r,"base")&&!hit(r,"test")))
    assert.match(display.transition,/两组都着陆 → 两组都失败|Both land → Neither lands/);
  assert.equal(selected.base.current,value.original.terminal);
  assert.equal(selected.test.current,value.changed.terminal);
  for(const row of scores.rows){
    for(const score of [row.base,row.test]){
      if(sc){
        const [x,y]=score.hits;
        const total={h14:x,h15:y,both:x*y}[scores.metric];
        if(scores.metric==="firm")assert(score.score<=x*y);
        else assert.equal(total,score.score);
      }else{
        const widths=[107,89,71,53,35];
        const sum=score.hits.reduce((v,n,i)=>v+n/widths[i]/5,0);
        assert(Math.abs(sum-score.score/score.scale)<1e-12);
      }
    }
  }
  assert(name.endsWith(".json") && name.includes(ref.seed));
  const [h,v,f]=value.origin;
  const histories=[value.original,value.changed,...value.once?[value.once]:[]];
  for(const path of histories){
    let p=[h,v,f],i=0;
    for(const m of path.moves){
      assert.deepEqual(m.state,p);
      assert.equal(m.tick,++i);assert.equal(m.left,25-i);
      assert.deepEqual(m.legal,[0,1,2].filter(x=>x<=p[2]));
      assert.deepEqual(m.eligible,m.legal.filter(x=>!m.mask || (m.mask & (1<<x))));
      assert(m.eligible.includes(m.action));
      const w=p[1]+m.action-1;
      p=[Math.max(0,p[0]+w),w,p[2]-m.action];
      assert.deepEqual(m.after,p);
      assert.equal(m.end,p[0]===0?(w>=-1?"soft":"crash"):p[0]>40?"escape":i===24?"timeout":"");
    }
    assert.equal(path.terminal,path.moves.at(-1).end);
    assert.equal(path.lost,path.moves.find(m=>!m.viable.includes(m.action))?.tick??null);
  }
  assert.equal(value.first,value.changed.moves.find((m,j)=>m.action!==value.original.moves[j]?.action)?.tick??null);
  const trigger=value.original.moves[(value.first||1)-1];
  assert.equal(value.continuations.tick,trigger.tick);
  assert.deepEqual(value.continuations.actions,trigger.viable);
  assert.equal(value.continuations.total,value.continuations.counts.reduce((n,x)=>n+x,0));
  assert.equal(value.minimum.length>0,(value.original.terminal==="soft")!==(value.changed.terminal==="soft"));
  const marks=value.changed.moves.filter(m=>m.eligible[0]!==m.action);
  assert.deepEqual(value.prefixes.map(m=>m.tick),marks.map(m=>m.tick));
  assert.equal(await page.locator("#prefixDetail button[data-prefix]").count(),marks.length);
  if(marks.length){
    assert.equal(value.prefixes[0].terminal,value.once.terminal);
    assert.equal(value.prefixes.at(-1).terminal,value.changed.terminal);
    assert.equal(value.prefixes.reduce((t,x)=>t+x.difference,0),
      Number(value.changed.terminal==="soft")-Number(value.original.terminal==="soft"));
  }
  return value;
}
async function basic(page){
  await go(page);
  assert.equal(await page.locator("#fatal").isVisible(),false);
  assert.equal(await page.locator("#splitMap button").count(),36);
  assert.equal(await page.locator("#comparison").inputValue(),"live-peer");
  assert.equal(await page.locator("#table tbody tr").count(),6);
  assert.equal(await page.locator("#order").inputValue(),"201");
  assert.match(await page.locator("#answer").textContent(),/0\.1386/);
  await snap(page,"landing");
  const stableAddress=page.url();
  await page.keyboard.press("Tab");
  assert.equal(await page.locator(":focus").getAttribute("class"),"skip");
  await page.keyboard.press("Enter");
  assert.equal(await page.locator(":focus").getAttribute("id"),"lab");
  assert.equal(page.url(),stableAddress);
  const initial=await checkTrace(page);
  assert.equal(initial.arm,"live");
  assert.equal(await page.locator("#pairLine strong").textContent(),"两组都着陆 → 两组都失败");
  await action(page,"#pairLine button");
  const paired=await checkTrace(page);
  assert.equal(paired.arm,"peer");
  assert.equal(paired.seed,initial.seed);
  assert.deepEqual(paired.origin,initial.origin);
  assert.deepEqual(paired.paired,initial.paired);
  await action(page,"#pairLine button");
  assert.equal(page.url(),stableAddress);
  assert(initial.first>0);
  assert.notEqual(initial.original.terminal==="soft",initial.changed.terminal==="soft");
  await page.evaluate(()=>document.activeElement.blur());
  await snap(page,"comparison","#lab");
  await snap(page,"numbers","#numbers");
  await snap(page,"learning","#trajectory");
  await snap(page,"stress","#challenge");
  const ids=await page.locator("[id]").evaluateAll(nodes=>nodes.map(n=>n.id));
  assert.equal(ids.length,new Set(ids).size);
  assert.equal(await page.locator("html").getAttribute("lang"),"zh-CN");
  await page.locator("#jump").click();
  assert.equal(Number(await page.locator("#scrub").inputValue()),initial.first);
  await page.locator("#previous").click();
  assert.equal(Number(await page.locator("#scrub").inputValue()),initial.first-1);
  await page.locator("#next").click();
  await page.locator("#play").click();
  await page.waitForFunction(()=>Number(document.querySelector("#scrub").value)>=1);
  if(await page.locator("#play").getAttribute("title")==="暂停")await page.locator("#play").click();
  await page.locator("#scrub").focus();
  await page.keyboard.press("End");
  assert.equal(await page.locator("#next").isDisabled(),true);
  await page.keyboard.press("Home");
  assert.equal(await page.locator("#previous").isDisabled(),true);
  await action(page,"#once");
  assert.equal(coordinates(page.url()).once,"1");
  await page.locator("#prefixes > summary").click();
  const lastMark=initial.prefixes.at(-1).tick;
  await page.locator("#prefixDetail button[data-prefix]").last().click();
  assert.equal(await page.locator("#scrub").inputValue(),String(lastMark));
  assert.equal(coordinates(page.url()).once,"0");
  await page.locator("#prefixes > summary").click();
  await page.locator("#logbook > summary").click();
  await page.locator('#traces button[data-go="1"]').first().click();
  assert.equal(await page.locator("#scrub").inputValue(),"1");
  await page.locator("#logbook > summary").click();
  await action(page,'#forest [data-order="012"]');
  assert(await page.locator("#jump").isDisabled());
  assert.deepEqual((await checkTrace(page)).original,initial.original);
  batch();
  await action(page,"#SC");
  assert.equal(await page.locator("#splitMap button").count(),16);
  assert.equal(await page.locator("#origin option").count(),2);
  assert(!await page.locator("#trajectory").isVisible());
  await action(page,'#jumpCases [data-demo="SC"]');
  const pos=await checkTrace(page);
  assert.deepEqual(pos.origin,[15,-4,8]);
  assert.equal(pos.scope,"empty");
  assert.equal(pos.order,"102");
  assert.equal(pos.first,1);
  assert.equal(pos.original.moves[0].mask,0);
  assert.equal(pos.original.moves[0].action,0);
  assert.equal(pos.once.moves[0].action,1);
  assert.equal(pos.original.terminal,"soft");
  assert.notEqual(pos.once.terminal,"soft");
  assert.equal(pos.once.lost,1);
  assert.deepEqual(pos.minimum,[[1,1]]);
  assert(await page.locator("#once").isChecked());
  await snap(page,"single","#viewer");
  await action(page,"#map","089");
  assert.equal((await checkTrace(page)).arm,"live");
  await action(page,"#comparison","h14");
  assert.deepEqual((await checkTrace(page)).origin,[14,-4,8]);
  await action(page,"#origin","1");
  assert.equal((await checkTrace(page)).paired.metric,"h15");
  await action(page,"#origin","0");
  assert.equal((await checkTrace(page)).paired.metric,"h14");
  await action(page,"#splitMap button:first-of-type");
  assert.deepEqual((await checkTrace(page)).origin,[14,-4,8]);
  await action(page,"#comparison","firm");
  await action(page,"#origin","1");
  assert.equal((await checkTrace(page)).paired.metric,"firm");
  await action(page,"#SH");
  await action(page,"#teacher","peer");
  assert.equal(coordinates(page.url()).arm,"peer");
  await action(page,"#teacher","prior");
  assert.equal(coordinates(page.url()).cmp,"live-prior");
  await action(page,"#teacher","clock");
  assert.equal(coordinates(page.url()).cmp,"live-clock");
  await action(page,"#teacher","live");
  await action(page,"#map","1104");
  assert.equal(coordinates(page.url()).cmp,"joint-live");
  assert.equal((await checkTrace(page)).arm,"joint");
  await action(page,"#comparison","live-peer");
  await action(page,"#frame","0");
  const first=await checkTrace(page);
  for(const x of first.original.moves)assert.equal(x.mask,0);
  await action(page,"#bucket","1");
  assert.equal(await page.locator("#origin option").count(),107);
  await action(page,"#split","SH36");
  await action(page,"#frame","10");
  await checkTrace(page);
  await action(page,"#en");
  await page.evaluate(()=>scrollTo(0,0));
  await snap(page,"english");
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  assert.equal((await checkTrace(page)).steps,20000);
  const address=page.url();
  await page.reload();await ready(page);
  assert.equal(address,page.url());
  await page.locator("#zh").focus();await page.keyboard.press("Enter");await ready(page);
  assert.equal(await page.locator("html").getAttribute("lang"),"zh-CN");
  batch();
}

async function cases(page){
  await go(page);
  const link=page.locator("#flow .examples [data-case]").first();
  assert(await link.isVisible());
  await link.click();await ready(page);
  const two=await checkTrace(page);
  assert.equal(two.order,"102");assert.equal(two.minimum.length,2);
  assert.equal(two.prefixes[0].difference,0);
  assert.equal(two.prefixes[1].difference,-1);
  await page.locator("#prefixes > summary").click();
  await snap(page,"second","#prefixes");
  await page.locator("#prefixDetail [data-prefix]").nth(1).click();
  assert.equal(await page.locator("#scrub").inputValue(),String(two.prefixes[1].tick));
  await action(page,'#jumpCases [data-demo="home"]');
  const crossings=summary.individual["live-peer"][4].crossings;
  assert.equal(await page.locator("#studentLinks a").count(),Math.min(5,crossings.length));
  await page.locator("details:has(#students) > summary").click();
  for(const [i,x] of crossings.slice(0,5).entries()){
    await action(page,"#studentLinks a:nth-child("+(i+1)+")");
    const f=await checkTrace(page);
    const [a,b]=f.paired.rows;
    assert.equal(f.seed,x.seed);assert.equal(f.split,x.split);
    assert.equal(a.base.score-b.base.score,x.before);
    assert.equal(a.test.score-b.test.score,x.after);
    assert(Math.sign(x.before)*Math.sign(x.after)<0);
    if(!await page.locator("#paired[open]").count())await page.locator("#paired > summary").click();
    await action(page,"#pairedDetail [data-partner]");
    const g=await checkTrace(page);
    assert.notEqual(f.arm,g.arm);assert.deepEqual(f.origin,g.origin);
    assert.equal(g.seed,f.seed);assert.deepEqual(f.paired,g.paired);
  }
  batch();
  if(summary.history){
    const history=summary.history;
    assert.equal(history.post_hoc,true);
    assert.equal(await page.locator("#followup tbody tr").count(),6);
    assert.equal(await page.locator("#leadCurve circle[fill=none]").count(),history.crossings.length);
    await action(page,"#earlyStep");
    const choice=coordinates(page.url());
    assert.equal(choice.scope,"both");assert.equal(choice.order,"210");assert.equal(choice.frame,"3");
    assert.equal(await page.locator("#curveSeek").inputValue(),"3");
    await snap(page,"early","#followup");
    assert.equal(await page.locator("#followup a[data-case]").count(),Object.keys(history.examples).length);
    for(const [id,example] of Object.entries(history.examples)){
      await action(page,"#followup a[data-case]:nth-of-type("+(Object.keys(history.examples).indexOf(id)+1)+")");
      const f=await checkTrace(page);
      assert.equal(f.seed,example.seed);assert.equal(f.arm,example.arm);
      assert.deepEqual(f.origin,example.origin);assert.equal(f.order,"210");assert.equal(f.steps,6000);
      assert.equal(f.scope,"both");assert.equal(f.split,example.split);
      assert.notEqual(f.original.terminal==="soft",f.changed.terminal==="soft");
      if(id==="gain")assert.equal(f.changed.terminal,"soft");
      if(id==="loss")assert.equal(f.original.terminal,"soft");
      if(id==="later")assert.equal(f.once.terminal==="soft",f.original.terminal==="soft");
      assert(await page.locator("#caseDetail .warning").isVisible());
    }
    batch();
  }
  const first=JSON.parse(read("orders.json")).catalogue.examples;
  const seen=new Set();
  let sampled=0;
  for(const [k,link] of Object.entries(first)){
    const [panel,arm,scope,o,mask,tag]=k.split("-");
    const marker=[panel,arm,scope,mask,tag].join();
    if(seen.has(marker))continue;
    seen.add(marker);
    if((seen.size-1)%totalPieces!==piece-1)continue;
    sampled++;
    const hash=link.slice(link.indexOf("#"));
    await go(page,hash);
    const res=await checkTrace(page);
    const initial=res.original.terminal==="soft", final=res.changed.terminal==="soft";
    assert.equal(res.arm,arm);assert.equal(res.scope,scope);assert.equal(res.order,o);
    const event=res.original.moves[res.first-1];
    assert.equal(event.evidence,mask);
    if(tag==="gain")assert(!initial && final);
    if(tag==="loss")assert(initial && !final);
    if(tag==="later")assert(initial!==final && initial===(res.once.terminal==="soft"));
    if(tag==="cancelled")assert(initial===final && initial!==(res.once.terminal==="soft"));
    if(sampled%10===0){console.log("Examples",sampled);batch();}
  }
  assert(seen.size>=10);
  assert.equal(sampled,Math.floor((seen.size-piece)/totalPieces)+1);
  assert(sampled>0);
  console.log("Example types",sampled,"of",seen.size,"part",part);
}
async function playback(page){
  await go(page);
  await action(page,'#jumpCases [data-demo="SC"]');
  const trial=await checkTrace(page);
  assert.equal(trial.first,1);
  assert.equal(trial.original.moves.length,5);
  const end=Number(await page.locator("#scrub").getAttribute("max"));
  assert.equal(end,Math.max(trial.original.moves.length,trial.once.moves.length));
  await page.locator("#play").click();
  await page.waitForFunction(()=>document.querySelectorAll("#positions [data-vehicle]").length===2 &&
    Array.from(document.querySelectorAll("#positions [data-vehicle]")).every(el=>el.getAnimations().length>0));
  const motion=await page.evaluate(()=>Array.from(document.querySelectorAll("#positions [data-vehicle]"),
    g=>g.getAnimations().map(x=>x.effect.getTiming().easing)));
  assert.deepEqual(motion,[["linear"],["linear"]]);
  await page.locator("#play").click();
  await settle(page);
  assert.equal(await page.locator("#positions").evaluate(el=>el.getAnimations({subtree:true}).length),0);
  await page.locator("#scrub").focus();await page.keyboard.press("Home");
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.locator("#play").click();
  await page.waitForFunction(()=>Number(document.querySelector("#scrub").value)>0);
  assert.equal(await page.locator("#positions").evaluate(el=>el.getAnimations({subtree:true}).length),0);
  await page.locator("#play").click();
  await page.locator("#scrub").focus();await page.keyboard.press("End");
  const values=await page.locator("#gauges b").allTextContents();
  const expect=[trial.original,trial.once].flatMap(x=>{
    const m=x.moves.at(-1);
    return [...m.after,m.action].map(String);
  });
  assert.deepEqual(values,expect);
  assert.equal(await page.locator("#scrub").inputValue(),String(end));
  await page.emulateMedia({reducedMotion:"no-preference"});
  console.log("Paired linear motion, reduced motion, pause, controls and final state verified");
  batch();
}
async function matrix(page){
  await go(page);
  let n=0;
  for(const panel of ["SH","SC"]){
    await action(page,"#"+panel);
    const pressure=panel==="SC";
    const families=pressure?summary.analysis.pressure:summary.analysis.effects;
    for(const [family,detail] of Object.entries(families)){
      await action(page,"#comparison",family);
      for(const scope of ["empty","tie","both"]){
        await action(page,"#scope",scope);
        if(!pressure && scope!=="both"){
          const fewest=Math.min(...detail[scope].rows.map(r=>r.signs[0]));
          const response=await page.locator("#answer").textContent();
          assert(response.includes(fewest+"/36"));
          assert(!response.includes("均有支持"));
        }
        for(let i=0;i<6;i++){
          const eq=detail[scope].rows[i];
          const denom=pressure?96:summary.analysis.denominator;
          await action(page,`#forest button[data-order="${eq.order}"]`);
          const intervals=await page.locator("#table tr.chosen td").allTextContents();
          const val=x=>Number(x.replaceAll("−","-"));
          const nearly=(p,k)=>assert(Math.abs(val(p)-k*100/denom)<.00005001);
          nearly(intervals[2],eq.delta);
          if(eq.interval){
            const ab=intervals[3].replace(/[\[\]]/g,"").split(", ");
            for(let q=0;q<2;q++)nearly(ab[q],eq.interval[q]);
          }
          const wins=intervals.at(-1).split(" / ").map(Number);
          assert.deepEqual(wins,eq.signs);
          assert.equal(await page.locator("#forest button[aria-pressed=true]").count(),1);
          const observed=await page.locator("#splitMap b").allTextContents();
          assert.equal(observed.length,pressure?16:36);
          for(let q=0;q<observed.length;q++){
            assert(Math.abs(val(observed[q])-eq.split[q]*100*observed.length/denom)<.0005001);
          }
          n++;
        }
        batch();
      }
      console.log("Verified chart",panel,family,n);
    }
  }
  assert.equal(n,144);
}
async function interactions(page){
  const bytes=read("orders_cases.csv");
  assert.equal(sha(bytes),reportIndex.outputs["orders_cases.csv"].sha256);
  const [head,...records]=bytes.toString("utf8").trimEnd().split("\n");
  const header=head.replace(/^\uFEFF/,"").split(",");
  assert.equal(records.length,22774);
  const events=new Map();
  for(const [i,row] of records.entries()){
    if(i%1024===0)guard();
    if(!row.startsWith("SH"))continue;
    const parts=row.split(",");
    assert.equal(parts.length,header.length);
    const read=k=>parts[header.indexOf(k)];
    const key=["split","arm","seed","bucket","index0","order"].map(read).join("/");
    if(!events.has(key))events.set(key,{empty:0,tie:0,both:0,bucket:Number(read("bucket")),arm:read("arm"),order:read("order")});
    events.get(key)[read("scope")]=Number(read("changed")==="soft")-Number(read("original")==="soft");
  }
  await go(page);
  let checked=0,links=0;
  for(const [cmp,data] of Object.entries(summary.analysis.effects)){
    const [a,b]=cmp.split("-");
    await action(page,"#comparison",cmp);
    for(const row of data.both.rows){
      await action(page,"#order",row.order);
      const cases=new Map();
      let total=0;
      for(const [key,x] of events){
        if((x.arm!==a && x.arm!==b)||x.order!==row.order)continue;
        const c=x.both-x.empty-x.tie;
        if(!c)continue;
        const weight=summary.analysis.denominator/(36*20*5*[107,89,71,53,35][x.bucket-1]);
        assert(Number.isSafeInteger(weight));
        total+=c*weight*(x.arm===a?1:-1);
        cases.set(key,x);
      }
      assert.equal(total,row.interaction);
      assert.equal(await page.locator("#interactionCases").getAttribute("data-count"),String(cases.size));
      checked++;
      if(!cases.size)continue;
      await action(page,"#interactionCases summary");
      const rows=page.locator("#interactionCases tbody tr");
      const counts=await rows.locator("td:nth-child(6)").allTextContents();
      assert.equal(counts.reduce((n,x)=>n+Number(x),0),cases.size);
      const refs=await rows.locator("a").evaluateAll(as=>as.map(x=>x.href));
      assert.equal(refs.length,3*counts.length);
      for(const ref of refs){
        const q=coordinates(ref);
        const item=cases.get([q.split,q.arm,q.seed,q.b,q.i,q.order].join("/"));
        assert(item && q.cmp===cmp && q.frame==="20");
        assert(["empty","tie","both"].includes(q.scope));
        links++;
      }
      if(cmp==="live-peer" && row.order==="201"){
        assert.equal(cases.size,1);
        await snap(page,"interaction","#interactionCases");
        for(const [j,scope] of ["empty","tie","both"].entries()){
          if(j)await action(page,"#interactionCases summary");
          await rows.locator("a").nth(j).click();
          await ready(page);
          const flight=await checkTrace(page);
          assert.equal(flight.seed,6269598473);
          assert.equal(flight.split,"SH04");
          assert.equal(flight.arm,"peer");
          assert.equal(flight.scope,scope);
          assert.equal(flight.first,j===0?2:1);
          assert.equal(flight.changed.lost,flight.first);
          assert.equal(flight.original.terminal,"soft");
          assert.equal(flight.changed.terminal,"crash");
          assert(await page.locator("#caseOutcomes").evaluate(el=>el.open));
        }
      }
      batch();
    }
  }
  assert.equal(checked,24);
  console.log(checked,"interaction totals,",links,"case addresses and three overlapping SH04 interventions agree");
}
async function synchronized(page){
  await page.setViewportSize({width:1440,height:1010});
  await go(page);
  const {analysis:A,randomness:{synchronized:data}}=summary;
  const details=page.locator("#sharedTicks");
  await page.locator("#sharedTicks > summary").click();
  const value=x=>Number(x.replace("−","-"));
  let total=0,nexamples=0;
  const status=async p=>{
    await page.waitForFunction(()=>document.getElementById("syncTrace").dataset.caseStatus);
    assert.equal(await page.locator("#syncTrace").getAttribute("data-case-status"),p);
  };
  for(const label of ["live-peer","live-clock","live-prior","joint-live"]){
    await action(page,"#comparison",label);
    const address=page.url();
    assert(await details.isVisible());
    const {columns,index,examples}=data.comparisons[label];
    const all=await details.evaluate(root=>{
      const visited=[];
      for(const z of root.querySelectorAll("[data-third]")){
        z.click();
        const marked=root.querySelectorAll("[data-grid].constant");
        if(marked.length!==1 || Number(marked[0].dataset.grid)!==Number(z.dataset.third)*7 ||
           !marked[0].getAttribute("aria-label").includes("三步同序"))
          throw new Error("Missing whole-order marker");
        for(const b of root.querySelectorAll("[data-grid]")){
          b.click();
          visited.push([Number(root.dataset.at),z.getAttribute("aria-pressed"),b.getAttribute("aria-pressed"),
            b.textContent,...Array.from(root.querySelectorAll("#syncScore strong"),el=>el.textContent)]);
        }
      }
      return visited;
    });
    assert.equal(all.length,216);
    assert.equal(new Set(all.map(x=>x[0])).size,216);
    const nums=index.map(j=>columns[j].reduce((x,y)=>x+y));
    for(const [i,z,cell,rounded,word,gap,wins] of all){
      assert.equal(z,"true");assert.equal(cell,"true");
      const values=columns[index[i]];
      const expected=[1,0,-1].map(s=>values.filter(v=>Math.sign(v)===s).length);
      const actual=nums[i]*100/A.denominator;
      assert(Math.abs(value(rounded)-actual)<.000005001);
      assert(Math.abs(value(gap)-actual)<.000000501);
      assert.equal(wins,expected.join(" / "));
      assert.equal(word,[Math.floor(i/36),Math.floor(i/6)%6,i%6].map(j=>labels[j]).join(" · "));
      if(!(i%43)){
        const baseline=A.effects[label].both.rows[i/43];
        assert.deepEqual(values,baseline.split);
        assert.equal(nums[i],baseline.delta);
      }
      total++;
    }
    for(const [j,v] of [Math.min(...nums),Math.max(...nums)].entries()){
      await details.locator("[data-schedule]").nth(j).click();
      assert.equal(Number(await details.getAttribute("data-at")),nums.indexOf(v));
    }
    assert.equal(await details.locator("[data-shared-example]").count(),examples.length);
    const thirdCases=details.locator("[data-third-case]");
    assert.equal(await thirdCases.count(),label==="live-peer"?4:0);
    if(label==="live-peer")for(const [i,r] of data.third.entries()){
      const outcomes=[];
      for(const [j,key] of [r.first,r.second].entries()){
        const btn=thirdCases.nth(i*2+j);
        await btn.click();
        await page.waitForFunction(()=>document.getElementById("syncTrace").dataset.caseStatus);
        const result=await details.locator("#syncTrace").getAttribute("data-case-status");
        assert.match(result,/^[01]{2}$/);
        assert.equal(Number(result[1]),r.hits[j]);
        assert.equal(Number(await details.getAttribute("data-at")),key);
        assert.equal(await btn.getAttribute("aria-pressed"),"true");
        assert((await details.locator("#syncTrace").innerText()).includes(String(r.seed)));
        const moves=await details.locator(".syncPaths table").last().evaluate(table=>
          Array.from(table.tBodies[0].rows).slice(0,3).map(row=>Array.from(row.cells,c=>c.textContent)));
        outcomes.push(moves);
      }
      assert.deepEqual(outcomes[0].slice(0,2),outcomes[1].slice(0,2));
      assert.deepEqual(outcomes[0][2].slice(2,5),outcomes[1][2].slice(2,5));
      assert.notEqual(outcomes[0][2][5],outcomes[1][2][5]);
      batch();
    }
    for(const [j,r] of examples.entries()){
      await details.locator("[data-shared-example]").nth(j).click();
      await status(r.pair.join(""));
      assert.equal(Number(await details.getAttribute("data-at")),r.at);
      const traces=details.locator(".syncPaths table");
      assert.equal(await traces.count(),2);
      assert((await details.locator("#syncTrace").innerText()).includes(String(r.seed)));
      assert.equal(await details.locator(".unreachable").count(),1);
      assert.equal(await details.locator(".unreachable th").innerText(),"2");
      const masks=await traces.evaluateAll(nodes=>nodes.map(table=>
        Array.from(table.tBodies[0].rows).slice(0,2).map(row=>[row.cells[1].textContent,
          Number(row.cells[3].textContent.split(" · ")[1]),Number(row.cells[5].textContent)])));
      if(r.seed===5780589582){
        assert.deepEqual(masks,[[["102",0,1],["201",7,2]],[["102",0,1],["201",3,0]]]);
        assert.equal(r.mass,"1/18");
        await snap(page,"shared","#sharedTicks");
      }else if(r.seed===5949277143){
        assert.deepEqual(masks,[[["012",7,0],["201",1,0]],[["012",7,0],["201",7,2]]]);
        assert.equal(r.mass,"1/9");
      }else{
        assert.equal(label,"live-prior");
        assert.deepEqual(masks.map(x=>x[1]),[["102",1,0],["102",7,1]]);
        assert.equal(r.mass,"2/9");
      }
      // The all-012 diagonal must return these four examples to a paired success.
      await details.locator('[data-third="0"]').click();
      await details.locator('[data-grid="0"]').click();
      await status("11");
      nexamples++;
      batch();
    }
    assert.equal(page.url(),address);
    batch();
  }
  assert.equal(total,864);assert.equal(nexamples,4);
  await action(page,"#comparison","live-peer");
  await page.setViewportSize({width:360,height:820});
  await action(page,"#en");
  await details.locator("[data-shared-example]").first().click();
  assert.match(await details.locator("[data-grid].constant").getAttribute("aria-label"),/same order/);
  await status("01");
  assert(await details.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
  const readable=async()=>await details.evaluate(root=>{
    const grid=root.querySelector("#syncGrid"),cell=grid.querySelector('[aria-pressed="true"]').getBoundingClientRect();
    const header=grid.querySelector("tbody th").getBoundingClientRect();
    return cell.left>=header.right-1 && cell.right<=grid.getBoundingClientRect().right+1 &&
      [...root.querySelectorAll(".syncPaths .scroll")].every(x=>x.scrollWidth<=x.clientWidth+1) &&
      new Set([...root.querySelectorAll("[data-third]")].map(x=>x.offsetTop)).size===1;
  });
  assert(await readable(),"Selected column and actions must be visible at 360 px");
  await details.locator("[data-third-case]").last().click();
  await page.waitForFunction(()=>document.getElementById("syncTrace").dataset.caseStatus);
  assert.match(await details.locator("#syncTrace").getAttribute("data-case-status"),/^[01]0$/);
  assert(await readable(),"Third-step example on narrow view");
  await snap(page,"third-small","#sharedTicks");
  await details.locator("[data-shared-example]").first().click();
  await status("01");
  assert(!(await details.innerText()).match(/[\u3400-\u9fff]/));
  await snap(page,"shared-small","#sharedTicks");
  await page.setViewportSize({width:320,height:700});
  for(const j of [0,1]){
    await details.locator("[data-schedule]").nth(j).click();
    await page.waitForFunction(()=>document.getElementById("syncTrace").dataset.caseStatus);
    assert.match(await details.locator("#syncTrace").getAttribute("data-case-status"),/^[01]{2}$/);
    assert(await readable(),"Selected column and actions must be visible at 320 px");
  }
  await details.locator("[data-shared-example]").first().click();
  await status("01");
  await action(page,"#scope","empty");
  assert(!await details.isVisible());
  await action(page,"#scope","both");
  assert(await details.isVisible());await status("01");
  await action(page,"#SC");
  assert(!await details.isVisible());
  await page.setViewportSize({width:1440,height:900});
  console.log("Verified 864 synchronized combinations, four new paired outcomes and both languages");
}
async function mixtures(page){
  await go(page);
  const A=summary.analysis;
  const details=page.locator("#deployment");
  await page.locator("#deployment > summary").click();
  let n=0,k=0;
  const ledger=[];
  for(const family of ["live-peer","live-clock","live-prior","joint-live"]){
    await action(page,"#comparison",family);
    const rows=A.effects[family].both.rows,a=rows[0];
    await action(page,"#order","012");
    assert(!await details.isVisible());
    for(const b of rows.slice(1)){
      await action(page,"#order",b.order);
      const address=page.url();
      assert(await details.isVisible());
      const samples=await details.evaluate(el=>{
        const out=[],range=el.querySelector("#mixSeek");
        const get=()=>out.push({ratio:el.dataset.fraction,
          stats:[...el.querySelectorAll("#mixStats dd")].map(x=>x.innerText),
          pressed:[...el.querySelectorAll(".mixKeys [aria-pressed=true]")].map(x=>x.innerText),
          changes:el.querySelector("#mixChanges").innerText});
        el.querySelector("#mixZero").click();get();
        el.querySelector("#mixFull").click();get();
        range.value="3217";range.dispatchEvent(new Event("input"));get();
        for(const node of el.querySelectorAll("[data-knot]")){node.click();get();}
        return out;
      });
      const expected=new Set();
      for(let i=-1;i<36;i++){
        const lo=i<0?a.delta:a.split[i],hi=i<0?b.delta:b.split[i];
        if(lo===hi || (lo>0 && hi>0) || (lo<0 && hi<0))continue;
        const gcd=(x,y)=>y?gcd(y,x%y):x,g=gcd(Math.abs(lo),Math.abs(hi));
        expected.add(Math.abs(lo/g)+"/"+Math.abs((lo-hi)/g));
      }
      assert.deepEqual(new Set(samples.slice(3).map(q=>q.ratio)),expected);
      assert.equal(samples.length,expected.size+3);
      assert.deepEqual(samples.slice(0,3).map(q=>q.ratio),["0/1","1/1","3217/10000"]);
      const val=x=>Number(x.replace("−","-"));
      for(const [i,q] of samples.entries()){
        const [u,v]=q.ratio.split("/").map(BigInt);
        const blend=(x,y)=>v*BigInt(x)+u*(BigInt(y)-BigInt(x));
        const signs=a.split.map((x,j)=>blend(x,b.split[j]));
        const wins=signs.filter(x=>x>0n).length,ties=signs.filter(x=>x===0n).length;
        const total=signs.reduce((x,y)=>x+y,0n);
        const asPP=x=>Number(x)*100/Number(v)/A.denominator;
        assert(Math.abs(val(q.stats[0])-asPP(total))<=.000000501);
        const ends=q.stats[1].split(" … ").map(val);
        for(let t=0;t<2;t++)assert(Math.abs(ends[t]-asPP(blend(a.interval[t],b.interval[t])))<=.00000501);
        assert(Math.abs(val(q.stats[2])-Number(blend(a.signs[0],b.signs[0]))/Number(v))<=.000501);
        assert.equal(q.stats[3],[wins,ties,36-wins-ties].join(" / "));
        for(let j=0;j<36;j++){
          assert.equal(q.changes.includes(A.sh[j]),Math.sign(a.split[j])!==Math.sign(Number(signs[j])));
        }
        if(i>=3){
          assert.equal(q.pressed.length,1);
          const zero=signs.flatMap((x,j)=>x===0n && a.split[j]!==b.split[j]?[j]:[]);
          if(!total && a.delta!==b.delta)zero.push(36);
          assert(zero.length);
          ledger.push([family,b.order,Number(u),Number(v),[wins,ties,36-wins-ties],zero]);
          k++;
        }
        n++;
      }
      assert.equal(page.url(),address);
      batch();
    }
  }
  await action(page,"#order","102");
  const target=page.locator("#deployment [data-knot]").filter({hasText:"总体"});
  await target.click();
  assert.equal(await page.locator("#mixStats dd").first().innerText(),"0.000000");
  const exact=await details.getAttribute("data-fraction");
  await snap(page,"mixture","#deployment");
  await action(page,"#en");
  assert.equal(await details.getAttribute("data-fraction"),exact);
  assert((await details.innerText()).includes("Mean"));
  await page.setViewportSize({width:360,height:820});
  assert(await details.evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await snap(page,"mix-small","#deployment");
  await page.setViewportSize({width:1440,height:900});
  await page.locator("#mixSeek").focus();await page.keyboard.press("Home");
  assert.equal(await details.getAttribute("data-fraction"),"0/10000");
  await action(page,"#scope","tie");
  assert(!await details.isVisible());
  await action(page,"#SC");
  assert(!await details.isVisible());
  console.log("Deployment checks",n,"exact cuts",k,"sha256",sha(JSON.stringify(ledger)));
}
async function timeline(page){
  const times=summary.fresh_history;
  assert(times?.post_hoc && times.contrast==="live-peer" && times.positions===255600);
  assert.equal(times.rows.length,23);
  await go(page);
  await page.locator("#freshAll > summary").click();
  assert.equal(await page.locator("#freshTable tbody tr").count(),23);
  const read=x=>Number(x.replace("−","-").replaceAll(",","").replace("%",""));
  function match(value,exact){
    const [a,b=1]=exact.split("/").map(Number);
    assert(Math.abs(read(value)-100*a/b)<=.00005001);
  }
  async function compare(row,part){
    const items=await row.locator("td").allTextContents();
    for(const [j,k] of ["base","whole","fresh"].entries())match(items[j],part[k]);
    assert.equal(items[3],part.fresh_signs.join(" / "));
    if(items.length===8){
      assert.deepEqual(items.slice(4).map(read),
          ["live","peer"].flatMap(key=>[part[key].recoverable,part[key].vulnerable]));
    }
  }
  for(const [i,part] of times.rows.entries()){
    guard();
    await compare(page.locator("#freshTable tbody tr").nth(i),part);
    if(i>20)continue;
    await action(page,"#frame",String(i));
    await compare(page.locator("#freshPoint table").first().locator("tbody tr").first(),part);
    await compare(page.locator("#freshPoint table").first().locator("tbody tr").last(),times.area);
    const at=page.locator("#freshPoint table").last().locator("tbody tr");
    for(const [j,k] of ["live","peer"].entries()){
      const v=await at.nth(j).locator("td").allTextContents();
      match(v[0],part[k].fresh);
      assert.deepEqual(v.slice(1).map(read),[part[k].recoverable,part[k].vulnerable]);
    }
    assert.equal(await page.locator("#curveSeek").inputValue(),String(i));
    assert.equal(await page.locator("#freshTable tr.chosen th").innerText(),(i*2000).toLocaleString("en-US"));
    if(i===3)await snap(page,"fresh","#freshPoint");
    if(i%4===0)batch();
  }
  await action(page,"#en");
  await compare(page.locator("#freshTable tr.chosen"),times.rows[20]);
  await action(page,"#lastRescue");
  assert.equal(await page.locator("#frame").inputValue(),"7");
  await compare(page.locator("#freshTable tr.chosen"),times.rows[7]);
  const lastCases=["live","peer"].flatMap(k=>times.rescues.filter(x=>x.arm===k));
  assert.equal(lastCases.length,8);
  for(const [j,r] of lastCases.entries()){
    await action(page,"#rescueCases > summary");
    const choices=page.locator("#rescueCases a[data-case]");
    assert.equal(await choices.count(),lastCases.length);
    assert.equal(new Set(await choices.allTextContents()).size,lastCases.length);
    const text=(await choices.nth(j).innerText()).replaceAll("−","-");
    assert(text.includes("B"+r.bucket) && text.includes(r.origin.join(", ")),"missing recovery locator");
    if(!j)await snap(page,"recoveries","#freshPoint");
    await choices.nth(j).click();
    await ready(page);
    const flight=await checkTrace(page);
    for(const k of ["split","arm","seed","bucket","index","origin"])assert.deepEqual(flight[k],r[k],k);
    assert.equal(flight.steps,2000*r.frame);
    assert.equal(flight.order,r.hits[0]||"012");
    assert.deepEqual(flight.outcomes.filter(x=>x.both==="soft").map(x=>x.order),r.hits);
    assert.notEqual(flight.original.terminal,"soft");
    assert.equal(flight.uniform.freshNumerator,r.units);
    assert(flight.uniform.opposite.length>0 && BigInt(r.units)>0n);
    batch();
  }
  await action(page,"#comparison","live-prior");
  assert(!await page.locator("#freshStudy").isVisible());
  await action(page,"#SC");
  assert(!await page.locator("#freshStudy").isVisible());
  console.log("All 21 fresh checkpoints, two reserve shifts, time integration and",lastCases.length,"recoveries agree");
}
async function responsive(page){
  await go(page);
  for(const lang of ["zh","en"]){
    await action(page,"#"+lang);
    for(const width of [1366,320,375,390,480,720,768,980,1024,1140,1440,1920]){
      await page.setViewportSize({width,height:width<600?844:900});
      await page.evaluate(()=>scrollTo(0,0));
      await settle(page);
      const findings=await page.evaluate(()=>{
        const issues=[];
        const visible=e=>e.getClientRects().length!==0;
        if(document.querySelector("#answer b").getClientRects().length!==1)issues.push(["broken lead"]);
        if(document.documentElement.scrollWidth>innerWidth+1)issues.push(["page",document.documentElement.scrollWidth]);
        for(const el of document.querySelectorAll("button,a,input,select,summary")){
          if(!visible(el) || el.closest(".scroll,.curveChart,.skip"))continue;
          const r=el.getBoundingClientRect();
          if(r.right>innerWidth+1 || r.left<-1 || r.width<10 || r.height<10)issues.push([el.id||el.textContent.trim().slice(0,25),r.left,r.width]);
        }
        const sky=document.getElementById("sky").getBoundingClientRect();
        for(const el of document.querySelectorAll("#positions use")){
          const r=el.getBoundingClientRect();
          if(r.left<sky.left||r.right>sky.right||r.top<sky.top||r.bottom>sky.bottom)issues.push(["ship bound"]);
        }
        const labels=document.querySelectorAll("#metricSummary>div");
        for(let k=1;k<labels.length;k++){
          const prev=labels[k-1].getBoundingClientRect(), now=labels[k].getBoundingClientRect();
          if(prev.right>now.left+1 && prev.bottom>now.top+1)issues.push(["overlap",k]);
        }
        return issues;
      });
      if([390,768,1440].includes(width)){
        await snap(page,lang+"-"+width);
        if(width===390)await snap(page,lang+"-phone","#lab");
      }
      assert.deepEqual(findings,[],lang+" "+width+" "+JSON.stringify(findings));
      batch();
    }
  }
  console.log("24 viewports and languages");
}
async function language(page) {
  await go(page,"?lang=en");
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  await go(page,"#lang=en");
  for(const caseName of ["home","SC"]){
    await action(page,'#jumpCases [data-demo="'+caseName+'"]');
    // Loading another example rebuilds its nested panels.
    await page.evaluate(()=>{for(const d of document.querySelectorAll("details"))d.open=true;});
    await settle(page);
    assert.equal(await page.locator("details:not([open])").count(),0);
    assert.equal(await page.locator("html").getAttribute("lang"),"en");
    // The button for switching back to Chinese always names that language in Chinese.
    assert.equal(await page.locator("#zh").innerText(),"中文");
    assert.equal(await page.locator("#zh").getAttribute("lang"),"zh-CN");
    const remaining=await page.evaluate(()=>document.body.innerText.match(/[\u3400-\u9fff]+/g));
    assert.deepEqual(remaining,["中文"]);
    const issues=await page.evaluate(()=>{
      const missing=[];
      for(const el of document.querySelectorAll("[aria-label],[aria-valuetext]")){
        if(!el.getClientRects().length)continue;
        for(const attr of ["aria-label","aria-valuetext"]){
          const text=el.getAttribute(attr)||"";
          if(/[\u3400-\u9fff]/.test(text))missing.push([el.id||el.tagName,attr,text]);
        }
      }
      for(const el of document.querySelectorAll("button,a,input,select")){
        if(!el.getClientRects().length)continue;
        const labels=Array.from(el.labels||[],x=>x.innerText.trim()).filter(Boolean);
        const own=el.matches("button,a")?el.innerText.trim():"";
        const explicit=(el.getAttribute("aria-label")||"").trim();
        if(!labels.length&&!explicit&&!own)missing.push([el.id||el.tagName,el.outerHTML.slice(0,160)]);
      }
      return missing;
    });
    assert.deepEqual(issues,[]);
    for(const role of ["button","link","slider","checkbox","combobox"]){
      const unnamed=page.getByRole(role,{name:"",exact:true});
      assert.equal(await unnamed.count(),0,"unnamed "+role+" in "+caseName);
    }
    if(caseName==="home")assert.equal(await page.getByRole("slider",{name:/Chance of using/}).count(),1);
    assert.equal(await page.getByRole("slider",{name:"Flight time",exact:true}).count(),1);
    await page.locator("#en").focus();
    for(let i=0;i<12;i++){
      await page.keyboard.press("Tab");
      assert(await page.evaluate(()=>document.activeElement!==document.body));
    }
    batch();
  }
  await action(page,"#zh");
  assert.equal(await page.getByRole("slider",{name:"飞行进度",exact:true}).count(),1);
  assert.match(await page.locator("#scrub").getAttribute("aria-valuetext"),/^第 \d+ 步/);
  console.log("Language completeness, keyboard navigation and control labels");
}
async function downloads(page){
  await go(page);
  const links=await page.locator("#files a[download]").all();
  assert.equal(links.length,10);
  const loc=page.url();
  const exported=[];
  for(const link of links){
    guard();
    const href=await link.getAttribute("href");
    console.log("Checking download",href);
    const [name,data]=await save(page,'#files [href="'+href+'"]');
    assert.equal(name,href);assert.equal(sha(data),sha(read(name)));
    assert.equal(data.length,reportIndex.outputs[name].bytes);
    assert.equal(sha(data),reportIndex.outputs[name].sha256);
    assert.equal(page.url(),loc);
    const status=await page.locator("#saveNote").textContent();
    assert(status.includes(name)&&status.includes(String(data.length)));
    exported.push(name);
    batch();
  }
  assert.deepEqual(exported.sort(),Object.keys(reportIndex.outputs).filter(n=>n!=="orders.html").sort());
  const [index]=await Promise.all([page.context().waitForEvent("page"),page.locator("#checksums").click()]);
  try{
    await index.waitForLoadState("load");
    assert.equal(index.url(),pathToFileURL(path.join(report,"orders_index.json")).href);
    const contents=await index.locator("pre").first().textContent({timeout:7000});
    assert.deepEqual(JSON.parse(contents),reportIndex);
  }finally{await index.close();}
  assert.equal(page.url(),loc);
  batch();
  if(!flag("preview")){
    for(const href of await page.locator("a:not([download])").evaluateAll(nodes=>nodes.map(x=>x.getAttribute("href")))){
      if(!href || href.startsWith("#"))continue;
      const target=path.resolve(report,href.split("#")[0]);
      assert(target.startsWith(root+path.sep)&&fs.existsSync(target),"broken link "+href);
    }
  }
  let unexpected=0;
  const reject=()=>unexpected++;
  page.on("download",reject);
  for(const field of ["sha256","bytes","deflate"]){
    await page.evaluate(field=>{
      const el=document.getElementById("attachments"),data=JSON.parse(el.textContent);
      const p=data["orders.json"];
      p[field]=field==="bytes"?p.bytes-1:field==="sha256"?"0".repeat(64):"%%%";
      el.textContent=JSON.stringify(data);
    },field);
    await page.locator('#files [href="orders.json"]').click();
    await page.locator("#saveNote").filter({hasText:"已停止导出"}).waitFor();
    assert.equal(page.url(),loc);
    assert.equal(unexpected,0);
    batch();
    await page.reload();await ready(page);
  }
  page.off("download",reject);
  console.log("Downloaded bytes agree with",links.length,"embedded files, checksum window and three invalid payloads checked");
}
async function guide(page){
  const guide=fs.readFileSync(path.join(root,"docs","orders-guide.zh-CN.md"),"utf8");
  const refs=[...guide.matchAll(/\]\(\.\.\/report\/orders\.html(#[^)]+)\)/g)].map(x=>x[1]);
  assert(new Set(refs).size>=3);
  const covered=new Set(),checkedLengths=new Set(),masks19=new Set(),tieCases=new Set();
  const earlyPlans=new Map([
    ["5696161972/2/84/102",[2,1,1]],["6286436179/4/3/102",[3,1,-1]],
    ["6103697480/1/7/210",[4,2,-1]],["6103697480/1/8/201",[5,2,-1]]
  ]);
  for(const ref of refs) {
    // Open from a fresh document, exercising initial navigation as well as hash changes.
    await page.goto("about:blank");
    await go(page,ref);
    const file=await checkTrace(page), args=Object.fromEntries(new URLSearchParams(ref.slice(1)));
    for(const key of ["split","arm","scope","order","seed"])
      assert.equal(String(file[key]),args[key]);
    assert.equal(file.bucket,Number(args.b));assert.equal(file.index,Number(args.i));
    assert.equal(file.steps,2000*Number(args.frame));
      if(file.split==="SH19" && file.arm==="joint" && file.index===32 && file.order==="102"){
        assert.deepEqual(file.origin,[15,-4,8]);
        assert.equal(file.first,1);
        assert.equal(file.changed.lost,1);
        const mask=file.original.moves[0].mask;
        assert.equal(mask,({5930455091:7,5669429889:0})[file.seed]);
        assert.equal(file.original.moves[0].action,0);
        assert.equal(file.changed.moves[0].action,1);
        assert.deepEqual(file.paired.rows.map(r=>r.arm),["joint","live"]);
        assert.deepEqual(file.paired.rows.map(r=>r.base.current),["soft","soft"]);
        assert.deepEqual(file.paired.rows.map(r=>r.test.current),["crash","soft"]);
        masks19.add(mask);
      }
      if(file.split==="SH29" && file.seed===5830958612 && file.order==="201"){
        assert.deepEqual(file.origin,[2,1,2]);
        assert.equal(file.changed.moves[0].mask,5);
        assert.deepEqual(file.changed.moves[0].eligible,[0,2]);
        assert.equal(file.original.terminal,"soft");
        assert.equal(file.changed.lost,1);
        assert.equal(file.once.lost,1);
        assert.deepEqual(file.minimum,[[1,2]]);
        tieCases.add("SH29");
      }
      if(file.split==="SH28" && file.seed===5959703216 && file.order==="102"){
        assert.deepEqual(file.origin,[3,1,3]);
        assert.equal(file.changed.lost,2);
        assert.equal(file.once.terminal,"soft");
        assert.equal(file.changed.moves[0].evidence,"tie");
        assert.equal(file.changed.moves[1].evidence,"tie");
        assert.equal(file.changed.moves.map(x=>x.action).join(""),"110001");
        assert.deepEqual(file.minimum,[[1,1],[2,1]]);
        tieCases.add("SH28");
      }
    if(file.split==="SH04" && file.seed===5888858693 && file.steps===40000 && file.order==="102"){
      assert.deepEqual(file.origin,[9,1,4]);
      assert.equal(file.first,1);
      assert.equal(file.original.moves[0].mask,file.arm==="live"?0:7);
      assert.deepEqual(file.paired.rows.map(r=>r.arm),["live","peer"]);
      assert.deepEqual(file.paired.rows.map(r=>r.base.current),["soft","soft"]);
      assert.deepEqual(file.paired.rows.map(r=>r.test.current),
        {empty:["crash","soft"],tie:["soft","crash"],both:["crash","crash"]}[file.scope]);
    }
      if(file.split==="SH01" && file.seed===5795890509 && file.steps===40000 && file.order==="201"){
        assert.deepEqual(file.origin,[4,1,3]);
        assert.equal(file.original.terminal,"soft");
        if(file.arm==="live"){
          assert.deepEqual(file.minimum,[[1,2]]);
          assert.equal(file.first,1);
          assert.equal(file.changed.terminal,"crash");
          assert.equal(file.once.terminal,"crash");
        }else assert.equal(file.changed.terminal,"soft");
      }
    const spec=earlyPlans.get([file.seed,file.bucket,file.index,file.order].join("/"));
    if(spec && file.steps===6000){
      const [k,thrust,sign]=spec;
      assert.deepEqual(file.minimum,Array.from({length:k},(_,j)=>[j+1,thrust]));
      assert.equal(file.prefixes.findIndex(m=>m.difference!==0),k-1);
      assert.equal(file.prefixes[k-1].difference,sign);
      checkedLengths.add(k);
      if(k===5){
        await page.locator("#prefixes > summary").click();
        await snap(page,"five","#prefixes");
      }
    }
    for(const [tag,example] of Object.entries(summary.history.examples)){
      if(file.seed!==example.seed || file.arm!==example.arm || file.steps!==6000 ||
         file.split!==example.split || file.bucket!==example.bucket || file.index!==example.index)continue;
      assert.deepEqual(file.origin,example.origin);
      assert(file.first>0);
      assert.notEqual(file.original.terminal==="soft",file.changed.terminal==="soft");
      if(tag==="gain")assert.equal(file.changed.terminal,"soft");
      if(tag==="loss")assert.equal(file.original.terminal,"soft");
      if(tag==="later")assert.equal(file.once.terminal==="soft",file.original.terminal==="soft");
      covered.add(tag);
    }
    batch();
  }
  assert.deepEqual([...covered].sort(),Object.keys(summary.history.examples).sort());
  assert.deepEqual([...checkedLengths].sort(),[2,3,4,5]);
  assert.deepEqual([...masks19].sort(),[0,7]);
  assert.deepEqual([...tieCases].sort(),["SH28","SH29"]);
  await action(page,"#caseOutcomes > summary");
  const initial=await checkTrace(page);
  for(const row of initial.outcomes){
    for(const key of ["empty","tie","both"]){
      const pick=`#outcomeGrid button[data-priority="${row.order}"][data-cell="${key}"]`;
      await action(page,pick);
      const flight=await checkTrace(page);
      assert.deepEqual(flight.outcomes,initial.outcomes);
      assert.deepEqual(flight.origin,initial.origin);
      assert.equal(flight.seed,initial.seed);assert.equal(flight.arm,initial.arm);
      assert.equal(flight.order,row.order);assert.equal(flight.scope,key);
      assert.equal(flight.changed.terminal,row[key]);
      assert.equal(await page.locator(pick).getAttribute("aria-pressed"),"true");
      assert.equal(await page.locator('#outcomeGrid button[aria-pressed="true"]').count(),1);
    }
    batch();
  }
  // Dispatch changes in one JS task. The preceding policy must disappear while the
  // next packet is still authenticating, and only the final selection may be saved.
  await go(page,"?lang=en");
  const last=await page.evaluate(()=>{
    const change=split=>{
      const node=document.querySelector("#split");
      node.value=split;
      node.dispatchEvent(new Event("change",{bubbles:true}));
    };
    const current=document.querySelector("#split").value;
    const targets=[...document.querySelector("#split").options].map(x=>x.value).filter(x=>x!==current);
    for(const value of targets.slice(-5)) {
      change(value);
      if(document.querySelector("#viewer").getAttribute("aria-busy")!=="true" ||
         document.querySelector("#positions use,#traces table") ||
         !document.querySelector("#download").disabled || !document.querySelector("#play").disabled ||
         document.querySelector("#out0").textContent || document.querySelector("#out1").textContent)
        throw Error("stale flight shown during selection");
    }
    return targets.at(-1);
  });
  await ready(page);
  const result=await checkTrace(page);
  assert.equal(result.split,last);
  assert.equal(await page.locator("#split").inputValue(),last);
  assert((await page.locator("#caseName").innerText()).includes(last));
  console.log(refs.length,"direct guide links, first-change examples and rapid split selection agree");
}
async function failures(page){
  await go(page);
  const invalid=base+"#split=SH01&seed=0&arm=live";
  await page.goto(invalid);
  await settle(page);
  assert(await page.locator("#fatal").isVisible());
  await go(page);
  const original=read("orders.html").toString("utf8");
  const key='<script type="application/json" id="catalogue">';
  const start=original.indexOf(key)+key.length;
  const stop=original.indexOf("</script>",start);
  const projection=JSON.parse(original.slice(start,stop));
  for(const p of Object.values(projection.partitions)){
    for(const packet of p.packets)packet.data=packet.data.slice(0,-4);
  }
  // Load a damaged copy in a blank document. The verified file stays untouched.
  const compromised=original.slice(0,start)+JSON.stringify(projection)+original.slice(stop);
  const target=await page.context().newPage();
  try {
    await target.goto(base,{waitUntil:"load"});
    await target.setContent(compromised);
    await target.waitForSelector("#unknown",{state:"visible",timeout:6000});
    assert.equal(await target.locator("#pairLine").textContent(),"");
    assert.equal(await target.locator("#positions use").count(),0);
    assert(await target.locator("#download").isDisabled());
    assert(await target.locator("#play").isDisabled());
    assert.equal(await target.locator("#traces table").count(),0);
  }finally{await target.close();}
  console.log("Invalid link disclosed and incomplete policy rejected");
}
async function portable(page){
  // Give the browser only a renamed copy, without the project's directory tree.
  assert.equal(fs.realpathSync(scratch),scratch);
  const folder=fs.mkdtempSync(path.join(scratch,"portable-"));
  const copy=path.join(folder,"飞行 对照.html"), url=pathToFileURL(copy).href;
  const bytes=read("orders.html"), receipt=sha(bytes);
  assert.equal(path.dirname(fs.realpathSync(folder)),scratch);
  assert.equal(receipt,reportIndex.outputs["orders.html"].sha256);
  fs.writeFileSync(copy,bytes,{flag:"wx"});
  const requests=[];
  const inspect=req=>{
    if(!/^(blob|data|about):/.test(req.url()))requests.push(req.url().split("#")[0]);
  };
  page.on("request",inspect);
  try{
    const link="#split=SH04&arm=peer&seed=5888858693&b=5&i=17&frame=20&scope=tie&order=102&lang=en";
    await page.goto(url+link);
    await ready(page);
    assert.equal(await page.locator("html").getAttribute("lang"),"en");
    const initial=await checkTrace(page);
    assert.equal(initial.seed,5888858693);
    assert.equal(initial.scope,"tie");
    assert.equal(initial.changed.terminal,"crash");
    assert.deepEqual(initial.paired.rows.map(r=>r.test.current),["soft","crash"]);
    await action(page,"#pairLine button");
    const live=await checkTrace(page);
    assert.equal(live.arm,"live");assert.equal(live.seed,initial.seed);
    assert.equal(live.changed.terminal,"soft");
    await action(page,"#zh");
    await action(page,"#SC");
    assert.equal(await page.locator("html").getAttribute("lang"),"zh-CN");
    assert.equal((await checkTrace(page)).split.slice(0,2),"SC");
    assert.equal(page.url().split("#")[0],url);
    const stored=page.url();
    await page.reload();await ready(page);
    assert.equal(page.url(),stored);
    assert.equal(await page.locator("html").getAttribute("lang"),"zh-CN");
    batch();
    for(const item of Object.keys(reportIndex.outputs)){
      if(item==="orders.html")continue;
      const [name,content]=await save(page,'#files [data-export="'+item+'"]');
      assert.equal(name,item);assert.equal(sha(content),reportIndex.outputs[item].sha256);
      assert.equal(page.url(),stored);
      batch();
    }
    assert.deepEqual(fs.readdirSync(folder),[path.basename(copy)]);
    assert(requests.length>=1 && requests.every(u=>u===url),"unexpected resource "+JSON.stringify(requests));
    console.log("One renamed offline HTML, paired SH, SC, reload and 10 exports. No companion files requested.");
  }finally{
    page.off("request",inspect);
    await page.goto("about:blank");
    assert.equal(fs.realpathSync(copy),copy);
    assert.equal(sha(fs.readFileSync(copy)),receipt);
    fs.unlinkSync(copy);
    fs.rmdirSync(folder);
  }
}
const actions={basic,cases,matrix,responsive,downloads,language,failures,playback,guide,timeline,mixtures,interactions,synchronized,portable};
browserTest(async page=>{
  batch();
  for(const mode of modes){
    console.log("Starting",mode);
    await page.goto("about:blank");
    await actions[mode](page);
    console.log("Assertions passed",mode);
    batch();
  }
},["--disable-crashpad-for-testing","--disable-crash-reporter"]).then(finish).catch(err=>{
  console.error(err);process.exitCode=1;
});

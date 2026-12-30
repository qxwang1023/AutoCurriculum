/* Local offline application checks. The Python parent holds the project lock and blocks. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const {pathToFileURL} = require("node:url");
const {root,guard,batch,finish,flag,option} = require("./orders_limits");
const {browserTest,settle} = require("./study_browser");
const scratch = path.join(root,".work","altitude-browser");
fs.mkdirSync(scratch,{recursive:true});
assert.equal(fs.realpathSync(scratch),scratch);
for (const k of ["TEMP","TMP","TMPDIR"]) process.env[k] = scratch;
const engine = flag("edge") ? "edge" : "chrome";
const preview = flag("preview");
const candidate = flag("candidate");
assert(!(candidate && preview));
const directory = preview ? path.join(scratch,"preview") : candidate ? path.join(scratch,"release") : path.join(root,"report");
assert.equal(fs.realpathSync(directory),directory);
const file = "altitude.html";
const base = pathToFileURL(path.join(directory,file)).href;
const read = key => fs.readFileSync(path.join(directory,key));
const sha = raw => crypto.createHash("sha256").update(raw).digest("hex");
const manifest = JSON.parse(read("altitude_index.json"));
// Independently preserve unsafe integers without using the page's correction side table.
const tokens=/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?/g;
const data = JSON.parse(read("altitude.json").toString("utf8").replace(tokens,value=>
  /^-?\d{16,}$/.test(value) && !Number.isSafeInteger(Number(value)) ? JSON.stringify(value) : value));
assert.equal(Object.hasOwn(data,"fixture"),preview);
if (preview) assert.match(data.fixture,/^ARTIFICIAL_/);
if (candidate) assert(read("altitude.json").equals(fs.readFileSync(path.join(root,"report","altitude.json"))));
const primary = data.primary;
const cases = JSON.parse(fs.readFileSync(0,"utf8")||"[]");
const priorities = ["012","021","102","120","201","210"];
const arms = ["live","peer"];
const kinds = ["live_only","peer_only","neither","both_zero","both"];
assert.equal(data.study,"1151");
assert.equal(data.version,"034");
assert.equal(manifest.program,data.program);
assert.equal(manifest.checksum,data.checksum);
assert.equal(Object.keys(manifest.outputs).length,8);
for (const [name,meta] of Object.entries(manifest.outputs)) {
  assert(/^altitude(_[a-z]+)?\.(json|html|csv)$/.test(name));
  const raw = read(name);
  assert.equal(raw.length,meta.bytes);
  assert.equal(sha(raw),meta.sha256);
}
const modes=option("mode","basic").split(",");
const link = page=>Object.fromEntries(new URLSearchParams(new URL(page.url()).hash.slice(1)));
const label = page=>page.locator("#problem").textContent();
const part = (panel,direction)=>{
  const group=data.panels[panel], band=group.examples[direction]?.band;
  return band ? group.bands[band].cases[direction] : null;
};
let peak=0,volatile=0,files=0,copies=0,downloads=0,exercises=0,attempts=0,released=0,screens=0;
const temporaryFiles=new Map();
function measure() {
  const stack=[scratch];
  let total=0,n=0,temp=0;
  while (stack.length) {
    const dir=stack.pop();
    let entries;
    try {entries=fs.readdirSync(dir);}
    catch (err) {if (err.code==="ENOENT") continue;throw err;}
    for (const key of entries) {
      const p=path.join(dir,key);
      const stat=fs.lstatSync(p,{throwIfNoEntry:false});
      if (!stat) continue;
      assert(!stat.isSymbolicLink());
      if (stat.isDirectory()) stack.push(p);
      else {
        total+=stat.size;
        ++n;
        const group=path.relative(scratch,p).split(path.sep)[0];
        if (!["screens","preview","release"].includes(group) && !group.startsWith("portable-")) {
          temp+=stat.size;
          temporaryFiles.set(p,Math.max(temporaryFiles.get(p)||0,stat.size));
        }
      }
    }
  }
  peak=Math.max(peak,total);
  volatile=Math.max(volatile,temp);
  files=Math.max(files,n);
  assert(peak<60_000_000,"browser scratch bound");
  guard();
}
async function count(page) {
  const [tried,done]=await page.evaluate(()=>[Number(document.body?.dataset.pairAttempts ?? 0),
    Number(document.body?.dataset.verifiedPairs ?? 0)]);
  assert(Number.isInteger(tried) && Number.isInteger(done) && tried>=done && done>=0);
  exercises+=done;
  attempts+=tried;
  const amount=await page.locator("#page-replays").count();
  if (amount) {
    const at=Number(await page.locator("#page-replays").getAttribute("data-pairs"));
    assert.equal(at,done);
    assert(at>=1);
  }
}
async function wait(page) {
  await page.waitForFunction(()=>document.getElementById("loading")?.hidden);
  await settle(page);
  guard();
}
async function ready(page) {
  await wait(page);
  assert(!await page.locator("#problem").isVisible(),await label(page));
  assert(await page.locator("#content").isVisible());
  assert.equal(await page.locator("#content").getAttribute("aria-busy"),"false");
  assert.equal(await page.locator(".order-choice").count(),12);
  assert.equal(await page.locator(".teacher-choice[aria-pressed=true]").count(),1);
  assert.equal(await page.locator(".order-choice[aria-pressed=true]").count(),1);
  assert.equal(await page.locator(".tick[aria-pressed=true]").count(),1);
  assert.equal(await page.locator("script[src],link[href]").count(),0);
  const expected=link(page);
  for (const key of ["split","student","height","speed","fuel","step"]) {
    assert.equal(await page.inputValue("#"+key),expected[key],key);
  }
  assert.equal(await page.locator(".teacher-choice[aria-pressed=true]").getAttribute("id"),"teacher-"+expected.arm);
  assert.equal(await page.locator(".order-choice[aria-pressed=true]").getAttribute("id"),
    "order-"+expected.arm+"-"+expected.order);
}
async function navigate(page,url) {
  await count(page);
  await page.goto("about:blank");
  guard();
  await page.goto(url,{waitUntil:"load"});
  await wait(page);
}
async function open(page,hash="lang=zh") {
  await navigate(page,base+"#"+hash);
  await ready(page);
  measure();
}
async function click(page,selector) {
  await page.locator(selector).click();
  await ready(page);
}
async function choose(page,selector,value) {
  await page.locator(selector).selectOption(String(value));
  await ready(page);
  assert.equal(await page.inputValue(selector),String(value));
}
async function download(page,selector,name) {
  guard();
  const pending=page.waitForEvent("download");
  await page.locator(selector).click();
  const obj=await pending;
  const key=obj.suggestedFilename();
  if (name) assert.equal(key,name);
  else assert(/^altitude-(NH|SH)\d\d-s\d+-h\d+-v-?\d+-f\d+-t\d+-[012]{3}\.json$/.test(key));
  const chunks=[];
  for await (const bytes of await obj.createReadStream()) chunks.push(bytes);
  const raw=Buffer.concat(chunks);
  assert.equal(await obj.failure(),null);
  assert(raw.length);
  downloads+=raw.length;
  measure();
  await obj.delete();
  return raw;
}
const readCase = async page=>JSON.parse(await download(page,"#export-case"));
async function screen(page,key,selector) {
  if (!flag("screens")) return;
  const dest=path.join(scratch,"screens");
  fs.mkdirSync(dest,{recursive:true});
  assert.equal(fs.realpathSync(dest),dest);
  const name=(preview?"fixture-":candidate?"candidate-":"accepted-")+engine+"-"+key+".png";
  const target=selector?page.locator(selector):page;
  const image=await target.screenshot({path:path.join(dest,name),animations:"disabled"});
  screens+=image.length;
  measure();
}
async function viewport(page,width,height=820) {
  await page.setViewportSize({width,height});
  await settle(page);
  await ready(page);
  const out=await page.evaluate(()=>{
    const width=document.documentElement.clientWidth;
    const broken=[];
    for (const node of document.querySelectorAll("button, select, summary, .field, h1, h2, h3, .tag, .key, .transition")) {
      const box=node.getBoundingClientRect();
      if (!box.width || !box.height || node.closest(".table-scroll")) continue;
      if (box.left<-.6 || box.right>width+.6 || node.scrollWidth>node.clientWidth+2) {
        broken.push([node.tagName,node.id||node.className,node.textContent.slice(0,35),box.x,box.width,
          node.scrollWidth,node.clientWidth]);
      }
    }
    return {width,body:document.body.scrollWidth,html:document.documentElement.scrollWidth,broken};
  });
  assert(out.body<=width+1 && out.html<=width+1,JSON.stringify(out).slice(0,850));
  assert.deepEqual(out.broken,[],"overflow "+width+" "+JSON.stringify(out.broken).slice(0,1000));
}
function formatted(v,den=primary.denominator,sign=false,places=6) {
  const a=BigInt(v), b=BigInt(den);
  const scaled=(a<0n?-a:a)*100n*10n**BigInt(places);
  let q=(scaled*2n+b)/(2n*b);
  if (2n*(scaled%b)===b && q%2n===1n) --q;
  const digits=q.toString().padStart(places+1,"0");
  const whole=digits.slice(0,-places)+"."+digits.slice(-places);
  return (a<0n?"−":sign && a>0n?"+":"")+whole;
}
async function basic(page) {
  await open(page);
  assert.equal(await page.locator("html").getAttribute("lang"),"zh-CN");
  const text=await page.locator("#findings").innerText();
  for (const k of arms) assert(text.includes(formatted(primary[k])+"%"));
  for (const v of [primary.delta,...primary.bootstrap.interval]) assert(text.includes(formatted(v,primary.denominator,true)));
  assert(text.includes(primary.signs.join(" / ")));
  assert.equal(await page.locator(".height-plot .hit").count(),24);
  assert.equal(await page.locator(".curve-plot .hit").count(),21);
  assert.equal(await page.locator("#heights table").first().locator("tbody tr").count(),3);
  assert.equal(await page.locator(".file-grid button").count(),7);
  await viewport(page,1366,768);
  await page.evaluate(()=>scrollTo(0,0));
  await screen(page,"front");
  await screen(page,"flight",".cockpit");
  const current=await readCase(page);
  assert.equal(current.split.slice(0,2),"NH");
  assert.equal(current.step,40000);
  assert.equal(current.binding,data.panels.NH.enrollment[current.split].seals[Math.floor((current.student-1)/2)]);
  assert.equal(current.primary,current.band==="high");
  assert.equal(current.replay_steps,160000);
  assert.equal(await page.locator("#page-replays").getAttribute("data-pairs"),"1");
}
async function angles(page) {
  await open(page);
  let paths=0;
  for (const cohort of ["NH","SH"]) {
    await click(page,"#flight-cohort-"+cohort);
    assert.equal(link(page).split.slice(0,2),cohort);
    for (const key of kinds) {
      const record=part(cohort,key);
      const control="#example-"+key;
      assert.equal(await page.locator(control).isEnabled(),Boolean(record));
      if (!record) continue;
      await click(page,control);
      assert.equal(link(page).example,key);
      const x=await readCase(page);
      assert.deepEqual(x.start,record.start);
      assert.equal(x.band,record.band);
      assert.equal(x.student,record.student);
      assert.equal(x.split,record.split);
      assert.equal(x.seed,record.seed);
      assert.equal(x.selection_at_40000,key);
      const selected=record.paths[0];
      assert.equal(x.order,selected.order);
      assert.equal(x.first_difference,selected.first_difference);
      for (const side of arms) {
        await click(page,"#teacher-"+side);
        const trip=x[side],path=selected[side];
        assert.equal(trip.mark,record[side+"_mask"]);
        assert.equal(trip.actions,path.actions);
        assert.equal(trip.outcome,path.outcome);
        assert.equal(trip.first_loss,path.loss?.tick??null);
        assert.deepEqual(trip.steps.map(r=>r.mask),path.masks);
        assert.deepEqual(trip.steps.map(r=>r.exposure),path.exposure);
        assert.deepEqual(trip.steps.map(r=>r.viable),path.viable);
        assert.equal(await page.locator(".tick").count(),trip.actions.length);
        assert.equal(await page.locator("#first-loss").isEnabled(),Boolean(trip.first_loss));
        if (trip.first_loss) {
          await click(page,"#first-loss");
          assert.equal(await page.locator("#tick-"+trip.first_loss).getAttribute("aria-pressed"),"true");
          assert(await page.locator(".telemetry.loss-now").isVisible());
        }
        assert.equal(await page.locator("#first-diff").isEnabled(),Boolean(x.first_difference));
        ++paths;
      }
      batch();
    }
  }
  console.log("Matched named paths",paths);
}
async function controls(page) {
  await open(page,"lang=en&split=NH36&student=20&height=24&speed=-4&fuel=10&order=021&arm=peer");
  const first=await readCase(page);
  assert.equal(first.split,"NH36");
  assert.equal(first.student,20);
  assert.equal(first.need,10);
  assert.equal(first.first_physical,1);
  assert.equal(await page.locator(".fuel-cell").count(),25);
  await choose(page,"#step",0);
  for (const rule of priorities) {
    await click(page,"#order-live-"+rule);
    assert.equal(link(page).order,rule);
    const actual=await readCase(page);
    assert(!actual.primary);
    assert.equal(actual.live.mark,actual.peer.mark);
    assert.equal(actual.first_difference,null);
    assert.deepEqual(actual.live.steps,actual.peer.steps);
    assert(actual.live.steps.every(x=>x.mask===0 && x.exposure==="absent"));
    batch();
  }
  await click(page,"#order-live-210");
  const original=await readCase(page);
  assert.equal(original.live.first_loss,1);
  assert.equal(original.live.replacements.length,2);
  for (const trial of original.live.replacements) {
    await click(page,"#replace-"+trial.thrust);
    assert.equal(Number(link(page).trial),trial.thrust);
    assert.equal(await page.locator(".tick").count(),trial.steps.length);
    assert((await page.locator(".intervention-status").innerText()).includes(trial.actions));
    assert.deepEqual(await readCase(page),original);
  }
  await click(page,"#actual-path");
  await click(page,"#fuel-0");
  const excluded=await readCase(page);
  assert.equal(excluded.possible,false);
  assert.equal(excluded.band,"infeasible");
  assert.equal(excluded.live.first_loss,null);
  assert.equal(excluded.live.all_six,null);
  assert.equal(await page.locator(".experiment").count(),0);
  await choose(page,"#height",1);
  await choose(page,"#speed",0);
  const trivial=await readCase(page);
  assert(trivial.possible && trivial.live.all_six && trivial.peer.all_six);
  assert.equal(trivial.first_physical,null);
  assert.equal(trivial.live.actions,"0");
  await choose(page,"#choose-height",19);
  await choose(page,"#fuel",24);
  assert.equal((await readCase(page)).band,"bridge");
  await click(page,"#to-high");
  await choose(page,"#curve-step",40000);
  await choose(page,"#student",19);
  assert.equal(await page.locator("#page-replays").getAttribute("data-pairs"),"1");
  await choose(page,"#student",18);
  assert.equal(await page.locator("#page-replays").getAttribute("data-pairs"),"2");
  await choose(page,"#split","NH01");
  assert.equal(await page.locator("#page-replays").getAttribute("data-pairs"),"3");
  assert((await readCase(page)).primary);
}

async function earliestSites(page,panel) {
  const actual=await page.locator("#joint-sites table").evaluateAll(tables=>
    tables.map(t=>Array.from(t.tBodies[0].rows).map(r=>Array.from(r.cells).slice(1).map(c=>c.textContent))));
  const {sites}=panel.exploration;
  const failed=panel.bands.high.accounts.paired.neither;
  const full=panel.bands.high.overall.denominator*60;
  const pct=(x,d=full)=>formatted(x,d,false,5)+"%";
  const tables=[];
  for (const [i,w] of [failed.weight,failed.both_zero_weight].entries()) {
    if (!w) continue;
    const top=[];
    for (const k of [5+i*2,6+i*2]) {
      // Coordinates in the JSON are already in the documented tie order.
      const positive=sites.rows.filter(r=>r[k]>0);
      for (const r of positive.sort((a,b)=>b[k]-a[k]).slice(0,5)) {
        top.push([...r.slice(0,5).map(String),pct(r[k],60*w),pct(r[k])]);
      }
    }
    tables.push(top);
  }
  const rows=Object.keys(sites.by_row).sort().map(k=>sites.by_row[k].map(n=>pct(n)));
  if (rows.length) tables.push(rows);
  assert.deepEqual(actual,tables);
}

async function orderCounts(page,band) {
  const actual=await page.locator("#priority-counts table").evaluateAll(tables=>
    tables.map(t=>Array.from(t.tBodies[0].rows).map(r=>Array.from(r.cells).slice(1).map(c=>c.textContent))));
  const d=band.overall.denominator;
  const digits=(x,den=d)=>formatted(x,den,false,5)+"%";
  const summary=arms.map(key=>{
    const slots=band.accounts.arms[key].masks;
    const sizes=slots.map((_,i)=>i.toString(2).replaceAll("0","").length);
    const bins=Array.from({length:7},(_,k)=>{
      const group=slots.filter((_,i)=>sizes[i]===k);
      return [0,1].map(j=>group.reduce((s,row)=>s+row[j],0));
    });
    const total=6*d-band.accounts.arms[key].failed.weighted_flights;
    const success=6*band.overall[key];
    return {bins,values:[total,total-success,success]};
  });
  const [a,b]=summary;
  const rows=a.bins.map(([n,w],i)=>{
    const [m,z]=b.bins[i];
    return [n.toLocaleString("en-US"),digits(w),m.toLocaleString("en-US"),digits(z),formatted(w-z,d,true)];
  });
  const counts=a.values.map((x,i)=>[digits(x,6*d),digits(b.values[i],6*d),formatted(x-b.values[i],6*d,true)]);
  assert.deepEqual(actual,[rows,counts]);
}
async function tables(page) {
  await open(page,"lang=en");
  for (const panel of ["NH","SH"]) {
    await click(page,"#cohort-"+panel);
    const selected=data.panels[panel];
    const high=selected.bands.high;
    for (const band of ["original","bridge","high"]) {
      await click(page,"#loss-band-"+band);
      const record=selected.bands[band];
      await orderCounts(page,record);
      assert.equal(await page.locator("#shared-loss").count(),Number(band==="high"));
      assert.equal(await page.locator("#joint-sites").count(),Number(band==="high"));
      if (band==="high") await earliestSites(page,selected);
      assert((await page.locator(".totals").innerText()).includes(record.accounts.positions.toLocaleString("en-US")));
      for (const key of Object.keys(record.accounts.by)) {
        await choose(page,"#partition",key);
        assert.equal(await page.locator(".loss-account .loss-table tbody tr").count(),1+Object.keys(record.accounts.by[key]).length);
        const net=(await page.locator(".loss-account .loss-table tbody tr:last-child td:last-child").innerText()).trim();
        assert.equal(net,formatted(record.overall.delta,record.overall.denominator,true));
      }
      batch();
    }
    for (const [key,rows] of Object.entries(high.conditions)) {
      await choose(page,"#condition",key);
      assert.equal(await page.locator(".condition-panel tbody tr").count(), rows.length);
      for (const [i,item] of rows.entries()) {
        const displayed=await page.locator(".condition-panel tbody tr").nth(i).locator("td").nth(3).innerText();
        if (item.unavailable) assert(["Empty bucket","No feasible launch"].includes(displayed));
        else assert.equal(displayed,formatted(item.delta,item.denominator,true));
      }
    }
    for (const key of ["bucket",...Object.keys(high.omissions)]) {
      await choose(page,"#omit",key);
      const length=key==="bucket" ? 5 : key==="other_map_cutoffs" ? 1 : high.omissions[key].length;
      assert.equal(await page.locator(".omissions tbody tr").count(),length);
      if (key==="coordinate") {
        await click(page,"#omit-row-0");
        const coord=high.omissions.coordinate[0].value;
        assert.deepEqual((await readCase(page)).start,coord);
      }
    }
    await click(page,"#profile-gap");
    assert.equal(await page.locator(".height-plot .bar").count(),
      Object.values(selected.bands).flatMap(b=>b.conditions.height.filter(r=>!r.unavailable)).length);
    await click(page,"#profile-rates");
    for (const selector of ["#priorities","#curve-table","#matching","#split-table","#all-buckets","#height-pairs","#paired-changes","#shared-loss"]) {
      const details=page.locator(selector);
      if (!await details.getAttribute("open") && !(await details.evaluate(e=>e.open))) {
        await details.locator(":scope > summary").click();
      }
      assert(await details.locator("table").first().isVisible());
    }
    assert.equal(await page.locator("#curve-table tbody tr").count(),21);
    assert.equal(await page.locator("#height-pairs tbody tr").count(),20);
    assert.equal(await page.locator("#paired-changes tbody tr").count(),10);
    const measured=await page.locator("#paired-changes tbody tr").evaluateAll(rows=>
      rows.map(r=>Array.from(r.cells).slice(2).map(c=>c.textContent)));
    const projected=["original","bridge"].flatMap(key=>
      ["live","peer","gap","fifth_contribution","without_fifth"].map(k=>{
        const r=selected.exploration.changes.against[key][k];
        const score=v=>formatted(v,r.denominator,true);
        return [score(r.delta),"["+r.interval.map(score).join(", ")+"]",r.signs.join(" / ")];
      }));
    assert.deepEqual(measured,projected);
    assert.equal(await page.locator("#shared-loss table").first().locator("tbody tr").count(),6);
    assert.equal(await page.locator("#split-table tbody tr").count(),36);
    batch();
  }
}
async function language(page) {
  await open(page,"split=SH15&student=8&step=2000&speed=1&fuel=23&height=22&order=102&arm=peer");
  await click(page,"#next-tick");
  await choose(page,"#partition","timing_row_practice");
  await choose(page,"#omit","height_velocity");
  const before=await readCase(page);
  const original=link(page);
  await page.locator("#method > summary").click();
  await click(page,"#language");
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  assert.equal(await page.locator("#language").innerText(),"中文");
  assert.deepEqual(link(page),{...original,lang:"en"});
  assert.deepEqual(await readCase(page),before);
  assert(await page.locator("#method .inside").isVisible());
  assert.equal(await page.locator("#page-replays").getAttribute("data-pairs"),"1");
  const shared=page.url();
  await navigate(page,shared);
  await ready(page);
  assert.deepEqual(await readCase(page),before);
  await page.locator("#language").focus();
  await page.keyboard.press("Enter");
  await ready(page);
  assert.deepEqual(link(page),original);
  assert.equal(await page.evaluate(()=>document.activeElement.id),"language");
  await page.locator("#order-live-012").focus();
  await page.keyboard.press("Space");
  await ready(page);
  assert.equal(await page.evaluate(()=>document.activeElement.id),"order-live-012");
  assert.equal(link(page).order,"012");
  assert.equal(link(page).arm,"live");
}
async function responsive(page) {
  await open(page);
  await choose(page,"#omit","coordinate");
  for (const key of ["case-command","full-path","method","priorities","evidence","matching","paired-timing",
      "height-pairs","physical-detail","barrier-table","shared-loss","priority-counts","joint-sites"]) {
    await page.locator("#"+key+">summary").click();
  }
  for (const language of ["zh","en"]) {
    if (link(page).lang!==language) await click(page,"#language");
    for (const size of [320,360,390,480,600,700,701,768,820,960,1024,1180,1366,1920]) {
      await viewport(page,size);
      if (size===390 || size===1366) {
        await page.evaluate(()=>scrollTo(0,0));
        await screen(page,language+"-"+size);
        if (size===390) await screen(page,language+"-step",".cockpit");
      }
      guard();
    }
    const report=await page.evaluate(()=>{
      const visible=node=>node.offsetHeight>0;
      const ids=[...document.querySelectorAll("[id]")].map(x=>x.id);
      const unnamed=[...document.querySelectorAll("button")].filter(x=>visible(x) && !(x.textContent.trim()||x.getAttribute("aria-label")));
      const selectors=[...document.querySelectorAll("select")].filter(e=>!e.labels?.length);
      const invalid=[...document.querySelectorAll("[aria-labelledby]")].filter(e=>!document.getElementById(e.getAttribute("aria-labelledby")));
      const text=document.querySelector("main").innerText;
      return [ids.length-new Set(ids).size,unnamed.length,selectors.length,invalid.length,
        text.match(/.{0,48}(?:undefined|NaN|Infinity|\[object Object\]).{0,48}/g)?.slice(0,8) ?? []];
    });
    assert.deepEqual(report,[0,0,0,0,[]]);
    batch();
  }
}
async function exportsCheck(page) {
  await open(page);
  for (const key of Object.keys(manifest.outputs)) {
    if (key===file) continue;
    const selector=key.endsWith(".json") ? "#download-report" : "#download-"+key.slice(9,-4);
    const value=await download(page,selector,key);
    assert.equal(sha(value),manifest.outputs[key].sha256);
    assert(value.equals(read(key)));
  }
  const a=await readCase(page);
  await click(page,"#language");
  assert.deepEqual(await readCase(page),a);
}
async function errors(page) {
  for (const hash of ["step=1000","lang=xx","split=SH00","arm=clock","split=NH01&student=21","height=25",
    "fuel=-1","speed=-5","tick=24&height=1&speed=0&fuel=0","order=222","step=0&step=40000",
    "example=bad","omit=none","trial=2&height=1&speed=0&fuel=0","__proto__=1"]) {
    await navigate(page,base+"#"+hash);
    assert(await page.locator("#problem").isVisible());
    assert(!await page.locator("#content").isVisible());
    assert(await page.locator("#reset").isVisible());
    batch();
  }
  await page.locator("#reset").click();
  await page.waitForFunction(()=>!document.getElementById("content")?.hidden && document.getElementById("title"));
  await ready(page);
  assert.equal(link(page).lang,"zh");
}
async function portable(page) {
  const home=fs.mkdtempSync(path.join(scratch,"portable-"));
  assert.equal(fs.realpathSync(home),home);
  assert.equal(path.dirname(home),scratch);
  const text=read(file).toString("utf8");
  const raw=read("altitude.json").toString("utf8");
  assert(text.includes(raw));
  async function solo(body,ok) {
    const fileCopy=path.join(home,"standalone page.html");
    fs.writeFileSync(fileCopy,body,{flag:"wx"});
    copies+=Buffer.byteLength(body);
    try {
      await navigate(page,pathToFileURL(fileCopy).href+"#lang=en");
      if (ok) {
        await ready(page);
        const first=await readCase(page);
        assert(first.primary);
        await click(page,"#order-peer-210");
        const second=await readCase(page);
        assert.equal(second.order,"210");
        assert.equal(first.binding,second.binding);
      } else {
        assert(await page.locator("#problem").isVisible());
        assert(!await page.locator("#content").isVisible());
        assert.equal(await page.locator("#reset").count(),0);
      }
      measure();
      batch();
    } finally {
      await count(page);
      await page.goto("about:blank");
      assert.equal(fs.realpathSync(fileCopy),fileCopy);
      fs.unlinkSync(fileCopy);
    }
  }
  try {
    await solo(text,true);
    const changed=raw.replace('"version":"034"','"version":"999"');
    assert.notEqual(raw,changed);
    await solo(text.replace(raw,()=>changed),false);
    const altered=raw.replace('"matched_splits":36,"no_variation"', '"matched_splits":35,"no_variation"');
    assert.notEqual(raw,altered);
    await solo(text.replace(raw,()=>altered).replace(sha(raw),sha(altered)),false);
    const marker=String(data.panels.NH.enrollment.NH01.train);
    assert.equal(marker.length,64);
    const pattern=/"seals":\["[0-9a-f]{64}"/g;
    const broken=raw.replace(/"seals":\[(?:"[a-f0-9]{64}",?){10}\]/g,()=>'"seals":'+JSON.stringify(Array(10).fill("f".repeat(64))));
    assert.notEqual(broken,raw);
    assert.equal(broken.match(pattern).length,72);
    if (!preview) await solo(text.replace(raw,()=>broken).replace(sha(raw),sha(broken)),false);
  } finally {
    assert.equal(fs.realpathSync(home),home);
    fs.rmdirSync(home);
  }
}
async function noscript(page) {
  const other=await page.context().browser().newContext({offline:true,serviceWorkers:"block",javaScriptEnabled:false,
    viewport:{width:320,height:720}});
  const remote=[];
  other.on("request",r=>{if (/^https?:/i.test(r.url())) remote.push(r.url());});
  try {
    const view=await other.newPage();
    view.setDefaultTimeout(8000);
    await view.goto(base);
    const content=await view.locator("noscript article").innerText();
    assert(content.includes(primary.signs.join(" / ")) && content.includes("Enable JavaScript"));
    for (const key of arms) assert(content.includes(formatted(primary[key],primary.denominator,false,9)+"%"));
    assert(!await view.locator("#content").isVisible());
    assert(await view.locator("body").evaluate(el=>el.scrollWidth<=321));
    assert.deepEqual(remote,[]);
  } finally {await other.close();}
}
async function oracle(page) {
  assert(cases.length>2 && !preview);
  for (const expected of cases) {
    const fields={lang:"en",split:expected.split,student:expected.student,height:expected.start[0],
      speed:expected.start[1],fuel:expected.start[2],order:expected.order,step:expected.step};
    if (expected.selection_at_40000) fields.example=expected.selection_at_40000;
    await open(page,new URLSearchParams(fields).toString());
    const actual=await readCase(page);
    assert.deepEqual(actual,expected);
    ++released;
    batch();
  }
}

const checks={basic,angles,controls,tables,language,responsive,downloads:exportsCheck,errors,portable,noscript,oracle};
assert(modes.length && modes.every(k=>Object.hasOwn(checks,k)) && new Set(modes).size===modes.length);
browserTest(async page=>{
  page.setDefaultTimeout(12000);
  for (const key of modes) {
    guard();
    await checks[key](page);
    measure();
    batch();
    console.log("Passed",key);
  }
  await count(page);
  console.log("Reconstructed pairs",exercises,"| successful replay steps",preview?0:exercises*160000,
    "| comparisons with Python",released,"| temporary portable B",copies,"| downloaded B",downloads,
    "| sampled scratch high B",peak,"| peak files",files);
  finish();
}).catch(e=>{
  console.error(e);
  process.exitCode=1;
}).finally(()=>{
  console.log("Browser accounting",JSON.stringify({engine,preview,candidate,modes,verified:exercises,attempts,
    replaySteps:preview?0:exercises*160000,attemptCap:preview?0:attempts*160000,
    portable:copies,downloads,screens,temporaryHigh:volatile,scratchHigh:peak,files,
    sampledTemporaryBytes:[...temporaryFiles.values()].reduce((a,b)=>a+b,0)}));
});

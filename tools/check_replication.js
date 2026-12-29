/* Verify a portable, self-contained 1150 report in a locally installed browser. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const {pathToFileURL} = require("node:url");
const {root, guard, batch, finish, flag, option} = require("./orders_limits");
const {browserTest, settle} = require("./study_browser");
const scratch = path.join(root, ".work", "replication-browser");
fs.mkdirSync(scratch, {recursive:true});
assert.equal(fs.realpathSync(scratch),scratch);
for (const key of ["TEMP","TMP","TMPDIR"]) process.env[key] = scratch;
let observedPeak = 0, mostFiles = 0;
function measure() {
  const pending = [scratch];
  let bytes = 0, files = 0;
  while (pending.length) {
    const parent = pending.pop();
    let names;
    try { names = fs.readdirSync(parent); }
    catch (error) {
      if (error.code==="ENOENT") continue;
      throw error;
    }
    for (const name of names) {
      const item = path.join(parent,name);
      const info = fs.lstatSync(item,{throwIfNoEntry:false});
      if (!info) continue;
      if (info.isDirectory()) pending.push(item);
      else { files++; bytes += info.size; }
    }
  }
  observedPeak = Math.max(bytes,observedPeak);
  mostFiles = Math.max(files,mostFiles);
  guard();
}
const directory = flag("preview") ? path.join(scratch,"preview") : path.join(root, "report");
const read = name => fs.readFileSync(path.join(directory,name));
const sha = bytes => crypto.createHash("sha256").update(bytes).digest("hex");
const index = JSON.parse(read("replication_index.json"));
const data = JSON.parse(read("replication.json"));
const primary = data.primary, cases = data.examples;
const base = pathToFileURL(path.join(directory, "replication.html")).href;
const machine = flag("edge") ? "edge" : "chrome";
const orders = ["012","021","102","120","201","210"];
const arms = ["live","peer"];
const params = page => Object.fromEntries(new URLSearchParams(new URL(page.url()).hash.slice(1)));
const signed = (v, d=primary.denominator, n=6) =>
  (v > 0 ? "+" : v < 0 ? "−" : "")+(100*Math.abs(v)/d).toFixed(n);
const percent = (n, d=primary.denominator) => (100*n/d).toFixed(6)+"%";
assert.equal(index.version, "033");
assert.equal(index.program, data.program);
for (const [name, item] of Object.entries(index.outputs)) {
  assert(/^replication(_[a-z]+)?\.(json|html|csv)$/.test(name));
  assert.equal(sha(read(name)), item.sha256);
}

async function wait(page) {
  guard();
  await page.waitForFunction(() => document.querySelector("#loading")?.hidden);
  await settle(page);
  guard();
}

async function ready(page) {
  await wait(page);
  const bad = page.locator("#problem");
  assert.equal(await bad.isVisible(), false, await bad.textContent());
  assert(await page.locator("#content").isVisible());
  assert.equal(await page.locator("#flight [data-vehicle]").count(),2);
  assert.equal(await page.locator("#splitGrid input:checked").count(),1);
  assert.equal(await page.locator("#priorities input:checked").count(),1);
}

async function open(page, hash = "lang=zh") {
  await page.goto(base+"#"+hash, {waitUntil:"load"});
  await ready(page);
}

async function download(page, selector, name) {
  guard();
  const pending = page.waitForEvent("download");
  await page.locator(selector).click();
  const file = await pending;
  measure();
  assert.equal(file.suggestedFilename(),name);
  const stream = await file.createReadStream();
  const parts = [];
  for await (const block of stream) parts.push(block);
  assert.equal(await file.failure(),null);
  await file.delete();
  guard();
  return Buffer.concat(parts);
}

async function picture(page, name, selector=null) {
  if (!flag("screens")) return;
  guard();
  const dest = path.join(scratch, "screens");
  fs.mkdirSync(dest,{recursive:true});
  assert(fs.realpathSync(dest).startsWith(scratch+path.sep));
  const target = path.join(dest,"replication-"+machine+"-"+name+".png");
  const view = selector ? page.locator(selector) : page;
  await view.screenshot({path:target, animations:"disabled"});
  measure();
  guard();
}

async function basic(page) {
  for (const lang of ["zh","en"]) {
    await open(page,"lang="+lang);
    assert.equal(await page.evaluate(() => navigator.onLine),false);
    assert.equal(await page.locator("html").getAttribute("lang"), lang==="zh"?"zh-CN":"en");
    assert.equal(await page.locator("#gap").textContent(),signed(primary.delta));
    const body = await page.locator("#rates").innerText();
    for (const arm of arms) assert(body.includes(percent(primary[arm])));
    const intervals = await page.locator("#intervals").innerText();
    for (const value of [...primary.bootstrap.interval, ...data.historical.primary.interval]) {
      assert(intervals.includes(signed(value)));
    }
    const expected = primary.reason === "replicated";
    assert.equal(await page.locator("#criteria .positive").count(),Number(expected));
    assert((await page.locator("#criteria").innerText()).includes("27"));
    assert((await page.locator("#outcome .lead").innerText()).includes(
      lang === "zh" ? "同一题库" : "same task pool"));
    const dominant = data.analysis.buckets.reduce((a,b) =>
      Math.abs(a.final.delta)*b.width >= Math.abs(b.final.delta)*a.width ? a : b);
    const wins = data.grouped.bucket[dominant.bucket-1].signs[0];
    const link = await page.locator("#bucketLink").innerText();
    assert(link.includes("B"+dominant.bucket) && link.includes(lang === "zh" ?
      wins+" / 36" : wins+" of 36"),link);
    for (const [i, tally] of [primary.signs,data.historical.primary.signs].entries()) {
      const strip = page.locator(".voteline").nth(i);
      for (const [j, word] of ["positive","neutral","negative"].entries()) {
        assert.equal(await strip.locator("i."+word).count(),tally[j]);
      }
    }
    assert.equal(await page.locator("#content h1").count(),1);
    assert.equal(await page.locator("#splitGrid .mini").count(),36);
    assert.equal(await page.locator("#gate tbody tr").count(),6);
    assert.equal(await page.locator("#prior tbody tr").count(),4);
    assert.equal(await page.locator("#fileButtons button").count(),11);
    assert.equal(await page.locator("script[src],link[rel='stylesheet'],iframe").count(),0);
    assert(await page.locator("#headline").innerText());
    const visible = await page.locator("#content").innerText();
    assert(!/NaN|undefined|Infinity|\bnull\b|@@/.test(visible));
    console.log("Headline",lang,await page.locator("#headline").innerText(),signed(primary.delta));
    batch();
  }
}

async function flights(page) {
  await open(page);
  let checked = 0, soft = 0, miss = 0;
  await page.locator("#pathDetail summary").click();
  for (const [name, example] of Object.entries(cases)) {
    await page.locator("#case").selectOption(name);
    assert.equal(params(page).case,name);
    assert((await page.locator("#address").innerText()).includes(String(example.selection.seed)));
    const step = n => n === null ? "未达到" : (2000*n).toLocaleString("en-US");
    const moment = v => Array.isArray(v) ? v.length ? v.map(step).join(" · ") : "无" : step(v);
    const expectedHistory = ["first","durable","losses","recoveries"].flatMap(k =>
      arms.map(arm => moment(example.arms[arm][k])));
    assert.deepEqual(await page.locator("#launchHistory td").allTextContents(), expectedHistory);
    for (const [j, order] of orders.entries()) {
      guard();
      await page.locator("#priorities label").nth(j).click();
      assert.equal(params(page).order,order);
      const paths = arms.map(key => example.arms[key].paths[order]);
      const first = example.first_between[order];
      assert.equal(await page.locator("#first").isDisabled(), first === null);
      if (first !== null) assert.equal(await page.locator("#tick").inputValue(),String(first));
      const states = await page.evaluate(() => {
        const slider = document.querySelector("#tick");
        const rows = [];
        for (let t=0; t <= Number(slider.max); t++) {
          slider.value = String(t);
          slider.dispatchEvent(new Event("input"));
          rows.push([...document.querySelectorAll("#gauges>div")].map(side =>
            [...side.querySelectorAll("b")].map(field => field.textContent)));
        }
        return rows;
      });
      assert.equal(states.length,1+Math.max(...paths.map(p => p.moves.length)));
      for (const [i, path] of paths.entries()) {
        if (path.terminal === "soft") soft++;
        else miss++;
        for (const [tick, observed] of states.entries()) {
          const move = tick ? path.moves[Math.min(tick,path.moves.length)-1] : null;
          const point = tick ? move.after : example.selection.start;
          assert.deepEqual(observed[i], [...point, move ? move.action : "–"].map(String));
          checked++;
        }
      }
      assert(await page.locator("#next").isDisabled());
      assert.equal(await page.locator("#decisions .negative").count(), paths.filter(p => p.fatal).length);
      assert.equal(await page.locator("#decisions .irreversible").count(), paths.filter(p => p.fatal).length);
      for (const [i, path] of paths.entries()) {
        const goal = path.fatal || 1;
        const side = page.locator("#decisions .decision-trace").nth(i);
        const button = side.locator(".trace-tick").nth(goal-1);
        await button.click();
        assert.equal(params(page).tick,String(goal));
        assert.equal(await button.getAttribute("aria-current"),"step");
        assert.equal(await side.locator("tr.now").count(),1);
        if (path.fatal) {
          const selected = path.moves[goal-1];
          const reading = await side.locator(".irreversible").innerText();
          assert(reading.includes("推力 "+selected.action));
          assert(reading.includes(selected.safe.join("/")));
        }
      }
      if (first !== null) {
        await page.locator("#first").click();
        assert.equal(params(page).tick,String(first));
      }
    }
    const q = example.selection;
    const paused = params(page);
    const alternate = q.split === "NH01" ? "NH02" : "NH01";
    await page.locator('#splitGrid input[value="'+alternate+'"]').evaluate(input => input.click());
    assert.equal(params(page).split,alternate);
    await page.locator('#pathDetail [data-jump="pairs"]').click();
    assert.equal(params(page).to,"pairs");
    assert.equal(params(page).split,q.split);
    assert.equal(params(page).pair,String(Math.ceil(q.member/2)));
    const names = await page.locator("#pairDetail tbody th").allTextContents();
    const slots = [String(q.seed),String(q.partner)];
    assert.deepEqual(names,q.member%2 ? slots : slots.reverse());
    const back = page.locator('#pairDetail [data-example="'+name+'"]');
    assert((await back.innerText()).includes(String(q.seed)));
    await back.click();
    assert.equal(params(page).to,"replay");
    for (const field of ["case","order","tick"]) assert.equal(params(page)[field],paused[field]);
    batch();
  }
  await page.locator("#pathDetail summary").click();
  await page.locator("#pairs summary").click();
  await settle(page);
  assert(checked > 0 && soft > 0 && miss > 0);
  console.log("Example gauge frames",checked,"landings",soft,"misses",miss);
}

async function playback(page) {
  await open(page, "lang=en&tick=0");
  await page.locator("#play").click();
  await page.waitForFunction(() => Number(document.querySelector("#tick").value) > 0);
  if ((await page.locator("#play").innerText()).includes("Pause")) await page.locator("#play").click();
  assert(!(await page.locator("#play").innerText()).includes("Pause"));
  const current = params(page);
  assert(Number(current.tick)>0);
  await page.locator("#prev").click();
  assert.equal(Number(params(page).tick),Number(current.tick)-1);
  await page.locator("#next").click();
  assert.equal(params(page).tick,current.tick);
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.locator("#tick").press("End");
  assert(await page.locator("#next").isDisabled());
  await page.locator("#play").click();
  assert.equal(params(page).tick,"0");
  await page.waitForFunction(() => Number(document.querySelector("#tick").value)>0);
  assert.equal(await page.evaluate(() => document.getAnimations().length),0);
  await page.locator("#language").click();
  assert(!(await page.locator("#play").innerText()).includes("暂停"));
  await page.emulateMedia({reducedMotion:"no-preference"});
}

async function readings(page) {
  await open(page,"lang=en&split=NH06");
  const measurements = await page.evaluate(() => {
    const grid = document.querySelector("#splitGrid");
    return [...grid.querySelectorAll("input")].map(input => {
      input.click();
      return {
        name:input.value, compact:input.nextElementSibling.querySelector(".number").innerText,
        gap:document.querySelector("#splitDetail h3 .number").innerText,
        content:document.querySelector("#splitDetail").innerText
      };
    });
  });
  assert.equal(measurements.length,36);
  for (const [i,m] of measurements.entries()) {
    const row = primary.rows[i];
    assert.equal(m.name, row.split);
    assert.equal(m.compact, signed(row.delta,primary.split_denominator,4));
    assert.equal(m.gap,signed(row.delta,primary.split_denominator));
    for (const v of [row.live,row.peer]) assert(m.content.includes(percent(v,primary.split_denominator)));
    assert(m.content.includes(row.signs.join(" / ")));
  }
  await page.locator("#lessonDetail summary").click();
  await page.locator("#previousFrame summary").click();
  for (const [i, entry] of data.analysis.curves.entries()) {
    await page.locator("#frame").evaluate((e,t) => {
      e.value = String(t);
      e.dispatchEvent(new Event("input"));
    },i);
    const points = await page.locator("#atFrame tbody tr td:last-child").allTextContents();
    assert.deepEqual(points,["J","S"].map(k => signed(entry[k].delta,entry[k].denominator,4)));
    const earlier = data.historical.curves[i];
    const prior = await page.locator("#shAtFrame tbody tr td:last-child").allTextContents();
    assert.deepEqual(prior,["J","S"].map(k => signed(earlier[k].delta,earlier[k].denominator,4)));
    assert((await page.locator("#shStep").innerText()).includes(earlier.steps.toLocaleString("en-US")));
    assert.equal(params(page).frame,String(i));
    for (const key of ["step","draw"]) {
      await page.locator("#lessonUnit").selectOption(key);
      const rates = await page.locator("#lessons tbody td").allTextContents();
      const expected = [];
      for (const [b,n] of [107,89,71,53,35].entries()) for (const arm of ["live","peer"]) {
        const profile = data.practice.course[arm];
        expected.push(i ? (100*profile[key][i-1][b]).toFixed(2)+"%" : "–");
        expected.push((100*(profile.J[i][b]/(n*720))).toFixed(2)+"%");
      }
      assert.deepEqual(rates,expected);
    }
  }
  await page.locator("#lessonDetail summary").click();
  await page.locator("#previousFrame summary").click();
  await page.locator("#previousRanks summary").click();
  for (const scope of ["tie","empty","both"]) {
    await page.locator("#scope").selectOption(scope);
    const rows = await page.locator("#orderTable tbody tr").evaluateAll(list =>
      list.map(tr => [...tr.cells].map(td => td.innerText.trim())));
    assert.equal(rows.length,7);
    const oldRows = await page.locator("#shOrders tbody tr").evaluateAll(list =>
      list.map(tr => [...tr.cells].map(td => td.innerText.trim())));
    assert.equal(oldRows.length,7);
    for (const [i,priority] of orders.entries()) {
      const gaps = data.historical.margins.map(r => r.ordered[0][i]-r.ordered[1][i]);
      const ranks = data.historical.margins.map((r,j) => 1+r.deltas.filter(d => d > gaps[j]).length);
      assert.deepEqual(oldRows[i], [priority,...gaps.map(v => signed(v)), ranks.join(" → ")]);
    }
    for (const [j,t] of data.analysis.margins.entries()) {
      const expected = t.scopes[scope];
      for (const [i,row] of expected.orders.entries()) {
        assert.equal(rows[i][0],row.order);
        assert.equal(rows[i][1+j],signed(row.delta));
      }
      assert.equal(rows[6][1+j],signed(expected.joint.delta));
    }
  }
  await page.locator("#previousRanks summary").click();
  await page.locator("#priorityLimits summary").click();
  const failed = await page.locator("#missKinds tbody tr").evaluateAll(
    list => list.map(tr => [...tr.cells].slice(1).map(c => c.innerText)));
  assert.equal(failed.length,5);
  for (const [j,key] of ["live","peer"].entries()) {
    const classes = data.independent.classifications[key].final;
    const actual = ["mixed","divergent_miss","unique_miss","forced_miss"].map(kind => classes[kind] ?? 0);
    actual.push(data.analysis.events[key].unattained.total);
    assert.deepEqual(failed.map(row => row[j]),actual.map(v => v.toLocaleString("en-US")));
  }
  await page.locator("#priorityLimits summary").click();
  assert.equal(await page.locator("#plot polyline").count(),2);
  await page.locator("#plot").click({position:{x:46,y:57}});
  assert.equal(params(page).frame,"0");
  await page.locator("#bucketReview summary").click();
  const sensitivityRows = await page.locator("#bucketOmissions tbody tr").evaluateAll(
    list => list.map(tr => [...tr.cells].map(c => c.innerText)));
  assert.equal(sensitivityRows.length,5);
  for (const [i, {width, final}] of data.analysis.buckets.entries()) {
    const omit = data.grouped.bucket[i];
    assert.deepEqual(sensitivityRows[i], ["B"+(i+1),String(width),String(final.delta),
      signed(final.delta,5*final.denominator),signed(...omit.value),omit.signs.join(" / ")]);
  }
  const biggest = data.analysis.buckets.reduce((a,b) =>
    Math.abs(a.final.delta)*b.width >= Math.abs(b.final.delta)*a.width ? a : b);
  const headline = await page.locator("#bucketEffect").innerText();
  const chosen = sensitivityRows[biggest.bucket-1];
  assert([chosen[0],...chosen.slice(3)].every(x=>headline.includes(x)),headline);
  await page.locator("#bucketReview summary").click();
  if (data.clock) {
    const {analysis,practice,bootstrap_J} = data.clock;
    const point = analysis.curves[20].J, gate = practice.pooled;
    const fixedText = await page.locator("#fixed").innerText();
    for (const word of [percent(point.b), signed(point.delta), point.signs.join(" / "),
      ...bootstrap_J.interval.map(x=>signed(x)), practice.matched_splits+" of 36"]) {
      assert(fixedText.includes(word), word);
    }
    await page.locator("#clockDetails summary").click();
    const observed = await page.locator("#clockRows tbody tr").evaluateAll(
      list=>list.map(tr=>[...tr.cells].map(c=>c.innerText)));
    const people = primary.rows.map(r=>r.split);
    const overall = [gate.draw.mean_tv,gate.draw.max_gap,gate.step.mean_tv,gate.step.max_gap];
    assert.equal(observed.length,37);
    for (const [i,row] of observed.entries()) {
      const values = i ? practice.by_split[i-1].values : overall;
      const gap = i ? signed(point.split[i-1],primary.split_denominator) : signed(point.delta);
      const ok = Math.max(values[0],values[2])<=.030 && Math.max(values[1],values[3])<=.015;
      assert.deepEqual(row,[i ? people[i-1] : "All",gap,...values.map(x=>x.toFixed(8)),ok?"Pass":"Fail"]);
    }
    await page.locator("#clockDetails summary").click();
  }
  for (const [j, coordinate] of [[15,1,6],[15,-4,8],[4,1,3]].entries()) {
    const known = data.prior.find(p => p.start.toString() === coordinate.toString());
    assert(known);
    const row = page.locator("#prior tbody tr").nth(j+1);
    const claim = await row.innerText();
    assert(claim.includes(signed(...known.final.value)));
    assert(claim.includes(known.final.signs.join(" / ")));
    await row.locator("button").click();
    assert.equal(params(page).case, "prior_"+(j+1));
    assert.equal(params(page).to,"replay");
  }
  batch();
}

async function pairs(page) {
  await open(page,"lang=en&split=NH34&pair=10&to=pairs");
  const load = name => {
    const [fields, ...rows] = read("replication_"+name+".csv").toString("utf8").trimEnd().split("\n");
    const keys = fields.split(",");
    return rows.map(row => Object.fromEntries(row.split(",").map((v, i) => [keys[i],v])));
  };
  const people = load("students");
  const drops = load("omissions").filter(r => r.omitted === "dyad" && r.measure === "final");
  const chosen = page.locator("#pairGrid input:checked");
  assert.equal(await chosen.inputValue(),"10");
  assert((await page.locator("#pairDetail h3").innerText()).includes("NH34"));
  await chosen.focus();
  await page.keyboard.press("ArrowLeft");
  assert.equal(params(page).pair,"9");
  await page.locator("#language").click();
  assert.equal(await chosen.inputValue(),"9");
  assert((await page.locator("#pairDetail h3").innerText()).includes("第 9 对"));
  await page.reload();
  await ready(page);
  assert.equal(await chosen.inputValue(),"9");
  assert(await page.locator("#pairGrid").isVisible());
  await page.locator("#language").click();
  let n = 0;
  for (const [i,row] of primary.rows.entries()) {
    const group = await page.evaluate(i => {
      document.querySelectorAll("#splitGrid input")[i].click();
      return [...document.querySelectorAll("#pairGrid input")].map(e => {
        e.click();
        const info = document.querySelector("#pairDetail");
        return {
          title:info.querySelector("h3").textContent, amount:info.querySelector(".number").textContent,
          mini:e.nextElementSibling.querySelector(".number").textContent,
          impact:info.querySelector(".pair-impact").textContent,
          rows:[...info.querySelectorAll("tbody tr")].map(r => [...r.cells].map(c=>c.textContent))
        };
      });
    },i);
    assert.equal(group.length,10);
    for (const [j,detail] of group.entries()) {
      const omitted = drops[n];
      const students = people.slice(n*2,n*2+2);
      assert.equal(omitted.split,row.split);
      assert.equal(+omitted.dyad,j+1);
      const gap = p => +p.live_final - +p.peer_final;
      const d = +students[0].denominator;
      const both = gap(students[0])+gap(students[1]);
      assert(detail.title.startsWith(row.split+" · Pair "+(j+1)));
      assert.equal(detail.amount,signed(both,2*d));
      assert.equal(detail.mini,signed(both,2*d,4));
      assert.deepEqual(detail.rows,students.map(p=>[p.seed,(100*p.live_final/d).toFixed(4)+"%",
        (100*p.peer_final/d).toFixed(4)+"%",signed(gap(p),d,4)]));
      assert(detail.impact.includes(signed(row.delta-both,18*d)+" pp in "+row.split));
      assert(detail.impact.includes(signed(+omitted.remaining_delta,+omitted.denominator)+" pp overall"));
      assert(detail.impact.includes([omitted.wins,omitted.ties,omitted.losses].join(" / ")));
      n++;
    }
    batch();
  }
  assert.equal(n,360);
  for (const key of ["students","omissions"]) {
    const name = "replication_"+key+".csv";
    assert.deepEqual(await download(page,'#pairs [data-file="'+key+'"]',name),read(name));
  }
  await page.locator("#pairs summary").click();
  await settle(page);
  assert.equal(params(page).pair,undefined);
  assert.equal(params(page).to,"splits");
  console.log(n,"reciprocal pairs matched 720 student records and every final dyad omission");
}

async function navigation(page) {
  await open(page,"lang=en&case=prior_2&order=210&tick=0&split=NH27&frame=6&scope=empty");
  assert.equal(await page.locator("#case").inputValue(),"prior_2");
  assert.equal(await page.locator("#scope").inputValue(),"empty");
  assert.equal(await page.locator("#splitGrid input:checked").inputValue(),"NH27");
  for (const [key,lang] of [["zh","zh-CN"],["en","en"]]) {
    const old = params(page);
    await page.locator("#language").click();
    await ready(page);
    assert.equal(await page.locator("html").getAttribute("lang"),lang);
    assert.deepEqual(params(page),{...old,lang:key});
    assert.equal(await page.locator("#priorities input:checked").inputValue(),"210");
    assert.equal(await page.locator("#frame").inputValue(),"6");
    assert.equal(await page.locator("#case").inputValue(),"prior_2");
    assert.equal(await page.locator("#tick").inputValue(),"0");
  }
  for (const name of ["replay","splits","history","sensitivity","evidence","outcome","buckets"]) {
    const target = page.locator('[data-jump="'+name+'"]');
    assert.equal(await target.count(), name === "splits" ? 2 : 1);
    await target.first().click();
    assert.equal(params(page).to,name);
    assert.equal(await page.evaluate(() => document.activeElement.id),name);
  }
  const before = params(page);
  await page.reload({waitUntil:"load"});
  await ready(page);
  assert.deepEqual(params(page),before);
  assert.equal(await page.evaluate(() => document.activeElement.id),"buckets");
  assert(await page.locator("#bucketOmissions table").isVisible());
  await page.locator("#bucketReview summary").click();
  await page.waitForFunction(() => new URLSearchParams(location.hash.slice(1)).get("to") === "sensitivity");
  assert(!await page.locator("#bucketOmissions table").isVisible());
  await page.evaluate(() => {
    Object.defineProperty(navigator,"clipboard",{configurable:true,
      value:{writeText:async s => { window.copiedCase = s; }}});
  });
  await page.locator("#copy").click();
  const copied = await page.evaluate(() => window.copiedCase);
  assert(copied.startsWith("replication.html#lang=en&case=prior_2"));
  assert(!copied.includes("/") && !copied.includes("\\"));
  await page.goto(new URL(copied,base).href);
  await ready(page);
  assert.equal(params(page).to,"replay");
  await page.evaluate(() => {
    Object.defineProperty(navigator,"clipboard",{configurable:true,value:undefined});
  });
  await page.locator("#copy").click();
  assert.equal(await page.locator("#copyFallback").inputValue(),copied);
  assert(await page.locator("#copyFallback").isVisible());
  if (data.clock) {
    await open(page,"lang=zh&to=fixed");
    assert.equal(await page.evaluate(()=>document.activeElement.id),"fixed");
    assert(await page.locator("#clockRows table").isVisible());
    await page.locator("#language").click();
    assert.equal(params(page).to,"fixed");
    assert(await page.locator("#clockRows table").isVisible());
    await page.locator("#clockDetails summary").click();
    await page.waitForFunction(()=>new URLSearchParams(location.hash.slice(1)).get("to")==="practice");
  }
}

async function keyboard(page) {
  await page.goto("about:blank");
  await open(page,"lang=zh&case=prior_1&order=012&tick=0&split=NH01");
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement.className),"skip");
  await page.keyboard.press("Enter");
  assert.equal(await page.evaluate(() => document.activeElement.id),"content");
  await page.locator("#priorities input:checked").focus();
  await page.keyboard.press("ArrowRight");
  assert.equal(params(page).order,"021");
  assert.equal(await page.evaluate(() => document.activeElement.value),"021");
  await page.locator("#splitGrid input:checked").focus();
  await page.keyboard.press("ArrowRight");
  assert.equal(params(page).split,"NH02");
  await page.locator("#tick").press("Home");
  assert.equal(params(page).tick,"0");
  await page.keyboard.press("ArrowRight");
  assert.equal(params(page).tick,"1");
  await page.locator("#frame").press("End");
  assert.equal(params(page).frame,"20");
  await page.locator("#pathDetail summary").press("Enter");
  assert(await page.locator("#decisions").isVisible());
  await page.keyboard.press("Space");
  assert(!await page.locator("#decisions").isVisible());
  const issue = await page.evaluate(() => {
    const controls = [...document.querySelectorAll("button, input, select, summary")];
    return controls.filter(e => e.offsetWidth && !e.textContent.trim() &&
      !e.getAttribute("aria-label") && !e.labels?.length).map(e => e.id);
  });
  assert.deepEqual(issue,[]);
}

async function downloads(page) {
  await open(page,"lang=en&case=prior_1&order=120");
  const entries = Object.keys(index.outputs).filter(name => name !== "replication.html");
  for (const name of entries) {
    const id = name === "replication.json" ? "json" : name.slice("replication_".length,-4);
    const raw = await download(page,'#fileButtons [data-file="'+id+'"]',name);
    assert.equal(sha(raw),index.outputs[name].sha256);
    assert.deepEqual(raw,read(name));
    batch();
  }
  const example = cases.prior_1;
  const caseData = JSON.parse(await download(page,"#caseJSON","prior_1-120.json"));
  assert.deepEqual(caseData,{...example,order:"120"});
  const csv = await download(page,"#caseCSV","prior_1-120.csv");
  const lines = csv.toString("utf8").trimEnd().split("\n").slice(1);
  let offset = 0;
  for (const arm of arms) {
    const trajectory = example.arms[arm].paths["120"];
    for (const move of trajectory.moves) {
      const record = lines[offset++].split(",");
      assert.equal(record[6],"120");
      assert.equal(record[7],arm);
      assert.deepEqual(record.slice(8,13).map(Number),[move.tick,...move.state,move.mask]);
      assert.deepEqual(record.slice(14,18).map(Number),[move.action,...move.after]);
      assert.equal(record[18],move.end);
      assert.equal(record[19],move.safe.join("/"));
      assert.equal(Number(record[20]), Number(move.tick === trajectory.fatal));
    }
  }
  assert.equal(offset,lines.length);
  console.log(entries.length,"whole files and two case downloads matched");
}

async function responsive(page) {
  for (const lang of ["zh","en"]) {
    await open(page,"lang="+lang);
    await page.locator("#pairs summary").click();
    for (const width of [320,375,540,768,951,1024,1180,1440]) {
      await page.setViewportSize({width,height:860});
      await settle(page);
      const result = await page.evaluate(() => {
        const rect = el => el.getBoundingClientRect();
        const important = ["#gap","#rates","#case","#scene","#captions","#gauges","#priorities","#tick",
          "#play","#first","#plot","#splitGrid","#pairGrid","#pairDetail","#frame","#scope","#fileButtons","#language"];
        const problems = [];
        for (const selector of important) {
          const el = document.querySelector(selector), b = rect(el);
          if (b.left < -1 || b.right > innerWidth+1 || b.width <= 0 || b.height <= 0) problems.push(selector);
        }
        for (const el of document.querySelectorAll("button,.band-label,.mini,.priority,.pair-score,#gauges>div")) {
          if (el.clientWidth && el.scrollWidth > el.clientWidth + 2) problems.push(el.textContent.trim());
        }
        const buttons = [...document.querySelectorAll("#priorities label")];
        for (let i=1;i<buttons.length;i++) {
          if (rect(buttons[i-1]).right > rect(buttons[i]).left) problems.push("priority overlap");
        }
        return {width:innerWidth,body:document.documentElement.scrollWidth,problems,
          chartWidth:rect(document.querySelector("#plot")).width,
          stacked:rect(document.querySelector(".overview")).bottom <= rect(document.querySelector(".replay")).top+1};
      });
      assert.equal(result.width,width);
      assert(result.body <= width+1,JSON.stringify(result));
      assert.deepEqual(result.problems,[],JSON.stringify(result));
      assert(result.chartWidth > 225);
      assert.equal(result.stacked,width <= 950);
      if ([320,375,768,1024,1440].includes(width)) {
        await page.evaluate(() => window.scrollTo({top:0,behavior:"instant"}));
        await settle(page);
        await picture(page,lang+"-"+width);
        if (width === 320) await picture(page,lang+"-replay-320","#replay");
        if ([320,1440].includes(width)) await picture(page,lang+"-pairs-"+width,"#pairs");
      }
      batch();
    }
    if (flag("screens")) {
      const height = await page.locator(".opening").evaluate(e => Math.ceil(scrollY+e.getBoundingClientRect().bottom+18));
      assert(height>600 && height<1280, String(height));
      await page.setViewportSize({width:1440,height});
      await page.evaluate(() => window.scrollTo({top:0,behavior:"instant"}));
      await settle(page);
      await picture(page,lang);
      for (const name of ["splits","history","sensitivity","practice","evidence"]) {
        await picture(page,lang+"-"+name,"#"+name);
        batch();
      }
    }
    await page.locator("#pairs summary").click();
    await settle(page);
  }
  await page.setViewportSize({width:1366,height:768});
}

async function errors(page) {
  await open(page,"lang=en");
  await page.goto(base+"#lang=zh&case=invalid");
  await wait(page);
  assert.equal(await page.locator("html").getAttribute("lang"),"zh-CN");
  assert.match(await page.locator("#problemHelp").innerText(),/不计作着陆失败/);
  await page.locator("#language").click();
  assert.match(await page.locator("#problemHelp").innerText(),/failed landing/);
  await page.locator("#reset").click();
  await ready(page);
  await page.locator("#language").click();
  for (const problem of ["case=invalid","split=SH01","pair=0","pair=11","pair=01","order=100","tick=-1","frame=21","frame=00",
       "tick=99","scope=all","order=012&order=120","extra=unknown","case=__proto__"]) {
    await page.goto(base+"#lang=en&"+problem);
    await wait(page);
    assert(!await page.locator("#content").isVisible(),problem);
    assert(await page.locator("#problem").isVisible(),problem);
    assert.match(await page.locator("#problemHelp").innerText(),/failed landing/);
    assert(await page.locator("#reset").isVisible());
    await page.locator("#reset").click();
    await ready(page);
    assert.equal(params(page).lang,"en");
    batch();
  }
}

async function temporary(page, raw, inspect) {
  const folder = fs.mkdtempSync(path.join(scratch,"offline-"));
  assert(fs.realpathSync(folder).startsWith(scratch+path.sep));
  const file = path.join(folder,"replication.html");
  try {
    fs.writeFileSync(file,raw,{flag:"wx"});
    await page.goto(pathToFileURL(file).href+"#lang=en");
    await inspect();
  } finally {
    await page.goto("about:blank");
    if (fs.existsSync(file)) fs.unlinkSync(file);
    fs.rmdirSync(folder);
  }
}

async function portable(page) {
  const pageText = read("replication.html").toString("utf8");
  await temporary(page,pageText,async () => {
    await ready(page);
    const exported = await download(page,'#fileButtons [data-file="json"]',"replication.json");
    assert.equal(sha(exported),index.outputs["replication.json"].sha256);
    await page.locator("#priorities label").last().click();
    assert.equal(params(page).order,"210");
  });
  for (const name of ["findings","downloads"]) {
    const marker = '<script type="application/json" id="'+name+'">';
    const at = pageText.indexOf(marker)+marker.length;
    assert(at > marker.length && pageText[at] === "{");
    const broken = pageText.slice(0,at)+" "+pageText.slice(at);
    await temporary(page,broken,async () => {
      await wait(page);
      assert(await page.locator("#problem").isVisible());
      assert(!await page.locator("#reset").isVisible());
      assert(!await page.locator("#content").isVisible());
      assert.match(await page.locator("#problemTitle").textContent(),/verification failed/);
      assert((await page.locator("#problemCode").textContent()).includes(name));
    });
    batch();
  }
  // Even replacing the embedded hash must not turn a wrong split count into a result.
  const decoded = JSON.parse(read("replication.json"));
  const before = read("replication.json").toString("utf8").trimEnd();
  const fragment = '"student_signs":['+decoded.primary.student_signs.join(",")+']';
  const after = before.replace(fragment,'"student_signs":[721,0,0]');
  assert.notEqual(before,after);
  const broken = pageText.replace(before,()=>after).replace(sha(before),sha(after));
  await temporary(page,broken,async () => {
    await wait(page);
    assert(await page.locator("#problem").isVisible());
    assert(!await page.locator("#content").isVisible());
    assert(!await page.locator("#reset").isVisible());
  });
  console.log("Portable file and three corrupt copies checked, temporary copy bytes", Buffer.byteLength(pageText));
}

async function noscript(page) {
  const context = await page.context().browser().newContext({
    offline:true, javaScriptEnabled:false, serviceWorkers:"block", viewport:{width:320,height:740}
  });
  const external = [];
  context.on("request", request => {
    if (/^https?:/i.test(request.url())) external.push(request.url());
  });
  try {
    const reader = await context.newPage();
    reader.setDefaultTimeout(8000);
    await reader.goto(base, {waitUntil:"load"});
    const summary = reader.locator("noscript article");
    assert(await summary.isVisible());
    const plain = await summary.innerText();
    assert(plain.includes("当前为静态摘要") && plain.includes("Enable JavaScript"));
    for (const arm of arms) assert(plain.includes(percent(primary[arm])));
    for (const count of [primary.delta, ...primary.bootstrap.interval]) {
      const pp = (count >= 0 ? "+" : "-") + (Math.abs(count)*100/primary.denominator).toFixed(6);
      assert(plain.includes(pp));
    }
    assert(plain.includes(primary.signs.join(" / ")));
    assert(plain.includes("同一物理题库") && plain.includes("same task pool"));
    assert.equal(plain.includes("Replication criteria met"), primary.reason === "replicated");
    for (const id of ["loading","language","content","problem"]) {
      assert(!await reader.locator("#"+id).isVisible());
    }
    assert.deepEqual(external, []);
    assert(await reader.locator("body").evaluate(e => e.scrollWidth <= 321));
  } finally {
    await context.close();
  }
}

const handlers = {basic,readings,pairs,navigation,keyboard,flights,playback,responsive,downloads,errors,portable,noscript};
const modes = option("mode","basic").split(",");
assert(modes.length && modes.every(x => Object.hasOwn(handlers,x)) && new Set(modes).size === modes.length);
browserTest(async page => {
  measure();
  for (const name of modes) {
    guard();
    await handlers[name](page);
    measure();
    batch();
    console.log("Passed",name);
  }
  console.log("Browser scratch sampled high water",observedPeak,"bytes, most files",mostFiles);
  finish();
}).catch(error => {
  console.error(error);
  process.exitCode = 1;
});

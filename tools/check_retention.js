/* Offline desktop and narrow-screen checks against the generated file, with real downloads. */
"use strict";
const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
const assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url");
const {root,batch,guard,finish,flag,option}=require("./orders_limits");
const {browserTest,settle}=require("./study_browser");
const scratch=path.join(root,".work","retention-browser");
fs.mkdirSync(scratch,{recursive:true});
assert(fs.realpathSync(scratch).startsWith(root+path.sep));
for(const key of ["TEMP","TMP","TMPDIR"])process.env[key]=scratch;
const report=path.join(root,flag("preview")?".work/round7/preview":"report");
const read=name=>fs.readFileSync(path.join(report,name));
const sha=raw=>crypto.createHash("sha256").update(raw).digest("hex");
const index=JSON.parse(read("retention_index.json")), data=JSON.parse(read("retention.json"));
const {examples,case_checks:cases}=data.diagnostics;
const base=pathToFileURL(path.join(report,"retention.html")).href;
const machine=flag("edge")?"edge":"chrome";
const modes=option("mode","basic").split(",");
const screens=path.join(root,".work","round7","screens");
const known=["basic","cases","controls","playback","responsive","language","downloads","portable","errors","results",
  "keyboard","links","column"];
assert(modes.length && modes.every(k=>known.includes(k)) && new Set(modes).size===modes.length);
assert.equal(sha(read("retention.html")),index.outputs["retention.html"].sha256);
assert.equal(sha(read("retention.json")),index.outputs["retention.json"].sha256);
const params=page=>Object.fromEntries(new URLSearchParams(new URL(page.url()).hash.slice(1)));
const toCase=(key,lang)=>base+cases[key].link.slice("retention.html".length)+"&lang="+lang;
async function ready(page){
  guard();
  await page.waitForSelector('#viewer[aria-busy="false"]',{state:"attached"});
  await settle(page);
  assert.equal(await page.locator("#unknown").isVisible(),false,await page.locator("#unknown").innerText());
  assert(await page.locator("#main").isVisible());
  assert.equal(await page.locator(".grid").count(),2);
  assert.equal(await page.locator(".cell").count(),336);
  assert.equal(await page.locator(".cell.selected").count(),1);
  assert.equal(await page.locator("#flight [data-vehicle]").count(),2);
  assert.equal(await page.locator(".cell.current").count(),16);
  guard();
}
async function initial(page,url=base+"#lang=zh"){
  await page.goto(url,{waitUntil:"load"});
  await ready(page);
}
async function snap(page,name,selector=null) {
  if(!flag("screens"))return;
  guard();
  if(!selector && (name==="zh" || name==="en")){
    await page.evaluate(()=>window.scrollTo({top:0,behavior:"instant"}));
    await settle(page);
    assert.equal(await page.evaluate(()=>window.scrollY),0);
    const height=await page.locator("#viewer").evaluate(el=>Math.ceil(el.getBoundingClientRect().bottom)+20);
    assert(height>720 && height<1250);
    await page.setViewportSize({width:page.viewportSize().width,height});
    await settle(page);
  }
  fs.mkdirSync(screens,{recursive:true});
  assert(fs.realpathSync(screens).startsWith(root+path.sep));
  const target=selector?page.locator(selector):page;
  const out=path.join(screens,"retention-"+machine+"-"+name+".png");
  await target.screenshot({path:out,animations:"disabled"});
}
async function select(page,id,value) {
  await page.locator("#"+id).selectOption(String(value));
  await ready(page);
  assert.equal(await page.locator("#"+id).inputValue(),String(value),id);
}
async function preset(page,key){
  const short=page.locator('[data-example="'+key+'"]');
  if(await short.count())await short.click();
  else await page.locator("#more").selectOption(key);
  await ready(page);
  assert(new URL(page.url()).hash.startsWith(cases[key].link.slice("retention.html".length)+"&"),key);
}
async function download(page,selector,name){
  guard();
  const pending=page.waitForEvent("download");
  await page.locator(selector).click();
  const file=await pending;
  assert.equal(file.suggestedFilename(),name);
  const stream=await file.createReadStream(), chunks=[];
  for await (const chunk of stream)chunks.push(chunk);
  assert.equal(await file.failure(),null);
  await file.delete();
  guard();
  return Buffer.concat(chunks);
}
async function replay(page,expected=null){
  const json=await download(page,"#case-json","retention_flights.json");
  if(expected)assert.equal(sha(json.subarray(0,-1)),expected.sha256);
  const caseData=JSON.parse(json);
  for(const [k,v] of Object.entries(params(page)))if(k!=="lang")assert.equal(String(caseData.selection[k]),v,k);
  const cells=await page.locator(".cell").evaluateAll(items=>items.map(x=>
    [x.dataset.key,Number(x.dataset.frame),Number(x.dataset.row),Number(x.classList.contains("hit")),x.textContent]));
  for(const [arm,t,j,v,content] of cells) {
    const h=caseData.series[arm];
    const want=j<6?(h.masks[t]>>j)&1:j===6?h.J[t]:h.S[t];
    assert.equal(v,want);
    assert.equal(content,want?"✓":j===7?"–":"×");
  }
  return caseData;
}
async function layout(page){
  const gaps=await page.evaluate(()=>{
    const issues=[];
    if(document.documentElement.scrollWidth>innerWidth+1)issues.push("page overflow");
    for(const el of document.querySelectorAll(".grid,.comparator,.tools,.arm-head,.history,.filters,.legend,.section-line,.transport,.top-line,.stats,.examples,.tray,.chart-card,.scrub,.gauges,.captions")){
      if(el.offsetWidth && el.scrollWidth>el.clientWidth+2)issues.push([el.className,el.scrollWidth,el.clientWidth]);
    }
    for(const el of document.querySelectorAll("button:not(.cell)")){
      if(el.offsetWidth && el.scrollWidth>el.clientWidth+2)issues.push([el.id||el.textContent,el.scrollWidth,el.clientWidth]);
    }
    return issues;
  });
  assert.deepEqual(gaps,[]);
}
async function basic(page) {
  await initial(page);
  await layout(page);
  assert.equal(params(page).lang,"zh");
  const live=await replay(page,cases.help);
  assert.equal(live.series.live.J[20],1);
  assert.equal(live.series.peer.J[20],0);
  assert((await page.locator("#stats").innerText()).includes("0.139413"));
  await snap(page,"zh");
  await page.locator("#language").click();
  await ready(page);
  assert.equal(params(page).lang,"en");
  await layout(page);
  await snap(page,"en");
  await page.locator("#steps summary").click();
  await settle(page);
  assert((await page.locator("#step-list td").count())>0);
  await page.locator("#steps summary").click();
  await page.locator(".how summary").click();
  assert.equal(await page.locator("#instructions p").count(),5);
}
async function caseChecks(page){
  await initial(page,toCase("harm","zh"));
  let examplesSeen=0;
  for(const key of Object.keys(examples)) {
    await preset(page,key);
    assert.equal(await page.locator("#more").inputValue(),"");
    if(key==="challenge")assert(await page.locator("#match-caption").isVisible());
    if(key==="harm" || key==="split_harm")assert(await page.locator("#match-caption").isHidden());
    const result=await replay(page,cases[key]);
    const s=result.selection;
    assert.equal(result.first_between,cases[key].first_between);
    assert.equal(result.series[s.arm].last_loss,cases[key].last_loss);
    assert.equal(result.series[s.arm].first_selected,cases[key].first_selected);
    examplesSeen++;batch();
  }
  console.log(examplesSeen,"complete addresses matched the Python histories");
}
async function controls(page){
  await initial(page);
  await select(page,"comparison","clock");
  await select(page,"split",params(page).split==="SH04"?"SH09":"SH04");
  const list=await page.locator("#seed option").evaluateAll(items=>items.map(x=>x.value));
  assert.equal(list.length,20);
  await select(page,"seed",list[19]);
  await select(page,"bucket","1");
  await select(page,"start",106);
  await select(page,"scope","tie");
  await select(page,"order","120");
  await page.locator('.cell[data-key="clock"][data-row="4"][data-frame="3"]').click();
  await ready(page);
  assert.equal(params(page).frame,"3");
  assert.equal(params(page).arm,"clock");
  assert.equal(params(page).order,"201");
  await page.locator(".cell.selected").focus();
  await page.keyboard.press("ArrowDown");await ready(page);
  assert.equal(params(page).order,"210");
  await page.keyboard.press("ArrowLeft");await ready(page);
  assert.equal(params(page).frame,"2");
  await page.keyboard.press("Home");await ready(page);
  assert.equal(params(page).frame,"0");
  await page.keyboard.press("End");await ready(page);
  assert.equal(params(page).frame,"20");
  await page.locator("#prev-frame").click();await ready(page);
  assert.equal(params(page).frame,"19");
  await page.locator("#next-frame").click();await ready(page);
  const x=await replay(page);
  assert.deepEqual(x.arms,["live","clock"]);
  await select(page,"comparison","joint");
  assert.equal(await page.locator("#split option").count(),16);
  assert.equal(await page.locator("#seed option").count(),6);
  assert.equal(await page.locator("#start option").count(),2);
  assert(await page.locator("#bucket").isDisabled());
  await select(page,"split","SC16");
  await select(page,"scope","empty");
  const ids=await page.locator("#start option").evaluateAll(items=>items.map(x=>x.value));
  await select(page,"start",ids[1]);
  const y=await replay(page);
  assert.deepEqual(y.selection.start,[15,-4,8]);
  assert.deepEqual(y.arms,["live","joint"]);
  await select(page,"comparison","peer");
  await select(page,"scope","both");
  assert.equal(await page.locator("#split option").count(),36);
  assert.equal(await page.locator("#bucket option").count(),5);
  assert.equal(await page.locator("#order option").count(),6);
}
async function playback(page){
  await initial(page);
  const x=await replay(page,cases.help);
  const arm=x.selection.arm, q=x.series[arm];
  assert.notEqual(x.first_between,null);
  await page.locator("#first").click();
  assert.equal(Number(await page.locator("#tick").inputValue()),x.first_between);
  await page.locator("#prev").click();
  assert.equal(Number(await page.locator("#tick").inputValue()),x.first_between-1);
  await page.locator("#next").click();
  await page.locator("#within").click();
  assert.equal(await page.locator("#within").getAttribute("aria-pressed"),"true");
  assert.equal(await page.locator("#first").isDisabled(),q.first_selected===null);
  if(q.first_selected!==null)assert.equal(Number(await page.locator("#tick").inputValue()),q.first_selected);
  await page.locator("#tick").focus();await page.keyboard.press("Home");
  await page.locator("#play").click();
  await page.waitForFunction(()=>Number(document.getElementById("tick").value)>=1);
  if((await page.locator("#play").innerText()).includes("暂停"))await page.locator("#play").click();
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.locator("#tick").focus();await page.keyboard.press("Home");
  await page.locator("#play").click();
  await settle(page);
  assert.equal(await page.locator("#flight").evaluate(el=>el.getAnimations({subtree:true}).length),0);
  await preset(page,"recovered");
  const r=await replay(page,cases.recovered);
  const selected=r.selection.arm, lost=r.series[selected].last_loss;
  assert.notEqual(lost,null);
  await page.locator('[data-marker="'+selected+'"]').nth(1).click();await ready(page);
  assert.equal(Number(params(page).frame),lost);
  assert.equal(params(page).arm,selected);
  await page.locator('[data-marker="'+selected+'"]').nth(2).click();await ready(page);
  assert.equal(Number(params(page).frame),r.series[selected].durable);
}
async function responsive(page){
  await initial(page,toCase("harm","zh"));
  for(const [w,h] of [[1440,900],[1280,800],[1024,768],[960,768],[820,880],[600,750],[390,844],[360,800],[320,640]]){
    await page.setViewportSize({width:w,height:h});
    await page.evaluate(()=>scrollTo(0,0));
    await settle(page);
    for(const lang of ["zh","en"]){
      if(params(page).lang!==lang){await page.locator("#language").click();await ready(page);}
      try{await layout(page);}catch(e){console.error("Layout at",w,h,lang);throw e;}
      if(w===390 || w===1440)await snap(page,lang+"-"+w);
    }
    if(w===390){
      await page.locator(".replay").scrollIntoViewIfNeeded();
      await snap(page,"narrow-flight",".replay");
    }
    batch();
  }
}
async function column(page) {
  await page.setViewportSize({width:320,height:640});
  await initial(page,toCase("harm","en"));
  const panel=page.locator("#column-view");
  await page.locator("#column-title").click();
  async function compare() {
    await ready(page);
    await layout(page);
    assert(await panel.evaluate(el=>el.open));
    const selection=params(page);
    const buttons=await panel.locator("button").evaluateAll(nodes=>nodes.map(b=>{
      const {width,height}=b.getBoundingClientRect();
      const {pick,code}=b.dataset;
      const i=["012","021","102","120","201","210"].indexOf(code);
      const match=document.querySelector('.cell.current[data-key="'+pick+'"][data-row="'+i+'"]');
      return {width,height,pick,code,mark:b.querySelector("span").textContent,cell:match.textContent,
        pressed:b.getAttribute("aria-pressed")==="true",accessible:b.getAttribute("aria-label")};
    }));
    assert.equal(buttons.length,12);
    assert.equal(buttons.filter(b=>b.pressed).length,1);
    for(const b of buttons){
      assert(b.width>=36 && b.height>=48,"small column choice "+JSON.stringify(b));
      assert(b.accessible.includes(b.code));
      assert.equal(b.mark,b.cell);
      assert.equal(b.pressed,b.code===selection.order && b.pick===selection.arm);
    }
  }
  await compare();
  await snap(page,"320-column","#column-view");
  const button=page.locator('[data-pick="peer"][data-code="210"]');
  await button.focus();await page.keyboard.press("Enter");
  await compare();
  assert(await button.evaluate(b=>b===document.activeElement));
  assert.equal(params(page).order,"210");
  assert.equal(params(page).arm,"peer");
  await page.locator("#prev-frame").click();await compare();
  assert.equal(params(page).frame,"19");
  assert((await panel.innerText()).includes("38,000"));
  await page.locator("#language").click();await compare();
  assert((await panel.innerText()).includes("放大选中列"));
  await select(page,"comparison","joint");await compare();
  await page.locator('[data-pick="joint"][data-code="102"] span').click();
  await compare();
  assert.equal(params(page).arm,"joint");
  await replay(page);
}
async function language(page) {
  await initial(page,toCase("split_harm","en"));
  const before=await replay(page,cases.split_harm);
  await page.locator(".how summary").click();
  await page.locator("#steps summary").click();
  await settle(page);
  const visible=await page.locator("body").innerText();
  const foreign=visible.replace("中文","").match(/[\u3400-\u9fff]+/gu);
  assert.deepEqual(foreign,null,"untranslated text "+foreign);
  await page.locator("#language").click();await ready(page);
  assert.equal(await page.locator("html").getAttribute("lang"),"zh-CN");
  assert((await page.locator("#heading").innerText()).includes("着陆"));
  const after=await replay(page,cases.split_harm);
  assert.deepEqual(before,after);
  await page.reload();await ready(page);
  assert.equal(params(page).lang,"zh");
  assert.deepEqual(await replay(page,cases.split_harm),after);
}
async function keyboard(page) {
  await initial(page,toCase("recovered","en"));
  const focus=examples.recovered.arm;
  const target='[data-marker="'+focus+'"][data-phase="loss"]';
  const marker=page.locator(target);
  await marker.focus();
  await page.keyboard.press("Enter");
  await ready(page);
  assert(await marker.evaluate(el=>document.activeElement===el),"event marker lost focus");
  assert.equal(Number(params(page).frame),cases.recovered.last_loss);
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(()=>document.activeElement.dataset.phase),"durable");
  await page.keyboard.press("Space");
  await ready(page);
  assert.equal(Number(params(page).frame),cases.recovered.durable);
  const grid=page.locator(".cell.selected");
  await grid.focus();
  await page.keyboard.press("Home");await ready(page);
  assert.equal(params(page).frame,"0");
  await page.keyboard.press("ArrowLeft");
  assert.equal(params(page).frame,"0");
  await page.keyboard.press("ArrowRight");await ready(page);
  assert.equal(params(page).frame,"1");
  assert(await grid.evaluate(el=>el===document.activeElement && getComputedStyle(el).outlineStyle!=="none"));
  await page.keyboard.press("Tab");
  assert(await page.evaluate(()=>!document.activeElement.matches(".cell")),"grid should have one tab stop per arm");
  for(const lang of ["en","zh"]){
    if(params(page).lang!==lang){await page.locator("#language").click();await ready(page);}
    const audit=await page.evaluate(()=>{
      const unnamed=Array.from(document.querySelectorAll("button,select,input,summary")).filter(el=>
        el.getClientRects().length && !el.getAttribute("aria-label")?.trim() &&
        !(el.labels && Array.from(el.labels).some(x=>x.textContent.trim())) &&
        !(el.matches("summary,button") && el.textContent.trim())).map(el=>el.id||el.tagName);
      const ids=Array.from(document.querySelectorAll("[id]"), x=>x.id);
      const refs=Array.from(document.querySelectorAll("[aria-labelledby],[aria-describedby]")).flatMap(el=>
        ["aria-labelledby","aria-describedby"].flatMap(a=>el.getAttribute(a)?.split(" ")||[]));
      function luminance(color){
        const c=color.match(/[\d.]+/g).slice(0,3).map(x=>Number(x)/255)
          .map(y=>y<=0.04045?y/12.92:((y+0.055)/1.055)**2.4);
        return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2];
      }
      const ratios=Array.from(document.querySelectorAll("button.cell,.legend i"),el=>{
        const css=getComputedStyle(el), fg=luminance(css.color), bg=luminance(css.backgroundColor);
        return (Math.max(fg,bg)+0.05)/(Math.min(fg,bg)+0.05);
      });
      return {unnamed,duplicates:ids.filter((id,i)=>ids.indexOf(id)!==i),missing:refs.filter(id=>!ids.includes(id)),
              stops:Array.from(document.querySelectorAll(".grid"),g=>g.querySelectorAll('[tabindex="0"]').length),
              ratio:Math.min(...ratios)};
    });
    assert.deepEqual(audit.unnamed,[]);
    assert.deepEqual(audit.duplicates,[]);
    assert.deepEqual(audit.missing,[]);
    assert.deepEqual(audit.stops,[1,1]);
    assert(audit.ratio>=4.5,"grid or legend contrast "+audit.ratio);
    console.log(lang,"controls named, grid and legend minimum contrast",audit.ratio.toFixed(2));
    batch();
  }
  await page.emulateMedia({forcedColors:"active",reducedMotion:"reduce"});
  await page.setViewportSize({width:680,height:384});
  await grid.focus();
  await page.keyboard.press("End");await ready(page);
  await layout(page);
  assert(await grid.evaluate(el=>getComputedStyle(el).outlineStyle!=="none" && el.textContent.trim().length>0));
  await snap(page,"contrast",".history");
  await page.emulateMedia({forcedColors:"none",reducedMotion:"no-preference"});
  await page.setViewportSize({width:1366,height:768});
}
async function downloadChecks(page){
  await initial(page);
  const item=await replay(page,cases.help);
  const csv=await download(page,"#case-csv","retention_case.csv");
  const lines=csv.toString().trim().split("\n").map(s=>s.split(","));
  assert.equal(lines.length,43);
  for(const row of lines.slice(1)){
    const history=item.series[row[8]], t=Number(row[9])/2000;
    assert.equal(Number(row[16]),history.J[t]);
    assert.equal(Number(row[17]),history.S[t]);
    assert.equal(row.slice(10,16).reverse().join(""),history.masks[t].toString(2).padStart(6,"0"));
  }
  let downloaded=0;
  for(const [name,target] of Object.entries(index.outputs)){
    if(name==="retention.html")continue;
    const raw=await download(page,'button[data-download="'+name+'"]',name);
    assert.equal(raw.length,target.bytes);
    assert.equal(sha(raw),target.sha256);
    assert.deepEqual(raw,read(name));
    downloaded++;
    batch();
  }
  assert.equal(downloaded,15);
  console.log(downloaded,"exact file downloads plus current JSON and CSV");
}
async function temporary(raw,action){
  const directory=fs.mkdtempSync(path.join(scratch,"offline-"));
  const name=path.join(directory,"测试 study.html");
  assert(fs.realpathSync(directory).startsWith(fs.realpathSync(scratch)+path.sep));
  fs.writeFileSync(name,raw,{flag:"wx"});
  try{await action(pathToFileURL(name).href);}
  finally{fs.unlinkSync(name);fs.rmdirSync(directory);}
}
async function portable(page){
  await temporary(read("retention.html"),async href=>{
    await initial(page,href+"#lang=en");
    await preset(page,"harm");
    await replay(page,cases.harm);
    const name="retention_cases.csv";
    assert.deepEqual(await download(page,'button[data-download="'+name+'"]',name),read(name));
  });
}
async function links(page) {
  await initial(page,toCase("harm","zh"));
  await select(page,"comparison","clock");
  await select(page,"scope","empty");
  await select(page,"order","102");
  await page.locator("#frame").focus();
  await page.keyboard.press("Home");await ready(page);
  const original=await replay(page);
  const expected="retention.html"+new URL(page.url()).hash;
  // Never touch a user's clipboard. Check the string handed to the browser
  // and the visible fallback for a browser that denies clipboard access.
  await page.evaluate(()=>{
    Object.defineProperty(navigator,"clipboard",{configurable:true,value:{
      async writeText(s){document.body.dataset.captured=s;}
    }});
  });
  await page.locator("#copy").click();
  assert.equal(await page.locator("body").getAttribute("data-captured"),expected);
  await page.evaluate(()=>{Object.defineProperty(navigator,"clipboard",{configurable:true,value:undefined});});
  await page.locator("#copy").click();
  await page.waitForFunction(text=>window.getSelection().toString()===text,expected);
  assert.equal(await page.locator("#address").innerText(),expected);
  const localeFile=new URL(expected,base);
  assert.equal(localeFile.protocol,"file:");
  await page.goto("about:blank");
  await initial(page,localeFile.href);
  assert.deepEqual(await replay(page),original);
  await page.locator("#language").click();await ready(page);
  assert.equal(params(page).lang,"en");
  assert.deepEqual(await replay(page),original);
  await page.goto("about:blank");
  await initial(page,toCase("challenge","en"));
  await replay(page,cases.challenge);
  assert.equal(params(page).vs,"joint");
  console.log("Relative address, clipboard stub, denied-access fallback and SH/SC navigation OK");
}
async function errors(page){
  await initial(page);
  for(const hash of ["#frame=-1","#lang=en&lang=zh","#foo=missing",new URL(toCase("help","en")).hash.replace("frame=20","frame=99")]){
    await page.goto(base+hash);
    await page.waitForSelector("#unknown");
    assert(await page.locator("#main").isHidden());
    await page.locator("#reset").click();await ready(page);
  }
  const raw=read("retention.html").toString("utf8");
  for(const key of ["catalogue","findings","downloads"]){
    const part='<script type="application/json" id="'+key+'">';
    const altered=raw.replace(part,part+" ");
    assert.notEqual(raw.length,altered.length);
    await temporary(altered,async href=>{
      await page.goto(href);await page.waitForSelector("#unknown");
      assert(await page.locator("#main").isHidden());
      assert(await page.locator("#reset").isHidden());
      assert((await page.locator("#error").textContent()).includes(key));
    });
    batch();
  }
}
async function results(page) {
  await initial(page);
  await page.locator("nav [data-jump=results]").click();
  await settle(page);
  const rows=await page.locator("#interpretation tbody tr").evaluateAll(list=>
    list.map(tr=>Array.from(tr.cells,td=>td.innerText.trim())));
  const current=data.summary;
  const signed=x=>(x>0?"+":x<0?"−":"")+(Math.abs(x)*100/current.denominator).toFixed(6);
  for(const code of ["012","210"]){
    const i=current.orders.indexOf(code);
    const series=rows.find(r=>r[0]===code && r.length===3 && !r[2].includes("/"));
    assert.deepEqual(series,[code,...[3,20].map(t=>signed(current.margins[t].deltas[i]))]);
  }
  assert.deepEqual(rows.find(r=>r[0]==="两种都改 J").slice(1),
                   [3,20].map(t=>signed(current.curves[t].J.delta)));
  assert.deepEqual(rows.find(r=>r[0]==="保持 S").slice(1),
                   [3,20].map(t=>signed(current.curves[t].S.delta)));
  assert.deepEqual(rows.find(r=>r[0]==="两个起点"),["两个起点","74/96","1/96"]);
  assert.equal(await page.locator("#trend polyline").count(),2);
  assert.equal(await page.locator("#trend polyline[stroke-dasharray]").count(),1);
  await snap(page,"chart",".chart-card");
  await page.locator("#trend-rate").click();
  assert.equal(await page.locator("#trend polyline").count(),4);
  await page.locator("#chart-frame").focus();
  await page.keyboard.press("End");
  assert((await page.locator("#trend-data").textContent()).includes("40,000"));
  await page.locator("#trend-gap").click();
  assert((await page.locator("#trend-data").textContent()).includes("0.139413"));
  await page.locator("#trend svg").click({position:{x:48,y:92}});
  assert.equal(await page.locator("#chart-frame").inputValue(),"0");
  await page.locator('[data-case="split_harm"]').click();await ready(page);
  await replay(page,cases.split_harm);
  await page.locator("nav [data-jump=download-area]").click();
  assert.equal(await page.locator("#files button").count(),15);
}
const handlers={basic,cases:caseChecks,controls,playback,responsive,language,downloads:downloadChecks,portable,
  errors,results,keyboard,links,column};
browserTest(async page=>{
  page.setDefaultTimeout(20000);
  for(const mode of modes){
    guard();await handlers[mode](page);batch();
    console.log("Passed",mode);
  }
  finish();
}).catch(error=>{console.error(error);process.exitCode=1;});

"use strict";
/* Offline layout, interaction and data binding checks for the R choice audit. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
if(process.argv.includes("--help")){
  console.log("node tools/check_choices.js [--edge] [--screenshots]");
  process.exit(0);
}
const {report,dir,flag,check,browserTest,settle}=require("./study_browser");
const url=pathToFileURL(path.join(report,"choices.html")).href;
const data=JSON.parse(fs.readFileSync(path.join(report,"choices.json"),"utf8"));

async function layout(page){
  const widths=[320,360,375,390,425,500,520,620,768,870,871,900,980,1024,1152,1280,1366,1600];
  for(const lang of ["zh","en"]){
    await page.goto(url+"?lang="+lang);
    for(const width of widths){
      check();
      await page.setViewportSize({width,height:width<720?844:900});
      await settle(page);
      const issues=await page.evaluate(()=>{
        const items=[];
        for(const sel of ["html",".bar",".hero","#score",".paper",".pick",".shortcuts",
                          "#decision","#sides",".side",".menu",".menu>*","#proof",".prior",".downloads"]){
          for(const el of document.querySelectorAll(sel)){
            if(el.scrollWidth>el.clientWidth+2)items.push([sel,el.scrollWidth,el.clientWidth]);
          }
        }
        return items.slice(0,8);
      });
      assert.deepEqual(issues,[],lang+" "+width+" "+JSON.stringify(issues));
      if(flag("screenshots")&&[320,390,871,1366].includes(width))
        await page.screenshot({path:path.join(dir,"choices-"+lang+"-"+width+".png")});
    }
    const visited=await page.evaluate(()=>{
      const seen=new Set();
      for(let i=0;i<cases.length;i++){
        show(i);
        const item=cases[i];
        if(get("split").value!==item.split||+get("pair").value!==item.pair)throw Error("wrong pair");
        seen.add(item.split+"/"+item.pair);
        if(item.kind==="common")continue;
        const sections=get("sides").querySelectorAll("section");
        if(sections.length!==2)throw Error("missing side");
        for(const [j,s] of [item.left,item.right].entries()){
          const section=sections[j],chosen=section.querySelector(".chosen");
          if(!section.querySelector("header").textContent.includes(s.seed))throw Error("seed differs");
          if(s.menu.length!==section.querySelectorAll(".menu:not(.title)").length)throw Error("missing member");
          if(s.menu.length&&+chosen.firstChild.textContent!==s.index)throw Error("wrong choice");
          if(s.link&&(!get("proof").textContent.includes(coords(s.link.target))||
              !get("proof").textContent.includes(coords(s.link.source))))throw Error("link missing");
        }
      }
      show(summary.example);
      return seen.size;
    });
    assert.equal(visited,144);
  }
  console.log(widths.length*2,"layouts and 144 real pairs in both languages passed");
}
async function interact(page){
  await page.goto(url+"?split=R03&pair=4");
  const selected=()=>page.evaluate(()=>[get("split").value,+get("pair").value]);
  assert.deepEqual(await selected(),["R03",4]);
  await page.click("#next");assert.deepEqual(await selected(),["R04",1]);
  await page.click("#previous");assert.deepEqual(await selected(),["R03",4]);
  await page.selectOption("#split","R35");await page.selectOption("#pair","1");
  assert.deepEqual(await selected(),["R35",1]);
  await page.click("#lang");assert.equal(await page.locator("html").getAttribute("lang"),"en");
  assert.deepEqual(await selected(),["R35",1]);
  for(const control of await page.locator("#topics button").all()){
    await control.click();
    const expected=data.cases[Number(await control.getAttribute("data-at"))];
    assert.deepEqual(await selected(),[expected.split,expected.pair]);
  }
  for(const ext of ["csv","json"]){
    const [file]=await Promise.all([page.waitForEvent("download"),page.click("#"+ext)]);
    assert.equal(file.suggestedFilename(),"choices."+ext);
    assert.ok(fs.readFileSync(await file.path()).equals(fs.readFileSync(path.join(report,"choices."+ext))));
    await file.delete();
  }
  await page.goto(url+"?split=bad&pair=0");
  assert.equal(await page.evaluate(()=>index),data.summary.example);
  console.log("First-choice query, navigation, controls and both downloads passed");
}
browserTest(async page=>{
  await layout(page);
  await interact(page);
}).catch(e=>{console.error(e);process.exitCode=1;});

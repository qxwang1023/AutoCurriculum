"use strict";
const byId = id => document.getElementById(id);
const all = (selector, base=document) => Array.from(base.querySelectorAll(selector));
const read = id => JSON.parse(byId(id).textContent);
const D = read("study"), A = read("archive");
const cfg = D.config, splits = Object.keys(cfg.splits), names = cfg.order;
const p = new URLSearchParams(location.search);
const examples = D.records.examples;
const has = (obj, key) => Object.prototype.hasOwnProperty.call(obj,key);
const allowed = (v, slots, fallback) => slots.includes(v) ? v : fallback;
const indexOf = (v, length, fallback=0) => v !== null && /^\d+$/.test(v) && +v<length ? +v : fallback;
const scenarioKey = has(examples,p.get("example")) ? p.get("example") : has(examples,"early")?"early":has(examples,"gain")?"gain":Object.keys(examples)[0];
const preset = examples[scenarioKey];
const partition = allowed(p.get("split"),splits,preset.split);
const offset = cfg.splits[partition].indexOf(+p.get("seed"));
const nStarts = D.counts.sealed.reduce((a,b)=>a+b);
const S = {
  ...preset,en:p.get("lang")==="en",split:partition,slot:offset>=0?offset:preset.slot,
  task:indexOf(p.get("task"),nStarts,preset.task),cp:indexOf(p.get("cp"),21,preset.cp),
  left:allowed(p.get("left"),names,preset.left),right:allowed(p.get("right"),names,preset.right),
  tick:0,playing:false,focus:0,example:["task","split","seed","left","right","cp"].some(k=>p.has(k))?"":scenarioKey,loaded:"",
  mode:"live-yoked",metric:"auc",chart:"macro",show:new Set(["live","yoked",D.clock,"baseline"]),
  pick:partition,units:"step",window:19,method:"live",kind:"all",incident:null
};
const tr = (zh,en) => S.en ? en : zh;
const lang = pair => pair[S.en?1:0];
const methodNames = {
  legacy:["固定 013","Fixed 013"], baseline:["固定 048","Fixed 048"], challenger:["固定 089","Fixed 089"],
  live:["实时 106","Live 106"], yoked:["同伴课表","Peer tape"]
};
const shades = {live:"#006f66",yoked:"#ae4a09",challenger:"#2a55bc",baseline:"#8c3580",legacy:"#596782"};
const armName = m=>m==="clock"?D.clock:m;
const displayOrder = ["live","yoked","challenger","baseline","legacy"];
const title = m=>lang(methodNames[armName(m)]);
const kindName = k => lang(({strict:["唯一最高分","Unique maximum"],tie:["并列最高分","Tied maximum"],unvisited:["未访问","Unvisited"]})[k]);
const caseNames = {early:["早期反馈","Early lead"],early_miss:["早期失误","Early miss"],setback:["固定组成功","Fixed wins"],gain:["末次领先","Final win"],miss:["同伴胜出","Peer wins"],
  fuel:["分箱纠错","Bin change"],loss:["换分箱后失手","Fuel loss"],clock:["对照时段课表","Time profile"],sample:["同样成功","Both land"]};
const number = n => Number(n).toLocaleString("en-US");
const pct = (v,d=2) => (100*v).toFixed(d)+"%";
const signed = (n,d=2) => (n>0?"+":n<0?"−":"")+Math.abs(n).toFixed(d);
const withSign = n => n>0 ? "+"+n:String(n).replace("-","−");
const pp = () => tr(" 个百分点"," pp");
const pad = n => String(n).padStart(2,"0");
const xyz = arr => arr[0]+" / "+withSign(arr[1])+" / "+arr[2];
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
const setHTML = (id,markup) => {byId(id).innerHTML=markup;};
const setText = (id,value) => {byId(id).textContent=value;};
const listen = (id,type,fn) => byId(id).addEventListener(type,fn);
const click = (id,fn) => listen(id,"click",fn);
const change = (id,fn) => listen(id,"change",e=>fn(e.target.value));
function select(id,pairs,value){
  const el=byId(id);
  const opts=pairs.map(([k,v])=>new Option(v,String(k),false,String(k)===String(value)));
  el.replaceChildren(...opts);
  el.disabled=opts.length===0;
}
function label(id,value){
  byId(id).setAttribute("aria-label",value);
  byId(id).title=value;
}
function rail(id,keys,selected,text,callback){
  const box=byId(id);
  box.replaceChildren(...keys.map(k=>{
    const el=document.createElement("button");
    el.type="button";el.textContent=text(k);
    el.dataset.key=String(k);
    el.setAttribute("aria-pressed",String(k===selected));
    el.addEventListener("click",()=>callback(k));
    return el;
  }));
}
function press(id,selected){
  all("button",byId(id)).forEach(button=>button.setAttribute("aria-pressed",String(button.dataset.key===String(selected))));
}
function table(headers,rows,caption=""){
  return `<table><caption class="sr">${caption}</caption><thead><tr>${headers.map(h=>"<th scope='col'>"+h+"</th>").join("")}</tr></thead><tbody>${rows.map(r=>"<tr>"+r.map((v,j)=>j?"<td>"+v+"</td>":"<th scope='row'>"+v+"</th>").join("")+"</tr>").join("")}</tbody></table>`;
}
function dot(m){m=armName(m);return `<span class="dot" style="--colour:${shades[m]}"></span>${title(m)}`;}
function localize(){
  document.documentElement.lang=S.en?"en":"zh-CN";
  document.title=tr("AutoCurriculum · 实时反馈与固定课表","AutoCurriculum · Live and fixed schedules");
  all("[data-en]").forEach(el=>{
    if(!has(el.dataset,"zh"))el.dataset.zh=el.textContent;
    el.textContent=S.en?el.dataset.en:el.dataset.zh;
  });
  setText("lang",tr("English","中文"));
  for(const [id,t] of Object.entries({
    restart:tr("从头播放","Replay from launch"),before:tr("上一步","Previous action"),
    after:tr("下一步","Next action"),tick:tr("飞行步数","Flight step"),
    speed:tr("回放速度","Playback speed"),left:tr("左侧教师","Left method"),
    right:tr("右侧教师","Right method"),download:tr("导出数据","Export records")
  }))if(byId(id))label(id,t);
}
const bytes = encoded => Uint8Array.from(atob(encoded), ch=>ch.charCodeAt(0));
async function inflate(encoded){
  if (!("DecompressionStream" in window)) throw Error(tr("此浏览器无法解压离线记录，请在 Chrome 或 Edge 打开。","Open in Chrome or Edge to decode the offline records."));
  const stream=new Blob([bytes(encoded)]).stream().pipeThrough(new DecompressionStream("deflate"));
  return new Response(stream);
}
function alertError(error){
  byId("notice").hidden=false;
  setText("notice",tr("打开记录时遇到问题。","Could not open a record. ")+error.message);
}
let tipTimer;
function tip(value){
  setText("toast",value);byId("toast").classList.add("visible");clearTimeout(tipTimer);
  tipTimer=setTimeout(()=>byId("toast").classList.remove("visible"),2800);
}
function save(name,blob){
  const link=document.createElement("a");
  link.href=URL.createObjectURL(blob); link.download=name;
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
const jsonFile = (name,obj) => save(name,new Blob([JSON.stringify(obj,null,2)],{type:"application/json"}));
let scene, incidents=[], reading=0;
const studentSeed = () => cfg.splits[S.split][S.slot];
const arm = m => scene.students[S.slot][m];
const taskInfo = () => scene.starts[S.task];
const course = () => [S.left,S.right][S.focus];
function permalink(){
  const url=new URL(location.href);
  url.search="";
  Object.entries({split:S.split,seed:studentSeed(),task:S.task,cp:S.cp,left:S.left,right:S.right,lang:S.en?"en":"zh"}).forEach(([k,v])=>url.searchParams.set(k,v));
  url.hash="flight";
  return url.href;
}
async function copyLink(){
  try{
    await navigator.clipboard.writeText(permalink());
    tip(tr("已复制这一对试飞的本地链接","Local link copied"));
  }catch{
    const field=document.createElement("input");
    field.value=permalink();field.readOnly=true;
    const node=byId("flight-note");
    node.replaceChildren(field);field.focus();field.select();
    tip(tr("按 Ctrl+C 复制选中的链接","Press Ctrl+C to copy the selected link"));
  }
}

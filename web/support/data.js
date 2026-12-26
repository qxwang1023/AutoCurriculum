"use strict";
// Every value comes from the bundled observations. No policy is evaluated in the browser.
const D = JSON.parse(document.getElementById("payload").textContent);
const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const has = (object, name) => Object.prototype.hasOwnProperty.call(object, name);
const range = n => Array.from({length:n}, (_, i) => i);
const clamp = (value, low, high) => Math.max(low, Math.min(value, high));
const roles = {
  clock:["固定课表","Fixed clock"], prior:["旧教师","Prior teacher"], live:["实时反馈","Live teacher"],
  peer:["同伴课表","Partner course"], empirical:["固定课表","Fixed clock"], cut:["固定课表","Fixed clock"],
  joint:["实时反馈","Live teacher"], shadow:["同伴课表","Partner course"]
};
const names = {
  auc:["学习面积","Learning area"], end:["末次着陆","Final landing"], strict:["唯一误选","Strict error"],
  path:["B5 全程唯一且着陆","Unique B5 path"], firm:["首步唯一且着陆","Unique start and landing"],
  both:["两题首步唯一且着陆","Both launches, unique start"], b5:["B5 着陆","B5 landing"],
  worst:["最差桶","Worst bucket"], forget:["峰值退步","Forgetting"], shift:["高度偏移","Higher launches"]
};
const files = {
  "support_students.csv":["每名学生","Per student"], "support_primary.csv":["预注册比较","Primary contrasts"],
  "support_evidence.csv":["首步训练证据","Launch evidence"], "support_errors.csv":["首次不可逆误选","First irreversible errors"],
  "support_launches.csv":["起点复现次数","Physical launches"], "support_practice.csv":["份额匹配","Practice checks"],
  "support_training.csv":["训练计费与耗时","Training costs"], "support_curves.csv":["曲线与练习窗口","Curves and windows"],
  "support_candidates.csv":["候选排名","Candidate selection"], "support_ablation.csv":["开发集消融","Development ablation"],
  "support_splits.csv":["分组差异","Per split"], "support_timeline.csv":["课表循环时间","Before recycling"],
  "support_buckets.csv":["各桶胜负","Discordant landings"], "support_turns.csv":["B5 首次动作分歧","B5 first divergence"],
  "support_margins.csv":["首选差距来源","Preference gaps"], "support_updates.csv":["分燃料更新贡献","Updates by reserve"],
  "support_history.csv":["同菜单换历史","Same menu, different history"],
  "support_speed.csv":["教师交错计时","Paired timings"],
  "support.json":["完整统计","Full statistics"], "support_ready.json":["交付校验","File digests"]
};
const tID = D.selection.teacher.selected, fID = D.selection.fuel.selected;
const maps = {clock:"089",prior:"089",live:"089",peer:"089",empirical:"1011",cut:fID,joint:fID,shadow:fID};
const spec = D.teacher.rule;
const S = {lang:params.get("lang")==="en"?"en":"zh", panel:"SH", block:0, member:0, origin:0,
  left:"live",right:"peer",frame:20,tick:0,preset:null, family:"feedback",contrast:0,
  activeSplit:0, table:"SH", practice:"live-peer",curve:"macro",ind:20,unit:"step",heatBucket:4,
  teaching:"SH-live", example:"disagreement", entry:0};
const txt = (zh, en) => S.lang==="en"?en:zh;
const local = options => txt(...options);
const metric = key => local(names[key]);
const role = m => local(roles[m]);
const method = m => (m==="prior" ? txt("旧教师 1023","Prior 1023") : role(m))+" · "+maps[m];
const splitNames = p => Object.keys(D.replay[p].roster);
const audience = p => p==="SH"?txt("普通留出 · SH","Ordinary holdout · SH"):txt("双起点压力测试 · SC","Two-launch stress · SC");
const methodList = p => D.panels[p].methods;
const block = () => splitNames(S.panel)[S.block];
const roster = () => D.replay[S.panel].roster[block()];
const ordinal = n => String(n).padStart(2,"0");
const seed = () => roster().seeds[S.member];
const launch = () => roster().starts[S.origin];
const number = n => n.toLocaleString("en-US");
const fmt = (n,d=4) => n===null || n===undefined?"—":Number(n).toFixed(d).replace(/^-/, "−");
const pct = (n,d=2) => fmt(100*n,d)+"%";
const gain = (n,d=3) => (n>0?"+":"")+fmt(100*n,d);
const pp = () => txt("个百分点","pp");
const qfmt = value => value===null || value===undefined?"—":fmt(value,5);
const point = arr => arr.map(n => fmt(n,0)).join(" / ");
const set = (id, text) => {$(id).textContent = text;};
const html = (id, markup) => {$(id).innerHTML = markup;};
function escapeHTML(s) {
  return String(s).replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function options(id, pairs, value) {
  const select = $(id);
  select.replaceChildren(...pairs.map(([x,label])=>new Option(label,x)));
  select.value=String(value);
  if(select.selectedIndex<0) throw Error("Missing selection "+id);
}
function pillGroup(id, pairs, value, click) {
  const group=$(id);
  group.replaceChildren(...pairs.map(([key,label])=>{
    const button=document.createElement("button");
    button.type="button";
    button.dataset.key=key;
    button.textContent=label;
    button.addEventListener("click",()=>click(key));
    return button;
  }));
  pressed(group,value);
}
function pressed(group,value) {
  for(const button of group.children) {
    const on=button.dataset.key===value;
    button.classList.toggle("on",on);
    button.setAttribute("aria-pressed",String(on));
  }
}
function tabulate(headers, rows, label, classes=[]) {
  const head=headers.map(x=>`<th scope="col">${x}</th>`).join("");
  const body=rows.map((row,j)=>`<tr class="${classes[j]||""}"><th scope="row">${row[0]}</th>${row.slice(1).map(x=>`<td>${x}</td>`).join("")}</tr>`).join("");
  return `<table><caption class="sr">${label}</caption><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}
function tableWrap(headers, rows, label, classes=[]) {
  return `<div class="scroll" tabindex="0" role="region" aria-label="${escapeHTML(label)}">${tabulate(headers,rows,label,classes)}</div>`;
}
function localeText() {
  document.documentElement.lang=txt("zh-CN","en");
  document.title=txt("同一场着陆","One landing, two students")+" · AutoCurriculum";
  document.querySelectorAll("[data-en]").forEach(e=>{
    if(!has(e.dataset,"zh")) e.dataset.zh=e.textContent;
    e.textContent=txt(e.dataset.zh,e.dataset.en);
  });
  document.querySelectorAll("[data-label]").forEach(e=>{
    if(!has(e.dataset,"zhLabel")) e.dataset.zhLabel=e.getAttribute("aria-label");
    e.setAttribute("aria-label",txt(e.dataset.zhLabel,e.dataset.label));
  });
  set("language",txt("EN","中文"));
  $("language").setAttribute("aria-label",txt("Switch to English","切换为中文"));
}
function downloadJSON(file, body) {
  downloadBlob(file,new Blob([JSON.stringify(body,null,2)+"\n"],{type:"application/json"}));
}
function downloadBlob(file,blob) {
  const url=URL.createObjectURL(blob);
  const link=document.createElement("a");
  link.href=url;
  link.download=file;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1200);
}
function exportEvidence(event) {
  const link=event.target.closest("a[download]");
  if(!link||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  const file=link.download;
  if(!has(D.attachments,file)||typeof DecompressionStream==="undefined")return;
  event.preventDefault();
  unpackEvidence(file).catch(()=>{
    // A direct link still works from the project folder if decoding is unavailable.
    link.removeAttribute("download");
    link.querySelector("span").textContent=txt("打开文件 ↗","Open file ↗");
  });
}
async function unpackEvidence(file) {
  const raw=Uint8Array.from(atob(D.attachments[file]),ch=>ch.charCodeAt(0));
  const input=new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"));
  const mime=file.endsWith(".csv")?"text/csv":"application/json";
  downloadBlob(file,new Blob([await new Response(input).arrayBuffer()],{type:mime}));
}
function requireRecord(condition) {
  if(!condition) throw Error("Invalid observation");
}
function action(mask) {
  return !mask || mask&1 ? 0 : mask&2 ? 1 : 2;
}
function certainty(mask) {
  return mask===0?txt("无记录","No row"):
    mask&(mask-1)?txt("并列","Tied"):txt("唯一","Unique");
}
function actionName(a) {
  return [txt("滑行","Coast"),txt("推力 1","Thrust 1"),txt("推力 2","Thrust 2")][a];
}
function readTrace(p, s, i, j, m, f) {
  const frames=D.replay[p].roster[s].flights[m][i];
  if(frames.length===1) requireRecord(f===20);
  return D.replay[p].dictionary[frames[frames.length===1?0:f][j]];
}
function decodeFlight(launch,record) {
  const hit=record[0]==="1";
  const masks=Array.from(record.slice(1),Number);
  const moves=masks.map(action);
  const states=[launch.slice()];
  for(const [j,a] of moves.entries()) {
    const [h,v,f]=states[j], w=v+a-1;
    requireRecord(a<=f && masks[j]<2**Math.min(3,f+1));
    const after=[Math.max(0,h+w),w,f-a];
    const terminal=after[0]<=0||after[0]>40||j===23;
    requireRecord(terminal===(j===moves.length-1));
    states.push(after);
  }
  const [h,v]=states[states.length-1];
  requireRecord(hit===(h<=0&&v>=-1));
  return {hit,masks,moves,states,record};
}
function caseState() {
  return {panel:S.panel,split:block(),seed:seed(),launch:launch(),checkpoint:S.frame*2000,
          left:S.left,right:S.right,tick:S.tick};
}
function caseLink() {
  const p=new URLSearchParams({lang:S.lang,panel:S.panel,split:block(),seed:seed(),origin:S.origin,
    a:S.left,b:S.right,frame:S.frame,tick:S.tick});
  return "support.html?"+p.toString();
}
function warn(err) {
  pause();
  $("warning").hidden=false;
  set("warning",txt("记录无法加载。请从项目根目录重新生成报告。","Could not read the observations. Rebuild the report from the project root."));
  console.error(err);
}

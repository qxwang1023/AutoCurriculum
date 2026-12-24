// All inputs are script data embedded in this local file. No network access is needed.
const $ = id => document.getElementById(id);
const parseData = id => JSON.parse($(id).textContent);
const D = parseData("data"), F = parseData("flights"), samples = parseData("examples"), W = parseData("windowData");
const A = D.analysis, T = A.table, order = F.order, names = Object.keys(F.streams);
const course = parseData("courseData");
const cases = D.flights.examples, launch = F.streams;
const hasDecoder = typeof DecompressionStream === "function" && typeof Blob.prototype.stream === "function";
const steps = Array.from({length:21}, (_, j) => j*2000);
const pairs = ["live-peer", "live-clock", "live-bridge", "cut-clock", "joint-shadow", "joint-cut"];
const casesInOrder = ["live-peer_strict_won","live-peer_won","live-peer_strict_lost","live-peer_lost",
 "early","focus_gain","focus","braking","height14","cut-clock_won","cut-clock_lost",
 "joint-shadow_won","joint-shadow_lost","joint-cut_won","joint-cut_lost","live-clock_won","live-clock_lost",
 "live-bridge_won","live-bridge_lost"].filter(id => cases[id]);
for(const key of Object.keys(cases))if(!casesInOrder.includes(key))casesInOrder.push(key);
const firstCase = casesInOrder[0] || Object.keys(cases)[0];
const ui = {en:false, example:firstCase, ...cases[firstCase], right:cases[firstCase].frame,
 lesson:D.lesson.number, sync:true, tick:0, playing:false, mode:"learn", test:1, part:0, compare:"live-peer",
 measure:"mean", unit:"step", at:20, fuel:"14,-3", fallback:!hasDecoder};
const L = (zh,en) => ui.en ? en : zh;
const show = (id, content) => {$(id).textContent = content;};
const html = (id, content) => {$(id).innerHTML = content;};
const clamp = (x,a,b) => Math.max(a,Math.min(b,x));
const fmt = (n,d=0) => Number(n).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});
const pct = (x,d=2) => fmt(100*x,d)+"%";
const sign = (x,d=3) => (x>0?"+":x<0?"−":"")+fmt(Math.abs(x),d);
const pp = (x,d=3) => sign(100*x,d)+L(" 个百分点"," pp");
const tiny = x => x === 0 ? "0" : x < .0001 ? "&lt;0.01%" : pct(x,2);
const labelFor = (method,long=false) => {
 const labels = {
  live: [long?"实时 1023 · 原分箱":"实时 1023",long?"Live 1023 · 089":"Live 1023"],
  peer: [long?"互换课表 · 原分箱":"互换课表",long?"Peer tape · 089":"Peer tape"],
  bridge: [long?"原教师 106 · 原分箱":"原教师 106",long?"Teacher 106 · 089":"Teacher 106"],
  clock: [long?"固定课表 · 原分箱":"固定课表",long?"Fixed · 089":"Fixed"],
  cut: [long?"固定课表 · 新分箱":"新分箱固定",long?"Fixed · 1011":"New map · fixed"],
  joint: [long?"实时 1023 · 新分箱":"新分箱实时",long?"Live 1023 · 1011":"New map · live"],
  shadow: [long?"互换课表 · 新分箱":"新分箱互换",long?"Peer tape · 1011":"New map · peer"],
  late: ["后段互换","Late swap"],prior:["106 后段互换","106 late swap"]
 };
 return L(...labels[method]);
};
const pairName = pair => pair.split("-").map(n=>labelFor(n)).join(L(" 与 "," and "));
const effectName = ([a,b,m]) => labelFor(a)+" − "+labelFor(b)+" · "+metricName(m);
const metricName = m => ({
 auc:L("学习面积","Area"), end:L("末次成功率","Endpoint"), strict:L("明确误选率","Strict error rate"),
 post_area:L("后段面积","Late area")})[m];
const resolve = name => ({
 gain:L("提升","Gain"), loss:L("下降","Loss"), unresolved:L("尚不能区分","Unresolved"), unmatched:L("份额未匹配","Unmatched")
})[name] || L("描述性","Descriptive");
const verdictTag = v => '<span class="tag '+v+'">'+resolve(v)+'</span>';
const letter = (n) => '<span class="key '+n.toLowerCase()+'">'+n+'</span>';
const join = (items) => items.join(L("、",", "));
function select(id, choices, value) {
 const el=$(id);
 el.replaceChildren(...choices.map(([v,text])=>new Option(text,String(v))));
 el.value=String(value);
}
function bind(id,event,fn){ $(id).addEventListener(event,fn); }
function active(id,field,value) {
 $(id).querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset[field]===String(value))));
}
function slider(id,value) {
 const el=$(id);
 el.value=String(value);
 const min=Number(el.min||0), max=Number(el.max||1);
 el.style.setProperty("--fill",(100*(value-min)/Math.max(1,max-min))+"%");
}
function localized() {
 document.documentElement.lang=ui.en?"en":"zh-CN";
 document.title=L("双机复盘","Paired replay")+" · AutoCurriculum";
 document.querySelector("nav").ariaLabel=L("页面导航","Navigation");
 document.querySelectorAll("[data-zh]").forEach(el=>{el.textContent=L(el.dataset.zh,el.dataset.en);});
 document.querySelectorAll("[data-title-zh]").forEach(el=>{
  const text=L(el.dataset.titleZh,el.dataset.titleEn);
  el.setAttribute("aria-label",text);el.title=text;
 });
 show("language",L("English","中文"));
 $("language").lang=ui.en?"zh-CN":"en";
}
function table(id, caption, headers, rows, highlights=[]) {
 const head=headers.map(t=>"<th scope=\"col\">"+t+"</th>").join("");
 const body=rows.map((r,i)=>'<tr class="'+(highlights[i]||"")+'"><th scope="row">'+r[0]+'</th>'+
   r.slice(1).map(x=>"<td>"+x+"</td>").join("")+"</tr>").join("");
 $(id).setAttribute("aria-label",caption);
 html(id,'<table><caption class="sr">'+caption+'</caption><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table>');
}
function decodeBytes(text) {
 const raw=atob(text), data=new Uint8Array(raw.length);
 for(let i=0;i<raw.length;i++) data[i]=raw.charCodeAt(i);
 return data;
}
function download(name, data, type="application/json") {
 const blob=new Blob([data],{type});
 const a=document.createElement("a");
 a.download=name;a.href=URL.createObjectURL(blob);
 document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
function tip(text) {
 $("notice").hidden=!text;
 show("notice",text);
}
function fatal(error) {
 console.error(error);
 $("flight").setAttribute("aria-busy","false");
 tip(L("内嵌记录未能通过读取检查。请重新生成报告。","The embedded records could not be validated. Rebuild the report."));
}

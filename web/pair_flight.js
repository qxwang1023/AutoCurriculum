"use strict";
const $ = id => document.getElementById(id);
const all = (selector, base=document) => [...base.querySelectorAll(selector)];
const D = JSON.parse($("evidence").textContent);
const cfg = D.config;
const params = new URLSearchParams(location.search);
const options = {
  uniform:["按桶均匀","Uniform"], adaptive:["自适应","Adaptive"], original:["均匀 · 原分箱","Original bins"],
  progress:["学习进展","Progress"], rolling:["滚动升降","Rolling"], fixed:["固定课程","Fixed"], static:["关闭反馈","No feedback"]
};
const colors = {uniform:"#af5f12", adaptive:"#007c70", original:"#607696", progress:"#405dd1",
  rolling:"#ae4470", fixed:"#8051ad", static:"#42636d"};
const caseLabels = {gain:["自适应成功","Adaptive lands"], miss:["自适应失手","Adaptive misses"],
  fuel:["换分箱后成功","Fuel sharing helps"],signal:["反馈改变结局","Feedback changes the flight"],sample:["示例","Example"]};
const info = {
  soft:["软着陆","Soft landing"],crash:["坠毁","Crash"],timeout:["超时","Timeout"],escape:["越界","Escape"],
  ready:["待起飞","Ready"],play:["试飞中","In flight"],pause:["已暂停","Paused"]
};
const accept = (val,allowed,otherwise) => allowed.includes(val) ? val : otherwise;
const examples = ["gain","miss","fuel","signal","sample"].filter(key=>Object.hasOwn(D.examples,key));
const initial = D.examples[accept(params.get("example"),examples,examples[0])];
const ids = Object.keys(cfg.splits);
const methods = ["adaptive","uniform","static","progress","fixed","rolling","original"];
const comparisons = ["adaptive-uniform","uniform-original","adaptive-static","adaptive-progress",
  "adaptive-fixed","adaptive-rolling","static-uniform","progress-uniform","fixed-uniform","rolling-uniform"];
const ui = {en:params.get("lang")==="en",...initial,frame:0,playing:false,
  comparison:accept(params.get("contrast"),comparisons,"adaptive-uniform"),metric:"auc",
  shown:new Set(["adaptive","uniform","static","original"]),heat:"adaptive",bucket:-1,probe:4,exposure:"draws"};
ui.split = accept(params.get("split"),ids,initial.split);
ui.seed = accept(params.get("seed"),cfg.splits[ui.split].map(String),
  ui.split===initial.split ? initial.seed : String(cfg.splits[ui.split][0]));
ui.task = Number(accept(params.get("task"),D.replay[ui.split].starts.map((_,i)=>String(i)),initial.task));
ui.cp = Number(accept(params.get("step"),Array.from({length:21},(_,i)=>String(i*cfg.stride)),initial.cp*cfg.stride))/cfg.stride;
ui.left = accept(params.get("left"),methods,initial.left);
ui.right = accept(params.get("right"),methods,initial.right);
if (ui.left===ui.right) ui.left = ui.right==="uniform" ? "original" : "uniform";
const tr = (zh,en) => ui.en ? en : zh;
const label = m => tr(...options[m]);
const fmt = number => Number(number).toLocaleString("en-US");
const fixed = (x,n=2) => Number(x).toFixed(n).replace("-","−");
const sign = (x,n=2) => (x>0 ? "+" : "")+fixed(x,n);
const pct = (x,n=2) => fixed(x*100,n)+"%";
const probs = (x,n=1) => pct(x,n);
const vector = ([h,v,f]) => `${h} · ${sign(v,0)} · ${f}`;
const ico = id => `<svg class="ico" aria-hidden="true"><use href="#i-${id}"/></svg>`;
const option = (v,s) => `<option value="${v}">${s}</option>`;
const setSelect = (el,values,fn,chosen) => {
  el.innerHTML=values.map(v=>option(v,fn(v))).join("");
  el.value=String(chosen);
};
const active = (e,ok) => e.setAttribute("aria-pressed",String(ok));
const colorDot = m => `<i class="dot" style="--dot:${colors[m]}" aria-hidden="true"></i>`;
const methodTitle = m => `<span class="method-id">${colorDot(m)}${label(m)}</span>`;
const methodsFor = () => ui.comparison.split("-");
const lanes = [0,1].map(i => {
  const base=$("lane"+i);
  const find = selector => base.querySelector(selector);
  return {base,find,ship:find(".ship"),pick:find(".method"),tag:find(".result")};
});
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
// Keep the globe clear of both landers and the first altitude mark. The
// landscape is bottom-aligned and cropped as the lesson text changes height.
if(typeof ResizeObserver==="function"){
  new ResizeObserver(([{contentRect:{width,height}}])=>{
    const k=Math.max(width/1100,height/570);
    if(!k)return;
    const radius=Math.min(height*.115,width*.085);
    const s=radius/(82*k);
    const y=570-height*.835/k;
    $("scene").querySelector(".planet").style.transform=
      `translate(${550-830*s}px,${y-171*s}px) scale(${s})`;
  }).observe($("scene"));
}
function translate(){
  document.documentElement.lang = tr("zh-CN","en");
  document.title = tr("跨拆分实验","Split study")+" · AutoCurriculum";
  all("[data-en]").forEach(el=>{
    el.dataset.zh ||= el.textContent;
    el.textContent=tr(el.dataset.zh,el.dataset.en);
  });
  all("[data-label]").forEach(el=>{
    el.dataset.cn ||= el.getAttribute("aria-label");
    const text = tr(el.dataset.cn,el.dataset.label);
    el.setAttribute("aria-label",text);
    if (el.tagName==="BUTTON") el.title=text;
  });
  $("language").textContent=tr("EN","中文");
  $("language").setAttribute("aria-label",tr("Switch to English","切换至中文"));
}

function trajectory(start,text) {
  let [h,v,f]=start;
  const out=[{h,v,f,a:null,status:""}];
  [...text].forEach((ch,i)=>{
    const a=Number(ch);
    if (a>f || ![0,1,2].includes(a) || out.at(-1).status) throw Error("Invalid saved flight");
    f-=a;
    v+=a-1;
    h=Math.max(0,h+v);
    const status=h===0 ? (v>=-1?"soft":"crash") : h>40 ? "escape" : i===23 ? "timeout" : "";
    out.push({h,v,f,a,status});
  });
  if (!out.at(-1).status) throw Error("Incomplete trajectory");
  return out;
}

function lesson(m,record) {
  if (!record) return tr("尚未训练，初始策略在并列时选择较小推力。","Before training, ties favor less thrust.");
  const [time,b,,origin,rule,,ev]=record;
  const bucket="B"+(b+1);
  const at=tr(`第 ${fmt(time)} 步抽到 ${bucket}，`,`At step ${fmt(time)}, ${bucket} was drawn. `);
  const chosen=`<span class="task-triple" title="${tr("高度、速度、燃料","Height, speed, fuel")}">${vector(origin)}</span>`;
  let why;
  if (m==="uniform" || m==="original") {
    why=tr("五个桶等概率，各占 20%。","All five buckets had a 20% chance.");
  } else if (m==="fixed") {
    why=tr("按步数进入固定阶段，只练这一桶。","The fixed stage assigned only this bucket.");
  } else if (m==="rolling") {
    why=tr(`当前窗口已完成 ${ev[1]} 次，成功 ${ev[2]} 次。`,`${ev[2]} wins in ${ev[1]} flights in the current window.`);
  } else if(m==="progress") {
    why=rule.includes("warm") ? tr("各桶轮询预热。","Round-robin warm-up.") :
      tr("进步和遗忘影响权重。","Weights reflect progress and forgetting.");
  } else if(m==="adaptive"){
    const [wins,n]=ev[b];
    why=n ? tr(`近期 ${n} 次成功 ${wins} 次。`,`${wins} wins in ${n} recent attempts.`) :
      tr("此桶还没有完成的试飞。","No flights completed in this bucket yet.");
  } else {
    why=tr("仅按预定时段加权。","Only the clock prior applies.");
  }
  return `${at}${why}<span class="lesson-task">${tr("训练起点","Training start")} ${chosen}</span>`;
}

const track = {paths:[],height:16,end:0,cursor:0,last:0,raf:0};
function pressPlay(playing){
  ui.playing=playing;
  const text = playing ? tr("暂停","Pause") : tr("播放","Play");
  $("play").title=text;
  $("play").setAttribute("aria-label",text);
  $("playIcon").setAttribute("href",playing?"#i-pause":"#i-play");
}
function setLevel(node,alt){
  node.style.bottom=`calc(var(--ground) + ${(alt/track.height)*49}%)`;
}
function paint(){
  ui.frame=Math.max(0,Math.min(track.end,Math.floor(track.cursor)));
  const tick=ui.frame;
  const changed=track.painted!==tick || track.moving!==ui.playing;
  track.painted=tick;track.moving=ui.playing;
  lanes.forEach((lane,i)=>{
    const path=track.paths[i], step=Math.min(tick,path.length-1), f=path[step];
    const next=path[step+1];
    const motion=ui.playing && next && !reduced.matches;
    const altitude=motion ? f.h+(next.h-f.h)*(track.cursor-tick) : f.h;
    setLevel(lane.ship,altitude);
    if(!changed)return;
    lane.ship.dataset.thrust=String(f.status ? 0 : (motion ? next.a : f.a??0));
    lane.ship.classList.toggle("tilt",f.status==="crash");
    lane.find(".altitude").textContent=f.h;
    lane.find(".v").textContent=sign(f.v,0);
    lane.find(".fuel").textContent=f.f;
    lane.find(".cmd").textContent=f.a??"–";
    lane.find(".gauge i").style.width=100*f.f/Math.max(path[0].f,1)+"%";
    all(".burn-gauge i",lane.base).forEach((dot,j)=>dot.classList.toggle("lit",j<f.a));
    const status = f.status || (ui.playing?"play":step?"pause":"ready");
    if(f.status) lane.tag.dataset.end=f.status==="soft"?"yes":"fail";
    else delete lane.tag.dataset.end;
    lane.tag.textContent=tr(...info[status]);
    lane.find(".touch-fx").classList.toggle("impact",f.h===0);
    all(`[data-lane="${i}"]`,$("burns")).forEach(btn=>active(btn,Number(btn.dataset.frame)===step));
  });
  if(!changed)return;
  const panel=$("burns"), current=panel.querySelector(`[data-frame="${tick}"]`);
  if(current && panel.scrollWidth>panel.clientWidth){
    const a=current.getBoundingClientRect(), box=panel.getBoundingClientRect();
    if(a.right>box.right)panel.scrollLeft+=a.right-box.right+3;
    else if(a.left<box.left)panel.scrollLeft-=box.left-a.left+3;
  }
  if(tick===0)panel.scrollLeft=0;
  $("prev").disabled=tick===0 && !ui.playing;
  $("next").disabled=tick>=track.end;
  $("frameNumber").textContent=tr(`第 ${tick} / ${track.end} 步`,`Step ${tick} / ${track.end}`);
}
function stop(){
  cancelAnimationFrame(track.raf);
  pressPlay(false);
  track.cursor=ui.frame;
}
function jump(tick){
  stop();
  track.cursor=Math.min(track.end,Math.max(0,tick));
  paint();
}
function advance(t){
  if(!ui.playing) return;
  if(track.last>0) track.cursor+=Math.min(160,t-track.last)*Number($("rate").value)/780;
  track.last=t;
  if(track.cursor>=track.end){jump(track.end);return;}
  paint();
  track.raf=requestAnimationFrame(advance);
}
function play(restart=false){
  if(restart || track.cursor>=track.end)jump(0);
  cancelAnimationFrame(track.raf);
  pressPlay(true);
  track.last=0;
  paint();
  track.raf=requestAnimationFrame(advance);
}
function toggle(){
  if(ui.playing)jump(ui.frame);
  else play();
}

function flightStart(){
  return ui.endpoint??D.replay[ui.split].starts[ui.task];
}
function drawFlight(autoplay=false,retain=false){
  stop();
  track.painted=null;
  const frame=retain?ui.frame:0;
  const group=D.replay[ui.split], pair=group.seeds[ui.seed];
  const [bucket,index,origin]=flightStart();
  const endOnly=Boolean(ui.endpoint);
  if(endOnly)ui.cp=cfg.steps/cfg.stride;
  const sides=[ui.left,ui.right];
  setSelect($("splitID"),ids,x=>x,ui.split);
  setSelect($("seedID"),cfg.splits[ui.split],String,ui.seed);
  const choices=endOnly?[...group.starts,ui.endpoint]:group.starts;
  setSelect($("launch"),choices.map((_,i)=>i),i=>{
    const [b,,s]=choices[i];
    return `B${b+1}  ${vector(s)}`;
  },endOnly?group.starts.length:ui.task);
  $("launch").title=tr("高度 · 初速度 · 燃料","Height · Initial speed · Fuel");
  $("tick").textContent=fmt(ui.cp*cfg.stride)+tr(" 步"," steps");
  $("checkpoint").value=ui.cp;
  $("checkpoint").style.setProperty("--done",ui.cp*5+"%");
  $("checkpoint").setAttribute("aria-valuetext",$("tick").textContent);
  $("checkpoint").disabled=endOnly;
  $("endpointNote").hidden=!endOnly;
  $("endpointNote").parentElement.classList.toggle("endpoint-only",endOnly);
  all("[data-at]").forEach(btn=>{btn.disabled=endOnly;active(btn,Number(btn.dataset.at)===ui.cp);});
  track.paths=sides.map((m,i)=>{
    setSelect(lanes[i].pick,methods,label,m);
    const rec=pair[m].lessons[ui.cp];
    const tiny=rec ? `B${rec[1]+1} · ${tr("抽取概率","Chance")} ${probs(rec[5])}` : tr("未训练","Untrained");
    $("reason"+i).innerHTML=`<strong><span class="lane-letter">${"AB"[i]}</span>${label(m)}<small>${tiny}</small></strong><p>${lesson(m,rec)}</p>`;
    return trajectory(origin,endOnly?pair[m].endpoints[bucket][index]:pair[m].actions[ui.cp][ui.task]);
  });
  track.end=Math.max(...track.paths.map(p=>p.length-1));
  track.height=Math.max(8,Math.ceil(Math.max(...track.paths.flat().map(p=>p.h))/4)*4);
  $("scale").innerHTML=Array.from({length:5},(_,k)=>`<span style="bottom:calc(var(--ground) + ${49*k/4}%)">${track.height*k/4}</span>`).join("");
  $("burns").innerHTML=track.paths.map((p,i)=>`<div class="burn-row"><b>${"AB"[i]}</b>${p.slice(1).map((f,j)=>
    `<button data-lane="${i}" data-frame="${j+1}" aria-label="${"AB"[i]} ${tr("第","step ")}${j+1}${tr("步推力 "," thrust ")}${f.a}">${f.a}</button>`).join("")}</div>`).join("");
  $("burns").scrollLeft=0;
  explainLesson(pair.adaptive.lessons[ui.cp]);
  $("presets").innerHTML=`<span>${tr("示例","Examples")}</span>`+examples.map(k=>{
    const on=!endOnly&&Object.keys(D.examples[k]).every(field=>ui[field]===D.examples[k][field]);
    return `<button data-case="${k}" aria-pressed="${on}">${ico("play")}${tr(...caseLabels[k])}</button>`;
  }).join("")+`<span class="why">${tr("示例按飞行结局选取，统计包含全部起点","Cases selected by outcome. Estimates use all starts.")}</span>`;
  if(ui.fromGrid){
    const back=ui.fromIssue?tr("← 返回失误分析","← Back to error"):tr("← 返回起点图","← Back to start grid");
    $("presets").insertAdjacentHTML("afterbegin",`<a class="back-grid" href="#${ui.fromIssue?"failures":"atlas"}">${back}</a>`);
  }
  jump(frame);
  if(autoplay && !reduced.matches)play();
}

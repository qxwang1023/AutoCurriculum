"use strict";

const $ = (id) => document.getElementById(id);
const data = JSON.parse($("data").textContent);
const study = data.main;
const config = study.config;
const core = data.alternate.methods;
const clock = study.rows.uniform[0].steps;
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
const ui = {
  en: false, method: "progress", seed: config.seeds[0], task: 0, cp: clock.length - 1,
  actual: false, metric: "rate", bucket: -1, hidden: new Set(), alt: false,
  pair: "progress-uniform", heatRow: 4
};
const names = {
  uniform: ["按桶均匀", "Uniform"], fixed: ["固定课程", "Fixed"],
  rolling: ["滚动升降", "Rolling"], progress: ["学习进展", "Progress"],
  preview: ["滚动加预习", "Rolling + preview"], deficit: ["进展加失败率", "Progress + errors"],
  positive: ["只看进步", "Gain only"], middle: ["成功率中段", "Mid-range"],
  no_review: ["去掉均匀复习", "No uniform review"], task: ["按任务均匀", "Uniform tasks"]
};
const tasks = [
  ["高空起步", "High launch"], ["紧急刹车", "Hard braking"],
  ["低燃料", "Low fuel"], ["平缓下落", "Gentle descent"]
];
const colors = {
  uniform:"#087e81", fixed:"#c4651a", rolling:"#9b53ac", progress:"#405bd4",
  preview:"#ae4464", deficit:"#08719f", positive:"#8d6332", middle:"#4f7d40",
  no_review:"#7b567f", task:"#53677d"
};
const outcomes = {
  soft:["软着陆","Soft"], crash:["坠毁","Crash"], escape:["越界","Escape"],
  timeout:["超时","Timeout"], play:["试飞中","In flight"], pause:["已暂停","Paused"],
  ready:["等待起飞","Ready"]
};
const tr = (a,b) => ui.en ? b : a;
const label = m => tr(...names[m]);
const statusLabel = key => tr(...outcomes[key]);
const fmt = n => Number(n).toLocaleString("en-US");
const signed = n => n > 0 ? "+" + n : String(n).replace("-", "−");
const pct = (n, digits=1) => (100 * n).toFixed(digits) + "%";
const points = (n, digits=2) => (n > 0 ? "+" : "") + (100*n).toFixed(digits).replace("-", "−");
const svgIcon = id => `<svg class="ico" aria-hidden="true"><use href="#i-${id}"/></svg>`;
const opt = (value, text) => `<option value="${value}">${text}</option>`;
const active = (el,state) => el.setAttribute("aria-pressed",String(state));
const tag = result => `<span class="result-tag ${result === "soft" ? "" : "loss"}">${svgIcon(result === "soft" ? "ok" : "bad")}${statusLabel(result)}</span>`;

function translateStatic() {
  document.documentElement.lang = ui.en ? "en" : "zh-CN";
  document.title = "AutoCurriculum · " + tr("软着陆训练场","Soft landing lab");
  for (const el of document.querySelectorAll("[data-en]")) {
    if (!el.dataset.zh) el.dataset.zh = el.textContent;
    el.textContent = tr(el.dataset.zh, el.dataset.en);
  }
  for (const el of document.querySelectorAll("[data-label]")) {
    if (!el.dataset.original) el.dataset.original = el.getAttribute("aria-label");
    const text = tr(el.dataset.original, el.dataset.label);
    el.setAttribute("aria-label",text);
    if (el.tagName === "BUTTON") el.title = text;
  }
  $("language").textContent = tr("EN", "中文");
  $("language").setAttribute("aria-label", tr("Switch to English", "切换至中文"));
}

function controls() {
  $("case").innerHTML = tasks.map((row,i) => opt(i,tr(...row))).join("");
  $("case").value = ui.task;
  $("seed").innerHTML = config.seeds.map(s=>opt(s,s)).join("");
  $("seed").value = ui.seed;
  const methodOptions = study.methods.map(m=>opt(m,label(m))).join("");
  for (const id of ["focus","interventionTeacher"]) $(id).innerHTML = methodOptions;
  $("extras").innerHTML = opt("",tr("更多对照","Other teachers")) +
    study.methods.filter(m=>!core.includes(m)).map(m=>opt(m,label(m))).join("");
  $("teachers").innerHTML = core.map(m=>
    `<button data-method="${m}">${svgIcon(m)}${label(m)}</button>`).join("");
  $("bucket").innerHTML = opt(-1,tr("各桶等权","All buckets")) +
    [0,1,2,3,4].map(i=>opt(i,"B" + (i+1))).join("");
  $("bucket").value = ui.bucket;
  $("checkpoint").max = clock.length - 1;
  $("checkpoint").value = ui.cp;
  $("pair").innerHTML = Object.keys(study.comparisons).sort((a,b)=> {
    const preferred = ["progress-uniform","progress-fixed","preview-rolling","deficit-uniform"];
    const rank = t => preferred.includes(t) ? preferred.indexOf(t) : 10;
    return rank(a)-rank(b);
  }).map(k=>opt(k,k.split("-").map(label).join(" − "))).join("");
  $("pair").value = ui.pair;
}

// Replay only recorded commands. The animation never interpolates between policies.
function simulate(start, commands) {
  let [h,v,f] = start;
  const frames = [{h,v,f,a:0,result:""}];
  for (let i=0; i<commands.length; i++) {
    const a = Number(commands[i]);
    if (![0,1,2].includes(a) || a>f || frames.at(-1).result) throw Error("Invalid command trace");
    f-=a;
    v+=a-1;
    h=Math.max(0,h+v);
    const result = h===0 ? (v>=-1 ? "soft" : "crash") : h>40 ? "escape" : i===23 ? "timeout" : "";
    frames.push({h,v,f,a,result});
  }
  if (!frames.at(-1).result) throw Error("Expected a complete flight");
  return frames;
}

function decisionText(draw) {
  const t = config.teacher;
  const b = data.replay.cases[ui.task].bucket;
  const id = "B" + (b+1);
  const [when, , mode, , ev] = draw;
  const at = tr(`第 ${fmt(when)} 步，`, `Step ${fmt(when)}. `);
  let text = "";
  switch (mode) {
    case "uniform":
      text = tr(`五个桶等概率抽取，选中 ${id} 后再从桶内随机抽题。`,
                `Every bucket had equal odds. The teacher drew this start uniformly within ${id}.`);
      break;
    case "task":
      text = tr(`${id} 含 ${study.counts.train[b]} 个训练起点，抽桶概率与起点数成正比。`,
                `${id} holds ${study.counts.train[b]} training starts. Its odds follow the number of tasks.`);
      break;
    case "fixed":
      text = tr(`按训练步数分为五段，当前处于第 ${b+1} 段，只抽 ${id}。`,
                `The fixed schedule was in stage ${b+1} of five, drawing only from ${id}.`);
      break;
    case "rolling":
    case "preview": {
      const [index, n, wins] = ev;
      const stage = "B" + (index+1);
      if (index !== b) {
        text = tr(`主课在 ${stage}，本次由 ${pct(t.preview_mix,0)} 的均匀预习机制抽到 ${id}。`,
                  `The gate was at ${stage}. The ${pct(t.preview_mix,0)} uniform preview drew ${id}.`);
      } else {
        const count = n ? tr(`最近 ${n} 课成功 ${wins} 次`,`${wins} successes in the last ${n} lessons`) : tr("本段刚开始","new window");
        text = tr(`主课在 ${stage}，${count}。满 ${t.window} 课后按成功率升降。`,
                  `Gate at ${stage}, ${count}. The teacher reviews after ${t.window} lessons.`);
      }
      break;
    }
    case "warm":
      text = tr(`正在依次预热五个任务桶，轮到 ${id}。`, `Round-robin warm-up reached ${id}.`);
      break;
    case "insufficient":
      text = tr("部分桶的两个窗口还未填满，暂按桶均匀抽题。","Some buckets lacked two full windows, so sampling was uniform.");
      break;
    default: {
      const [older, recent] = ev;
      const factor = mode==="middle" ? tr("优先练习成功率居中的任务。","The score favors middling success.")
        : mode==="positive" ? tr("只给正向进步加权。","Only positive gains add weight.")
        : mode==="deficit" ? tr("持续出错也会增加权重。","Persistent errors also add weight.")
        : older > recent ? tr("成功率回落，增加复习权重。","A decline adds review weight.")
        : older < recent ? tr("成功率上升，增加进步权重。","A gain adds sampling weight.")
        : tr("两窗持平，保留基础权重。","Unchanged performance keeps a baseline weight.");
      text = tr(`${id} 前后两组各 ${t.window} 课，成功 ${older} 次和 ${recent} 次。`,
                `${id} won ${older} then ${recent} of ${t.window} lessons. `) + factor;
    }
  }
  return at+text;
}

let frames = [], position=0, running=false, flightTimer=0, cap=16, currentDraw=null;
const flightDelay = () => 800 / Number($("rate").value);
function stopFlight() {
  clearTimeout(flightTimer);
  running=false;
  $("ship").style.transition="none";
  $("needle").style.transition="none";
}
function showFrame(animate=false) {
  const row=frames[position];
  const status = row.result || (running ? "play" : position===0 ? "ready" : "pause");
  $("flightStatus").dataset.state=status;
  $("flightStatus").lastElementChild.textContent=statusLabel(status);
  const count=position.toString().padStart(2,"0");
  $("frameNumber").textContent=`${count} / ${String(frames.length-1).padStart(2,"0")}`;
  $("altitude").textContent=row.h;
  $("speed").textContent=signed(row.v);
  $("fuel").textContent=row.f;
  $("burn").textContent=position ? row.a : "–";
  $("fuelFill").style.width=pct(row.f/frames[0].f,3);
  $("fuelFill").style.background=row.f<=2?"var(--sun)":"var(--aqua)";
  document.querySelectorAll(".burn-gauge i").forEach((el,i)=>el.classList.toggle("lit",i<row.a));
  $("ship").dataset.thrust=row.result?0:row.a;
  $("ship").classList.toggle("tilt",row.result==="crash");
  const transition = animate&&!reduced.matches ? `bottom ${Math.round(flightDelay()*.78)}ms linear` : "none";
  $("ship").style.transition=transition;
  $("ship").style.bottom=pct(.16+.55*row.h/cap,4);
  $("needle").style.transition=transition;
  $("needle").style.bottom=pct(row.h/cap,4);
  document.querySelector(".touch-fx").classList.toggle("impact",animate && ["soft","crash"].includes(row.result));
  $("prev").disabled=position===0;
  $("next").disabled=position===frames.length-1;
  const playLabel = running ? tr("暂停","Pause") : row.result ? tr("重播","Replay") : tr("播放","Play");
  $("play").title=playLabel;
  $("play").setAttribute("aria-label",playLabel);
  $("playIcon").setAttribute("href",running?"#i-pause":row.result?"#i-repeat":"#i-play");
  Array.from($("commands").children).forEach((btn,i)=>{
    btn.classList.toggle("past",i+1<position);
    if (i+1===position) btn.setAttribute("aria-current","step");
    else btn.removeAttribute("aria-current");
  });
  const marker = $("commands").children[Math.max(0, position-1)];
  if (marker) {
    const box=marker.getBoundingClientRect(), strip=$("commands").getBoundingClientRect();
    if (box.right>strip.right||box.left<strip.left) $("commands").scrollLeft+=box.left-strip.left-strip.width/2+box.width/2;
  }
}

function advance() {
  if (!running) return;
  position++;
  if (position===frames.length-1) running=false;
  showFrame(true);
  if (running) flightTimer=setTimeout(advance,flightDelay());
}
function playFlight(restart=false) {
  stopFlight();
  if (restart || position===frames.length-1) position=0;
  running=true;
  showFrame();
  flightTimer=setTimeout(advance,flightDelay());
}
function seek(n) {
  stopFlight();
  position=Math.min(frames.length-1,Math.max(0,n));
  showFrame();
}
function togglePlay() {
  if (running) seek(position);
  else playFlight();
}
function loadFlight(auto=false) {
  stopFlight();
  const source=data.replay.students[ui.method][ui.seed];
  const start=data.replay.cases[ui.task];
  const commands=source.flights[ui.task];
  const tick=clock[ui.cp];
  currentDraw = source.draws[ui.task].filter(d=>d[0]+d[1].length<=tick).at(-1) || null;
  if (!currentDraw) ui.actual=false;
  const trace=ui.actual ? currentDraw[1] : commands[ui.cp];
  frames=simulate(start.state,trace);
  cap=Math.max(16,Math.ceil(Math.max(...frames.map(f=>f.h))/4)*4);
  position=0;
  $("ticks").innerHTML=Array.from({length:cap+1},(_,i)=>
    `<span style="bottom:${pct(i/cap,4)}">${i%4?"":i}</span>`).join("");
  $("commands").innerHTML=Array.from(trace,(a,i)=>{
    const text=tr(`第 ${i+1} 步，推力 ${a}`,`Step ${i+1}, thrust ${a}`);
    return `<button data-frame="${i+1}" title="${text}" aria-label="${text}">${a}</button>`;
  }).join("");
  $("commands").scrollLeft=0;
  const lesson=ui.actual ? tr(`课堂实录 · 第 ${fmt(currentDraw[0])} 步`,`Lesson at ${fmt(currentDraw[0])}`)
                         : tr(`快照试飞 · ${fmt(tick)} 步`,`Policy at ${fmt(tick)}`);
  $("flightTag").textContent=label(ui.method)+" · "+lesson;
  $("decisionTitle").textContent=tr("最近一次同题","Most recent lesson")+" · B"+(start.bucket+1);
  $("drawOdds").textContent=currentDraw ? tr("抽桶 ","Odds ")+pct(currentDraw[3]) : "";
  $("reason").textContent=currentDraw ? decisionText(currentDraw) :
    tr("这个检查点前没有完成过这道题。左侧展示学生用当时的策略直接试飞。","No completed lesson on this start yet. The replay uses the policy at this checkpoint.");
  $("actual").disabled=!currentDraw;
  $("actual").textContent=!currentDraw ? tr("暂无课堂实录","No matching lesson") :
    ui.actual ? tr("返回检查点策略","Return to checkpoint") : tr("播放这节课的实录","Play recorded lesson");
  active($("actual"),ui.actual);
  const [h,v,f]=start.state;
  $("startNote").textContent=tr(`初始高度 ${h}，速度 ${signed(v)}，燃料 ${f}。`,
    `Initial height ${h}, speed ${signed(v)}, fuel ${f}.`);
  $("checkpoint").value=ui.cp;
  $("checkpoint").style.setProperty("--done",pct(ui.cp/(clock.length-1),3));
  $("checkpoint").setAttribute("aria-valuetext",tr(fmt(tick)+" 步",fmt(tick)+" steps"));
  $("stepLabel").textContent=tr(fmt(tick)+" 步",fmt(tick)+" steps");
  [["early",1],["late",clock.length-1]].forEach(([id,i])=>{
    const result=simulate(start.state,commands[i]).at(-1).result;
    $(id).innerHTML=`<b>${fmt(clock[i])}</b>${tag(result)}`;
    active($(id),!ui.actual&&ui.cp===i);
    $(id).setAttribute("aria-label",tr(`切换到 ${fmt(clock[i])} 步，${statusLabel(result)}`,`Select step ${fmt(clock[i])}, ${statusLabel(result)}`));
  });
  $("extras").value=core.includes(ui.method)?"":ui.method;
  $("teachers").querySelectorAll("button").forEach(b=>active(b,b.dataset.method===ui.method));
  if (auto) playFlight(true);
  else showFrame();
}

function selectStep(i, auto=false) {
  ui.cp=Number(i);
  ui.actual=false;
  loadFlight(auto);
  drawCurve();
  highlightCell(ui.heatRow,Math.max(ui.cp-1,0));
}
function switchTeacher(name) {
  if (!study.methods.includes(name)) return;
  ui.method=name;
  ui.actual=false;
  ui.hidden.delete(name);
  loadFlight(false);
  drawResearch();
}
function wireFlight() {
  // Keep the planet out of the labels when the landscape is cropped by a narrow screen.
  new ResizeObserver(()=>{
    const scene=$("scene").getBoundingClientRect();
    const sky=document.querySelector(".sky").getBoundingClientRect();
    const scale=Math.max(sky.width/1100,sky.height/570);
    const left=sky.left+(sky.width-1100*scale)/2;
    const top=sky.bottom-570*scale;
    const x=(scene.left+scene.width*.751-left)/scale;
    const y=(scene.top+scene.height*.279-top)/scale;
    const size=Math.min(scene.height*.155,scene.width*.087)/(82*scale);
    document.querySelector(".planet").setAttribute("transform",`translate(${x} ${y}) scale(${size}) translate(-830 -171)`);
  }).observe($("scene"));
  $("play").onclick=togglePlay;
  $("repeat").onclick=()=>playFlight(true);
  $("prev").onclick=()=>seek(position-1);
  $("next").onclick=()=>seek(position+1);
  $("commands").onclick=e=>{
    const button=e.target.closest("[data-frame]");
    if (button) seek(Number(button.dataset.frame));
  };
  $("viewport").onkeydown=e=>{
    if(e.target!==$("viewport")) return;
    if ([" ","ArrowLeft","ArrowRight","Home","End"].includes(e.key)) e.preventDefault();
    if (e.key===" ") togglePlay();
    else if(e.key==="ArrowLeft") seek(position-1);
    else if(e.key==="ArrowRight") seek(position+1);
    else if(e.key==="Home") seek(0);
    else if(e.key==="End") seek(frames.length-1);
  };
  $("checkpoint").oninput=e=>selectStep(e.target.value);
  $("early").onclick=()=>selectStep(1,true);
  $("late").onclick=()=>selectStep(clock.length-1,true);
  $("teachers").onclick=e=>{
    const target=e.target.closest("[data-method]");
    if (target) switchTeacher(target.dataset.method);
  };
  for(const id of ["extras","focus","interventionTeacher"]) {
    $(id).onchange=e=>{
      if (!e.target.value) { $(id).value=ui.method; return; }
      switchTeacher(e.target.value);
    };
  }
  $("case").onchange=e=>{ui.task=Number(e.target.value);ui.actual=false;loadFlight(!reduced.matches);};
  $("seed").onchange=e=>{ui.seed=Number(e.target.value);ui.actual=false;loadFlight(false);};
  $("actual").onclick=()=>{if (currentDraw) {ui.actual=!ui.actual;loadFlight(true);}};
  document.addEventListener("visibilitychange",()=>{if (document.hidden && running) seek(position);});
}

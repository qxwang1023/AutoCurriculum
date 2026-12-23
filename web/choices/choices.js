"use strict";
const get=id=>document.getElementById(id);
const text=(id,s)=>{get(id).textContent=s;};
const html=(id,s)=>{get(id).innerHTML=s;};
const click=(id,fn)=>get(id).addEventListener("click",fn);
const {cases,summary}=JSON.parse(get("data").textContent);
const params=new URLSearchParams(location.search);
const partitions=[...new Set(cases.map(r=>r.split))];
const tr=(zh,en)=>english?en:zh;
const pairIndex=(s,n)=>cases.findIndex(r=>r.split===s&&r.pair===Number(n));
let index=pairIndex(params.get("split"),params.get("pair"));
if(index<0)index=summary.example;
let english=params.get("lang")==="en";
const coords=arr=>arr?arr.join(" / ").replaceAll("-","−"):"—";
const fmt=n=>n.toLocaleString("en-US");
const reason=cue=>({
  unseen:tr("未练过","Unseen"),counts:tr("零推力","Coasts"),
  link:tr("有衔接","Link"),fresh:tr("随机","Random")
})[cue];
const student=n=>tr("学生 "+n,"Student "+n);
const fields=[...document.querySelectorAll("[data-en]")].map(el=>[el,el.textContent]);
function setup(){
  document.documentElement.lang=english?"en":"zh-CN";
  document.title=tr("AutoCurriculum · 第一次选题分歧","AutoCurriculum · First different lesson");
  for(const [el,cn] of fields)el.textContent=tr(cn,el.dataset.en);
  text("lang",tr("English","中文"));
  get("replay").href=tr("practice.html","practice.html?lang=en");
  get("results").href=tr("precision.html","precision.html?lang=en");
  html("score",`<strong>${summary.aligned} / ${summary.pairs}</strong><span>${tr("首次分歧时选题条件相同","Pairs with matched inputs at first difference")}</span>`);
  const links=summary.counts.link||0;
  text("intro",tr(`两名学生按同一顺序做题，探索时动作可以不同。首次分歧前共同练习的中位数是 ${summary.common_median} 题。${links} 对学生中至少有一方优先复习了能衔接后续经验的题目。`,
    `Two students get the same lessons but can try different actions. The median common course lasted ${summary.common_median} lessons. In ${links} pairs at least one teacher prioritized a link to a previously credited row.`));
  get("split").replaceChildren(...partitions.map(k=>new Option(k,k)));
  get("pair").replaceChildren(...[1,2,3,4].map(k=>new Option(tr("第 "+k+" 对","Pair "+k),k)));
  const earliest=cases.reduce((i,r,j)=>r.prefix<cases[i].prefix?j:i,0);
  const longest=cases.reduce((i,r,j)=>r.prefix>cases[i].prefix?j:i,0);
  const shortcuts=[[summary.example,tr("首例","Example")],[earliest,tr("最早分歧","Earliest")],[longest,tr("最长共同课表","Longest prefix")]];
  const two=cases.findIndex(r=>r.left?.link&&r.right?.link);
  if(two>=0)shortcuts.push([two,tr("双方都复习","Both review")]);
  get("topics").replaceChildren(...shortcuts.map(([i,label])=>{
    const b=document.createElement("button");
    b.textContent=label;b.dataset.at=String(i);
    b.addEventListener("click",()=>show(i));
    return b;
  }));
  show(index);
}
function renderSide(s,label){
  const title=tr(["编号","已知起点","零推力","依据","分值"],["ID","Known start","Coasts","Cue","Rank"]);
  const row=(items,style="")=>`<div class="menu ${style}">${items.map((v,i)=>i===0||i===4?"<b>"+v+"</b>":"<span>"+v+"</span>").join("")}</div>`;
  const list=s.menu.map(r=>row([r.id,coords(r.launch),r.counts[0]??"—",reason(r.reason),r.rank],r.id===s.index?"chosen":"")).join("");
  const desc=tr("选中 B"+s.bucket+" · "+s.index+" 号","Chose B"+s.bucket+" · ID "+s.index);
  const received=s.copied?tr("已交给另一名学生的同伴对照组","Copied to the other student's peer arm"):
    tr("对方的同伴课表已结束","The other peer already finished");
  const lead=tr("选中后查看起点","Start after selection");
  return `<section class="side ${label==="B"?"second":""}" aria-label="${student(label)}">
   <header><span>${student(label)}　${s.seed}　·　${fmt(s.spent)}${tr(" 步"," steps")}</span>
    <strong>${desc}　·　${reason(s.cue)}</strong>
    <span>${lead}　${coords(s.chosen)}</span>
   </header>${list?row(title,"title")+list:""}
   <div class="detail">${received}</div></section>`;
}
function moves(path,at){
  return `<span class="moves">${Array.from(path,(a,j)=>j+1===at?"<b>"+a+"</b>":"<i>"+a+"</i>").join("")}</span>`;
}
function flight(e,label,other){
  const result=v=>v==="soft"?tr("软着陆","landed"):tr("失败","missed");
  const meta=tr("第 "+e.draw+" 题　起点 ","Lesson "+e.draw+"　Start ")+coords(e.launch);
  return `<div class="prior"><small>${meta}</small>
   <div>${label}　${moves(e.path,e.step)}　${result(e.outcome)}</div>
   <div>${other}　${moves(e.other_path,-1)}　${result(e.other_outcome)}</div></div>`;
}
function proof(s,side){
  const other=side==="A"?"B":"A";
  if(!s.link){
    const note=s.cue==="unseen"?tr("先前没有这样的衔接可用。未练过的题目计 −1 分，取清单中第一个未练过的编号。",
       "No candidate had a usable link. Unseen IDs rank −1, so the first unseen ID wins."):
       s.cue==="counts"?tr("候选题都见过。选择记录中零推力次数最少的题，次数相同时取靠前的编号。",
       "All candidates were known. The fewest recorded coasts win. Sample order breaks ties."):
       tr("这次保留了初始随机提议。","The original uniform proposal was retained.");
    return `<div class="side ${side==="B"?"second":""}"><h3>${student(side)} · ${reason(s.cue)}</h3><p>${note}</p></div>`;
  }
  const {edge,source,target,credit}=s.link;
  const a=coords(source),b=coords(target);
  const how=credit.via?tr("到达此前已获标记的行 "+coords(credit.via),"reached the previously credited row "+coords(credit.via)):
    tr("完成了一次软着陆","landed safely");
  const why=tr(`第 ${edge.draw} 题第 ${edge.step} 步，从行 ${a} 进入行 ${b}。`,
    `On lesson ${edge.draw}, action ${edge.step} led from row ${a} to row ${b}.`);
  const later=tr(`第 ${credit.draw} 题第 ${credit.step} 步从后一行出发，${how}。教师标记了后一行，前一行仍待复习。`,
    `At action ${credit.step} of lesson ${credit.draw} the student left the second row and ${how}. That row gained credit. The first still needed review.`);
  const tail=tr("行按高度、速度、燃料组排列。方格是实际推力，深色为相关动作。",
                "Rows show height, velocity and fuel group. Dark tiles mark the relevant thrusts.");
  return `<div class="side ${side==="B"?"second":""}"><h3>${student(side)} · ${tr("为什么优先复习","Why this review came first")}</h3>
    <p>${why}</p>${flight(edge,side,other)}
    <p>${later}</p>${flight(credit,side,other)}<p class="detail">${tail}</p></div>`;
}
function show(i){
  index=(i+cases.length)%cases.length;
  const item=cases[index];
  get("split").value=item.split;get("pair").value=String(item.pair);
  for(const b of get("topics").children)b.setAttribute("aria-pressed",String(+b.dataset.at===index));
  const {left:a,right:b}=item;
  if(!a){
    text("decision",tr("在共同长度内，两条课表相同。","The shared part of both courses was identical."));
    for(const id of ["inputs","sides","hint","proof"])text(id,"");
    get("evidence").hidden=true;
    return;
  }
  get("evidence").hidden=false;
  const label=item.kind==="unaligned"?tr("输入条件不同","Different inputs"):tr("同一份候选清单","Identical ordered menu");
  const prior=tr(`前 ${item.prefix} 题相同，第 ${item.draw} 题分开`,
    `First ${item.prefix} lessons matched. Different choices on lesson ${item.draw}.`);
  html("decision",`<h2>${prior}</h2><strong>${label}</strong>`);
  const inputs=s=>tr(`时段 ${s.window}　·　B${s.bucket} 概率 ${(100*s.probability).toFixed(2)}%　·　初始提议 ${s.proposal} 号　·　门控 ${s.gate.toFixed(4)} ${s.gate<s.threshold?"<":"≥"} ${s.threshold}`,
    `Window ${s.window}　·　B${s.bucket} probability ${(100*s.probability).toFixed(2)}%　·　Proposed ID ${s.proposal}　·　Gate ${s.gate.toFixed(4)} ${s.gate<s.threshold?"<":"≥"} ${s.threshold}`);
  text("inputs",item.mismatch.length?"A　"+inputs(a)+"　 B　"+inputs(b):inputs(a));
  html("sides",renderSide(a,"A")+renderSide(b,"B"));
  const hint=tr("按抽取顺序列出，分值最小者优先，同分选最靠前的一题。已记录的衔接为 −2，未练过为 −1，其余取共享行中零推力的累计次数。未知起点用横线表示。",
   "The lowest rank wins, with ties settled in draw order. An eligible link ranks −2, an unseen ID ranks −1, and the remaining rows use their recorded coast counts. Dashes hide unknown starts.");
  text("hint",hint);
  html("proof",proof(a,"A")+proof(b,"B"));
}
function save(type){
  const body=type==="csv"?JSON.parse(get("rows").textContent):get("data").textContent+"\n";
  const mime=type==="csv"?"text/csv":"application/json";
  const url=URL.createObjectURL(new Blob([body],{type:mime+";charset=utf-8"}));
  const link=document.createElement("a");
  link.download="choices."+type;link.href=url;link.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
click("lang",()=>{english=!english;setup();});
click("previous",()=>show(index-1));click("next",()=>show(index+1));
for(const name of ["pair","split"])get(name).addEventListener("change",()=>show(pairIndex(get("split").value,get("pair").value)));
for(const type of ["csv","json"])click(type,()=>save(type));
setup();

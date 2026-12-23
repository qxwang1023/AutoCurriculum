"use strict";
const get=id=>document.getElementById(id);
const all=(sel,root=document)=>Array.from(root.querySelectorAll(sel));
const html=(id,value)=>get(id).innerHTML=value;
const text=(id,value)=>get(id).textContent=value;
const on=(id,evt,fn)=>get(id).addEventListener(evt,fn);
const click=(id,fn)=>on(id,"click",fn);
const change=(id,fn)=>on(id,"change",e=>fn(e.target.value));
const read=id=>JSON.parse(get(id).textContent);
const D=read("study"),A=read("archive"),cfg=D.config,splits=Object.keys(cfg.splits);
const arms=["live","yoked","clock"],others=arms.slice(1);
const args=new URLSearchParams(location.search);
const choice=(v,known,defaultValue)=>known.includes(v)?v:defaultValue;
const index=(value,limit,fallback)=>value!==null&&/^\d+$/.test(value)&&+value<limit?+value:fallback;
const cases=D.records.examples;
const sample=cases.focus||cases.present||cases.yoked_won||{split:splits[0],slot:0,task:0};
const initial=choice(args.get("split"),splits,sample.split);
const studentPosition=cfg.splits[initial].indexOf(+args.get("seed"));
const S={
 en:args.get("lang")==="en",base:choice(args.get("control"),others,"yoked"),
 metric:choice(args.get("metric"),["auc","end"],"end"),split:initial,
 slot:studentPosition<0?sample.slot:studentPosition,task:index(args.get("task"),355,sample.task),
 cp:index(args.get("cp"),21,20),pick:initial,level:6,phase:"",unit:"step",
 selected:"",local:initial,stepPlot:1
};
S.phase="live-"+S.base;
const tr=(zh,en)=>S.en?en:zh;
const caption=key=>({live:tr("实时 106","Live 106"),clock:tr("固定 089","Fixed 089"),yoked:tr("同伴课表","Peer tape")})[key];
const metricName=k=>k==="auc"?tr("学习面积","Area"):tr("末次成功率","Final success");
const pct=(n,d=3)=>(n*100).toFixed(d)+"%";
const pp=()=>tr(" 个百分点"," pp");
const signed=(v,d=3)=>(v>0?"+":v<0?"−":"")+Math.abs(v).toFixed(d);
const format=(n,m=S.metric)=>m==="end"?signed(n*100,4):signed(n,6);
const unit=(m=S.metric)=>m==="end"?pp():"";
const number=n=>n.toLocaleString("en-US");
const coords=s=>s[0]+" / "+signed(s[1],0)+" / "+s[2];
const active=()=>"live-"+S.base;
const current=()=>D.effects[active()][S.metric];
const rowData=()=>D.blocks[active()][S.metric];
const marker=x=>x>0?"win":x<0?"loss":"tie";
const symbol=x=>x>0?"+":x<0?"−":"·";
const meaning=x=>x>0?tr("实时领先","Live leads"):x<0?tr("对照领先","Control leads"):tr("持平","Tied");
const tone=n=>n>0?"up":n<0?"down":"";
const tag=x=>({gain:tr("稳定提升","Stable gain"),loss:tr("稳定下降","Stable loss"),unresolved:tr("未达到稳定标准","Unresolved"),unmatched:tr("份额未匹配","Exposure mismatch")})[x];
const limits=()=>D.plan.analysis.positive_splits;
function rail(id,labels,selected,handler){
  const bar=get(id);
  bar.replaceChildren(...labels.map(([value,label])=>{
    const button=document.createElement("button");
    button.textContent=label;
    button.dataset.key=String(value);
    button.setAttribute("aria-pressed",String(selected===value));
    button.addEventListener("click",()=>{
      handler(value);
      bar.querySelector('[data-key="'+value+'"]')?.focus({preventScroll:true});
    });
    return button;
  }));
}
function select(id,options,value){
  const target=get(id);
  target.replaceChildren(...options.map(([k,txt])=>new Option(txt,String(k),false,String(k)===String(value))));
}
function table(headers,rows){
  return `<table><thead><tr>${headers.map(h=>`<th scope="col">${h}</th>`).join("")}</tr></thead>
  <tbody>${rows.map(r=>`<tr>${r.map((v,j)=>j?`<td>${v}</td>`:`<th scope="row">${v}</th>`).join("")}</tr>`).join("")}</tbody></table>`;
}
function message(error){
  const node=get("notice");
  node.hidden=false;
  node.textContent=tr("未能读取内嵌数据。请使用近期版本的 Chrome 或 Edge 离线打开。","Unable to load embedded data. Open this file offline in a recent Chrome or Edge. ")+String(error);
}
async function decompress(raw){
  const bytes=Uint8Array.from(atob(raw),x=>x.charCodeAt(0));
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
  return new Response(stream);
}
function save(name,content){
  const url=URL.createObjectURL(content);
  const link=document.createElement("a");
  link.href=url;link.download=name;
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function localize(){
  document.documentElement.lang=S.en?"en":"zh-CN";
  document.title=tr("AutoCurriculum · 实时反馈的独立复验","AutoCurriculum · Replicating the feedback comparison");
  all("[data-en]").forEach(node=>{
    if(!("zh" in node.dataset))node.dataset.zh=node.textContent;
    node.textContent=S.en?node.dataset.en:node.dataset.zh;
  });
  const labels={measures:["选择指标","Measure"],controls:["选择对照","Control"],
    windows:["可见拆分","Visible partitions"],timelineMode:["学习对照","Learning comparison"],unit:["计量单位","Exposure unit"]};
  for(const [k,t] of Object.entries(labels))get(k).setAttribute("aria-label",tr(...t));
  document.querySelector("[data-nav]").setAttribute("aria-label",tr("研究","Study"));
  text("lang",tr("English","中文"));
  get("practice").href=tr("practice.html","practice.html?lang=en");
}

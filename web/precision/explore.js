let scene=null,travel=0;
const trainingStep=()=>number(S.cp*cfg.stride);
const student=()=>scene.students[S.slot];
const seed=()=>cfg.splits[S.split][S.slot];
const result=(m,cp)=>student()[m].flags[cp][S.task]==="1";
const landed=b=>b?tr("软着陆","Landed"):tr("失败","Missed");
function selectedTools(){
  const keys=[
    ["focus",tr("上轮难例","Earlier hard case")],
    [S.base+"_won",tr("实时领先","Live wins")],
    [S.base+"_lost",tr("对照领先","Control wins")]
  ].filter(([k])=>Object.hasOwn(cases,k));
  get("examples").replaceChildren(...keys.map(([name,text])=>{
    const b=document.createElement("button");
    b.textContent=text;b.dataset.case=name;
    b.addEventListener("click",()=>{
      loadScene({...cases[name],cp:20});
    });
    return b;
  }));
}
function settings(){
  select("split",splits.map(k=>[k,k]),S.split);
  select("seed",cfg.splits[S.split].map((s,j)=>[j,(j+1)+" · "+s]),S.slot);
  const group=scene.starts[S.task][0];
  const parts=[0,1,2,3,4].map(k=>[k,"B"+(k+1)+" · "+scene.starts.filter(v=>v[0]===k).length]);
  select("bucket",parts,group);
  const items=scene.starts.flatMap((v,i)=>v[0]===group?[[i,coords(v.slice(1))]]:[]);
  select("task",items,S.task);
}
function compareStarts(){
  if(!scene||S.selected!==S.split)return [];
  const live=student().live.flags[S.cp],other=student()[S.base].flags[S.cp],indices=[];
  let wins=0;
  for(let i=0;i<live.length;i++)if(live[i]!==other[i]){
    indices.push(i);if(live[i]==="1")wins++;
  }
  const n=indices.length,k=indices.indexOf(S.task);
  const counts=tr("本种子当前 355 个起点中，实时独胜 "+wins+" 个，"+caption(S.base)+"独胜 "+(n-wins)+" 个。",
    "At this checkpoint across 355 starts, live beats "+caption(S.base)+" on "+wins+" and loses on "+(n-wins)+".");
  text("different",counts+(k<0?"":tr(" 当前分歧 "," Difference ")+(k+1)+" / "+n));
  get("findDiff").disabled=!n||(n===1&&k===0);
  return indices;
}
function seek(){
  get("time").value=String(S.cp);
  get("time").setAttribute("aria-valuetext",trainingStep()+tr(" 步"," steps"));
  text("step",trainingStep());
  compareStarts();
  for(const b of all("button[data-at]",get("strips"))){
    b.setAttribute("aria-pressed",String(+b.dataset.at===S.cp));
  }
  html("instant",arms.map(m=>{
    const ok=result(m,S.cp);
    return `<span>${caption(m)}　<b class="${ok?"up":"down"}">${landed(ok)}</b></span>`;
  }).join(""));
}
function failures(){
  const incidents=arms.flatMap(m=>{
    const e=student()[m].miss[S.task];
    if(!e)return [];
    const path=Array.from(e.path).map((v,t)=>`<i class="${t+1===e.first?"fail":""}">${v}</i>`).join("");
    const kind={strict:tr("唯一最高分","unique maximum"),unvisited:tr("未访问","unvisited"),tie:tr("并列最高分","tie")}[e.kind];
    const note=tr("第 "+e.first+" 步，"+coords(e.state)+"，推力 "+e.action+"，"+kind+"。仍可尝试的推力为 "+e.possible.join(" / ")+"。",
      "Step "+e.first+" · "+coords(e.state)+" · thrust "+e.action+" · "+kind+". Viable thrusts "+e.possible.join(" / ")+".");
    return [`<div class="incident"><b>${caption(m)}</b><div>${path}</div><span>${note}</span></div>`];
  });
  const intro=tr("下方仅列出 40,000 步时的失败航迹。橙色标记首次无法挽回的动作。可行性在锁定后由独立物理检查得出。",
    "Only missed flights at 40,000 steps appear below. Orange marks the first irreversible action. Feasibility was checked separately after lock.");
  const note=incidents.length?intro:tr("40,000 步时三组均软着陆。","All three landed at 40,000 steps.");
  html("failures",`<p class="note">${note}</p>${incidents.join("")}`);
}
function launch(){
  if(!scene||S.selected!==S.split)return;
  selectedTools();settings();
  const [b,h,v,f]=scene.starts[S.task];
  const intro=tr("绿色勾为成功，橙色叉为失败。点选任一格或拖动滑块。","Green checks indicate success. Orange crosses indicate misses. Select a cell or move the slider.");
  html("conditions",`<h3>${S.split} · B${b+1}　${coords([h,v,f])}</h3><span>${intro}</span>`);
  const rows=arms.map(m=>{
    const buttons=student()[m].flags.map((_,i)=>{
      const ok=result(m,i);
      const label=caption(m)+" · "+number(i*2000)+tr(" 步"," steps")+" · "+landed(ok);
      return `<button data-at="${i}" title="${label}" aria-label="${label}" class="${ok?"ok":"bad"}">${ok?"✓":"×"}</button>`;
    });
    return `<div class="strip-row"><strong>${caption(m)}</strong>${buttons.join("")}</div>`;
  });
  const stops=Array.from({length:21},(_,i)=>`<span>${i%5?"":i===0?"0":2*i+"k"}</span>`).join("");
  html("strips",rows.join("")+`<div class="strip-row labels"><span></span>${stops}</div>`);
  seek();failures();
}
async function loadScene(next={}){
  const stamp=++travel;
  Object.assign(S,next);
  get("scene").setAttribute("aria-busy","true");
  text("copied","");
  try{
    if(!scene||S.selected!==S.split){
      const group=S.split;
      const info=await (await decompress(A.streams[group])).json();
      if(stamp!==travel)return;
      if(info.students.length!==32||info.starts.length!==355)throw Error("Incomplete Z stream");
      scene=info;S.selected=group;
    }
    if(stamp===travel){
      if(S.pick!==S.split)setCell(S.split,6);
      S.local=S.split;local();
      launch();
    }
  }catch(e){message(e);}
  finally{if(stamp===travel)get("scene").setAttribute("aria-busy","false");}
}
function locationForStudent(){
  const link=new URL(window.location.href);
  link.search=new URLSearchParams({lang:S.en?"en":"zh",control:S.base,metric:S.metric,
    split:S.split,seed:seed(),task:S.task,cp:S.cp}).toString();
  link.hash="starts";
  return link.href;
}
function exploreEvents(){
  click("findDiff",()=>{
    const indices=compareStarts();
    if(indices.length)loadScene({task:indices.find(i=>i>S.task)??indices[0]});
  });
  change("split",split=>loadScene({split}));
  change("seed",slot=>loadScene({slot:+slot}));
  change("bucket",b=>loadScene({task:scene.starts.findIndex(r=>r[0]===+b)}));
  change("task",task=>loadScene({task:+task}));
  on("time","input",e=>{S.cp=+e.target.value;seek();text("copied","");});
  on("strips","click",e=>{
    const button=e.target.closest("[data-at]");
    if(button){S.cp=+button.dataset.at;seek();text("copied","");}
  });
  click("link",async()=>{
    if(S.selected!==S.split)return;
    const href=locationForStudent();
    try{
      await navigator.clipboard.writeText(href);
      text("copied",tr("已复制当前起点、种子与检查点的本地链接。","Local link to this launch, seed and checkpoint copied."));
    }catch{
      text("copied",href);
      const range=document.createRange();
      range.selectNodeContents(get("copied"));
      const selection=window.getSelection();
      selection.removeAllRanges();selection.addRange(range);
    }
  });
}

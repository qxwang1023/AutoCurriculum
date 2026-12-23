const endings = {soft:["软着陆","Soft landing"],crash:["坠毁","Crash"],timeout:["超时","Timeout"],escape:["越界","Escape"]};
const lanes=["A","B"];
let flights=[],anim=0,anchor=0,progress=0,ceiling=16;
const coords = s=>[s.h,s.v,s.f];
function decodePath(start,text){
  let [h,v,f]=start, outcome="";
  const frames=[{h,v,f,a:null}];
  for(const digit of text){
    const a=Number(digit);
    if(outcome||!"012".includes(digit)||a>f)throw Error("Invalid saved flight");
    v+=a-1;f-=a;h+=v;
    if(h<=0){h=0;outcome=v>=-1?"soft":"crash";}
    else if(h>40)outcome="escape";
    else if(frames.length===24)outcome="timeout";
    frames.push({h,v,f,a});
  }
  if(!outcome)throw Error("Incomplete flight");
  return {start,text,frames,outcome};
}
function laneMarkup(k){
  const side=k==="A"?"left":"right";
  return `<div class="telemetry">
    <div class="vessel"><span>${k}</span><select id="${side}"></select></div>
    <div class="meters" id="meters${k}"></div>
   </div>
   <div class="pathGuide"></div>
   <div class="vehicle" id="ship${k}">
    <svg viewBox="0 0 96 84" aria-hidden="true">
     <defs>
      <linearGradient id="metal${k}"><stop stop-color="#7895a8"/><stop offset=".26" stop-color="#f4f8fd"/><stop offset=".65" stop-color="#dbe6ec"/><stop offset="1" stop-color="#7394ab"/></linearGradient>
      <linearGradient id="jet${k}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#fff"/><stop offset=".25" stop-color="#ffef96"/><stop offset=".65" stop-color="#ffa332"/><stop offset="1" stop-color="#ff7643" stop-opacity="0"/></linearGradient>
     </defs>
     <g class="flame"><path d="M38 68Q36 83 48 106Q60 85 58 68Z" fill="url(#jet${k})"/><path d="M43 69L48 87L53 69" fill="#fff"/></g>
     <g fill="none" stroke="#d1e3e8" stroke-width="3" stroke-linejoin="round">
      <path d="M30 52L21 60 12 79M18 64L36 64 23 55M66 52L75 60 84 79M78 64H60L73 55M64 26V9"/>
     </g>
     <path d="M4 78h16v5H4zM76 78h16v5H76z" fill="var(--tone)"/>
     <path d="M38 60L34 72H62L58 60" fill="#13243b" stroke="#a1b9d1" stroke-width="2"/>
     <path d="M23 44L18 49V62L27 66H69L78 62V49L73 44Z" fill="url(#metal${k})" stroke="#183b51" stroke-width="1.7"/>
     <path d="M21 51H76V58H21Z" fill="var(--tone)"/><path d="M27 52H44M58 52H68" stroke="#21415b" stroke-width="3"/>
     <path d="M25 43L30 21L40 15H56L66 21L71 43Z" fill="url(#metal${k})" stroke="#2a506a" stroke-width="1.5"/>
     <path d="M33 24H63L65 36L58 39H38L31 36Z" fill="#142e4c" stroke="var(--tone)" stroke-width="2"/>
     <path d="M41 26L37 35M45 26L41 35" stroke="#6495af" stroke-width="2"/>
     <rect x="41" y="10" width="14" height="6" rx="2" fill="var(--tone)"/>
     <circle cx="64" cy="8" r="3.8" fill="var(--tone)"/>
     <circle cx="23" cy="57" r="2" fill="#ffffec"/><circle cx="73" cy="57" r="2" fill="#ffffec"/>
    </svg>
    <div class="impact" aria-hidden="true"></div>
   </div>
   <svg class="platform" viewBox="0 0 160 19" aria-hidden="true">
    <path d="M16 2H144L156 9H4Z" fill="#486d86"/><path d="M0 9H160L151 16H10Z" fill="#091e38"/>
    <path d="M15 2H145" stroke="var(--tone)" stroke-width="3"/><path d="M32 9L25 16M46 9L39 16M60 9L53 16M107 9L100 16M121 9L114 16M135 9L128 16" stroke="#83a0b5" stroke-width="4"/>
    <path d="M12 7V1M148 7V1" stroke="#fff" stroke-width="3"/>
   </svg>
   <div class="verdict" id="verdict${k}"></div>`;
}
function setupLanes(){
  setHTML("port",laneMarkup("A"));
  setHTML("starboard",laneMarkup("B"));
  for(const id of ["left","right"]){
    change(id,value=>{
      const other=id==="left"?"right":"left";
      if(S[other]===value)S[other]=S[id];
      S[id]=value;S.focus=id==="left"?0:1;
      unloadExample();resetFlight(false);
    });
  }
}
function unloadExample(){
  S.example="";press("examples","");
}
function selectCases(){
  rail("examples",["gain","miss","fuel"].filter(k=>has(examples,k)),S.example,k=>lang(caseNames[k]),k=>{
    S.example=k;
    visit(examples[k],true);
  });
}
function fillLocations(){
  const current=taskInfo()[0];
  select("split",splits.map(k=>[k,k]),S.split);
  select("seed",cfg.splits[S.split].map((n,i)=>[i,n]),S.slot);
  select("bucket",D.counts.sealed.map((n,b)=>[b,"B"+(b+1)+" · "+n]),current);
  select("origin",scene.starts.map((x,k)=>[k,xyz(x.slice(1))]).filter(r=>scene.starts[r[0]][0]===current),S.task);
}
function reword(){
  selectCases();
  fillLocations();
  for(const id of ["left","right"])select(id,names.map(m=>[m,title(m)]),S[id]);
  setHTML("ruler",Array.from({length:5},(_,j)=>`<span style="bottom:${25*j}%">${ceiling*j/4}</span>`).join(""));
  byId("point").value=S.cp;
  setText("time",number(S.cp*cfg.stride)+tr(" 步"," steps"));
  setText("compareTime",S.cp>=10?tr("看训练早期","View early"):tr("看训练末次","View final"));
  for(const [j,k] of lanes.entries()){
    byId("ship"+k).dataset.frame="";
    const labels=[tr("高度","Height"),tr("速度","Speed"),tr("燃料","Fuel"),tr("推力","Burn")];
    setHTML("meters"+k,labels.map((v,i)=>`<div><span>${v}</span><strong id="value${k}${i}"></strong></div>`).join(""));
    const text=flights[j].text;
    const target=byId("strip"+k);
    target.replaceChildren();
    const badge=document.createElement("b");badge.textContent=k;target.append(badge);
    Array.from(text).forEach((a,index)=>{
      const control=document.createElement("button");
      control.textContent=a;
      control.dataset.burn=a;
      control.title=k+" · "+tr("第 "+(index+1)+" 步，推力 "+a,"Step "+(index+1)+", thrust "+a);
      control.setAttribute("aria-label",control.title);
      control.addEventListener("click",()=>seek(index+1));
      target.append(control);
    });
  }
  rail("focus",[0,1],S.focus,j=>lanes[j],j=>{S.focus=j;press("focus",j);lesson();});
  lesson();
  const entry=taskInfo();
  const first=flights[0].text,second=flights[1].text;
  const diverge=Array.from(first).findIndex((x,i)=>x!==second[i]);
  const explain=diverge<0?tr("动作序列相同。","Identical actions."):
    tr("第 "+(diverge+1)+" 步开始采用不同推力。","Thrust first differs at step "+(diverge+1)+".");
  const meta=entry[0]===4?tr("B5 的燃料余量最少。","B5 has the least spare fuel."):"";
  setHTML("flight-note",`<span>${explain} ${meta}</span><span>${tr("案例按结局挑选，统计保留全部起点。","Examples selected by outcome. Estimates use every held-out start.")}</span>`);
}
function resetFlight(autoplay){
  stop();
  if(!scene||S.loaded!==S.split)return;
  flights=[S.left,S.right].map(m=>{
    const path=arm(m).paths[S.cp].split(".")[S.task];
    return decodePath(taskInfo().slice(1),path);
  });
  S.tick=0;
  progress=0;
  byId("tick").max=Math.max(...flights.map(x=>x.text.length));
  ceiling=Math.max(4,4*Math.ceil(Math.max(...flights.flatMap(x=>x.frames.map(s=>s.h)))/4));
  reword();paint(0);
  if(autoplay&&!reduced.matches)play(true);
}
async function visit(next,autoplay=false,frame=0){
  stop();
  const active=++reading;
  Object.assign(S,next);
  if(S.left===S.right)S.right=S.left==="live"?"yoked":"live";
  S.focus=0;
  if(S.loaded!==S.split){
    const id=S.split;
    document.querySelector(".cockpit").setAttribute("aria-busy","true");
    try{
      const data=await (await inflate(A.streams[id])).json();
      if(active!==reading)return;
      scene=data;S.loaded=id;
    }catch(e){alertError(e);return;}
    finally{if(active===reading)document.querySelector(".cockpit").removeAttribute("aria-busy");}
  }
  if(active!==reading)return;
  document.querySelector(".cockpit").removeAttribute("aria-busy");
  resetFlight(autoplay);
  if(frame)seek(frame);
}
function stop(){
  S.playing=false;cancelAnimationFrame(anim);anim=0;
  setHTML("play",'<svg aria-hidden="true"><use href="#playIcon"/></svg>');
  label("play",tr("播放","Play"));
}
function seek(step){
  stop();
  paint(Math.max(0,Math.min(step,+byId("tick").max)));
}
function play(launch=false){
  if(!flights.length)return;
  if(progress>=+byId("tick").max||launch)paint(0);
  if(S.playing)return;
  S.playing=true;
  setHTML("play",'<svg aria-hidden="true"><use href="#pauseIcon"/></svg>');
  label("play",tr("暂停","Pause"));
  anchor=performance.now()+(launch?500:0);
  const run=now=>{
    if(!S.playing)return;
    if(now>=anchor){
      const next=Math.min(+byId("tick").max,progress+Math.min(100,now-anchor)*Number(byId("speed").value)/800);
      anchor=now;
      paint(next);
      if(next>=+byId("tick").max){stop();paint(next);return;}
    }
    anim=requestAnimationFrame(run);
  };
  anim=requestAnimationFrame(run);
}
function paint(value){
  if(!flights.length)return;
  progress=value;
  const n=Math.floor(value);
  S.tick=n;byId("tick").value=n;
  const limit=+byId("tick").max;
  setText("step",pad(n)+" / "+pad(limit));
  byId("before").disabled=n===0;
  byId("after").disabled=n>=limit;
  for(const [i,k] of lanes.entries()){
    const f=flights[i],j=Math.min(n,f.text.length),s=f.frames[j],next=f.frames[j+1];
    const moving=next&&value>j;
    const a=moving?next.a:s.a;
    const h=moving&&!reduced.matches?s.h+(next.h-s.h)*(value-j):s.h;
    const ship=byId("ship"+k);
    ship.style.setProperty("--lift",Math.max(0,h/ceiling));
    ship.dataset.power=String(next&&moving?a:0);
    ship.classList.toggle("impacting",!next&&f.outcome==="crash");
    if(ship.dataset.frame===String(j)+"-"+a+"-"+S.playing)continue;
    ship.dataset.frame=String(j)+"-"+a+"-"+S.playing;
    [s.h,withSign(s.v),s.f,a===null?"–":a].forEach((x,l)=>setText("value"+k+l,x));
    byId("verdict"+k).dataset.finish=next?"":f.outcome;
    setText("verdict"+k,next?(S.playing?tr("试飞中","Flying"):n?tr("第 "+n+" 步","Step "+n):tr("待起飞","Ready")):
      lang(endings[f.outcome])+" · "+f.text.length+tr(" 步"," steps"));
    all("button",byId("strip"+k)).forEach((btn,l)=>{
      btn.classList.toggle("spent",l<j);
      btn.classList.toggle("at",l===(moving?j:j-1));
    });
  }
}
function lesson(){
  const m=course(), job=arm(m);
  const d=job.decisions[S.cp];
  if(!d){
    setHTML("lesson",`<p class="empty">${tr("尚未训练，当前没有选题记录。拖动下方时间轴查看训练后的策略。","No lesson yet. Move the training slider to see a later policy.")}</p>`);return;
  }
  const [tick,b,idx,why,prob,details]=d,launch=scene.train[b][idx];
  const options=job.options&&job.options[S.cp];
  const label=title(m);
  let message="",more="";
  if(m==="live"&&options){
    message=tr("从同桶的 8 个练过的起点中，选飞行途中访问次数最少的状态分箱。","Of eight familiar starts in this bucket, choose the least visited state bin. Visits during flight count too.");
    const peak=Math.max(...options.map(o=>o[2]),1);
    more=`<div class="rank-key"><span>${tr("高 / 速 / 燃料","Height / speed / fuel")}</span><span>${tr("访问次数","Visits")}</span></div><div class="menu-rows">${options.map(([i,counts,n])=>`<div class="menu-row ${i===idx?"chosen":""}"><span>${xyz(scene.train[b][i])}</span><i><em style="width:${100*n/peak}%"></em></i><b>${n}</b>${i===idx?'<strong aria-label="'+tr("已选","Chosen")+'">✓</strong>':""}</div>`).join("")}</div>`;
  }else if(m==="live"){
    message=why==="fresh"?tr("这次使用均匀抽到的起点。教师保留 45% 的随机抽题机会。","This lesson used the uniform proposal. A 45% chance of fresh practice is reserved."):
      tr("本桶练过的起点还不足八个，先从训练池里均匀抽题。","Fewer than eight starts are known here, so a uniform proposal was used.");
    more=`<div class="decision-call">${tr("复习阈值","Review threshold")} <b>55%</b><br>${tr("抽签值","Gate draw")} <b>${pct(details[2],1)}</b></div>`;
  }else if(m==="yoked"){
    message=tr("取同伴已经排好的第 "+number(details[0]+1)+" 道题。接收者的成败不会改变课表。","Take lesson "+number(details[0]+1)+" from a partner's saved course. The recipient's performance cannot alter it.");
    const peer=cfg.splits[S.split][S.slot^1];
    more=`<div class="decision-call">${tr("供课同伴","Donor seed")} <b>${peer}</b><br>${tr("同伴课表长度","Tape length")} <b>${number(details[1])}</b></div>
    <p>${why==="tail"?tr("课表用完后，依次沿用最后 256 题。","The list ran out. Its last 256 items repeat in order."):""}</p>
    <button id="seePeer">${tr("查看这对课表","Inspect these schedules")}</button>`;
  }else{
    message=lang(({clock:["按预先冻结的时段概率选桶，桶内均匀抽取。","Use the frozen time profile and draw uniformly inside the bucket."],
      legacy:["同一时段课表，学生使用 013 的旧分箱。","The same frozen time profile, with the original 013 bins."],
      uniform:["每桶抽到的概率都是 20%，再在桶内均匀选题。","Each bucket has a 20% chance. Its starts are drawn uniformly."],
      cycle:["按时段选桶，桶内打乱顺序轮流练习，每轮不重复。","Use the time profile, cycling through a fresh permutation per bucket."],
      reference:["031 依据每桶最近 64 次训练表现更新选桶概率，使用旧分箱。","031 updates bucket weights from the last 64 outcomes in each bucket, using the old bins."]})[m]);
    more=`<div class="decision-call">${tr("本桶概率","Bucket probability")} <b>${pct(prob,2)}</b></div>`;
  }
  setHTML("lesson",`<div class="choice-info"><strong>${label}</strong><span>${tr("第 "+number(tick)+" 步后","After step "+number(tick))}</span></div>
    <div class="chosen-start"><b>B${b+1}</b><strong>${xyz(launch)}</strong><span>${tr("训练起点","Training start")}</span></div>
    <p>${message}</p>${more}<div class="aside-note">${tr("仅显示这个检查点前最近的训练选题。左侧试飞使用封存起点。","This is the most recent training choice. The flight uses a separate, held-out start.")}</div>`);
  if(byId("seePeer"))click("seePeer",()=>{
    byId("recipient").value=studentSeed();
    showPair();jump("donors");
  });
}
function jump(id){
  byId(id).scrollIntoView({behavior:reduced.matches?"instant":"smooth",block:"start"});
}
function listenFlight(){
  setupLanes();
  click("play",()=>{if(S.playing)seek(S.tick);else play();});
  click("before",()=>seek(S.tick-1));click("after",()=>seek(S.tick+1));
  click("restart",()=>{stop();play(true);});
  listen("tick","input",e=>seek(+e.target.value));
  change("split",split=>{unloadExample();visit({split,slot:0});});
  change("seed",slot=>{unloadExample();visit({slot:+slot});});
  change("bucket",b=>{unloadExample();visit({task:scene.starts.findIndex(x=>x[0]===+b)});});
  change("origin",t=>{unloadExample();visit({task:+t});});
  function choosePoint(value){S.cp=value;unloadExample();resetFlight(false);}
  listen("point","input",e=>choosePoint(+e.target.value));
  click("compareTime",()=>choosePoint(S.cp>=10?1:20));
  click("permalink",copyLink);
  document.addEventListener("visibilitychange",()=>{if(document.hidden&&S.playing)seek(S.tick);});
}

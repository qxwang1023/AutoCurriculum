// The origin and every command come from the sealed record. Only replay the chosen path.
const changes = new Map(D.config.arms.cut.fuel.cuts.map(([h,v,q])=>[h+","+v,q]));
const cache = new Map();
let flights=[], different=-1, maximum=1, limitH=16, loading=0, playback=null;
function caseName(key){
 const special = {
  "live-peer_strict_won":L("先滑行再着陆","Saving fuel"),
  "live-peer_strict_lost":L("过早点火","Early burn"),
  early:L("早期分歧","Early disagreement"),
  focus:L("高度 15 · 低燃料","Height 15 · tight fuel"),
  focus_gain:L("高度 15 · 新分箱修复","Height 15 · recovered"),
  height14:L("高度 14 · 需制动","Height 14 · braking"),
  braking:L("高度 14 · 新分箱失误","Height 14 · missed"),
  custom:L("自选对照","Custom selection")
 };
 if(special[key])return special[key];
 const [a,b]=key.split("_")[0].split("-");
 const better=key.endsWith("_won"), both=key.includes("_strict_");
 return labelFor(better?a:b)+L(" 成功，"," lands, ")+labelFor(better?b:a)+L(" 失败"," misses")+
        (both?L(" · 首步明确"," · unique"):"");
}
function exampleMenu(){
 const choices=casesInOrder.map(n=>[n,caseName(n)]);
 // A case name describes one specific comparison. Keep the stored example as a
 // source in fallback mode, but never attach its win or loss to different arms.
 const ref=cases[ui.example];
 const original=ref&&["split","slot","task","a","b","frame"].every(k=>ref[k]===ui[k])&&
   (ui.sync||ui.right===ref.frame);
 const key=original?ui.example:"custom";
 if(!original)choices.unshift(["custom",caseName("custom")]);
 select("example",choices,key);
 $("example").title=caseName(key);
}
function alignment(){
 const current=ui.a+"-"+ui.b;
 const brief={
  "live-peer":L("1023 与同伴","1023 and peer"),
  "live-clock":L("1023 与固定","1023 and fixed"),
  "live-bridge":L("1023 与 106","1023 and 106"),
  "cut-clock":L("固定 · 新旧分箱","Fixed · new and old"),
  "joint-shadow":L("新分箱 · 实时与同伴","1011 · live and peer"),
  "joint-cut":L("新分箱 · 实时与固定","1011 · live and fixed")
 };
 const choices=pairs.map(s=>[s,brief[s]]);
 if(!pairs.includes(current))choices.unshift([current,ui.a===ui.b?labelFor(ui.a):pairName(current)]);
 select("pair",choices,current);
 $("pair").title=pairName(current);
 $("methodA").value=ui.a;$("methodB").value=ui.b;
}
function chooser(){
 exampleMenu();
 const methods=order.map(m=>[m,labelFor(m,true)]);
 select("methodA",methods,ui.a);select("methodB",methods,ui.b);
 alignment();
 select("split",names.map(s=>[s,s]),ui.split);
 const entry=launch[ui.split];
 select("seed",entry.seeds.map((s,i)=>[i,s]),ui.slot);
 select("task",entry.tasks.map(([h,v,f],i)=>[i,"#"+(i+1)+"　"+h+" / "+v+" / "+f]),ui.task);
 $("task").title=L("序号　高度 / 速度 / 燃料","Index　Height / speed / fuel");
 for(const id of ["split","task","seed","openSplit"])$(id).disabled=ui.fallback;
 if(ui.fallback)tip(L("此浏览器可比较内嵌案例的全部教师和训练时刻。浏览其余起点需要支持解压的新版浏览器。",
 "All methods and checkpoints are available for the examples. Use a browser with native decompression to choose other starts."));
}
async function decodeSplit(split) {
 if(cache.has(split))return cache.get(split);
 const entry=launch[split];
 const stream=new Blob([decodeBytes(entry.data)]).stream().pipeThrough(new DecompressionStream("deflate"));
 const buffer=await new Response(stream).arrayBuffer();
 if(buffer.byteLength!==entry.bytes)throw Error("Wrong flight packet length");
 if(globalThis.crypto?.subtle){
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buffer)))
   .map(x=>x.toString(16).padStart(2,"0")).join("");
  if(digest!==entry.sha)throw Error("Damaged flight packet");
 }
 const all=JSON.parse(new TextDecoder().decode(buffer));
 if(all.length!==entry.seeds.length)throw Error("Incorrect seed order");
 if(cache.size>=2) cache.delete(cache.keys().next().value);
 cache.set(split,all);
 return all;
}
function fuelBand([h,v,f],method) {
 if(f<4)return String(f);
 const initial=Math.max(4,Math.floor(Math.sqrt(4*h+2*v*v))-1);
 const threshold=D.config.arms[method].fuel.kind==="energy" ? initial : (changes.get(h+","+v)??initial);
 const [lo,hi]=f<threshold?[4,threshold-1]:[threshold,24];
 return lo===hi?String(lo):lo+"–"+hi;
}
function pathOf(token,initial,method,frame){
 if(!/^[0-7][01][012]{1,24}(\/[0-7]+)?$/.test(token))throw Error("Invalid command record");
 const [commands,extra]=token.slice(2).split("/");
 const masks=[Number(token[0]),...(extra?Array.from(extra,Number):Array.from(commands.slice(1),d=>1<<Number(d)))];
 if(masks.length!==commands.length)throw Error("Missing mask");
 let [h,v,f]=initial;
 const actions=Array.from(commands,Number), states=[[h,v,f]];
 for(let i=0;i<actions.length;i++){
  const a=actions[i], mask=masks[i];
  const allowed=[0,1,2].filter(x=>x<=f&&(mask&(1<<x)));
  if((allowed[0]??0)!==a || a>f || (mask>>Math.min(3,f+1)))throw Error("Path differs from archived controls");
  f-=a;v+=a-1;h+=v;
  states.push([Math.max(0,h),v,f]);
  if((h<=0 || h>40 || i===23)!==(i===actions.length-1))throw Error("Invalid end time");
 }
 const landed=h<=0&&v>=-1;
 if(landed!==(token[1]==="1"))throw Error("Outcome differs from recorded flag");
 return {method,step:frame*2000,actions,masks,states,landed,raw_end_height:h,
    result:landed?"soft":h<=0?"crash":h>40?"escape":"timeout"};
}
function whereDiff(a,b){
 const n=Math.min(a.length,b.length);
 for(let k=0;k<n;k++)if(a[k]!==b[k])return k;
 return -1;
}
function endName(f){
 return ({soft:L("软着陆","Landed"),crash:L("坠毁","Crashed"),escape:L("越界","Escaped"),timeout:L("超时","Timed out")})[f.result];
}
function preference(mask){
 if(!mask)return L("未访问，默认 0","Unvisited, default 0");
 const best=[0,1,2].filter(x=>mask&(1<<x));
 return best.length===1?L("唯一首选 ","Unique ")+best[0]:L("并列 ","Tie ")+best.join("/");
}
function reason(method,time){
 if(!time)return L("尚未训练，未访问的行默认滑行。","Before training, unvisited rows default to coast.");
 if(["peer","shadow"].includes(method))return L("按同伴实时生成的课表顺序练习。","Replays the partner’s recorded lessons in order.");
 if(["clock","cut"].includes(method))return L("按训练进度定各桶概率，桶内均匀抽题。","Scheduled bucket weights and uniform draws within each bucket.");
 if(time<=8000)return L("优先复习有已知落地后续的状态。","Revisits states linked to later success.");
 if(method==="bridge")return L("优先选未练题或滑行记录少的题。","Prioritizes unseen launches and scarce coasts.");
 return L("同桶内优先复习学生偏好点火的状态。","Prioritizes rows favoring a burn within the drawn bucket.");
}
function selectionInfo(){
 const entry=launch[ui.split], [h,v,f]=entry.tasks[ui.task];
 show("coordinates",L("起点　高 ","Start　h ")+h+L("　速度 ","　v ")+v+L("　燃料 ","　fuel ")+f);
 show("identity",ui.split+"　"+entry.seeds[ui.slot]+"　B5 #"+(ui.task+1));
 const [a,b]=flights;
 const left=reason(a.method,a.step),right=reason(b.method,b.step);
 show("why",left===right?L("训练依据　","Practice　")+left:"A　"+left+" B　"+right);
 show("outcomeNote","A "+endName(a)+" · B "+endName(b)+L("　这里展示未见起点的实际结果。单次回放不能代表总体。",
    "　Held-out start. One flight cannot establish an effect."));
 show("divergence",different<0?L("两侧动作相同","Identical commands"):L("第 "+(different+1)+" 步首次分歧","First difference at step "+(different+1)));
 $("gotoChange").disabled=different<0;
 show("paid",fmt(a.step));show("rightPaid",fmt(b.step));
 $("linked").checked=ui.sync;
 $("secondClock").hidden=ui.sync;
 slider("frame",ui.frame);slider("rightFrame",ui.right);
 $("frame").setAttribute("aria-valuetext",fmt(a.step));
 $("rightFrame").setAttribute("aria-valuetext",fmt(b.step));
 document.querySelectorAll("[data-set]").forEach(button=>button.setAttribute("aria-pressed",String(+button.dataset.set===ui.frame)));
}
function stepTitle(flight,side,i){
 const [h,v,f]=flight.states[i];
 return side+" · "+L("第 "+(i+1)+" 步","Step "+(i+1))+" · "+L("推力 ","Thrust ")+flight.actions[i]+
    " · "+[h,v,f].join(" / ")+" · "+preference(flight.masks[i]);
}
function timeline(){
 const width=Math.min(12,maximum);
 html("thrusts",flights.map((flight,k)=>{
  const side=k?"B":"A";
  const digits=flight.actions.map((a,i)=>{
   const title=stepTitle(flight,side,i);
   return '<button data-jump="'+(i+1)+'" data-v="'+a+'" aria-label="'+title+'" title="'+title+'" class="'+
     (i===different?"change":"")+'">'+a+'</button>';
  }).join("");
  return '<div class="thrust-line">'+letter(side)+'<div style="--columns:'+width+'">'+digits+'</div></div>';
 }).join(""));
 $("tick").max=maximum;
 limitH=Math.max(16,Math.ceil(Math.max(...flights.flatMap(f=>f.states.map(s=>s[0])))/4)*4);
 html("scale",Array.from({length:5},(_,j)=>'<span style="bottom:'+25*j+'%">'+limitH*j/4+'</span>').join(""));
}
function instruments(state,a){
 return [L("高度","Height"),L("速度","Speed"),L("燃料","Fuel"),L("推力","Thrust")].map((key,i)=>{
  const x=i===3?(a??"–"):state[i];
  const bar=i===2?'<i class="gauge"><i style="width:'+(100*x/24)+'%"></i></i>':"";
  return "<div><span>"+key+"</span><strong>"+x+"</strong>"+bar+"</div>";
 }).join("");
}
function drawFlight(){
 if(!flights.length)return;
 const t=clamp(ui.tick,0,maximum);
 ui.tick=t;
 slider("tick",t);
 $("prev").disabled=t===0;
 $("next").disabled=t===maximum;
 show("steps",t+" / "+maximum);
 show("event",L("推力序列　0 滑行 · 1 抵消重力 · 2 向上加速","Thrust　0 coast · 1 hold speed · 2 accelerate up"));
 const spoken=[],read=[];
 flights.forEach((f,k)=>{
  const side=k?"B":"A", el=document.querySelector(".lane."+side.toLowerCase());
  const j=Math.min(f.actions.length,t), state=f.states[j], end=j===f.actions.length;
  const a=f.actions[j-1], before=Math.max(0,j-1);
  const height=clamp(state[0]/limitH*100,0,100);
  const craft=el.querySelector(".craft");
  craft.style.bottom=height+"%";craft.dataset.burn=!end&&a?a:0;craft.dataset.end=end?f.result:"";
  el.querySelector(".trail").innerHTML=f.states.slice(0,j).map((s,i)=>
    '<i style="bottom:'+clamp(s[0]/limitH*100,0,100)+'%;opacity:'+Math.min(.95,(i+1)/j)+'"></i>').join("");
  const status=end?endName(f):f.step/1000+"k";
  html("cap"+side,"<b>"+side+"</b><span>"+labelFor(f.method)+'</span><small class="'+
   (end?(f.landed?"ok":"fail"):"")+'">'+status+'</small>');
  html("meters"+side,instruments(state,a));
  const h=f.states[before];
  const tag=preference(f.masks[before]);
  read.push('<div class="readout">'+letter(side)+'<strong>'+tag+'</strong><span>'+
   L("动作前燃料 ","Fuel before ")+h[2]+L(" · 同箱 "," · group ")+fuelBand(h,f.method)+'</span></div>');
  spoken.push([side,labelFor(f.method),status,L("高","h")+state[0],L("速度","v")+state[1],
   L("燃料","fuel")+state[2],L("推力","thrust")+(a??"–"),tag].join(" "));
 });
 $("sky").setAttribute("aria-label",spoken.join(". "));
 html("readouts",read.join(""));
 $("thrusts").querySelectorAll(".thrust-line").forEach((row,k)=>{
  const pos=Math.min(t,flights[k].actions.length);
  row.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.jump)===pos)));
 });
 $("tick").setAttribute("aria-valuetext",t+" / "+maximum);
 if(!ui.playing||t===maximum)show("announcement",spoken.join(". "));
}
function playButton(){
 $("playIcon").setAttribute("href",ui.playing?"#i-pause":"#i-play");
 show("playLabel",ui.playing?L("暂停","Pause"):ui.tick===maximum?L("重播","Replay"):L("播放","Play"));
}
function stop(){
 clearInterval(playback);playback=null;ui.playing=false;playButton();
}
function jump(t){
 stop();ui.tick=clamp(t,0,maximum);
 drawFlight();playButton();
}
function play(restart=false){
 if(ui.playing&&!restart){stop();return;}
 stop();
 if(restart||ui.tick===maximum)ui.tick=0;
 ui.playing=true;drawFlight();playButton();
 playback=setInterval(()=>{
  ui.tick++;drawFlight();
  if(ui.tick>=maximum)stop();
 },780);
}
function present(tokens, focus){
 const origin=launch[ui.split].tasks[ui.task];
 if(ui.sync)ui.right=ui.frame;
 flights=[pathOf(tokens[order.indexOf(ui.a)][ui.frame],origin,ui.a,ui.frame),
          pathOf(tokens[order.indexOf(ui.b)][ui.right],origin,ui.b,ui.right)];
 different=whereDiff(...flights.map(f=>f.actions));maximum=Math.max(...flights.map(f=>f.actions.length));
 if(focus)ui.tick=different<0?0:different+1;
 selectionInfo();timeline();drawFlight();playButton();
 $("flight").setAttribute("aria-busy","false");
 for(const id of ["exportFlight","copyCase"])$(id).disabled=false;
}
async function refresh(focus=true){
 const seq=++loading;
 stop();chooser();
 $("flight").setAttribute("aria-busy","true");
 for(const id of ["exportFlight","copyCase"])$(id).disabled=true;
 try {
  const given=cases[ui.example];
  if(given&&given.split===ui.split&&given.slot===ui.slot&&given.task===ui.task){
   present(samples[ui.example],focus);return;
  }
  const raw=await decodeSplit(ui.split);
  if(seq!==loading)return;
  present(raw[ui.slot].map(list=>list.map(line=>line.split(" ")[ui.task])),focus);
 }catch(e){if(seq===loading)fatal(e);}
}
function chooseCase(name){
 if(!cases[name])return;
 Object.assign(ui,cases[name],{example:name,sync:true,right:cases[name].frame});
 refresh();
}
function specificCase(){
 ui.example="custom";
 refresh();
}
function stepControl(value){
 ui.frame=Number(value);refresh(false);
}
function bindFlight(){
 bind("example","change",e=>chooseCase(e.target.value));
 bind("pair","change",e=>{[ui.a,ui.b]=e.target.value.split("-");refresh();});
 bind("more","click",()=>{
  $("pick").hidden=!$("pick").hidden;$("more").setAttribute("aria-expanded",String(!$("pick").hidden));
 });
 bind("split","change",e=>{ui.split=e.target.value;ui.slot=0;ui.task=0;specificCase();});
 bind("seed","change",e=>{ui.slot=Number(e.target.value);specificCase();});
 bind("task","change",e=>{ui.task=Number(e.target.value);specificCase();});
 bind("methodA","change",e=>{ui.a=e.target.value;refresh();});
 bind("methodB","change",e=>{ui.b=e.target.value;refresh();});
 bind("play","click",()=>play());
 bind("restart","click",()=>play(true));
 bind("prev","click",()=>jump(ui.tick-1));
 bind("next","click",()=>jump(ui.tick+1));
 bind("tick","input",e=>jump(Number(e.target.value)));
 bind("gotoChange","click",()=>jump(different+1));
 bind("thrusts","click",e=>{const b=e.target.closest("button");if(b)jump(Number(b.dataset.jump));});
 bind("frame","input",e=>stepControl(e.target.value));
 bind("linked","change",e=>{ui.sync=e.target.checked;refresh(false);});
 bind("rightFrame","input",e=>{ui.right=Number(e.target.value);refresh(false);});
 document.querySelectorAll("[data-set]").forEach(btn=>btn.addEventListener("click",()=>stepControl(btn.dataset.set)));
 bind("same","click",()=>{ui.b=ui.a;ui.sync=false;ui.frame=2;ui.right=20;refresh();});
 document.addEventListener("visibilitychange",()=>{if(document.hidden)stop();});
 bind("exportFlight","click",()=>{
  const entry=launch[ui.split];
  const result={run:"1042",scores:D.hashes.scores,split:ui.split,seed:entry.seeds[ui.slot],
   bucket:5,index_zero_based:ui.task,origin:entry.tasks[ui.task],flights};
  download("flight-"+ui.split+"-"+entry.seeds[ui.slot]+"-"+(ui.task+1)+".json",JSON.stringify(result,null,2));
 });
 bind("copyCase","click",async()=>{
  const entry=launch[ui.split];
  const params=new URLSearchParams({split:ui.split,seed:entry.seeds[ui.slot],task:ui.task+1,
    a:ui.a,b:ui.b,step:flights[0].step,tick:ui.tick});
  if(ui.fallback){for(const key of ["split","seed","task"])params.delete(key);params.set("case",ui.example);}
  if(!ui.sync)params.set("right",flights[1].step);
  if(ui.en)params.set("lang","en");
  const text="report/adapt.html?"+params.toString();
  try{
   await navigator.clipboard.writeText(text);
   const button=$("copyCase");
   show("copyCase",L("已复制","Copied"));
   setTimeout(()=>{button.textContent=L(button.dataset.zh,button.dataset.en);},1800);
  }catch(_){tip(text);}
 });
}

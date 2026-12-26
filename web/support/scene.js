// Two original vector landers. Altitude interpolation never changes a discrete step.
let flights=[], places=null, running=false, task=0, began=0, baseTick=0, painted=-1;
const msStep=750;
const motion=window.matchMedia("(prefers-reduced-motion: reduce)");
const svgText=(x,y,text,attr="")=>`<text x="${x}" y="${y}" text-anchor="middle" fill="#9bb9cd" font-family="Consolas,monospace" font-size="11" ${attr}>${text}</text>`;
const jetColor = i => i===0?"#51e4ca":"#ffb369";
function craft(i,x,y,k) {
  const color=jetColor(i);
  return `<g id="ship${i}" transform="translate(${x} ${y}) scale(${k})">
    <g id="jet${i}" opacity="0" transform="translate(0 -4)">
      <path d="M-8 0 Q-7 12 0 26 Q7 12 8 0Z" fill="url(#plume)"/>
      <path d="M-4 0 Q-3 10 0 15 Q3 10 4 0Z" fill="#fff4cb"/>
    </g>
    <path d="M-9-17L-19-2H-24M9-17L19-2H24M-13-16L-22-9M13-16L22-9" stroke="#9fb7c7" stroke-width="2.3" stroke-linecap="round" fill="none"/>
    <path d="M-23-1h8m30 0h8" stroke="${color}" stroke-width="2.8" stroke-linecap="round"/>
    <path d="M-5-13L-8-5H8L5-13Z" fill="#7b96a8" stroke="#d5e7ef" stroke-width="1.2"/>
    <path d="M-15-19l5-16 7-4H6l6 6 3 14-4 8h-22Z" stroke="#deebf1" stroke-width="1.1" fill="url(#metal)" stroke-linejoin="round"/>
    <path d="M-13-23l4-11h15l4 11Z" fill="#0b2639" stroke="#244155" stroke-width="1.2"/>
    <path d="M-8-32h8l-4 7h-6Z" fill="#568a9c"/>
    <path d="M-14-19H14L11-13H-11Z" fill="${color}"/>
    <path d="M3-39v-6l5-3" fill="none" stroke="#d5e7ef" stroke-width="1.5"/>
    <circle cx="8" cy="-48" r="2.35" fill="${color}"/><circle cx="0" cy="-16" r="1.7" fill="#0d2638"/>
    <path d="M-15-26h-4v13h5M15-26h4v13h-5" stroke="#bbcfdb" fill="#4d677b" stroke-linejoin="round" stroke-width="1.5"/>
  </g>`;
}
function stage() {
  if(!flights.length) return;
  const svg=$("scene"), width=Math.max(260,Math.round(svg.clientWidth)), height=Math.max(285,Math.round(svg.clientHeight));
  const narrow=width<480, bottom=height-76, top=narrow?126:116;
  const maximum=Math.max(4,...flights.flatMap(f=>f.states.map(p=>p[0])));
  const step=[1,2,3,4,5,10,12].find(n=>maximum/n<=5)||12;
  const ceiling=Math.ceil(maximum/step)*step, unit=(bottom-top)/ceiling, mid=width/2;
  const x=[width*.237,width*.763], scale=clamp(width/660,.71,1.06);
  svg.setAttribute("viewBox",`0 0 ${width} ${height}`);
  const stars=range(Math.floor(width/7)).map(j=>{
    const a=(j*937+83)%width, b=(j*j*7+173*j+31)%(bottom-6);
    const size=[.7,.6,.7,1.1][j%4];
    return `<circle cx="${a}" cy="${b}" r="${size}" fill="#dbeefa" opacity="${.18+(j%6)*.069}"/>`;
  }).join("");
  const haze=range(3).map(j=>{
    let s=`M0 ${bottom+2}`;
    for(let a=0;a<=width+12;a+=9){
      const b=bottom-7-j*3-(13-j*3)*Math.abs(Math.sin(a*.026+j*9)+.5*Math.sin(a*.051+j*.3)+.28*Math.cos(a*.14));
      s+=`L${a} ${b.toFixed(1)}`;
    }
    return `<path d="${s}V${bottom+3}H0Z" fill="${["#244456","#2b4b60","#1b354b"][j]}" opacity=".72"/>`;
  }).join("");
  const ticks=range(1+ceiling/step).map(j=>{
    const y=bottom-j*step*unit;
    return `<path d="M0 ${y}H${mid-18} M${mid+18} ${y}H${width}" stroke="#82a6bc" stroke-dasharray="3 6" opacity=".26"/>
    ${svgText(mid,y+4,j*step)}`;
  }).join("");
  const pads=x.map((cx,i)=>{
    const w=Math.min(85,width*.163),color=jetColor(i);
    return `<g transform="translate(${cx} ${bottom})">
      <rect x="${-w}" y="1" width="${2*w}" height="7" rx="2" fill="#557185"/>
      <path d="M${-w+6} 6l6 5h${2*w-24}l6-5" stroke="#364f66" stroke-width="2" fill="#162c41"/>
      <path d="M${-w} 0h${2*w}" stroke="${color}" stroke-width="2.5"/>
      <path d="M${-w} -3v-7m${2*w} 0v7" stroke="#a7c1ce" stroke-width="2"/>
      <circle r="2.6" cx="${-w}" cy="-11" fill="${color}"/><circle r="2.6" cx="${w}" cy="-11" fill="${color}"/>
      <ellipse id="dust${i}" cy="-1" rx="24" ry="4" fill="${color}" opacity="0"/>
    </g>`;
  }).join("");
  const tracks=x.map((cx,i)=>{
    const marks=flights[i].states.map(([h],j)=>`<circle cx="${cx}" cy="${bottom-Math.max(h,0)*unit}" r="2.3" fill="${jetColor(i)}" data-i="${j}" />`).join("");
    return `<path id="trace${i}" fill="none" stroke="${jetColor(i)}" stroke-width="1.5" stroke-dasharray="${i?"6 4":"1 3"}" opacity=".9"/>
      <g id="marks${i}">${marks}</g>
      <g id="speed${i}" stroke="#bed1db" fill="none" opacity=".8"><path d="M0 0V20M-4 16l4 5 4-5" stroke-linejoin="round" stroke-width="1.5"/></g>
      ${craft(i,cx,top,scale)}`;
  }).join("");
  svg.innerHTML=`<defs>
    <linearGradient id="atmos" x2="0" y2="1"><stop stop-color="#0c2237"/><stop offset=".65" stop-color="#163950"/><stop offset="1" stop-color="#25526b"/></linearGradient>
    <linearGradient id="metal" x2="1" y2=".12"><stop stop-color="#9eb2c2"/><stop offset=".3" stop-color="#fafdfc"/><stop offset=".62" stop-color="#e7f0f6"/><stop offset="1" stop-color="#849ead"/></linearGradient>
    <linearGradient id="plume" x2="0" y2="1"><stop stop-color="#ffe4a0"/><stop offset=".44" stop-color="#ffae48"/><stop offset="1" stop-color="#ea6e2b" stop-opacity=".2"/></linearGradient>
  </defs>
  <rect width="${width}" height="${bottom}" fill="url(#atmos)"/>
  ${stars}${haze}
  <path d="M${mid} 0V${bottom-4}" stroke="#7794a8" opacity=".42"/>
  <rect x="${mid-16}" y="${top-26}" rx="8" width="32" height="${bottom-top+38}" fill="#0e283d"/>
  ${svgText(mid,top-10,txt("高","H"))}${ticks}${pads}${tracks}`;
  places={x,bottom,unit,scale};
  painted=-1;
  paint(S.tick);
}
function updateHUD(t) {
  const maxTick=Math.max(...flights.map(f=>f.moves.length));
  set("reading",txt("飞行步 ","Step ")+t+" / "+maxTick);
  $("back").disabled=t<=0;
  $("next").disabled=t>=maxTick;
  $("moment").value=t;
  const narration=[];
  flights.forEach((rec,i)=>{
    const j=Math.min(t,rec.moves.length), done=t>=rec.moves.length;
    const [h,v,f]=rec.states[j];
    const side=i?"B":"A", m=i?S.right:S.left;
    const status=done?(rec.hit?txt("软着陆","Soft landing"):h<=0?txt("坠毁","Crash"):h>40?txt("越界","Out of bounds"):txt("超时","Timeout")):
      txt("下一步 · ","Next · ")+actionName(rec.moves[j]);
    html("lane"+side,`<i>${side}</i><div><b>${method(m)}</b><small>${status}</small></div>`);
    html("meter"+side,[txt("高度","Height"),txt("速度","Speed"),txt("燃料","Fuel")].map((label,k)=>
      `<span>${label}<b>${fmt([h,v,f][k],0)}</b></span>`).join(""));
    const moves=$("path"+side).querySelectorAll("button");
    moves.forEach((node,k)=>{
      node.classList.toggle("past",k<j);
      node.classList.toggle("selected",k===j-1);
      node.setAttribute("aria-pressed",String(k===j-1));
    });
    set("status"+side,done?status:(j?certainty(rec.masks[j-1]):txt("起点","Launch")));
    narration.push(side+" "+method(m)+" "+point([h,v,f])+" "+status);
  });
  $("scene").setAttribute("aria-label",txt("高度、速度、燃料。","Height, speed, fuel. ")+narration.join(". "));
}
function paint(time) {
  if(!places) return;
  const {x,bottom,unit,scale}=places;
  const whole=Math.floor(time+1e-9);
  if(whole!==painted) {
    painted=whole;
    S.tick=whole;
    updateHUD(whole);
  }
  flights.forEach((rec,i)=>{
    const j=Math.min(whole,rec.moves.length), current=rec.states[j], next=rec.states[j+1]||current;
    const r=Math.min(1,Math.max(0,time-whole));
    const h=current[0]+r*(next[0]-current[0]), y=bottom-Math.max(0,h)*unit;
    const moving=running && j<rec.moves.length, thrust=moving?rec.moves[j]:j?rec.moves[j-1]:0;
    const end=j===rec.moves.length;
    const spin=end&&!rec.hit&&h<=0?(i?-14:14):0;
    const velocity=moving?next[1]:current[1];
    $("ship"+i).setAttribute("transform",`translate(${x[i]} ${y}) scale(${scale}) rotate(${spin})`);
    $("trace"+i).setAttribute("d",`M${x[i]} ${bottom-rec.states[0][0]*unit}V${y}`);
    const alpha=!end&&thrust&&h>0?.96:0;
    $("jet"+i).setAttribute("opacity",alpha);
    const flame=Math.max(0,Math.min(.39*thrust*(1+.055*Math.cos(29*r)), h*unit/26));
    $("jet"+i).setAttribute("transform",`translate(0 -4) scale(${thrust>1?1:.7} ${flame})`);
    $("speed"+i).setAttribute("opacity",!end&&velocity?.78:0);
    $("speed"+i).setAttribute("transform",`translate(${x[i]+32*scale} ${y-20*scale}) scale(1 ${clamp(-velocity*.26,-1.35,1.35)})`);
    $("dust"+i).setAttribute("opacity",h<1.2&&h>=0?(end?.5:.3):0);
    if(end) $("dust"+i).setAttribute("fill",rec.hit?jetColor(i):"#ff7962");
    else $("dust"+i).setAttribute("fill",jetColor(i));
    [...$("marks"+i).children].forEach((node,k)=>node.setAttribute("opacity",k<=j?.58:0));
  });
}
function labelPlayback(){
  set("play",running?txt("暂停","Pause"):S.tick===+$("moment").max?txt("重播","Replay"):txt("播放","Play"));
  $("play").setAttribute("aria-pressed", String(running));
}
function pause(){
  cancelAnimationFrame(task);
  running=false;
  labelPlayback();
}
function jump(t) {
  pause();
  S.tick=clamp(Math.floor(t),0,+$("moment").max);
  paint(S.tick);
  labelPlayback();
}
function play(){
  if(running) return;
  const limit=+$("moment").max;
  if(S.tick>=limit) jump(0);
  running=true; labelPlayback();
  baseTick=S.tick; began=performance.now();
  function advance(now){
    if(!running) return;
    const next=Math.min(limit,baseTick+Math.max(0,now-began)/msStep);
    paint(motion.matches?Math.floor(next):next);
    if(next>=limit) {pause();return;}
    task=requestAnimationFrame(advance);
  }
  task=requestAnimationFrame(advance);
}
function sceneStart(autoplay=false) {
  pause();
  flights=[S.left,S.right].map(m=>decodeFlight(launch(),readTrace(S.panel,block(),S.member,S.origin,m,S.frame)));
  const times=flights.map(f=>f.moves.length);
  $("moment").max=Math.max(...times);
  S.tick=clamp(S.tick,0,+$("moment").max);
  html("thrusts",flights.map((r,i)=>{
    const id=i?"B":"A";
    return `<div class="ribbon"><b>${id}</b><span>${txt("推力","Thrust")}</span><div id="path${id}" class="moves">${r.moves.map((a,j)=>{
      const hint=txt("第 "+(j+1)+" 步","Step "+(j+1))+" · "+actionName(a)+" · "+certainty(r.masks[j]);
      return `<button type="button" data-step="${j+1}" title="${hint}" aria-label="${id} ${hint}">${a}</button>`;
    }).join("")}</div><em id="status${id}"></em></div>`;
  }).join(""));
  stage();
  labelPlayback();
  if(autoplay&&!motion.matches) play();
}

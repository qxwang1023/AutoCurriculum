/* Two spacecraft, one ruler and one clock. Coordinates come from the two flights. */
"use strict";
globalThis.OrdersScene = (() => {
  const $=id=>document.getElementById(id);
  const art=`<defs>
    <linearGradient id="space" x2=".12" y2="1">
      <stop stop-color="#0a1b42"/><stop offset=".59" stop-color="#163b71"/><stop offset=".84" stop-color="#2d6992"/><stop offset="1" stop-color="#6db3c2"/>
    </linearGradient>
    <linearGradient id="sea" x1="0" y1="0" x2=".6" y2="1">
      <stop stop-color="#c9f6fe"/><stop offset=".18" stop-color="#69ccde"/><stop offset=".6" stop-color="#3679b9"/><stop offset="1" stop-color="#0d2d60"/>
    </linearGradient>
    <radialGradient id="halo"><stop stop-color="#5ddde9" stop-opacity=".45"/><stop offset="1" stop-color="#73c7fa" stop-opacity="0"/></radialGradient>
    <linearGradient id="ice" x2="0" y2="1"><stop stop-color="#b7e0eb"/><stop offset=".5" stop-color="#728eb7"/><stop offset="1" stop-color="#334b7d"/></linearGradient>
    <linearGradient id="haze" x1=".26" y1="0" x2=".76" y2="1"><stop stop-color="#6f9ec2"/><stop offset="1" stop-color="#4b6e9f"/></linearGradient>
    <linearGradient id="body" x1="0" y1=".25" x2="1" y2=".4">
      <stop stop-color="#d1e5ef"/><stop offset=".35" stop-color="#fff"/><stop offset="1" stop-color="#a4b6cb"/>
    </linearGradient>
    <radialGradient id="port" cx=".3" cy=".2" r=".8">
      <stop stop-color="#5bbed3"/><stop offset=".6" stop-color="#153858"/><stop offset="1" stop-color="#081833"/>
    </radialGradient>
    <linearGradient id="jet" x2="0" y2="1">
      <stop stop-color="#fffad8"/><stop offset=".4" stop-color="#ffbf6c"/><stop offset="1" stop-color="#ff834b" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="world"><circle r="28"/></clipPath>
    <g id="lander">
      <g fill="none" stroke="#1c304d" stroke-linejoin="round" stroke-linecap="round">
        <path d="M10-22 20-16 24-2H30M-10-22-20-16-24-2H-30" stroke-width="4"/>
        <path d="M10-21 19-16 23-3M-10-21-19-16-23-3" stroke="#b6d0e6" stroke-width="2.2"/>
        <path d="M7-18 23-6M-7-18-23-6" stroke="#b0d7eb" stroke-width="1.7"/>
        <path d="M19-2H30M-19-2H-30" stroke="#e7edf6" stroke-width="2.2"/>
        <path d="M-9-32V-49M-13-45H-5" stroke="#d1dee7" stroke-width="1.3"/>
      </g>
      <path d="M-7-18-10-9H10L7-18Z" fill="#233858" stroke="#a5b5cb" stroke-width="1.2"/>
      <path d="M-13-34-10-40H10L14-34 19-17H-19Z" fill="url(#body)" stroke="#172b47" stroke-width="1.6"/>
      <path d="M-10-40 0-42 10-40 12-36H-12Z" fill="currentColor"/>
      <path d="M-14-34-20-30-20-19H-14M14-34 20-30 20-19H14Z" fill="#edb14c" stroke="#142d45" stroke-width="1.8"/>
      <rect x="-19" y="-21" width="38" height="6" rx="2" fill="currentColor" stroke="#1d3857" stroke-width="1.6"/>
      <circle cy="-30" r="7.1" fill="#7996ae"/><circle cy="-30" r="5.4" fill="url(#port)"/>
      <path d="m-3-30q0-3 3-3" stroke="#d5ffff" stroke-width="1.5" fill="none"/>
      <circle cx="-9" cy="-49" r="2.1" fill="#ffe69c"/><path d="M12-27h3m-3 2h3M-13-25h-3" stroke="#718ba2"/>
    </g>
    <g id="planet">
      <circle r="53" fill="url(#halo)"/><circle r="28" fill="url(#sea)"/>
      <g clip-path="url(#world)">
        <path d="M-23-18-11-19-2-25 12-21 4-18 7-12 0-9-9-8-8-3-14 0-19-8-30-4ZM4-3 18-8 23-4 17 3 12 10 4 9 0 5Z" fill="#50b5b2"/>
        <path d="M-30-8Q-20-15-8-13T25-22M-26 8Q-20 2-6 3T28-8M-18 16Q-8 12-1 12" stroke="#dff6ff" stroke-width="2.5" fill="none" opacity=".7"/>
        <path d="M-19 21Q12 19 23-20L34 25-14 32Z" fill="#133868" opacity=".64"/>
      </g>
      <path d="M-27 6A28 28 0 0 1 19-20" fill="none" stroke="#d8fffe" stroke-width="1.5"/>
    </g>
  </defs>`;

  function landscape(W) {
    let seed=1148;
    function sample(){seed=seed*16807%2147483647; return seed/2147483647;}
    let stars="";
    for(let i=0;i<W/4;i++){
      const x=(sample()*W).toFixed(1), y=(sample()*200).toFixed(1), s=(sample()*.94+.17).toFixed(1);
      stars+=i%20===7 ? `<path d="M-2.8 0H2.8M0-2.8V2.8" transform="translate(${x} ${y})" stroke="#afd4ed" opacity=".8"/>`:
            `<circle cx="${x}" cy="${y}" r="${s}" fill="#dbf6ff" opacity="${(.25+.72*sample()).toFixed(2)}"/>`;
    }
    return art+`<rect width="100%" height="270" fill="url(#space)"/>${stars}
      <use href="#planet" transform="translate(${W*.102} 100) scale(${Math.min(.86,W/860)})"/>
      <g transform="scale(${W/720} 1)">
        <path d="M0 174 32 180 52 190 80 185 93 192 140 198 202 185 252 188 312 167 332 164 400 183 458 189 490 180 554 197 622 195 662 177 696 159 720 165V270H0Z" fill="#3c6b99"/>
        <path d="M270 196 332 164 317 178 348 187 360 178 414 195M636 197 696 159 692 175 711 187 720 170V210H651" fill="#6794b6"/>
        <path d="M0 189 52 205 119 202 135 195 164 206 223 203 258 191 289 189 340 205 388 201 418 210 467 190 517 199 552 208 593 205 653 192 705 185 720 180V260H0Z" fill="url(#haze)"/>
        <path d="M0 202Q67 219 154 212T305 212Q362 224 428 213T591 211L720 195V270H0Z" fill="url(#ice)"/>
        <path d="M0 230Q70 222 116 236T320 236Q414 230 495 236T720 228V270H0Z" fill="#4a669b"/>
        <path d="M0 212 30 206 52 208 71 218 84 222 41 217Z M712 187 689 207 719 211Z" fill="#759cbd"/>
        <g fill="#5678a0"><ellipse cx="65" cy="222" rx="22" ry="3"/><ellipse cx="271" cy="217" rx="12" ry="2"/><ellipse cx="445" cy="220" rx="19" ry="3"/><ellipse cx="643" cy="213" rx="11" ry="1.8"/></g>
        <path d="M44 222q13 7 43 0m340-2q19 8 37 0" fill="none" stroke="#deedfb" stroke-width="1.6"/>
      </g>
      <rect x="${W/2-14}" y="43" width="28" height="190" rx="12" fill="#0d2348" opacity=".64"/>
      <g id="ruler"></g><g id="positions"></g>`;
  }
  let W=0, previous=null;
  function refresh() {
    if (!previous) return;
    draw(...previous);
  }
  function draw(paths,t,first,T,animate=false) {
    previous=[paths,t,first,T];
    const svg=$("flight");
    const width=Math.max(308,Math.round(svg.clientWidth*270/Math.max(1,svg.clientHeight)));
    if(width!==W) {
      W=width; svg.setAttribute("viewBox",`0 0 ${W} 270`);
      svg.innerHTML=landscape(W);
    }
    const highest=Math.max(...paths.flatMap(p=>p.moves.map(m=>Math.max(m.state[0],m.after[0]))));
    const top=Math.max(4,Math.ceil(highest/4)*4);
    const Y=h=>224-148*h/top;
    let labels="",guides="";
    for(let i=0;i<5;i++){
      const h=i*top/4, y=Y(h);
      guides+=`<path d="M${W*.055} ${y}H${W/2-15}M${W/2+15} ${y}H${W*.945}" stroke="#c6e2f9" opacity=".34" stroke-dasharray="3 5"/>`;
      labels+=`<span style="top:${y/2.7}%">${h}</span>`;
    }
    $("scale").innerHTML=labels;
    $("ruler").innerHTML=guides;
    let values="", image="";
    for (const [j,path] of paths.entries()) {
      const k=Math.min(t,path.moves.length);
      const row=k ? path.moves[k-1] : null, [h,v,f]=row ? row.after : path.moves[0].state;
      const color=j?"#96ffe3":"#ffde92";
      const x=W*(j ? .747 : .253), y=Y(h);
      const foot=Math.min(1,W/500);
      const sign=j?-1:1, bar=x+sign*43*foot;
      const thr=row?.action||0;
      const stopped=k===path.moves.length;
      const spark=thr===2 ? 37 : 20;
      image+=`<ellipse cx="${x}" cy="224" rx="${36*foot}" ry="4" fill="#254272" opacity=".58"/>
        <path d="M${x-33*foot} 224h${66*foot}" stroke="#e9f8ff" stroke-width="2.5" stroke-dasharray="5 2"/>`;
      for(const move of path.moves) {
        const py=Y(move.after[0]);
        if(move.tick===path.lost) {
          image+=`<path d="M-4-4 4 4M-4 4 4-4" transform="translate(${bar} ${py})" stroke="#ffc6a7" stroke-width="2.6"/>`;
        } else {
          image+=`<circle cx="${bar}" cy="${py}" r="${first===move.tick?4:2.2}" fill="${color}" opacity="${move.tick<=k?1:.45}"/>`;
        }
      }
      const advancing=animate && k && t<=path.moves.length;
      image+=`<g data-vehicle="${j}"><path d="M${x} ${y}H${bar+sign*6}" stroke="${color}" stroke-width="1.5" stroke-dasharray="3 2"/>`;
      if (h===0 && path.terminal==="crash"){
        image+=`<path class="impact" d="M${x-36} 222l-6-8m14 2-10-16m69 19 7-14m-1 13 9-5" stroke="#ffdcad" stroke-width="3" stroke-linecap="round"/>`;
      }
      image+=`<g transform="translate(${x} ${y}) scale(${foot})">
        ${thr && (!stopped || advancing) ? `<path class="burn" d="M-7-9Q-9 4 0 ${spark}Q9 4 7-9Z" fill="url(#jet)" opacity="${stopped?0:1}"/>`:""}
        <g class="attitude"><use href="#lander" color="${color}" transform="rotate(${stopped && path.terminal==="crash" ? -17 : 0})"/></g>
      </g></g>`;
      const reading=[[T("高","H"),h],[T("速","V"),v],[T("燃","F"),f],[T("推","A"),row?row.action:"–"]];
      values+=`<div>${reading.map(([s,n])=>`<span>${s} <b>${n}</b></span>`).join("")}</div>`;
    }
    $("positions").innerHTML=image;
    $("gauges").innerHTML=values;
    if(animate && !matchMedia("(prefers-reduced-motion: reduce)").matches){
      paths.forEach((path,j)=>{
        const move=path.moves[t-1], ship=$("positions").querySelector(`[data-vehicle="${j}"]`);
        if(!move || !ship?.animate)return;
        // The integer law updates velocity first. Move at that velocity for one step,
        // shortening the travel time on an impact that would cross the surface.
        const [h,v]=move.after, dy=Y(move.state[0])-Y(h);
        const duration=590*(h===0?Math.min(1,move.state[0]/Math.max(1,-v)):1);
        ship.animate([{transform:`translateY(${dy}px)`},{transform:"translateY(0)"}],{duration,easing:"linear"});
        if(move.end)ship.querySelector(".burn")?.animate([{opacity:1},{opacity:.9},{opacity:0}],{duration});
        if(move.end==="crash"){
          ship.querySelector(".impact").animate([{opacity:0},{opacity:1}],{duration:85,delay:duration,fill:"backwards"});
          ship.querySelector(".attitude").animate([{transform:"rotate(17deg)"},{transform:"rotate(0)"}],
            {duration:130,delay:duration,fill:"backwards"});
        }
      });
    }
  }
  function settle(){
    for(const anim of $("positions")?.getAnimations?.({subtree:true})||[])anim.finish();
  }
  return {draw, refresh,settle,clear(){previous=null; W=0; $("flight").replaceChildren(); $("gauges").replaceChildren(); $("scale").replaceChildren();}};
})();

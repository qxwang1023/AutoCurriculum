function stressCheck(worst) {
  const evidence=data.diagnostics.stress;
  if (!evidence) return;
  const {rows,summary,paired}=evidence;
  $("stress").hidden=false;
  active($("stressAll"),!worst);
  active($("stressWorst"),worst);
  const example=rows["012"].reduce((a,r)=>r.drop>a.drop?r:a);
  const relevant=r=>!worst||(r.seed===example.seed && r.method===example.method);
  const mean=xs=>xs.reduce((a,b)=>a+b,0)/xs.length;
  const points=["011","012"].map(id=>{
    const sample=rows[id].filter(relevant);
    return [mean(sample.map(r=>r.pre)),...sample[0].recovery_steps.map((_,i)=>mean(sample.map(r=>r.recovery_rates[i])))];
  });
  const s=summary["012"];
  const decline=worst?example.drop:s.mean_drop;
  $("stressNumber").textContent=tr(`下降 ${(100*decline).toFixed(2)} 个百分点`, `Down ${(100*decline).toFixed(2)} pp`);
  $("stressText").textContent=worst?
    tr(`固定课程、种子 ${example.seed}。原本 107 题全对，集中练习后只成功 70 题。第 3,500 步一度恢复满分，下一次又降至 89 题。`,
       `Fixed, seed ${example.seed}. Success dropped from 107 of 107 to 70. It returned to 107 at step 3,500, then fell to 89 at the very next check.`):
    tr(`把可用推力相同的状态合并后，${s.declines}/${s.students} 名学生出现即时回落。再训练 6,000 步，仍有 ${s.students-s.confirmed} 名未连续两次恢复。`,
       `After pooling states with the same legal actions, ${s.declines} of ${s.students} students declined immediately. ${s.students-s.confirmed} did not confirm recovery twice within 6,000 steps.`);
  $("stressExtra").textContent=worst?
    tr("仅一次满分不能确认恢复。这名学生在观察窗结束时仍未达标。",
       "A single perfect score does not confirm recovery. This student remained unconfirmed at the end of the window."):
    tr(`额外降幅的配对 95% 区间为 ${(100*paired.drop.low).toFixed(2)} 至 ${(100*paired.drop.high).toFixed(2)} 个百分点。下方部分共享实验使用另一套分箱。`,
       `The paired 95% interval for the additional drop spans ${(100*paired.drop.low).toFixed(2)} to ${(100*paired.drop.high).toFixed(2)} points. Partial sharing below uses different bins.`);
  const graph=$("stressGraph"), w=Math.max(240,graph.clientWidth), h=196;
  const l=40, r=w-11, t=14, b=h-31;
  const x=i=>l+(r-l)*i/13, y=n=>b-(b-t)*(n-.6)/.4;
  let html=`<rect x="${l}" width="${x(1)-l}" y="${t}" height="${b-t}" fill="#fff0da"/>`;
  for (let i=6;i<=10;i++){
    html+=`<path d="M${l} ${y(i/10)}H${r}" stroke="#dce5ed" stroke-dasharray="3 4"/>
      <text text-anchor="end" x="${l-7}" y="${y(i/10)+4}">${10*i}%</text>`;
  }
  const ticks=w<450?[0,1,5,9,13]:[0,1,3,5,7,9,11,13];
  for(const i of ticks) {
    const text=i===0?tr("前","Pre"):fmt((i-1)*500);
    html+=`<text x="${x(i)}" y="${h-9}" text-anchor="${i===13?"end":i===0?"end":"middle"}">${text}</text>`;
  }
  points.forEach((values,j)=>{
    const color=j?"#ac4c33":"#087e81";
    const line=values.map((v,i)=>(i?"L":"M")+x(i)+" "+y(v)).join(" ");
    html+=`<path d="${line}" stroke="${color}" fill="none" stroke-width="2.6" stroke-linejoin="round" stroke-dasharray="${j?"none":"7 4"}"/>`;
    html+=values.map((v,i)=>`<circle cx="${x(i)}" cy="${y(v)}" r="3.3" fill="white" stroke="${color}" stroke-width="2"><title>${i?fmt((i-1)*500):tr("干预前","Pre")} · ${pct(v,2)}</title></circle>`).join("");
  });
  graph.setAttribute("viewBox",`0 0 ${w} ${h}`);
  graph.setAttribute("aria-label",$("stressText").textContent);
  graph.innerHTML=html;
}
function bindStress(){
  if(!data.diagnostics.stress) return;
  stressCheck(false);
  $("stressAll").onclick=()=>stressCheck(false);
  $("stressWorst").onclick=()=>stressCheck(true);
  new ResizeObserver(()=>stressCheck($("stressWorst").getAttribute("aria-pressed")==="true")).observe($("stressGraph"));
}

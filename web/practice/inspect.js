const compared=["live","yoked","clock"];
function rangeText(i){return number(i*cfg.stride)+"–"+number((i+1)*cfg.stride);}
function showWindow(i){
  S.window=i;
  all("#heat button").forEach(el=>el.setAttribute("aria-pressed",String(+el.dataset.window===i)));
  const rows=compared.map(m=>{
    const w=D.table[armName(m)][S.units+"_windows"][i];
    return [dot(m),...w.map(x=>pct(x)),m==="live"?"—":pct(D.match[m][S.units].windows[i],3)];
  });
  setHTML("heatReadout",`<strong>${rangeText(i)} ${tr("步","steps")}</strong><div class="scroller">${table([tr("方法","Method"),"B1","B2","B3","B4","B5",tr("与实时组的总变差","TV from live")],rows)}</div>`);
}
function heat(){
  const keys=["step","draw"];
  const unit=k=>k==="step"?tr("实际步数","Steps"):tr("选题次数","Draws");
  rail("units",keys,S.units,unit,k=>{
    S.units=k;heat();byId("units").querySelector('[data-key="'+k+'"]').focus({preventScroll:true});
  });
  setText("matchNote",tr(
    "每列是 2,000 步。颜色越深，分给该桶的份额越高。选题按出发时刻归属，实际步数按时段边界拆开计算。点任意一列查看数值。",
    "Each column covers 2,000 steps. Darker cells mean more practice. Draws count at launch and steps split at window boundaries. Select a column for the exact shares."));
  const side=`<div class="levels">${[1,2,3,4,5].map(i=>"<span>B"+i+"</span>").join("")}</div>`;
  const scale=`<div class="heat-axis"><span>0</span><span>10k</span><span>20k</span><span>30k</span><span>40k</span></div>`;
  setHTML("heat",compared.map(m=>{
    const cells=D.table[armName(m)][S.units+"_windows"].map((row,i)=>{
      const name=title(m)+" · "+rangeText(i)+" · "+row.map((v,b)=>"B"+(b+1)+" "+pct(v,1)).join("  ");
      const items=row.map(v=>`<i style="--strength:${Math.min(1,.03+1.92*v).toFixed(3)}"></i>`).join("");
      return `<button data-window="${i}" aria-label="${name}" title="${name}">${items}</button>`;
    });
    return `<div class="map"><div class="map-name">${dot(m)}</div>${side}<div class="heat-bars">${cells.join("")}</div>${scale}</div>`;
  }).join("")+`<div class="key">0% <i></i> ≥50%</div>`);
  all("#heat button").forEach(el=>{
    const move=()=>showWindow(+el.dataset.window);
    el.addEventListener("click",move);el.addEventListener("focus",move);
    el.addEventListener("keydown",e=>{
      const key=e.key, near=key==="ArrowLeft"?el.previousElementSibling:key==="ArrowRight"?el.nextElementSibling:null;
      if(near){e.preventDefault();near.focus();}
    });
  });
  showWindow(S.window);
  const checked=(a,b)=>`<strong class="${a<=b?"up":"down"}">${pct(a,3)} ${a<=b?"✓":"✗"}</strong>`;
  const gate=D.plan.match;
  const head=tr(["对照组","单位","平均总变差","整段最大桶差"],["Control","Unit","Mean TV","Largest full-run bucket gap"]);
  const rows=compared.slice(1).flatMap(m=>keys.map(k=>{
    const x=D.match[m][k];
    return [dot(m),unit(k),checked(x.mean_tv,gate.max_mean_tv),checked(x.max_gap,gate.max_gap)];
  }));
  rows.push([tr("上限","Limits"),"—",pct(gate.max_mean_tv),pct(gate.max_gap)]);
  setHTML("gates",table(head,rows)+`<p class="hint">${tr(
    "总变差是五桶份额差绝对值之和的一半。先按学生平均，再计算每个时段的总变差，最后平均 20 个时段。整段桶差采用全程份额。",
    "TV is half the sum of absolute bucket differences. Average shares across students first, then calculate TV for each window and average over 20 windows. The last column uses whole-run shares.")}</p>`);
}
function tapeBar(label,draws,cap,common,added){
  const left=100*common/cap;
  return `<div class="tape-row"><span>${label}</span><span class="tape-track"><i style="width:${left}%"></i><b class="${added?"padded":"omitted"}" style="width:${100*(draws-common)/cap}%"></b></span><strong>${number(draws)}</strong></div>`;
}
function showPair(){
  const p=A.peers.find(x=>x.seed===Number(byId("recipient").value)),x=D.match.yoked.peer;
  const low=Math.min(p.draws,p.donor_draws),cap=Math.max(p.draws,p.donor_draws);
  const label=p.padded?tr("补排 "+p.padded+" 题","Added "+p.padded+" draws"):
    p.unused?tr("余下 "+p.unused+" 题","Left "+p.unused+" unused"):tr("恰好用完","Identical lengths");
  setHTML("donors",`<div class="pair-title"><strong>${p.split}　${p.donor} → ${p.seed}</strong><span>${tr("选题次数","Number of draws")}</span></div>
    ${tapeBar(tr("同伴排题","Donor"),p.donor_draws,cap,low,false)}
    ${tapeBar(tr("学生练习","Recipient"),p.draws,cap,low,true)}
    <div class="pair-details"><strong>${label}</strong><span>${tr("共同前缀","Common prefix")} ${pct(p.overlap,3)}</span>
    <span>${tr("起点总变差","TV by start")} ${pct(p.task_tv,3)}</span><span>${tr("补排步数","Tail steps")} ${number(p.tail_steps)}</span></div>
    <p>${tr(
      "两人各练 40,000 步，飞行长短会改变用题数。接收者从首题起逐题照用，缺题时按顺序循环最后 256 题。生成这份课表要先训练同伴，本实验复用实时组记录。",
      "Both students train for 40,000 steps. Flight lengths change how many lessons fit. The recipient follows the saved list from its first draw and repeats the last 256 draws if needed. Creating a schedule costs one donor run. This study reuses the live arm.")}</p>
    <p>${tr(
      "全部 "+A.peers.length+" 对的平均前缀占 "+pct(x.overlap,3)+"，要求至少 97%。按具体起点的平均总变差为 "+pct(x.task_tv,3)+"，上限 3%。有 "+x.padded_runs+" 人需要补题，"+x.unused_runs+" 人未用完。",
      "Across "+A.peers.length+" transfers the mean overlap is "+pct(x.overlap,3)+" with a 97% minimum for the mean. Mean TV by starting condition is "+pct(x.task_tv,3)+" with a 3% cap. "+x.padded_runs+" recipients needed more lessons and "+x.unused_runs+" had unused draws.")}</p>
    <div class="pair-links"><button id="viewRecipient">${tr("回看接收者","Replay recipient")}</button><button id="viewDonor">${tr("回看供课学生","Replay donor")}</button></div>`);
  for(const [id,seed] of [["viewRecipient",p.seed],["viewDonor",p.donor]]){
    click(id,async()=>{
      unloadExample();
      await visit({split:p.split,slot:cfg.splits[p.split].indexOf(seed),left:"live",right:"yoked",cp:20});
      S.focus=id==="viewRecipient"?1:0;press("focus",S.focus);lesson();jump("flight");
    });
  }
}
function showSensitivity(){
  const {starts,leave_out,tail}=D.sensitivity;
  const links=Object.keys(contrasts);
  const rows=links.flatMap(m=>(m.startsWith("live-")?["auc","end"]:["end"]).map(k=>{
    const s=starts.deltas[m][k],[lo,hi]=leave_out[m][k];
    return [lang(contrasts[m]),fieldName(k),effectLabel(k,s.equal_starts),effectLabel(k,s.equal_buckets),
            effectLabel(k,lo)+" … "+effectLabel(k,hi)];
  }));
  const headers=tr(["比较","指标","起点等权","先桶等权","逐组剔除范围"],["Contrast","Measure","Equal starts","Equal buckets","Omit one partition"]);
  const g=tail.groups.all;
  const strict=Object.entries(leave_out).filter(([,x])=>x.strict).map(([label,x])=>{
    const [from,to]=label.split("-");
    return title(from)+" → "+title(to)+"　"+x.strict.map(v=>effectLabel("strict",v)).join(" … ")+pp();
  });
  setHTML("sensitivity",`<p>${tr(
    "补题占接收者总步数的 "+pct(tail.share,3)+"。所有人都还未补题的最后共同检查点为 "+number(tail.checkpoint)+" 步，此时实时组与同伴组的成功率相差 "+effectLabel("end",g.delta[2])+" 个百分点。",
    "Tail lessons account for "+pct(tail.share,3)+" of recipient steps. At "+number(tail.checkpoint)+" steps, the last checkpoint before anyone ran out, the live group differed from the peer group by "+effectLabel("end",g.delta[2])+" pp.")}</p>
    <p>${tr(
      "不同拆分会重复抽到一些起点。先对同一起点的所有试飞取平均，再让 "+number(starts.observed)+" 个不同起点等权，或先在桶内取平均再让五桶等权。最后一列从原分析轮流去掉一个完整拆分。末次差用百分点，面积差不换算。仅作补充分析。",
      "Partitions can share starts. First average attempts at each of "+number(starts.observed)+" distinct starts. Then give each start equal weight, or average within each bucket before weighting buckets equally. The last column omits one partition at a time from the original analysis. Final differences use percentage points. These are descriptive checks.")}</p>
    <div class="scroller">${table(headers,rows)}</div><p>${tr("逐组剔除后，明确误选率降幅范围","Leave-one-out range for strict error reductions")}　${strict.join("　·　")}</p>`);
}
function matching(){
  heat();
  select("recipient",A.peers.map(p=>[p.seed,p.split+" · "+p.seed]),byId("recipient").value||studentSeed());
  showPair();showSensitivity();
}

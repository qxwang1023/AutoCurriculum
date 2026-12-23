let columns=0,pageStart=0;
function gridWidth(){
  const available=get("matrix").clientWidth;
  return available>=1020?36:available>=650?18:available>=465?12:6;
}
function verdict(){
  const n=D.plan.primary.filter(([a,b,m])=>D.effects[a+"-"+b][m].verdict==="gain").length;
  const passes=Object.values(D.match).filter(v=>v.adequate).length;
  const titles={
    gain:tr("四项均通过，实时反馈在 Z 稳定领先","All four gains hold in Z"),
    loss:tr("四项均显示实时反馈落后","Live trails on all four tests"),
    unmatched:tr("实际练习份额没有匹配","Practice shares differ beyond limits"),
    unresolved:tr("完整的实时反馈优势仍未确认","Full feedback advantage unresolved")
  };
  if(D.verdict["live-clock"]==="gain"&&D.match.yoked.adequate&&
     D.effects["live-yoked"].auc.verdict==="gain"&&D.effects["live-yoked"].end.verdict==="unresolved"){
    titles.unresolved=tr("两项均胜固定，较同伴学得更快","Beats fixed on both measures and learns faster than peer");
  }
  html("summary",`<strong>${titles[D.verdict.feedback]}</strong><em>${tr("稳定提升 "+n+" / 4　份额匹配 "+passes+" / 2",n+" / 4 stable gains · "+passes+" / 2 exposure checks passed")}</em>`);
}
function contrast(){
  rail("controls",others.map(k=>[k,caption(k)]),S.base,k=>{
    S.base=k;S.phase=active();panel();phase();selectedTools();compareStarts();text("copied","");
  });
  rail("measures",["auc","end"].map(m=>[m,metricName(m)]),S.metric,m=>{S.metric=m;panel();text("copied","");});
  const c=S.base==="yoked"?tr("同伴课表照用另一名学生排好的题目顺序。这一差值衡量根据本人经历选题的额外价值。",
    "The peer replays another student's ordered lessons. This comparison measures the added value of the recipient’s own feedback."):
    tr("固定课表沿用相同的选桶概率，在桶内均匀抽题。这一差值衡量实时选题的整体效果。",
    "Fixed 089 uses the same bucket probabilities and samples uniformly inside each bucket. This comparison measures the whole effect of live selection.");
  text("contrast",caption("live")+" − "+caption(S.base)+"　"+c);
  const x=current();
  const extent=1.15*Math.max(0.0000001,Math.abs(x.adjusted_low),Math.abs(x.adjusted_high));
  const pos=v=>50+50*v/extent;
  const foot=x.adjusted_low>0?tr("区间在零以上","Interval above zero"):x.adjusted_high<0?tr("区间在零以下","Interval below zero"):tr("区间含零","Interval includes zero");
  const label=D.match[S.base].adequate?tag(x.verdict):tag("unmatched");
  html("estimate",`<div><span>${metricName(S.metric)} · ${tr("平均差","Mean difference")}</span>
    <strong class="${tone(x.mean)}">${format(x.mean)}<small>${unit()}</small></strong>
    <b>${label}</b></div>
    <div><span>${tr("99.375% 校正区间","99.375% adjusted interval")}</span>
     <div class="confidence" aria-hidden="true"><i style="left:${pos(x.adjusted_low)}%;width:${pos(x.adjusted_high)-pos(x.adjusted_low)}%"></i>
       <b style="left:${pos(x.mean)}%"></b></div>
     <b>[${format(x.adjusted_low)}, ${format(x.adjusted_high)}] · ${foot}</b></div>
     <div><span>${tr("实时领先的拆分","Partitions favoring live")}</span>
      <strong>${x.positive}<small> / 36</small></strong>
      <b>${tr("门槛 "+limits()+" 组　持平 "+x.ties+" 组","Need "+limits()+" · "+x.ties+" tied")}</b></div>`);
}
function rangeName(r){
  return (r.offset+1)+"–"+(r.offset+r.size);
}
function locate(){
  const row=rowData()[S.level],v=row.splits[S.pick];
  for(const el of all("#matrix .cell")){
    const chosen=S.pick===el.dataset.split&&+el.dataset.level===S.level;
    el.setAttribute("aria-pressed",String(chosen));el.tabIndex=chosen?0:-1;
    el.classList.toggle("in-column",S.pick===el.dataset.split);
  }
  for(const el of all(".column"))el.classList.toggle("in-column",el.dataset.split===S.pick);
  html("locator",`<span><b>${S.pick}</b>　${tr("种子序号 ","Seeds ")}${rangeName(row)}　<strong class="${tone(v)}">${format(v)}${unit()}</strong>　${meaning(v)}</span>
    <button id="loadBlock">${tr("查看这组试飞","Explore these flights")} ↓</button>`);
  subsetTable();
  click("loadBlock",async()=>{
    const name=S.pick;
    await loadScene({split:name,slot:row.offset,task:S.task,cp:20});
    get("starts").scrollIntoView({block:"start"});
    get("seed").focus({preventScroll:true});
  });
}
function subsetTable(){
  const head=tr(["每组种子","每组可选组合","平均领先组数","平均持平组数","平均落后组数","至少 27 组领先的组合占比"],
    ["Seeds","Choices per partition","Mean leads","Mean ties","Mean losses","Selections with 27+ leads"]);
  const rows=D.subsets[active()][S.metric];
  const fraction=v=>v===0?"0%":v===1?"100%":v<.0001?"&lt;0.01%":v>.9999?"&gt;99.99%":pct(v,2);
  const cells=rows.map(r=>[r.size,number(r.partitions[S.pick].total),
     ...[r.positive,r.ties,r.negative].map(v=>v.toFixed(2)),fraction(r.at_least)]);
  const label=caption("live")+" − "+caption(S.base)+" · "+metricName(S.metric);
  const mark=rows.map(r=>{
    const counts=r.partitions[S.pick];
    const widths=[counts.positive,counts.ties,counts.negative].map(n=>100*n/counts.total);
    const chunks=widths.map((w,i)=>`<i class="${["win","tie","loss"][i]}" style="width:${w}%"></i>`).join("");
    const figures=[counts.positive,counts.ties,counts.negative].map(number).join(" / ");
    return `<div class="subset-rate"><b>${r.size}</b><span aria-hidden="true">${chunks}</span><small>${figures}</small></div>`;
  });
  html("subsetView",`<h4>${label}</h4><div class="scroll">${table(head,cells)}</div>
    <h4>${S.pick} · ${tr("本组领先、持平、落后的组合数","Selections with leads, ties and losses here")}</h4>
    ${mark.join("")}`);
}
function setCell(split,level,focus=false){
  S.pick=split;S.level=level;
  const index=splits.indexOf(split);
  if(index<pageStart||index>=pageStart+columns)matrix();
  else locate();
  if(focus)get("matrix").querySelector("[aria-pressed=true]").focus({preventScroll:true});
}
function matrix(){
  columns=gridWidth();
  const entries=rowData(),col0=splits.indexOf(S.pick);
  pageStart=Math.floor(col0/columns)*columns;
  const shown=splits.slice(pageStart,pageStart+columns);
  const pages=splits.filter((_,i)=>i%columns===0).map((name,j)=>[j,name.slice(1)+"–"+splits[(j+1)*columns-1].slice(1)]);
  get("windows").hidden=columns===36;
  rail("windows",pages,pageStart/columns,n=>{
    S.pick=splits[n*columns+col0%columns];matrix();
  });
  const heading=shown.map(name=>`<span class="column" data-split="${name}">${name.slice(1)}</span>`).join("");
  const rows=entries.map((r,j)=>{
    const cells=shown.map(name=>{
      const x=r.splits[name];
      const label=name+" · "+rangeName(r)+" · "+meaning(x)+" "+format(x)+unit();
      return `<button class="cell ${marker(x)}" aria-label="${label}" title="${label}" data-split="${name}" data-level="${j}">${symbol(x)}</button>`;
    }).join("");
    return `<div class="grid-row size-${r.size}"><span class="row-start"><b>${r.size}</b><span>${rangeName(r)}</span></span>
      ${cells}<span class="counts"><b>${r.positive}</b><b>${r.ties}</b><b>${r.negative}</b></span></div>`;
  });
  get("matrix").style.setProperty("--cols",String(columns));
  html("matrix",`<div class="grid-row columns"><span class="row-start">${tr("种子　次序","Size　Order")}</span>${heading}
    <span class="counts"><b>+</b><b>=</b><b>−</b></span></div>${rows.join("")}`);
  locate();
  const ties8=entries.slice(0,4).reduce((s,r)=>s+r.ties,0)/4;
  const ties16=(entries[4].ties+entries[5].ties)/2;
  const total=entries[6].ties;
  const intro=tr("同一列从上到下，先分成四组，每组 8 个种子，再合成两个半组，最后使用全部 32 个种子。","In each column, four blocks of eight seeds combine into two halves and then all 32 seeds.");
  text("tieNote",intro+tr(" 平均持平组数依次为 "+ties8+"、"+ties16+"、"+total+"。只有末行参与主判定。右侧始终统计全部 36 组。"," Mean ties across 36 partitions are "+ties8+", "+ties16+" and "+total+" respectively. Only the last row determines the decision. The totals always cover all 36 partitions."));
}
function gridEvents(){
  on("matrix","click",e=>{
    const target=e.target.closest("button.cell");
    if(target)setCell(target.dataset.split,+target.dataset.level,true);
  });
  on("matrix","keydown",e=>{
    if(!e.target.classList.contains("cell"))return;
    const directions={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
    if(!Object.hasOwn(directions,e.key))return;
    e.preventDefault();
    const [dx,dy]=directions[e.key];
    setCell(splits[Math.max(0,Math.min(35,splits.indexOf(S.pick)+dx))],Math.max(0,Math.min(6,S.level+dy)),true);
  });
  const observer=new ResizeObserver(()=>{if(gridWidth()!==columns)matrix();});
  observer.observe(get("matrix"));
}
function panel(){
  verdict();contrast();matrix();
}

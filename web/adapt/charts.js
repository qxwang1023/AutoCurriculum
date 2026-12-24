const tests=D.plan.primary;
const valueText=(x,m)=>m==="auc"?sign(x,6):pp(x,4);
const amount=(x,m)=>m==="auc"?fmt(x,6):pct(x,4);
function splitDetails(){
 const [a,b,m]=tests[ui.test], key=a+"-"+b;
 const split=names[ui.part], v=A.effects[key][m].splits[split];
 const left=A.by_split[a][split][m],right=A.by_split[b][split][m];
 html("partition","<strong>"+split+"</strong>　"+labelFor(a)+" "+amount(left,m)+"　−　"+
   labelFor(b)+" "+amount(right,m)+"　=　<strong>"+valueText(v,m)+"</strong>");
 const mapOnly=key==="cut-clock"||key==="clock-cut";
 const r=A.by_partition[split][mapOnly?"cut-clock":key];
 const amounts=prop=>[r.draw[prop],r.step[prop]].map(x=>fmt(100*x,3)).join(" / ");
 const results=mapOnly?L("仅作参考","For reference"):r.adequate?L("单组匹配","Split matched"):L("单组未匹配","Split unmatched");
 show("localMatch",split+" · "+results+L("　按抽题数 / 计费步数，窗口平均总变差为 ","　Draws / steps · mean TV ")+
  amounts("mean_tv")+L("%，全程最大桶差为 ","%, largest bucket gap ")+amounts("max_gap")+L(" 个百分点。"," pp.")+
  (r.peer?L(" 单题总变差 "," Task TV ")+pct(r.peer.task_tv,3)+L("，课表重合 ",", overlap ")+pct(r.peer.overlap,3):""));
 $("bars").querySelectorAll("button").forEach(button=>{
  const picked=Number(button.dataset.partition)===ui.part;
  button.setAttribute("aria-pressed",String(picked));button.tabIndex=picked?0:-1;
 });
}
function contrasts(){
 select("contrast",tests.map((t,j)=>[j,effectName(t)]),ui.test);
 const [a,b,m]=tests[ui.test], key=a+"-"+b;
 const r=A.effects[key][m], omitted=D.origins.tests[key][m];
 const proper=m==="strict"?"cut-clock":key;
 const gate=proper==="cut-clock"||A.match[proper].adequate;
 show("effectLabel",L("配对均差","Paired mean"));
 html("estimate",valueText(r.mean,m)+" "+verdictTag(gate?r.verdict:"unmatched"));
 show("interval",valueText(r.adjusted_low,m)+" … "+valueText(r.adjusted_high,m));
 show("votes",r.positive+" · "+r.ties+" · "+r.negative);
 const max=Math.max(1e-8,...Object.values(r.splits).map(Math.abs));
 const bars=names.map((s,j)=>{
  const v=r.splits[s], title=s+" · "+valueText(v,m);
  return '<button data-partition="'+j+'" title="'+title+'" aria-label="'+title+'" class="'+
    (v>0?"positive":v<0?"negative":"neutral")+'"><span class="bar-track"><i style="height:'+
    (v?Math.max(1,Math.abs(v)*46/max):0)+'%"></i></span><span>'+s.slice(-2)+'</span></button>';
 }).join("");
 html("bars",bars);splitDetails();
 const edge=r.worst;
 const peer=D.before_tail[key];
 const strictPart=proper==="cut-clock"?"":L(
   "在 36 组中，练习匹配且面积、末次都领先的有 ","Splits with matched practice and gains in both metrics · ")+
   names.filter(s=>A.by_partition[s][key].adequate&&A.effects[key].auc.splits[s]>0&&A.effects[key].end.splits[s]>0).length+
   L(" 组。此数只作描述。"," / 36, descriptive. ");
 const early=peer&&m!=="strict"?L(
    "排除任何循环补题前，在第 "+fmt(peer.last)+" 步，差为 "+valueText(peer[m],m)+"。",
    "At step "+fmt(peer.last)+", before any recycled draw, the difference is "+valueText(peer[m],m)+"."):"";
 const range=nums=>valueText(nums[0],m)+" … "+valueText(nums[1],m);
 show("effectNote",L(
  "每根柱子代表一组拆分，向上为正。最低的是 "+edge+"。每次移除一组拆分，均差范围为 "+range(r.leave_out)+
   "。每次将同一个起点从所有拆分移除，均差范围为 "+range(omitted.means)+"。"+strictPart+early,
  "One bar per partition. Positive differences point up. Lowest · "+edge+". Omitting one partition at a time gives "+
   range(r.leave_out)+". Removing each launch everywhere it appears gives "+range(omitted.means)+". "+strictPart+early));
 show("rule",L(
  "先按学生种子配对，再等权平均 36 组拆分。共同重采样 48,000 次，12 项主检验使用 99.5833% 区间。正向结论还要求至少 27 组为正。教师对照需练习匹配，且面积与末次同时改善。反馈的独立收益还要同时胜过同伴和固定两种课表。分箱按末次增幅和明确误选率降幅联合判定。未见的是初始条件，途中状态可以重合。",
  "Pair students by seed and give the 36 partitions equal weight. All 12 tests use 48,000 shared resamples and 99.5833% intervals. Gains require a positive lower bound and at least 27 positive partitions. Teacher comparisons also need matched practice and gains in both area and endpoint. A feedback claim requires both peer and fixed comparisons. The map needs both higher end success and fewer strict errors. In-flight states may overlap."));
 const rows=tests.map(([l,r,n],j)=>{
  const d=A.effects[l+"-"+r][n], k=n==="strict"?"cut-clock":l+"-"+r;
  const valid=k==="cut-clock"||A.match[k].adequate;
  return ['<button class="text" data-test="'+j+'" aria-label="'+effectName(tests[j])+'">'+effectName(tests[j])+'</button>',valueText(d.mean,n),
    valueText(d.adjusted_low,n),valueText(d.adjusted_high,n),d.positive+" / "+d.ties+" / "+d.negative,
    verdictTag(valid?d.verdict:"unmatched")];
 });
 table("allEffects",L("主要比较","Primary outcomes"),[L("条件与指标","Contrast"),L("均差","Mean"),
  L("下界","Lower"),L("上界","Upper"),L("正 平 负","Signs"),L("方向","Direction")],rows,
  tests.map((_,j)=>j===ui.test?"featured":""));
}
function measures(){
 return [["mean",L("五桶平均成功率","Equal-bucket success")],["difference",L("成功率差","Difference in success")],
   ["forget",L("五桶平均遗忘","Mean drop from peak")],
   ...[1,2,3,4,5].map(i=>["B"+i,"B"+i+L(" 成功率"," success")])];
}
function drawCurve(){
 const [left,right]=ui.compare.split("-");
 const line=method=>{
  const info=T[method];
  if(ui.measure==="forget")return info.forgetting;
  if(ui.measure.startsWith("B"))return info.by_bucket.map(r=>r[Number(ui.measure[1])-1]);
  return info.macro;
 };
 const a=line(left), b=line(right), diff=ui.measure==="difference";
 const lines=diff?[a.map((v,i)=>v-b[i])]:[a,b];
 const desc=measures().find(v=>v[0]===ui.measure)[1];
 show("seriesTitle",desc);
 const width=Math.max(252,Math.round($("lines").getBoundingClientRect().width)), small=width<540;
 const height=small?215:246, top=15, bottom=height-30, margin=small?46:61, edge=width-18;
 const x=i=>margin+(edge-margin)*i/20;
 const peak=Math.max(.0001,...lines.flat().map(Math.abs));
 const extent=diff||ui.measure==="forget"?Math.ceil(peak*250)/250:1;
 const lower=diff?-extent:0, upper=extent;
 const y=v=>bottom-(bottom-top)*(v-lower)/(upper-lower);
 const positions=small?[0,5,10,15,20]:Array.from({length:11},(_,j)=>j*2);
 let marks=positions.map(j=>'<text x="'+x(j)+'" y="'+(height-7)+'" text-anchor="middle">'+(j===0?"0":(j*2)+"k")+'</text>').join("");
 for(let j=0;j<=4;j++){
  const v=lower+(upper-lower)*j/4;
  const label=diff?sign(v*100,1):pct(v,upper<1?1:0);
  marks+='<line x1="'+margin+'" x2="'+edge+'" y1="'+y(v)+'" y2="'+y(v)+'" class="gridline '+(v===0?"zero":"")+'"/>'+
    '<text x="'+(margin-9)+'" y="'+(y(v)+4)+'" text-anchor="end">'+label+'</text>';
 }
 const selected=ui.at;
 const focus='<line class="tracker" x1="'+x(selected)+'" x2="'+x(selected)+'" y1="'+top+'" y2="'+bottom+'"/>';
 const strokes=lines.map((line,k)=>{
  const pts=line.map((v,i)=>x(i)+","+y(v)).join(" ");
  return '<g class="'+(k?"seriesB":"seriesA")+'"><polyline points="'+pts+'"/><circle cx="'+
     x(selected)+'" cy="'+y(line[selected])+'" r="4.5"/></g>';
 }).join("");
 html("lines",'<svg role="img" aria-label="'+desc+'" viewBox="0 0 '+width+' '+height+'"><title>'+
     desc+'</title>'+marks+focus+strokes+'</svg>');
 $("lines").dataset.margin=margin;$("lines").dataset.edge=edge;
 slider("at",selected);show("atValue",fmt(steps[selected])+L(" 步"," steps"));
 $("at").setAttribute("aria-valuetext",$("atValue").textContent);
 const cell=(m,v,k)=>'<span class="legend '+k+'">'+labelFor(m)+' <strong>'+pct(v,3)+'</strong></span>';
 html("curveValue",cell(left,a[selected],"first")+cell(right,b[selected],"second")+
     '<span>'+L("差 ","Gap ")+'<strong>'+pp(a[selected]-b[selected])+'</strong></span>');
}
function heatValue(){
 const [left,right]=ui.compare.split("-");
 const key=ui.unit+"_windows", j=Math.max(0,ui.at-1);
 const b=Number(ui.measure.slice(1))-1;
 $("heatmap").querySelectorAll("button").forEach(btn=>{
   const t=Number(btn.dataset.window),bucket=Number(btn.dataset.bucket);
   const active=ui.at>0&&t===j&&(!Number.isInteger(b)||bucket===b);
   btn.setAttribute("aria-pressed",String(active));
   btn.tabIndex=(t===j&&bucket===(Number.isInteger(b)?b:4))?0:-1;
 });
 if(ui.at===0){
  show("windowNote",L("尚未开始训练。","Before the first training action."));return;
 }
 const pos=Number.isInteger(b)?b:4;
 const item=m=>labelFor(m)+" "+pct(T[m][key][j][pos]);
 show("windowNote",fmt(j*2000)+" – "+fmt((j+1)*2000)+L(" 步　"," steps　")+"B"+(pos+1)+"　"+item(left)+"　·　"+item(right));
}
function heatMaps(){
 const [left,right]=ui.compare.split("-");
 const info=A.match[ui.compare],field=ui.unit;
 const gauge=info[field], included=Object.values(A.by_partition).filter(row=>row[ui.compare].adequate).length;
 const titles=L(["窗口平均总变差","全程最大桶差","单独通过的拆分"],["Mean window TV","Max bucket gap","Passing partitions"]);
 const summary=[pct(gauge.mean_tv,3),fmt(100*gauge.max_gap,3)+L(" 个百分点"," pp"),included+" / 36"];
 html("balance",titles.map((text,i)=>"<div><span>"+text+"</span><strong>"+summary[i]+"</strong></div>").join("")+
    '<span class="tag '+(info.adequate?"gain":"unmatched")+'">'+(info.adequate?L("份额匹配","Matched"):L("未匹配","Unmatched"))+'</span>');
 active("units","unit",field);
 let contents="";
 for(const [k,m] of [left,right].entries()){
  const group=T[m][field+"_windows"];
  let grid="";
  for(let b=0;b<5;b++){
   grid+='<span>B'+(b+1)+'</span>';
   grid+=group.map((row,i)=>{
    const intensity=clamp(row[b]/.45,0,1);
    const bg=k?'hsl(22 66% '+(96-61*intensity)+'%)':'hsl(174 55% '+(96-70*intensity)+'%)';
    const text=labelFor(m)+" B"+(b+1)+" · "+fmt(i*2000)+"–"+fmt((i+1)*2000)+" · "+pct(row[b],2);
    return '<button data-window="'+i+'" data-bucket="'+b+'" style="background:'+bg+
      '" aria-label="'+text+'" title="'+text+'"></button>';
   }).join("");
  }
  grid+='<span></span>'+Array.from({length:20},(_,j)=>'<small>'+(j===0||j===9||j===19?(j+1)*2+"k":"")+'</small>').join("");
  contents+='<section class="heat"><strong>'+letter(k?"B":"A")+labelFor(m,true)+'</strong><div class="heatcells">'+grid+'</div></section>';
 }
 html("heatmap",contents);
 heatValue();
 const p=info.peer;
 const extra=p?L(
   "同伴课表平均重合 "+pct(p.overlap,3)+"，按单题计算的平均总变差为 "+pct(p.task_tv,3)+"。共有 "+
    fmt(p.padded_runs)+" 名学生在末尾循环取题，末尾最多取先前 256 题。",
   "Peer sequences overlap by "+pct(p.overlap,3)+" on average, with individual-task TV of "+pct(p.task_tv,3)+". "+
    fmt(p.padded_runs)+" students reused draws from the last 256 lessons."):"";
 show("exposureNote",L(
   "色深表示练习份额，单格为 2,000 训练步。平均窗口总变差不能高于 3%，全程最大桶差不能超过 1.5 个百分点。抽题和计费步数两项都要通过。按全部拆分联合判定，保留每组。"+extra,
   "Darker cells mean more practice. Each cell covers 2,000 steps. Both draw and step shares need mean window TV at most 3% and the largest whole-run bucket gap at most 1.5 points. Gates apply to the panel. All partitions are retained. "+extra));
 drawCurve();
}
function practice(){
 select("practicePair",pairs.map(p=>[p,pairName(p)]),ui.compare);
 select("measure",measures(),ui.measure);
 heatMaps();
}
function chooseWindow(btn){
 ui.measure="B"+(Number(btn.dataset.bucket)+1);
 ui.at=Number(btn.dataset.window)+1;
 $("measure").value=ui.measure;heatValue();drawCurve();
}
function bindCharts(){
 bind("resultsMode","click",e=>{if(e.target.dataset.show){ui.mode=e.target.dataset.show;mainResults();}});
 bind("contrast","change",e=>{ui.test=Number(e.target.value);contrasts();});
 bind("allEffects","click",e=>{
   const btn=e.target.closest("button");if(!btn)return;
   ui.test=Number(btn.dataset.test);contrasts();$("contrast").focus();
   $("comparison").scrollIntoView();
 });
 bind("bars","click",e=>{
  const btn=e.target.closest("button");if(btn){ui.part=Number(btn.dataset.partition);splitDetails();}
 });
 bind("bars","keydown",e=>{
  const offsets={ArrowLeft:-1,ArrowRight:1,Home:-36,End:36};
  if(!(e.key in offsets))return;
  e.preventDefault();ui.part=clamp(ui.part+offsets[e.key],0,35);splitDetails();
  $("bars").querySelector('[tabindex="0"]').focus();
 });
 bind("openSplit","click",()=>{
  const [a,b]=tests[ui.test];
  Object.assign(ui,{split:names[ui.part],slot:0,task:0,a,b,frame:20,sync:true});
  specificCase();$("replays").scrollIntoView();
 });
 bind("practicePair","change",e=>{ui.compare=e.target.value;heatMaps();});
 bind("units","click",e=>{
  if(e.target.dataset.unit){ui.unit=e.target.dataset.unit;heatMaps();}
 });
 bind("measure","change",e=>{ui.measure=e.target.value;heatValue();drawCurve();});
 bind("heatmap","click",e=>{const btn=e.target.closest("button");if(btn)chooseWindow(btn);});
 bind("heatmap","keydown",e=>{
  const btn=e.target.closest("button");
  if(!btn||!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key))return;
  e.preventDefault();
  const w=clamp(Number(btn.dataset.window)+(e.key==="ArrowRight")-(e.key==="ArrowLeft"),0,19);
  const b=clamp(Number(btn.dataset.bucket)+(e.key==="ArrowDown")-(e.key==="ArrowUp"),0,4);
  const target=btn.parentNode.querySelector('[data-window="'+w+'"][data-bucket="'+b+'"]');
  chooseWindow(target);target.focus();
 });
 bind("at","input",e=>{ui.at=Number(e.target.value);heatValue();drawCurve();});
 bind("lines","click",e=>{
  const start=Number($("lines").dataset.margin),width=Number($("lines").dataset.edge)-start;
  ui.at=clamp(Math.round((e.clientX-$("lines").getBoundingClientRect().left-start)/width*20),0,20);
  heatValue();drawCurve();
 });
 let resizeToken=null;
 window.addEventListener("resize",()=>{clearTimeout(resizeToken);resizeToken=setTimeout(drawCurve,120);});
}

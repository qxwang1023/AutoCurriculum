// This chart is descriptive and uses only the W observations. No LH controls enter it.
const lateChart={pair:"live-late",at:20};
function lateLabel(name){
 return name==="late"?L("1023 后段互换","1023 late swap"):name==="prior"?L("106 后段互换","106 late swap"):
  name==="peer"?L("1023 全程互换","1023 full swap"):labelFor(name);
}
function showLate(){
 if(!W)return;
 const [a,b]=lateChart.pair.split("-");
 const line=m=>W.table[m].macro;
 const gaps=line(a).map((v,i)=>100*(v-line(b)[i]));
 const selected=lateChart.at;
 const w=Math.max(220,Math.round($("lateChart").getBoundingClientRect().width));
 const compact=w<520, x0=compact?52:65, x1=w-16, y0=14, y1=compact?159:185;
 const peak=Math.max(.01,...gaps.map(Math.abs)), unit=10**Math.floor(Math.log10(peak));
 const e=unit*Math.ceil(peak/unit*2)/2, digits=Math.max(1,Math.ceil(-Math.log10(unit))+2);
 const x=i=>x0+(x1-x0)*i/20, y=v=>(y0+y1)/2-(y1-y0)*v/(2*e);
 const splitAt=W.switch/2000;
 const title=lateLabel(a)+" − "+lateLabel(b)+L(" · 成功率差，百分点"," · Success gap in points");
 const points=gaps.map((v,i)=>x(i)+","+y(v)).join(" ");
 let graph='<rect x="'+x0+'" y="'+y0+'" width="'+(x(splitAt)-x0)+'" height="'+(y1-y0)+'" fill="#edf3f7"/>';
 for(const i of [-2,-1,0,1,2]){
  const value=e*i/2;
  graph+='<line class="gridline '+(i?"":"zero")+'" x1="'+x0+'" x2="'+x1+'" y1="'+y(value)+'" y2="'+y(value)+'"/>'+
   '<text x="'+(x0-6)+'" y="'+(y(value)+4)+'" text-anchor="end">'+(value?sign(value,digits):"0")+'</text>';
 }
 for(let j=0;j<=20;j+=compact?4:2){
  graph+='<text x="'+x(j)+'" y="'+(y1+19)+'" text-anchor="middle">'+(j?j*2+"k":"0")+'</text>';
 }
 graph+='<line x1="'+x(splitAt)+'" x2="'+x(splitAt)+'" y1="'+y0+'" y2="'+y1+'" stroke="#bd6338" stroke-width="2"/>'+
  '<line x1="'+x(selected)+'" x2="'+x(selected)+'" y1="'+y0+'" y2="'+y1+'" class="tracker"/>'+
  '<g class="seriesA"><polyline points="'+points+'"/><circle cx="'+x(selected)+'" cy="'+y(gaps[selected])+'" r="5"/></g>';
 html("lateChart",'<svg role="img" viewBox="0 0 '+w+' '+(y1+28)+'" aria-label="'+title+'"><title>'+title+'</title>'+graph+'</svg>');
 $("lateChart").dataset.x0=x0;$("lateChart").dataset.x1=x1;
 slider("lateAt",selected);
 const label=fmt(steps[selected])+L(" 步"," steps");
 show("lateValue",label);
 $("lateAt").setAttribute("aria-valuetext",label+" · "+pp(gaps[selected]/100,4));
 const first=lateLabel(a)+" "+pct(line(a)[selected],4);
 const second=lateLabel(b)+" "+pct(line(b)[selected],4);
 html("lateReadout","<span>"+first+"</span><span>−　"+second+"</span><strong>"+pp(gaps[selected]/100,4)+"</strong>");
 const personal=b==="late"||b==="prior";
 const before=personal?L("两侧在 8,000 步时的每一份动作表都相同。","Both sides share every policy through step 8,000. "):
  L("两侧在开局就使用不同来源的课表。","These arms can differ from the opening lesson. ");
 show("lateExplain",L(
  "灰底是最初的 8,000 步。"+before+"最后一个无人重复课表尾段的检查点为 "+fmt(W.last_common)+" 步。曲线给出各时刻的平均差，区间只为下表中的汇总指标计算。",
  "The shaded opening covers 8,000 steps. "+before+"No schedule needed recycling through step "+fmt(W.last_common)+". The line shows mean differences. Intervals apply only to the summary metrics below."));
}
function lateControls(){
 if(!W)return;
 select("latePair",W.plan.comparisons.map(pair=>[pair.join("-"),pair.map(lateLabel).join(" − ")]),lateChart.pair);
 showLate();
}
function bindLate(){
 if(!W)return;
 bind("latePair","change",e=>{lateChart.pair=e.target.value;showLate();});
 bind("lateAt","input",e=>{lateChart.at=Number(e.target.value);showLate();});
 bind("lateSwitch","click",()=>{lateChart.at=W.switch/2000;showLate();});
 bind("lateChart","click",e=>{
  const start=Number(e.currentTarget.dataset.x0), end=Number(e.currentTarget.dataset.x1);
  const width=e.clientX-e.currentTarget.getBoundingClientRect().left;
  lateChart.at=clamp(Math.round(20*(width-start)/(end-start)),0,20);
  showLate();
 });
 let token;
 window.addEventListener("resize",()=>{clearTimeout(token);token=setTimeout(showLate,120);});
}

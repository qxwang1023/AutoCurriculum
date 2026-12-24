// Discordant B5 endpoints only. Both flights have the same state until the first differing move.
const starts=D.launches, originKey=r=>r.state.join(",");
const initialState=starts.find(r=>originKey(r)==="15,-4,8")||starts[0];
let launchKey=originKey(initialState);
const discord={pair:"cut-clock",who:"both",kind:"all",position:0,items:[],scope:"all"};
const launchOptions=()=>starts.map(r=>[originKey(r),L("起点　","Start　")+r.state.join(" / ")]);
const atStart=e=>discord.scope==="all"||launch[e.split].tasks[e.task].join(",")===discord.scope;
function launchEvidence(){
 const row=starts.find(r=>originKey(r)===launchKey);
 select("launchChoice",launchOptions(),launchKey);
 const n=row.arms.clock.attempts;
 show("launchNote",L(
  "高度 / 速度 / 燃料为 "+row.state.join(" / ")+"。该起点出现在 "+row.splits.length+" 个拆分，每种方法共 "+n+" 次尝试。以下为 40,000 步时的实测次数。",
  "Height / velocity / fuel "+row.state.join(" / ")+". This start appears in "+row.splits.length+
  " partition"+(row.splits.length===1?"":"s")+", with "+n+" attempts per condition. Counts are from the 40,000 step checkpoint."));
 const list=["clock","cut","live","joint","peer","shadow","bridge"];
 table("launchTable",L("各方法在所选起点的末次飞行","Endpoint flights at the selected launch"),[
  L("条件","Condition"),L("着陆 / 尝试","Land / try"),L("首步唯一","Unique launch"),
  L("首步并列","Tied launch"),L("首步未访问","Unvisited"),L("全程唯一","Unique throughout"),
  L("推力 0 / 1 / 2","Thrust 0 / 1 / 2")],list.map(m=>{
   const x=row.arms[m];
   return [labelFor(m,true),x.landings+" / "+x.attempts,x.strict_success,x.tie_success,
     x.unvisited_success,x.unique_path_success,[x.coast,x.one,x.two].join(" / ")];
  }),["","featured","","featured"]);
}
function selectedDifferences(){
 return D.flights.differences[discord.pair].filter(atStart);
}
const proofKind=mask=>mask===0?"default":(mask&(mask-1))?"tie":"unique";
const chosenSupport=event=>proofKind((event.won?event.left:event.right)[1]);
function differenceText(){
 const e=discord.items[discord.position];
 $("openPair").disabled=!e||ui.fallback;
 $("openPair").hidden=ui.fallback;
 $("findPair").disabled=!e;
 if(!e){show("pairWhere",L("这个条件下没有记录。","No matching records."));return;}
 const [a,b]=discord.pair.split("-");
 const identity=e.split+" · "+D.config.splits[e.split][e.slot]+" · B5 #"+(e.task+1);
 const word=record=>record[0]+L("，"," · ")+preference(record[1]);
 show("pairWhere",identity+L(
  "。第 "+e.first+" 步前，两侧的高度、速度、燃料都是 "+e.state.join(" / ")+"。"+
   labelFor(a)+" 选推力 "+word(e.left)+"。"+labelFor(b)+" 选推力 "+word(e.right)+"。"+
   labelFor(e.won?b:a)+" 在第 "+e.error+" 步失去着陆机会。",
  ". At step "+e.first+" both start from "+e.state.join(" / ")+". "+
   labelFor(a)+" chooses "+word(e.left)+". "+labelFor(b)+" chooses "+word(e.right)+". "+
   labelFor(e.won?b:a)+" loses the chance to land at step "+e.error+"."));
}
function differenceOptions(){
 const items=selectedDifferences();
 discord.items=items.filter(e=>(discord.who==="both"||e.won===(discord.who==="a"))&&
              (discord.kind==="all"||chosenSupport(e)===discord.kind));
 if(discord.position>=discord.items.length)discord.position=0;
 const options=discord.items.map((e,i)=>[i,fmt(i+1)+" / "+fmt(discord.items.length)+"　"+e.split+"　B5 #"+(e.task+1)+
  L("　第 "+e.first+" 步","　step "+e.first)]);
 select("findPair",options.length?options:[[0,L("没有匹配项","No matches")]],discord.position);
 differenceText();
}
function differences(){
 const list=selectedDifferences(), names=discord.pair.split("-").map(m=>labelFor(m));
 const base=discord.scope==="all"?D.flights.first.live.b5:starts.find(r=>originKey(r)===discord.scope).arms.live.attempts;
 select("filterState",[["all",L("全部 B5 起点","All B5 starts")],...launchOptions()],discord.scope);
 const rows=names.map((name,j)=>{
  const items=list.filter(e=>e.won===(j===0));
  const count=fn=>fmt(items.filter(fn).length);
  return [name,fmt(items.length),...["unique","tie","default"].map(tag=>count(e=>chosenSupport(e)===tag)),
    count(e=>e.error===e.first),count(e=>e.first>1)];
 });
 select("evidencePair",pairs.map(p=>[p,pairName(p)]),discord.pair);
 select("winsWhich",[["both",L("任一方成功","Either lands")],["a",names[0]+L(" 成功"," lands")],
     ["b",names[1]+L(" 成功"," lands")]],discord.who);
 select("winsHow",[["all",L("全部动作依据","All choices")],["unique",L("唯一首选","Unique")],
  ["tie",L("并列","Tie")],["default",L("未访问","Unvisited")]],discord.kind);
 table("differenceTable",L("两侧结局不同的 B5 配对","Discordant endpoint pairs in B5"),
  [L("成功一方","Landed"),L("次数","Count"),L("唯一首选","Unique"),L("并列","Tie"),
   L("未访问","Unvisited"),L("对方当步失去机会","Other fails here"),L("首步以后分歧","Differ after launch")],rows);
 show("differenceNote",L(
  "选定范围内，仅统计 "+fmt(base)+" 对 B5 末次飞行中一胜一负的 "+fmt(list.length)+" 对。第三至第五列说明成功方在首次分歧时的动作依据。后两列另计，可以重叠。分歧只标记两条真实路径从哪里分开，无法证明改一个动作就会成功。",
  "Only the "+fmt(list.length)+" of "+fmt(base)+" selected B5 endpoint pairs with opposite outcomes. Columns three through five classify the winner’s choice at the first differing move. The last two counts can overlap. This locates the divergence. It cannot show what a single changed action would have done."));
 differenceOptions();
}
function bindDifferences(){
 bind("launchChoice","change",e=>{launchKey=e.target.value;launchEvidence();});
 function setScope(scope){
  Object.assign(discord,{scope,who:"both",kind:"all",position:0});
  differences();
 }
 bind("filterState","change",e=>setScope(e.target.value));
 bind("seeMatches","click",()=>{
  setScope(launchKey);
  $("differentMoves").open=true;
  $("evidencePair").focus({preventScroll:true});
  $("differentMoves").scrollIntoView();
 });
 for(const [el,key] of [["evidencePair","pair"],["winsWhich","who"],["winsHow","kind"]]){
  bind(el,"change",event=>{
   discord[key]=event.target.value;discord.position=0;
   if(key==="pair"){discord.who="both";discord.kind="all";differences();}else differenceOptions();
  });
 }
 bind("findPair","change",event=>{discord.position=Number(event.target.value);differenceText();});
 bind("openPair","click",async()=>{
  const e=discord.items[discord.position];
  if(ui.fallback||!e)return;
  const [a,b]=discord.pair.split("-");
  Object.assign(ui,{a,b,split:e.split,slot:e.slot,task:e.task,frame:20,right:20,sync:true,example:"custom"});
  await refresh();
  $("gotoChange").focus({preventScroll:true});
  $("replays").scrollIntoView();
 });
}

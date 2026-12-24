function mainResults(){
 const v=A.verdict;
 const peer=A.effects["live-peer"], fixed=A.effects["live-clock"];
 const heading={
   gain:L("原分箱下，实时反馈同时改善学习速度与末次表现","With 089, personal feedback improves learning and the endpoint"),
   loss:L("原分箱下，实时反馈在两项对照中都退步","With 089, personal feedback loses to both controls"),
   unmatched:L("练习份额未匹配，无法单独判断实时反馈","Exposure did not match for the original fuel map"),
   unresolved:L("原分箱下，实时反馈的整体优势尚不能确认","The full feedback claim remains open for 089")
 };
 show("headline",heading[v.feedback_089]);
 show("verdict",L(
   "在 36 组起点上，每组 32 个配对种子，每名学生训练 40,000 步。原分箱下，实时 1023 末次成功率相对固定课表的差为 "+pp(fixed.end.mean)+"，相对同伴课表的差为 "+pp(peer.end.mean)+"。与 106 比较的结论为“"+resolve(v["live-bridge"])+"”，新分箱下反馈独立收益的结论为“"+resolve(v.feedback_cut)+"”。",
   "36 partitions, 32 paired seeds each and 40,000 paid steps per student. With 089, the endpoint difference for live 1023 is "+pp(fixed.end.mean)+" from fixed and "+pp(peer.end.mean)+" from peer. The comparison with 106 is "+resolve(v["live-bridge"]).toLowerCase()+". The full feedback claim with 1011 is "+resolve(v.feedback_cut).toLowerCase()+"."
 ));
 active("resultsMode","show",ui.mode);
 const methods=["clock","bridge","live","peer","cut","joint","shadow"];
 const names=methods.map(m=>labelFor(m,true));
 const highlights=methods.map(m=>m==="live"||m==="joint"?"featured":"");
 if(ui.mode==="learn"){
  const headers=[L("条件","Condition"),L("学习面积","Area"),L("末次","End"),"B5",L("最差桶","Worst"),
    L("遗忘","Drop"),L("达标人数","Reached"),L("更高起点","Shift")];
  const rows=methods.map((m,i)=>{
    const s=T[m];
    return [names[i],fmt(s.auc.mean,5),pct(s.end.mean,3),pct(s.b5.mean),pct(s.worst.mean),
     pct(s.forget.mean,3),fmt(s.reached),pct(s.shift.mean)];
  });
  table("mainTable",L("未见起点评测","Held-out results"),headers,rows,highlights);
  show("mainNote",L(
   "每行 1,152 人。面积按五桶等权成功率在 21 个时刻的梯形积分计算，范围 0 到 1。遗忘为各桶历史峰值到末次的平均降幅。连续三次达到 80% 算达标。更高起点的 415 项只在末次评测。",
   "Each arm has 1,152 students. Area integrates the equal-bucket success rate over 21 checkpoints on a 0–1 scale. Drop averages the decline from each bucket’s peak. Reaching 80% three times in a row qualifies. The 415 higher launches were scored once at the endpoint."));
 }else{
  const headers=[L("条件","Condition"),L("训练内","In practice"),L("抽题数","Draws"),L("已练起点","Distinct"),
   L("平均回合步数","Steps per flight"),L("训练秒","Train s"),L("教师秒","Teaching s"),L("限时达标步数","Capped steps")];
  table("mainTable",L("训练表现与成本","In-training performance and costs"),headers,methods.map((m,i)=>{
    const s=T[m];
    return [names[i],pct(s.train_success.mean),fmt(s.draw_count.mean,1),fmt(s.distinct.mean,1),
     fmt(s.length.mean,2),fmt(s.training_s.mean,4),fmt(s.teacher_s.mean,4),fmt(s.restricted_steps.mean)];
  }),highlights);
  show("mainNote",L(
    "均为每名学生的平均值。训练内只统计完成的回合，末次未完成回合照常计费。教师耗时已包含在训练中。互换组另需一份由实时学生花 40,000 步产生的原始课表。本轮使用已登记的配对伙伴，未达标者按 40,000 步保留。",
    "Means per student. Practice rates use completed episodes, partial flights still consume steps. Teacher time is included in training. Each peer tape requires a separate live student’s 40,000 steps, supplied here by the enrolled partner. Nonattainers contribute 40,000 steps."));
 }
}
function trainingCourse(){
 const j=ui.lesson-1, [b,i]=course.lessons[j];
 const start=course.starts[j], end=course.starts[j+1]??course.steps;
 const origin=D.training_pool[b][i];
 $("courseAt").max=course.lessons.length;
 slider("courseAt",ui.lesson);
 show("courseNumber",L("第 "+fmt(ui.lesson)+" 题，共 "+fmt(course.lessons.length)+" 题",
 "Lesson "+fmt(ui.lesson)+" of "+fmt(course.lessons.length)));
 show("courseResult","B"+(b+1)+" #"+i+"　"+L("高 / 速度 / 燃料　","Height / speed / fuel　")+origin.join(" / ")+
   "　·　"+fmt(start)+" → "+fmt(end)+L(" 步"," steps"));
}
function decisionEvidence(){
 trainingCourse();
 const e=D.lesson, selected=e.menu.find(r=>r.id===e.selected), ordinary=e.menu.find(r=>r.id===e.plain);
 const teacher=L("实时 1023","Live 1023");
 show("choiceText",L(
   e.split+" 的学生 "+e.seed+" 已练 "+fmt(e.step)+" 步。第 "+fmt(e.number)+" 题抽到 B"+e.bucket+
   "，在 8 个候选中，"+teacher+" 选择了 #"+e.selected+"。只看已记录的滑行次数会选 #"+e.plain+"。",
   e.split+", student "+e.seed+", after "+fmt(e.step)+" paid actions. Lesson "+fmt(e.number)+" drew B"+e.bucket+
   ". Of eight candidates, "+teacher+" picked #"+e.selected+". Counting coasts alone would select #"+e.plain+"."));
 const tag=key=>({unseen:L("尚未练过","Unseen"),coast:L("常规","Ordinary"),residual:L("偏好点火","Burn favored")})[key];
 const rows=e.menu.map(r=>[
    "#"+r.id,tag(r.cue),r.coasts<0?"–":r.coasts,
    ...[0,1,2].map(a=>r.estimates?.[a]===undefined?"–":fmt(r.estimates[a],3)),r.cost,
    r===selected?L("选中","Selected"):r===ordinary?L("原先会选","Count only"):""
 ]);
 table("menu",L("当时的八个候选","Eight candidates"),[L("题号","Task"),L("历史","Evidence"),L("滑行次数","Coasts"),
  L("估计 0","Est. 0"),L("估计 1","Est. 1"),L("估计 2","Est. 2"),L("比较值","Cost"),L("结果","Choice")],
  rows,e.menu.map(r=>r===selected?"featured":r===ordinary?"attention":""));
 const context=e.reference.same_prefix?L(
   "与 106 的前 "+fmt(e.number-1)+" 次训练题和飞行动作完全一致，106 此时选择 #"+e.reference.selected+"。",
   "The first "+fmt(e.number-1)+" lessons and commands match teacher 106 exactly. At this point 106 chose #"+e.reference.selected+"."):"";
 show("choiceReason",L(
   "教师根据完成的训练飞行重建动作估计。8,000 步后，如果点火估计高于滑行，就按滑行次数比较，否则次数乘二。比较值最低者优先。未练题记作 −1，同分取候选顺序的第一项。表中估计值经过四舍五入。"+context,
   "The teacher updates its own estimates from completed flights. After 8,000 steps, a row favoring a burn keeps its coast count. Other counts are doubled. Lowest cost wins, unseen tasks cost −1 and the first minimum wins ties. Estimates are rounded here. "+context));
 const outcome=({soft:L("软着陆","soft landing"),crash:L("坠毁","crash"),escape:L("越界","escape"),timeout:L("超时","timeout")})[e.outcome];
 show("choiceResult",L("这题从 ","This training flight started at ")+e.origin.join(" / ")+L(" 出发，实际推力为 "," with thrust ")+
  e.actions.split("").join(" ")+L("，结果为 ",". Outcome · ")+outcome+L("。这是训练记录，不涉及封存起点。",". This example is from training."));
 const limit=D.config.arms.live.rule;
 html("devProcess","<p>"+L(
  "这次复习由随机门限触发。抽到 "+fmt(e.gate,4)+"，低于 "+pct(e.probability,0)+" 的复习概率。"+teacher+" 全部训练中有 "+fmt(D.cues.live.late_residual||0)+" 道题带有点火偏好提示。提示并不等于选题改变。",
  "The draw "+fmt(e.gate,4)+" was below the "+pct(limit.probability,0)+" review probability. "+
   fmt(D.cues.live.late_residual||0)+" live draws carried the burn cue. The cue does not always change the choice.")+
   "</p><p>"+L("先在 6 组开发起点比较十种新分箱和七个教师，再分别用 8 组新起点验证前三名。独立验证选择了分箱 "+
    D.selection.fuel.winner+" 和教师 "+D.selection.teacher.winner+"。封存成绩未参与筛选。",
    "Six development partitions narrowed ten maps and seven teachers to three of each. Separate eight-partition validations selected map "+
    D.selection.fuel.winner+" and teacher "+D.selection.teacher.winner+". No held-out scores entered selection.")+"</p>");
}
function evidenceAtFuel(){
 const e=D.fuel.examples[ui.fuel];
 const row=f=>e.visits.find(r=>r.fuel===f);
 const old=row(e.old);
 table("trainingEvidence",L("成功着陆数除以该动作出现数","Landings per recorded action"),
  [L("燃料","Fuel"), L("滑行 0","Coast 0"),L("推力 1","Thrust 1"),L("推力 2","Thrust 2")],
  e.visits.map(v=>[v.fuel,...[0,1,2].map(a=>v.attempts[a]?fmt(v.landings[a])+" / "+fmt(v.attempts[a]):"–")]),
  e.visits.map(v=>v.fuel===e.old?"featured":""));
 const first=old.landings[1]+old.landings[2],all=old.attempts[1]+old.attempts[2];
 html("fuelDetail","<strong>"+L("高储量分界　","Upper group begins at ")+e.old+" → "+e.new+"</strong><p>"+L(
  "高 "+e.h+"、速度 "+e.v+" 时，旧分界上的 "+fmt(all)+" 次点火中有 "+fmt(first)+" 次随后落地成功。每格为最终软着陆次数和该动作出现次数。仅来自 48 名开发学生的已完成训练，空白不代表动作不可行。",
  "At height "+e.h+" and velocity "+e.v+", "+fmt(first)+" of "+fmt(all)+" burns at the old boundary ended in a landing. Cells give landings per action from 48 development students’ completed training flights. Missing evidence does not imply impossibility.")+"</p>");
}
function fuelPanel(){
 const paired=D.flights.paired["cut-clock"];
 const strict=A.effects["clock-cut"].strict;
 const diff=D.unique["cut-clock"].unique_start_rate.mean;
 const c=D.origins.focus;
 html("fuelAnswer",'<p class="intro">'+L(
  "固定课表下，新分箱挽回 "+fmt(paired.won)+" 次失败，也丢掉 "+fmt(paired.lost)+" 次原本成功的着陆。明确误选率的降幅为 "+
   pp(strict.mean)+"，只保留首步有唯一首选动作的成功时，新旧分箱的差为 "+pp(diff)+"。",
  "Under fixed lessons the new map recovers "+fmt(paired.won)+" launches and loses "+fmt(paired.lost)+
   " previously successful ones. The drop in strict errors is "+pp(strict.mean)+". With a unique first action required for success, the difference is "+pp(diff)+".")+
   " "+verdictTag(A.verdict.fuel)+'</p><p class="foot">'+L(
   "明确误选指首次让着陆变得不可能的动作，在当时是唯一最高分。它可能发生在中途。仅首步明确和全程明确两列都保留原分母。高 15、速度 −4、燃料 8 时，新旧分箱分别成功 "+
   c.cut.wins+"/"+c.cut.attempts+" 与 "+c.clock.wins+"/"+c.clock.attempts+" 次。",
   "A strict error is a unique maximizer at the first irreversible mistake, which may occur after launch. The two stricter success columns retain all attempts. At 15 / −4 / 8, new and old fixed policies landed "+
   c.cut.wins+"/"+c.cut.attempts+" and "+c.clock.wins+"/"+c.clock.attempts+" times.")+"</p>");
 const focus=D.launches.find(r=>r.state.join(",")==="15,-4,8").arms.joint;
 show("defaultNote",L(
  "高 15、速度 −4、燃料 8 时，新分箱实时组的 "+focus.landings+" 次成功中，只有 "+focus.strict_success+
  " 次在首步有唯一首选。另有 "+focus.tie_success+" 次首步并列，"+focus.unvisited_success+" 次按未访问时的默认规则滑行。成功率本身无法说明动作偏好是否准确。",
  "At 15 / −4 / 8, just "+focus.strict_success+" of "+focus.landings+" new-map live landings began with a unique preference. "+
  focus.tie_success+" began on a tie and "+focus.unvisited_success+" used the default coast on an unvisited row. A landing alone cannot confirm a learned preference."));
 const list=["clock","cut","live","joint"];
 table("fuelTable",L("末次动作依据","Endpoint decisions"),[
    L("条件","Condition"),L("明确误选","Strict errors"),L("并列误选","Tied errors"),L("未访问误选","Unvisited errors"),
    L("误点火","Avoidable burns"),L("首步明确且成功","Unique launch + land"),L("B5 全程明确且成功","B5 unique path + land")],
   list.map(m=>{
    const d=T[m], t=D.flights.first[m];
    return [labelFor(m,true),d.counts.strict,d.counts.tie,d.counts.unvisited,d.burn,pct(D.flights.unique[m],4),
     pct(t.b5_unique_success/t.b5,4)];
   }),["","featured","","featured"]);
 select("fuelState",Object.entries(D.fuel.examples).map(([k,r])=>[k,L("高 ","Height ")+r.h+L("　速度 ","　speed ")+r.v]),ui.fuel);
 evidenceAtFuel();
 const options=[cases.focus_gain?"focus_gain":"focus",cases.braking?"braking":"height14","cut-clock_lost"];
 html("fuelExamples",options.filter(k=>cases[k]).map(k=>'<button class="plain" data-case="'+k+'">'+caseName(k)+' ↗</button>').join(""));
}
function supplement(){
 if(!W)return;
 $("late").hidden=false;
 const obs=W.effects["live-late"];
 const good=Object.values(W.match).every(x=>x.adequate&&x.suffix_gate);
 show("supplement",L(
  "另取 36 组拆分、每组 16 个种子。两位教师与各自的后段互换组在 8,000 步前经历相同选题、动作和学习更新。实时 1023 相对后段互换的后段学习面积差为 "+
   sign(obs.post_area.mean,6)+"，末次差为 "+pp(obs.end.mean,5)+"。末次 "+obs.end.positive+" 组领先，"+obs.end.ties+" 组持平，"+obs.end.negative+" 组落后。",
  "On 36 new partitions of 16 seeds, each teacher and its late-swap control have identical lessons, moves and updates through 8,000 steps. Live 1023 minus its late swap has a post-switch area difference of "+
   sign(obs.post_area.mean,6)+" and endpoint difference of "+pp(obs.end.mean,5)+". At the endpoint, "+obs.end.positive+" partitions favor live, "+obs.end.ties+" tie and "+obs.end.negative+" favor the late swap."));
 const patterns=[[L("实时 1023","Live 1023"),false,false],[L("后段互换","Late swap"),false,true],[L("全程互换","Full swap"),true,true]];
 const part=p=>p?L("同伴课表","Peer tape"):L("本人反馈","Personal feedback");
 html("tapes",patterns.map(([name,p,q])=>'<div><b>'+name+'</b><span class="'+(p?"swap":"")+'">'+part(p)+
    '</span><span class="'+(q?"swap":"")+'">'+part(q)+'</span></div>').join(""));
 const labels={
  "live-late":L("1023 后段反馈","1023 late feedback"),"late-peer":L("早期课表","Early tape"),
  "live-peer":L("全程反馈","Full feedback"),"bridge-prior":L("106 后段反馈","106 late feedback"),
  difference:L("两位教师的后段差之差","Difference in late effects")
 };
 table("lateTable",L("独立分段互换","Independent partial swaps"),[
   L("配对比较","Paired contrast"),L("后段面积差","Late area"),L("校正区间","Adjusted interval"),
   L("末次差 · 百分点","End · pp"),L("校正区间 · 百分点","Adjusted interval · pp")],
  Object.entries(labels).map(([k,label])=>{
   const x=W.effects[k].post_area,y=W.effects[k].end;
   return [label,sign(x.mean,6),sign(x.adjusted_low,6)+" … "+sign(x.adjusted_high,6),
    sign(100*y.mean,4),sign(100*y.adjusted_low,4)+" … "+sign(100*y.adjusted_high,4)];
  }),["featured"]);
 show("lateNote",L(
  "过切换点的飞行保留到结束。每名学生共 40,000 步，后段面积在 8,000 至 40,000 步上重新归一。"+
   (good?"所有练习与后段份额检查均通过。":"部分练习份额未能匹配。")+
   "此处为单独的补充诊断，99.5% 区间同时考虑十项比较。教师间差之差也改变了课表来源，不能单独归因于某个优先级。",
  "A flight crossing the boundary is completed first. Each student trains for 40,000 steps. Late area is normalized over steps 8,000–40,000. "+
   (good?"All practice and suffix checks passed. ":"Some exposure checks failed. ")+
   "Separate diagnostic with 99.5% intervals for ten comparisons. Differences between teacher effects also change the donor tapes."));
}
function provenance(){
 show("dataNote",L(
   "主实验保存 "+fmt(D.totals.students)+" 名学生的 "+fmt(D.totals.frames)+" 份策略快照和 "+fmt(D.flights.count)+
    " 次 B5 飞行。统计包中包含学生、起点、错误、练习窗口与校正区间。回放包单独下载。",
   fmt(D.totals.students)+" students, "+fmt(D.totals.frames)+" policy checkpoints and "+fmt(D.flights.count)+
   " B5 flights. The tables include student outcomes, starts, errors, practice windows and intervals. Download flight packets separately."));
 const commands=["python run.py adapt report","python tools/verify_adapt.py","python tools/verify_atlas.py",
    "python tools/verify_lh_tables.py",
    "python run.py adapt replay-course 1042 --file report/adapt_course.json"];
 if(W)commands.push("python tools/verify_window.py");
 html("hashes",'<pre>'+commands.join("\n")+'</pre>'+["manifest","lock","scores"].map(k=>'<p>1042 / '+k+'.json　<code>'+
   D.hashes[k]+'</code></p>').join("")+(W?'<p>1051 / scores.json　<code>'+W.hashes.scores+'</code></p>':""));
}

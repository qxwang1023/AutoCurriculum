/* One locale drives controls, figures, accessible names and exported address links. */
"use strict";
globalThis.RetentionLocale = (() => {
  let locale = navigator.language?.toLowerCase().startsWith("zh") ? "zh" : "en";
  const T = (cn,en) => locale==="zh"?cn:en;
  const $ = id => document.getElementById(id);
  const n = value => value.toLocaleString("en-US");
  const tick = v => v===null?T("无","none"):String(v);
  const steps = v => v===null?T("未达到","unattained"):n(2000*v);
  const time = v => v===null?"—":v===0?"0":String(v*2)+"k";
  const sign = (v,d=3) => (v>0?"+":v<0?"−":"")+Math.abs(v).toFixed(d);
  const pp = (num,den,d=3) => sign(100*num/den,d);
  const rate = (num,den,d=3) => (100*num/den).toFixed(d)+"%";
  const unit = () => T(" 个百分点"," pp");
  const arms = {
    live:["实时","Live"],peer:["同伴","Peer"],clock:["固定课表","Clock"],joint:["分箱 1104","Map 1104"]
  };
  const compare = {
    peer:["实时 × 同伴","Live vs peer"],clock:["实时 × 固定课表","Live vs clock"],
    joint:["089 × 1104 · SC","089 vs 1104 · SC"]
  };
  const scope = {both:["空行和并列","Empty and ties"],empty:["仅空行","Empty only"],tie:["仅并列","Ties only"]};
  const outcomes = {soft:["软着陆","Landed"],crash:["硬着陆","Crashed"],escape:["越界","Escaped"],timeout:["超时","Timed out"]};
  const mask = {empty:["空行","Empty"],strict:["唯一","Unique"],tie:["并列","Tie"]};
  const cases = {
    help:["实时独有","Live only"],harm:["同伴独有","Peer only"],recovered:["丢失又恢复","Recovery"],
    lost:["末段丢失","Lost by the end"],early:["6,000 步换序","Order switch at 6,000"],
    focus:["起点 (15, 1, 6)","Start (15, 1, 6)"],
    student_help:["实时组领先最多的学生","Largest student gain"],student_harm:["实时组落后最多的学生","Largest student loss"],
    split_help:["实时组领先最多的拆分","Largest split gain"],split_harm:["实时组落后最多的拆分","Largest split loss"],
    challenge:["SC 两种分箱","SC map comparison"],
    exception:["210 成功的反例","A false pass on 210"],
    suffix_exception:["210 保持的反例","A false hold on 210"],
    skipped_2:["每 4,000 步会漏看","Missed at 4k spacing"],
    skipped_5:["每 10,000 步会漏看","Missed at 10k spacing"]
  };
  const files = {
    "retention.json":["完整统计","All statistics"],
    curves:["总体与各桶曲线","Curves by bucket"],splits:["拆分与留一","Splits and omissions"],
    margins:["六个单序与交集","Six margins and intersection"],students:["学生对比","Student effects"],
    events:["丢失与恢复","Losses and recoveries"],attainment:["各事件的时点","Event times"],
    onsets:["配对首次与保持","Paired onsets"],mechanisms:["空行与并列","Empty rows and ties"],
    transitions:["从 6,000 到末帧","6,000 to the endpoint"],omissions:["移除相同物理起点","Coordinate omissions"],
    sparse:["稀疏起点检查","Sparse panels"],subsets:["顺序子集检查","Order subsets"],
    cases:["示例与地址","Examples and addresses"],sc:["SC 压力检查","SC challenge"]
  };
  function arm(key, sc=false) {
    return sc && key==="live"?T("分箱 089","Map 089"):T(...arms[key]);
  }
  function label(map, key) { return map[key]?T(...map[key]):String(key); }
  function options(id, rows, selected) {
    const node=$(id), s=String(selected);
    node.replaceChildren(...rows.map(([v,t])=>new Option(t,String(v))));
    node.value=s;
    if(node.value!==s)throw new Error("unavailable option "+id);
  }
  function press(elem, active) { elem.setAttribute("aria-pressed",String(active)); }
  function language(lang) {
    if (lang) locale=lang;
    document.documentElement.lang=T("zh-CN","en");
    document.title="AutoCurriculum · "+T("六序着陆与保持","Six-order landings and retention");
    document.querySelectorAll("[data-en]").forEach(el=>{
      if(!el.hasAttribute("data-zh"))el.dataset.zh=el.textContent;
      el.textContent=T(el.dataset.zh,el.dataset.en);
    });
    $("language").textContent=T("English","中文");
    $("language").lang=T("en","zh-CN");
    const aria={
      nav:["研究导航","Study navigation"],more:["更多示例","More examples"],frame:["训练检查点","Training checkpoint"],
      "prev-frame":["上一个检查点","Previous checkpoint"],"next-frame":["下一个检查点","Next checkpoint"],
      "chart-frame":["曲线检查点","Plot checkpoint"],prev:["上一步","Previous flight tick"],
      next:["下一步","Next flight tick"],tick:["飞行动作","Flight tick"],
      flight:["两段逐步着陆轨迹","Two landing paths, tick by tick"],
      "step-list":["两条动作记录","Actions of both flights"]
    };
    for (const [id,pair] of Object.entries(aria)) $(id).setAttribute("aria-label",T(...pair));
    $("instructions").innerHTML=[
      T("每个格子都从同一初态起飞，检查点相隔 2,000 个训练步。k 表示千，帧 0 是未训练策略。选择学生时两臂共享同一个种子。桶内起点编号从 0 开始。","Each cell starts at the same coordinates. Checkpoints are 2,000 training steps apart. k means thousand and frame 0 precedes training. Both arms share the same student seed. Start indices within a bucket begin at 0."),
      T("每一行把 0、1、2 三种推力按固定优先级排好。遇到空行，取排在最前的可用推力。遇到并列，取排在最前的合法最优推力。唯一最优动作必须执行。只改变一种情况时，另一种仍用 012。每次动作后都按新状态查表。","Each row orders thrust levels 0, 1 and 2 for an entire flight. An empty row uses the first affordable action. A tie uses the first legal maximizer. A unique best action is mandatory. In a single-scope check the other choice stays at 012. Every action triggers a new lookup at the reached state."),
      T("全成 J 要求同一列六次都成功。保持 S 要求从该列到末列的 J 都为 1。最后一次丢失是 J 从 1 降到 0 的最后一个检查点。末列失败意味着从未达到持续到最后的条件，仍然计入分母。","J requires all six landings in a column. S requires J in that column and every later column. Last loss is the last checkpoint where J fell from 1 to 0. A final miss means sustained success was unattained. These cases stay in the denominator."),
      T("在回放中，可比较两臂使用同一顺序，或在选中的一臂比较 012 和选定顺序。飞行计步从 1 开始。第一次分歧指选择的推力不同，即使最终结果相同。高、速、燃、推依次表示高度、竖直速度、剩余燃料和刚用的推力。","Compare two arms under one order or compare 012 with the chosen order in one arm. Flight ticks start at 1. The first divergence marks unequal actions, even if both flights land. H, V, F and A give height, vertical velocity, remaining fuel and thrust just applied."),
      T("每步扣除推力消耗，速度加推力减 1，再以新速度更新高度。触地时速度至少为 −1 即软着陆。先判触地，再判高度超过 40，最后检查是否已用完 24 步。","At each tick, pay for thrust, add thrust minus one to velocity, then add the updated velocity to height. Contact at velocity −1 or higher is a soft landing. Ground contact precedes the ceiling check above 40 and the 24-tick timeout."),
    ].map(p=>"<p>"+p+"</p>").join("");
    return locale;
  }
  return Object.freeze({$,T,n,tick,steps,time,sign,pp,rate,unit,arm,compare,scope,outcomes,mask,cases,files,
                        label,options,press,language,lang:()=>locale});
})();

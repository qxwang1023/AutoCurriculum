
function pickTurn(direction){
  const [left,right]=practiceMethods();
  const winner=direction==="gain"?"1":"0";
  let best=null;
  for(const [i,split] of splitNames("SH").entries()){
    const group=D.replay.SH.roster[split];
    for(const [j] of group.seeds.entries()){
      if(best&&j>0)break;
      for(const [k] of group.starts.entries()){
        const a=readTrace("SH",split,j,k,left,20), b=readTrace("SH",split,j,k,right,20);
        if(a[0]===winner&&a[0]!==b[0]){
          best={block:i,member:j,origin:k};
          break;
        }
      }
      if(best)break;
    }
    if(best?.member===0)break;
  }
  requireRecord(best);
  Object.assign(S,best,{panel:"SH",left,right,frame:20,tick:0,preset:null});
  showReplay(false);
  $("flight").scrollIntoView();
  $("play").focus({preventScroll:true});
}
function renderContribution(){
  const r=trainingStudy().diagnostics.comparisons[S.practice];
  const total=trainingStudy().diagnostics.simultaneous[practiceMethods()[0]];
  const head=txt("成绩差来自哪些题？","Where did the gap come from?");
  const timing=txt(
    `学习面积的差值中，前 8,000 步贡献 ${gain(r.early,4)} 个百分点，后 32,000 步贡献 ${gain(r.late,4)} 个百分点。36 组中有 ${r.simultaneous} 组的学习面积和末次成绩同时为正，${r.matched_simultaneous} 组还通过了单组匹配。`,
    `The first 8,000 steps contributed ${gain(r.early,4)} pp to the area difference. The remaining 32,000 contributed ${gain(r.late,4)} pp. Of 36 splits, ${r.simultaneous} improved in both area and end. Of these, ${r.matched_simultaneous} also passed the practice checks.`);
  const prefix=r.before_recycling;
  const earlier=prefix?txt(
    `保留全体学生，在任何同伴课表开始循环前的最后一个共同检查点 ${number(prefix.at)} 步，平均差为 ${gain(prefix.delta,4)} 个百分点，正、平、负拆分 ${prefix.positive} / ${prefix.tied} / ${prefix.negative}。`,
    `At ${number(prefix.at)} steps, the last shared checkpoint before any recycling, all students give a mean difference of ${gain(prefix.delta,4)} pp. Split signs are ${prefix.positive} / ${prefix.tied} / ${prefix.negative}.`):"";
  const paired=total&&prefix?txt(
    `同时比较固定课表和同伴课表，${total.all_positive.length} 组在四项指标上同为正，${total.matched_positive.length} 组还同时通过两份匹配。`,
    `Against both controls, ${total.all_positive.length} splits were positive on all four measures. Of those, ${total.matched_positive.length} passed both practice checks.`):"";
  const headings=[txt("桶","Bucket"),txt("同题对照","Pairs"),txt("只 A 着陆","Only A lands"),
    txt("只 B 着陆","Only B lands"),txt("末次贡献","End contribution"),txt("首步唯一且成功贡献","Firm contribution")];
  const lines=r.buckets.map((b,i)=>["B"+(i+1),number(b.n),b.gain,b.loss,gain(b.contribution,4)+" "+pp(),gain(b.firm_contribution,4)+" "+pp()]);
  const turning=txt("B5 第一次选出不同推力","First different thrust in B5");
  const h2=[txt("结果","Outcome"),txt("次数","Flights"),txt("首步就不同","At launch"),txt("立刻不可挽回","Immediate error"),
    txt("双方均唯一","Both unique"),txt("其中立刻不可挽回","Unique and immediate"),txt("两道重点题","Focus launches")];
  const turns=["gain","loss"].map((k,j)=>{
    const t=r.turns[k];
    const title=j?txt("只 B 着陆","Only B lands"):txt("只 A 着陆","Only A lands");
    const control=t.n?`<button type="button" class="textButton" data-turn="${k}" aria-label="${txt("回放","Replay")} · ${title}">${title} ↑</button>`:title;
    return [control,t.n,t.launch,t.immediate,t.both_strict,t.strict_immediate,t.focus];
  });
  const help=txt("按同一拆分、学生和起点配对。把各桶贡献相加得到总差。只看 B5 一胜一负的记录，若落败一方还有别的补救办法，那么动作分歧并没有立即导致失败。可点行名回放，优先选有完整时间线的第一例。以上均为描述性检查。",
    "Students are paired by split, seed and launch. Bucket contributions add up to the total difference. If a later recovery was still possible the first different thrust was not yet fatal. Select a row label to replay the first example, preferring a full timeline. These checks are descriptive.");
  const open=$("contribution").querySelector("details")?.open;
  html("contribution",`<details ${open?"open":""}><summary>${head}</summary>
    <p class="sectionText">${timing} ${earlier} ${paired}</p>${tableWrap(headings,lines,head)}
    <h4>${turning}</h4>${tableWrap(h2,turns,turning)}<p class="quiet sectionText">${help}</p></details>`);
  $("contribution").querySelectorAll("[data-turn]").forEach(el=>el.onclick=()=>pickTurn(el.dataset.turn));
}

function cellInk(rgb){
  const linear=rgb.map(v=>v<=10?v/3294.6:((v/255+.055)/1.055)**2.4);
  const lightness=linear[0]*.2126+linear[1]*.7152+linear[2]*.0722;
  return lightness>.179?"#000":"#fff";
}
function pairedCurve(markup,delta,x,y,left,right,top,bottom){
  const z=y(0);
  const line=delta.map((v,i)=>(i?"L":"M")+x(i)+" "+y(v)).join(" ");
  const pos=txt("正数对 A 有利","Positive favors A");
  markup.push(`<path d="M${left} ${z}H${right}" stroke="#456074" stroke-width="1.4"/>
    <path d="M${x(4)} ${top}V${bottom}" stroke="#7696ad" stroke-dasharray="2 3"/>
    <text x="${x(4)}" y="14" text-anchor="middle">8k</text>
    <text x="${right}" y="14" text-anchor="end">${pos}</text>
    <path d="${line} L${right} ${z}H${left}Z" fill="#e3eef4" opacity=".6"/>
    <path d="${line}" stroke="#294e68" stroke-width="2.2" fill="none" stroke-linejoin="round"/>`);
  delta.forEach((value,j)=>{
    const color=value>0?"#006b60":value<0?"#ac4819":"#456074";
    const tooltip=number(j*2000)+" · "+gain(value,5)+" "+pp();
    markup.push(`<circle r="${j===S.ind?6:3}" cx="${x(j)}" cy="${y(value)}" fill="${color}" stroke="white">
      <title>${tooltip}</title></circle>`);
  });
}

function explainShares(){
  const study=trainingStudy();
  const rows=study.diagnostics.comparisons[S.practice].buckets;
  const [a,b]=practiceMethods();
  const gap=study.match[S.practice].step.max_gap;
  const i=rows.findIndex(x=>Math.abs(Math.abs(x.step_gap)-gap)<2e-13);
  requireRecord(i>=0);
  const r=rows[i];
  const label=txt("选题比例与飞行长度","Lesson mix and flight length");
  const header=txt("全程步数占比之差 · A 减 B","Full-course step share · A minus B");
  const hint=txt(
    `按实际步数看，B${i+1} 的占比相差最大。选题比例贡献 ${gain(r.draw_contribution,4)}，相对飞行长度贡献 ${gain(r.length_contribution,4)}，合计 ${gain(r.step_gap,4)} 个百分点。`,
    `B${i+1} has the largest paid gap. The lesson mix contributes ${gain(r.draw_contribution,4)} pp and relative flight length contributes ${gain(r.length_contribution,4)} pp, for a total of ${gain(r.step_gap,4)} pp.`);
  const heads=[txt("桶","Bucket"),"A · "+txt("步数占比","Step share"),"B · "+txt("步数占比","Step share"),
    txt("比例贡献","Lesson mix"),txt("长度贡献","Length"),txt("合计","Total")];
  const body=rows.map((x,j)=>{
    requireRecord(Math.abs(x.step_gap-x.draw_contribution-x.length_contribution)<2e-13);
    return ["B"+(j+1),pct(study.table[a].step_share[j],4),pct(study.table[b].step_share[j],4),
      ...[x.draw_contribution,x.length_contribution,x.step_gap].map(v=>gain(v,4)+" "+pp())];
  });
  const note=txt("每人每桶的步数占比等于选题占比乘以相对飞行长度。相对飞行长度是该桶每题耗费的步数除以这名学生每题的平均步数。先换比例和先换长度的两种算法取平均，再跨学生取平均。这里只解释份额怎样形成，不能据此判断哪个因素改变了着陆成绩。",
    "Step share is the fraction of lessons in the bucket times its mean steps per lesson relative to the student's overall mean. Change each factor first and last, average the two orders, then average students. This explains practice shares. It does not show which factor affected landings.");
  html("composition",`<h4>${header}</h4>${tableWrap(heads,body,label)}<p class="minor">${note}</p>`);
  return hint;
}

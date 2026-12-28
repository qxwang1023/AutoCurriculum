/* Aggregate figures always use the full registered SH panel. Case filters never change them. */
"use strict";
globalThis.RetentionResults = (()=>{
  const {$,T,n,pp,rate,unit,steps,time,arm,press,label,files}=globalThis.RetentionLocale;
  const F=globalThis.OrdersFlight;
  const gap=(q,d=6)=>pp(q.delta,q.denominator,d);
  const count=(v)=>v.map(n).join(" / ");
  const table=(labels,rows)=>'<div class="scroll" tabindex="0"><table><thead><tr>'+
    labels.map(t=>"<th>"+t+"</th>").join("")+"</tr></thead><tbody>"+
    rows.map(r=>"<tr>"+r.map(v=>"<td>"+v+"</td>").join("")+"</tr>").join("")+"</tbody></table></div>";
  const paragraph=t=>"<p>"+t+"</p>";
  const card=(heading,body)=>'<section class="finding"><h3>'+heading+"</h3>"+body+"</section>";
  const stat=(title,main,caption)=>'<div class="stat"><span>'+title+'</span><b>'+main+'</b><small>'+caption+'</small></div>';
  const launch=(d,key,caption)=>d.examples[key]?'<button data-case="'+key+'">'+caption+' ↗</button>':"";
  function header(q){
    const p=q.primary;
    const delta=gap(p,6)+unit();
    const msg=T("SH 40,000 步，六序全成率差（实时减同伴）","SH at 40,000 steps · All-six gap, live minus peer ");
    $("summary").innerHTML=msg+"<strong>"+delta+"</strong> · "+T("36 个拆分中 "+p.signs[0]+" 胜。","Positive in "+p.signs[0]+" of 36 splits.");
    $("scope-note").textContent=T("36 个拆分，每拆分 20 名配对学生，每人 355 个起点。先在同一人同一起点上检查六序，再平分五桶的权重。以下统计不随上面的示例切换。",
      "36 splits, each with 20 matched students and 355 starts per student. Check all six on the same launch first, then average the five buckets equally. The selected example never changes the estimates below.");
    const band=p.interval.map(x=>pp(x,p.denominator,6)).join(", ");
    $("stats").innerHTML=stat(T("末帧六序全成率","Final all-six rate"),rate(p.a,p.denominator,6),
        T("同伴 ","Peer ")+rate(p.b,p.denominator,6))+
      stat(T("实时减同伴 · 百分点","Live minus peer · pp"),gap(p,6),"95% ["+band+"]")+
      stat(T("拆分胜 / 平 / 负","Split wins / ties / losses"),count(p.signs),
        T("要求至少 "+p.threshold+" 胜，区间下界大于零，练习量匹配","At least "+p.threshold+" wins, positive lower bound and practice match required"));
    const s=q.areas.S;
    const a=gap(s,6)+unit(), limits=q.bootstrap.area_S.map(x=>pp(x,s.denominator,6)).join(", ");
    $("area-copy").textContent=T("保持曲线按等间隔梯形求面积，再除以时间跨度。实时减同伴为 "+a+"，描述性 95% 区间 ["+limits+"]。末帧失败者的面积记为 0。时间曲线均为探索性，两个存档之间没有观测。",
      "The normalized area under sustained coverage uses equal-width trapezoids. Live minus peer is "+a+" with descriptive 95% interval ["+limits+"]. Final failures contribute zero area. Curves are exploratory and the gaps between checkpoints are unobserved.");
  }
  function interpretation(q,d) {
    const den=q.denominator, p=q.primary, t=q.curves[3];
    const totals=q.unweighted_counts.J, both=d.common_timing;
    const groups=d.final_groups, div=q.areas.S.denominator;
    const signed=T("差 · 百分点","Gap · pp"), wt=T("胜 / 平 / 负","W / T / L");
    const rows=q.old_endpoint.map(x=>[x.order,pp(x.delta,den,6),count(x.signs)]);
    rows.push([T("六序全成","All six"),gap(p),count(p.signs)]);
    const only=q.margins.at(-1), least=F.ORDERS[only.deltas.indexOf(only.min_paired)];
    const lookup=d.subsets.common.find(x=>x.scope==="both" && x.metric==="J" && x.panel==="SH_pair_end");
    const allTimes=d.subsets.common.find(x=>x.scope==="both" && x.metric==="J" && x.panel==="SH_pair");
    const orderCheck=lookup.extra_210===0
      ?T("末帧只看 210 恰好逐位置一致。","At the endpoint, 210 alone happens to match every position.")
      :T("末帧只看 210 会多算 "+n(lookup.extra_210)+" 个成功位置。","210 alone adds "+n(lookup.extra_210)+" false successes across arms at the endpoint.");
    const margin=table([T("顺序","Order"),signed,wt],rows)+paragraph(
      T("最小单序差出现在 "+least+"。"+orderCheck+" 合并两臂 21 帧，有 "+n(allTimes.extra_210)+" 次 210 成功但六序未全成。单臂交集不超过任一列，两臂之差没有同样的上界。",
        "The smallest single-order gap is "+least+". "+orderCheck+" Across both arms and 21 checkpoints, 210 passed without all six on "+n(allTimes.extra_210)+" occasions. The marginal upper bound applies within each arm."))+
      launch(d,"exception",T("检查 210 的例外","Check a 210 exception"));
    const timing=table([T("末帧分组","Final group"),T("位置数","Slots"),T("面积贡献 · 百分点","Area · pp")],
      [["both",T("均成功","Both")],["live_only",T("仅实时","Live only")],["peer_only",T("仅同伴","Peer only")],
       ["neither",T("均失败","Neither")]].map(([k,name])=>[name,n(groups[k][0]),pp(groups[k][2],div,6)]))+
      paragraph(T("双方末帧都成功的 "+n(totals.both)+" 个位置中，实时更早保持的有 "+n(both.live[0])+" 个，晚于同伴的有 "+n(both.peer[0])+" 个，其余同帧达到。贡献使用原全体分母。位置数未加权。",
        "Among "+n(totals.both)+" shared final successes, live first held earlier on "+n(both.live[0])+" and later on "+n(both.peer[0])+". Others tied. Contributions keep the full denominator. Slot counts are unweighted."));
    const parts=d.timing.contrasts.peer;
    const coarse=table([T("间隔","Spacing"),arm("live"),arm("peer"),T("面积差 · 百分点","Area gap · pp")],
      d.grid.map(r=>[n(r.steps[1]),n(r.arms.live.slots),n(r.arms.peer.slots),
        pp(r.delta.coarse,r.area_denominator,5)]))+
      paragraph(T("中间两列为至少一次被误判为保持的位置数。只取更稀的存档会漏看失败。面积差还受梯形宽度影响。最密的 2,000 步存档也无法确定相邻两帧之间的状态。",
        "The middle columns count positions with at least one false hold on a coarser grid. The area gap also depends on trapezoid width. Even at 2,000-step spacing, behavior between checkpoints is unknown."))+
      launch(d,"skipped_2",T("看被跳过的失败","Replay a skipped failure"));
    const components=table([T("有符号贡献","Contribution"),"0–6k","6k–40k",T("总计","Total")],
      [T("已成功过","Ever passed"),T("扣去当下丢失","Less current loss"),
       T("扣去此后丢失","Less future loss"),T("保持面积","Held area")].map((name,j)=>
        [name,...["early","late","full"].map(k=>pp(parts[k][j],div,5))]))+
      paragraph(T("按百分点计。先统计到该帧为止成功过的位置，再减去目前失败的位置，以及现在成功但以后还会失败的位置。两段都按全时段归一，6,000 步在两段各分一半。",
        "In pp. From positions that have passed at least once, subtract current failures and current successes with a future loss. The two periods use the full time span as denominator and share the 6,000-step boundary equally."));
    const support=table([T("检查","Check"),T("结果","Result")],[
      [T("练习量匹配","Practice match"),q.practice["live-peer"].matched_splits+"/36"],
      [T("区间下界 · 百分点","Lower bound · pp"),pp(p.interval[0],den,6)],
      [T("胜数 / 门槛","Wins / required"),p.signs[0]+" / "+p.threshold]])+
      paragraph(T("主指标只看末帧 J。每次有放回抽取 36 个完整拆分，重复 64,000 次，取双侧百分位区间。胜平负按未舍入的整数计算。胜数刚好达标，保留原设置下的 1127 × 089 推荐。部分学生表现更差。",
        "Only final J is primary. Each of 64,000 draws samples 36 whole splits with replacement. The interval uses percentiles. Exact signs give just enough wins. Keep 1127 on 089 in the original setting. Some students did worse."));
    const events=table([T("事件","Event"),arm("live"),arm("peer"),arm("clock")],
      [["never",T("从未全成","Never passed")],["lost",T("曾丢失","Ever lost")],
       ["recovered",T("曾恢复","Ever recovered")],["lost_again",T("恢复后再失","Lost again")],
       ["unattained",T("保持未达到","No final hold")]].map(([key,name])=>
       [name,...q.arms.map(k=>n(q.events[k][key].total))]))+
      paragraph(T("每臂 255,600 个学生与起点的配对位置。一个位置可以经历多种事件。重复丢失在同一行只计一次。",
        "Each arm has 255,600 student–start slots. A slot can have several events. Each row counts that slot at most once."))+
      launch(d,"recovered",T("重放一次恢复","Replay a recovery"));
    const early=table([T("统计量","Quantity"),"6,000","40,000"],
      [["012",...q.mechanisms.map(x=>pp(x.original,den,6))],
       ["210",...[3,20].map(t=>pp(q.margins[t].deltas[F.ORDERS.indexOf("210")],den,6))],
       [T("仅空行 J","Empty J"),...q.mechanisms.map(x=>pp(x.single.empty.delta,den,6))],
       [T("仅并列 J","Ties J"),...q.mechanisms.map(x=>pp(x.single.tie.delta,den,6))],
       [T("两种都改 J","Both J"),gap(t.J),gap(p)],
       [T("交互项","Interaction"),...q.mechanisms.map(x=>pp(x.interaction,den,6))],
       [T("保持 S","Held S"),gap(t.S),gap(p)]])+
      paragraph(T("单位是百分点。6,000 步时从 012 换到 210，差值由负转正。交互项等于两种都改，减去两种单独改变，再加回 012。它描述选择规则的组合，无法分离训练的因果机制。",
        "At 6,000 steps the gap in pp crosses zero between 012 and 210. Interaction equals both changes minus each separate change plus 012. It describes choice rules along a path and does not identify a cause of learning."))+
      launch(d,"early",T("看 6,000 步","Go to 6,000"));
    const bucket=table([T("桶 · 起点数","Bucket · starts"),"J 6k","J 40k",T("保持面积","S area")],
      d.bucket_series.map(r=>["B"+r.bucket+" · "+r.width,gap(r.curves[3].J,4),gap(r.curves[20].J,4),gap(r.areas.S,4)]))+
      paragraph(T("表内为实时减同伴的百分点差。改与固定课表比较，末帧 J 的差为 "+gap(q.curves[20].clock_J)+"，保持面积差为 "+gap(q.areas.clock_S)+"。练习量匹配的拆分有 "+q.practice["live-clock"].matched_splits+"/36。",
        "Live minus peer in pp. Against the fixed clock, final J differs by "+gap(q.curves[20].clock_J)+" and S area by "+gap(q.areas.clock_S)+". Practice matched on "+q.practice["live-clock"].matched_splits+" of 36 splits."));
    const s=d.influence, bad=s.splits.negative, person=s.students.negative;
    const harm=table([T("单位","Unit"),wt,T("落后最多","Worst")],[
      [T("拆分","Split"),count(s.splits.signs),bad.first],
      [T("学生","Student"),count(s.students.signs),person.first.join(" · ")]])+
      paragraph(T("355 个起点全部通过的学生，实时有 "+s.perfect.live+"/720，同伴有 "+s.perfect.peer+"/720。实时组落后最多的一名学生占全部学生负差绝对值之和的 "+rate(person.extreme,person.mass,2)+"。拆分 "+bad.first+" 的差为 "+pp(-bad.extreme,den/36,6)+unit()+"。",
        "All 355 starts pass for "+s.perfect.live+"/720 live and "+s.perfect.peer+"/720 peer students. One student accounts for "+rate(person.extreme,person.mass,2)+" of gross student losses. The largest adverse split gap was "+pp(-bad.extreme,den/36,6)+unit()+" in "+bad.first+"."))+
      launch(d,"split_harm",T("查看该拆分","Open this split"))+" "+launch(d,"student_harm",T("查看该学生","Open this student"));
    const focus=d.omit.focus;
    const sparse=table([T("每桶抽取","Per bucket"),T("范围 · 百分点","Range · pp"),T("正 / 零 / 负","＋ / 0 / −")],
      d.sparse.map(r=>[r.width,pp(r.low,r.denominator)+" … "+pp(r.high,r.denominator),count(r.signs)]))+
      paragraph(T("每种宽度共 256 次，双方和学生共享子集。将 (15, 1, 6) 在 "+focus.copies+" 个拆分中的所有重复位置一并移除，桶内重新归一，末帧差为 "+pp(...focus.final.gap,6)+unit()+"，"+count(focus.final.signs)+"。这些检查不改变主比较。",
        "256 draws per width, shared by arms and students. Remove (15, 1, 6) in all "+focus.copies+" splits where it occurs and reweight its bucket. The final gap becomes "+pp(...focus.final.gap,6)+unit()+", "+count(focus.final.signs)+". The primary comparison remains fixed."))+
      launch(d,"focus",T("查看该坐标","Inspect that coordinate"));
    const sc=q.sc.curves.at(-1);
    const stress=table([T("同人全成","All six"),"089","1104"],[["14","(14, −4, 8)"],["15","(15, −4, 8)"],["both",T("两个起点","Both starts")]]
      .map(([k,c])=>[c,sc["live_"+k]+"/96",sc["joint_"+k]+"/96"]))+
      paragraph(T("SC 只比较两种燃料分箱下的 1127。16 个拆分，每拆分 6 人，每人两个指定起点。未合入 SH。两组重放都复用原有合成数据，没有独立新样本。",
        "SC compares 1127 under two fuel maps on 16 splits with six students and two specified launches each. It remains separate from SH. Both studies reuse frozen synthetic observations and contain no new independent sample."))+
      launch(d,"challenge",T("切换至 SC","Open SC"));
    const toy=table([T("起点","Start"),...F.ORDERS],[["(1, 0, 2)",1,1,1,1,0,0],["(1, −1, 2)",0,0,1,1,1,1]])+
      paragraph(T("手算例，未纳入实验。让一张全空策略表处理这两个起点，每种顺序至少有一半成功，却没有一行六次都成功。以 210 为例，第一行用尽燃料后以 −2 触地，第二行先刹住，再以 −1 软着陆。",
        "A toy example outside the study. An empty table lands on at least half of these starts in every column, but neither row passes all six. Under 210 the first runs out of fuel and hits at −2. The second brakes first and lands at −1."));
    $("interpretation").innerHTML=[
      [T("主指标的三个条件","Three primary criteria"),support],
      [T("单序与逐位置交集","Individual orders and intersection"),margin],
      [T("更早保持，还是末帧多赢？","Earlier hold or more final successes?"),timing],
      [T("先学会与后来丢失","First passage and subsequent losses"),components],
      [T("首次成功之后","After first success"),events],[T("早期与末帧的选择规则","Early and final choice rules"),early],
      [T("难度桶与固定课表","Buckets and the fixed clock"),bucket],[T("实时组在哪些地方落后？","Where did live do worse?"),harm],
      [T("移除和抽稀起点","Omissions and sparse starts"),sparse],[T("若少看几个检查点","Observing fewer checkpoints"),coarse],
      [T("单独的 SC 检查","Separate SC check"),stress],[T("为何不能直接取最小值","Why the minimum can mislead"),toy]
    ].map(([h,v])=>card(h,v)).join("");
  }
  function plot(q) {
    let frame=3, rates=false;
    function draw() {
      const W=Math.max(245,Math.floor($("trend").clientWidth)), H=W<480?215:252;
      const xmax=W-19, xmin=47, ymax=H-27, ymin=14;
      const series=(rates?
        [["J","a","#07695f",false],["J","b","#ad4026",false],["S","a","#07695f",true],["S","b","#ad4026",true]]:
        [["J","delta","#17639d",false],["S","delta","#007364",true]]
      ).map(([key,field,color,dashed])=>({color,dashed,
        name:(rates?arm(field==="a"?"live":"peer")+" ":"")+(key==="J"?T("全成 J","All J"):T("保持 S","Held S")),
        values:q.curves.map(row=>100*row[key][field]/row[key].denominator)}));
      const values=series.flatMap(item=>item.values);
      const low=rates?0:Math.min(0,...values), high=rates?100:Math.max(0,...values);
      const span=high-low||1, bottom=rates?0:low-span*.07, top=rates?100:high+span*.07;
      const X=t=>xmin+(xmax-xmin)*t/20, Y=v=>ymax-(ymax-ymin)*(v-bottom)/(top-bottom);
      let svg='<svg role="img" aria-label="'+T("21 个检查点的曲线","Curves at 21 checkpoints")+
        '" viewBox="0 0 '+W+" "+H+'" xmlns="http://www.w3.org/2000/svg">';
      for(let i=0;i<=4;i++){
        const v=low+span*i/4, y=Y(v);
        svg+='<path stroke="#dbe4ea" d="M'+xmin+" "+y+"H"+xmax+'"/><text fill="#456075" '+
          'font-size="12" x="'+(xmin-7)+'" y="'+(y+4)+'" text-anchor="end">'+v.toFixed(rates?0:2)+'</text>';
      }
      if(!rates && low<0)svg+='<path stroke="#74899b" stroke-dasharray="3 4" d="M'+xmin+" "+Y(0)+"H"+xmax+'"/>';
      for(let t=0;t<=20;t+=5){
        svg+='<text fill="#456075" text-anchor="middle" font-size="12" x="'+X(t)+'" y="'+(H-6)+'">'+time(t)+'</text>';
      }
      svg+='<path stroke="#705311" stroke-dasharray="3 3" d="M'+X(frame)+" "+ymin+"V"+ymax+'"/>';
      for(const line of series){
        const points=line.values.map((v,t)=>X(t)+","+Y(v)).join(" ");
        svg+='<polyline points="'+points+'" fill="none" stroke="'+line.color+'" stroke-width="2.5" '+
          (line.dashed?'stroke-dasharray="5 4"':'')+'/>';
        for(let t=0;t<=20;t++){
          svg+='<circle fill="'+line.color+'" stroke="white" stroke-width="1" cx="'+X(t)+'" cy="'+Y(line.values[t])+
            '" r="'+(t===frame?5:2.3)+'"/>';
        }
      }
      $("trend").innerHTML=svg+"</svg>";
      $("trend-data").innerHTML="<b>"+steps(frame)+T(" 步"," steps")+"</b>"+series.map(line=>
        '<span><i style="border-color:'+line.color+(line.dashed?';border-top-style:dashed':'')+'"></i>'+line.name+
        " "+(rates?line.values[frame].toFixed(4)+"%":pp(line.values[frame],100,6)+unit())+"</span>").join("");
      $("chart-frame").value=frame;
      $("chart-frame").setAttribute("aria-valuetext",$("trend-data").textContent);
      press($("trend-gap"),!rates);press($("trend-rate"),rates);
      $("trend").onclick=e=>{
        const x=e.clientX-$("trend").getBoundingClientRect().left;
        frame=Math.max(0,Math.min(20,Math.round(20*(x-xmin)/(xmax-xmin))));draw();
      };
    }
    $("chart-frame").oninput=e=>{frame=Number(e.target.value);draw();};
    $("trend-gap").onclick=()=>{rates=false;draw();};
    $("trend-rate").onclick=()=>{rates=true;draw();};
    new ResizeObserver(draw).observe($("trend"));
    return draw;
  }
  function downloads(data,list) {
    $("download-guide").textContent=T("所有内容已嵌入本页。文件下载前会核对 SHA-256。CSV 保留原始整数与分母，JSON 收录推断、子集、反例及自助抽样索引摘要。",
      "Embedded files are verified by SHA-256 before download. CSVs retain integer numerators and denominators. The JSON includes inference, order subsets, examples and a digest of the bootstrap indices.");
    $("files").replaceChildren(...Object.keys(files).map(key=>{
      const name=key.endsWith(".json")?key:"retention_"+key+".csv";
      const button=document.createElement("button");
      button.dataset.download=name;
      button.innerHTML="<span>"+label(files,key)+"</span><b>↓</b><code>"+name+"</code><small>"+
        n(Math.ceil(list[name].bytes/1024))+" KiB</small>";
      return button;
    }));
    $("digests").innerHTML=T("逐位置结果流的 SHA-256","SHA-256 of the ordered outcomes")+"<br><code>"+
      data.summary.evidence.masks+"</code>";
  }
  return Object.freeze({header,interpretation,plot,downloads});
})();

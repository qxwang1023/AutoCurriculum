/* Observation grid and the two physically simulated flights under the selected comparison. */
"use strict";
globalThis.RetentionView = (() => {
  const M=globalThis.RetentionModel, F=globalThis.OrdersFlight, Scene=globalThis.OrdersScene;
  const L=globalThis.RetentionLocale;
  const {$,T,n,steps,time,arm,label,press,options}=L;
  const codes=M.ORDERS;
  const rows=[...codes,"J","S"];
  const title=k=>k==="J"?T("全成","All"):k==="S"?T("保持","Held"):k;
  function filters(book, report, s) {
    const panel=book.partitions[s.split];
    options("comparison",Object.keys(L.compare).map(k=>[k,label(L.compare,k)]),s.vs);
    options("split",Object.keys(book.partitions).filter(k=>k.slice(0,2)===s.split.slice(0,2)).map(k=>[k,k]),s.split);
    options("seed",panel.seeds.map(seed=>[seed,seed]),s.seed);
    const buckets=[...new Set(panel.starts.map(r=>r[0]))];
    options("bucket",buckets.map(k=>[k,"B"+k+" · "+panel.starts.filter(r=>r[0]===k).length]),s.b);
    $("bucket").disabled=buckets.length===1;
    const starts=panel.starts.filter(r=>r[0]===s.b);
    options("start",starts.map(([,i,h,v,f])=>[i,"#"+i+"   ( "+[h,v,f].join(", ")+" )"]),s.i);
    options("scope",["both","empty","tie"].map(key=>[key,label(L.scope,key)]),s.scope);
    options("order",codes.map(k=>[k,k]),s.order);
    const named=report.diagnostics.examples, seen=new Set();
    const current=M.fragment(s);
    const matches=k=>Boolean(named[k]) && M.fragment(M.normalize(book,named[k]))===current;
    document.querySelectorAll("[data-example]").forEach(button=>{
      const key=button.dataset.example;
      button.hidden=!named[key];
      seen.add(key);
      press(button,matches(key));
    });
    const extra=Object.keys(L.cases).filter(k=>named[k] && !seen.has(k));
    const match=[...seen].some(matches)?null:extra.find(matches);
    // Treat the select as a list of actions. Put the full case name outside its narrow field.
    options("more",[["",T("更多示例","More")],...extra.map(k=>[k,label(L.cases,k)])],"");
    $("more").title=T("更多示例","More examples");
    $("match-caption").hidden=!match;
    $("match-caption").textContent=match?T("示例 · ","Example · ")+label(L.cases,match):"";
    $("frame").value=s.frame;
    $("frame").setAttribute("aria-valuetext",steps(s.frame)+T(" 步"," steps"));
    $("step-label").textContent=steps(s.frame)+T(" 步"," steps");
    $("prev-frame").disabled=s.frame===0;
    $("next-frame").disabled=s.frame===20;
    $("address").textContent=[s.split,T("种子 ","Seed ")+s.seed,"B"+s.b+" #"+s.i,
      "("+s.start.join(", ")+")",steps(s.frame)+T(" 步"," steps"),label(L.scope,s.scope),s.order].join("  ·  ");
  }
  function marker(k, name, phase, tick, text, fallback) {
    const off=tick===null, info=off?fallback:time(tick);
    const description=name+" · "+text+" "+info+(off?"":" · "+steps(tick)+T(" 步"," steps"));
    return '<button class="mark-button" data-marker="'+k+'" data-phase="'+phase+'" data-frame="'+tick+'" '+
      'aria-label="'+description+'" '+(off?'disabled':'title="'+description+'"')+'>'+text+' <b>'+info+'</b></button>';
  }
  function grid(key, index, s, history) {
    const name=arm(key,s.vs==="joint"), hits=history.masks[s.frame].toString(2).replaceAll("0","").length;
    const focus=key===s.arm;
    let text='<div class="arm-head"><button class="who" data-focus="'+key+'" aria-pressed="'+focus+'">'+
      '<span class="tag '+(index?"b":"a")+'">'+(index?"B":"A")+'</span>'+name+' · '+hits+'/6</button>';
    text+=marker(key,name,"first",history.first,T("首次","First"),"—")+
      marker(key,name,"loss",history.last_loss,T("末次丢失","Last loss"),"—")+
      marker(key,name,"durable",history.durable,T("保持自","Held from"),T("未达到","none"))+'</div>';
    text+='<div class="grid" role="group" aria-label="'+name+'" aria-describedby="grid-help"><span class="axis"></span>';
    for(let t=0;t<21;t++){
      const show=t%5===0;
      text+='<span class="axis'+(t===20?' end':'')+(s.frame===t?' current':'')+
        '" aria-hidden="true"><span>'+(show?time(t):"")+'</span></span>';
    }
    for(const [i,code] of rows.entries()){
      const extra=i>5, active=code===s.order;
      text+='<span class="row-label'+(extra?' tail':'')+(active?' selected':'')+'">'+title(code)+'</span>';
      for(let t=0;t<21;t++){
        const hit=extra?history[code][t]:(history.masks[t]>>i)&1;
        const current=t===s.frame, selected=current && active && focus;
        const classes=["cell",hit?"hit":"miss",extra?"tail "+code.toLowerCase():"",
          current?"current":"",selected?"selected":""].join(" ");
        const hint=name+" · "+title(code)+" · "+steps(t)+T(" 步 · "," steps · ")+
          (extra?(hit?T("是","yes"):T("否","no")):(hit?T("成功","landed"):T("失败","failed")));
        text+='<button type="button" class="'+classes+'" data-key="'+key+'" data-row="'+i+
          '" data-frame="'+t+'" tabindex="'+(current && active?"0":"-1")+'" aria-label="'+hint+
          '" title="'+hint+'" aria-pressed="'+selected+'">'+(hit?"✓":code==="S"?"–":"×")+'</button>';
      }
    }
    return text+"</div>";
  }
  function enlargedColumn(result) {
    const s=result.selection, t=s.frame, stamp=steps(t)+T(" 步"," steps");
    $("column-title").textContent=T("放大选中列","Enlarge this checkpoint")+" · "+stamp;
    $("column-options").innerHTML=result.arms.map(key=>{
      const name=arm(key,s.vs==="joint"), h=result.series[key];
      const status=(h.J[t]?T("全成","All six"):T("未全成","Not all six"))+
        " · "+(h.S[t]?T("保持","Held"):T("未保持","Not held"));
      const buttons=codes.map((code,i)=>{
        const hit=(h.masks[t]>>i)&1;
        const description=[name,stamp,code,hit?T("成功","Landed"):T("失败","Failed")].join(" · ");
        return '<button type="button" class="'+(hit?"hit":"miss")+'" data-pick="'+key+'" data-code="'+code+
          '" aria-pressed="'+(s.arm===key && s.order===code)+'" aria-label="'+description+'">'+
          code+'<span aria-hidden="true">'+(hit?"✓":"×")+'</span></button>';
      });
      return '<div class="column-label"><b>'+name+'</b><span>'+status+'</span></div>'+
        '<div class="column-choices" role="group" aria-label="'+name+'">'+buttons.join("")+'</div>';
    }).join("");
  }
  function histories(result) {
    const s=result.selection, panel=s.vs==="joint";
    $("grids").innerHTML=result.arms.map((k,j)=>grid(k,j,s,result.series[k])).join("");
    enlargedColumn(result);
    const focused=result.series[s.arm];
    const general=T("全成要求六行都成功。保持要求从该列到末列一直全成。","All means six landings. Held means all six at every remaining checkpoint.");
    const status=focused.first_order===null
      ?T("六序动作相同。","All six take the same actions.")
      :T("六序首次出现不同推力在第 "+focused.first_order+" 步。","Orders first differ at tick "+focused.first_order+".");
    $("history-note").textContent=general+" "+arm(s.arm,panel)+" · "+status;
  }
  function keyboard(event, edit) {
    const el=event.target.closest(".cell");
    if(!el || event.altKey || event.ctrlKey || event.metaKey)return;
    let t=Number(el.dataset.frame), row=Number(el.dataset.row);
    switch(event.key){
      case "ArrowRight":t++;break;
      case "ArrowLeft":t--;break;
      case "ArrowUp":row--;break;
      case "ArrowDown":row++;break;
      case "Home":t=0;break;
      case "End":t=20;break;
      default:return;
    }
    event.preventDefault();
    if(t>=0 && t<=20 && row>=0 && row<rows.length)choose(el.dataset.key,t,row,edit,true);
  }
  function choose(key,t,i,edit,keyboard=false){
    const update={arm:key,frame:t};
    if(codes[i])update.order=codes[i];
    edit(update,keyboard?'.cell[data-key="'+key+'"][data-row="'+i+'"][data-frame="'+t+'"]':null);
  }
  function bindGrids(edit) {
    $("column-options").addEventListener("click",e=>{
      const button=e.target.closest("button[data-pick]");
      if(!button || button.disabled)return;
      const {pick,code}=button.dataset;
      edit({arm:pick,order:code},'[data-pick="'+pick+'"][data-code="'+code+'"]');
    });
    $("grids").addEventListener("keydown",e=>keyboard(e,edit));
    $("grids").addEventListener("click",e=>{
      const button=e.target.closest("button");
      if(!button || button.disabled)return;
      const d=button.dataset;
      if(d.focus)edit({arm:d.focus},'[data-focus="'+d.focus+'"]');
      else if(d.marker)edit({arm:d.marker,frame:Number(d.frame)},
        '[data-marker="'+d.marker+'"][data-phase="'+d.phase+'"]');
      else if(d.key)choose(d.key,Number(d.frame),Number(d.row),edit,e.detail===0);
    });
  }
  function pathTable(paths, titles, current, diff) {
    const labels=[T("动作","Tick"),T("轨迹","Path"),T("动作前 (高, 速, 燃)","Before (H, V, F)"),
      T("决策行","Policy row"),T("可选","Eligible"),T("推力","Thrust"),T("动作后","After")];
    let text="<table><thead><tr>"+labels.map(k=>"<th>"+k+"</th>").join("")+"</tr></thead><tbody>";
    for(let t=1;t<=Math.max(...paths.map(p=>p.moves.length));t++){
      for(let j=0;j<2;j++){
        const m=paths[j].moves[t-1];
        if(!m)continue;
        const cells=[t+(t===diff?" *":""),titles[j],m.state.join(", "),label(L.mask,F.kind(m.mask)),
          F.eligible(m.mask,m.state[2]).join(" "),m.action,m.after.join(", ")+(m.end?" · "+label(L.outcomes,m.end):"")];
        text+='<tr'+(t===current?' class="hot"':'')+'>'+cells.map(x=>"<td>"+x+"</td>").join("")+"</tr>";
      }
    }
    $("step-list").innerHTML=text+"</tbody></table>";
  }
  function player() {
    let result=null, within=false, paths=[], titles=[], diff=null, limit=0, current=0, timer=0;
    function playLabel() {
      $("play").textContent=timer?T("Ⅱ 暂停","Ⅱ Pause"):current===limit?T("↺ 重播","↺ Replay"):T("▶ 播放","▶ Play");
    }
    function pause() {
      clearInterval(timer);
      timer=0;
      Scene.settle();
      playLabel();
    }
    function draw(t, animate=false) {
      if(!result)return;
      current=Math.max(0,Math.min(t,limit));
      Scene.draw(paths,current,diff,T,animate);
      $("prev").disabled=current<=0;
      $("next").disabled=current>=limit;
      $("tick").value=current;
      $("tick-label").textContent=current+" / "+limit;
      $("tick").setAttribute("aria-valuetext",T("第 "+current+" 个动作，共 "+limit+" 个","Tick "+current+" of "+limit));
      const acts=paths.map((p,j)=>{
        const m=p.moves[current-1];
        return titles[j]+" "+(m?T("推力 ","thrust ")+m.action:current?label(L.outcomes,p.terminal):T("起飞","start"));
      });
      $("decision").textContent=acts.join("  ·  ");
      $("change").textContent=paths.map((p,j)=>{
        const m=p.moves[current-1];
        const detail=m?label(L.mask,F.kind(m.mask))+T("，可选 "," · eligible ")+
          F.eligible(m.mask,m.state[2]).join("/"):(current?label(L.outcomes,p.terminal):T("初态","initial state"));
        return (j?"B":"A")+" · "+detail;
      }).join("   /   ");
      if($("steps").open)pathTable(paths,titles,current,diff);
      playLabel();
    }
    function jump(t) { pause();draw(t); }
    function configure(data, mode=within, keep=false) {
      pause();
      result=data;
      within=mode;
      const s=result.selection, focus=arm(s.arm,s.vs==="joint");
      const selected=result.series[s.arm];
      paths=within?[selected.paths["012"],selected.paths[s.order]]:result.arms.map(k=>result.series[k].paths[s.order]);
      titles=within?["012",s.order]:result.arms.map(k=>arm(k,s.vs==="joint"));
      diff=within?selected.first_selected:result.first_between;
      limit=Math.max(...paths.map(p=>p.moves.length));
      $("tick").max=limit;
      $("across").textContent=(s.vs==="joint"?T("比较分箱","Maps"):T("比较两臂","Arms"))+" · "+s.order;
      $("within").textContent=focus+" · 012 / "+s.order;
      $("across").title=T("两边使用同一顺序","Use the same order for both sides");
      $("within").title=T("固定同一份策略，比较两种顺序","Keep one policy and compare two orders");
      press($("within"),within); press($("across"),!within);
      $("captions").innerHTML=paths.map((p,j)=>'<div><b>'+(j?"B":"A")+" · "+titles[j]+
        "</b><small>"+label(L.outcomes,p.terminal)+"</small></div>").join("");
      $("first").disabled=diff===null;
      $("first").textContent=diff===null?T("动作相同","Same actions"):
        T("首次分歧 · 第 "+diff+" 步","First difference · "+diff);
      $("flight").setAttribute("aria-label",titles.map((x,j)=>x+" "+label(L.outcomes,paths[j].terminal)).join(" / "));
      draw(keep?current:diff??0);
    }
    $("across").onclick=()=>configure(result,false);
    $("within").onclick=()=>configure(result,true);
    $("prev").onclick=()=>jump(current-1);
    $("next").onclick=()=>jump(current+1);
    $("tick").oninput=e=>jump(Number(e.target.value));
    $("first").onclick=()=>jump(diff);
    $("steps").ontoggle=()=>{if(result && $("steps").open)pathTable(paths,titles,current,diff);};
    $("play").onclick=()=>{
      if(!result)return;
      if(timer){pause();return;}
      if(current===limit)draw(0);
      const advance=()=>{
        draw(current+1,true);
        if(current>=limit){clearInterval(timer);timer=0;playLabel();}
      };
      timer=setInterval(advance,820);
      advance();
    };
    document.addEventListener("visibilitychange",()=>{if(document.hidden)pause();});
    new ResizeObserver(()=>{if(result)Scene.refresh();}).observe($("flight"));
    return {
      pause,configure,
      clear(){pause();result=null;paths=[];Scene.clear();$("step-list").replaceChildren();},
      current:()=>current
    };
  }
  return Object.freeze({filters,histories,bindGrids,player});
})();

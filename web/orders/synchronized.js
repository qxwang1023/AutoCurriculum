/* Post hoc controls have a separate selection from the fixed-order flight viewer. */
"use strict";
globalThis.OrdersSynchronized=(()=>{
  let selected=null,epoch=0,cached=null;
  const sign=x=>x>0?1:x<0?-1:0;
  const word=id=>[Math.floor(id/36),Math.floor(id/6)%6,id%6];
  const E=globalThis.OrdersFlight, orders=E.ORDERS;
  const check=ok=>{if(!ok)throw new Error("Invalid synchronized evidence");};

  function calculate(d,denominator){
    check(d.index.length===216 && d.columns.length>0 && d.columns.length<=216);
    const columns=d.columns.map(values=>{
      check(values.length===36 && values.every(Number.isSafeInteger));
      const n=values.reduce((a,b)=>a+b,0);
      check(Number.isSafeInteger(n) && Math.abs(n)<=denominator);
      const counts=[1,0,-1].map(s=>values.filter(x=>sign(x)===s).length);
      return {n,values,counts};
    });
    return d.index.map(i=>{
      check(Number.isInteger(i) && !!columns[i]);
      return columns[i];
    });
  }
  // A chosen priority at step three persists on the illustrated suffix.
  function replay(read,start,ids){
    let state=start;
    const moves=[];
    for(let t=1;t<=24;t++){
      const o=orders[ids[Math.min(t-1,2)]],left=25-t;
      const mask=read(...state),action=E.select(mask,state[2],"both",o);
      const [after,end]=E.step(...state,action,left);
      moves.push({tick:t,state,left,mask,action,after,end,priority:o});
      state=after;
      if(end)return E.diagnose({terminal:end,moves});
    }
    throw new Error("Missing terminal");
  }
  async function readExample(P,r,arms,ticket){
    const slate=P.partitions[r.split],idx=slate.seeds.indexOf(r.seed);
    check(idx>=0 && arms.every(k=>slate.arms.includes(k)));
    const point=slate.starts.find(([b,i])=>b===r.bucket && i===r.index);
    check(point && point.slice(2).join()===r.origin.join());
    const packet=slate.packets[Math.floor(idx/2)];
    if(!cached || cached.packet!==packet){
      await E.authenticate(packet);
      if(ticket!==epoch)return null;
      cached={packet,rows:E.decode(packet.data,2*slate.arms.length)};
    }
    return arms.map(k=>{
      const rows=cached.rows[2*slate.arms.indexOf(k)+idx%2];
      return E.policy(rows,E.fuelKey(P.fuel[k==="joint"?"joint":"live"]),20);
    });
  }

  return function setup({s,R,P,D,T,$,text,html,region,members,arm,pp,ratio,kind}){
    epoch++;
    const root=$("sharedTicks"),data=R.randomness?.synchronized;
    const hidden=region() || s.scope!=="both" || !data;
    root.hidden=hidden;
    root.ontoggle=null;
    if(hidden){cached=null;$("sharedBody").replaceChildren();return;}
    check(data.steps===40000 && data.scope==="both" && data.panel==="SH" && data.post_hoc &&
          data.splits.join()===D.sh.join() && data.priorities.join()===orders.join() && data.ticks===3);
    const label=s.comparison,arms=members(),d=data.comparisons[label],panel=calculate(d,D.denominator);
    const base=D.effects[label].both.rows;
    for(let j=0;j<6;j++)check(panel[j*43].n===base[j].delta);
    const total=panel.reduce((a,b)=>a+b.n,0);
    check(Number.isSafeInteger(total) && Math.abs(total/(216*D.denominator)-ratio(R.uniform.SH[label].delta))<1e-12);
    const nums=panel.map(x=>x.n),min=nums.indexOf(Math.min(...nums)),max=nums.indexOf(Math.max(...nums));
    if(!selected||selected.label!==label)selected={label,at:min,example:null,third:null};
    const orient=T("行选第一步，列选第二步，上方按钮选第三步。格内是配对差，单位为百分点。下划线标出三步都用同一顺序的格子。",
                   "Rows set step one and columns set step two. Choose step three above the grid. Each cell shows a paired gap in pp. An underline marks the same priority on all three steps.");
    const caption=T("若每一步都允许重选共同顺序","If priority can change after every step");
    const plus=n=>pp(n,D.denominator,6);
    const concept=T("事后检查，仅限 SH 的 40,000 步。每一步全体学生和所有起点共用同一顺序，空行与并列都按它处理。原策略重放显示，前三步顺序确定后，往后的优先级还能改变动作，但不再改变能否着陆。",
      "Post hoc, SH at 40,000 training steps only. Everyone shares one priority at each flight step for missing rows and ties. Once the first three are fixed, later priorities may change actions but cannot change whether these flights land.");
    const note=T("前三步各有六种顺序。216 种组合等权平均，得到逐步均匀抽取的期望差。只取三步都用同一顺序的六格，则得到整次共同抽取的期望差。此处没有另算同时区间。上方回放仍用原来选定的固定顺序。",
      "Each step has six priorities. Averaging all 216 combinations gives the fresh-draw mean. Averaging the six with identical priorities gives the whole-order mean. These extra combinations have no simultaneous intervals. The main replay keeps its fixed order.");
    const header=T("第三步","Step three");
    html("sharedBody",`<h3>${arms.map(arm).join(T(" 对 "," vs "))}</h3>
      <p>${concept}</p>
      <div class="syncTools">
        <div class="syncChoices" role="group" aria-label="${header}"><strong>${header}</strong>
          ${orders.map((x,j)=>`<button type="button" data-third="${j}">${x}</button>`).join("")}
        </div>
        <div class="syncChoices">
          <button type="button" data-schedule="${min}">${T("最小","Minimum")} ${plus(nums[min])}</button>
          <button type="button" data-schedule="${max}">${T("最大","Maximum")} ${plus(nums[max])}</button>
        </div>
      </div>
      <p class="muted">${orient}</p>
      <div id="syncGrid" class="scroll" tabindex="0" role="region" aria-label="${caption}">
       <table><thead><tr><th scope="col">${T("第一步 ↓　第二步 →","Step 1 ↓　Step 2 →")}</th>
         ${orders.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead>
       <tbody>${orders.map((first,i)=>`<tr><th scope="row">${first}</th>${orders.map((second,j)=>
         `<td><button type="button" data-grid="${6*i+j}"></button></td>`).join("")}</tr>`).join("")}</tbody></table>
      </div>
      <div id="syncScore" role="status" aria-live="polite"></div>
      <p class="muted">${note}</p>
      <div id="syncExamples"></div><div id="syncThird"></div><div id="syncTrace"></div>`);
    const buttonNames=d.examples.map((r,i)=>{
      const winner=arm(arms[r.pair.indexOf(1)]);
      return `<button type="button" data-shared-example="${i}">${r.split} · ${r.seed} · ${winner} ${T("独赢","alone lands")} (${r.mass})</button>`;
    });
    const cases=T(`两组的着陆结果都有可能改变的同人同题记录有 ${d.variable_pairs} 条。`,
                  `Both landing outcomes can vary at ${d.variable_pairs} paired launches. `);
    html("syncExamples",buttonNames.length?
      `<h4>${T("每种固定顺序都平局，逐步换序后会怎样？","Can two flights tied under every fixed order separate?")}</h4>
       <p>${cases}${T("选择个例，查看六种固定顺序下从未出现过的成败组合。括号内是逐步均匀抽到该组合的概率。",
       "Select an example to see a pair of outcomes absent from all six fixed orders. The fraction is its probability under fresh shared draws.")}</p>
       <div class="syncChoices">${buttonNames.join("")}</div>`:
      `<p>${cases}${T("逐步共用顺序未产生任何六序下没有的同人同题成败组合。",
      "No additional pair of outcomes occurred under shared per-step priorities.")}</p>`);
    if(label==="live-peer"){
      check(data.third.length===2 && data.third.every(r=>r.split==="SH28" && r.arm==="peer" &&
        r.bucket===4 && r.index===3 && r.hits.join("")==="10" && Math.floor(r.first/6)===Math.floor(r.second/6)));
      const describe=T("为什么还要看第三步？","When does step three still matter?");
      const intro=T("固定前两步后，只有下面两名同伴组学生会因第三步优先级而改变成败。两例都在 SH28 的 (1, 1, 4)。按钮列出前三步的共同顺序。",
        "Only these two peer students can change their outcome when step three changes and the first two stay fixed. Both start at (1, 1, 4) in SH28. Buttons list the first three shared priorities.");
      const choices=data.third.map((r,i)=>`<div class="syncChoices">
        <strong>${r.seed}</strong>${[r.first,r.second].map((at,j)=>`<button type="button" data-third-case="${i}" data-variant="${j}">
          ${word(at).map(k=>orders[k]).join(" · ")}　${r.hits[j]?T("同伴着陆","Peer lands"):T("同伴失败","Peer fails")}</button>`).join("")}</div>`);
      html("syncThird",`<h4>${describe}</h4><p>${intro}</p>${choices.join("")}`);
    }

    async function showExample(ticket){
      const isThird=selected.third!==null;
      const el=$("syncTrace"),r=isThird?data.third[selected.third]:d.examples[selected.example];
      el.removeAttribute("data-case-status");
      if(!root.open || !r){el.replaceChildren();return;}
      const ids=word(selected.at);
      text("syncTrace",T("正在核对两份策略…","Checking both policies…"));
      try{
        const readers=await readExample(P,r,arms,ticket);
        if(!readers||ticket!==epoch)return;
        const flights=readers.map(read=>replay(read,r.origin,ids));
        const outcomes=flights.map(f=>Number(f.terminal==="soft"));
        if(isThird){
          const v=[r.first,r.second].indexOf(selected.at);
          if(v>=0)check(outcomes[1]===r.hits[v]);
        }else if(selected.at===r.at)check(outcomes.join()===r.pair.join());
        const changed=!isThird && outcomes.join()===r.pair.join();
        const note=isThird?
          T("在同一个学号下切换两种选择，两组都重新飞行。观察同伴第 3 步的推力。",
            "Switch between the two buttons for this student to replay both arms. Watch the peer's thrust on step 3."):
          changed?T("出现了固定顺序下没有的结果。","These outcomes never occur under one fixed order."):
                  T("当前成败组合也能由固定顺序产生。","This pair of outcomes also occurs under a fixed order.");
        const term=f=>f.terminal==="soft"?T("着陆","Landed"):
          T(`失败，第 ${f.lost} 步失去机会`,`Failed, unreachable from step ${f.lost}`);
        const block=(f,i)=>{
          const steps=f.moves.map(m=>`<tr ${m.tick===f.lost?'class="unreachable"':""}>
            <th scope="row">${m.tick}</th><td>${m.priority}</td>
            <td>(${m.state.join(", ")})</td><td>${kind(m.evidence)} · ${m.mask}</td>
            <td>{${m.eligible.join(", ")}}</td><td>${m.action}</td></tr>`).join("");
          const headings=[T("步","Step"),T("顺序","Order"),T("状态","State"),T("行与掩码","Row and mask"),T("可选","Offered"),T("推力","Thrust")];
          return `<div><h4>${arm(arms[i])} · ${term(f)}</h4><div class="scroll" tabindex="0" role="region" aria-label="${arm(arms[i])}">
          <table><thead><tr>${headings.map(v=>`<th scope="col">${v}</th>`).join("")}</tr></thead><tbody>${steps}</tbody></table></div></div>`;
        };
        html("syncTrace",`<p><b>${r.split} · ${r.seed} · B${r.bucket}[${r.index}] · (${r.origin.join(", ")})</b>　${note}</p>
          <p class="muted">${T("下表从第三步起沿用第三步顺序。改选上方单元格，可让这名学生重新飞行。",
          "The tables keep the third priority for the remaining steps. Select a cell above to fly this student again.")}</p>
          <div class="syncPaths">${flights.map(block).join("")}</div>`);
        el.dataset.caseStatus=outcomes.join("");
      }catch(err){
        if(ticket!==epoch)return;
        text("syncTrace",T("策略或路径未能核实，个例结果未知。","Could not verify these policies or paths. Outcomes unknown."));
        el.dataset.caseStatus="unknown";
      }
    }
    function revealSelection(){
      const grid=$("syncGrid"),choice=grid.querySelector('[aria-pressed="true"]');
      if(!root.open||!choice||grid.scrollWidth<=grid.clientWidth)return;
      const left=grid.querySelector("tbody th").getBoundingClientRect().right;
      const right=grid.getBoundingClientRect().right;
      const cell=choice.getBoundingClientRect();
      // Keep the chosen order clear of the sticky row header without moving the page.
      if(cell.left<left||cell.right>right){
        grid.scrollLeft+=(cell.left+cell.right-left-right)/2;
      }
    }
    function update(){
      const [x,y,z]=word(selected.at),shown=panel[selected.at];
      const ids=[x,y,z].map(j=>orders[j]).join(" · ");
      for(const button of root.querySelectorAll("[data-third]")){
        button.setAttribute("aria-pressed",String(Number(button.dataset.third)===z));
      }
      for(const b of root.querySelectorAll("[data-grid]")){
        const id=Number(b.dataset.grid)*6+z,n=nums[id];
        b.textContent=pp(n,D.denominator,5);
        const label=word(id).map(j=>orders[j]).join(", ");
        const fixed=id%43===0?T("，三步同序",", same order on all three steps"):"";
        b.setAttribute("aria-label",`${label} · ${plus(n)} ${T("个百分点","pp")}${fixed}`);
        b.setAttribute("aria-pressed",String(id===selected.at));
        b.className=n>=0?"positive":"negative";
        b.classList.toggle("constant",id%43===0);
      }
      root.querySelectorAll("[data-shared-example]").forEach((b,i)=>
        b.setAttribute("aria-pressed",String(i===selected.example)));
      root.querySelectorAll("[data-third-case]").forEach(b=>{
        const i=Number(b.dataset.thirdCase),r=data.third[i];
        const at=Number(b.dataset.variant)===0?r.first:r.second;
        b.setAttribute("aria-pressed",String(selected.third===i&&selected.at===at));
      });
      const w=shown.counts.join(" / ");
      html("syncScore",`<div><span>${T("前三步顺序","First three priorities")}</span><strong>${ids}</strong></div>
        <div><span>${T("配对差，百分点","Paired gap, pp")}</span><strong>${plus(shown.n)}</strong></div>
        <div><span>${T("拆分胜 / 平 / 负","Partition W / T / L")}</span><strong>${w}</strong></div>`);
      root.dataset.at=String(selected.at);
      revealSelection();
      showExample(++epoch);
    }
    root.onclick=e=>{
      const target=e.target.closest("button");
      if(!target)return;
      const dset=target.dataset;
      if(dset.third!==undefined)selected.at+=Number(dset.third)-selected.at%6;
      else if(dset.grid!==undefined)selected.at=6*Number(dset.grid)+selected.at%6;
      else if(dset.schedule!==undefined)selected.at=Number(dset.schedule);
      else if(dset.sharedExample!==undefined){
        selected.third=null;
        selected.example=Number(dset.sharedExample);
        selected.at=d.examples[selected.example].at;
      }else if(dset.thirdCase!==undefined){
        selected.example=null;
        selected.third=Number(dset.thirdCase);
        const r=data.third[selected.third];
        selected.at=Number(dset.variant)===0?r.first:r.second;
      }else return;
      update();
    };
    root.ontoggle=()=>{
      if(root.open){revealSelection();showExample(++epoch);}
      else {epoch++;cached=null;$("syncTrace").replaceChildren();}
    };
    update();
  };
})();

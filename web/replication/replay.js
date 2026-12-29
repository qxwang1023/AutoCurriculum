/* Replay an identified, validated case using one fixed priority for the full flight. */
"use strict";
globalThis.ReplicationReplay = (() => {
  const { $, T, el, text, radio, table, arm, arms, exampleName, terminal, triple } = ReplicationLocale;
  const { orders } = ReplicationMath;

  function candidates(move) {
    const result = [0, 1, 2].filter(a => a <= move.state[2] && (!move.mask || (move.mask & (1 << a))));
    return result.join("/");
  }
  function type(move) {
    if (!move.mask) return T("空行", "Empty");
    return [1, 2, 4].includes(move.mask) ? T("唯一", "Unique") : T("并列", "Tie");
  }
  function explanation(path, k) {
    const title = arm(k) + " · " + terminal(path.terminal);
    const rows = path.moves.map(m => {
      const jump = el("button", "trace-tick", String(m.tick));
      jump.dataset.tick = m.tick;
      jump.setAttribute("aria-label", arm(k) + T(" · 查看第 "+m.tick+" 步", " · Jump to tick "+m.tick));
      const selected = el("b", m.tick === path.fatal ? "negative" : "", String(m.action));
      if (m.tick === path.fatal) selected.append(" ×");
      return [jump, triple(m.state), selected, type(m)+" "+candidates(m),
              m.safe.length ? m.safe.join("/") : T("无", "None")];
    });
    const headings = [T("步", "Tick"), T("高 速 燃", "H V F"), T("推", "A"),
                      T("可选", "Eligible"), T("可挽救", "Viable")];
    const view = el("div", "decision-trace", el("h3", "", title));
    if (path.fatal !== null) {
      const m = path.moves[path.fatal-1];
      const options = m.safe.join("/");
      const choice = m.safe.some(a => !m.mask || (m.mask & (1 << a)));
      view.append(el("p", "irreversible", T("第 "+m.tick+" 步从 "+triple(m.state)+" 施加推力 "+m.action+
        "，到达 "+triple(m.after)+"。能保留软着陆机会的推力为 "+options+"。",
        "At tick "+m.tick+", thrust "+m.action+" took the vehicle from "+triple(m.state)+" to "+
        triple(m.after)+". Viable thrust at the decision was "+options+". "),
        choice ? T("换一种优先级可以选到可挽救动作，之后仍可能失败。",
          "A different priority here could preserve a chance of landing. A later move could still fail.") :
          T("可挽救动作都不在这一步的策略允许范围内。",
            "The policy allowed no viable action at this step.")));
    }
    view.append(table(title, headings, rows, "trace"));
    return view;
  }

  function history(item) {
    const step = n => n === null ? T("未达到","Never") : ReplicationLocale.integer(2000*n);
    const dates = entries => entries.length ? entries.map(step).join(" · ") : T("无","None");
    const measures = [
      [T("首次全成","First success"), a => step(a.first)],
      [T("从此保持","Sustained from"), a => step(a.durable)],
      [T("丢失","Loss"), a => dates(a.losses)],
      [T("恢复","Recovery"), a => dates(a.recoveries)]
    ];
    $("launchHistory").replaceChildren(table(T("同人同题的历史","History of this student and start"),
      [T("事件","Event"),...arms.map(arm)],measures.map(([label,read]) =>
        [label,...arms.map(k => read(item.arms[k]))])));
  }

  function forOrder(item, order) {
    return arms.map(k => item.arms[k].paths[order]);
  }
  const length = (item, order) => Math.max(...forOrder(item, order).map(t => t.moves.length));
  function focusTick(item, order) {
    return item.first_between[order] ?? forOrder(item, order).find(p => p.fatal)?.fatal ?? 0;
  }

  function exportPath(item, order) {
    const start = item.selection;
    const header = ["split", "seed", "bucket", "index", "steps", "scope", "priority", "arm", "tick",
      "height", "velocity", "fuel", "mask", "eligible", "thrust", "height_after", "velocity_after",
      "fuel_after", "terminal", "viable", "irreversible"];
    const lines = [header.join(",")];
    for (const key of arms) {
      const path = item.arms[key].paths[order];
      for (const m of path.moves) {
        lines.push([start.split, start.seed, start.bucket, start.index, start.step, start.scope,
          order, key, m.tick, ...m.state, m.mask, candidates(m), m.action, ...m.after, m.end,
          m.safe.join("/"), Number(m.tick === path.fatal)].join(","));
      }
    }
    return lines.join("\n")+"\n";
  }

  function create(data, state, onChange, download) {
    let task = 0;
    const item = () => data.examples[state.case];
    const paths = () => forOrder(item(), state.order);
    const duration = () => length(item(), state.order);
    function playLabel() {
      text("play", task ? T("Ⅱ 暂停", "Ⅱ Pause") :
        state.tick === duration() ? T("↻ 重播", "↻ Replay") : T("▶ 播放", "▶ Play"));
    }
    function pause() {
      clearInterval(task);
      task = 0;
      if (item() && orders.includes(state.order)) playLabel();
      OrdersScene.settle();
    }
    function draw(animate = false) {
      const current = paths();
      const n = duration();
      const first = item().first_between[state.order];
      const tick = state.tick;
      OrdersScene.draw(current.map(p => ({...p, lost:p.fatal})), tick, first, T, animate);
      $("captions").replaceChildren(...current.map((p, j) => el("div", "",
        el("b", "", arm(arms[j])), el("span", "", terminal(p.terminal)))));
      $("tick").max = String(n);
      $("tick").value = String(tick);
      $("tick").setAttribute("aria-valuetext", T("第 "+tick+" 步，共 "+n+" 步", "Tick "+tick+" of "+n));
      text("tickValue", tick+" / "+n);
      $("prev").disabled = tick === 0;
      $("next").disabled = tick === n;
      playLabel();
      for (const [j, wrapped] of [...$("decisions").children].entries()) {
        const step = Math.min(tick, current[j].moves.length);
        for (const [i, row] of [...wrapped.querySelectorAll("tbody tr")].entries()) {
          const active = step > 0 && i + 1 === step;
          row.classList.toggle("now", active);
          const jump = row.querySelector(".trace-tick");
          if (active) jump.setAttribute("aria-current", "step");
          else jump.removeAttribute("aria-current");
        }
      }
    }
    function seek(tick, animate = false) {
      if (!animate) pause();
      state.tick = Math.max(0, Math.min(duration(), tick));
      draw(animate);
      onChange("tick");
    }
    function toggle() {
      if (task) return pause();
      if (state.tick === duration()) seek(0);
      task = setInterval(() => {
        if (state.tick >= duration()) {
          pause();
          return;
        }
        seek(state.tick+1, true);
      }, 850);
      playLabel();
    }

    function firstMessage() {
      const first = item().first_between[state.order];
      const current = paths();
      const btn = $("first");
      btn.disabled = first === null;
      text("first", first === null ? T("动作全程一致", "Same actions") :
        T("首次分歧 · 第 "+first+" 步", "First difference · "+first));
      const counts = arms.map(k => arm(k)+" "+item().arms[k].success_count[item().selection.frame]+"/6");
      text("verdict", counts.join(" · "));
      const phrases = [];
      if (first !== null) {
        const [a, b] = current.map(p => p.moves[first-1]);
        phrases.push(T("第 "+first+" 步，实时选 "+a.action+"，同伴选 "+b.action+"。",
                       "At tick "+first+", live chose "+a.action+" and peer chose "+b.action+"."));
      }
      for (const [i, path] of current.entries()) {
        const key = arms[i];
        if (path.fatal !== null) {
          const t = path.fatal, selected = path.moves[t-1];
          phrases.push(T(arm(key)+"组第 "+t+" 步选了 "+selected.action+"，此后无法挽救。",
                         arm(key)+" chose "+selected.action+" at tick "+t+", ruling out a soft landing."));
        }
      }
      if (item().strict_arm) {
        const key = item().strict_arm;
        phrases.push(T(arm(key)+"组每步都只有一个最高值。切换顺序无法改变这次失败。",
                       arm(key)+" had a unique best action throughout. Every priority fails."));
      } else if (!phrases.length) {
        phrases.push(T("这一顺序下两臂动作相同，均能软着陆。", "Both take the same actions and land."));
      }
      text("why", phrases.join(T("", " ")));
    }

    function chooseOrder(order, tick) {
      pause();
      state.order = order;
      state.tick = tick ?? focusTick(item(), order);
      $("priorities").querySelectorAll("input").forEach(input => { input.checked = input.value === order; });
      $("decisions").replaceChildren(...paths().map((path, i) => explanation(path, arms[i])));
      firstMessage();
      text("caseCommand", "python -S -B run.py replication case --example " + state.case + " --order " + order);
      draw();
    }

    function configure() {
      pause();
      const address = item().selection;
      const ids = ["live_only", "peer_only", "unique_failure", "prior_1", "prior_2", "prior_3"];
      const menu = $("case");
      menu.replaceChildren();
      for (const name of ids) {
        const exists = Object.hasOwn(data.examples, name);
        const option = new Option(exampleName(name)+(exists ? "" : T(" · 无此例", " · Unavailable")), name);
        option.disabled = !exists;
        menu.add(option);
      }
      menu.value = state.case;
      history(item());
      const seed = T("学生 ", "Student ") + address.seed;
      text("address", [address.split, seed, "B"+address.bucket+" #"+address.index,
        triple(address.start), trainingStep(address.step)].join(" · "));
      const buttons = orders.map(order => {
        const list = forOrder(item(), order);
        const textLabel = order + " · " + list.map((p,i) => arm(arms[i])+" "+terminal(p.terminal)).join(" · ");
        const signs = el("span", "order-outcomes", ...list.map(p => p.terminal === "soft" ?
          el("span", "landed", "✓") : el("span", "missed", "×")));
        return radio("priority", order, state.order === order,
          el("span", "priority", el("b", "number", order), signs), textLabel);
      });
      $("priorities").replaceChildren(...buttons);
      chooseOrder(state.order, state.tick);
    }

    function trainingStep(step) {
      return ReplicationLocale.integer(step) + T(" 步", " steps");
    }
    function select(name) {
      pause();
      state.case = name;
      state.order = item().order;
      state.tick = focusTick(item(), state.order);
      state.split = item().selection.split;
      configure();
      onChange("case");
    }

    $("case").addEventListener("change", e => select(e.target.value));
    $("priorities").addEventListener("change", e => {
      chooseOrder(e.target.value);
      onChange("order");
    });
    $("play").addEventListener("click", toggle);
    $("tick").addEventListener("input", e => seek(Number(e.target.value)));
    $("prev").addEventListener("click", () => seek(state.tick-1));
    $("next").addEventListener("click", () => seek(state.tick+1));
    $("first").addEventListener("click", () => seek(item().first_between[state.order]));
    $("decisions").addEventListener("click", e => {
      const jump = e.target.closest(".trace-tick");
      if (jump) seek(Number(jump.dataset.tick));
    });
    $("caseCSV").addEventListener("click", () => {
      download(state.case+"-"+state.order+".csv", exportPath(item(),state.order));
    });
    $("caseJSON").addEventListener("click", () => {
      const details = {...item(), order:state.order};
      download(state.case+"-"+state.order+".json", JSON.stringify(details, null, 2)+"\n");
    });
    document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
    return { configure, select, pause };
  }
  return Object.freeze({ length, focusTick, create, exportPath });
})();

/* A portable file with explicit links, integrity checks and no network calls. */
"use strict";
(async () => {
  const L = ReplicationLocale, R = ReplicationResults, O = ReplicationOverview;
  const { $, T, lang, set, text, tablesFit } = L;
  const { ensure, orders } = ReplicationMath;
  const state = {};
  const panels = [["buckets","bucketReview","sensitivity"], ["fixed","clockDetails","practice"]];
  const anchors = ["content", "outcome", "replay", "splits", "pairs", "history", "sensitivity",
    "practice", "evidence", ...panels.map(([id])=>id)];
  let book, csv, people, player, known = false, ready = false, active = "", toastId = 0;
  function message(s) {
    clearTimeout(toastId);
    text("notice", s);
    $("notice").hidden = false;
    toastId = setTimeout(() => { $("notice").hidden = true; }, 4000);
  }
  function jump(id) {
    ensure(anchors.includes(id), "unknown section");
    const panel = panels.find(([target])=>target===id);
    if (panel) {
      $(panel[1]).open = true;
      tablesFit();
    }
    $(id).focus({preventScroll:true});
    $(id).scrollIntoView({behavior:"instant", block:"start"});
  }
  function fail(error, recover) {
    ready = false;
    player?.pause();
    OrdersScene.clear();
    for (const node of ["nav", "content", "loading", "notice"]) $(node).hidden = true;
    $("problem").hidden = false;
    $("language").disabled = !recover;
    $("reset").hidden = !recover;
    text("problemTitle", recover ? T("无法打开这个地址", "Cannot open this address") :
                              T("数据未通过核验", "Data verification failed"));
    const note = T("缺失或无效的信息不计作着陆失败。", "Missing or invalid evidence cannot count as a failed landing.");
    text("problemHelp", (recover ? T("请检查示例、顺序或步数，或返回已核验的示例。", "Check the case, order or tick, or reopen a verified example.") :
      T("请重新打开完整的报告文件。", "Reopen an intact report file."))+" "+note);
    text("problemCode", String(error?.message || error).slice(0, 160));
    $("problem").focus();
  }

  async function embedded(name) {
    const blocks = document.querySelectorAll('script[type="application/json"]#'+name);
    const tags = document.querySelectorAll('meta[name="'+name+'-sha256"]');
    ensure(blocks.length === 1 && tags.length === 1, "missing or duplicate "+name);
    const raw = blocks[0].textContent;
    ensure(globalThis.crypto?.subtle, "Local SHA-256 unavailable");
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw));
    const hex = [...new Uint8Array(hash)].map(n => n.toString(16).padStart(2,"0")).join("");
    ensure(hex === tags[0].content, "integrity check · "+name);
    return JSON.parse(raw);
  }
  function download(name, contents) {
    ensure(/^[a-z0-9_-]+\.(json|csv)$/.test(name) && typeof contents === "string", "unknown download");
    const type = name.endsWith(".json") ? "application/json" : "text/csv";
    const href = URL.createObjectURL(new Blob([contents], {type:type+";charset=utf-8"}));
    const link = document.createElement("a");
    link.download = name;
    link.href = href;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 12000);
  }
  function fragment(anchor = "") {
    const params = new URLSearchParams({lang:lang(), case:state.case, order:state.order,
      tick:String(state.tick), split:state.split, frame:String(state.frame), scope:state.scope});
    if ($("pairs").open) params.set("pair", String(state.pair));
    if (anchor) params.set("to", anchor);
    return "#"+params;
  }
  function record() {
    $("copyFallback").hidden = true;
    const value = fragment(active);
    if (location.hash !== value) history.replaceState(null, "", value);
  }
  function locationState(hash) {
    const params = new URLSearchParams(hash.slice(1));
    const keys = ["lang","case","order","tick","split","pair","frame","scope","to"];
    for (const [key,value] of params) {
      ensure(keys.includes(key) && value && params.getAll(key).length === 1, "invalid or repeated option");
    }
    function index(key, fallback, max) {
      const s = params.get(key);
      if (s === null) return fallback;
      ensure(/^(0|[1-9][0-9]?)$/.test(s) && Number(s) <= max, "invalid "+key);
      return Number(s);
    }
    const langCode = params.get("lang") ?? "zh";
    ensure(["zh","en"].includes(langCode), "invalid language");
    const first = ["live_only","peer_only","prior_1","prior_2","prior_3","unique_failure"]
      .find(k => Object.hasOwn(book.examples,k));
    const name = params.get("case") ?? first;
    ensure(Object.hasOwn(book.examples, name), "unknown example");
    const item = book.examples[name];
    const order = params.get("order") ?? item.order;
    ensure(orders.includes(order), "invalid action priority");
    const tick = index("tick", ReplicationReplay.focusTick(item, order), ReplicationReplay.length(item, order));
    const split = params.get("split") ?? item.selection.split;
    ensure(book.primary.rows.some(row => row.split === split), "unknown split");
    const pair = index("pair", split === item.selection.split ? Math.ceil(item.selection.member/2) : 1, 10);
    ensure(pair >= 1, "invalid pair");
    const frame = index("frame", 3, 20);
    const scope = params.get("scope") ?? "both";
    ensure(["both","empty","tie"].includes(scope), "unknown scope");
    const to = params.get("to") ?? "";
    ensure(!to || anchors.includes(to), "unknown section");
    return { langCode, to, expanded:params.has("pair") || to === "pairs",
      selection:{ case:name, order, tick, split, pair, frame, scope } };
  }

  function display() {
    $("problem").hidden = true;
    $("loading").hidden = true;
    $("nav").hidden = false;
    $("content").hidden = false;
    $("language").disabled = false;
    O.headline(book);
    O.splits(book, state.split, people, state.pair);
    player.configure();
    R.all(book, state);
    tablesFit();
    record();
    ready = true;
  }
  function open(hash) {
    if (!known) return;
    player?.pause();
    let parsed;
    try {
      parsed = locationState(hash);
    } catch (error) {
      set(new URLSearchParams(hash.slice(1)).get("lang") === "en" ? "en" : "zh");
      fail(error, true);
      return;
    }
    try {
      set(parsed.langCode);
      active = parsed.to;
      Object.assign(state, parsed.selection);
      $("pairs").open = parsed.expanded;
      for (const [id,box] of panels) $(box).open = active === id;
      if (!player) {
        player = ReplicationReplay.create(book, state, reason => {
          if (reason === "case") {
            state.pair = Math.ceil(book.examples[state.case].selection.member/2);
            O.inspect(book, state.split, people, state.pair);
          }
          if (reason !== "tick") tablesFit();
          active = "replay";
          record();
        }, download);
      }
      display();
      if (active) jump(active);
    } catch (error) {
      fail(error, false);
    }
  }

  async function copy() {
    player.pause();
    const relative = "replication.html"+fragment("replay");
    try {
      await navigator.clipboard.writeText(relative);
      message(T("已复制示例的相对地址。", "Copied the relative case address."));
    } catch {
      const fallback = $("copyFallback");
      fallback.value = relative;
      fallback.hidden = false;
      fallback.focus();
      fallback.select();
      message(T("浏览器不允许直接复制，地址已选中。", "Clipboard access unavailable. The address is selected."));
    }
  }
  function wire() {
    $("reset").addEventListener("click", () => {
      open("#lang="+lang());
      if (ready) jump("outcome");
    });
    $("language").addEventListener("click", () => {
      player?.pause();
      set(lang() === "zh" ? "en" : "zh");
      if (ready) display();
      else fail(new Error($("problemCode").textContent), true);
    });
    $("copy").addEventListener("click", copy);
    $("splitGrid").addEventListener("change", e => {
      state.split = e.target.value;
      O.inspect(book, state.split, people, state.pair);
      active = "splits";
      tablesFit();
      record();
    });
    $("pairGrid").addEventListener("change", e => {
      state.pair = Number(e.target.value);
      O.inspectPair(book, people, state.split, state.pair);
      active = "pairs";
      tablesFit();
      record();
    });
    $("pairs").addEventListener("toggle", () => {
      if (!ready) return;
      if (!$("pairs").open && active === "pairs") active = "splits";
      record();
    });
    for (const [id,box,parent] of panels) {
      $(box).addEventListener("toggle", () => {
        if (ready && !$(box).open && active === id) {
          active = parent;
          record();
        }
      });
    }
    $("frame").addEventListener("input", e => {
      state.frame = Number(e.target.value);
      R.frame(book, state.frame);
      active = "history";
      tablesFit();
      record();
    });
    $("scope").addEventListener("change", e => {
      state.scope = e.target.value;
      R.orders(book, state.scope);
      active = "history";
      tablesFit();
      record();
    });
    $("lessonUnit").addEventListener("change", () => {
      R.lessons(book,state.frame);
      tablesFit();
    });
    $("lessonDetail").addEventListener("toggle",tablesFit);
    $("plot").addEventListener("click", e => {
      const plot = $("plot");
      const t = 20*(e.clientX-plot.getBoundingClientRect().left-46)/(plot.clientWidth-64);
      $("frame").value = String(Math.max(0, Math.min(20, Math.round(t))));
      $("frame").dispatchEvent(new Event("input"));
    });
    document.querySelector(".skip").addEventListener("click", e => {
      e.preventDefault();
      if (ready) jump("content");
    });
    document.addEventListener("click", event => {
      const b = event.target.closest("button");
      if (!b || !ready) return;
      if (b.dataset.jump) {
        player.pause();
        active = b.dataset.jump;
        if (active === "pairs") {
          const source = book.examples[state.case].selection;
          state.split = source.split;
          state.pair = Math.ceil(source.member / 2);
          O.inspect(book, state.split, people, state.pair);
          $("pairs").open = true;
          tablesFit();
        }
        jump(active);
        record();
      } else if (b.dataset.example) {
        if (b.closest("#pairDetail") && b.dataset.example === state.case) {
          player.pause();
          active = "replay";
          record();
        } else {
          player.select(b.dataset.example);
        }
        jump("replay");
      } else if (b.dataset.file) {
        const key = b.dataset.file;
        if (key === "json") download("replication.json", $("findings").textContent+"\n");
        else {
          const name = "replication_"+key+".csv";
          download(name, csv[name]);
        }
      }
    });
    for (const detail of document.querySelectorAll("details")) {
      detail.addEventListener("toggle", tablesFit);
    }
    let frame = 0;
    function resize() {
      if (!ready) return;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        if (!ready) return;
        OrdersScene.refresh();
        R.plot(book, state.frame);
        tablesFit();
      });
    }
    window.addEventListener("resize", resize);
    window.addEventListener("hashchange", () => open(location.hash));
    window.addEventListener("beforeprint", () => player?.pause());
  }

  try {
    set(new URLSearchParams(location.hash.slice(1)).get("lang") === "en" ? "en" : "zh");
    $("language").disabled = true;
    book = await embedded("findings");
    csv = await embedded("downloads");
    ReplicationChecks.validate(book);
    people = ReplicationTables.validate(book, csv);
    known = true;
    wire();
    open(location.hash);
  } catch (error) {
    fail(error, false);
  }
})();

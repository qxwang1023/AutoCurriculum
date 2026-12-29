/* Small shared view helpers. All content from a record is inserted as text. */
"use strict";
globalThis.ReplicationLocale = (() => {
  const $ = id => document.getElementById(id);
  const staticCopy = new Map();
  const arms = ["live", "peer"];
  let language = "zh";
  const T = (zh, en) => language === "zh" ? zh : en;
  const lang = () => language;
  const integer = x => Number(x).toLocaleString("en-US", {maximumFractionDigits: 0});
  const unit = () => T(" 个百分点", " pp");
  const tone = x => x > 0 ? "positive" : x < 0 ? "negative" : "neutral";

  function fixed(value, places = 6, signed = false) {
    if (!Number.isFinite(value)) throw new Error("unknown rate");
    const abs = Math.abs(value).toFixed(places);
    const sign = value < 0 ? "−" : value > 0 && signed ? "+" : "";
    return sign + abs;
  }
  const rate = (n, d, places = 6) => fixed(100 * n / d, places) + "%";
  const pp = (n, d, places = 6) => fixed(100 * n / d, places, true);
  const ratio = (values, places = 6) => pp(values[0], values[1], places);
  const interval = (values, d, places = 6) => "[" + values.map(n => pp(n, d, places)).join(", ") + "]";
  const triple = a => "(" + a.join(", ").replaceAll("-", "−") + ")";
  const tally = a => a.join(" / ");
  const arm = key => {
    if (key === "live") return T("实时", "Live");
    if (key === "peer") return T("同伴", "Peer");
    if (key === "clock") return T("固定", "Clock");
    throw new Error("unknown course");
  };

  function text(id, s) {
    $(id).textContent = s;
  }
  function label(id, s) {
    $(id).setAttribute("aria-label", s);
  }
  function el(tag, className, ...items) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.append(...items);
    return node;
  }
  function delta(n, d, places = 6) {
    return el("span", "number " + tone(n), pp(n, d, places));
  }
  function table(title, columns, rows, style = "") {
    const result = el("table", style);
    result.createCaption().className = "sr";
    result.caption.textContent = title;
    function heading(entry, scope) {
      const th = el("th", "", entry);
      th.scope = scope;
      return th;
    }
    const top = result.createTHead().insertRow();
    for (const header of columns) top.append(heading(header, "col"));
    const body = result.createTBody();
    for (const cells of rows) {
      if (cells.length !== columns.length) throw new Error("table columns");
      const tr = body.insertRow();
      tr.append(heading(cells[0], "row"));
      for (const entry of cells.slice(1)) tr.insertCell().append(entry);
    }
    const frame = el("div", "table-wrap", result);
    frame.setAttribute("aria-label", title);
    frame.setAttribute("role", "region");
    return frame;
  }
  function tablesFit() {
    document.querySelectorAll(".table-wrap").forEach(frame => {
      if (frame.scrollWidth > frame.clientWidth && frame.clientWidth > 0) frame.tabIndex = 0;
      else frame.removeAttribute("tabindex");
    });
  }
  function set(next) {
    if (!["zh", "en"].includes(next)) throw new Error("unknown language");
    language = next;
    document.documentElement.lang = T("zh-CN", "en");
    document.title = "AutoCurriculum · 033 · " + T("新学生与六序着陆", "Six orders, new students");
    document.querySelectorAll("[data-en]").forEach(item => {
      if (!staticCopy.has(item)) staticCopy.set(item, item.textContent);
      item.textContent = T(staticCopy.get(item), item.dataset.en);
    });
    text("language", T("English", "中文"));
    $("language").lang = T("en", "zh-CN");
    label("nav", T("研究导航", "Study navigation"));
    label("case", T("选一个飞行示例", "Choose a flight example"));
    label("prev", T("后退一步", "Previous tick"));
    label("next", T("前进一步", "Next tick"));
    label("tick", T("飞行步数", "Flight tick"));
    label("copyFallback", T("复制此相对地址", "Copy this relative address"));
    label("scope", T("改变优先级的位置", "Where to change priority"));
  }
  function radio(group, value, checked, content, description) {
    const input = el("input");
    input.type = "radio";
    input.name = group;
    input.value = value;
    input.checked = checked;
    input.setAttribute("aria-label", description);
    const wrap = el("label", "choice", input, content);
    wrap.title = description;
    return wrap;
  }
  function terminal(value) {
    const names = {
      soft: T("软着陆", "Landed"), crash: T("坠毁", "Crashed"),
      escape: T("越界", "Escaped"), timeout: T("超时", "Timed out")
    };
    if (!Object.hasOwn(names, value)) throw new Error("unknown terminal");
    return names[value];
  }
  function exampleName(name) {
    const names = {
      live_only: T("仅实时六序全成", "Only live passed all six"),
      peer_only: T("仅同伴六序全成", "Only peer passed all six"),
      unique_failure: T("唯一动作仍失败", "Unique choices, still a miss"),
      prior_1: T("先验一 · 15, 1, 6", "Prior 1 · 15, 1, 6"),
      prior_2: T("先验二 · 15, −4, 8", "Prior 2 · 15, −4, 8"),
      prior_3: T("先验三 · 4, 1, 3", "Prior 3 · 4, 1, 3")
    };
    if (!Object.hasOwn(names, name)) throw new Error("unrecognized case label");
    return names[name];
  }
  return Object.freeze({
    $, T, lang, set, label, text, el, radio, terminal, exampleName, arm, arms, integer, fixed,
    unit, tone, delta, rate, pp, ratio, interval, tally, table, tablesFit, triple
  });
})();

/* Small DOM and formatting helpers. Never insert report data as markup. */
function altitudeCommon(lang) {
  "use strict";
  if (lang !== "zh" && lang !== "en") throw new Error("language");
  const t = (zh,en) => lang === "zh" ? zh : en;
  const id = name => document.getElementById(name);
  const arms = ["live","peer"];
  const labels = ["original","bridge","high"];
  const priorities = ["012","021","102","120","201","210"];
  const kinds = ["live_only","peer_only","neither","both_zero","both"];
  const range = (lo,hi,step=1) => Array.from({length:1+Math.floor((hi-lo)/step)},(_,i)=>lo+i*step);
  const n = value => Number(value).toLocaleString("en-US");
  const plus = value => value > 0 ? "+"+value : String(value).replace("-","−");
  const position = xyz => "("+xyz[0]+", "+plus(xyz[1])+", "+xyz[2]+")";
  const cohortName = code => code === "NH" ? t("NH · 主样本","NH · Primary") : t("SH · 旧样本","SH · Historical");
  const arm = code => code === "live" ? t("实时","Live") : t("同伴","Peer");
  const words = {
    original:t("原题 · 1–16","Original · 1–16"), bridge:t("过渡 · 17–20","Bridge · 17–20"),
    high:t("高空 · 21–24","High · 21–24"), outside_holdout:t("未列入本组留出题","Outside this holdout"),
    infeasible:t("起飞即无解","Infeasible start"),
    live_only:t("仅实时全成","Only live passes"), peer_only:t("仅同伴全成","Only peer passes"),
    neither:t("两臂均未全成","Neither passes"), both_zero:t("两臂六序全败","Both miss every order"),
    both:t("两臂均全成","Both pass"), fixed:t("固定优先顺序","Fixed priority"),
    unique:t("唯一首选","Unique best"), absent:t("未建行","Unseen row"),
    tie:t("并列最高","Tie for best"), exact:t("练过同一状态","Exact state practiced"),
    alias:t("仅燃料分箱共享","Shared fuel bin only"), first:t("首步","First action"),
    later:t("后续","Later"), yes:t("有","Yes"), no:t("无","No"),
    soft:t("软着陆","Soft landing"), crash:t("坠毁","Crash"), escape:t("越过上限","Ceiling crossed"),
    timeout:t("超时","Timed out"), no_suffix:t("余时内无解","No suffix in time"),
    insufficient_fuel:t("燃料不足","Insufficient fuel"),
    velocity:t("初速度","Launch speed"), height:t("高度","Height"), fuel:t("燃料","Fuel"),
    slack:t("燃料余量","Spare fuel"), bucket:t("燃料桶","Bucket"), split:t("拆分","Split"),
    dyad:t("互换学生对","Student pair"), height_velocity:t("高度与初速度","Height and speed"),
    coordinate:t("单一起点","One launch"), other_map_cutoffs:t("其他分箱的阈值","Other maps’ cutoffs"),
    practice:t("失效时的练习记录","Practice at loss"), initial_practice:t("起点的练习记录","Practice at launch"),
    tick:t("动作序号","Action number"), first_or_later:t("首步与后续","First or later"),
    row:t("表行类型","Type of row"), thrust:t("推力","Thrust"), height_at_loss:t("失效前高度","Height before loss"),
    safe_alternative_in_choice_set:t("候选中有可行动作","Safe action among choices"),
    timing_row_practice:t("时点、表行和练习","Timing, row and practice"),
    cause:t("直接原因","Immediate cause"), final_outcome:t("飞行终点","Flight outcome"),
    order:t("动作顺序","Priority"), direction:t("配对结果","Paired result"),
    empty_bucket:t("有空桶","Empty bucket"), empty_condition:t("无可解题","No feasible launch"),
    step:t("练习步数","Practice steps"), student:t("学生","Student"), teacher:t("课表","Curriculum")
  };
  const barriers = {
    contact:t("当步硬着陆","Hard contact"), ceiling:t("当步越过高度 40","Ceiling exceeded now"),
    braking:t("已无法及时减速","Too low to brake"), climb:t("已无法避免越过高度 40","Ceiling now unavoidable"),
    fuel:t("剩余燃料不足","Fuel shortfall"), time:t("剩余时间不足","Time shortfall"),
    both:t("余时与燃料都不足","Short of both time and fuel")
  };
  function name(value) {
    return Object.hasOwn(words,value) ? words[value] : String(value);
  }
  const unit = t("个百分点","pp");

  // Integer division with ties to even. Use the full stored counts up to the last display operation.
  function decimal(num, den, places=3, signed=false) {
    const a = BigInt(num), b = BigInt(den);
    if (b <= 0n || !Number.isInteger(places) || places < 0 || places > 12) throw new Error("precision");
    const scale = 10n**BigInt(places);
    const raw = (a<0n?-a:a) * scale * 100n;
    let q = raw / b;
    const rest = 2n * (raw % b);
    if (rest > b || (rest === b && q % 2n)) ++q;
    const prefix = a<0n ? "−" : signed && a>0n ? "+" : "";
    const fraction = places ? "."+String(q%scale).padStart(places,"0") : "";
    return prefix+String(q/scale)+fraction;
  }
  const pct = (x,d,k=3) => decimal(x,d,k)+"%";
  const pp = (x,d,k=3) => decimal(x,d,k,true);
  const rate = (row,key,k=3) => row.unavailable ? "—" : pct(row[key],row.denominator,k);
  const gap = (row,k=3) => row.unavailable ? "—" : pp(row.delta,row.denominator,k);
  const limits = (row,k=3) => {
    const interval = row.interval ?? row.bootstrap?.interval;
    return interval ? "["+interval.map(a=>pp(a,row.denominator,k)).join(", ")+"]" : "—";
  };
  const wtl = row => row.signs ? row.signs.join(" / ") : "—";
  const isWin = (mask,i) => Boolean(mask & (1<<i));
  const maskText = mask => [0,1,2].filter(a=>mask & (1<<a)).join(" · ") || "—";
  const sign = x => x>0 ? "positive" : x<0 ? "negative" : "flat";

  function create(tag, attrs, children, ns=null) {
    const node = ns ? document.createElementNS(ns,tag) : document.createElement(tag);
    for (const [key,value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2),value);
      else node.setAttribute(key,value === true ? "" : String(value));
    }
    for (const part of children.flat(Infinity)) {
      if (part === undefined || part === null || part === false) continue;
      node.append(part instanceof Node ? part : document.createTextNode(String(part)));
    }
    return node;
  }
  const el = (tag,attrs,...items) => create(tag,attrs,items);
  const svg = (tag,attrs,...items) => create(tag,attrs,items,"http://www.w3.org/2000/svg");
  const div = (cls,...items) => el("div",{class:cls},items);
  const span = (cls,...items) => el("span",{class:cls},items);
  const p = (cls,...items) => el("p",{class:cls},items);
  const h3 = (...items) => el("h3",{},items);
  const b = (...items) => el("strong",{},items);
  const code = (...items) => el("code",{},items);
  const tag = (value, cls="") => span("tag "+cls,value);
  const button = (id,text,onclick,attrs={}) => el("button",{type:"button",id,onclick,...attrs},text);
  const legend = () => div("legend",arms.map(a=>span("key "+a,arm(a))));
  const heading = (kicker,title,desc,id) => div("section-label",
    p("kicker",kicker),el("h2",{id},title),p("description",desc));

  function select(key,title,options,selected,change,attrs={}) {
    const entries = options.map(item=>Array.isArray(item)?item:[item,item]);
    if (!entries.some(([v])=>String(v)===String(selected))) throw new Error("selection "+key);
    const control = el("select",{id:key,onchange:event=>change(event.currentTarget.value),...attrs},
      entries.map(([v,text,disabled])=>el("option",{value:v,disabled,selected:String(v)===String(selected)},text)));
    return el("label",{class:"field",for:key},span("field-label",title),control);
  }
  function tabs(key,title,options,active,act,extra="") {
    return div("switch-wrap "+extra,el("div",{class:"switch",role:"group","aria-label":title},
      options.map(([v,label])=>button(key+"-"+v,label,()=>act(v),
        {"aria-pressed":String(v===active),class:arms.includes(v)?v:null}))));
  }
  function table(caption,labels,rows,cls="") {
    const head = el("thead",{},el("tr",{},labels.map(x=>el("th",{scope:"col"},x))));
    const body = el("tbody",{},rows.map(item=>{
      const record = Array.isArray(item) ? {cells:item} : item;
      if (record.cells.length !== labels.length) throw new Error("column count");
      return el("tr",{class:record.cls,id:record.id},record.cells.map((x,i)=>
        el(i ? "td" : "th",i ? {} : {scope:"row"},x)));
    }));
    return el("div",{class:"table-scroll "+cls,tabindex:0,role:"region","aria-label":caption},
      el("table",{},el("caption",{class:"sr-only"},caption),head,body));
  }
  const disclosure = (key,title,...items) => el("details",{id:key},el("summary",{},title),div("inside",items));
  const delta = (row,k=3) => span(row.unavailable?"muted":sign(row.delta),gap(row,k));
  const comparison = (row,k=3) => [rate(row,"live",k), rate(row,"peer",k), delta(row,k), limits(row,k), wtl(row)];
  const columns = [arm("live"),arm("peer"),t("差值（点）","Gap (pp)"),t("95% 区间（点）","95% interval (pp)"),
    t("胜 / 平 / 负","W / T / L")];
  function download(file, text, contentType) {
    const url = URL.createObjectURL(new Blob([text], {type:contentType+";charset=utf-8"}));
    const anchor = el("a",{href:url,download:file,hidden:true});
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }

  return Object.freeze({lang,t,id,arms,labels,priorities,kinds,range,n,plus,position,cohortName,arm,name,barriers,
    unit,decimal,pct,pp,rate,gap,limits,wtl,isWin,maskText,sign,el,svg,div,span,p,h3,b,code,tag,button,
    legend,heading,select,tabs,table,disclosure,delta,comparison,columns,download});
}

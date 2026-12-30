/* The only external input to this offline page is a validated set of reader controls in the URL. */
function altitudeSettings(report) {
  "use strict";
  const levels = ["original","bridge","high"];
  const kinds = ["live_only","peer_only","neither","both_zero","both"];
  const parts = ["tick","first_or_later","row","practice","thrust","height_at_loss",
    "safe_alternative_in_choice_set","timing_row_practice","cause","final_outcome","bucket","order",
    "direction","initial_practice"];
  const slices = ["height","velocity","fuel","slack","height_velocity"];
  const axes = [...slices,"coordinate","bucket","split","dyad","other_map_cutoffs"];
  const values = {
    lang:["zh","en"],arm:["live","peer"],order:["012","021","102","120","201","210"],
    example:["",...kinds],chart:["rates","gap"],band:levels,partition:parts,omit:axes,condition:slices,
    grid:["live","peer","delta","neither","both_zero"]
  };
  const limits = {student:[1,20],height:[1,24],speed:[-4,1],fuel:[0,24],step:[0,40000],
    tick:[0,24],trial:[-1,2]};
  const manual = {lang:"zh",split:"NH01",student:1,height:24,speed:-4,fuel:10,arm:"live",order:"012",
    example:"",step:40000,tick:0,trial:-1,chart:"rates",band:"high",partition:"first_or_later",
    condition:"height",omit:"bucket",grid:"delta"};
  function named(cohort, key) {
    const group = report.panels[cohort];
    const band = group.examples[key]?.band;
    return band ? group.bands[band].cases[key] : null;
  }
  function example(cohort, key) {
    const record = named(cohort,key);
    if (!record || record.direction!==key) throw new Error("example");
    const [height,speed,fuel] = record.start;
    return {split:record.split,student:record.student,height,speed,fuel,step:40000,tick:0,trial:-1,
      arm:key==="live_only"?"peer":"live",order:record.paths[0].order,example:key};
  }
  function preferred(cohort) {
    const key = kinds.find(k=>named(cohort,k)?.band==="high") ?? kinds.find(k=>named(cohort,k));
    if (!key) throw new Error("no named case");
    return example(cohort,key);
  }
  function validate(s) {
    if (!/^(?:NH|SH)(?:0[1-9]|[12][0-9]|3[0-6])$/.test(s.split)) throw new Error("split");
    for (const [key,choices] of Object.entries(values)) {
      if (!choices.includes(s[key])) throw new Error(key);
    }
    for (const [key,[lo,hi]] of Object.entries(limits)) {
      if (!Number.isInteger(s[key]) || s[key]<lo || s[key]>hi) throw new Error(key);
    }
    if (s.step%2000) throw new Error("step");
    if (s.example) {
      const base = example(s.split.slice(0,2),s.example);
      if (["split","student","height","speed","fuel"].some(k=>s[k]!==base[k])) throw new Error("reference");
    }
    return Object.freeze({...s});
  }
  function decode(hash) {
    const params = new URLSearchParams(hash.replace(/^#/,""));
    const entered = {};
    for (const [k,v] of params) {
      if (!Object.hasOwn(manual,k) || Object.hasOwn(entered,k) || v.length>48) throw new Error("parameter");
      if (Object.hasOwn(limits,k)) {
        if (!/^-?(0|[1-9]\d*)$/.test(v)) throw new Error(k);
        entered[k] = Number(v);
      } else entered[k] = v;
    }
    const code = entered.split?.slice(0,2) || "NH";
    if (!["NH","SH"].includes(code)) throw new Error("cohort");
    const custom = ["split","student","height","speed","fuel"].some(k=>Object.hasOwn(entered,k));
    const choice = entered.example ? example(code,entered.example) : custom ? {} : preferred(code);
    return validate({...manual,...choice,...entered});
  }
  function encode(s) {
    const params = new URLSearchParams();
    for (const key of Object.keys(manual)) if (key!=="example" || s[key]) params.set(key,String(s[key]));
    return "#"+params;
  }
  function update(s,change) {
    const fresh = {...s,...change};
    const launch = ["split","student","height","speed","fuel"];
    if (!Object.hasOwn(change,"example") && launch.some(k=>s[k]!==fresh[k])) fresh.example = "";
    if ([...launch,"step","arm","order","example"].some(k=>s[k]!==fresh[k])) {
      if (!Object.hasOwn(change,"trial")) fresh.trial = -1;
      if (!Object.hasOwn(change,"tick")) fresh.tick = 0;
    }
    if (s.trial!==fresh.trial && !Object.hasOwn(change,"tick")) fresh.tick = 0;
    return validate(fresh);
  }
  return Object.freeze({named,example,preferred,decode,encode,update,validate,values});
}

async function altitudeStart() {
  "use strict";
  const id = name=>document.getElementById(name);
  const getLang = () => new URLSearchParams(location.hash.slice(1)).get("lang")==="en"?"en":"zh";
  let fatal = false;
  function fail(why, lang=getLang()) {
    fatal = true;
    id("content").hidden = true;
    id("content").inert = true;
    id("loading").hidden = true;
    id("language").hidden = true;
    id("links").replaceChildren();
    id("footer").replaceChildren();
    const {t,h3,p,button} = altitudeCommon(lang);
    const heading = {
      address:t("无法还原这些选择","Invalid reader settings"),
      browser:t("浏览器无法在本地核验文件","Local verification unavailable"),
      integrity:t("未通过完整性核验","Data verification failed"),
      history:t("未能核对学生练习记录","Could not verify practice history"),
      display:t("未能完成回放","Replay was interrupted")
    };
    const reason = {
      address:t("请检查地址里的拆分、起点、步数与动作顺序。","Check the split, launch, practice steps and priority in the URL."),
      browser:t("请用支持 Web Crypto 的新版浏览器从本地打开此文件。","Open the file locally in a recent browser with Web Crypto."),
      integrity:t("页面数据有缺失或变动。请重新核验发布文件。","Data are missing or changed. Check the published file."),
      history:t("练习题单或双人组摘要不符，不能把缺失记录当成空行。","The practice list or pair digest differs. Missing data cannot count as an unseen row."),
      display:t("未显示未经验证的结果。请从默认示例重新开始。","Unverified results are hidden. Restart at the default example.")
    };
    const more = why==="address"||why==="display" ? button("reset",t("回到默认示例","Reset to default"),()=>{
      const url = new URL(location.href);
      url.hash = "lang="+lang;
      location.replace(url.href);
      location.reload();
    },{class:"solid"}) : null;
    id("problem").replaceChildren(heading[why]?h3(heading[why]):h3(heading.display),
      p("",reason[why] || reason.display),...(more?[more]:[]));
    id("problem").hidden = false;
    document.documentElement.lang = lang==="zh"?"zh-CN":"en";
  }

  if (!globalThis.crypto?.subtle || !globalThis.TextEncoder || !globalThis.BigInt) return fail("browser");
  function insist(value) {
    if (!value) throw new Error("verification");
  }
  async function checksum(text) {
    const bytes = new TextEncoder().encode(text);
    return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
      value=>value.toString(16).padStart(2,"0")).join("");
  }
  function meta(key) {
    return document.querySelector('meta[name="'+key+'-sha256"]').content;
  }
  let data,resources,settings,initial,reportText;
  try {
    reportText = id("report").textContent;
    const aux = id("resources").textContent;
    insist(await checksum(reportText)===meta("report"));
    insist(await checksum(aux)===meta("resources"));
    data = JSON.parse(reportText);
    resources = JSON.parse(aux);
    insist(data.version==="034" && data.study==="1151" && resources.schema===1);
    for (const [parts, exact] of resources.numbers) {
      insist(parts.length && /^-?[0-9]+$/.test(exact));
      let obj=data;
      for (const part of parts.slice(0,-1)) {
        insist(Object.hasOwn(obj,part));
        obj = obj[part];
      }
      const last=parts.at(-1);
      insist(Object.hasOwn(obj,last) && Number(exact)===obj[last] && !Number.isSafeInteger(obj[last]));
      obj[last]=exact;
    }
    const x=data.primary;
    insist(x.matched && x.matched_splits===36 && x.denominator===150336000
      && x.live-x.peer===x.delta && x.rows.length===36 && x.buckets.length===5);
    for (const k of ["live","peer","delta"]) {
      insist(x.rows.reduce((n,row)=>n+row[k],0)===x[k]);
      insist(x.buckets.reduce((n,row)=>n+row[k]*row.weight,0)===x[k]);
      insist(data.panels.NH.bands.high.overall[k]===x[k]);
    }
    insist(x.signs.every((q,i)=>x.rows.filter(row=>Math.sign(row.delta)===1-i).length===q));
    const [lo,hi] = x.bootstrap.interval;
    const decision = lo>0 && x.signs[0]>=27?"gain":hi<0 && x.signs[2]>=27?"loss":"unresolved";
    insist(lo<=hi && decision===x.decision);
    const students = new Set();
    for (const code of ["NH","SH"]) {
      const panel=data.panels[code];
      insist(panel.cohort===code && Object.keys(panel.enrollment).length===36);
      for (const [split,entry] of Object.entries(panel.enrollment)) {
        insist(split.startsWith(code) && /^[a-f0-9]{64}$/.test(resources.holdouts[split]));
        insist(entry.seeds.length===20 && entry.seals.length===10);
        entry.seeds.forEach(seed=>students.add(seed));
      }
      insist(panel.bands.high.coordinates.rows.length===394);
    }
    insist(students.size===1440 && Object.keys(resources.tables).length===6);
    for (const [file,row] of Object.entries(resources.tables)) {
      insist(/^altitude_[a-z]+\.csv$/.test(file) && row.text.split("\n").length===row.rows+2);
      insist(await checksum(row.text)===row.sha256);
    }
    settings = altitudeSettings(data);
  } catch {
    return fail("integrity");
  }
  try {initial = settings.decode(location.hash);} catch {return fail("address");}

  const trainer = altitudeTrainer(), reader = altitudeReader();
  let cache = null, state = null, current = null, active = false, queued = null, ownHash = "";
  let attemptedPairs = 0, completedPairs = 0, painted = null;
  const compact = matchMedia("(max-width: 700px)");
  const narrowAnimations = matchMedia("(prefers-reduced-motion: reduce)");
  function go(section) {
    if (id(section)) id(section).scrollIntoView({block:"start",behavior:narrowAnimations.matches?"auto":"smooth"});
  }
  const nextPaint = () => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
  function busy(value,ui,split) {
    id("content").inert = value;
    id("content").setAttribute("aria-busy",String(value));
    id("loading").hidden = !value;
    if (value) {
      id("loading").textContent = ui.t("正在本地重建并核对 "+split+" 的双人组…",
        "Reconstructing and checking a student pair in "+split+" locally…");
    }
  }
  async function load(s, ui) {
    const panel = data.panels[s.split.slice(0,2)];
    const row = panel.enrollment[s.split];
    const index = Math.floor((s.student-1)/2), k=(s.student-1)%2;
    if (!cache || cache.split!==s.split || cache.index!==index) {
      busy(true,ui,s.split);
      await nextPaint();
      cache=null;
      document.body.dataset.pairAttempts=String(++attemptedPairs);
      const group = await trainer(s.split,row,data.profile,index);
      const held = await trainer.holdout(s.split,row,resources.holdouts[s.split]);
      cache = {group,held,index,split:s.split};
      document.body.dataset.verifiedPairs=String(++completedPairs);
    }
    const people=[cache.group[k],cache.group[k+2]];
    insist(people.every(x=>x.seed===row.seeds[s.student-1]));
    return {people,held:cache.held,binding:row.seals[index]};
  }

  function inspect(s,context) {
    const {people,held,binding} = context;
    const cohort=s.split.slice(0,2);
    const record = s.example ? settings.named(cohort,s.example) : null;
    if (record) {
      insist(record.seed===people[0].seed);
      reader.confirm(people,record);
    }
    const start=[s.height,s.speed,s.fuel];
    const result=reader.inspect(people,s.step/2000,start,s.order);
    const band=reader.band(start,result.possible,held);
    if (record) insist(record.band===band);
    return {...result,split:s.split,student:s.student,seed:people[0].seed,step:s.step,band,
      primary:cohort==="NH" && band==="high" && s.step===40000,binding,replay_steps:160000,
      ...(record?{selection_at_40000:s.example}:{})};
  }

  function remember() {
    const focus=document.activeElement?.id;
    const y=focus ? id(focus)?.getBoundingClientRect().top : null;
    const toggles=Array.from(document.querySelectorAll("details[open]"),x=>x.id);
    const regions=Array.from(document.querySelectorAll(".table-scroll"),x=>[x.scrollTop,x.scrollLeft]);
    return () => {
      for (const key of toggles) if (key && id(key)) id(key).open=true;
      document.querySelectorAll(".table-scroll").forEach((node,i)=>{
        if (regions[i]) [node.scrollTop,node.scrollLeft]=regions[i];
      });
      if (focus && id(focus)) {
        const node=id(focus);
        node.focus({preventScroll:true});
        if (Number.isFinite(y) && y>=0 && y<innerHeight) window.scrollBy(0,node.getBoundingClientRect().top-y);
      }
    };
  }
  function change(patch, jump="") {
    if (!state || fatal) return;
    try {void refresh(settings.update(state,patch),jump);} catch {fail("address",state.lang);}
  }
  function chooseCohort(code) {
    if (state.split.slice(0,2) === code) return;
    if (state.example) change(settings.preferred(code));
    else change({split:code+state.split.slice(2)});
  }
  function writeHash(s) {
    ownHash=settings.encode(s);
    if (location.hash===ownHash) return;
    try {history.replaceState(null,"",ownHash);}
    catch {location.hash=ownHash;}
  }
  function paint(ctx) {
    const {ui:u,state:s} = ctx;
    const {t,button,id} = u;
    document.documentElement.lang=s.lang==="zh"?"zh-CN":"en";
    document.title=t("从更高处出发","Starting higher")+" · AutoCurriculum 034";
    const lang=id("language");
    lang.lang=t("en","zh-CN");
    lang.textContent=t("English","中文");
    lang.hidden=false;
    id("skip").textContent=t("跳到结果","Skip to findings");
    id("links").setAttribute("aria-label",t("目录","Sections"));
    const pages = [["heights",t("高度","Heights")],["explorer",t("回放","Replay")],
      ["causes",t("失效","Losses")],["robustness",t("删减","Omissions")],
      ["diagnostics",t("探索","Probes")],["materials",t("下载","Data")]];
    id("links").replaceChildren(...pages.map(([k,v])=>button("nav-"+k,v,()=>go(k))));
    const fresh=!painted || painted.compact!==ctx.compact || painted.s.lang!==s.lang;
    const changed=(...keys)=>fresh || painted.cohort!==ctx.cohort || keys.some(k=>s[k]!==painted.s[k]);
    const front=altitudeOverview(ctx);
    if (fresh) front.findings();
    if (changed("height","chart")) front.heights();
    if (changed("split","student","height","speed","fuel","order","example","arm","trial","grid","tick","step")) {
      altitudeExplorer(ctx);
    }
    if (changed("partition","band")) altitudeMechanism(ctx);
    if (changed("condition","omit","height")) altitudeRobustness(ctx);
    if (changed("step")) altitudeDiagnostics(ctx);
    if (fresh || painted.completedPairs!==completedPairs) altitudeMaterials(ctx);
    painted={s,completedPairs,cohort:ctx.cohort,compact:ctx.compact};
    id("content").hidden=false;
    id("problem").hidden=true;
  }
  async function refresh(next,jump="") {
    if (fatal) return;
    if (active) {queued={next,jump};return;}
    active=true;
    const restoreFocus=remember();
    const ui=altitudeCommon(next.lang);
    let cause="history";
    try {
      const roster=await load(next,ui);
      cause="display";
      const keys=["split","student","step","height","speed","fuel","order","example"];
      const diff=!current || keys.some(k=>state[k]!==next[k]);
      if (diff) current=inspect(next,roster);
      const actual=current[next.arm];
      const trial=actual.replacements.find(r=>r.thrust===next.trial);
      const shown=trial ?? actual;
      if ((next.trial>=0 && !trial) || next.tick>shown.steps.length) {
        return fail("address",next.lang);
      }
      const at=next.tick || (trial ? actual.first_loss : actual.first_loss ?? current.first_difference ?? 1);
      const cohort=next.split.slice(0,2);
      const ctx={ui,state:next,cohort,panel:data.panels[cohort],data,resources,reportText,reportHash:meta("report"),
        settings,record:current,actual,trial,shown,at,change,chooseCohort,go,compact:compact.matches,completedPairs};
      state=next;
      paint(ctx);
      writeHash(next);
      busy(false,ui,next.split);
      restoreFocus();
      if (jump) go(jump);
    } catch {
      return fail(cause,next.lang);
    } finally {
      active=false;
      if (queued && !fatal) {
        const item=queued;
        queued=null;
        void refresh(item.next,item.jump);
      }
    }
  }
  id("language").addEventListener("click",()=>change({lang:state.lang==="zh"?"en":"zh"}));
  id("skip").addEventListener("click",event=>{event.preventDefault();id("content").focus();});
  document.querySelector("a.brand").addEventListener("click",event=>{
    event.preventDefault();
    window.scrollTo({top:0,behavior:narrowAnimations.matches?"auto":"smooth"});
  });
  window.addEventListener("hashchange",()=>{
    if (location.hash===ownHash || fatal) return;
    try {void refresh(settings.decode(location.hash));} catch {fail("address");}
  });
  compact.addEventListener("change",()=>{if (state && !fatal) void refresh(state);});
  await refresh(initial);
}

void altitudeStart();

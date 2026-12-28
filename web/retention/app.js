/* Wire the self-contained replay. Invalid addresses and corrupt inputs never become misses. */
"use strict";
(async () => {
  const M=globalThis.RetentionModel, L=globalThis.RetentionLocale;
  const V=globalThis.RetentionView, R=globalThis.RetentionResults;
  const {$,T,arm,steps}=L, player=V.player();
  let data, book, downloads, replay, plot, current=null, generation=0, notice=0;
  const toggle=()=>L.lang()==="zh"?"en":"zh";
  function message(text) {
    clearTimeout(notice);
    $("message").textContent=text;
    $("message").hidden=false;
    notice=setTimeout(()=>{$("message").hidden=true;},4500);
  }
  function jump(id) {
    const anchor=$(id);
    anchor.focus({preventScroll:true});
    anchor.scrollIntoView({block:"start",behavior:"instant"});
  }
  function fail(error, canReset) {
    generation++;
    current=null;
    player.clear();
    $("main").hidden=true;
    $("progress").hidden=true;
    $("viewer").setAttribute("aria-busy","false");
    $("unknown").hidden=false;
    $("error-title").textContent=T("无法核验本次回放","Cannot verify this replay");
    $("error-copy").textContent=T("请检查地址和本地文件。此情况记为未知，不会计入着陆失败。",
      "Check the address and local file. This observation is unknown and cannot be counted as a failed landing.");
    $("error").textContent=error.message;
    $("reset").hidden=!canReset;
    $("reset").textContent=T("返回核验过的示例","Return to a checked example");
    $("language").disabled=true;
    document.querySelectorAll("[data-jump]").forEach(x=>x.disabled=true);
  }
  function makeFile(name, bytes, mime) {
    const uri=URL.createObjectURL(new Blob([bytes],{type:mime}));
    const a=document.createElement("a");
    a.download=name;
    a.href=uri;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(()=>URL.revokeObjectURL(uri),3000);
  }
  function address() {
    return "retention.html"+M.fragment(current.selection,L.lang());
  }
  function recordHash() {
    const hash=M.fragment(current.selection,L.lang());
    if(location.hash!==hash) history.replaceState(null,"",hash);
  }
  function globalFigures() {
    R.header(data.summary);
    R.interpretation(data.summary,data.diagnostics);
    R.downloads(data,downloads);
    plot();
  }
  function refresh(mode,keep=false){
    const s=current.selection;
    V.filters(book,data,s);
    V.histories(current);
    player.configure(current,mode,keep);
    const which=arm(s.arm,s.vs==="joint");
    $("case-status").textContent=which+" · "+s.order+" · "+steps(s.frame)+T(" 步 · "," steps · ")+
      (current.series[s.arm].J[s.frame]?T("六序全成","all six passed"):T("未能六序全成","at least one failed"));
    recordHash();
  }
  function pending(active) {
    $("viewer").setAttribute("aria-busy",String(active));
    for(const id of ["copy","case-json","case-csv"]) $(id).disabled=active;
  }
  async function open(item, {mode,focus,example,recoverable=true}={}) {
    const task=++generation;
    pending(true);
    player.pause();
    try{
      const result=await replay(item);
      if(task!==generation)return;
      if(example) {
        const expected=data.diagnostics.case_checks[example];
        M.check(expected && await M.sha(M.encode(M.stable(result)))===expected.sha256,
                "example does not match the Python replay");
      }
      if(task!==generation)return;
      current=result;
      const first=$("main").hidden;
      $("progress").hidden=true;
      $("unknown").hidden=true;
      $("main").hidden=false;
      $("language").disabled=false;
      document.querySelectorAll("[data-jump]").forEach(x=>x.disabled=false);
      if(first)globalFigures();
      refresh(mode);
      if(focus)document.querySelector(focus)?.focus({preventScroll:true});
      pending(false);
    }catch(error){
      if(task===generation)fail(error,recoverable);
    }
  }
  const preset=key=>open(data.diagnostics.examples[key],{example:key,mode:false,recoverable:key!=="help"});
  function edit(change,focus=null) {
    if(!current)return;
    const item={...current.selection,...change};
    delete item.start;
    return open(item,{focus});
  }
  function switchPanel(vs){
    const s=current.selection;
    const prefix=vs==="joint"?"SC":"SH";
    const key=s.split.startsWith(prefix)?s.split:prefix+"01";
    const row=book.partitions[key], pos=key===s.split?[s.b,s.i]:row.starts[0];
    return edit({split:key,vs,arm:s.arm==="live"?"live":vs,seed:key===s.split?s.seed:row.seeds[0],b:pos[0],i:pos[1]});
  }
  function changeSplit(split){
    const row=book.partitions[split], s=current.selection;
    const index=book.partitions[s.split].seeds.indexOf(s.seed);
    const point=row.starts.find(r=>r[0]===s.b && r[1]===s.i) || row.starts.find(r=>r[2]===s.start[0]) || row.starts[0];
    return edit({split,seed:row.seeds[index],b:point[0],i:point[1]});
  }
  function connect() {
    document.querySelectorAll("[data-jump]").forEach(button=>button.onclick=()=>jump(button.dataset.jump));
    document.querySelectorAll("[data-example]").forEach(b=>b.onclick=()=>preset(b.dataset.example));
    $("more").onchange=e=>{if(e.target.value)preset(e.target.value);};
    $("interpretation").onclick=async e=>{
      const b=e.target.closest("button[data-case]");
      if(!b)return;
      await preset(b.dataset.case);
      if(current)jump("lab");
    };
    $("comparison").onchange=e=>switchPanel(e.target.value);
    $("split").onchange=e=>changeSplit(e.target.value);
    $("seed").onchange=e=>edit({seed:Number(e.target.value)});
    $("bucket").onchange=e=>{
      const b=Number(e.target.value), view=book.partitions[current.selection.split];
      edit({b,i:view.starts.find(r=>r[0]===b)[1]});
    };
    $("start").onchange=e=>edit({i:Number(e.target.value)});
    $("order").onchange=e=>edit({order:e.target.value});
    $("scope").onchange=e=>edit({scope:e.target.value});
    $("frame").oninput=e=>edit({frame:Number(e.target.value)});
    $("prev-frame").onclick=()=>edit({frame:current.selection.frame-1});
    $("next-frame").onclick=()=>edit({frame:current.selection.frame+1});
    V.bindGrids(edit);
    $("case-csv").onclick=()=>{
      if(current)makeFile("retention_case.csv",M.caseCsv(current),"text/csv;charset=utf-8");
    };
    $("case-json").onclick=()=>{
      if(current)makeFile("retention_flights.json",M.stable(current)+"\n","application/json;charset=utf-8");
    };
    $("files").onclick=async e=>{
      const button=e.target.closest("button[data-download]");
      if(!button)return;
      const name=button.dataset.download;
      button.disabled=true;
      try{
        const raw=await M.unpack(downloads[name]);
        makeFile(name,raw,name.endsWith(".json")?"application/json":"text/csv;charset=utf-8");
        message(T("已核对 ","Verified ")+name);
      }catch{
        message(T("文件校验失败，或浏览器不支持本地解压。未下载。","Unable to verify or decompress this file. No download."));
      }finally{button.disabled=false;}
    };
    $("copy").onclick=async()=>{
      const link=address();
      try{
        await navigator.clipboard.writeText(link);
        message(T("已复制相对地址，和同一份离线页搭配使用。","Relative address copied. Use it with the same offline file."));
      }catch{
        $("address").textContent=link;
        const range=document.createRange();
        range.selectNodeContents($("address"));
        const selection=getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        message(T("已选中地址，可手动复制。","Address selected for manual copying."));
      }
    };
    $("language").onclick=()=>{
      if(!current)return;
      L.language(toggle());
      refresh(undefined,true);
      globalFigures();
    };
    $("reset").onclick=()=>preset("help");
    window.addEventListener("hashchange",loadAddress);
  }
  async function loadAddress(){
    try{
      const {item,lang}=M.parse(location.hash);
      const changed=lang && L.lang()!==lang;
      L.language(lang);
      if(!item)await preset("help");
      else await open(item,{mode:false});
      if(changed && current)globalFigures();
    }catch(error){fail(error,true);}
  }
  try{
    L.language();
    $("language").disabled=true;
    data=await M.read("findings");
    book=await M.read("catalogue");
    downloads=await M.read("downloads");
    M.check(data.schema===1 && data.study==="1149" && data.summary.evidence.parts===52,
            "unexpected evidence series");
    M.checkCatalogue(book);
    replay=M.reader(book);
    plot=R.plot(data.summary);
    connect();
    await loadAddress();
  }catch(error){fail(error,false);}
})();

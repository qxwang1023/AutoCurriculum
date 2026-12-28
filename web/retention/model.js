/* Replay through the verified 031 decoder. Never fill missing observations. */
"use strict";
globalThis.RetentionModel = (() => {
  const F = globalThis.OrdersFlight, ORDERS = F.ORDERS;
  const FIELDS = ["split","seed","b","i","arm","vs","frame","scope","order"];
  const NUMERIC = ["seed","b","i","frame"];
  const WIDTHS = [107,89,71,53,35];
  function check(ok, message) {
    if (!ok) throw new Error(message);
  }
  const encode = text => new TextEncoder().encode(text);
  async function sha(data) {
    const value = await globalThis.crypto.subtle.digest("SHA-256", data);
    return Array.from(new Uint8Array(value), b => b.toString(16).padStart(2,"0")).join("");
  }
  function stable(obj) {
    if (Array.isArray(obj)) return "[" + obj.map(stable).join(",") + "]";
    if (obj && typeof obj === "object") {
      return "{" + Object.keys(obj).sort().map(k => JSON.stringify(k)+":"+stable(obj[k])).join(",") + "}";
    }
    return JSON.stringify(obj);
  }
  async function read(key) {
    const scripts = document.querySelectorAll('script[type="application/json"]#'+key);
    const meta = document.querySelectorAll('meta[name="'+key+'-sha256"]');
    check(scripts.length === 1 && meta.length === 1, "missing data block "+key);
    const raw = scripts[0].textContent;
    check(await sha(encode(raw)) === meta[0].content, "changed data block "+key);
    return JSON.parse(raw);
  }
  function checkCatalogue(book) {
    const keys = Object.keys(book.partitions);
    check(keys.length === 52, "partition count");
    for (const panel of ["SH","SC"]) {
      const challenge = panel === "SC";
      for (let k=1; k<=(challenge?16:36); k++) {
        const name = panel+String(k).padStart(2,"0");
        const row = book.partitions[name];
        check(row?.arms.join(",") === (challenge?"live,joint":"live,peer,clock"), "arm list");
        check(row.seeds.length === (challenge?6:20) && new Set(row.seeds).size === row.seeds.length &&
              row.seeds.every(Number.isSafeInteger) && row.packets.length*2 === row.seeds.length, "students");
        check(row.starts.length === (challenge?2:355), "launch count");
        const slot = new Set(), coordinates=new Set();
        row.starts.forEach(([b,i,h,v,f], j) => {
          check([b,i,h,v,f].every(Number.isSafeInteger) && b>=1 && b<=5 && i>=0 && i<WIDTHS[b-1] &&
                h>=1 && h<=40 && v>=-32 && v<=31 && f>=0 && f<=24 &&
                !slot.has(b+":"+i) && !coordinates.has([h,v,f].join()), "launch");
          slot.add(b+":"+i);
          coordinates.add([h,v,f].join());
          if (challenge) check(b===5 && h===14+j && v===-4 && f===8, "challenge coordinates");
        });
      }
    }
  }
  function parse(hash) {
    const params = new URLSearchParams(hash.replace(/^#/,""));
    const fields = {}, seen = new Set();
    for (const [k,v] of params) {
      check(!seen.has(k) && (FIELDS.includes(k) || k==="lang"), "address fields");
      seen.add(k);
      if (k === "lang") {
        check(v==="zh" || v==="en", "language");
        continue;
      }
      if (NUMERIC.includes(k)) {
        check(/^(0|[1-9]\d*)$/.test(v) && Number.isSafeInteger(Number(v)), "numeric address");
        fields[k] = Number(v);
      } else fields[k] = v;
    }
    check(!Object.keys(fields).length || FIELDS.every(k => k in fields), "incomplete address");
    return {lang:params.get("lang"), item:Object.keys(fields).length ? fields : null};
  }
  function fragment(item, lang) {
    const params = new URLSearchParams(FIELDS.map(k => [k,String(item[k])]));
    if (lang) params.set("lang",lang);
    return "#"+params.toString();
  }
  function normalize(book, address) {
    const item = Object.fromEntries(FIELDS.map(k=>[k,address[k]]));
    const {split,seed,b,i,frame,arm,order,scope} = item;
    check(Object.hasOwn(book.partitions,split), "unknown split");
    const view = book.partitions[split];
    if (item.vs === undefined) item.vs = arm==="clock"?"clock":view.arms[1];
    check(view.arms.slice(1).includes(item.vs) && (arm==="live" || arm===item.vs), "comparison");
    check(view.seeds.includes(seed), "student");
    check(F.SCOPES.includes(scope) && ORDERS.includes(order), "scope or order");
    check(Number.isInteger(frame) && frame>=0 && frame<=20, "frame");
    const origin = view.starts.find(r=>r[0]===b && r[1]===i);
    check(origin, "launch outside panel");
    item.start = origin.slice(2);
    if (address.start) check(stable(address.start)===stable(item.start), "coordinates changed");
    return item;
  }
  function timeline(masks) {
    check(masks.length===21 && masks.every(x=>Number.isInteger(x) && x>=0 && x<=63),
          "incomplete history");
    const J = masks.map(m=>Number(m===63));
    const last = J.lastIndexOf(0);
    const S = J.map((_,i)=>Number(i>last));
    let first=null;
    const losses=[], recoveries=[];
    J.forEach((hit,t)=>{
      if (hit && first===null) first=t;
      else if (hit && !J[t-1]) recoveries.push(t);
      if (t && J[t-1] && !hit) losses.push(t);
    });
    return {masks,J,S,first,durable:last===20?null:last+1,losses,recoveries,last_loss:losses.at(-1)??null};
  }
  function change(a,b) {
    for (let k=0;k<Math.min(a.moves.length,b.moves.length);k++) {
      const x=a.moves[k], y=b.moves[k];
      check(x.tick===y.tick && x.state.every((v,j)=>v===y.state[j]), "state before divergence");
      if (x.action!==y.action) return x.tick;
    }
    check(a.moves.length===b.moves.length && a.terminal===b.terminal, "unequal flight tails");
    return null;
  }
  function history(rows,key,item) {
    const masks=[], paths={};
    for (let t=0;t<=20;t++) {
      const read = F.policy(rows,key,t);
      let mask=0;
      ORDERS.forEach((code,j)=>{
        const path=F.fly(read,item.start,item.scope,code);
        if (path.terminal==="soft") mask|=1<<j;
        if (t===item.frame) paths[code]=path;
      });
      masks.push(mask);
    }
    const diffs = ORDERS.map(k=>change(paths["012"],paths[k]));
    const ticks = diffs.filter(x=>x!==null);
    return {...timeline(masks),paths,first_order:ticks.length?Math.min(...ticks):null,
            first_selected:diffs[ORDERS.indexOf(item.order)]};
  }
  function reader(book) {
    const keys = {live:F.fuelKey(book.fuel.live),joint:F.fuelKey(book.fuel.joint)};
    let active=null;
    return async function replay(address) {
      const item = normalize(book,address), view=book.partitions[item.split];
      const student=view.seeds.indexOf(item.seed);
      const packet=view.packets[Math.floor(student/2)];
      if (active?.packet!==packet) {
        await F.authenticate(packet);
        active={packet,rows:F.decode(packet.data,view.arms.length*2)};
      }
      const arms=["live",item.vs], series={};
      for (const arm of arms) {
        const key=keys[arm==="joint"?"joint":"live"];
        const member=active.rows[view.arms.indexOf(arm)*2+student%2];
        series[arm]=history(member,key,item);
      }
      const [a,b]=arms.map(arm=>series[arm].paths[item.order]);
      return {study:"1149",selection:item,arms,series,first_between:change(a,b)};
    };
  }
  async function unpack(item) {
    check(item && Number.isSafeInteger(item.bytes) && item.bytes>0 && item.bytes<=25e6, "file size");
    const bytes=Uint8Array.from(atob(item.deflate),ch=>ch.charCodeAt(0));
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
    const reader=stream.getReader(), raw=new Uint8Array(item.bytes);
    let offset=0;
    for (;;) {
      const {value,done}=await reader.read();
      if(done)break;
      check(offset+value.length<=item.bytes, "download too long");
      raw.set(value,offset);
      offset+=value.length;
    }
    check(offset===item.bytes && await sha(raw)===item.sha256, "changed download");
    return raw;
  }
  function caseCsv(result) {
    const s=result.selection;
    const rows=[["split","seed","bucket","index0","height","velocity","fuel","scope","arm",
                 "steps",...ORDERS,"J","S","first","loss","recovery","durable"]];
    for (const arm of result.arms) {
      const q=result.series[arm];
      q.masks.forEach((word,t)=>rows.push([s.split,s.seed,s.b,s.i,...s.start,s.scope,arm,t*2000,
        ...ORDERS.map((_,i)=>(word>>i)&1),q.J[t],q.S[t],Number(q.first===t),Number(q.losses.includes(t)),
        Number(q.recoveries.includes(t)),Number(q.durable===t)]));
    }
    return rows.map(r=>r.join(",")).join("\n")+"\n";
  }
  return Object.freeze({FIELDS,ORDERS,check,encode,sha,stable,read,checkCatalogue,parse,fragment,normalize,
                        timeline,change,history,reader,unpack,caseCsv});
})();

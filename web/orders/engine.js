/* Standalone decoder and deterministic flight model. No network or learning. */
"use strict";
globalThis.OrdersFlight = (() => {
  const LOW = 8388608, SCALE = 32768;
  const ORDERS = ["012","021","102","120","201","210"];
  const SCOPES = ["empty","tie","both"];
  const legal = f => f === 0 ? [0] : f === 1 ? [0,1] : [0,1,2];
  const kind = m => !m ? "empty" : (m & (m-1)) ? "tie" : "strict";
  function check(ok, why) {
    if (!ok) throw new Error(why);
  }
  function valid(m, f) {
    return Number.isInteger(m) && 0 < m && m < 2 ** (1+Math.min(2,f));
  }
  function ruleID(scope, order) {
    check(ORDERS.includes(order) && SCOPES.includes(scope), "order");
    return order === "012" ? 0 : 5*SCOPES.indexOf(scope) + ORDERS.indexOf(order);
  }
  class Reader {
    constructor(encoded) {
      const data = atob(encoded);
      this.bytes = Uint8Array.from(data, c => c.charCodeAt(0));
      this.pos = 4;
      this.value = new DataView(this.bytes.buffer).getUint32(0);
      check(this.value >= LOW && this.value < LOW * 256, "initial state");
      this.contexts = new Map();
    }
    take(left, right) {
      const point = this.value % SCALE;
      check(left <= point && point < right, "symbol width");
      this.value = Math.floor(this.value/SCALE) * (right-left) + point-left;
      while (this.value < LOW) {
        check(this.pos < this.bytes.length, "truncated policy");
        this.value = this.value * 256 + this.bytes[this.pos++];
      }
    }
    octet() {
      const digit = Math.floor((this.value%SCALE)/128);
      this.take(digit*128, (digit+1)*128);
      return digit;
    }
    symbol(context, length) {
      let counts = this.contexts.get(context);
      if (!counts) {
        counts = Uint32Array.from({length: length+1}, (_,i) => i);
        this.contexts.set(context, counts);
      }
      const n = counts[length];
      const target = Math.floor(((this.value % SCALE + 1) * n - 1) / SCALE);
      let i = 0;
      while (i < length && counts[i+1] <= target) i++;
      check(i < length, "symbol");
      this.take(Math.floor(counts[i]*SCALE/n), Math.floor(counts[i+1]*SCALE/n));
      for (let j=i+1; j<=length; j++) counts[j]+=2;
      if (n+2 >= 32767) {
        let raw=0, sum=0;
        for (let j=1; j<=length; j++) {
          sum += Math.ceil((counts[j]-raw)/2);
          raw = counts[j];
          counts[j] = sum;
        }
      }
      return i;
    }
    student() {
      let key=0;
      const rows = new Map();
      for (;;) {
        let gap = this.symbol(key%8, 17);
        if (!gap) return rows;
        if (gap===16) {
          gap=256*this.octet()+this.octet();
          check(gap>=16, "state delta");
        }
        key += gap;
        const h = Math.floor(key/512), v = Math.floor(key/8)%64-32, g=key%8;
        check(h>0 && h<=40 && g<6 && rows.size<40*64*6, "row range");
        const region = g + (v < -4 ? 0 : v <= 0 ? 6 : 12);
        const masks = new Uint8Array(22);
        let step=0, last=0;
        for (;;) {
          const dt = this.symbol(16+region*8+last, 21);
          if (dt===0) break;
          step += dt;
          const m = 1+this.symbol(256+region*16+last*2+Number(dt===1), 7);
          check(step<=20 && valid(m,g) && m!==last, "stored mask");
          if (!last) masks[21]=step; // first allocation time, separate from decision masks
          masks.fill(m,step,21);
          last=m;
        }
        check(step!==0, "row without observations");
        rows.set(key,masks);
      }
    }
  }
  function decode(data, count) {
    check(Number.isInteger(count) && count>0 && count<=16 && data.length<=500000, "dyad");
    const stream=new Reader(data);
    const students=Array.from({length:count}, () => stream.student());
    check(stream.pos===stream.bytes.length && stream.value===LOW, "incomplete decoding");
    return students;
  }
  async function authenticate(packet) {
    check(typeof packet?.data === "string" && packet.data.length<=500000 && packet.sha?.length===64,
          "missing packet");
    const raw=new TextEncoder().encode(packet.data);
    const digest=await globalThis.crypto.subtle.digest("SHA-256",raw);
    const hex=Array.from(new Uint8Array(digest), x=>x.toString(16).padStart(2,"0")).join("");
    check(hex===packet.sha, "damaged policy");
  }
  function fuelKey(spec) {
    check(["energy","neighbor","empirical"].includes(spec.kind), "map");
    const cuts = new Map((spec.cuts||[]).map(([h,v,t])=>[h*64+v+32,t]));
    const links = new Map((spec.links||[]).map(([h,v,f,g])=>[(h*64+v+32)*25+f,g]));
    return (h,v,f) => {
      check(Number.isInteger(h) && Number.isInteger(v) && Number.isInteger(f) &&
            h>=1 && h<=40 && v>=-32 && v<=31 && f>=0 && f<=24, "state outside domain");
      const hv=h*64+v+32;
      let g=links.get(hv*25+f);
      if (g===undefined) {
        const high=cuts.has(hv) ? f>=cuts.get(hv) : (f+2)**2>4*h+2*v*v;
        g=f<4 ? f : high ? 5 : 4;
      }
      check(Number.isInteger(g) && g>=0 && g<=5 && Math.min(2,g)===Math.min(2,f), "illegal map");
      return hv*8+g;
    };
  }
  function policy(rows,key,tick) {
    check(rows instanceof Map && Number.isInteger(tick) && tick>=0 && tick<=20, "unknown frame");
    return (h,v,f) => {
      const address=key(h,v,f);
      if (!rows.has(address)) return 0;
      const series=rows.get(address);
      check(series?.length===22 && series[21]>=1 && series[21]<=20, "unknown allocation");
      if (tick<series[21]) {
        check(series[tick]===0, "premature mask");
        return 0;
      }
      check(valid(series[tick],f), "corrupt row");
      return series[tick];
    };
  }

  function eligible(m,f) {
    check(Number.isInteger(f) && f>=0 && (m===0 || valid(m,f)), "illegal choices");
    return legal(f).filter(a => !m || m & (1<<a));
  }
  function select(m,f,scope,order) {
    const options=eligible(m,f);
    if (options.length===1 || scope!=="both" && scope!==kind(m)) return options[0];
    for (const a of order) if (options.includes(Number(a))) return Number(a);
    throw new Error("no winner");
  }
  function step(h,v,f,a,left) {
    check(Number.isInteger(a) && a>=0 && a<=2 && a<=f && left>0 && h>0 && h<=40,"invalid move");
    v+=a-1;
    h+=v;
    const end=h<=0 ? (v>=-1 ? "soft" : "crash") : h>40 ? "escape" : left===1 ? "timeout" : "";
    return [[Math.max(0,h),v,f-a],end];
  }
  function fly(read,start,scope="both",order="012",once=null) {
    ruleID(scope,order);
    let state=start;
    const moves=[];
    for (let t=1; t<=24; t++) {
      const m=read(...state), f=state[2], left=25-t;
      let action=select(m,f,scope,order);
      if (once && t===once.tick) {
        check(eligible(m,f).includes(once.action), "ineligible override");
        action=once.action;
      }
      const [after,end]=step(...state,action,left);
      moves.push({tick:t,left,state,mask:m,action,after,end});
      state=after;
      if (end) {
        check(!once || t>=once.tick,"override past end");
        return {moves,terminal:end};
      }
    }
    throw new Error("no terminal state");
  }
  // Diagnostics are called only after the flight actions have been fixed.
  const costs=new Map();
  function required(h,v,left) {
    if (h<=0) return v>=-1 ? 0 : Infinity;
    if (h>40 || left<=0) return Infinity;
    const k=(h*128+v+64)*25+left;
    if (!costs.has(k)) {
      let best=Infinity;
      for (let a=0; a<=2; a++) {
        const w=v+a-1;
        best=Math.min(best,a+required(h+w,w,left-1));
      }
      costs.set(k,best);
    }
    return costs.get(k);
  }
  function diagnose(path) {
    let lost=null;
    for (const row of path.moves) {
      const [h,v,f]=row.state;
      row.evidence=kind(row.mask);
      row.legal=legal(f);
      row.eligible=eligible(row.mask,f);
      row.viable=row.legal.filter(a=>a+required(h+v+a-1,v+a-1,row.left-1)<=f);
      if (lost===null && !row.viable.includes(row.action)) lost=row.tick;
    }
    check((lost===null)===(path.terminal==="soft"),"reachability disagreement");
    path.lost=lost;
    return path;
  }
  function compare(read,start,scope,order) {
    const original=fly(read,start), changed=fly(read,start,scope,order);
    const first=changed.moves.find((x,i) => x.action!==original.moves[i]?.action);
    const once=first ? fly(read,start,"both","012",first) : null;
    return {original:diagnose(original),changed:diagnose(changed),
            once:once && diagnose(once),first:first?.tick ?? null};
  }
  function probability(read,start) {
    const cache=new Map();
    function value(h,v,f,left) {
      const k=((h*64+v+32)*25+f)*25+left;
      if (cache.has(k)) return cache.get(k);
      const choices=eligible(read(h,v,f),f);
      let sum=0n;
      for (const a of choices) {
        const [after,end]=step(h,v,f,a,left);
        if (end==="soft") sum+=6n**BigInt(left-1);
        if (!end) sum+=value(...after,left-1);
      }
      const n=sum*(6n / BigInt(choices.length));
      cache.set(k,n);
      return n;
    }
    return value(...start,24);
  }
  return Object.freeze({ORDERS,SCOPES,kind,ruleID,decode,authenticate,fuelKey,policy,eligible,
                        select,step,fly,compare,probability,diagnose});
})();

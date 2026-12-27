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
  // After the two flights finish, revert to 012 at each actual override on
  // the alternative path. Re-query all suffix states using the original clock.
  function prefixes(read,{original,changed,first,once}) {
    const series=[];
    let previous=original.terminal;
    for(const row of changed.moves){
      const base=select(row.mask,row.state[2],"both","012");
      if(base===row.action)continue;
      let state=row.after,end=row.end;
      for(let left=row.left-1;!end && left>0;left--){
        const a=select(read(...state),state[2],"both","012");
        [state,end]=step(...state,a,left);
      }
      check(!!end,"unterminated suffix");
      const difference=Number(end==="soft")-Number(previous==="soft");
      series.push({tick:row.tick,state:row.state,mask:row.mask,base,action:row.action,terminal:end,difference});
      previous=end;
    }
    check((series[0]?.tick??null)===first && series[0]?.terminal===once?.terminal,"prefix mismatch");
    check(previous===changed.terminal,"final prefix mismatch");
    return series;
  }
  // The same launch under all 16 distinct conditions, keeping failure types.
  function outcomes(read,start){
    const original=fly(read,start).terminal;
    const yes=end=>Number(end==="soft");
    return ORDERS.map(order=>{
      const row={order};
      for(const scope of SCOPES)row[scope]=order==="012"?original:fly(read,start,scope,order).terminal;
      row.interaction=yes(row.both)-yes(row.empty)-yes(row.tie)+yes(original);
      return row;
    });
  }
  // After an observed flip only. Keep the cheapest, then earliest, prefix reaching
  // each state at a fixed depth. Each changed action is a choice the student offered.
  function minimum(read,start,scope,order,landed) {
    function earlier(candidate,previous){
      if(!previous)return true;
      if(previous.length!==candidate.length)return candidate.length<previous.length;
      for(let i=0;i<candidate.length;i++){
        if(candidate[i][0]!==previous[i][0])return candidate[i][0]<previous[i][0];
        if(candidate[i][1]!==previous[i][1])return candidate[i][1]<previous[i][1];
      }
      return false;
    }
    let best=null,layer=[{state:start,trace:[]}];
    for(let t=1;t<=24 && layer.length;t++){
      const next=new Map();
      for(const {state,trace} of layer){
        const m=read(...state),f=state[2],a=select(m,f,"both","012"),b=select(m,f,scope,order);
        for(const move of a===b?[a]:[a,b]){
          const trial=move===a?trace:trace.concat([[t,move]]);
          if(best && !earlier(trial,best))continue;
          const [child,end]=step(...state,move,25-t);
          if(end){
            if((end==="soft")===landed && earlier(trial,best))best=trial;
          }else{
            const k=child.join(",");
            if(earlier(trial,next.get(k)?.trace))next.set(k,{state:child,trace:trial});
          }
        }
      }
      layer=Array.from(next.values());
    }
    return best;
  }
  function probability(read,start,scope="both") {
    check(SCOPES.includes(scope),"unknown randomization scope");
    const cache=new Map();
    function value(h,v,f,left) {
      const k=((h*64+v+32)*25+f)*25+left;
      if (cache.has(k)) return cache.get(k);
      const m=read(h,v,f),legal=eligible(m,f);
      const choices=scope==="both" || scope===kind(m)?legal:legal.slice(0,1);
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
  // Minimum changes to the lowest eligible action, within the support of fresh draws.
  // No action outside the policy's eligible set can enter the search.
  function eligibleWitness(read,start,goal) {
    check(typeof goal==="boolean","binary target");
    const cache=new Map();
    function solve(state,left){
      const id=state.join()+","+left;
      if(cache.has(id))return cache.get(id);
      const options=eligible(read(...state),state[2]),base=options[0];
      let n=Infinity,choice=null;
      for(const a of options){
        const [dest,last]=step(...state,a,left);
        const remaining=last?((last==="soft")===goal?0:Infinity):solve(dest,left-1).n;
        if(!Number.isFinite(remaining))continue;
        const value=remaining+Number(a!==base);
        // At equal cost, the first changed tick comes first, then the lower thrust.
        if(value<n || (value===n && choice===base && a!==base)){
          n=value;choice=a;
        }
      }
      const result={n,choice};cache.set(id,result);return result;
    }
    const best=solve(start,24);
    if(!Number.isFinite(best.n))return null;
    const route=[];
    let point=start;
    for(let t=1;t<=24;t++){
      const {choice}=solve(point,25-t);
      const m=read(...point),options=eligible(m,point[2]);
      check(options.includes(choice),"unavailable choice");
      if(choice!==options[0])route.push([t,point,m,options[0],choice]);
      const [next,last]=step(...point,choice,25-t);
      if(last){
        check((last==="soft")===goal && route.length===best.n,"incorrect support witness");
        return route;
      }
      point=next;
    }
    throw new Error("missing support terminal");
  }
  // Physics-only count after flight. Integer touchdown forces final velocity -1,
  // so a successful t-step continuation spends exactly t-v-1. Nonnegative costs
  // make t <= f+v+1 sufficient for affordability at every earlier prefix.
  const lengths=new Map();
  function safePaths(h,v,limit) {
    if(h<=0)return v>=-1?[1,1]:[0,0];
    if(h>40 || limit<1)return [0,0];
    const key=((h*128+v+64)*25)+limit;
    if(lengths.has(key))return lengths.get(key);
    let n=0,times=0;
    for(let thrust=0;thrust<=2;thrust++){
      const w=v+thrust-1;
      const [x,bits]=safePaths(h+w,w,limit-1);
      n+=x;times|=bits<<1;
    }
    const pair=[n,times];
    lengths.set(key,pair);
    return pair;
  }
  function continuations(state,left){
    const [h,v,f]=state;
    check(state.length===3 && [h,v,f,left].every(Number.isInteger) && h>=1 && h<=40 &&
          v>=-32 && v<=31 && f>=0 && f<=24 && left>0 && left<=24,"physical state");
    const limit=Math.min(left,f+v+1);
    const counts=[],actions=[];
    let times=0,total=0;
    for(const a of legal(f)){
      const w=v+a-1;
      const [n,bits]=limit>0?safePaths(h+w,w,limit-1):[0,0];
      if(n)actions.push(a);
      counts.push(n);total+=n;times|=bits<<1;
    }
    check(Number.isSafeInteger(total) && total>=0 && total<=3**left,"invalid continuation count");
    return {counts,total,times,actions};
  }
  function scoreStudent(read,starts,scope,order,metric,selected) {
    // The two SC launches are a within-student intersection. SH uses five equal weights.
    const stress=metric!=="landing",widths=[107,89,71,53,35];
    const scale=stress?1:5*widths.reduce((a,b)=>a*b,1);
    const buckets=stress?[1,1]:widths;
    const counts=buckets.map(()=>0),hits=buckets.map(()=>0);
    let current=null,unique=1;
    for(let i=0;i<starts.length;i++){
      const [b,k,...state]=starts[i];
      const p=fly(read,state,scope,order);
      const lane=stress?i:b-1;
      check(lane>=0 && lane<buckets.length && (stress?state.join()===[14+i,-4,8].join():k===counts[lane]),"launch list");
      counts[lane]++;
      hits[lane]+=Number(p.terminal==="soft");
      if(i===selected)current=p.terminal;
      if(stress && kind(p.moves[0].mask)!=="strict")unique=0;
    }
    check(current!==null && buckets.every((w,i)=>counts[i]===w),"incomplete student");
    const [x,y]=hits;
    const score=stress ? ({h14:x,h15:y,both:x*y,firm:x*y*unique})[metric]:
         hits.reduce((v,num,i)=>v+num*(scale/(5*buckets[i])),0);
    check(Number.isSafeInteger(score) && score>=0 && score<=scale,"unavailable student score");
    return {hits,score,scale,current};
  }
  // In a deployment the same draw applies to every partition and to both arms.
  // Keep exact integers until display, especially when a break-even point is selected.
  function mixture(base,other,n,d) {
    const valid=Number.isSafeInteger;
    check(valid(n)&&valid(d)&&0<=n&&n<=d&&d>0,"invalid deployment probability");
    check(base.split.length===other.split.length && base.split.length>0,"unpaired partitions");
    const blend=(x,y)=>{
      check(valid(x)&&valid(y),"inexact partition score");
      return BigInt(d-n)*BigInt(x)+BigInt(n)*BigInt(y);
    };
    const values=base.split.map((x,i)=>blend(x,other.split[i]));
    const total=blend(base.delta,other.delta);
    check(values.reduce((a,b)=>a+b,0n)===total,"uncounted partition");
    const count=x=>[x.filter(v=>v>0).length,x.filter(v=>v===0n).length,x.filter(v=>v<0).length];
    const interval=base.interval.map((q,k)=>Number(blend(q,other.interval[k]))/d);
    const expected=Number(blend(base.split.filter(x=>x>0).length,other.split.filter(x=>x>0).length))/d;
    return {delta:Number(total)/d,interval,expected,signs:count(values),
            bySplit:values.map(x=>x>0n?1:x<0n?-1:0)};
  }
  function mixtureKnots(base,other) {
    const table=new Map();
    const left=[base.delta,...base.split], right=[other.delta,...other.split];
    check(left.length===right.length,"unpaired partitions");
    for(let i=0;i<left.length;i++){
      const a=left[i],b=right[i];
      check(Number.isSafeInteger(a)&&Number.isSafeInteger(b)&&Number.isSafeInteger(a-b),"inexact knot");
      if(a===b || (a>0 && b>0) || (a<0 && b<0))continue;
      let t=Math.abs(a),u=Math.abs(a-b);
      while(u){const next=t%u;t=u;u=next;}
      const n=Math.abs(a)/t, d=Math.abs(a-b)/t, key=n+"/"+d;
      if(!table.has(key))table.set(key,{n,d,mean:false,partitions:[]});
      if(i===0)table.get(key).mean=true;
      else table.get(key).partitions.push(i-1);
    }
    return [...table.values()].sort((a,b)=>{
      const cross=BigInt(a.n)*BigInt(b.d)-BigInt(a.d)*BigInt(b.n);
      return cross<0n?-1:cross>0n?1:0;
    });
  }
  return Object.freeze({ORDERS,SCOPES,kind,ruleID,decode,authenticate,fuelKey,policy,eligible,
                        mixture,mixtureKnots,eligibleWitness,
                        select,step,fly,compare,prefixes,outcomes,probability,diagnose,scoreStudent,continuations,minimum});
})();

/* Reconcile all ten downloads, including exact reweighting after omissions. */
"use strict";
globalThis.ReplicationTables = (() => {
  const M = ReplicationMath;
  const {ensure, signs, equal, unit, widths, orders, denominator} = M;
  const keys = ["early","final","area_J","area_S"];
  const metrics = [...keys,"B5","worst","decline"];
  const events = ["ever","lost","recovered","lost_again","never","unattained",
    "lost_no_recovery","recovered_then_failed"];
  const votes = ["wins","ties","losses"];
  const matching = ["draw_tv","draw_gap","step_tv","step_gap","overlap","task_tv"];
  const names = Array.from({length:36}, (_,i) => "NH"+String(i+1).padStart(2,"0"));
  const mass = denominator / 720;
  const weight = i => unit / widths[i];
  const scale = k => k.startsWith("area_") ? 40 : 1;
  const sum = xs => xs.reduce((s,x) => s+x, 0);
  const point = (a,k) => k==="early" ? a.curves[3].J :
    k==="final" ? a.curves[20].J : a.areas[k.slice(-1)];
  const cell = x => x == null ? "" : typeof x === "boolean" ? String(+x) : String(x);

  // These exports contain only simple, unquoted text fields and decimal numbers.
  function grid(files, name, fields) {
    const text = files["replication_"+name+".csv"];
    ensure(typeof text === "string" && text.endsWith("\n") && !/[\r"]/.test(text),name+" format");
    const [header,...lines] = text.slice(0,-1).split("\n");
    ensure(header === fields.join(",") && lines.length>0,name+" columns");
    return lines.map((line,i) => {
      const row = line.split(",");
      ensure(row.length === fields.length,name+" row "+i);
      return row;
    });
  }
  function exact(actual, expected, where) {
    ensure(actual && equal(actual,expected.map(cell)),where);
  }
  function number(s, low, high) {
    const x = Number(s);
    ensure(Number.isSafeInteger(x) && x>=low && x<=high && String(x)===s,"invalid integer cell");
    return x;
  }
  function fraction(n, d, x, y) {
    ensure(/^(0|-?[1-9][0-9]*)$/.test(n) && /^[1-9][0-9]*$/.test(d) &&
      BigInt(n)*y === x*BigInt(d), "omission fraction");
    let p = BigInt(n), q = BigInt(d);
    if (p < 0n) p = -p;
    while (q) [p,q] = [q,p%q];
    ensure(p === 1n, "unreduced omission fraction");
  }

  function students(data, files, panels) {
    const sides = ["live", ...panels.map(([arm]) => arm)];
    const fields = [...metrics,"first_three_steps"];
    const rows = grid(files,"students", ["split","member","seed","dyad","partner","denominator",
      "area_denominator", ...sides.flatMap(a => fields.map(k => a+"_"+k))]);
    ensure(rows.length === 720 && new Set(rows.map(r => r[2])).size === 720,"student count");
    const people = rows.map((r,i) => {
      const seed = number(r[2],5300000000,6299999999);
      exact(r.slice(0,7),[names[Math.floor(i/20)],1+i%20,seed,1+Math.floor((i%20)/2),
        rows[i^1][2],mass,40*mass],"students and donors");
      const student = {seed};
      sides.forEach((arm,j) => {
        const obj = {}, first = 7+j*fields.length;
        for (const [q,k] of metrics.entries()) obj[k]=number(r[first+q],0,mass*scale(k));
        const t = r[first+metrics.length];
        obj.when = t === "unattained" ? 19 : number(t,0,36000)/2000;
        ensure(Number.isInteger(obj.when) && obj.worst<=obj.final && obj.worst<=obj.B5 &&
          obj.area_S<=obj.area_J && obj.final+obj.decline<=mass, "student range");
        student[arm] = obj;
      });
      return student;
    });
    for (const [control,a] of panels) {
      for (const arm of ["live",control]) {
        const counts = Array(20).fill(0);
        for (const r of people) counts[r[arm].when]++;
        ensure(equal(counts,a.students[arm].first_three),"student acquisition");
      }
      for (const k of metrics) {
        const rec = a.students[k];
        const left = people.map(r => r.live[k]), right = people.map(r => r[control][k]);
        const differences = left.map((x,j) => x-right[j]);
        ensure(sum(left) === rec.a && sum(right) === rec.b && sum(differences) === rec.delta &&
          rec.denominator === denominator*scale(k) && equal(signs(differences),rec.signs),"student totals");
        if (!keys.includes(k)) continue;
        const paired = point(a,k);
        ensure([paired.a,paired.b].every((v,j) => v === [rec.a,rec.b][j]),"student curve");
        for (const [j,gap] of paired.split.entries()) {
          const section = values => values.slice(j*20,j*20+20);
          ensure(sum(section(differences)) === gap,"split from students");
          if (control === "peer" && k === "final") {
            const primary = data.primary.rows[j];
            ensure(primary.live === sum(section(left)) && primary.peer === sum(section(right)) &&
              equal(signs(section(differences)),primary.signs),"student signs by split");
          }
        }
      }
    }
    return people;
  }

  function aggregates(data, files, panels) {
    const pair = ["live","control","delta","denominator",...votes,...names.map(x => "delta_"+x.slice(2))];
    const values = r => [r.a,r.b,r.delta,r.denominator,...r.signs,...r.split];
    const curves = grid(files,"curves",["panel","other","steps","measure",...pair]);
    const starts = grid(files,"buckets",["panel","other","bucket","width","measure",...pair]);
    const priorities = grid(files,"orders",["panel","other","steps","scope","priority","rank",...pair]);
    let i=0, j=0, m=0;
    for (const [other,a] of [["peer",data.historical],...panels]) {
      const id = [a === data.historical ? "SH" : "NH", other];
      for (const row of a.curves) {
        for (const key of ["J","S"]) exact(curves[i++],[...id,row.steps,key,...values(row[key])],"curve");
      }
      for (const key of ["J","S"]) exact(curves[i++],[...id,null,"area_"+key,...values(a.areas[key])],"area");
      if (id[0] === "SH") continue;
      for (const [b,n] of widths.entries()) {
        const item = a.buckets[b];
        ensure(item.bucket===1+b && item.width===n,"bucket identity");
        for (const key of keys) {
          const q = item[key];
          ReplicationChecks.difference(q,720*n*scale(key));
          exact(starts[j++],[...id,1+b,n,key,...values(q)],"bucket");
        }
      }
      // Rebuild each contrast from unweighted successes in each of the five buckets.
      for (const key of keys) {
        const rec = point(a,key);
        const total = fn => sum(a.buckets.map((b,n) => weight(n)*fn(b[key])));
        ensure(total(q=>q.a)===rec.a && total(q=>q.b)===rec.b &&
          rec.split.every((x,s) => total(q=>q.split[s])===x),"bucket weights");
      }
      for (const mark of a.margins) {
        for (const scope of ["empty","tie","both"]) {
          const obj = mark.scopes[scope];
          for (const [q,label] of [...orders,"all_six"].entries()) {
            const row = q===6 ? obj.joint : obj.orders[q];
            exact(priorities[m++],[...id,mark.steps,scope,label,q===6?null:obj.rank[q],...values(row)],"priority");
          }
        }
      }
    }
    ensure(curves.length===i && starts.length===j && priorities.length===m,"unexpected paired rows");
    const splits = grid(files,"splits",["split","live","peer","delta","denominator","early_delta",
      "area_S_delta","area_denominator", ...votes.map(k => "student_"+k),"matched",...matching]);
    ensure(splits.length===36,"split count");
    data.primary.rows.forEach((r,s) => {
      exact(splits[s].slice(0,12),[r.split,r.live,r.peer,r.delta,M.splitDenominator,
        point(data.analysis,"early").split[s],point(data.analysis,"area_S").split[s],
        M.splitDenominator*40,...r.signs,r.matched],"split");
      ensure(matching.every((k,t) => splits[s][12+t] !== "" && Number(splits[s][12+t]) === r.gate[k]),
        "split practice");
    });
  }

  function outcomes(data, files, people) {
    const counts = grid(files,"events",["panel","arm","event","slots","all_slots","units","denominator",
      "B1","B2","B3","B4","B5"]);
    let i=0;
    for (const [id,summary] of [["SH",data.historical],["NH",data.analysis]]) {
      const sides = id==="NH" && data.clock ? ["live","peer","clock"] : ["live","peer"];
      for (const arm of sides) {
        const record = (arm==="clock" ? data.clock.analysis : summary).events[arm];
        for (const key of events) {
          const e = record[key];
          ensure(e.by_bucket.length===5 && sum(e.by_bucket)===e.total &&
            sum(e.by_bucket.map((v,b)=>v*weight(b)))===e.units, "event units");
          exact(counts[i++],[id,arm,key,e.total,255600,e.units,denominator,...e.by_bucket],"event");
        }
        ensure(record.unattained.total === record.never.total+record.lost_no_recovery.total+
          record.recovered_then_failed.total,"terminal event partition");
      }
    }
    ensure(counts.length===i,"extra events");
    const exposure = grid(files,"exposure",["classification","group","unit","shared","live_only",
      "peer_only","neither","delta","total","full_denominator","students","tail_steps"]);
    i=0;
    for (const key of ["visits","tape","member_order"]) {
      const records = data.exposure[key];
      for (const r of records) {
        for (const [measure,limit] of [["slots",255600],["mass",denominator]]) {
          const v = r[measure];
          const parts = [v.shared,v.live_only,v.peer_only,v.neither];
          ensure(sum(parts)===v.total && parts[1]-parts[2]===v.delta,"exposure sides");
          exact(exposure[i++],[key,r.label,measure,...parts,v.delta,v.total,limit,r.students,r.tail_steps],
            "exposure");
        }
      }
      for (const [measure,estimate] of [["slots",data.analysis.unweighted_counts],["mass",point(data.analysis,"final")]]) {
        for (const [name,k] of [["shared","both"],["live_only","a_only"],["peer_only","b_only"],["neither","neither"]]) {
          ensure(sum(records.map(r => r[measure][name]))===estimate[k],"exposure partition");
        }
      }
    }
    ensure(i===28 && exposure.length===i,"exposure rows");
    const examples = grid(files,"cases",["example","split","seed","bucket","index","height","velocity",
      "fuel","steps","scope","arm","priority","terminal","ticks","strict","fatal","first_from_012",
      "first_between","all_six","successful_orders"]);
    i=0;
    for (const key of Object.keys(data.examples).sort()) {
      const r = data.examples[key], s = r.selection;
      const m = names.indexOf(s.split)*20+s.member-1;
      ensure(people[m].seed===s.seed && people[m^1].seed===s.partner,"case enrollment");
      for (const arm of ["live","peer"]) {
        const item = r.arms[arm];
        for (const priority of orders) {
          const p = item.paths[priority];
          exact(examples[i++],[key,s.split,s.seed,s.bucket,s.index,...s.start,s.step,s.scope,arm,priority,
            p.terminal,p.moves.length,p.strict,p.fatal,item.relative_to_012[priority],r.first_between[priority],
            item.J[s.frame],item.success_count[s.frame]], "case");
        }
      }
    }
    ensure(examples.length===i,"extra case rows");
  }

  function omissions(data, files, people) {
    const rows = grid(files,"omissions",["omitted","split","dyad","seed_1","seed_2","measure",
      "remaining_delta","denominator",...votes]);
    let t = 0;
    for (const [kind,parts] of [["split",1],["dyad",10]]) {
      for (const [i,split] of names.entries()) {
        for (let j=0;j<parts;j++) {
          const pair = kind==="dyad" ? people.slice(20*i+2*j,20*i+2*j+2) : [];
          for (const k of keys) {
            const r = rows[t++], q = point(data.analysis,k);
            const block = q.split.slice();
            let d = q.denominator;
            exact(r.slice(0,6),[kind,split,pair.length ? j+1 : null,pair[0]?.seed,pair[1]?.seed,k],
              "omitted learners");
            if (pair.length) {
              // Express the mean of the retained 18 pupils in the same units as each intact split.
              block[i] -= sum(pair.map(person => person.live[k]-person.peer[k]));
              block.forEach((x,s) => { block[s] = x*(i===s?20:18); });
              d *= 18;
            } else {
              block.splice(i,1);
              d -= d / 36;
            }
            exact(r.slice(8),signs(block),"omission votes");
            fraction(r[6],r[7],BigInt(sum(block)),BigInt(d));
          }
        }
      }
    }
    ensure(rows.length===t,"omission totals");
  }

  function starts(data, files) {
    const columns = ["contribution","remaining_delta","denominator",...votes,"changed_splits"];
    const coords = grid(files,"coordinates",["height","velocity","fuel","bucket","prior","copies",
      "splits","live_only","peer_only",...keys.flatMap(k => columns.map(c => k+"_"+c))]);
    const used = new Set(), tallies = names.map(() => widths.map(()=>0));
    const sums = keys.map(()=>0);
    let a=0, b=0, named=0;
    for (const r of coords) {
      const coordinate = r.slice(0,3).join(",");
      ensure(!used.has(coordinate),"duplicate start");
      used.add(coordinate);
      const prior = data.prior.find(c => c.start.join(",")===coordinate);
      if (prior) named++;
      ensure(r[4]===cell(!!prior),"prior flag");
      const idx = number(r[3],1,5)-1;
      const splits = r[6].split(" ");
      ensure(splits.length===number(r[5],1,36) && new Set(splits).size===splits.length &&
        equal(splits,names.filter(x=>splits.includes(x))),"start copies");
      const locations = splits.map(x=>names.indexOf(x));
      for (const j of locations) tallies[j][idx]++;
      const limit = 20*locations.length;
      const live = number(r[7],0,limit), peer = number(r[8],0,limit);
      ensure(live+peer<=limit,"directional counts");
      a+=live;
      b+=peer;
      for (const [i,k] of keys.entries()) {
        const [unitMass,num,den,w,t,l,changes] = r.slice(9+i*7,16+i*7);
        const max = weight(idx)*limit*scale(k);
        const c = number(unitMass,-max,max);
        sums[i]+=c;
        const votes = [w,t,l].map(x=>number(x,0,36));
        const changed = changes ? changes.split(" ") : [];
        ensure(sum(votes)===36 && equal(changed,splits.filter(x=>changed.includes(x))), "changed splits");
        const q = point(data.analysis,k);
        const old = signs(locations.filter(x=>changed.includes(names[x])).map(x=>q.split[x]));
        ensure(old.every((n,j) => {
          const after = votes[j]-q.signs[j]+n;
          return after>=0 && after+n<=changed.length;
        }), "changed vote totals");
        if (k==="final") ensure(c===weight(idx)*(live-peer),"coordinate effect");
        if (prior) {
          const expected = prior[k];
          exact(r.slice(0,9),[...prior.start,prior.bucket,true,prior.splits.length,prior.splits.join(" "),
            prior.live_only,prior.peer_only],"prior start");
          ensure(equal(votes,expected.signs) && equal(changed,expected.changed) &&
            c===expected.contribution && equal([Number(num),Number(den)],expected.value),"prior omission");
        }
        // Remove the affected buckets' original signed mass. Put back only the retained
        // mass scaled by n/(n-1). Use decimal text for all large rational denominators.
        const bucket = data.analysis.buckets[idx][k];
        const affected = BigInt(weight(idx))*BigInt(sum(locations.map(j=>bucket.split[j])));
        const n = BigInt(widths[idx]);
        const top = (BigInt(q.delta)-affected)*(n-1n)+(affected-BigInt(c))*n;
        fraction(num,den,top,BigInt(q.denominator)*(n-1n));
      }
    }
    ensure(used.size===data.overlap.distinct && named===3 && tallies.every(row=>equal(row,widths)) &&
      a===data.analysis.unweighted_counts.a_only && b===data.analysis.unweighted_counts.b_only &&
      keys.every((k,j)=>point(data.analysis,k).delta===sums[j]),"coordinate sums");
  }

  function fourBuckets(data) {
    const rows = data.grouped.bucket;
    ensure(rows.length === widths.length, "bucket omissions");
    for (const [index, width] of widths.entries()) {
      const row = rows[index];
      ensure(row.available===true && equal(row.key,[index+1]) && row.width===width &&
        row.occurrences===36*width, "bucket omission identity");
      const retained = names.map((_,i) => sum(widths.map((_,j) =>
        j===index ? 0 : weight(j)*data.analysis.buckets[j].final.split[i])));
      ensure(equal(signs(retained),row.signs), "bucket omission votes");
      ensure(row.value.length===2 && row.value.every(Number.isSafeInteger), "bucket omission ratio");
      fraction(row.value[0],row.value[1],5n*BigInt(sum(retained)),4n*BigInt(denominator));
    }
  }

  function finalPaths(data) {
    const last = data.choices.checkpoints.at(-1);
    const counts = data.independent.classifications;
    const passes = ["divergent_land","unique_land","forced_land"];
    const kinds = [...passes,"mixed","divergent_miss","unique_miss","forced_miss"];
    ensure(last.step===40000 && equal(Object.keys(counts).sort(),["live","peer"]), "flight panel");
    for (const [j,key] of ["live","peer"].entries()) {
      // The path counter omits unobserved classes. Check the denominator first.
      const values = counts[key].final;
      ensure(Object.entries(values).every(([k,v])=>kinds.includes(k) && Number.isSafeInteger(v) && v>0) &&
        sum(Object.values(values))===255600, "flight coverage");
      const passed = sum(passes.map(k=>values[k] ?? 0));
      ensure(sum(data.analysis.buckets.map(b=>b.final[j ? "b" : "a"]))===passed &&
        last.measures.six.raw[j]===passed && last.measures.some.raw[j]===passed+(values.mixed ?? 0) &&
        data.analysis.events[key].unattained.total===255600-passed, "flight outcomes");
    }
  }

  function validate(data, files) {
    ensure(files && Object.keys(files).length===10,"table count");
    const panels = [["peer",data.analysis]];
    if (data.clock) panels.push(["clock",data.clock.analysis]);
    aggregates(data,files,panels);
    fourBuckets(data);
    finalPaths(data);
    const people = students(data,files,panels);
    outcomes(data,files,people);
    omissions(data,files,people);
    starts(data,files);
    return people;
  }
  return Object.freeze({validate});
})();

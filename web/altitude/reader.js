/* Display model. Complete the twelve policy flights before asking about physical opportunity. */
function altitudeReader() {
  "use strict";
  const priorities = Object.freeze(["012","021","102","120","201","210"]);
  const arms = ["live","peer"];
  const physics = altitudeViability();
  const firsts = new Map();

  function check(ok, message) {
    if (!ok) throw new Error(message);
  }
  const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const actions = trip => trip.steps.map(row => row.action).join("");
  const available = s => s.mask || 2**(Math.min(2, s.before[2])+1)-1;
  const margin = (v, f, left) => Math.min(left, f+v+1);

  function firstPossible(state, left = 24) {
    const key = [...state, left].join(",");
    if (firsts.has(key)) return firsts.get(key);
    const [h,v,f] = state;
    const places = Math.min(f+1, 3);
    const options = physics.viable(state, left);
    check(options, "infeasible physical query");
    let first = null;
    if (options !== 2**places - 1) first = 1;
    else {
      for (let a=0; a<places; ++a) {
        const u = v+a-1;
        if (h+u <= 0) continue;
        const t = firstPossible([h+u, u, f-a], left-1);
        if (t !== null && (first === null || t+1 < first)) first = t+1;
      }
    }
    firsts.set(key, first);
    return first;
  }

  function constraint(trip) {
    if (trip.loss === null) return null;
    const edge = trip.steps[trip.loss-1];
    const [h,v,f] = edge.before, [y,u] = edge.after;
    const d = edge.need + v + 1;
    const [_,speed,fuel] = trip.start;
    const origin = trip.need + speed + 1;
    const initial = margin(speed, fuel, 24) - origin;
    const remaining = margin(v, f, edge.left) - d;
    const earlier = edge.tick - 1 + d - origin;
    const fastest = physics.viable([h,v,f], d);
    check(earlier >= 0 && remaining >= 0 && initial === remaining + earlier && fastest, "duration");
    const local = {initial, remaining, earlier_cost:earlier, fastest_offered:Boolean(fastest & available(edge))};
    const next = y === 0 ? Infinity : physics.minimum(y,u);
    if (!Number.isFinite(next)) {
      const barrier = !y ? "contact" : y > 40 ? "ceiling" : u < 0 ? "braking" : "climb";
      return {...local, barrier, lost_step_cost:null, time_short:null, fuel_short:null};
    }
    const needed = next + u + 2;
    const time = Math.max(0, needed - edge.left), cost = Math.max(0, needed - v - 1 - f);
    check(time || cost, "recoverable transition");
    return {...local, barrier:time && cost ? "both" : time ? "time" : "fuel",
      lost_step_cost:needed-d, time_short:time, fuel_short:cost};
  }

  function different(a,b) {
    const n = Math.min(a.steps.length, b.steps.length);
    for (let i=0; i<n; ++i) if (a.steps[i].action !== b.steps[i].action) return i+1;
    check(a.steps.length === b.steps.length && equal(a.finish,b.finish) && a.outcome === b.outcome, "divergence");
    return null;
  }

  function path(trip) {
    return {actions:actions(trip), outcome:trip.outcome, finish:trip.finish, first_loss:trip.loss,
      steps:trip.steps.map(({safeInSet,nextNeed,changed,...x}) =>
        ({...x,safe_in_set:safeInSet,next_need:nextNeed}))};
  }

  function trials(member, trip) {
    if (trip.loss === null) return [];
    const at = trip.steps[trip.loss-1];
    const controls = altitudeExperiments(member, trip.frame);
    const results = [];
    for (let a=0; a<=Math.min(2,at.before[2]); ++a) {
      if (a === at.action) continue;
      const branch = physics.annotate(controls.replay(trip,a));
      check(different(trip,branch) === trip.loss && (!branch.landed || at.viable & (1<<a)), "substitution");
      results.push({thrust:a, offered:Boolean(available(at) & (1<<a)), ...path(branch)});
    }
    return results;
  }

  function inspect(people, frame, start, order) {
    check(Array.isArray(people) && people.length === 2 && people[0].seed === people[1].seed
      && people.every((p,i) => p.arm === arms[i]), "unpaired policies");
    const j = priorities.indexOf(order);
    check(j >= 0 && Array.isArray(start) && start.length === 3 && start.every(Number.isInteger)
      && start[0] >= 1 && start[0] <= 24 && start[1] >= -4 && start[1] <= 1
      && start[2] >= 0 && start[2] <= 24, "launch");
    const flights = people.map(p => priorities.map(rule => altitudeFlight(p,frame,start,rule)));
    const all = flights.map(list => list.map(physics.annotate));
    const {possible, need} = all[0][j];
    const data = {start:start.slice(), order, possible, need, first_physical:possible ? firstPossible(start) : null,
      first_difference:different(all[0][j],all[1][j])};
    all.forEach((list,i) => {
      const trip = list[j];
      const mark = list.reduce((score,item,k) => score + (item.landed ? 2**k : 0), 0);
      check(possible || !mark, "infeasible success");
      const losses = list.map(t => t.loss);
      check(losses.every(t => t === null || (data.first_physical && t >= data.first_physical)), "premature loss");
      data[arms[i]] = {...path(trip), mark, all_six:possible ? mark === 63 : null, losses,
        pressure:constraint(trip), replacements:trials(people[i],trip)};
    });
    return data;
  }

  function band(start, possible, held) {
    if (!possible) return "infeasible";
    if (start[0] >= 21) return "high";
    if (start[0] >= 17) return "bridge";
    return held(start) ? "original" : "outside_holdout";
  }

  function confirm(people, reference) {
    for (const stored of reference.paths) {
      const value = inspect(people,20,reference.start,stored.order);
      check(value.first_difference === stored.first_difference, "example divergence");
      for (const arm of arms) {
        const old = stored[arm], fresh = value[arm];
        check(fresh.mark === reference[arm+"_mask"] && fresh.actions === old.actions
          && fresh.outcome === old.outcome && equal(fresh.finish,old.finish)
          && fresh.first_loss === (old.loss?.tick ?? null)
          && equal(fresh.steps.map(s=>s.exposure),old.exposure)
          && equal(fresh.steps.map(s=>s.mask),old.masks)
          && equal(fresh.steps.map(s=>s.viable),old.viable), "example trajectory");
      }
    }
  }
  return Object.freeze({inspect, confirm, band, priorities});
}

/* The decision path receives a detached student. Feasibility is a separate pass. */
function altitudeFlight(member, frame, initial, priority) {
  "use strict";
  if (!member || typeof member.inspect !== "function"
      || !Number.isInteger(frame) || frame < 0 || frame > 20
      || !["012","021","102","120","201","210"].includes(priority)) {
    throw new Error("flight input");
  }
  const steps = [];
  const order = priority.split("").map(Number);
  let state = initial.slice();
  for (let tick = 1; tick <= 24; ++tick) {
    const [h,v,f] = state;
    const {mask, exposure, group} = member.inspect(state, frame);
    if (!Number.isInteger(mask) || mask < 0 || mask >= 2**(Math.min(2, f)+1)
        || !["absent","exact","alias"].includes(exposure)
        || (exposure === "absent") !== (mask === 0)) throw new Error("flight mask");
    const a = order.find(x => x <= f && (mask === 0 || mask & (1 << x)));
    if (a === undefined) throw new Error("no legal maximizer");
    const u = v + a - 1;
    const after = [Math.max(h + u, 0), u, f-a];
    const row = !mask ? "absent" : mask & (mask-1) ? "tie" : "unique";
    const end = !after[0] ? (u >= -1 ? "soft" : "crash")
      : after[0] > 40 ? "escape" : tick === 24 ? "timeout" : "";
    steps.push({tick, before: state, group, mask, row, exposure, action: a, after, end});
    if (end) return {start: initial.slice(), frame, seed: member.seed, arm: member.arm, priority,
      steps, finish: after, outcome: end, landed: end === "soft"};
    state = after;
  }
  throw new Error("unterminated flight");
}

function altitudeViability() {
  "use strict";
  const memo = new Map();
  function minimum(h, v, left = 24) {
    if (h <= 0) return v >= -1 ? 0 : Infinity;
    if (h > 40 || left <= 0) return Infinity;
    const key = (left * 41 + h) * 128 + v + 64;
    if (memo.has(key)) return memo.get(key);
    let best = Infinity;
    for (let a = 0; a <= 2; ++a) {
      const u = v + a - 1;
      best = Math.min(best, a + minimum(h + u, u, left - 1));
    }
    memo.set(key, best);
    return best;
  }
  function viable(state, left) {
    const [h, v, f] = state;
    if (!Number.isInteger(left) || left < 1 || left > 24 || h < 1 || h > 40) throw new Error("clock");
    let mask = 0;
    for (let a = 0; a <= Math.min(2, f); ++a) {
      const u = v + a - 1;
      if (minimum(h + u, u, left - 1) <= f - a) mask += 1 << a;
    }
    return mask;
  }
  function annotate(flight) {
    const need = minimum(...flight.start.slice(0,2));
    const possible = need <= flight.start[2];
    let alive = possible, loss = null;
    const steps = flight.steps.map(item => {
      const {tick, before, action, after, mask, end} = item;
      const left = 25 - tick;
      const bits = viable(before, left);
      if (Boolean(bits) !== alive) throw new Error("incorrect suffix boundary");
      const available = mask || (2 ** (Math.min(before[2],2)+1)-1);
      const keeps = Boolean(bits & (1 << action));
      const lost = alive && !keeps;
      if (lost) loss = tick;
      alive = keeps;
      const cost = minimum(before[0], before[1], left);
      const next = end ? Infinity : minimum(after[0], after[1], left-1);
      if (keeps !== (end ? end === "soft" : next <= after[2])) throw new Error("suffix check");
      return {...item, left, viable: bits, keeps, lost, safeInSet: Boolean(available & bits),
        need: Number.isFinite(cost) ? cost : null, nextNeed: Number.isFinite(next) ? next : null};
    });
    if (alive !== flight.landed || (possible && !flight.landed) !== (loss !== null)) {
      throw new Error("wrong opportunity count");
    }
    return {...flight, steps, possible, loss, need: Number.isFinite(need) ? need : null};
  }
  return Object.freeze({minimum, viable, annotate});
}

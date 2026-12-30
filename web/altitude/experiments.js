/* Post-flight controls. No viability lookup or forecast is available to this simulator. */
function altitudeExperiments(member, frame, guard) {
  "use strict";
  if (!member || !member.inspect || !Number.isInteger(frame) || frame < 0 || frame > 20) {
    throw new Error("experiment input");
  }
  if (!guard) guard = () => {};
  const orders = ["012","021","102","120","201","210"];
  const actions = orders.map(p => Array.from(p, Number));
  const possible = new Map();

  // A new rollout from the actual launch for each priority pair and every single override.
  function land(initial, empty, tie, replaceAt = 0, replacement = -1, trace = null) {
    let [h,v,f] = initial;
    for (let t = 1; t <= 24; ++t) {
      const before = [h,v,f];
      const {mask, group, exposure} = member.inspect(before, frame);
      const list = actions[mask ? tie : empty];
      let a = -1;
      for (let j = 0; j < 3; ++j) {
        if (list[j] <= f && (!mask || mask & (1 << list[j]))) {
          a = list[j];
          break;
        }
      }
      if (a < 0) throw new Error("no offered action");
      if (replaceAt === t) {
        if (!Number.isInteger(replacement) || replacement < 0 || replacement > Math.min(f, 2)
            || replacement === a) throw new Error("no legal change");
        a = replacement;
      }
      v += a-1;
      f -= a;
      h += v;
      const end = h <= 0 ? (v < -1 ? "crash" : "soft")
        : h > 40 ? "escape" : t === 24 ? "timeout" : "";
      if (trace) {
        trace.push({tick: t, before, mask, group, exposure, action:a, end,
          row: !mask ? "absent" : mask & (mask-1) ? "tie" : "unique",
          after: [Math.max(h, 0),v,f], changed: replaceAt === t});
      }
      if (end) {
        if (replaceAt > t) throw new Error("intervention after termination");
        return end === "soft";
      }
    }
    throw new Error("trial did not terminate");
  }

  function word(initial) {
    let result = 0;
    for (let j=0; j<6; ++j) if (land(initial,j,j)) result |= 1 << j;
    return result;
  }

  function fixed(initial) {
    let bits = 0, diagonal = 0;
    for (let i=0; i<6; ++i) {
      for (let j=0; j<6; ++j) {
        if (land(initial,i,j)) {
          bits += 2**(6*i+j); // 36 bits, never coerce this value to a signed 32-bit word.
          if (i === j) diagonal += 2**i;
        }
      }
    }
    return {bits, diagonal};
  }

  function replay(trip, replacement) {
    const j = orders.indexOf(trip.priority);
    if (j < 0 || member.seed !== trip.seed || trip.arm !== member.arm || frame !== trip.frame
        || !trip.loss || trip.landed) throw new Error("no first loss for this member");
    const steps = [];
    const landed = land(trip.start, j, j, trip.loss, replacement, steps);
    for (let i=0; i<trip.loss; ++i) {
      const a = steps[i], b = trip.steps[i];
      if (a.before.some((n,k) => n !== b.before[k]) || a.mask !== b.mask ||
          (a.tick !== trip.loss && a.action !== b.action)) throw new Error("different trial prefix");
    }
    const last = steps[steps.length-1];
    return {start: trip.start.slice(), frame, seed: member.seed, arm: member.arm,
      priority: trip.priority, replacement, intervention: trip.loss, steps,
      finish: last.after, outcome: last.end, landed};
  }

  function repair(trip) {
    if (trip.landed) return 128;
    const event = trip.steps[trip.loss-1];
    let mask = 0;
    for (let a=0; a<=Math.min(event.before[2],2); ++a) {
      if (a !== event.action && replay(trip,a).landed) mask |= 1 << a;
    }
    return mask;
  }

  // Union of possible terminal types, 1 = a failure, 2 = a success, 3 = both.
  function endings(h,v,f,t) {
    const state = [h,v,f];
    const key = (((t*41+h)*64+v+32)*25+f);
    if (possible.has(key)) return possible.get(key);
    if (possible.size % 8192 === 0) guard();
    const {mask} = member.inspect(state,frame);
    let bits = 0;
    for (let a=Math.min(2,f); a>=0 && bits !== 3; --a) {
      if (mask && !(mask & (1 << a))) continue;
      const speed = v + a - 1, y = h + speed;
      if (y <= 0) bits |= speed >= -1 ? 2 : 1;
      else if (y > 40 || t === 1) bits |= 1;
      else bits |= endings(y,speed,f-a,t-1);
    }
    if (!bits) throw new Error("empty ending set");
    possible.set(key,bits);
    return bits;
  }

  function adaptive(initial) {
    const types = endings(initial[0],initial[1],initial[2],24);
    return {must: types === 2, can: Boolean(types & 2)};
  }
  return Object.freeze({word, fixed, adaptive, replay, repair});
}

/* Blinded plan in configs/replication-decisions.json. No action is changed.
   Decode the final immutable lookup table and test physical continuations
   independently of the Python minimum-fuel calculation. */
"use strict";

require("../web/replication/math.js");
const M = globalThis.ReplicationMath;
const check = M.ensure;
const positions = [0,11,12,13,14,15];

function flight(table, start, order, memo) {
  const thrusts = [];
  let state = start, fatal = null, kind = 0;
  for (let tick = 1; tick <= 24; tick++) {
    const [h,v,f] = state;
    const level = f < 4 ? f : ((f+2)**2 > 4*h+2*v*v ? 5 : 4);
    const mask = table[(64*h+v+32)*8+level];
    const a = M.choose(mask, f, order);
    if (mask === 0 && f === 0) kind = Math.max(kind,1);
    else if (mask === 0 || (mask & (mask-1))) kind = 2;
    thrusts.push(a);
    const available = M.options(state,25-tick,memo);
    check(Boolean(available.length) === (fatal === null), "impossible recovery within a flight");
    if (fatal === null && !available.includes(a)) {
      const alternatives = available.reduce((n, burn) => n + (1 << burn),0);
      fatal = [tick,h,v,f,a,mask,alternatives];
    }
    const {after,end} = M.transition(state,a,25-tick);
    state = after;
    if (end) {
      check((fatal === null) === (end === "soft"), "unexplained ending");
      return {thrusts, fatal, kind, end};
    }
  }
  throw Error("missing terminal");
}

function compare(first, second, start, order, memo) {
  const win = flight(first, start, order, memo), lose = flight(second, start, order, memo);
  check(win.end === "soft" && lose.end !== "soft", "not an opposite-outcome pair");
  const bound = Math.min(win.thrusts.length, lose.thrusts.length);
  let i = 0;
  while (i < bound && win.thrusts[i] === lose.thrusts[i]) i++;
  check(i < bound && i+1 <= lose.fatal[0], "difference after failure");
  return [i+1, ...lose.fatal, lose.kind, lose.end];
}

function collect(rows, member, starts, pair, memo, guard) {
  check(pair.length === 2 && starts.length === 355, "decision coverage");
  for (let s = 0; s < 355; s++) {
    const bits = pair.map(r => r.words.readUInt16BE(2*s));
    const a = (bits[0] & 0xf801) === 0xf801, b = (bits[1] & 0xf801) === 0xf801;
    if (a === b) continue;
    guard();
    const win = a ? 0 : 1;
    const decisions = [];
    for (let k = 0; k < 6; k++) {
      if (bits[1-win] & (1 << positions[k])) continue;
      const moves = compare(pair[win].policy,pair[1-win].policy,starts[s],M.orders[k],memo);
      decisions.push([k, ...moves]);
    }
    check(decisions.length > 0, "discordance without losing priority");
    rows.push([member,s,win,decisions]);
  }
}

module.exports = {flight, compare, collect};

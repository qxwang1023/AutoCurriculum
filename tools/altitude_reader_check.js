/* Standalone on the Node side of the restricted, in-memory interface test. */
async function readerCheck({cohorts, fixtures}) {
  const trainer = altitudeTrainer(guard);
  const prism = altitudeReader();
  test.deepEqual(prism.priorities, priorities);
  const decoder = altitudeViability();
  const membership = createHash("sha256");
  const universe = createHash("sha256");
  const manual = createHash("sha256");
  function sorted(value) {
    if (value === null || typeof value !== "object") return value;
    if (Array.isArray(value)) return value.map(sorted);
    return Object.fromEntries(Object.keys(value).sort().map(k => [k, sorted(value[k])]));
  }
  let requests=0, exposed=0, launches=0, trials=0;
  await test.rejects(trainer.holdout("PT01",{}, ""), /panel/);
  test.equal(Object.keys(cohorts).length,72);
  for (const [name, {seed, sealed}] of Object.entries(cohorts)) {
    guard();
    const held = await trainer.holdout(name,{seed},sealed);
    const row = [];
    for (let h=1;h<=16;++h) for (let v=-4;v<=1;++v) for (let f=0;f<25;++f) {
      const start = [h,v,f];
      const possible = decoder.minimum(h,v) <= f;
      const kind = prism.band(start, possible, held);
      row.push(["infeasible","outside_holdout","original"].indexOf(kind));
      if (kind === "original") ++exposed;
    }
    test(!row.includes(-1));
    membership.update(Buffer.from(row));
  }
  await test.rejects(trainer.holdout("NH01",cohorts.NH01,"broken"), /original holdout/);
  for (let h=1;h<=40;++h) {
    guard();
    const data = Buffer.alloc(64*24*26);
    let n=0;
    for (let v=-32;v<=31;++v) for (let left=1;left<=24;++left) {
      const cost = decoder.minimum(h,v,left);
      data[n++] = Number.isFinite(cost) ? cost : 255;
      for (let f=0;f<25;++f) {
        const bits = decoder.viable([h,v,f],left);
        test.equal(cost <= f, bits !== 0);
        data[n++] = bits;
        ++requests;
      }
    }
    test.equal(n,data.length);
    universe.update(data);
  }
  const pairs = fixtures.map(([a,b]) => [literalMember(1,"live",a),literalMember(1,"peer",b)]);
  test.throws(() => prism.inspect(pairs[0],20,[25,0,0],"012"), /launch/);
  test.throws(() => prism.inspect(pairs[0].slice().reverse(),20,[21,0,8],"012"), /unpaired/);
  const outside = () => {throw new Error("unexpected ordinary assignment");};
  for (let h=1;h<=24;++h) {
    for (let v=-4;v<=1;++v) {
      guard();
      for (let f=0;f<25;++f) for (let j=0;j<6;++j) {
        const pair = pairs[(h*7+v+f+j)%pairs.length];
        const observation = prism.inspect(pair,20,[h,v,f],priorities[j]);
        for (const side of [observation.live,observation.peer]) {
          for (const row of side.steps) {
            const explanation=altitudeClearance(row);
            if (row.lost) {
              test.equal(explanation.barrier,side.pressure.barrier);
              test.equal(explanation.needTime,side.pressure.time_short);
              test.equal(explanation.needFuel,side.pressure.fuel_short);
            }
          }
          for (const trial of side.replacements) trial.steps.forEach(altitudeClearance);
        }
        if (h>16) {
          test.equal(prism.band(observation.start,observation.possible,outside),
            !observation.possible ? "infeasible" : h>20 ? "high" : "bridge");
        }
        manual.update(JSON.stringify(sorted(observation))+"\n");
        ++launches;
        trials += observation.live.replacements.length + observation.peer.replacements.length;
      }
    }
  }
  return {requests,exposed,launches,trials,membership:membership.digest("hex"),
    universe:universe.digest("hex"),manual:manual.digest("hex")};
}

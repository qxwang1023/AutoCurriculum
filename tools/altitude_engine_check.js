/* Executed with the actual offline scripts on stdin. The Python parent blocks. */
const {createHash} = require("node:crypto");
const {guard} = require("./tools/orders_limits");
const test = require("node:assert/strict");
const priorities = ["012","021","102","120","201","210"];
const ends = ["soft","crash","escape","timeout"];
const exposureCodes = ["absent","alias","exact"];

function pathProof(record, trip) {
  const [h, v, f] = trip.finish;
  const fields = [trip.steps.length, ends.indexOf(trip.outcome), trip.loss ?? 0, h, v+32, f];
  for (const s of trip.steps) {
    fields.push(s.mask, s.action, exposureCodes.indexOf(s.exposure), s.viable, s.group,
      s.need ?? 255, s.nextNeed ?? 255);
  }
  test(fields.every(x => Number.isInteger(x) && x >= 0 && x <= 255));
  record.update(Buffer.from(fields));
}

async function pilotEngine(packet) {
  const restore = altitudeTrainer(guard);
  const physics = altitudeViability();
  const {profile, entry, starts} = packet;
  test.equal(packet.name, "PT01");
  test.equal(starts.length, 355);
  await test.rejects(restore("PT01", entry, profile, 1), /pair/);
  await test.rejects(restore("PT01", {...entry, train:"wrong"}, profile, 0), /practice list/);
  const subjects = await restore("PT01", entry, profile, 0);
  test.deepEqual(subjects.map(x => x.seed), [...entry.seeds, ...entry.seeds]);
  test.deepEqual(subjects.map(x => x.arm), ["live", "live", "peer", "peer"]);
  const record = createHash("sha256");
  let flights = 0, ticks = 0;
  for (const subject of subjects) {
    test.equal(subject.inspect([1,0,1],0).mask, 0);
    test.throws(() => subject.inspect([1,0,-1]));
    test.throws(() => subject.inspect([1,0,1],21));
    test.throws(() => altitudeFlight(subject, 20, [1,0,1], "011"));
    for (const start of starts) {
      guard();
      for (const p of priorities) {
        const flown = altitudeFlight(subject, 20, start, p);
        const annotated = physics.annotate(flown);
        test(annotated.possible);
        pathProof(record, annotated);
        ++flights;
        ticks += annotated.steps.length;
      }
    }
  }
  return {steps: 160000, flights, ticks, sha256: record.digest("hex")};
}

async function engine(packet) {
  guard();
  let result;
  if (packet.mode === "pilot") result = await pilotEngine(packet);
  else throw new Error("unknown engine check");
  guard();
  process.stdout.write(JSON.stringify({result, rss: process.resourceUsage().maxRSS * 1024}));
}

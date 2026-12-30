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

class ExperimentsAudit {
  constructor() {
    this.history = createHash("sha256");
    this.controls = createHash("sha256");
  }
  start(member, uid, groups) {
    this.history.update(uid);
    for (let frame=0; frame<=20; ++frame) {
      guard();
      const engine = altitudeExperiments(member,frame,guard);
      for (const bucket of groups) this.history.update(Buffer.from(bucket.map(engine.word)));
      if (frame === 20) this.endpoint = engine;
    }
  }
  launch(state, trips) {
    const {bits, diagonal} = this.endpoint.fixed(state);
    const {must, can} = this.endpoint.adaptive(state);
    const data = Buffer.alloc(13);
    data.writeUIntBE(bits,0,5);
    data[5] = Number(must);
    data[6] = Number(can);
    for (const [j, trip] of trips.entries()) {
      test.equal(trip.landed, Boolean(diagonal & (1 << j)));
      data[7+j] = this.endpoint.repair(trip);
    }
    this.controls.update(data);
  }
  finish() {
    return {curve: this.history.digest("hex"), variations: this.controls.digest("hex")};
  }
}

class AuditStream {
  constructor(name, label, groups, variants) {
    this.path = createHash("sha256").update("AutoCurriculum/1151/1\0trajectories\0" + name);
    this.events = createHash("sha256").update("AutoCurriculum/1151/1\0boundaries\0" + label + "\0" + name);
    this.flights = this.ticks = this.students = 0;
    this.groups = groups;
    this.hits = [Array(5).fill(0), Array(5).fill(0)];
    this.physics = altitudeViability();
    this.more = variants ? {live: new ExperimentsAudit(), peer: new ExperimentsAudit()} : null;
  }

  person(live, peer) {
    test.equal(live.arm, "live");
    test.equal(peer.arm, "peer");
    test.equal(live.seed, peer.seed);
    const uid = Buffer.alloc(8);
    uid.writeBigUInt64BE(BigInt(live.seed));
    this.path.update(uid);
    if (this.more) {
      this.more.live.start(live,uid,this.groups);
      this.more.peer.start(peer,uid,this.groups);
    }
    ++this.students;
    for (const [bucket, starts] of this.groups.entries()) {
      const prefix = Buffer.alloc(3);
      prefix[0] = bucket;
      prefix.writeUInt16BE(starts.length, 1);
      this.path.update(prefix);
      guard();
      for (const state of starts) {
        const [h, v, f] = state;
        const encoded = [h, v+32, f], boundaries = [];
        for (const member of [live, peer]) {
          const trips = [];
          boundaries.push(exposureCodes.indexOf(member.inspect(state).exposure));
          let landed = 0;
          for (const priority of priorities) {
            const raw = altitudeFlight(member, 20, state, priority);
            const trip = this.physics.annotate(raw);
            if (this.more) trips.push(trip);
            test(trip.possible);
            const [z,u,g] = trip.finish;
            encoded.push(trip.steps.length, 1+ends.indexOf(trip.outcome), z, u+32, g);
            for (const s of trip.steps) encoded.push(s.mask);
            for (const s of trip.steps) encoded.push(s.action);
            ++this.flights;
            this.ticks += trip.steps.length;
            if (trip.landed) {
              landed++;
              boundaries.push(0);
            } else {
              const lost = trip.steps[trip.loss-1];
              test(lost.lost && Number.isInteger(lost.need));
              const [height, speed, fuel] = lost.before;
              boundaries.push(lost.tick, height, speed+32, fuel, lost.mask, lost.action, lost.viable,
                exposureCodes.indexOf(lost.exposure), lost.need, lost.nextNeed ?? 255);
            }
          }
          if (this.more) this.more[member.arm].launch(state,trips);
          if (landed === 6) this.hits[Number(member === peer)][bucket]++;
        }
        this.path.update(Buffer.from(encoded));
        this.events.update(Buffer.from(boundaries));
      }
    }
  }

  finish(people) {
    test.equal(this.students, people);
    test.equal(this.flights, this.groups.flat().length * 12 * people);
    const summary = {trace: this.path.digest("hex"), boundaries: this.events.digest("hex"),
      counts: this.hits, flights: this.flights, ticks: this.ticks};
    if (this.more) summary.exploration = {live:this.more.live.finish(), peer:this.more.peer.finish()};
    return summary;
  }
}

function literalMember(seed, arm, artificial) {
  const table = new Map(artificial.table);
  const seen = new Set(artificial.exact);
  function inspect([h,v,f], frame = 20) {
    const group = f <= 3 ? f : (f+2)**2 > 4*h+2*v*v ? 5 : 4;
    if (frame === 0) return {mask:0, exposure:"absent", group};
    const mask = table.get(512*h+8*(v+32)+group) ?? 0;
    const exposure = seen.has((64*h+v+32)*25+f) ? "exact" : mask ? "alias" : "absent";
    return {mask, exposure, group};
  }
  return {seed, arm, inspect};
}

async function replayEngine(packet) {
  const {name, groups} = packet;
  const pilot = packet.mode === "development";
  const people = pilot ? 2 : 20;
  if (pilot) {
    test.equal(name, "PT01");
    test.deepEqual(Object.keys(groups), ["dev"]);
    test.equal(groups.dev.flat().length, 355);
    test(groups.dev.flat().every(([h]) => h <= 16));
  }
  const streams = Object.fromEntries(Object.entries(groups).map(([label, list]) =>
    [label, new AuditStream(name, label, list, packet.explore === label)]));
  let steps = 0;
  if (packet.mode === "constructed") {
    test(packet.cases.every(([seed]) => seed >= 9000000000000));
    for (const [seed, a, b] of packet.cases) {
      const left = literalMember(seed, "live", a);
      const right = literalMember(seed, "peer", b);
      for (const stream of Object.values(streams)) stream.person(left, right);
    }
  } else {
    const restore = altitudeTrainer(guard);
    test(pilot || packet.mode === "published");
    test.equal(packet.entry.seeds.length, people);
    for (let k = 0; k < people/2; ++k) {
      const group = await restore(name, packet.entry, packet.profile, k);
      steps += 160000;
      for (let j = 0; j < 2; ++j) {
        for (const stream of Object.values(streams)) stream.person(group[j], group[j+2]);
      }
    }
  }
  return {name, steps, bands: Object.fromEntries(Object.entries(streams).map(([k,v]) => [k,v.finish(people)]))};
}

async function prefixEngine({name, entry, profile}) {
  test.equal(name, "PT01");
  const subjects = await altitudeTrainer(guard)(name, entry, profile, 0);
  const record = createHash("sha256");
  const seen = [], total = [0, 0, 0];
  for (const subject of subjects) {
    for (let i = 0; i <= 20; ++i) {
      let count = 0;
      for (let h = 1; h <= 40; ++h) {
        guard();
        const line = Buffer.alloc(64 * 25);
        let n = 0;
        for (let v = -32; v <= 31; ++v) for (let f = 0; f <= 24; ++f) {
          const item = subject.inspect([h,v,f], i);
          const kind = exposureCodes.indexOf(item.exposure);
          test(kind >= 0 && item.group >= 0 && item.group <= 5 && item.mask >= 0 && item.mask < 8);
          ++total[kind];
          if (kind === 2) ++count;
          line[n++] = item.group * 32 + kind * 8 + item.mask;
        }
        record.update(line);
      }
      seen.push(count);
    }
  }
  return {steps:160000, total, seen, sha256:record.digest("hex")};
}

async function engine(packet) {
  guard();
  let result;
  if (packet.mode === "pilot") result = await pilotEngine(packet);
  else if (packet.mode === "prefix") result = await prefixEngine(packet);
  else if (packet.mode === "interface") result = await readerCheck(packet);
  else if (["constructed","development","published"].includes(packet.mode)) result = await replayEngine(packet);
  else throw new Error("unknown engine check");
  guard();
  process.stdout.write(JSON.stringify({result, rss: process.resourceUsage().maxRSS * 1024}));
}

/* Check a complete old SH split inside the installed browser, with no web server. */
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const {pathToFileURL} = require("node:url");
const {root, guard, batch, finish, option} = require("./orders_limits");
const {browserTest} = require("./study_browser");

const scratch = path.join(root, ".work", "replication-browser");
fs.mkdirSync(scratch, {recursive:true});
for (const key of ["TEMP", "TMP", "TMPDIR"]) process.env[key] = scratch;

const split = option("split", "");
assert.match(split, /^SH(0[1-9]|[12]\d|3[0-6])$/, "supply one SH split");
const read = name => fs.readFileSync(path.join(root, name));
const digest = raw => createHash("sha256").update(raw).digest("hex");
const inventory = read("versions/032/manifest.json");
assert.equal(digest(inventory), "7cabb758a15a17b7e979e5fc9ccd8c5fccaef89d2f2ed22e180bbe5f8307f49c");
const archive = JSON.parse(inventory);
const html = "report/retention.html";
const filename = "runs/1149/" + split + ".bin";
const signed = read(filename);
assert.equal(digest(signed), archive.records[filename]);
assert.equal(digest(signed.subarray(0, -32)), signed.subarray(-32).toString("hex"));
assert.equal(digest(read(html)), archive.outputs[html]);
const expected = signed.subarray(40, 72).toString("hex");
const url = pathToFileURL(path.join(root, html)).href;

async function check(page) {
  await page.goto(url, {waitUntil:"load"});
  await page.waitForSelector('#viewer[aria-busy="false"]', {state:"attached", timeout:30000});
  assert.equal(await page.locator("#unknown").isVisible(), false);
  assert(await page.locator("#main").isVisible());
  const state = await page.evaluateHandle(async name => {
    const M = globalThis.RetentionModel, F = globalThis.OrdersFlight;
    const book = await M.read("catalogue");
    M.checkCatalogue(book);
    const section = book.partitions[name];
    const starts = section.starts.map(v => v.slice(2));
    const priorities = ["012", "021", "102", "120", "201", "210"];
    M.check(F.ORDERS.join() === priorities.join(), "priority list");
    const rules = [["both", "012"]];
    for (const mode of ["empty", "tie", "both"]) {
      for (const priority of priorities.slice(1)) rules.push([mode, priority]);
    }
    M.check(section.packets.length === 10 && starts.length === 355, "incomplete old panel");
    return {section, starts, rules, key:F.fuelKey(book.fuel.live)};
  }, split);
  batch();
  const proof = createHash("sha256");
  const students = new Set();
  let launches = 0;
  try {
    for (let g=0; g<10; g++) {
      guard();
      // Only the pair number crosses into this calculation. The page supplies the
      // authenticated policies, fuel grouping, students, starts and simulator.
      const members = await state.evaluate(async ({section, starts, rules, key}, pair) => {
        const F = globalThis.OrdersFlight;
        const packet = section.packets[pair];
        await F.authenticate(packet);
        const tables = F.decode(packet.data, 6);
        const group = [];
        for (let j=0; j<2; j++) {
          for (let k=0; k<3; k++) {
            const table = tables[2*k+j];
            const stream = new Uint8Array(21*355*2);
            const words = new DataView(stream.buffer);
            let position = 0;
            for (let frame=0; frame<=20; frame++) {
              const policy = F.policy(table, key, frame);
              for (const start of starts) {
                let value = 0;
                for (let i=0; i<16; i++) {
                  const [scope, priority] = rules[i];
                  if (F.fly(policy, start, scope, priority).terminal === "soft") value |= 1<<i;
                }
                words.setUint16(position, value, false);
                position += 2;
              }
            }
            group.push({seed:section.seeds[2*pair+j], arm:section.arms[k],
                        bytes:btoa(String.fromCharCode(...stream))});
          }
        }
        return group;
      }, g);
      assert.equal(members.length, 6);
      members.forEach(({seed, arm, bytes}, i) => {
        assert(Number.isSafeInteger(seed));
        if (i%3 === 0) {
          assert(!students.has(seed));
          students.add(seed);
        } else assert.equal(seed, members[i-i%3].seed);
        assert.equal(arm, ["live", "peer", "clock"][i%3]);
        const raw = Buffer.from(bytes, "base64");
        assert.equal(raw.length, 21*355*2);
        proof.update(JSON.stringify([split, seed, arm])).update(raw);
        launches += raw.length/2;
      });
      batch();
    }
  } finally {
    await state.dispose();
  }
  assert.equal(students.size, 20);
  assert.equal(launches*16, 7156800);
  assert.equal(proof.digest("hex"), expected);
  console.log("Browser verified", split, launches, "positions", launches*16, "flights", expected);
}

browserTest(check).then(finish).catch(error => {
  console.error(error);
  process.exitCode = 1;
});

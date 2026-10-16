// Run: node tests/parity.test.js   (compares docs/core.js with the Python implementation)
const { execFileSync } = require("child_process"), fs = require("fs"), path = require("path"), assert = require("assert");
const root = path.resolve(__dirname, "..");
const JB = require(path.join(root, "docs", "core.js"));
JB.init(JSON.parse(fs.readFileSync(path.join(root, "docs", "taxonomy.json"), "utf8")));
const facts = JSON.parse(fs.readFileSync(path.join(root, "profile", "facts.sample.json"), "utf8"));
const jobs = JSON.parse(fs.readFileSync(path.join(root, "tests", "parity_jobs.json"), "utf8"));
const py = JSON.parse(execFileSync("python3", [path.join(__dirname, "parity_dump.py")], { encoding: "utf8", maxBuffer: 1 << 26 }));
let fails = 0;
jobs.forEach((job, i) => {
  const ctx = JB.prepare(job, facts), f = JB.texFiles(job, facts, ctx), p = py[i];
  const checks = [
    ["concepts", () => assert.deepStrictEqual(ctx.concepts, p.concepts)],
    ["coverage", () => assert.strictEqual(ctx.cmp.coverage, p.compare.coverage)],
    ["gaps", () => assert.deepStrictEqual(ctx.cmp.gaps, p.compare.gaps)],
    ["job.tex", () => assert.strictEqual(f.job, p.job)],
    ["main.tex", () => assert.strictEqual(f.main, p.main)],
  ];
  for (const [n, fn] of checks) { try { fn(); } catch (e) { fails++; console.log("FAIL", job.id, n, String(e.message).slice(0, 600)); } }
});
console.log(fails ? fails + " parity failures" : "parity OK for " + jobs.length + " jobs");
process.exit(fails ? 1 : 0);

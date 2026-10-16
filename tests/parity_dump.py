"""Dumps Python results for the parity JDs so tests/parity.test.js can compare them with docs/core.js."""
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jobbot import tailor
FACTS = json.loads((ROOT/"profile"/"facts.sample.json").read_text())
CFG = json.loads((ROOT/"config.json").read_text())
JOBS = json.loads((ROOT/"tests"/"parity_jobs.json").read_text())
out = []
for job in JOBS:
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d/"resume_engine"/"jobs").mkdir(parents=True)
        r = tailor.tailor_resume(job, FACTS, CFG, d, build=False)
        out.append({"concepts": r["concepts"], "compare": r["compare"],
                    "job": Path(r["job_tex"]).read_text(), "main": Path(r["tex"]).read_text()})
print(json.dumps(out))

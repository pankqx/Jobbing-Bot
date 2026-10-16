import base64, json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jobbot import taxonomy as tx, analyzer, github_profile, sources, tailor, ui
from jobbot.tracker import scam_flags

FACTS = json.loads((ROOT / "profile" / "facts.sample.json").read_text())
CFG = json.loads((ROOT / "config.json").read_text())
JD = """Key Responsibilities:
Build REST APIs with Node.js and deploy with Docker and Kubernetes.
Required Skills:
Python, React, SQL
Good to Have:
AWS, Terraform
"""

class Analyzer(unittest.TestCase):
    def test_levels(self):
        c = analyzer.analyze(JD)
        self.assertEqual(c["python"]["level"], "required")
        self.assertEqual(c["aws"]["level"], "nice")
        self.assertLess(c["aws"]["weight"], c["python"]["weight"])
    def test_syntax_edge_cases(self):
        f = tx.find_concepts("C#, .NET Core, Next.js, scikit-learn, PostgreSQL and MySQL")
        for x in ("csharp", "aspnet", "nextjs", "sklearn", "postgresql", "mysql"):
            self.assertIn(x, f)
        self.assertNotIn("sql", f)          # 'mysql' must not count as bare SQL
        self.assertNotIn("react", tx.find_concepts("reactive programming"))

def _clean(r):
    for k in ("tex", "job_tex"):
        Path(r[k]).unlink(missing_ok=True)

class Honesty(unittest.TestCase):
    def test_gaps_never_on_resume(self):
        job = {"id": "x", "title": "DevOps Intern", "company": "Z", "location": "", "description": JD}
        r = tailor.tailor_resume(job, FACTS, CFG, ROOT, build=False)
        tex = Path(r["job_tex"]).read_text()
        self.assertIn("kubernetes", r["compare"]["gaps"])
        skills = tex.split("renewcommand{\\skillsContent}")[1].split("renewcommand{\\experienceContent}")[0]
        for banned in ("Kubernetes", "Terraform", "AWS"):
            self.assertNotIn(banned, skills)
        _clean(r)
    def test_learning_is_labelled(self):
        job = {"id": "y", "title": "ML Intern", "company": "Z", "location": "", "description": "Python, NumPy, Pandas, scikit-learn"}
        r = tailor.tailor_resume(job, FACTS, CFG, ROOT, build=False)
        tex = Path(r["job_tex"]).read_text()
        self.assertIn("Building skills in", tex); self.assertIn("NumPy", tex)
        _clean(r)
    def test_engine_format(self):
        job = {"id": "z", "title": "Full Stack Intern", "company": "Z", "location": "", "description": "React Node.js"}
        r = tailor.tailor_resume(job, FACTS, CFG, ROOT, build=False)
        main = Path(r["tex"]).read_text()
        for needle in ("\\input{config/resume-config}", "\\input{data/personal}", "\\input{sections/header}", "\\input{jobs/gen_"):
            self.assertIn(needle, main)
        self.assertIn("\\renewcommand{\\profileSummary}", Path(r["job_tex"]).read_text())
        _clean(r)
    def test_hide_flag(self):
        import copy
        f = copy.deepcopy(FACTS); f["projects"][0]["hide"] = True
        job = {"id": "h", "title": "AI Intern", "company": "Z", "location": "", "description": "LLM Next.js generative AI"}
        r = tailor.tailor_resume(job, f, CFG, ROOT, build=False)
        self.assertNotIn(FACTS["projects"][0]["title"].split(" — ")[0], Path(r["job_tex"]).read_text().split("projectsContent")[1])
        _clean(r)
    def test_escape(self):
        self.assertEqual(tailor.esc("R&D 100% C#"), "R\\&D 100\\% C\\#")

class Editor(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(ui.validate_facts(FACTS), [])
        bad = json.loads(json.dumps(FACTS)); bad["skills"]["notaskill"] = {"status": "proven"}; bad["skills"]["python"]["status"] = "expert"
        errs = ui.validate_facts(bad)
        self.assertTrue(any("notaskill" in e for e in errs) and any("expert" in e or "python" in e for e in errs))

class GitHub(unittest.TestCase):
    def test_profile_evidence(self):
        pkg = {"content": base64.b64encode(b'{"dependencies":{"react":"18","next":"14"}}').decode()}
        def fake(url, accept=""):
            if url.endswith("sort=pushed"): return [{"name": "app", "fork": False, "description": "uses Kubernetes someday", "topics": []}]
            if url.endswith("/languages"): return {"TypeScript": 1}
            if url.endswith("/readme"): return b"Planned: AWS deployment"
            if url.endswith("package.json"): return pkg
            raise RuntimeError("404")
        p = github_profile.fetch_profile("u", fetch=fake)
        ev = p["evidence"]
        self.assertIn("app", ev["typescript"]["strong"]); self.assertIn("app", ev["react"]["strong"])
        self.assertTrue(ev["aws"]["weak"] and not ev["aws"]["strong"])   # README mention is only weak evidence
        strong, weak = github_profile.suggestions(p, {"skills": {}})
        self.assertIn("aws", [c for c, _ in weak])

class Sources(unittest.TestCase):
    def test_jsonld(self):
        page = '<script type="application/ld+json">{"@type":"JobPosting","title":"SDE Intern","hiringOrganization":{"name":"Acme"},"jobLocation":{"address":{"addressLocality":"Pune"}},"description":"<p>Python and React</p>"}</script>'
        j = sources.parse_posting_html(page, "http://x")
        self.assertEqual((j["title"], j["company"], j["location"]), ("SDE Intern", "Acme", "Pune"))
        self.assertIn("Python and React", j["description"])
    def test_scam(self):
        self.assertTrue(scam_flags("Pay a registration fee for your offer letter", CFG["scam_patterns"]))
        self.assertFalse(scam_flags("Stipend 15000 per month", CFG["scam_patterns"]))



class Automation(unittest.TestCase):
    def test_gather_survives_a_failing_source(self):
        import tempfile
        cfg = dict(CFG, rss_feeds=["https://invalid.invalid/feed"], job_urls=["javascript:alert(1)", "file:///etc/passwd"])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sources.gather(d, cfg), [])   # nothing crashes, unsafe URL schemes are ignored

    def test_digest_email(self):
        import os, tempfile, smtplib
        from unittest import mock
        from jobbot import mailer
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "output" / "digests").mkdir(parents=True)
            (Path(d) / "output" / "digests" / "2026-01-01.md").write_text("# hi")
            sent = []
            class FakeSMTP:
                def __init__(self, *a, **k): pass
                def __enter__(self): return self
                def __exit__(self, *a): return False
                def login(self, u, p): sent.append(("login", u))
                def send_message(self, m): sent.append(("msg", m["To"], m["Subject"]))
            env = {"GMAIL_USER": "a@x.com", "GMAIL_APP_PASSWORD": "p", "DIGEST_TO": "b@x.com"}
            with mock.patch.dict(os.environ, env), mock.patch.object(smtplib, "SMTP_SSL", FakeSMTP):
                mailer.send_digest(d, "2026-01-01")
            self.assertIn(("msg", "b@x.com", "jobbot digest 2026-01-01"), sent)
            with mock.patch.dict(os.environ, {"GMAIL_USER": "", "GMAIL_APP_PASSWORD": "", "DIGEST_TO": ""}):
                with self.assertRaises(SystemExit):
                    mailer.send_digest(d)

if __name__ == "__main__":
    unittest.main()

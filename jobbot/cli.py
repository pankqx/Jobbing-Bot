import argparse, datetime as dt, json, sys
from pathlib import Path
from . import taxonomy as tx
from .analyzer import analyze, compare, skill_status, report_md
from .tailor import tailor_resume, cover_note
from .tracker import Tracker, job_id, scam_flags, excluded
from . import sources, github_profile, mailer
from .paths import facts_path

ROOT = Path(__file__).resolve().parent.parent
TODAY = dt.date.today().isoformat()

def load():
    return json.loads((ROOT / "config.json").read_text()), json.loads(facts_path(ROOT).read_text(encoding="utf-8"))

def jd_from_args(a):
    if a.url:
        return sources.from_url(a.url)
    text = Path(a.file).read_text(encoding="utf-8") if a.file else (a.text or sys.stdin.read())
    first = text.strip().splitlines()[0] if text.strip() else "Role"
    return {"title": a.title or first[:80], "company": a.company or "", "location": a.location or "",
            "description": text, "url": "", "source": "manual"}

def cmd_profile(a):
    cfg, facts = load()
    prof = github_profile.fetch_profile(a.user or cfg["github_user"])
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "github_profile.json").write_text(json.dumps(prof, indent=1))
    strong, weak = github_profile.suggestions(prof, facts)
    print(f"Scanned {len(prof['repos'])} repos for {prof['user']}.")
    print("\nStrong evidence in code/config but NOT in profile/facts.json (add if you can explain them):")
    for c, repos in strong: print(f"  + {tx.name(c)}  <- {', '.join(repos[:4])}")
    print("\nOnly mentioned in README/description (may be aspirational - verify first):")
    for c, repos in weak: print(f"  ? {tx.name(c)}  <- {', '.join(repos[:4])}")
    unbacked = [c for c, v in facts["skills"].items() if v["status"] == "proven" and c not in prof["evidence"]]
    print("\nProven in facts.json but with NO GitHub evidence (be ready to show/explain):")
    print("  " + ", ".join(tx.name(c) for c in unbacked))

def cmd_analyze(a):
    cfg, facts = load(); job = jd_from_args(a)
    concepts = analyze(f"{job['title']}\n{job['description']}")
    cmp = compare(concepts, skill_status(facts))
    print(report_md(job["title"], job["company"], concepts, cmp))

def cmd_tailor(a):
    cfg, facts = load(); job = jd_from_args(a)
    job["id"] = job_id(job["title"], job["company"], job["url"])
    ov = {"summary": a.summary} if a.summary else None
    r = tailor_resume(job, facts, cfg, ROOT, build=not a.no_build, overrides=ov)
    print(report_md(job["title"], job["company"], r["concepts"], r["compare"]))
    print("TeX:", r["tex"])
    if r["built"]: print("PDF:", r["pdf"], f"({r['pages']} page)")
    elif not a.no_build: print("PDF build failed:", r["error"])
    if r["dropped"]: print("Trimmed to fit one page:", "; ".join(r["dropped"]))
    print("Editable engine files:", r["job_tex"], "and", r["tex"])

def cmd_daily(a):
    cfg, facts = load(); tr = Tracker(ROOT)
    fresh = sources.gather(ROOT, cfg)
    print(f"Fetched {len(fresh)} postings"); new = []
    for j in fresh:
        j["title"] = (j.get("title") or "").strip(); j["company"] = (j.get("company") or "").strip()
        if not j["title"]: continue
        j["id"] = job_id(j["title"], j["company"], j.get("url", ""))
        if j["id"] in tr.rows: continue
        text = f"{j['title']} {j.get('description','')} {j.get('location','')}"
        flags, ex = scam_flags(text, cfg["scam_patterns"]), excluded(text, cfg)
        concepts = analyze(f"{j['title']}\n{j.get('description','')}")
        cmp = compare(concepts, skill_status(facts))
        status = "blocked" if flags else "excluded" if ex else ("new" if cmp["coverage"] >= cfg["min_coverage"] and concepts else "low-match")
        bonus = 5 if any(c in text.lower() for c in cfg["preferred_cities"]) else 0
        tr.rows[j["id"]] = {"id": j["id"], "date_found": TODAY, "title": j["title"], "company": j["company"],
                            "location": j.get("location", ""), "url": j.get("url", ""), "coverage": cmp["coverage"] + bonus,
                            "gaps": "; ".join(tx.name(g) for g in cmp["gaps"][:6]), "flags": "; ".join(flags),
                            "status": status, "source": j.get("source", "")}
        if status == "new": new.append((j, cmp, concepts))
    new.sort(key=lambda x: -float(tr.rows[x[0]["id"]]["coverage"]))
    top = new[:cfg["daily_limit"]]
    L = [f"# Job digest - {TODAY}", "", f"{len(fresh)} fetched, {len(new)} matched, showing {len(top)}. Apply yourself via each link, "
         "then `python -m jobbot mark <id> applied`.", ""]
    for n, (j, cmp, concepts) in enumerate(top, 1):
        r = tailor_resume(j, facts, cfg, ROOT, build=cfg["build_resumes"])
        tr.rows[j["id"]]["resume_pdf"] = r["pdf"] or ""
        L += [f"## {n}. {j['title']} - {j['company']}  (coverage {cmp['coverage']}%, id `{j['id']}`)",
              f"- Location: {j.get('location') or 'n/a'} | Link: {j.get('url') or 'n/a'}",
              f"- Tailored resume: `{r['pdf'] or r['tex']}`",
              f"- You match: {', '.join(tx.name(c) for c in cmp['proven'][:8]) or '-'}",
              f"- Learning: {', '.join(tx.name(c) for c in cmp['learning'][:5]) or '-'}",
              f"- Gaps (learn these): {', '.join(tx.name(c) for c in cmp['gaps'][:6]) or 'none'}", "",
              "```", cover_note(j, facts, cmp), "```", ""]
    blocked = [r for r in tr.rows.values() if r["status"] == "blocked" and r["date_found"] == TODAY]
    if blocked:
        L += ["## Blocked - looks like a fee/scam posting (do NOT pay anything)", ""]
        L += [f"- {r['title']} - {r['company']} ({r['flags']})" for r in blocked]
    out = ROOT / "output" / "digests" / f"{TODAY}.md"; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L), encoding="utf-8"); tr.save()
    print("Digest:", out)
    for j, cmp, _ in top: print(f"  [{j['id']}] {cmp['coverage']:>3}%  {j['title']} - {j['company']}")

def cmd_add_url(a):
    import csv
    p = ROOT / "inbox.csv"; new = not p.exists()
    with p.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["title", "company", "location", "url", "description"])
        if new: w.writeheader()
        for u in a.urls:
            j = sources.from_url(u)
            w.writerow({k: j.get(k, "") for k in ["title", "company", "location", "url", "description"]})
            print("added:", j["title"], "-", j["company"] or "(company unknown)")

def cmd_mark(a):
    print(Tracker(ROOT).mark(a.id, a.status), "->", a.status)

def cmd_stats(a):
    tr = Tracker(ROOT); c = {}
    for r in tr.rows.values(): c[r["status"]] = c.get(r["status"], 0) + 1
    print("Status:", c or "none yet")
    wk = (dt.date.today() - dt.timedelta(days=6)).isoformat()
    print("Applied in last 7 days:", sum(1 for r in tr.rows.values() if r["applied_date"] and r["applied_date"] >= wk))

def cmd_gaps(a):
    """Which missing concepts appear most across all jobs you have seen? -> what to learn next."""
    cfg, facts = load(); tr = Tracker(ROOT); count = {}
    for r in tr.rows.values():
        for g in filter(None, (x.strip() for x in r.get("gaps", "").split(";"))):
            count[g] = count.get(g, 0) + 1
    print("Most requested skills you can't yet prove (learn these first):")
    byname = {tx.name(c): c for c in tx.T}
    for g, n in sorted(count.items(), key=lambda x: -x[1])[:15]:
        print(f"  {n:>3}x  {g}  -> {tx.learn_hint(byname.get(g, ''))}")

def cmd_drafts(a):
    cfg, facts = load()
    def pdf_for(role, company):
        job = {"id": "mail", "title": role, "company": company, "location": "", "description": role}
        return tailor_resume(job, facts, cfg, ROOT, build=cfg["build_resumes"])["pdf"] or ""
    mailer.run(ROOT, cfg, facts, pdf_for, a.send, a.yes)

def cmd_ui(a):
    from . import ui
    ui.serve(ROOT, a.port, not a.no_browser)

def cmd_build(a):
    """Rebuild a (hand-edited) engine main file, e.g. resume_engine/main_gen_xxx.tex or main_ai.tex"""
    from .tailor import compile_tex
    cfg, _ = load(); p = Path(a.tex).resolve(); eng = ROOT / "resume_engine"
    ok, pages, err = compile_tex(p.name if p.parent == eng else str(p), eng, ROOT / "output" / "resumes", cfg)
    print(("Built " + str(ROOT / "output" / "resumes" / (p.stem + ".pdf")) + f" ({pages} page(s))") if ok else "Build failed:\n" + err)

def main():
    ap = argparse.ArgumentParser(prog="jobbot"); sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("profile", help="scan GitHub, suggest skills for facts.json"); p.add_argument("--user"); p.set_defaults(fn=cmd_profile)
    for name, fn in (("analyze", cmd_analyze), ("tailor", cmd_tailor)):
        p = sp.add_parser(name, help=f"{name} a job description")
        p.add_argument("--file"); p.add_argument("--text"); p.add_argument("--url")
        p.add_argument("--title"); p.add_argument("--company"); p.add_argument("--location")
        if name == "tailor":
            p.add_argument("--no-build", action="store_true"); p.add_argument("--summary", help="your own Profile summary text")
        p.set_defaults(fn=fn)
    p = sp.add_parser("ui", help="local web editor for every resume detail"); p.add_argument("--port", type=int, default=8765); p.add_argument("--no-browser", action="store_true"); p.set_defaults(fn=cmd_ui)
    p = sp.add_parser("build", help="rebuild a hand-edited resume_engine/main_*.tex"); p.add_argument("tex"); p.set_defaults(fn=cmd_build)
    sp.add_parser("daily", help="fetch, match, tailor resumes, write digest").set_defaults(fn=cmd_daily)
    p = sp.add_parser("add-url"); p.add_argument("urls", nargs="+"); p.set_defaults(fn=cmd_add_url)
    p = sp.add_parser("mark"); p.add_argument("id"); p.add_argument("status", choices=["applied", "interview", "rejected", "ignore"]); p.set_defaults(fn=cmd_mark)
    sp.add_parser("stats").set_defaults(fn=cmd_stats)
    sp.add_parser("gaps", help="most-requested skills you lack").set_defaults(fn=cmd_gaps)
    sp.add_parser("mail-digest", help="email today's digest + PDFs to yourself").set_defaults(fn=lambda a: mailer.send_digest(ROOT))
    p = sp.add_parser("drafts"); p.add_argument("--send", action="store_true"); p.add_argument("--yes", action="store_true"); p.set_defaults(fn=cmd_drafts)
    a = ap.parse_args(); a.fn(a)

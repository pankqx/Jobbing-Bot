"""Build a one-page tailored resume from facts.json for a specific job description.
Honesty rules: only skills/bullets from facts.json are used; 'learning' skills are labelled as such;
gaps are reported but never written to the resume."""
import os, re, subprocess
from pathlib import Path
from . import taxonomy as tx
from .analyzer import analyze, compare, skill_status

CAT_ORDER = ["lang", "frontend", "backend", "db", "ai", "data", "security", "devops", "cs", "mobile"]

_ESC = {"\\": "\\textbackslash{}", "&": "\\&", "%": "\\%", "$": "\\$", "#": "\\#", "_": "\\_",
        "{": "\\{", "}": "\\}", "~": "\\~{}", "^": "\\^{}"}

def esc(s):
    """LaTeX-escape in a single pass ('->' becomes an arrow)."""
    return "$\\rightarrow$".join("".join(_ESC.get(ch, ch) for ch in part) for part in s.split("->"))

def mdinline(s):
    """Escape text, then turn **bold** into \\textbf{bold}."""
    return "".join(("\\textbf{" + esc(p) + "}") if i % 2 else esc(p) for i, p in enumerate(s.split("**")))

def clean_role(title):
    t = re.sub(r"\(.*?\)|\[.*?\]", "", title)
    t = re.sub(r"\b(intern(ship)?|trainee|fresher|entry[- ]level)\b", "", t, flags=re.I)
    t = re.sub(r"\s*[-|,/].*$", "", t).strip(" -|,")
    t = re.sub(r"\s+", " ", t)
    return (t or "Software Developer")[:45]

def _score(skills, concepts):
    return sum(concepts[s]["weight"] for s in skills if s in concepts)

def build_state(facts, concepts, status):
    projects = []
    for p in facts["projects"]:
        if p.get("hide"):
            continue
        vis = [(b, i) for i, b in enumerate(p["bullets"]) if not b.get("hide")]
        bl = [(b, _score(b["skills"], concepts), i) for b, i in vis]
        if not bl:
            continue
        keep = [x for x in bl if x[1] > 0]
        if bl[0] not in keep:
            keep = [bl[0]] + keep                    # always keep the project's headline bullet
        keep = sorted(keep, key=lambda x: x[2])[:3]
        projects.append({"p": p, "score": _score(p["skills"], concepts) + (1000 if p.get("pin") else 0), "bullets": keep})
    projects.sort(key=lambda x: -x["score"])
    projects = projects[:4] if len([x for x in projects if x["score"] >= 1000]) <= 4 else projects
    exp = []
    for e in facts["experience"]:
        if e.get("hide"):
            continue
        bl = [(b, _score(b["skills"], concepts), i) for i, b in enumerate(e["bullets"]) if not b.get("hide")]
        if bl:
            exp.append({"e": e, "bullets": bl[:3]})
    certs = [(c, _score(c["skills"], concepts)) for c in facts["certs"] if not c.get("hide")]
    lead = [(l, _score(l["skills"], concepts)) for l in facts["leadership"] if not l.get("hide")]
    return {"projects": projects, "exp": exp, "certs": certs, "lead": lead}

def next_trim(st):
    c = []
    for i, (l, s) in enumerate(st["lead"]): c.append((s, 0, "lead", i))
    for i, (x, s) in enumerate(st["certs"]): c.append((s, 1, "cert", i))
    for pi, p in enumerate(st["projects"]):
        if len(p["bullets"]) > 1:
            j = min(range(1, len(p["bullets"])), key=lambda k: p["bullets"][k][1])
            c.append((p["bullets"][j][1], 2, "pb", (pi, j)))
    if len(st["projects"]) > 2:
        pi = len(st["projects"]) - 1
        c.append((st["projects"][pi]["score"], 3, "proj", pi))
    for ei, e in enumerate(st["exp"]):
        if len(e["bullets"]) > 1:
            j = min(range(1, len(e["bullets"])), key=lambda k: e["bullets"][k][1])
            c.append((e["bullets"][j][1], 4, "eb", (ei, j)))
    if not c:
        return None
    s, _, kind, ref = min(c, key=lambda x: (x[0], x[1]))
    if kind == "lead": desc = st["lead"].pop(ref)[0]["text"][:40]
    elif kind == "cert": desc = st["certs"].pop(ref)[0]["text"][:40]
    elif kind == "pb": desc = st["projects"][ref[0]]["bullets"].pop(ref[1])[0]["text"][:40]
    elif kind == "proj": desc = st["projects"].pop(ref)["p"]["title"][:40]
    else: desc = st["exp"][ref[0]]["bullets"].pop(ref[1])[0]["text"][:40]
    return f"{kind}: {desc}"

def skills_lines(facts, concepts, status):
    by_cat = {}
    for cid, st_ in status.items():
        if st_ == "proven" and cid in tx.T:
            by_cat.setdefault(tx.category(cid), []).append(cid)
    catw = {c: sum(concepts[x]["weight"] for x in ids if x in concepts) for c, ids in by_cat.items()}
    cats = sorted(by_cat, key=lambda c: (-catw[c], CAT_ORDER.index(c) if c in CAT_ORDER else 99))[:5]
    lines = []
    for c in cats:
        ids = sorted(by_cat[c], key=lambda x: (-(concepts[x]["weight"] if x in concepts else 0), list(tx.T).index(x)))[:9]
        lines.append(f"\\textbf{{{esc(tx.CATEGORIES[c])}:}} " + esc(", ".join(tx.name(x) for x in ids)))
    learn = sorted([c for c, s in status.items() if s == "learning" and c in concepts],
                   key=lambda x: -concepts[x]["weight"])[:8]
    if learn:
        lines.append("\\textbf{Building skills in:} " + esc(", ".join(tx.name(x) for x in learn)))
    return lines

def summary_text(facts, concepts, cmp, state, role, company):
    names = lambda ids, n: ", ".join(tx.name(x) for x in ids[:n])
    best = state["projects"][0]["p"] if state["projects"] else None
    proven = cmp["proven"] or [c for c, s in skill_status(facts).items() if s == "proven"][:6]
    t = f"MCA student ({facts['identity'].get('batch', '2027')} batch) who builds working software end to end"
    if best: t += f": I {best['summary']}"
    t += f". Hands-on with {names(proven, 7)}."
    if cmp["learning"]:
        t += f" Currently building skills in {names(cmp['learning'], 4)}."
    t += f" Keen to contribute as {role}" + (f" at {company}" if company else "") + " and learn from an experienced team."
    return esc(t)

def location_line(job, batch="2027"):
    loc = (job.get("location") or "").strip()
    intern = bool(re.search(r"intern|trainee", f"{job.get('title','')} {job.get('description','')}", re.I))
    tail = "Open to a 6-month internship" if intern else "Available for full-time roles from " + str(batch)
    if re.search(r"mangal", loc, re.I):
        return f"Mangaluru, Karnataka \\ · \\ {tail}"
    city = re.split(r"[,(]", loc)[0].strip() if loc else ""
    return (f"Open to relocate to {esc(city)}" if city else "Open to relocate across India") + f" \\ · \\ {tail}"

def macros(facts, job, concepts, cmp, state, role, overrides=None):
    """Content for the engine's macros (same names as resume_engine/data/*.tex)."""
    ov = overrides or {}
    idn = facts["identity"]
    M = {}
    M["fullName"] = idn["name"]; M["emailAddr"] = idn["email"]; M["phoneNum"] = idn["phone"]
    M["linkedinUser"] = idn["linkedin"]; M["githubUser"] = idn["github"]; M["portfolioUrl"] = idn["portfolio"]
    M["jobTitle"] = ov.get("job_title") or f"MCA Student | Aspiring {esc(role)}"
    M["locationLine"] = ov.get("location_line") or location_line(job, idn.get("batch", "2027"))
    M["profileSummary"] = ov.get("summary") or summary_text(facts, concepts, cmp, state, role, job.get("company", ""))
    M["skillsContent"] = " \\\\\n".join(skills_lines(facts, concepts, skill_status(facts)))
    o = []
    for p in state["projects"]:
        q = p["p"]
        right = f"\\href{{{q['link']}}}{{\\faGithub\\ Code}}" if q["link"] and not q.get("private") else (f"\\textit{{{esc(q['meta'])}}}" if q.get("meta") else "")
        o.append(f"\\textbf{{{esc(q['title'])}}} \\hfill {right} \\\\[-9pt]\n\\resumeItemListStart")
        o += [f"  \\item {esc(b[0]['text'])}" for b in p["bullets"]]
        o.append("\\resumeItemListEnd")
    M["projectsContent"] = "\n".join(o)
    o = []
    for e in state["exp"]:
        o.append(f"\\resumeEntryTitle{{{esc(e['e']['title'])}}}{{{esc(e['e']['date'])}}}\n\\resumeItemListStart")
        o += [f"  \\item {esc(b[0]['text'])}" for b in e["bullets"]]
        o.append("\\resumeItemListEnd")
    M["experienceContent"] = "\n".join(o)
    M["educationContent"] = " \\\\[2pt]\n".join(
        f"\\textbf{{{esc(x['school'])}}} --- {esc(x['detail'])} \\hfill \\textit{{{esc(x['date'])}}}" for x in facts.get("education", []))
    M["certificationsContent"] = " · ".join(esc(c[0]["text"]) for c in state["certs"])
    M["leadershipContent"] = ("\\begin{itemize}[leftmargin=1.15em, itemsep=1pt, topsep=1pt, parsep=0pt]\n"
        + "\n".join(f"  \\item {mdinline(l[0]['text'])}" for l in state["lead"]) + "\n\\end{itemize}") if state["lead"] else ""
    return M

def job_tex(M, header):
    out = [f"% {header}", "% Generated by jobbot in the same format as the other files in resume_engine/jobs/. Safe to edit by hand,",
           "% then rebuild with: python -m jobbot build <main file>   (re-running tailor overwrites it)."]
    for k, v in M.items():
        out.append(f"\\renewcommand{{\\{k}}}{{%\n{v}%\n}}")
    return "\n".join(out) + "\n"

def main_tex(job_name, ai_heavy, has_cert, has_lead):
    sec = ["header", "profile", "skills"] + (["projects", "experience"] if ai_heavy else ["experience", "projects"]) \
          + ["education"] + (["certifications"] if has_cert else []) + (["leadership"] if has_lead else [])
    return ("% Generated by jobbot - same assembly as resume_engine/main.tex\n\\input{config/resume-config}\n"
            + "\n".join(f"\\input{{data/{d}}}" for d in ["personal", "profile", "skills", "experience", "projects", "education", "certifications", "leadership"])
            + f"\n\\input{{jobs/{job_name}}}\n\\begin{{document}}\n"
            + "\n".join(f"\\input{{sections/{s}}}" for s in sec) + "\n\\end{document}\n")

def is_ai_heavy(concepts):
    cat_mass = {}
    for c, e in concepts.items():
        cat_mass[tx.category(c)] = cat_mass.get(tx.category(c), 0) + e["weight"]
    return cat_mass.get("ai", 0) / (sum(cat_mass.values()) or 1) > 0.4

def compile_tex(tex_name, engine_dir, out_dir, cfg):
    env = dict(os.environ)
    if cfg.get("latex_texinputs"):
        env["TEXINPUTS"] = cfg["latex_texinputs"]
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [cfg.get("latex_cmd", "pdflatex"), "-interaction=nonstopmode", "-halt-on-error",
           f"-output-directory={out_dir}", tex_name]
    try:
        r = subprocess.run(cmd, cwd=engine_dir, env=env, capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        return False, 0, f"{cfg.get('latex_cmd')} not installed"
    log = (out_dir / (Path(tex_name).stem + ".log"))
    txt = log.read_text(errors="ignore") if log.exists() else r.stdout
    m = re.search(r"\((\d+) pages?\)|Output written on .*\((\d+) pages?", txt)
    pages = int(next(g for g in m.groups() if g)) if m else 0
    return r.returncode == 0 and pages > 0, pages, txt[-600:]

def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40] or "job"

def tailor_resume(job, facts, cfg, root, build=True, overrides=None):
    concepts = analyze(f"{job['title']}\n{job.get('description','')}")
    status = skill_status(facts)
    cmp = compare(concepts, status)
    role = clean_role(job["title"])
    state = build_state(facts, concepts, status)
    root = Path(root).resolve()
    engine, out = root / "resume_engine", root / "output" / "resumes"
    base = f"{slug(job.get('company',''))}_{slug(role)}_{job.get('id','x')}"
    job_name, main_name = f"gen_{base}", f"main_gen_{base}"
    ai_heavy = is_ai_heavy(concepts)
    dropped, pages, ok, err = [], 0, False, ""
    for _ in range(60):
        M = macros(facts, job, concepts, cmp, state, role, overrides)
        (engine / "jobs" / f"{job_name}.tex").write_text(job_tex(M, f"{job['title']} @ {job.get('company','')}"), encoding="utf-8")
        (engine / f"{main_name}.tex").write_text(main_tex(job_name, ai_heavy, bool(state["certs"]), bool(state["lead"])), encoding="utf-8")
        if not build:
            break
        ok, pages, err = compile_tex(f"{main_name}.tex", engine, out, cfg)
        if not ok or pages <= 1:
            break
        step = next_trim(state)
        if not step:
            break
        dropped.append(step)
    pdf = out / f"{main_name}.pdf"
    final = None
    if build and ok and pdf.exists():
        final = out / f"{base}.pdf"
        pdf.replace(final)
        for ext in (".log", ".aux", ".out"):
            (out / f"{main_name}{ext}").unlink(missing_ok=True)
    return {"concepts": concepts, "compare": cmp, "role": role, "pdf": str(final) if final else None,
            "tex": str(engine / f"{main_name}.tex"), "job_tex": str(engine / "jobs" / f"{job_name}.tex"),
            "pages": pages, "dropped": dropped, "built": bool(final), "error": "" if (ok or not build) else err}

def cover_note(job, facts, cmp, state_projects=None):
    idn = facts["identity"]
    best = max(facts["projects"], key=lambda p: _score(p["skills"], {c: {"weight": 1} for c in cmp["proven"] + cmp["learning"]}))
    return (f"Hello {job.get('company') or 'Hiring Team'} team,\n\nI'm applying for the {job['title']} role. I'm an MCA student at "
            f"St Aloysius Deemed to be University (2025-2027) and I {best['summary']}. "
            f"{('I work with ' + ', '.join(tx.name(c) for c in cmp['proven'][:5]) + '. ') if cmp['proven'] else ''}"
            f"My portfolio is https://{idn['portfolio']}/ and my code is at https://github.com/{idn['github']}.\n\n"
            f"I'd be glad to share more or take a short call. Thank you for your time.\n\nRegards,\n{idn['name'].title()}")

"""Build a one-page tailored resume from facts.json for a specific job description.
Honesty rules: only skills/bullets from facts.json are used; 'learning' skills are labelled as such;
gaps are reported but never written to the resume."""
import os, re, subprocess
from pathlib import Path
from . import taxonomy as tx
from .analyzer import analyze, compare, skill_status

EDU = [("St Aloysius Deemed to be University", "MCA (Master of Computer Applications)", "2025 -- 2027 (Expected)"),
       ("Government First Grade College", "B.Sc.\\ (Computer Science \\& Mathematics), CGPA: 7.7", "2022 -- 2025")]
CAT_ORDER = ["lang", "frontend", "backend", "db", "ai", "data", "security", "devops", "cs", "mobile"]

def esc(s):
    s = s.replace("->", "\x00ARROW\x00")
    for a, b in [("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("$", "\\$"), ("#", "\\#"),
                 ("_", "\\_"), ("{", "\\{"), ("}", "\\}"), ("~", "\\~{}"), ("^", "\\^{}")]:
        s = s.replace(a, b)
    return s.replace("\x00ARROW\x00", "$\\rightarrow$")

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
        bl = [(b, _score(b["skills"], concepts), i) for i, b in enumerate(p["bullets"])]
        keep = [x for x in bl if x[1] > 0] or bl[:1]
        if bl[0] not in keep:
            keep = [bl[0]] + keep                    # always keep the project's headline bullet
        keep = sorted(keep, key=lambda x: x[2])[:3]
        projects.append({"p": p, "score": _score(p["skills"], concepts), "bullets": keep})
    projects.sort(key=lambda x: -x["score"])
    projects = projects[:4]
    exp = []
    for e in facts["experience"]:
        bl = [(b, _score(b["skills"], concepts), i) for i, b in enumerate(e["bullets"])]
        exp.append({"e": e, "bullets": bl[:3]})
    certs = [(c, _score(c["skills"], concepts)) for c in facts["certs"]]
    lead = [(l, _score(l["skills"], concepts)) for l in facts["leadership"]]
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
    t = "MCA student (2027 batch) who builds working software end to end"
    if best: t += f": I {best['summary']}"
    t += f". Hands-on with {names(proven, 7)}."
    if cmp["learning"]:
        t += f" Currently building skills in {names(cmp['learning'], 4)}."
    t += f" Keen to contribute as {role}" + (f" at {company}" if company else "") + " and learn from an experienced team."
    return esc(t)

def location_line(job):
    loc = (job.get("location") or "").strip()
    intern = bool(re.search(r"intern|trainee", f"{job.get('title','')} {job.get('description','')}", re.I))
    tail = "Open to a 6-month internship" if intern else "Available for full-time roles from 2027"
    if re.search(r"mangal", loc, re.I):
        return f"Mangaluru, Karnataka \\ · \\ {tail}"
    city = re.split(r"[,(]", loc)[0].strip() if loc else ""
    return (f"Open to relocate to {esc(city)}" if city else "Open to relocate across India") + f" \\ · \\ {tail}"

def render(facts, job, concepts, cmp, state, role):
    idn = facts["identity"]
    L = []
    A = L.append
    A("\\input{config/resume-config}")
    for k, v in [("fullName", idn["name"]), ("jobTitle", f"MCA Student | Aspiring {role}"), ("emailAddr", idn["email"]),
                 ("phoneNum", idn["phone"]), ("linkedinUser", idn["linkedin"]), ("githubUser", idn["github"]),
                 ("portfolioUrl", idn["portfolio"])]:
        A(f"\\newcommand{{\\{k}}}{{{esc(v) if k=='jobTitle' else v}}}")
    A(f"\\newcommand{{\\locationLine}}{{{location_line(job)}}}")
    A("\\begin{document}\n\\input{sections/header}")
    A("\\section*{Profile}\n" + summary_text(facts, concepts, cmp, state, esc(role), esc(job.get("company", ""))))
    A("\\section*{Technical Skills}\n" + " \\\\\n".join(skills_lines(facts, concepts, skill_status(facts))))
    def proj_block():
        o = ["\\section*{Featured Projects}"]
        for p in state["projects"]:
            q = p["p"]
            right = f"\\href{{{q['link']}}}{{\\faGithub\\ Code}}" if q["link"] and not q["private"] else (f"\\textit{{{esc(q['meta'])}}}" if q["meta"] else "")
            o.append(f"\\textbf{{{esc(q['title'])}}} \\hfill {right} \\\\[-9pt]\n\\resumeItemListStart")
            o += [f"  \\item {esc(b[0]['text'])}" for b in p["bullets"]]
            o.append("\\resumeItemListEnd")
        return "\n".join(o)
    def exp_block():
        o = ["\\section*{Experience}"]
        for e in state["exp"]:
            o.append(f"\\resumeEntryTitle{{{esc(e['e']['title'])}}}{{{esc(e['e']['date'])}}}\n\\resumeItemListStart")
            o += [f"  \\item {esc(b[0]['text'])}" for b in e["bullets"]]
            o.append("\\resumeItemListEnd")
        return "\n".join(o)
    cat_mass = {}
    for c, e in concepts.items():
        cat_mass[tx.category(c)] = cat_mass.get(tx.category(c), 0) + e["weight"]
    total = sum(cat_mass.values()) or 1
    ai_heavy = cat_mass.get("ai", 0) / total > 0.4
    A(proj_block() + "\n" + exp_block() if ai_heavy else exp_block() + "\n" + proj_block())
    A("\\section*{Education}")
    A(" \\\\[2pt]\n".join(f"\\textbf{{{a}}} --- {b} \\hfill \\textit{{{c}}}" for a, b, c in EDU))
    if state["certs"]:
        A("\\section*{Certifications \\& Workshops}\n" + " · ".join(esc(c[0]["text"]) for c in state["certs"]))
    if state["lead"]:
        A("\\section*{Leadership \\& Community}\n\\begin{itemize}[leftmargin=1.15em, itemsep=1pt, topsep=1pt, parsep=0pt]\n"
          + "\n".join(f"  \\item {l[0]['text']}" for l in state["lead"]) + "\n\\end{itemize}")
    A("\\end{document}")
    return "\n".join(L)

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

def tailor_resume(job, facts, cfg, root, build=True):
    concepts = analyze(f"{job['title']}\n{job.get('description','')}")
    status = skill_status(facts)
    cmp = compare(concepts, status)
    role = clean_role(job["title"])
    state = build_state(facts, concepts, status)
    root = Path(root).resolve()
    engine, out = root / "resume_engine", root / "output" / "resumes"
    base = f"{slug(job.get('company',''))}_{slug(role)}_{job.get('id','x')}"
    tex_name, dropped, pages, ok, err = f"_{base}.tex", [], 0, False, ""
    for _ in range(60):
        tex = render(facts, job, concepts, cmp, state, role)
        (engine / tex_name).write_text(tex, encoding="utf-8")
        if not build:
            break
        ok, pages, err = compile_tex(tex_name, engine, out, cfg)
        if not ok or pages <= 1:
            break
        step = next_trim(state)
        if not step:
            break
        dropped.append(step)
    pdf = out / f"_{base}.pdf"
    final = None
    if build and ok and pdf.exists():
        final = out / f"{base}.pdf"
        pdf.replace(final)
        for ext in (".log", ".aux", ".out"):
            (out / f"_{base}{ext}").unlink(missing_ok=True)
    return {"concepts": concepts, "compare": cmp, "role": role, "pdf": str(final) if final else None,
            "tex": str(engine / tex_name), "pages": pages, "dropped": dropped,
            "built": bool(final), "error": "" if (ok or not build) else err}

def cover_note(job, facts, cmp, state_projects=None):
    idn = facts["identity"]
    best = max(facts["projects"], key=lambda p: _score(p["skills"], {c: {"weight": 1} for c in cmp["proven"] + cmp["learning"]}))
    return (f"Hello {job.get('company') or 'Hiring Team'} team,\n\nI'm applying for the {job['title']} role. I'm an MCA student at "
            f"St Aloysius Deemed to be University (2025-2027) and I {best['summary']}. "
            f"{('I work with ' + ', '.join(tx.name(c) for c in cmp['proven'][:5]) + '. ') if cmp['proven'] else ''}"
            f"My portfolio is https://{idn['portfolio']}/ and my code is at https://github.com/{idn['github']}.\n\n"
            f"I'd be glad to share more or take a short call. Thank you for your time.\n\nRegards,\n{idn['name'].title()}")

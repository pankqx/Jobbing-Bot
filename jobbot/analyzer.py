"""Turn a job description into weighted concepts and compare with what the candidate can prove."""
import re
from . import taxonomy as tx

REQ_HEAD = re.compile(r"(required|requirements|must have|key requirements|qualifications|responsibilit|eligibility|skills)", re.I)

def analyze(text):
    """-> {concept_id: {"weight": float, "level": "required"|"nice", "mentions": int}}"""
    out = {}
    nice_section = False
    for raw in re.split(r"[\n\r]+|(?<=[.;])\s+(?=[A-Z•])", text or ""):
        line = raw.strip(" \t•-*·")
        if not line:
            continue
        if tx.is_nice_line(line) and len(line) < 80:       # a heading such as "Good to Have:"
            nice_section = True
        elif REQ_HEAD.search(line) and len(line) < 60:      # a heading such as "Required Skills"
            nice_section = False
        nice = nice_section or tx.is_nice_line(line)
        for cid in tx.find_concepts(line):
            e = out.setdefault(cid, {"weight": 0.0, "level": "nice", "mentions": 0})
            e["mentions"] += 1
            e["weight"] += 1.0 if nice else 2.0
            if not nice:
                e["level"] = "required"
    for e in out.values():
        e["weight"] = round(min(e["weight"], 4.0), 1)       # cap repeated mentions
    return out

def skill_status(facts, github=None):
    """concept -> 'proven' | 'learning'. Only facts.json can make a skill claimable on a resume;
    GitHub evidence only *suggests* additions (see profile suggestions)."""
    return {k: v.get("status", "learning") for k, v in facts.get("skills", {}).items()}

def compare(concepts, status):
    matched_proven, matched_learning, gaps = [], [], []
    got = tot = 0.0
    for cid, e in concepts.items():
        w = e["weight"]; tot += w
        s = status.get(cid)
        if s == "proven":
            matched_proven.append(cid); got += w
        elif s == "learning":
            matched_learning.append(cid); got += 0.5 * w
        else:
            gaps.append(cid)
    order = lambda ids: sorted(ids, key=lambda c: -concepts[c]["weight"])
    return {"coverage": round(100 * got / tot) if tot else 0, "proven": order(matched_proven),
            "learning": order(matched_learning), "gaps": order(gaps), "total_weight": tot}

def report_md(title, company, concepts, cmp):
    L = [f"# Concept analysis - {title} @ {company or 'n/a'}", "",
         f"**Coverage of what the role asks for: {cmp['coverage']}%**  (proven = 100%, learning = 50%)", ""]
    def block(h, ids):
        if not ids: return
        L.append(f"## {h}")
        for c in ids:
            e = concepts[c]
            L.append(f"- **{tx.name(c)}** ({e['level']}, weight {e['weight']})")
        L.append("")
    block("You can prove these (use them on the resume)", cmp["proven"])
    block("You are learning these (shown honestly as 'learning')", cmp["learning"])
    if cmp["gaps"]:
        L.append("## Gaps - what to learn for this role (never added to the resume)")
        for c in cmp["gaps"]:
            e = concepts[c]
            L.append(f"- **{tx.name(c)}** ({e['level']}): {tx.learn_hint(c)}")
        L.append("")
    return "\n".join(L)

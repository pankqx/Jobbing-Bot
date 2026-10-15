import csv, datetime as dt, hashlib, re
from pathlib import Path

FIELDS = ["id", "date_found", "title", "company", "location", "url", "coverage", "gaps", "resume_pdf",
          "flags", "status", "applied_date", "source"]

def job_id(title, company, url):
    return hashlib.sha1(f"{url or ''}|{title}|{company}".lower().encode()).hexdigest()[:8]

class Tracker:
    def __init__(self, root):
        self.path = Path(root) / "data" / "tracker.csv"
        self.rows = {}
        if self.path.exists():
            with self.path.open(newline="", encoding="utf-8") as f:
                self.rows = {r["id"]: r for r in csv.DictReader(f)}
    def save(self):
        self.path.parent.mkdir(exist_ok=True)
        with self.path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, FIELDS); w.writeheader()
            for r in self.rows.values():
                w.writerow({k: r.get(k, "") for k in FIELDS})
    def mark(self, prefix, status):
        m = [k for k in self.rows if k.startswith(prefix)]
        if len(m) != 1:
            raise SystemExit(f"ID '{prefix}' matched {len(m)} rows")
        self.rows[m[0]]["status"] = status
        if status == "applied":
            self.rows[m[0]]["applied_date"] = dt.date.today().isoformat()
        self.save()
        return m[0]

def scam_flags(text, patterns):
    return [p for p in patterns if re.search(p, text, re.I)]

def excluded(text, cfg):
    t = text.lower()
    return [x for x in cfg["exclude_terms"] + cfg["senior_terms"] if x in t]

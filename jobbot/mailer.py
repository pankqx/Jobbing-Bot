"""Cold-email drafts (and optional capped sending). Review every draft; never bulk-blast."""
import csv, datetime as dt, os, re, smtplib, ssl
from email.message import EmailMessage
from pathlib import Path

def run(root, cfg, facts, resume_pdf_for, send=False, yes=False):
    root = Path(root); p = root / "contacts.csv"
    if not p.exists():
        raise SystemExit("Create contacts.csv with columns: company,name,email,role (see contacts.sample.csv)")
    sent_f = root / "data" / "sent_emails.csv"; today = dt.date.today().isoformat()
    sent_rows = list(csv.DictReader(sent_f.open(newline=""))) if sent_f.exists() else []
    sent = {r["email"] for r in sent_rows}; today_n = sum(1 for r in sent_rows if r["date"] == today)
    idn = facts["identity"]; n = 0
    (root / "output" / "drafts").mkdir(parents=True, exist_ok=True)
    for c in csv.DictReader(p.open(newline="", encoding="utf-8")):
        if c["email"] in sent:
            continue
        role = c.get("role") or "software development"
        subj = f"Internship enquiry - MCA student ({role}) - {idn['name'].title()}"
        pdf = resume_pdf_for(role, c["company"])
        body = (f"Hello {c.get('name') or 'Hiring Team'},\n\nI'm an MCA student at St Aloysius Deemed to be University "
                f"(2025-2027) looking for a 6-month internship for my 4th semester. I build full-stack and AI-assisted "
                f"products (portfolio: https://{idn['portfolio']}/, code: https://github.com/{idn['github']}). "
                f"I'd be grateful for a chance to interview for any {role} opening at {c['company']}. "
                f"My resume is attached.\n\nRegards,\n{idn['name'].title()}")
        (root / "output" / "drafts" / (re.sub(r'[^a-z0-9]+', '_', c['company'].lower()) + ".txt")).write_text(
            f"To: {c['email']}\nSubject: {subj}\nAttach: {pdf}\n\n{body}", encoding="utf-8")
        n += 1
        if not send:
            continue
        if today_n >= cfg["email_cap_per_day"]:
            print("Daily email cap reached."); break
        user, pw = os.getenv("GMAIL_USER"), os.getenv("GMAIL_APP_PASSWORD")
        if not (user and pw):
            raise SystemExit("Set GMAIL_USER and GMAIL_APP_PASSWORD (a Google App Password).")
        if not yes and input(f"Send to {c['email']}? [y/N] ").lower() != "y":
            continue
        m = EmailMessage(); m["From"], m["To"], m["Subject"] = user, c["email"], subj; m.set_content(body)
        if pdf and Path(pdf).exists():
            m.add_attachment(Path(pdf).read_bytes(), maintype="application", subtype="pdf", filename=Path(pdf).name)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as s:
            s.login(user, pw); s.send_message(m)
        new = not sent_f.exists(); sent_f.parent.mkdir(exist_ok=True)
        with sent_f.open("a", newline="") as fh:
            w = csv.writer(fh)
            if new: w.writerow(["date", "email", "company"])
            w.writerow([today, c["email"], c["company"]])
        today_n += 1; print("sent ->", c["email"])
    print(f"{n} draft(s) in output/drafts/")


def send_digest(root, today=None):
    """Email today's digest (+ tailored PDFs + cold-email drafts) to YOU. Needs GMAIL_USER, GMAIL_APP_PASSWORD, DIGEST_TO."""
    root = Path(root); today = today or dt.date.today().isoformat()
    user, pw, to = (os.getenv(k, "") for k in ("GMAIL_USER", "GMAIL_APP_PASSWORD", "DIGEST_TO"))
    if not (user and pw and to):
        raise SystemExit("Set GMAIL_USER, GMAIL_APP_PASSWORD and DIGEST_TO to email the digest.")
    dg = root / "output" / "digests" / f"{today}.md"
    body = dg.read_text(encoding="utf-8") if dg.exists() else "No digest was produced today."
    msg = EmailMessage(); msg["From"], msg["To"] = user, to; msg["Subject"] = f"jobbot digest {today}"
    msg.set_content(body)
    files = sorted((root / "output" / "resumes").glob("*.pdf"))[:10] + sorted((root / "output" / "drafts").glob("*.txt"))[:10]
    for f in files:
        kind = ("application", "pdf") if f.suffix == ".pdf" else ("text", "plain")
        msg.add_attachment(f.read_bytes(), maintype=kind[0], subtype=kind[1], filename=f.name)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as s:
        s.login(user, pw); s.send_message(msg)
    print(f"Digest emailed to {to} with {len(files)} attachment(s)")

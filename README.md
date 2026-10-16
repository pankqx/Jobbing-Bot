# jobbot (Jobbing-Bot)

A daily internship/job assistant for one person. It **finds** postings, **analyses the concepts** each role needs,
**compares them with what you can actually prove** (your `profile/facts.json` + your GitHub), **tailors a one-page
resume PDF**, blocks pay-for-offer-letter scams, tracks everything, and tells you which skills to learn next.

**It never submits applications for you.** Auto-applying breaks LinkedIn/Internshala terms and gets accounts banned;
you click Apply (about 2 minutes/day) using the shortlist, resume and cover note it prepares.

## The website (GitHub Pages) - `docs/`
Live at **https://pankqx.github.io/Jobbing-Bot/** once Pages is enabled (Settings -> Pages -> Source: **GitHub Actions**).
Paste a job description -> coverage, gaps, and a one-page A4 resume preview -> **Print / Save as PDF**, or download the
engine-format `.tex` files. Tabs: Tailor, My facts (edit everything), Tracker + "what to learn next", GitHub scan, Automation, Data (export/import).
- **Privacy:** the site is static and public, but your facts, tracker and optional GitHub token live only in *your* browser (localStorage).
  The repo ships `profile/facts.sample.json` (masked phone) - your real data is never committed (`profile/facts.json` is git-ignored).
- `docs/core.js` is a JavaScript port of the Python analyser/tailor; `node tests/parity.test.js` proves both give identical output.

## Daily automation (GitHub Actions) - with an off switch
`.github/workflows/daily.yml` runs at 09:00 IST: fetch -> score -> tailored PDFs -> cold-email drafts -> **digest emailed to you**.
It never applies anywhere. Because this repo is public, nothing personal is posted in Issues or artifacts; the digest goes by email only.
- **Turn OFF:** Settings -> Secrets and variables -> Actions -> Variables -> `AUTOMATION` = `off` (delete it or set `on` to resume).
  Or Actions -> Daily job run -> Disable workflow.
- **Secrets:** `FACTS_JSON` (base64 of your facts; the site's Automation tab has a copy button), `TRACKER_KEY` (any passphrase; encrypts the seen-jobs list),
  `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `DIGEST_TO`; optional `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `CONTACTS_CSV`.
- Job sources for the cloud run: Adzuna (enable in `config.json`), `rss_feeds`, and `job_urls` (career pages that publish schema.org JobPosting data).

## How it works
```
postings (inbox.csv / Adzuna API / RSS / page URLs)
   -> scam + seniority + remote filter
   -> concept extraction (103-concept taxonomy; required vs "good to have" weighting)
   -> compare with profile/facts.json   => proven / learning / GAP, coverage %
   -> tailored resume (LaTeX, auto-trimmed to ONE page) + cover note
   -> daily digest + tracker.csv + "what to learn next" report
```

### The honesty gate
A skill or bullet can appear on a generated resume **only if it is in `profile/facts.json`**.
- `proven`: you can explain it in an interview. `learning`: shown as "Building skills in: ...".
- Anything the job wants that you don't have is a **gap**: reported with a study hint, **never** written to the resume.
- `python -m jobbot profile` scans your GitHub and *suggests* additions (strong evidence = dependency/config/language;
  weak = README mention only). It never edits facts.json; you decide. It also lists skills you claim with no GitHub evidence.

## Editing your resume details (as much as you want)
Three ways, all feeding the same source of truth:
1. **Visual editor:** `python -m jobbot ui` opens http://127.0.0.1:8765 (local only). Edit identity, skills (proven/learning),
   projects, every bullet, experience, education, certifications, leadership; reorder, hide, pin; paste a job description to see
   coverage and gaps and build the PDF; optionally write your own Profile summary for that job.
2. **Edit `profile/facts.json` directly** (it is documented at the top of the file). `"hide": true` removes an item from every resume,
   `"pin": true` forces a project in.
3. **Edit the generated LaTeX** after any run: each tailored resume is written as a normal engine job file
   `resume_engine/jobs/gen_*.tex` + `resume_engine/main_gen_*.tex` (same format as `jobs/ai.tex`, `main_ai.tex`). Change anything, then
   `python -m jobbot build resume_engine/main_gen_xxx.tex`. Your original engine files (`data/`, `sections/`, `config/`, `jobs/`) are all included
   and still build as before.

## Setup
```
python3 --version        # 3.9+, no pip packages needed
# LaTeX with fontawesome5 for PDFs (TeX Live / MiKTeX). Without it you still get .tex + reports (set build_resumes false).
```
1. `cp profile/facts.sample.json profile/facts.json`, then edit it (your real skills/projects/bullets; git-ignored). Review every `status`. Or edit on the website and use Data -> Export.
2. `config.json`: cities, excluded terms, scam patterns, `latex_cmd`. Optional job API: free key at developer.adzuna.com ->
   set env `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` and `"adzuna": {"enabled": true}`.
3. Optional: `GITHUB_TOKEN` (read-only) to include private repos in `profile`.

## Commands
```
python -m jobbot ui                            # visual editor + tailor/preview (local)
python -m jobbot build resume_engine/main_x.tex  # rebuild a hand-edited resume
python -m jobbot profile                       # scan GitHub, suggest facts.json additions
python -m jobbot analyze --file jd.txt         # concepts needed, what you match, gaps to learn
python -m jobbot tailor  --file jd.txt --title "AI Intern" --company KVP   # one-page tailored PDF
python -m jobbot add-url https://company.com/careers/job1 ...   # add postings (JSON-LD JobPosting pages)
cp inbox.sample.csv inbox.csv                  # or paste postings: title,company,location,url,description
python -m jobbot daily                         # fetch + match + tailor top 8 + digest in output/digests/
python -m jobbot mark <id> applied             # track
python -m jobbot gaps                          # most-requested skills you lack across all jobs seen
python -m jobbot stats
python -m jobbot drafts [--send --yes]         # cold-email drafts from contacts.csv (send: capped 8/day, needs Gmail App Password)
```

## Run it every morning
- Windows Task Scheduler: daily 9:00, action `python -m jobbot daily`, start in this folder.
- Linux/Mac: `0 9 * * * cd /path/to/jobbot && python3 -m jobbot daily`

## Limits (be honest with yourself)
- It cannot search "all jobs". It uses sources that permit programmatic access; LinkedIn/Internshala/Naukri are intentionally not scraped.
  Paste those postings into `inbox.csv` or `add-url` (works for pages that publish schema.org JobPosting data).
- Concept extraction is keyword/taxonomy based (fast, deterministic, auditable); unusual terms not in `jobbot/taxonomy.py` are missed - add them.
- Cold email: a few personalised emails/day to real people. Never bulk-blast.
- Tests: `python -m unittest discover -s tests -v` (also run by GitHub Actions).

## Layout
`jobbot/` code - `profile/facts.json` your verified facts - `resume_engine/` your LaTeX resume engine (config/data/sections/jobs/main) - `jobbot/ui.py` visual editor - `config.json` - `tests/`

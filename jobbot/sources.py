"""Job sources. Only legitimate, permitted ways of finding jobs:
inbox.csv (you paste), Adzuna API (free key), RSS feeds, and individual posting URLs
(schema.org JobPosting JSON-LD that most company/career pages publish).
It deliberately does NOT scrape LinkedIn/Internshala/Naukri (terms of service)."""
import csv, html, json, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (jobbot personal use)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def strip_html(s):
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s or "")
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>", "\n", s)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()

def from_inbox(root):
    p = Path(root) / "inbox.csv"
    if not p.exists():
        return []
    with p.open(newline="", encoding="utf-8") as f:
        return [dict(r, source="inbox") for r in csv.DictReader(f)]

def from_rss(feeds, fetch=http_get):
    out = []
    for url in feeds:
        try:
            root = ET.fromstring(fetch(url))
        except Exception as e:
            print(f"  ! RSS failed {url}: {e}"); continue
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip()
            out.append({"title": t, "company": t.split(" at ")[-1] if " at " in t else "", "location": "",
                        "url": (it.findtext("link") or "").strip(),
                        "description": strip_html(it.findtext("description") or ""), "source": "rss"})
    return out

def from_adzuna(cfg, fetch=http_get):
    a = cfg.get("adzuna", {})
    app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    if not (a.get("enabled") and app_id and app_key):
        return []
    out = []
    for q in a["queries"]:
        for where in a["where"]:
            qs = urllib.parse.urlencode({"app_id": app_id, "app_key": app_key, "what": q, "where": where,
                                         "results_per_page": 20, "max_days_old": 7, "content-type": "application/json"})
            try:
                data = json.loads(fetch(f"https://api.adzuna.com/v1/api/jobs/{a.get('country','in')}/search/1?{qs}"))
            except Exception as e:
                print(f"  ! Adzuna failed ({q}/{where}): {e}"); continue
            for j in data.get("results", []):
                out.append({"title": j.get("title", ""), "company": (j.get("company") or {}).get("display_name", ""),
                            "location": (j.get("location") or {}).get("display_name", ""),
                            "url": j.get("redirect_url", ""), "description": strip_html(j.get("description", "")),
                            "source": "adzuna"})
    return out

def parse_posting_html(page, url=""):
    """Prefer schema.org JobPosting JSON-LD; fall back to visible page text."""
    for m in re.finditer(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page):
        try:
            data = json.loads(m.group(1))
        except Exception:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for d in items:
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                org = d.get("hiringOrganization") or {}
                loc = d.get("jobLocation") or {}
                if isinstance(loc, list): loc = loc[0] if loc else {}
                addr = (loc.get("address") or {}) if isinstance(loc, dict) else {}
                return {"title": d.get("title", ""), "company": org.get("name", "") if isinstance(org, dict) else str(org),
                        "location": addr.get("addressLocality", "") if isinstance(addr, dict) else "",
                        "url": url, "description": strip_html(d.get("description", "")), "source": "url"}
    t = re.search(r"(?is)<title>(.*?)</title>", page)
    return {"title": strip_html(t.group(1)) if t else url, "company": "", "location": "", "url": url,
            "description": strip_html(page)[:6000], "source": "url"}

def from_url(url, fetch=http_get):
    return parse_posting_html(fetch(url), url)

def from_job_urls(urls, fetch=http_get):
    """Career/posting pages that publish schema.org JobPosting data (the page owner's own markup)."""
    out = []
    for u in urls:
        try:
            if u.lower().startswith(("http://", "https://")):
                out.append(from_url(u, fetch))
        except Exception as e:
            print(f"  skipped {u}: {e}")
    return out

def gather(root, cfg):
    got = []
    for name, fn in (("inbox", lambda: from_inbox(root)), ("rss", lambda: from_rss(cfg.get("rss_feeds", []))),
                     ("adzuna", lambda: from_adzuna(cfg)), ("job_urls", lambda: from_job_urls(cfg.get("job_urls", [])))):
        try:
            got += fn() or []
        except Exception as e:
            print(f"  source {name} failed: {e}")
    return got

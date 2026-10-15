"""Read a GitHub profile (public API; set GITHUB_TOKEN to include your private repos and raise limits)
and work out which concepts each repo gives *evidence* for.

strong evidence = a dependency/manifest/language/config file shows it is really used.
weak evidence   = only mentioned in README/description/topics (may be aspirational)."""
import base64, json, os, urllib.request, urllib.error
from . import taxonomy as tx

API = "https://api.github.com"
MANIFESTS = ["package.json", "requirements.txt", "pyproject.toml", "pom.xml", "build.gradle", "build.gradle.kts",
             "app/build.gradle", "app/build.gradle.kts", "Dockerfile", "docker-compose.yml", "vercel.json",
             "firebase.json", "angular.json", "next.config.js", "next.config.mjs", "vite.config.js", "vite.config.ts"]
LANG_TO_CONCEPT = {"Python": "python", "JavaScript": "javascript", "TypeScript": "typescript", "Java": "java",
                   "Kotlin": "kotlin", "C#": "csharp", "HTML": "html", "CSS": "css", "C++": "cpp", "C": "cpp",
                   "Shell": "bash", "Dockerfile": "docker", "SCSS": "css"}
FILE_TO_CONCEPT = {"Dockerfile": "docker", "docker-compose.yml": "docker", "vercel.json": "deploy",
                   "firebase.json": "firebase", "angular.json": "angular", "next.config.js": "nextjs",
                   "next.config.mjs": "nextjs"}

def http_json(url, accept="application/vnd.github+json"):
    h = {"Accept": accept, "User-Agent": "jobbot"}
    if os.getenv("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=20) as r:
        body = r.read()
    return body if "raw" in accept else json.loads(body)

def fetch_profile(user, fetch=http_json, max_repos=40):
    repos_raw = fetch(f"{API}/users/{user}/repos?per_page=100&sort=pushed")
    repos = []
    for r in [x for x in repos_raw if not x.get("fork")][:max_repos]:
        name = r["name"]
        texts = {"desc": f"{r.get('description') or ''} {' '.join(r.get('topics') or [])}"}
        strong = set()
        try:
            langs = fetch(f"{API}/repos/{user}/{name}/languages")
        except Exception:
            langs = {}
        for l in langs:
            if l in LANG_TO_CONCEPT:
                strong.add(LANG_TO_CONCEPT[l])
        try:
            readme = fetch(f"{API}/repos/{user}/{name}/readme", accept="application/vnd.github.raw")
            texts["readme"] = (readme.decode("utf-8", "ignore") if isinstance(readme, bytes) else str(readme))[:6000]
        except Exception:
            texts["readme"] = ""
        manifest_text = ""
        for m in MANIFESTS:
            try:
                c = fetch(f"{API}/repos/{user}/{name}/contents/{m}")
            except Exception:
                continue
            if m in FILE_TO_CONCEPT:
                strong.add(FILE_TO_CONCEPT[m])
            if isinstance(c, dict) and c.get("content"):
                manifest_text += " " + base64.b64decode(c["content"]).decode("utf-8", "ignore")
        strong |= set(tx.find_concepts(manifest_text))
        weak = (set(tx.find_concepts(texts["desc"])) | set(tx.find_concepts(texts["readme"]))) - strong
        repos.append({"name": name, "description": r.get("description") or "", "private": bool(r.get("private")),
                      "url": r.get("html_url", ""), "pushed_at": r.get("pushed_at", ""),
                      "languages": list(langs), "strong": sorted(strong), "weak": sorted(weak)})
    evidence = {}
    for r in repos:
        for c in r["strong"]:
            evidence.setdefault(c, {"strong": [], "weak": []})["strong"].append(r["name"])
        for c in r["weak"]:
            evidence.setdefault(c, {"strong": [], "weak": []})["weak"].append(r["name"])
    return {"user": user, "repos": repos, "evidence": evidence}

def suggestions(profile, facts):
    """Concepts GitHub shows evidence for that are not yet in facts.json (you decide whether to add them)."""
    have = set(facts.get("skills", {}))
    s, w = [], []
    for c, e in profile["evidence"].items():
        if c in have:
            continue
        (s if e["strong"] else w).append((c, e["strong"] or e["weak"]))
    return s, w

/* jobbot core - JavaScript port of jobbot/analyzer.py + jobbot/tailor.py (kept identical by tests/parity.test.js).
   Pure functions, no DOM: runs in the browser and in Node. */
(function (root) {
  "use strict";
  const CAT_ORDER = ["lang", "frontend", "backend", "db", "ai", "data", "security", "devops", "cs", "mobile"];
  const NICE = /good to have|nice to have|preferred|advantage|a plus|bonus|optional|desirable|added benefit/i;
  const REQ_HEAD = /(required|requirements|must have|key requirements|qualifications|responsibilit|eligibility|skills)/i;

  let TAX = null, PATTERNS = null;
  const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\\/-]/g, "\\$&");
  function compileSyn(syn) {
    const cs = syn.startsWith("CS:"), s = cs ? syn.slice(3) : syn;
    return new RegExp("(?<![A-Za-z0-9])" + escapeRe(s).replace(/ /g, "[\\s\\-]+") + "(?![A-Za-z0-9])", cs ? "" : "i");
  }
  function init(taxonomy) {
    TAX = taxonomy; PATTERNS = {};
    for (const [id, v] of Object.entries(TAX.T)) PATTERNS[id] = v[2].map(compileSyn);
  }
  const name = id => (TAX.T[id] ? TAX.T[id][1] : id);
  const category = id => (TAX.T[id] ? TAX.T[id][0] : "cs");
  const hint = id => (TAX.T[id] ? TAX.T[id][3] : "");
  const findConcepts = text => Object.keys(PATTERNS).filter(id => PATTERNS[id].some(p => p.test(text)));
  const isNice = line => NICE.test(line);

  const stripChars = (s, chars) => { let a = 0, b = s.length; while (a < b && chars.includes(s[a])) a++; while (b > a && chars.includes(s[b - 1])) b--; return s.slice(a, b); };
  function pyRound(x) { const r = Math.round(x); return (Math.abs(x % 1) === 0.5 && r % 2 !== 0) ? r - 1 : r; } // Python rounds .5 to even

  function analyze(text) {
    const out = {}; let niceSection = false;
    for (const raw of (text || "").split(/[\n\r]+|(?<=[.;])\s+(?=[A-Z•])/)) {
      const line = stripChars(raw, " \t•-*·");
      if (!line) continue;
      if (isNice(line) && line.length < 80) niceSection = true;
      else if (REQ_HEAD.test(line) && line.length < 60) niceSection = false;
      const nice = niceSection || isNice(line);
      for (const cid of findConcepts(line)) {
        const e = out[cid] || (out[cid] = { weight: 0, level: "nice", mentions: 0 });
        e.mentions += 1; e.weight += nice ? 1.0 : 2.0;
        if (!nice) e.level = "required";
      }
    }
    for (const e of Object.values(out)) e.weight = Math.round(Math.min(e.weight, 4.0) * 10) / 10;
    return out;
  }
  const skillStatus = facts => { const o = {}; for (const [k, v] of Object.entries(facts.skills || {})) o[k] = v.status || "learning"; return o; };
  function compare(concepts, status) {
    const proven = [], learning = [], gaps = []; let got = 0, tot = 0;
    for (const [cid, e] of Object.entries(concepts)) {
      const w = e.weight; tot += w; const s = status[cid];
      if (s === "proven") { proven.push(cid); got += w; } else if (s === "learning") { learning.push(cid); got += 0.5 * w; } else gaps.push(cid);
    }
    const order = ids => ids.slice().sort((a, b) => concepts[b].weight - concepts[a].weight);
    return { coverage: tot ? pyRound(100 * got / tot) : 0, proven: order(proven), learning: order(learning), gaps: order(gaps), total_weight: tot };
  }

  // ---------- text helpers ----------
  const ESC = { "\\": "\\textbackslash{}", "&": "\\&", "%": "\\%", "$": "\\$", "#": "\\#", "_": "\\_", "{": "\\{", "}": "\\}", "~": "\\~{}", "^": "\\^{}" };
  const esc = s => s.split("->").map(p => Array.from(p).map(ch => ESC[ch] || ch).join("")).join("$\\rightarrow$");
  const mdinline = s => s.split("**").map((p, i) => i % 2 ? "\\textbf{" + esc(p) + "}" : esc(p)).join("");
  function cleanRole(title) {
    let t = title.replace(/\(.*?\)|\[.*?\]/g, "");
    t = t.replace(/\b(intern(ship)?|trainee|fresher|entry[- ]level)\b/gi, "");
    t = t.replace(/\s*[-|,/].*$/, ""); t = stripChars(t, " -|,"); t = t.replace(/\s+/g, " ");
    return (t || "Software Developer").slice(0, 45);
  }
  const slug = s => { const t = s.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40); return t || "job"; };
  const score = (skills, concepts) => skills.reduce((a, s) => a + (concepts[s] ? concepts[s].weight : 0), 0);

  // ---------- selection ----------
  function buildState(facts, concepts) {
    let projects = [];
    for (const p of facts.projects) {
      if (p.hide) continue;
      const bl = p.bullets.map((b, i) => [b, score(b.skills, concepts), i]).filter(x => !x[0].hide);
      if (!bl.length) continue;
      let keep = bl.filter(x => x[1] > 0);
      if (!keep.includes(bl[0])) keep = [bl[0]].concat(keep);
      keep = keep.slice().sort((a, b) => a[2] - b[2]).slice(0, 3);
      projects.push({ p, score: score(p.skills, concepts) + (p.pin ? 1000 : 0), bullets: keep });
    }
    projects.sort((a, b) => b.score - a.score);
    if (projects.filter(x => x.score >= 1000).length <= 4) projects = projects.slice(0, 4);
    const exp = [];
    for (const e of facts.experience) {
      if (e.hide) continue;
      const bl = e.bullets.map((b, i) => [b, score(b.skills, concepts), i]).filter(x => !x[0].hide);
      if (bl.length) exp.push({ e, bullets: bl.slice(0, 3) });
    }
    const certs = facts.certs.filter(c => !c.hide).map(c => [c, score(c.skills, concepts)]);
    const lead = facts.leadership.filter(l => !l.hide).map(l => [l, score(l.skills, concepts)]);
    return { projects, exp, certs, lead };
  }
  function argminBullet(list) { let j = 1; for (let k = 2; k < list.length; k++) if (list[k][1] < list[j][1]) j = k; return j; }
  function nextTrim(st) {
    const c = [];
    st.lead.forEach(([l, s], i) => c.push([s, 0, "lead", i]));
    st.certs.forEach(([x, s], i) => c.push([s, 1, "cert", i]));
    st.projects.forEach((p, pi) => { if (p.bullets.length > 1) { const j = argminBullet(p.bullets); c.push([p.bullets[j][1], 2, "pb", [pi, j]]); } });
    if (st.projects.length > 2) { const pi = st.projects.length - 1; c.push([st.projects[pi].score, 3, "proj", pi]); }
    st.exp.forEach((e, ei) => { if (e.bullets.length > 1) { const j = argminBullet(e.bullets); c.push([e.bullets[j][1], 4, "eb", [ei, j]]); } });
    if (!c.length) return null;
    let best = c[0]; for (const x of c) if (x[0] < best[0] || (x[0] === best[0] && x[1] < best[1])) best = x;
    const [, , kind, ref] = best; let desc;
    if (kind === "lead") desc = st.lead.splice(ref, 1)[0][0].text;
    else if (kind === "cert") desc = st.certs.splice(ref, 1)[0][0].text;
    else if (kind === "pb") desc = st.projects[ref[0]].bullets.splice(ref[1], 1)[0][0].text;
    else if (kind === "proj") desc = st.projects.splice(ref, 1)[0].p.title;
    else desc = st.exp[ref[0]].bullets.splice(ref[1], 1)[0][0].text;
    return kind + ": " + desc.slice(0, 40);
  }

  // ---------- skills / summary / location (structured, then rendered as TeX or HTML) ----------
  function skillGroups(facts, concepts, status) {
    const byCat = {};
    for (const [cid, st] of Object.entries(status)) if (st === "proven" && TAX.T[cid]) (byCat[category(cid)] = byCat[category(cid)] || []).push(cid);
    const catw = {}; for (const [c, ids] of Object.entries(byCat)) catw[c] = ids.reduce((a, x) => a + (concepts[x] ? concepts[x].weight : 0), 0);
    const ci = c => (CAT_ORDER.includes(c) ? CAT_ORDER.indexOf(c) : 99);
    const cats = Object.keys(byCat).sort((a, b) => (catw[b] - catw[a]) || (ci(a) - ci(b))).slice(0, 5);
    const tIndex = id => Object.keys(TAX.T).indexOf(id);
    const lines = cats.map(c => ({ label: TAX.cats[c] + ":", items: byCat[c].slice().sort((x, y) => ((concepts[y] ? concepts[y].weight : 0) - (concepts[x] ? concepts[x].weight : 0)) || (tIndex(x) - tIndex(y))).slice(0, 9).map(name) }));
    const learn = Object.entries(status).filter(([c, s]) => s === "learning" && concepts[c]).map(e => e[0]).sort((a, b) => concepts[b].weight - concepts[a].weight).slice(0, 8);
    if (learn.length) lines.push({ label: "Building skills in:", items: learn.map(name) });
    return lines;
  }
  function summaryPlain(facts, cmp, state, role, company) {
    const names = (ids, n) => ids.slice(0, n).map(name).join(", ");
    const best = state.projects.length ? state.projects[0].p : null;
    const proven = cmp.proven.length ? cmp.proven : Object.entries(skillStatus(facts)).filter(e => e[1] === "proven").map(e => e[0]).slice(0, 6);
    let t = "MCA student (" + ((facts.identity || {}).batch || "2027") + " batch) who builds working software end to end";
    if (best) t += ": I " + best.summary;
    t += ". Hands-on with " + names(proven, 7) + ".";
    if (cmp.learning.length) t += " Currently building skills in " + names(cmp.learning, 4) + ".";
    t += " Keen to contribute as " + role + (company ? " at " + company : "") + " and learn from an experienced team.";
    return t;
  }
  function locationParts(job, batch) {
    const loc = (job.location || "").trim();
    const intern = /intern|trainee/i.test((job.title || "") + " " + (job.description || ""));
    const tail = intern ? "Open to a 6-month internship" : "Available for full-time roles from " + (batch || "2027");
    if (/mangal/i.test(loc)) return ["Mangaluru, Karnataka", tail];
    const city = loc ? loc.split(/[,(]/)[0].trim() : "";
    return [city ? "Open to relocate to " + city : "Open to relocate across India", tail];
  }
  const isAiHeavy = concepts => { const m = {}; for (const [c, e] of Object.entries(concepts)) m[category(c)] = (m[category(c)] || 0) + e.weight; const tot = Object.values(m).reduce((a, b) => a + b, 0) || 1; return (m.ai || 0) / tot > 0.4; };

  // ---------- engine-format TeX (matches Python macros/job_tex/main_tex) ----------
  function macros(facts, job, concepts, cmp, state, role, ov) {
    ov = ov || {}; const idn = facts.identity, M = {};
    M.fullName = idn.name; M.emailAddr = idn.email; M.phoneNum = idn.phone; M.linkedinUser = idn.linkedin; M.githubUser = idn.github; M.portfolioUrl = idn.portfolio;
    M.jobTitle = ov.job_title || "MCA Student | Aspiring " + esc(role);
    const lp = locationParts(job, idn.batch);
    M.locationLine = ov.location_line || esc(lp[0]) + " \\ · \\ " + lp[1];
    M.profileSummary = ov.summary || esc(summaryPlain(facts, cmp, state, role, job.company || ""));
    M.skillsContent = skillGroups(facts, concepts, skillStatus(facts)).map(g => "\\textbf{" + esc(g.label) + "} " + esc(g.items.join(", "))).join(" \\\\\n");
    let o = [];
    for (const p of state.projects) {
      const q = p.p;
      const right = (q.link && !q.private) ? "\\href{" + q.link + "}{\\faGithub\\ Code}" : (q.meta ? "\\textit{" + esc(q.meta) + "}" : "");
      o.push("\\textbf{" + esc(q.title) + "} \\hfill " + right + " \\\\[-9pt]\n\\resumeItemListStart");
      for (const b of p.bullets) o.push("  \\item " + esc(b[0].text));
      o.push("\\resumeItemListEnd");
    }
    M.projectsContent = o.join("\n"); o = [];
    for (const e of state.exp) {
      o.push("\\resumeEntryTitle{" + esc(e.e.title) + "}{" + esc(e.e.date) + "}\n\\resumeItemListStart");
      for (const b of e.bullets) o.push("  \\item " + esc(b[0].text));
      o.push("\\resumeItemListEnd");
    }
    M.experienceContent = o.join("\n");
    M.educationContent = (facts.education || []).map(x => "\\textbf{" + esc(x.school) + "} --- " + esc(x.detail) + " \\hfill \\textit{" + esc(x.date) + "}").join(" \\\\[2pt]\n");
    M.certificationsContent = state.certs.map(c => esc(c[0].text)).join(" · ");
    M.leadershipContent = state.lead.length ? "\\begin{itemize}[leftmargin=1.15em, itemsep=1pt, topsep=1pt, parsep=0pt]\n" + state.lead.map(l => "  \\item " + mdinline(l[0].text)).join("\n") + "\n\\end{itemize}" : "";
    return M;
  }
  function jobTex(M, header) {
    const out = ["% " + header, "% Generated by jobbot in the same format as the other files in resume_engine/jobs/. Safe to edit by hand,", "% then rebuild with: python -m jobbot build <main file>   (re-running tailor overwrites it)."];
    for (const [k, v] of Object.entries(M)) out.push("\\renewcommand{\\" + k + "}{%\n" + v + "%\n}");
    return out.join("\n") + "\n";
  }
  function mainTex(jobName, aiHeavy, hasCert, hasLead) {
    const sec = ["header", "profile", "skills"].concat(aiHeavy ? ["projects", "experience"] : ["experience", "projects"], ["education"], hasCert ? ["certifications"] : [], hasLead ? ["leadership"] : []);
    return "% Generated by jobbot - same assembly as resume_engine/main.tex\n\\input{config/resume-config}\n" +
      ["personal", "profile", "skills", "experience", "projects", "education", "certifications", "leadership"].map(d => "\\input{data/" + d + "}").join("\n") +
      "\n\\input{jobs/" + jobName + "}\n\\begin{document}\n" + sec.map(s => "\\input{sections/" + s + "}").join("\n") + "\n\\end{document}\n";
  }

  function prepare(job, facts, ov) {
    const concepts = analyze((job.title || "") + "\n" + (job.description || ""));
    const status = skillStatus(facts), cmp = compare(concepts, status);
    const role = cleanRole(job.title || ""), state = buildState(facts, concepts);
    return { concepts, status, cmp, role, state, aiHeavy: isAiHeavy(concepts), ov: ov || {} };
  }
  function texFiles(job, facts, ctx) {
    const base = slug(job.company || "") + "_" + slug(ctx.role) + "_" + (job.id || "x");
    const M = macros(facts, job, ctx.concepts, ctx.cmp, ctx.state, ctx.role, ctx.ov);
    return { base, jobName: "gen_" + base, mainName: "main_gen_" + base,
      job: jobTex(M, (job.title || "") + " @ " + (job.company || "")),
      main: mainTex("gen_" + base, ctx.aiHeavy, ctx.state.certs.length > 0, ctx.state.lead.length > 0) };
  }
  root.JB = { init, analyze, compare, skillStatus, buildState, nextTrim, skillGroups, summaryPlain, locationParts, isAiHeavy, macros, jobTex, mainTex, prepare, texFiles,
    esc, mdinline, cleanRole, slug, name, category, hint, findConcepts, pyRound, get tax() { return TAX; } };
  if (typeof module !== "undefined" && module.exports) module.exports = root.JB;
})(typeof window !== "undefined" ? window : globalThis);

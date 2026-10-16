/* jobbot website - all data stays in this browser (localStorage). Depends on core.js (window.JB). */
(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const E = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const mem = {};
  const LS = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : (k in mem ? mem[k] : d); } catch (e) { return k in mem ? mem[k] : d; } },
    set(k, v) { mem[k] = v; try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } },
    raw(k) { try { return localStorage.getItem(k) || ""; } catch (e) { return ""; } },
    setRaw(k, v) { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch (e) {} }
  };
  const safeUrl = u => (/^https?:\/\//i.test(u || "") ? u : "");
  const mdHtml = s => String(s || "").split("**").map((p, i) => i % 2 ? "<b>" + E(p) + "</b>" : E(p)).join("");
  let toastT; function toast(m) { const t = $("#toast"); t.textContent = m; t.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("on"), 2600); }
  function download(name, text, type) { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type: type || "text/plain" })); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }

  const S = { facts: null, sample: null, tracker: LS.get("jobbot.tracker", []), job: LS.get("jobbot.job", { title: "", company: "", location: "", url: "", description: "" }), ctx: null, gh: null };
  const saveFacts = () => { if (!LS.set("jobbot.facts", S.facts)) toast("Browser storage is blocked - export your data before closing"); };
  const saveTracker = () => LS.set("jobbot.tracker", S.tracker);
  const getP = (o, p) => p.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
  function setP(o, p, v) { const ks = p.split("."); const last = ks.pop(); const t = ks.reduce((a, k) => a[k], o); t[last] = v; }
  const csvIds = s => String(s || "").split(",").map(x => x.trim().toLowerCase()).filter(Boolean);

  // ---------- tabs ----------
  const RENDER = { tailor: renderTailor, edit: renderEdit, tracker: renderTracker, github: renderGithub, auto: renderAuto, data: renderData };
  function showTab(t) {
    for (const b of document.querySelectorAll("#tabs button")) b.classList.toggle("on", b.dataset.tab === t);
    for (const k of Object.keys(RENDER)) $("#tab-" + k).hidden = k !== t;
    RENDER[t](); LS.setRaw("jobbot.tab", t);
  }

  // ---------- TAILOR ----------
  function renderTailor() {
    const j = S.job, el = $("#tab-tailor");
    el.innerHTML = `<div class="split"><div>
      <div class="card"><h2>1 · Paste the job</h2>
        <div class="row r2"><div><label>Job title</label><input id="j-title" value="${E(j.title)}" placeholder="Artificial Intelligence Engineer (Intern)"></div>
        <div><label>Company</label><input id="j-company" value="${E(j.company)}"></div>
        <div><label>Location</label><input id="j-location" value="${E(j.location)}" placeholder="Hyderabad"></div>
        <div><label>Link (optional)</label><input id="j-url" value="${E(j.url)}"></div></div>
        <label>Job description</label><textarea id="j-desc" style="min-height:190px">${E(j.description)}</textarea>
        <div class="bar"><button class="b p" id="go">Analyse &amp; tailor</button><button class="b" id="clear">Clear</button></div>
        <p class="muted small">Skills appear on the resume only if they are marked in "My facts". Required skills outweigh "good to have" ones. Gaps are never written to the resume - they go to your study list.</p></div>
      <div id="result"></div></div>
      <div id="sheetwrap"><div id="sheet"></div></div></div>`;
    const read = () => { S.job = { title: $("#j-title").value, company: $("#j-company").value, location: $("#j-location").value, url: $("#j-url").value, description: $("#j-desc").value }; LS.set("jobbot.job", S.job); };
    for (const id of ["j-title", "j-company", "j-location", "j-url", "j-desc"]) $("#" + id).addEventListener("input", read);
    $("#go").onclick = () => { read(); runTailor(); };
    $("#clear").onclick = () => { S.job = { title: "", company: "", location: "", url: "", description: "" }; LS.set("jobbot.job", S.job); S.ctx = null; renderTailor(); };
    if (S.job.title || S.job.description) runTailor(); else { $("#sheet").innerHTML = ""; fitScale(); }
  }
  function jobObj() { const j = S.job; return { id: JB.slug(j.company + j.title).slice(0, 8) || "x", title: j.title || "Software Developer", company: j.company, location: j.location, description: j.description }; }
  function runTailor() {
    const job = jobObj(), ctx = JB.prepare(job, S.facts, {});
    const dropped = [];
    drawSheet(job, ctx);
    const sheet = $("#sheet");
    for (let i = 0; i < 60 && sheet.scrollHeight > sheet.clientHeight + 1; i++) { const s = JB.nextTrim(ctx.state); if (!s) break; dropped.push(s); drawSheet(job, ctx); }
    ctx.dropped = dropped; ctx.overflow = sheet.scrollHeight > sheet.clientHeight + 1; ctx.job = job; S.ctx = ctx;
    const { cmp, concepts } = ctx, chip = (ids, cls) => ids.map(id => `<span class="chip ${cls}" title="${E(JB.hint(id))}">${E(JB.name(id))}</span>`).join("") || '<span class="muted small">none</span>';
    const nC = Object.keys(concepts).length;
    $("#result").innerHTML = `<div class="card"><h2>2 · Fit</h2>
      <div class="cov">${cmp.coverage}% <span class="muted small">coverage of ${nC} detected concepts</span></div>
      ${nC === 0 ? '<p class="small" style="color:var(--warn)">No known concepts found in this text - paste the full job description.</p>' : ""}
      <h3>You can show (proven)</h3>${chip(cmp.proven, "ok")}
      <h3>Honestly "learning"</h3>${chip(cmp.learning, "warn")}
      <h3>Gaps - not on the resume, go study these</h3>${chip(cmp.gaps, "bad")}
      ${dropped.length ? `<p class="small muted">To fit one page, left out: ${dropped.map(E).join(" · ")}</p>` : ""}
      ${ctx.overflow ? '<p class="small" style="color:var(--bad)">Still more than one page in this preview - shorten some bullets in My facts.</p>' : ""}
      <div class="bar"><button class="b p" id="print">Print / Save as PDF</button><button class="b" id="dl">Download .tex (resume engine)</button><button class="b" id="track">Add to tracker</button></div>
      <p class="small muted">In the print dialog choose <b>Save as PDF</b>, paper A4, margins None, and untick "Headers and footers". The .tex files drop into <code>resume_engine/</code> and build with your normal pdflatex flow; the preview font differs slightly from LaTeX.</p></div>`;
    $("#print").onclick = () => { const t = document.title; document.title = "K_S_Pankaj_" + JB.slug(ctx.role); window.print(); document.title = t; };
    $("#dl").onclick = () => { const f = JB.texFiles(job, S.facts, ctx); download(f.jobName + ".tex", f.job); setTimeout(() => download(f.mainName + ".tex", f.main), 300); toast("Put jobs file in resume_engine/jobs/ and main file in resume_engine/"); };
    $("#track").onclick = () => addTracked(job, ctx);
    fitScale();
  }
  function addTracked(job, ctx) {
    S.tracker.unshift({ id: Date.now().toString(36), title: S.job.title, company: S.job.company, location: S.job.location, url: S.job.url, status: "saved", notes: "", coverage: ctx.cmp.coverage, gaps: ctx.cmp.gaps.map(g => [g, ctx.concepts[g].weight]), added: new Date().toISOString().slice(0, 10) });
    saveTracker(); toast("Added to tracker");
  }
  function drawSheet(job, ctx) {
    const f = S.facts, idn = f.identity, M = JB.macros(f, job, ctx.concepts, ctx.cmp, ctx.state, ctx.role, {});
    const role = ctx.role, st = ctx.state;
    const lp = JB.locationParts(job, idn.batch);
    const summary = JB.summaryPlain(f, ctx.cmp, st, role, job.company || "");
    const skills = JB.skillGroups(f, ctx.concepts, ctx.status).map(g => `<div><b>${E(g.label)}</b> ${E(g.items.join(", "))}</div>`).join("");
    const proj = st.projects.map(p => { const q = p.p, u = safeUrl(q.link); return `<div class="hd"><b>${E(q.title)}</b><span>${(u && !q.private) ? `<a href="${E(u)}">Code</a>` : (q.meta ? `<i>${E(q.meta)}</i>` : "")}</span></div><ul>${p.bullets.map(b => `<li>${E(b[0].text)}</li>`).join("")}</ul>`; }).join("");
    const exp = st.exp.map(e => `<div class="hd"><b>${E(e.e.title)}</b><span>${E(e.e.date)}</span></div><ul>${e.bullets.map(b => `<li>${E(b[0].text)}</li>`).join("")}</ul>`).join("");
    const edu = (f.education || []).map(x => `<div class="hd"><span><b>${E(x.school)}</b> — ${E(x.detail)}</span><i>${E(x.date)}</i></div>`).join("");
    const sec = (t, h) => h ? `<h4>${t}</h4>${h}` : "";
    const first = ctx.aiHeavy ? [sec("Projects", proj), sec("Experience", exp)] : [sec("Experience", exp), sec("Projects", proj)];
    const link = (u, label) => `<a href="${E(safeUrl("https://" + u))}">${E(label)}</a>`;
    $("#sheet").innerHTML = `<h1>${E(idn.name)}</h1><div class="jt">MCA Student | Aspiring ${E(role)}</div>
      <div class="ct">${E(idn.email)} · ${E(idn.phone)} · ${link("linkedin.com/in/" + idn.linkedin, "linkedin.com/in/" + idn.linkedin)} · ${link("github.com/" + idn.github, "github.com/" + idn.github)}${idn.portfolio ? " · " + link(idn.portfolio, idn.portfolio) : ""}</div>
      <div class="ct">${E(lp[0])} · ${E(lp[1])}</div>
      ${sec("Profile", E(summary))}${sec("Technical Skills", skills)}${first.join("")}${sec("Education", edu)}
      ${sec("Certifications", st.certs.map(c => E(c[0].text)).join(" · "))}
      ${st.lead.length ? sec("Leadership &amp; Activities", `<ul>${st.lead.map(l => `<li>${mdHtml(l[0].text)}</li>`).join("")}</ul>`) : ""}`;
  }
  function fitScale() { const w = $("#sheetwrap"), s = $("#sheet"); if (!w || !s) return; const avail = Math.min(w.parentElement.clientWidth - 8, 794); const k = Math.min(1, avail / 794); s.style.transform = k < 1 ? `scale(${k})` : ""; w.style.height = k < 1 ? (1123 * k + 10) + "px" : ""; }
  window.addEventListener("resize", fitScale);

  // ---------- EDIT FACTS ----------
  const fld = (path, label, type) => { const v = getP(S.facts, path); return `<div><label>${label}</label>${type === "area" ? `<textarea data-p="${path}">${E(v)}</textarea>` : `<input data-p="${path}" value="${E(v)}">`}</div>`; };
  const bulletRows = (base, arr) => (arr || []).map((b, i) => `<div class="bul"><input data-p="${base}.${i}.text" value="${E(b.text)}" aria-label="bullet text">
      <input data-p="${base}.${i}.skills" data-csv="1" value="${E((b.skills || []).join(", "))}" list="ids" aria-label="skill ids" placeholder="skill ids"><label style="margin:0"><input type="checkbox" data-p="${base}.${i}.hide" ${b.hide ? "checked" : ""}> hide</label>
      <button class="b d" data-act="del" data-path="${base}" data-i="${i}">✕</button></div>`).join("");
  function renderEdit() {
    const f = S.facts, tx = JB.tax, ids = Object.keys(tx.T);
    const opts = ids.sort((a, b) => JB.name(a).localeCompare(JB.name(b))).map(id => `<option value="${id}">${E(JB.name(id))}</option>`).join("");
    const rows = Object.entries(f.skills).map(([id, v]) => `<tr><td>${E(JB.name(id))} <span class="muted small">(${E(tx.cats[JB.category(id)] || "")})</span></td><td><select data-p="skills.${id}.status"><option ${v.status === "proven" ? "selected" : ""}>proven</option><option ${v.status === "learning" ? "selected" : ""}>learning</option></select></td><td><button class="b d" data-act="delskill" data-id="${id}">✕</button></td></tr>`).join("");
    $("#tab-edit").innerHTML = `<datalist id="ids">${ids.map(i => `<option value="${i}">`).join("")}</datalist>
      <div class="card"><h2>Honesty rule</h2><p class="small muted" style="margin:0"><b>proven</b> = you can explain it in an interview (shown under Skills). <b>learning</b> = shown only as "Building skills in". Anything else never appears. Changes save automatically in this browser.</p></div>
      <div class="card"><h2>Identity</h2><div class="row r2">${["name", "email", "phone", "linkedin", "github", "portfolio", "degree_line", "batch"].map(k => fld("identity." + k, k)).join("")}</div></div>
      <div class="card"><h2>Skills</h2><div class="scroll"><table>${rows}</table></div>
        <div class="bar"><select id="newskill" style="max-width:260px">${opts}</select><select id="newst" style="max-width:140px"><option>proven</option><option>learning</option></select><button class="b" id="addskill">Add skill</button></div></div>
      <div class="card"><h2>Projects</h2>${f.projects.map((p, i) => `<div class="item"><div class="row r2">${fld(`projects.${i}.title`, "Title")}${fld(`projects.${i}.link`, "Link (https://…)")}${fld(`projects.${i}.meta`, "Tag line")}${fld(`projects.${i}.skills`, "Skill ids (comma)").replace('data-p', 'data-csv="1" data-p')}</div>
        ${fld(`projects.${i}.summary`, "One-line summary (used in the Profile sentence: “I …”)", "area")}
        <label style="display:inline-block"><input type="checkbox" data-p="projects.${i}.pin" ${p.pin ? "checked" : ""}> always include</label> <label style="display:inline-block"><input type="checkbox" data-p="projects.${i}.private" ${p.private ? "checked" : ""}> private repo (no link)</label> <label style="display:inline-block"><input type="checkbox" data-p="projects.${i}.hide" ${p.hide ? "checked" : ""}> hide</label>
        <h3>Bullets</h3>${bulletRows(`projects.${i}.bullets`, p.bullets)}<div class="bar"><button class="b" data-act="addbullet" data-path="projects.${i}.bullets">+ bullet</button><button class="b d" data-act="del" data-path="projects" data-i="${i}">Delete project</button></div></div>`).join("")}
        <button class="b" data-act="addproject">+ Project</button></div>
      <div class="card"><h2>Experience</h2>${f.experience.map((e, i) => `<div class="item"><div class="row r2">${fld(`experience.${i}.title`, "Title — company")}${fld(`experience.${i}.date`, "Dates")}</div>
        <label style="display:inline-block"><input type="checkbox" data-p="experience.${i}.hide" ${e.hide ? "checked" : ""}> hide</label><h3>Bullets</h3>${bulletRows(`experience.${i}.bullets`, e.bullets)}
        <div class="bar"><button class="b" data-act="addbullet" data-path="experience.${i}.bullets">+ bullet</button><button class="b d" data-act="del" data-path="experience" data-i="${i}">Delete</button></div></div>`).join("")}<button class="b" data-act="addexp">+ Experience</button></div>
      <div class="card"><h2>Education</h2>${f.education.map((e, i) => `<div class="item"><div class="row r2">${fld(`education.${i}.school`, "School")}${fld(`education.${i}.detail`, "Degree / detail")}${fld(`education.${i}.date`, "Dates")}</div><button class="b d" data-act="del" data-path="education" data-i="${i}">Delete</button></div>`).join("")}<button class="b" data-act="addedu">+ Education</button></div>
      <div class="card"><h2>Certifications</h2>${f.certs.map((c, i) => `<div class="bul"><input data-p="certs.${i}.text" value="${E(c.text)}"><input data-csv="1" data-p="certs.${i}.skills" value="${E((c.skills || []).join(", "))}" list="ids"><label style="margin:0"><input type="checkbox" data-p="certs.${i}.hide" ${c.hide ? "checked" : ""}> hide</label><button class="b d" data-act="del" data-path="certs" data-i="${i}">✕</button></div>`).join("")}<button class="b" data-act="addcert">+ Certification</button></div>
      <div class="card"><h2>Leadership &amp; activities</h2><p class="small muted">Use **bold** for the role name.</p>${f.leadership.map((c, i) => `<div class="bul"><input data-p="leadership.${i}.text" value="${E(c.text)}"><input data-csv="1" data-p="leadership.${i}.skills" value="${E((c.skills || []).join(", "))}" list="ids"><label style="margin:0"><input type="checkbox" data-p="leadership.${i}.hide" ${c.hide ? "checked" : ""}> hide</label><button class="b d" data-act="del" data-path="leadership" data-i="${i}">✕</button></div>`).join("")}<button class="b" data-act="addlead">+ Item</button></div>`;
  }
  document.addEventListener("input", e => bindEdit(e));
  document.addEventListener("change", e => bindEdit(e));
  function bindEdit(e) {
    const t = e.target; if (!t.dataset || !t.dataset.p || !$("#tab-edit").contains(t)) return;
    let v = t.type === "checkbox" ? t.checked : t.value;
    if (t.dataset.csv) { v = csvIds(v); const bad = v.filter(x => !JB.tax.T[x]); if (bad.length && e.type === "change") toast("Unknown skill id: " + bad.join(", ")); v = v.filter(x => JB.tax.T[x]); }
    if (t.type === "checkbox" && !v) { setP(S.facts, t.dataset.p, undefined); } else setP(S.facts, t.dataset.p, v);
    saveFacts();
    if (t.tagName === "SELECT" && t.dataset.p.startsWith("skills.")) renderEdit();
  }
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-act]"); if (!b || !$("#tab-edit").contains(b)) return;
    const f = S.facts, a = b.dataset.act, arr = p => getP(f, p);
    if (a === "del") { if (!confirm("Delete this item?")) return; arr(b.dataset.path).splice(+b.dataset.i, 1); }
    else if (a === "delskill") delete f.skills[b.dataset.id];
    else if (a === "addskill" || b.id === "addskill") return;
    else if (a === "addbullet") arr(b.dataset.path).push({ text: "", skills: [] });
    else if (a === "addproject") f.projects.push({ id: "p" + Date.now().toString(36), title: "New project", link: "", meta: "", summary: "", private: false, skills: [], bullets: [{ text: "", skills: [] }] });
    else if (a === "addexp") f.experience.push({ title: "Role — Company", date: "", bullets: [{ text: "", skills: [] }] });
    else if (a === "addedu") f.education.push({ school: "", detail: "", date: "" });
    else if (a === "addcert") f.certs.push({ text: "", skills: [] });
    else if (a === "addlead") f.leadership.push({ text: "", skills: [] });
    saveFacts(); renderEdit();
  });
  document.addEventListener("click", e => { if (e.target.id === "addskill") { const id = $("#newskill").value; S.facts.skills[id] = { status: $("#newst").value }; saveFacts(); renderEdit(); toast("Added " + JB.name(id)); } });

  // ---------- TRACKER ----------
  const STATUSES = ["saved", "applied", "interview", "offer", "rejected", "skipped"];
  function renderTracker() {
    const t = S.tracker, agg = {};
    for (const x of t) if (!["skipped", "rejected"].includes(x.status)) for (const [g, w] of x.gaps || []) agg[g] = (agg[g] || 0) + w;
    const plan = Object.entries(agg).sort((a, b) => b[1] - a[1]).slice(0, 10);
    $("#tab-tracker").innerHTML = `<div class="card"><h2>Applications (${t.length})</h2>
      <p class="small muted">Track what you applied for yourself - this tool never applies for you. Applications are submitted by you on the company's own page.</p>
      ${t.length ? `<div class="scroll"><table><tr><th>Job</th><th>Fit</th><th>Status</th><th>Notes</th><th></th></tr>${t.map((x, i) => `<tr><td><b>${E(x.title)}</b><br><span class="muted small">${E(x.company)} ${E(x.location)} · ${E(x.added)}</span>${safeUrl(x.url) ? `<br><a href="${E(safeUrl(x.url))}" target="_blank" rel="noopener noreferrer">open posting</a>` : ""}</td>
        <td>${x.coverage}%</td><td><select data-ti="${i}" data-k="status">${STATUSES.map(s => `<option ${s === x.status ? "selected" : ""}>${s}</option>`).join("")}</select></td>
        <td><input data-ti="${i}" data-k="notes" value="${E(x.notes)}"></td><td><button class="b d" data-tdel="${i}">✕</button></td></tr>`).join("")}</table></div>` : '<p class="muted">Nothing yet. Tailor a resume and press "Add to tracker".</p>'}
      <div class="bar"><button class="b" id="tcsv">Export CSV</button></div></div>
      <div class="card"><h2>What to learn next</h2><p class="small muted">Gaps that show up most (weighted) across your open applications.</p>
      ${plan.length ? `<ol>${plan.map(([g, w]) => `<li><b>${E(JB.name(g))}</b> <span class="muted small">(weight ${Math.round(w * 10) / 10})</span><br><span class="small">${E(JB.hint(g))}</span></li>`).join("")}</ol>` : '<p class="muted">No gaps recorded yet.</p>'}</div>`;
  }
  document.addEventListener("input", e => { const t = e.target; if (t.dataset && t.dataset.ti !== undefined) { S.tracker[+t.dataset.ti][t.dataset.k] = t.value; saveTracker(); if (t.tagName === "SELECT") renderTracker(); } });
  document.addEventListener("click", e => {
    const d = e.target.closest("[data-tdel]"); if (d && confirm("Remove from tracker?")) { S.tracker.splice(+d.dataset.tdel, 1); saveTracker(); renderTracker(); }
    if (e.target.id === "tcsv") { const q = v => '"' + String(v == null ? "" : v).replace(/"/g, '""').replace(/^([=+\-@])/, "'$1") + '"'; download("tracker.csv", ["added,title,company,location,url,status,coverage,notes"].concat(S.tracker.map(x => [x.added, x.title, x.company, x.location, x.url, x.status, x.coverage, x.notes].map(q).join(","))).join("\n"), "text/csv"); }
  });

  // ---------- GITHUB SCAN ----------
  const MANIFESTS = ["package.json", "requirements.txt", "pyproject.toml", "pom.xml", "build.gradle", "build.gradle.kts", "Dockerfile", "docker-compose.yml", "vercel.json", "firebase.json", "angular.json", "next.config.js", "next.config.mjs"];
  const LANG = { Python: "python", JavaScript: "javascript", TypeScript: "typescript", Java: "java", Kotlin: "kotlin", "C#": "csharp", HTML: "html", CSS: "css", "C++": "cpp", C: "cpp", Shell: "bash", Dockerfile: "docker", SCSS: "css" };
  const FILEC = { Dockerfile: "docker", "docker-compose.yml": "docker", "vercel.json": "deploy", "firebase.json": "firebase", "angular.json": "angular", "next.config.js": "nextjs", "next.config.mjs": "nextjs" };
  function renderGithub() {
    const g = S.gh;
    $("#tab-github").innerHTML = `<div class="card"><h2>Check your GitHub for evidence</h2>
      <p class="small muted">Reads your public repos (languages, dependency files, README) and shows which skills your code really proves. A token is optional (raises the rate limit, and lets you include private repos); it is kept only in this tab's memory unless you tick the box.</p>
      <div class="row r2"><div><label>GitHub username</label><input id="gh-user" value="${E(S.facts.identity.github)}"></div><div><label>Token (optional, read-only)</label><input id="gh-tok" type="password" autocomplete="off" value="${E(LS.raw("jobbot.token"))}"></div></div>
      <label style="display:inline-block"><input type="checkbox" id="gh-keep" ${LS.raw("jobbot.token") ? "checked" : ""}> remember token in this browser</label>
      <div class="bar"><button class="b p" id="gh-go">Scan</button><span id="gh-msg" class="muted small"></span></div></div><div id="gh-out">${g ? ghHtml(g) : ""}</div>`;
    $("#gh-go").onclick = ghScan;
  }
  async function ghFetch(url, tok, raw) {
    const h = { Accept: raw ? "application/vnd.github.raw" : "application/vnd.github+json" }; if (tok) h.Authorization = "Bearer " + tok;
    const r = await fetch(url, { headers: h }); if (!r.ok) { const err = new Error("HTTP " + r.status); err.status = r.status; throw err; }
    return raw ? r.text() : r.json();
  }
  async function ghScan() {
    const user = $("#gh-user").value.trim(), tok = $("#gh-tok").value.trim(), msg = $("#gh-msg");
    if (!/^[A-Za-z0-9-]{1,39}$/.test(user)) return toast("Enter a valid GitHub username");
    LS.setRaw("jobbot.token", $("#gh-keep").checked ? tok : "");
    $("#gh-go").disabled = true; const repos = [], strongAll = {}, weakAll = {};
    try {
      const list = (await ghFetch("https://api.github.com/users/" + user + "/repos?per_page=100&sort=pushed", tok)).filter(r => !r.fork).slice(0, 30);
      let n = 0;
      for (const r of list) {
        msg.textContent = "Reading " + r.name + " (" + (++n) + "/" + list.length + ")…";
        const strong = new Set(), base = "https://api.github.com/repos/" + user + "/" + r.name;
        try { for (const l of Object.keys(await ghFetch(base + "/languages", tok))) if (LANG[l]) strong.add(LANG[l]); } catch (e) { if (e.status === 403) throw e; }
        let root = []; try { root = await ghFetch(base + "/contents/", tok); } catch (e) { if (e.status === 403) throw e; }
        let mtext = ""; const have = new Set((Array.isArray(root) ? root : []).map(x => x.name));
        for (const m of MANIFESTS) if (have.has(m)) { if (FILEC[m]) strong.add(FILEC[m]); try { mtext += " " + (await ghFetch(base + "/contents/" + m, tok, true)).slice(0, 20000); } catch (e) {} }
        for (const c of JB.findConcepts(mtext)) strong.add(c);
        let readme = ""; try { readme = (await ghFetch(base + "/readme", tok, true)).slice(0, 6000); } catch (e) {}
        const weak = new Set(JB.findConcepts((r.description || "") + " " + (r.topics || []).join(" ") + " " + readme)); for (const s of strong) weak.delete(s);
        for (const s of strong) strongAll[s] = (strongAll[s] || 0) + 1; for (const w of weak) weakAll[w] = (weakAll[w] || 0) + 1;
        repos.push({ name: r.name, strong: [...strong], weak: [...weak] });
      }
      S.gh = { user, repos, strongAll, weakAll }; msg.textContent = "Done."; $("#gh-out").innerHTML = ghHtml(S.gh);
    } catch (e) { msg.textContent = e.status === 403 ? "GitHub rate limit reached - add a token or try later." : "Failed (" + e.message + "). Check the username / token."; }
    $("#gh-go").disabled = false;
  }
  function ghHtml(g) {
    const sk = S.facts.skills, strong = Object.keys(g.strongAll), missing = strong.filter(s => !sk[s]), unsupported = Object.entries(sk).filter(([id, v]) => v.status === "proven" && !g.strongAll[id]).map(x => x[0]);
    const chip = (ids, cls) => ids.map(id => `<span class="chip ${cls}">${E(JB.name(id))}${g.strongAll[id] ? " ×" + g.strongAll[id] : ""}</span>`).join("") || '<span class="muted small">none</span>';
    return `<div class="card"><h2>Result for ${E(g.user)} (${g.repos.length} repos)</h2>
      <h3>Your code proves (strong evidence)</h3>${chip(strong, "ok")}
      <h3>In your code but not in My facts</h3>${chip(missing, "warn")}${missing.length ? '<div class="bar"><button class="b" id="gh-add">Add these as “learning”</button></div>' : ""}
      <h3>Marked proven, but no GitHub evidence</h3>${chip(unsupported, "bad")}<p class="small muted">Fine if it comes from work or college, but be ready to explain it in an interview.</p></div>`;
  }
  document.addEventListener("click", e => { if (e.target.id === "gh-add" && S.gh) { for (const s of Object.keys(S.gh.strongAll)) if (!S.facts.skills[s] && JB.tax.T[s]) S.facts.skills[s] = { status: "learning" }; saveFacts(); toast("Added - promote to proven in My facts once you can explain them"); renderGithub(); } });

  // ---------- AUTOMATION ----------
  const REPO = "pankqx/Jobbing-Bot";
  function b64(s) { return btoa(String.fromCharCode(...new TextEncoder().encode(s))); }
  function renderAuto() {
    $("#tab-auto").innerHTML = `<div class="card"><h2>Daily automation (GitHub Actions)</h2>
      <p>Every morning (≈ 9:00 IST) a GitHub Action finds new jobs, scores them against your facts, builds tailored LaTeX PDFs for the best matches, writes cold-email drafts, and <b>emails you a digest</b>. It never submits an application.</p>
      <h3>Switch it OFF / ON</h3>
      <ol><li>Open <a href="https://github.com/${REPO}/settings/variables/actions" target="_blank" rel="noopener noreferrer">Settings → Secrets and variables → Actions → Variables</a>.</li>
      <li>Create (or edit) the variable <code>AUTOMATION</code>. Value <code>off</code> = stopped. Delete it or set <code>on</code> = running.</li>
      <li>Alternative: <a href="https://github.com/${REPO}/actions/workflows/daily.yml" target="_blank" rel="noopener noreferrer">Actions → Daily job run → ⋯ → Disable workflow</a>.</li></ol>
      <p class="small muted">Run it once by hand: Actions → Daily job run → Run workflow.</p></div>
    <div class="card"><h2>One-time setup (repo secrets)</h2>
      <p class="small">Settings → Secrets and variables → Actions → <b>Secrets</b>:</p>
      <table><tr><td><code>FACTS_JSON</code></td><td>Your facts, base64 (button below). Keeps your real phone/email out of the public repo.</td></tr>
      <tr><td><code>TRACKER_KEY</code></td><td>Any long random passphrase - encrypts the "already seen" list.</td></tr>
      <tr><td><code>GMAIL_USER</code>, <code>GMAIL_APP_PASSWORD</code>, <code>DIGEST_TO</code></td><td>Sender Gmail, its App Password (needs 2-step verification), and where to send the digest.</td></tr>
      <tr><td><code>ADZUNA_APP_ID</code>, <code>ADZUNA_APP_KEY</code></td><td>Optional: free job-search API keys.</td></tr>
      <tr><td><code>CONTACTS_CSV</code></td><td>Optional: recruiter/HR contacts for cold-email drafts.</td></tr></table>
      <div class="bar"><button class="b p" id="copyfacts">Copy FACTS_JSON value</button></div>
      <p class="small muted">The copied text contains your facts including phone number. Paste it only into the GitHub secret box.</p></div>`;
    $("#copyfacts").onclick = async () => { try { await navigator.clipboard.writeText(b64(JSON.stringify(S.facts))); toast("Copied. Paste it into the FACTS_JSON secret."); } catch (e) { toast("Clipboard blocked - use Data → Export instead"); } };
  }

  // ---------- DATA ----------
  function renderData() {
    $("#tab-data").innerHTML = `<div class="card"><h2>Backup &amp; restore</h2><p class="small muted">Everything lives in this browser only. Export a copy now and then - clearing site data would erase it.</p>
      <div class="bar"><button class="b p" id="exp">Export everything (.json)</button><label class="b" style="margin:0;cursor:pointer">Import…<input type="file" id="imp" accept="application/json" hidden></label><button class="b d" id="reset">Reset to sample facts</button></div>
      <p class="small muted">To also use the data with the Python tool or the daily automation, save the exported facts as <code>profile/facts.json</code> locally (never commit it to the public repo).</p></div>`;
    $("#exp").onclick = () => download("jobbot-backup.json", JSON.stringify({ version: 1, facts: S.facts, tracker: S.tracker }, null, 2), "application/json");
    $("#imp").onchange = ev => { const f = ev.target.files[0]; if (!f) return; const rd = new FileReader(); rd.onload = () => { try { const d = JSON.parse(rd.result), facts = d.facts || d; const err = validate(facts); if (err) return toast("Not imported: " + err); S.facts = facts; if (Array.isArray(d.tracker)) { S.tracker = d.tracker; saveTracker(); } saveFacts(); toast("Imported"); } catch (e) { toast("Not a valid backup file"); } }; rd.readAsText(f); };
    $("#reset").onclick = () => { if (confirm("Replace your facts with the sample ones? Export first if unsure.")) { S.facts = JSON.parse(JSON.stringify(S.sample)); saveFacts(); toast("Reset"); } };
  }
  function validate(f) {
    if (!f || typeof f !== "object") return "not an object";
    if (!f.identity || typeof f.identity !== "object") return "missing identity";
    for (const k of ["projects", "experience", "certs", "leadership", "education"]) if (!Array.isArray(f[k])) return "missing list: " + k;
    if (!f.skills || typeof f.skills !== "object" || Array.isArray(f.skills)) return "missing skills";
    for (const p of f.projects.concat(f.experience)) if (!Array.isArray(p.bullets)) return "an entry has no bullets list";
    return "";
  }

  // ---------- boot ----------
  async function boot() {
    try {
      const [tax, sample] = await Promise.all([fetch("taxonomy.json").then(r => r.json()), fetch("facts.sample.json").then(r => r.json())]);
      JB.init(tax); S.sample = sample;
      const saved = LS.get("jobbot.facts", null);
      S.facts = saved && !validate(saved) ? saved : JSON.parse(JSON.stringify(sample));
      $("#tabs").addEventListener("click", e => { const b = e.target.closest("button[data-tab]"); if (b) showTab(b.dataset.tab); });
      const t = LS.raw("jobbot.tab"); showTab(RENDER[t] ? t : "tailor");
      window.__ready = true;
    } catch (e) { document.querySelector("main").innerHTML = '<div class="card">Could not load the app data: ' + E(e.message) + "</div>"; }
  }
  window.__jobbot = S;
  boot();
})();

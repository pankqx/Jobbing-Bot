"""Local web editor: python -m jobbot ui  ->  http://127.0.0.1:8765
Edit every resume detail (identity, skills, projects, bullets, experience, education, certs, leadership),
then paste a job description to analyse it and build a tailored one-page PDF. Runs only on your machine."""
import json, shutil, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote
from . import taxonomy as tx
from .analyzer import skill_status, analyze, compare
from .tailor import tailor_resume
from .tracker import job_id
from .paths import facts_path, facts_write_path

STATUSES = {"proven", "learning"}

def validate_facts(f):
    errs = []
    for k in ("identity", "skills", "projects", "experience", "education", "certs", "leadership"):
        if k not in f:
            errs.append(f"missing '{k}'")
    if errs:
        return errs
    for c, v in f["skills"].items():
        if c not in tx.T: errs.append(f"unknown skill id '{c}'")
        if v.get("status") not in STATUSES: errs.append(f"skill '{c}': status must be proven or learning")
    for p in f["projects"]:
        if not p.get("title") or not p.get("bullets"): errs.append(f"project '{p.get('title','?')}' needs a title and at least one bullet")
    for e in f["experience"]:
        if not e.get("title"): errs.append("experience entry without title")
    for k in ("name", "email", "phone", "github", "portfolio"):
        if not f["identity"].get(k): errs.append(f"identity.{k} is empty")
    return errs

def save_facts(root, f):
    errs = validate_facts(f)
    if errs:
        return {"ok": False, "errors": errs}
    p = facts_write_path(root)
    if p.exists():
        shutil.copy(p, p.with_suffix(".json.bak"))
    p.write_text(json.dumps(f, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"ok": True}

def handle_tailor(payload, root):
    cfg = json.loads((Path(root) / "config.json").read_text())
    facts = json.loads(facts_path(root).read_text(encoding="utf-8"))
    job = {"title": payload.get("title") or "Role", "company": payload.get("company", ""),
           "location": payload.get("location", ""), "description": payload.get("description", ""), "url": ""}
    job["id"] = job_id(job["title"], job["company"], job["description"][:200])
    ov = {"summary": payload["summary"]} if payload.get("summary", "").strip() else None
    r = tailor_resume(job, facts, cfg, root, build=bool(payload.get("build")), overrides=ov)
    cmp, con = r["compare"], r["concepts"]
    item = lambda c: {"name": tx.name(c), "level": con[c]["level"], "weight": con[c]["weight"], "hint": tx.learn_hint(c)}
    return {"coverage": cmp["coverage"], "proven": [item(c) for c in cmp["proven"]],
            "learning": [item(c) for c in cmp["learning"]], "gaps": [item(c) for c in cmp["gaps"]],
            "pdf": Path(r["pdf"]).name if r["pdf"] else None, "tex": r["tex"], "pages": r["pages"],
            "dropped": r["dropped"], "error": r["error"]}

def make_handler(root, port):
    root = Path(root)
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _ok_host(self):
            host = self.headers.get("Host", ""); origin = self.headers.get("Origin")
            good = {f"127.0.0.1:{port}", f"localhost:{port}"}
            return host in good and (origin is None or origin.replace("http://", "") in good)
        def _send(self, code, body, ctype="application/json"):
            b = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code); self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store")
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if not self._ok_host(): return self._send(403, "{}")
            p = unquote(self.path.split("?")[0])
            if p == "/": return self._send(200, HTML, "text/html; charset=utf-8")
            if p == "/api/facts": return self._send(200, facts_path(root).read_text(encoding="utf-8"))
            if p == "/api/taxonomy":
                return self._send(200, json.dumps([{"id": k, "name": v[1], "category": tx.CATEGORIES[v[0]]} for k, v in tx.T.items()]))
            if p.startswith("/files/"):
                f = (root / "output" / "resumes" / Path(p[7:]).name)
                if f.suffix == ".pdf" and f.exists(): return self._send(200, f.read_bytes(), "application/pdf")
            self._send(404, "{}")
        def do_POST(self):
            if not self._ok_host(): return self._send(403, "{}")
            try:
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if self.path == "/api/facts": return self._send(200, json.dumps(save_facts(root, data)))
                if self.path == "/api/tailor": return self._send(200, json.dumps(handle_tailor(data, root)))
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)}))
            self._send(404, "{}")
    return H

def serve(root, port=8765, open_browser=True):
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(root, port))
    print(f"Resume editor: http://127.0.0.1:{port}  (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass

HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>jobbot resume editor</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1c2330;--mut:#667085;--acc:#1f4e79;--line:#dfe3ea;--bad:#b42318;--ok:#067647}
@media(prefers-color-scheme:dark){:root{--bg:#12161c;--card:#1b212b;--ink:#e6e9ef;--mut:#98a2b3;--acc:#7fb2e5;--line:#2c3441;--bad:#f97066;--ok:#47cd89}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,sans-serif}
header{position:sticky;top:0;background:var(--card);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;z-index:5}
header h1{font-size:16px;margin:0 12px 0 0}nav{display:flex;gap:4px;flex-wrap:wrap}
button,select,input,textarea{font:inherit;color:inherit}
nav button{border:1px solid var(--line);background:transparent;padding:6px 12px;border-radius:8px;cursor:pointer}
nav button.on{background:var(--acc);color:var(--bg);border-color:var(--acc)}
main{max-width:980px;margin:0 auto;padding:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px}
label{display:block;font-size:12px;color:var(--mut);margin:8px 0 2px}
input[type=text],textarea,select{width:100%;padding:7px 9px;border:1px solid var(--line);border-radius:8px;background:var(--bg)}
textarea{min-height:62px;resize:vertical}.row{display:flex;gap:8px;align-items:flex-start}.row>*{flex:1}.row>.sm{flex:0 0 auto}
.btn{border:1px solid var(--acc);background:var(--acc);color:var(--bg);padding:7px 14px;border-radius:8px;cursor:pointer}
.btn.ghost{background:transparent;color:var(--acc)}.btn.del{border-color:var(--bad);color:var(--bad);background:transparent}
.mut{color:var(--mut);font-size:13px}.bad{color:var(--bad)}.ok{color:var(--ok)}
.pill{display:inline-block;padding:2px 9px;border-radius:99px;border:1px solid var(--line);margin:2px;font-size:13px}
.pill.g{border-color:var(--bad);color:var(--bad)}.pill.p{border-color:var(--ok);color:var(--ok)}
h3{margin:4px 0 8px;font-size:15px}table{width:100%;border-collapse:collapse}td{padding:4px 6px;border-bottom:1px solid var(--line)}
iframe{width:100%;height:760px;border:1px solid var(--line);border-radius:8px;background:#fff}
</style></head><body>
<header><h1>jobbot · resume editor</h1><nav id="nav"></nav><span style="flex:1"></span><span id="msg" class="mut"></span><button class="btn" onclick="save()">Save all changes</button></header>
<main id="main"></main>
<script>
const TABS=["Identity","Skills","Projects","Experience","Education & more","Tailor to a job"];let F,TAX=[],tab=0,RES=null;
const $=(t,a={},...k)=>{const e=document.createElement(t);for(const[x,v]of Object.entries(a)){if(x.startsWith("on"))e[x]=v;else if(x==="value")e.value=v;else if(x==="checked")e.checked=v;else e.setAttribute(x,v)}for(const c of k.flat())if(c!=null)e.append(c.nodeType?c:document.createTextNode(c));return e};
const byName=Object.create(null),byId=Object.create(null);
const ids2names=a=>(a||[]).map(i=>byId[i]?byId[i].name:i).join(", ");
const names2ids=s=>s.split(",").map(x=>x.trim()).filter(Boolean).map(x=>{const l=x.toLowerCase();return byName[l]||(byId[l]?l:null)||("?"+x)});
async function load(){F=await(await fetch("/api/facts")).json();TAX=await(await fetch("/api/taxonomy")).json();TAX.forEach(t=>{byName[t.name.toLowerCase()]=t.id;byId[t.id]=t});draw()}
function msg(t,c){const m=document.getElementById("msg");m.textContent=t;m.className=c||"mut"}
async function save(){const r=await(await fetch("/api/facts",{method:"POST",body:JSON.stringify(F)})).json();r.ok?msg("Saved ✓ (backup: facts.json.bak)","ok"):msg("Not saved: "+r.errors.join("; "),"bad")}
function field(lbl,obj,key,{area,sm}={}){const i=area?$("textarea",{value:obj[key]||"",oninput:e=>obj[key]=e.target.value}):$("input",{type:"text",value:obj[key]||"",oninput:e=>obj[key]=e.target.value});return $("div",{},$("label",{},lbl),i)}
function chk(lbl,obj,key){return $("label",{style:"display:inline-flex;gap:5px;margin-right:12px;align-items:center"},$("input",{type:"checkbox",checked:!!obj[key],onchange:e=>obj[key]=e.target.checked}),lbl)}
function skillsField(lbl,obj){const w=$("div",{}),warn=$("div",{class:"mut"});const i=$("input",{type:"text",list:"taxlist",value:ids2names(obj.skills),oninput:e=>{obj.skills=names2ids(e.target.value).filter(x=>!x.startsWith("?"));const bad=names2ids(e.target.value).filter(x=>x.startsWith("?"));warn.textContent=bad.length?"Unknown (ignored): "+bad.map(b=>b.slice(1)).join(", "):""}});w.append($("label",{},lbl+" (concepts that make this item get picked for matching jobs)"),i,warn);return w}
function move(arr,i,d){const j=i+d;if(j<0||j>=arr.length)return;[arr[i],arr[j]]=[arr[j],arr[i]];draw()}
function bullets(owner){const w=$("div",{});owner.bullets.forEach((b,i)=>{w.append($("div",{class:"card",style:"background:var(--bg)"},field("Bullet",b,"text",{area:1}),$("div",{class:"row"},skillsField("Skills",b),$("div",{class:"sm"},chk("Hide",b,"hide"),$("button",{class:"btn del",onclick:()=>{owner.bullets.splice(i,1);draw()}},"Delete")))))});w.append($("button",{class:"btn ghost",onclick:()=>{owner.bullets.push({text:"",skills:[]});draw()}},"+ Add bullet"));return w}
function draw(){const nav=document.getElementById("nav");nav.innerHTML="";TABS.forEach((t,i)=>nav.append($("button",{class:i===tab?"on":"",onclick:()=>{tab=i;draw()}},t)));const m=document.getElementById("main");m.innerHTML="";
m.append($("datalist",{id:"taxlist"},TAX.map(t=>$("option",{value:t.name},t.category))));
if(tab===0){const c=$("div",{class:"card"},$("h3",{},"Identity & contact"));for(const[k,l]of[["name","Full name (as on resume)"],["email","Email"],["phone","Phone"],["linkedin","LinkedIn username"],["github","GitHub username"],["portfolio","Portfolio URL (no https://)"]])c.append(field(l,F.identity,k));m.append(c)}
if(tab===1){const c=$("div",{class:"card"},$("h3",{},"Skills — only these can appear on a resume"),$("p",{class:"mut"},"proven = you can explain it in an interview. learning = shown as “Building skills in”. Anything not listed here is treated as a gap and never written on a resume."));
const t=$("table");Object.entries(F.skills).sort((a,b)=>(byId[a[0]]?.category||"").localeCompare(byId[b[0]]?.category||"")).forEach(([id,v])=>{t.append($("tr",{},$("td",{},byId[id]?byId[id].name:id),$("td",{class:"mut"},byId[id]?.category||""),$("td",{},$("select",{onchange:e=>v.status=e.target.value},...["proven","learning"].map(s=>$("option",{value:s,selected:v.status===s?"":null},s)))),$("td",{},$("button",{class:"btn del",onclick:()=>{delete F.skills[id];draw()}},"Remove"))))});c.append(t);
const sel=$("select",{},...TAX.filter(x=>!F.skills[x.id]).map(x=>$("option",{value:x.id},x.category+" — "+x.name)));const st=$("select",{},$("option",{value:"learning"},"learning"),$("option",{value:"proven"},"proven"));
c.append($("div",{class:"row",style:"margin-top:10px"},sel,$("div",{class:"sm"},st),$("button",{class:"btn sm",onclick:()=>{if(sel.value){F.skills[sel.value]={status:st.value};draw()}}},"Add skill")));m.append(c)}
if(tab===2){F.projects.forEach((p,i)=>{m.append($("div",{class:"card"},$("div",{class:"row"},$("h3",{},p.title||"New project"),$("div",{class:"sm"},$("button",{class:"btn ghost",onclick:()=>move(F.projects,i,-1)},"↑"),$("button",{class:"btn ghost",onclick:()=>move(F.projects,i,1)},"↓"),$("button",{class:"btn del",onclick:()=>{if(confirm("Delete project?")){F.projects.splice(i,1);draw()}}},"Delete"))),
field("Title",p,"title"),$("div",{class:"row"},field("GitHub link (leave empty if private)",p,"link"),field("Subtitle shown when no link (e.g. Hackathon, Hosted on Vercel)",p,"meta")),field("One-line summary (used in the Profile: “I …”)",p,"summary",{area:1}),skillsField("Project skills",p),$("div",{},chk("Private repo (hide link)",p,"private"),chk("Pin (always include)",p,"pin"),chk("Hide from all resumes",p,"hide")),$("h3",{},"Bullets"),bullets(p)))});
m.append($("button",{class:"btn",onclick:()=>{F.projects.push({id:"p"+Date.now(),title:"",link:"",meta:"",summary:"",private:false,skills:[],bullets:[{text:"",skills:[]}]});draw()}},"+ Add project"))}
if(tab===3){F.experience.forEach((e,i)=>{m.append($("div",{class:"card"},$("div",{class:"row"},$("h3",{},e.title||"New experience"),$("div",{class:"sm"},$("button",{class:"btn del",onclick:()=>{if(confirm("Delete?")){F.experience.splice(i,1);draw()}}},"Delete"))),field("Title — Company",e,"title"),field("Date",e,"date"),chk("Hide from all resumes",e,"hide"),$("h3",{},"Bullets"),bullets(e)))});
m.append($("button",{class:"btn",onclick:()=>{F.experience.push({title:"",date:"",bullets:[{text:"",skills:[]}]});draw()}},"+ Add experience"))}
if(tab===4){const ed=$("div",{class:"card"},$("h3",{},"Education"));F.education.forEach((x,i)=>ed.append($("div",{class:"row"},field("School",x,"school"),field("Degree / detail",x,"detail"),field("Dates",x,"date"),$("div",{class:"sm"},$("button",{class:"btn del",onclick:()=>{F.education.splice(i,1);draw()}},"×")))));ed.append($("button",{class:"btn ghost",onclick:()=>{F.education.push({school:"",detail:"",date:""});draw()}},"+ Add education"));m.append(ed);
for(const[key,title,hint]of[["certs","Certifications","Plain text"],["leadership","Leadership & community","LaTeX allowed, e.g. \\textbf{Role} — text"]]){const c=$("div",{class:"card"},$("h3",{},title),$("p",{class:"mut"},hint));F[key].forEach((x,i)=>c.append($("div",{class:"card",style:"background:var(--bg)"},field("Text",x,"text",{area:1}),$("div",{class:"row"},skillsField("Skills",x),$("div",{class:"sm"},chk("Hide",x,"hide"),$("button",{class:"btn del",onclick:()=>{F[key].splice(i,1);draw()}},"Delete"))))));c.append($("button",{class:"btn ghost",onclick:()=>{F[key].push({text:"",skills:[]});draw()}},"+ Add"));m.append(c)}}
if(tab===5){const J={title:"",company:"",location:"",description:"",summary:""};const c=$("div",{class:"card"},$("h3",{},"Paste a job description"),$("div",{class:"row"},field("Job title",J,"title"),field("Company",J,"company"),field("Location",J,"location")),field("Job description",J,"description",{area:1}),field("Optional: write your own Profile summary (leave empty for auto)",J,"summary",{area:1}));
c.querySelectorAll("textarea")[0].style.minHeight="180px";
const out=$("div",{});const go=async b=>{await save();msg(b?"Building…":"Analysing…");const r=await(await fetch("/api/tailor",{method:"POST",body:JSON.stringify({...J,build:b})})).json();msg("");RES=r;show(out)};
c.append($("div",{class:"row",style:"margin-top:10px"},$("button",{class:"btn ghost",onclick:()=>go(false)},"Analyse concepts only"),$("button",{class:"btn",onclick:()=>go(true)},"Build one-page PDF")));m.append(c,out);if(RES)show(out)}}
function show(out){out.innerHTML="";const r=RES;if(r.error&&!r.pdf&&r.error.length&&!r.proven)return out.append($("div",{class:"card bad"},r.error));
const pill=(x,c)=>$("span",{class:"pill "+c,title:x.hint||""},x.name+(x.level==="required"?" ★":""));
out.append($("div",{class:"card"},$("h3",{},"Coverage of what the role asks: "+r.coverage+"%"),$("div",{},$("b",{},"You can prove: "),r.proven.length?r.proven.map(x=>pill(x,"p")):"—"),$("div",{},$("b",{},"Learning: "),r.learning.length?r.learning.map(x=>pill(x,"")):"—"),$("div",{},$("b",{},"Gaps (hover for how to learn; never written on the resume): "),r.gaps.length?r.gaps.map(x=>pill(x,"g")):"none"),$("p",{class:"mut"},"★ = required by the posting")));
if(r.pdf)out.append($("div",{class:"card"},$("h3",{},"Tailored resume ("+r.pages+" page)"),r.dropped.length?$("p",{class:"mut"},"Trimmed to fit one page: "+r.dropped.join("; ")):"",$("p",{},$("a",{href:"/files/"+r.pdf,target:"_blank"},"Open / download PDF")," · editable LaTeX: ",$("code",{},r.tex)),$("iframe",{src:"/files/"+r.pdf})));
else if(r.error)out.append($("div",{class:"card bad"},"PDF not built: "+r.error))}
load();
</script></body></html>"""

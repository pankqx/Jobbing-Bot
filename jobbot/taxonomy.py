"""Concept taxonomy: id -> (category, display name, synonyms, learn hint).
A synonym starting with 'CS:' is matched case-sensitively (e.g. CS:AI, CS:REST)."""
import re

CATEGORIES = {
    "lang": "Languages", "frontend": "Frontend", "backend": "Backend & APIs", "db": "Databases",
    "devops": "DevOps & Tools", "ai": "AI & ML", "data": "Data & Analytics",
    "security": "Security & Systems", "cs": "CS Fundamentals", "mobile": "Mobile",
}
T = {
 # languages
 "python": ("lang", "Python", ["python"], "Practise daily: lists/dicts, OOP, file I/O, then small projects."),
 "javascript": ("lang", "JavaScript", ["javascript", "ecmascript", "CS:JS", "es6"], "javascript.info (closures, async, DOM)."),
 "typescript": ("lang", "TypeScript", ["typescript"], "TypeScript handbook; convert a small JS project."),
 "java": ("lang", "Java", ["java", "core java"], "OOP + collections + streams basics."),
 "kotlin": ("lang", "Kotlin", ["kotlin"], "Kotlin docs + one Android screen."),
 "csharp": ("lang", "C#", ["c#", "c sharp"], "Microsoft Learn C# path."),
 "sql": ("lang", "SQL", ["sql", "pl/sql", "t-sql"], "Joins, GROUP BY/HAVING, window functions (SQLZoo, LeetCode SQL)."),
 "html": ("lang", "HTML5", ["html", "html5"], "MDN HTML."),
 "css": ("lang", "CSS3", ["css", "css3", "sass", "scss"], "MDN CSS: flexbox, grid."),
 "cpp": ("lang", "C/C++", ["c++", "c programming", "CS:C/C++"], "Basics + pointers."),
 "bash": ("lang", "Bash", ["bash", "shell scripting", "shell script"], "Linux command line + small scripts."),
 # frontend
 "react": ("frontend", "React", ["react", "reactjs", "react.js"], "react.dev tutorial; build a CRUD app."),
 "nextjs": ("frontend", "Next.js", ["next.js", "nextjs"], "Next.js learn course."),
 "angular": ("frontend", "Angular", ["angular", "angularjs"], "Angular tour of heroes."),
 "vue": ("frontend", "Vue", ["vue", "vue.js", "vuejs"], "Vue docs."),
 "tailwind": ("frontend", "Tailwind CSS", ["tailwind", "tailwindcss"], "Tailwind docs."),
 "responsive": ("frontend", "Responsive design", ["responsive design", "responsive", "mobile-first", "cross-browser"], "Media queries, flex/grid."),
 "redux": ("frontend", "Redux", ["redux", "state management"], "Redux Toolkit docs."),
 # backend
 "nodejs": ("backend", "Node.js", ["node.js", "nodejs", "node js"], "Node + Express REST API with a database."),
 "express": ("backend", "Express.js", ["express", "express.js", "expressjs"], "Build a CRUD API with auth."),
 "rest": ("backend", "REST APIs", ["restful", "rest api", "rest apis", "rest services", "web api", "web apis", "CS:REST"], "HTTP verbs/status codes; build and document an API."),
 "aspnet": ("backend", "ASP.NET Core", ["asp.net", ".net core", ".net", "dotnet"], "Microsoft Learn ASP.NET Core."),
 "spring": ("backend", "Spring Boot", ["spring boot", "spring framework"], "Spring Boot REST tutorial."),
 "django": ("backend", "Django", ["django"], "Django official tutorial."),
 "flask": ("backend", "Flask", ["flask"], "Flask mega-tutorial."),
 "fastapi": ("backend", "FastAPI", ["fastapi"], "FastAPI docs."),
 "graphql": ("backend", "GraphQL", ["graphql"], "GraphQL intro."),
 "microservices": ("backend", "Microservices", ["microservices", "micro-services"], "Monolith vs microservices; one small split project."),
 "auth": ("backend", "Authentication & access control", ["authentication", "authorization", "authorisation", "oauth", "jwt", "rbac", "access control", "role-based", "session management"], "JWT + roles in a small API."),
 "apiint": ("backend", "API integration", ["api integration", "third-party api", "third party api", "integrating apis", "integrate apis", "integrating ai models and apis", "integration of apis"], "Call a public API with error handling."),
 # databases
 "postgresql": ("db", "PostgreSQL", ["postgresql", "postgres"], "Install locally; joins/indexes."),
 "mysql": ("db", "MySQL", ["mysql"], "Same SQL skills on MySQL."),
 "mongodb": ("db", "MongoDB", ["mongodb", "mongo db", "mongoose"], "CRUD + schema design."),
 "sqlite": ("db", "SQLite", ["sqlite"], "Python sqlite3."),
 "firebase": ("db", "Firebase/Firestore", ["firebase", "firestore"], "Firestore docs + rules."),
 "redis": ("db", "Redis", ["redis"], "Caching basics."),
 "nosql": ("db", "NoSQL", ["nosql", "no-sql"], "Document vs relational modelling."),
 "orm": ("db", "ORM (EF Core)", ["entity framework", "orm", "sqlalchemy", "hibernate", "prisma", "sequelize"], "Pick one ORM and build CRUD."),
 "dbdesign": ("db", "Database design", ["database design", "normalization", "normalisation", "schema design", "rdbms", "databases"], "ER diagrams, 1NF-3NF."),
 # devops
 "git": ("devops", "Git", ["git", "version control"], "Branching, merge, rebase, PR flow."),
 "github": ("devops", "GitHub", ["github"], "PRs, Actions, Pages."),
 "docker": ("devops", "Docker", ["docker", "containers", "containerization", "containerisation"], "Dockerize a small app."),
 "kubernetes": ("devops", "Kubernetes", ["kubernetes", "k8s"], "Minikube basics."),
 "linux": ("devops", "Linux", ["linux", "ubuntu", "unix"], "Command line, permissions, processes."),
 "aws": ("devops", "AWS", ["aws", "amazon web services", "ec2", "s3 bucket"], "AWS free tier: EC2 + S3 + RDS."),
 "azure": ("devops", "Azure", ["azure"], "Azure fundamentals (AZ-900)."),
 "gcp": ("devops", "Google Cloud", ["gcp", "google cloud"], "GCP free tier basics."),
 "cloud": ("devops", "Cloud basics", ["cloud computing", "cloud services", "cloud exposure", "cloud platforms", "cloud"], "Deploy one app to a cloud VM."),
 "cicd": ("devops", "CI/CD", ["ci/cd", "cicd", "github actions", "jenkins", "continuous integration", "continuous deployment", "devops"], "GitHub Actions: test + deploy."),
 "deploy": ("devops", "Deployment (Vercel/Pages)", ["vercel", "netlify", "github pages", "heroku", "deployment", "deploying"], "Deploy a project end to end."),
 # AI / ML
 "ml": ("ai", "Machine learning", ["machine learning", "CS:ML", "ml models", "supervised learning", "predictive model", "predictive modeling"], "Andrew Ng ML course + Kaggle Learn."),
 "deeplearning": ("ai", "Deep learning", ["deep learning", "neural network", "neural networks", "cnn", "rnn"], "fast.ai or PyTorch basics."),
 "nlp": ("ai", "NLP", ["nlp", "natural language processing"], "Tokenization, embeddings, simple classifier."),
 "llm": ("ai", "LLMs", ["llm", "llms", "large language model", "large language models"], "Call an LLM API; read model docs."),
 "genai": ("ai", "Generative AI", ["generative ai", "genai", "gen ai", "CS:AI/ML", "CS:GenAI"], "Build a small LLM app."),
 "ai": ("ai", "Artificial intelligence", ["artificial intelligence", "CS:AI", "ai-based", "ai based", "ai applications", "intelligent applications"], "AI fundamentals (IBM SkillsBuild, Elements of AI)."),
 "prompt": ("ai", "Prompt engineering", ["prompt engineering", "prompt design", "prompting"], "Few-shot, structured outputs, evaluation."),
 "rag": ("ai", "RAG / embeddings", ["rag", "retrieval augmented", "retrieval-augmented", "vector database", "embeddings", "langchain", "llamaindex"], "Build a PDF Q&A with embeddings."),
 "llmapi": ("ai", "LLM APIs (Claude/OpenAI)", ["openai", "claude api", "anthropic", "gemini api", "openrouter", "llm api", "llm apis", "ai apis", "huggingface", "hugging face"], "Use one provider API with retries and key safety."),
 "numpy": ("ai", "NumPy", ["numpy"], "NumPy quickstart; vector ops."),
 "pandas": ("ai", "Pandas", ["pandas"], "Pandas 10-minute guide; clean a CSV."),
 "sklearn": ("ai", "scikit-learn", ["scikit-learn", "sklearn", "scikit learn"], "Train/test split, pipeline, metrics."),
 "pytorch": ("ai", "PyTorch", ["pytorch"], "PyTorch 60-minute blitz."),
 "tensorflow": ("ai", "TensorFlow/Keras", ["tensorflow", "keras"], "Keras quickstart."),
 "cv": ("ai", "Computer vision", ["computer vision", "opencv", "image processing"], "OpenCV basics."),
 "modeleval": ("ai", "Model evaluation", ["model evaluation", "evaluate models", "evaluating models", "output validation", "model validation", "evaluation metrics", "evaluation"], "Accuracy/precision/recall, cross-validation."),
 "statistics": ("ai", "Statistics", ["statistics", "statistical", "probability", "basic statistics"], "Khan Academy stats; mean/variance/distributions."),
 "mlops": ("ai", "Model deployment", ["mlops", "model deployment", "model serving"], "Serve a model with FastAPI + Docker."),
 # data
 "excel": ("data", "Microsoft Excel", ["excel", "microsoft excel", "pivot tables", "pivot table", "vlookup", "xlookup", "lookup functions"], "Formulas, lookups, pivot tables (Excel practice sheets)."),
 "gsheets": ("data", "Google Sheets", ["google sheets", "spreadsheets", "spreadsheet"], "Same as Excel basics."),
 "powerbi": ("data", "Power BI", ["power bi", "powerbi"], "Power BI Desktop (free) guided project."),
 "tableau": ("data", "Tableau", ["tableau"], "Tableau Public free."),
 "dashboards": ("data", "Dashboards", ["dashboard", "dashboards", "dashboard development"], "Build one dashboard from a public dataset."),
 "dataviz": ("data", "Data visualization", ["data visualization", "data visualisation", "visualizations", "visualisations", "matplotlib", "seaborn", "plotly", "charts"], "Matplotlib/Plotly + good chart rules."),
 "etl": ("data", "Data pipelines (ETL)", ["etl", "data pipeline", "data pipelines", "data integration"], "Extract-transform-load a CSV into SQL."),
 "dataclean": ("data", "Data cleaning & validation", ["data cleaning", "data cleansing", "data preparation", "data validation", "preprocessing", "data accuracy", "clean data", "collect, clean"], "Clean a messy CSV with Pandas/SQL."),
 "reporting": ("data", "Reporting", ["reporting", "reports", "management presentations", "periodic reports"], "Write weekly-style reports from data."),
 "bi": ("data", "Business intelligence", ["business intelligence", "CS:BI", "business analytics", "data analysis", "data analytics", "trend identification", "insights"], "Analyse one dataset end to end."),
 "eda": ("data", "Exploratory data analysis", ["exploratory data analysis", "CS:EDA"], "Kaggle EDA notebooks."),
 # security / systems
 "cybersec": ("security", "Cybersecurity", ["cybersecurity", "cyber security", "information security", "infosec", "it security", "security best practices"], "NPTEL/TryHackMe pre-security path."),
 "networking": ("security", "Networking", ["networking", "tcp/ip", "network security", "network protocols", "osi model"], "Networking basics (Cisco/Professor Messer free)."),
 "wireshark": ("security", "Wireshark", ["wireshark"], "Capture and read your own traffic."),
 "nmap": ("security", "Nmap", ["nmap"], "Scan your own lab machine."),
 "siem": ("security", "SIEM / monitoring", ["siem", "splunk", "security monitoring", "security alerts", "soc", "CS:SOC"], "Splunk free / Wazuh lab."),
 "vuln": ("security", "Vulnerability assessment", ["vulnerability assessment", "vulnerability", "vulnerabilities", "penetration testing", "pentest", "security testing"], "OWASP Top 10 + DVWA lab."),
 "firewall": ("security", "Firewalls", ["firewall", "firewalls"], "iptables/ufw basics."),
 "encryption": ("security", "Encryption", ["encryption", "cryptography", "tls", "ssl", "hashing"], "Symmetric vs asymmetric, hashing."),
 "logs": ("security", "Log analysis", ["log analysis", "system logs", "reviewing logs", "log monitoring", "logging"], "Read nginx/auth logs; grep/awk."),
 "windows": ("security", "Windows", ["windows", "active directory"], "Windows admin basics."),
 "patch": ("security", "Endpoint & patch mgmt", ["endpoint security", "patch management", "access management", "user access"], "Concepts + a lab write-up."),
 "compliance": ("security", "Security documentation", ["compliance", "security policies", "incident reporting", "security documentation"], "Write one incident report template."),
 # CS fundamentals / practices
 "dsa": ("cs", "Data structures & algorithms", ["data structures", "algorithms", "CS:DSA"], "ProntoPy + LeetCode easy/medium daily."),
 "oop": ("cs", "OOP", ["oop", "object-oriented", "object oriented"], "4 pillars with code examples."),
 "testing": ("cs", "Testing", ["unit test", "unit testing", "testing", "junit", "pytest", "jest", "qa", "test cases"], "Write tests for one project."),
 "agile": ("cs", "Agile / Scrum", ["agile", "scrum", "sprint", "sprints", "kanban"], "Learn the ceremonies."),
 "debug": ("cs", "Debugging", ["debugging", "debug", "troubleshooting", "root cause"], "Practise logs + breakpoints."),
 "clean": ("cs", "Clean code practices", ["clean code", "clean coding", "code review", "code reviews", "best practices"], "Clean Code summary + review a PR."),
 "problem": ("cs", "Problem solving", ["problem-solving", "problem solving", "analytical skills", "analytical", "logical thinking"], "Daily problem practice."),
 "docs": ("cs", "Technical documentation", ["documentation", "document", "documenting"], "READMEs for every project."),
 "automation": ("cs", "Automation", ["automation", "automate", "scripting"], "Automate one boring task in Python."),
 "research": ("cs", "Research", ["research", "emerging technologies"], "Read and summarise one paper/blog per week."),
 # mobile
 "android": ("mobile", "Android", ["android", "android studio"], "Android basics in Kotlin."),
 "mvvm": ("mobile", "MVVM", ["mvvm", "viewmodel", "livedata"], "Architecture components."),
}

_NICE = re.compile(r"good to have|nice to have|preferred|advantage|a plus|bonus|optional|desirable|added benefit", re.I)

def _compile(syn):
    cs = syn.startswith("CS:")
    s = syn[3:] if cs else syn
    pat = r"(?<![A-Za-z0-9])" + re.escape(s).replace(r"\ ", r"[\s\-]+") + r"(?![A-Za-z0-9])"
    return re.compile(pat, 0 if cs else re.I)

PATTERNS = {cid: [_compile(s) for s in v[2]] for cid, v in T.items()}

def name(cid):
    return T[cid][1] if cid in T else cid

def category(cid):
    return T[cid][0] if cid in T else "cs"

def learn_hint(cid):
    return T[cid][3] if cid in T else ""

def find_concepts(text):
    """Return list of concept ids found in text."""
    return [cid for cid, pats in PATTERNS.items() if any(p.search(text) for p in pats)]

def is_nice_line(line):
    return bool(_NICE.search(line))

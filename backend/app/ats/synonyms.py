"""Built-in skill vocabulary with synonyms/variants for Indian fresher tech and non-tech roles.

Every line is ``Display name | variant, variant, ...``. The display name itself is always a
variant. Matching is case-insensitive on word boundaries (one compiled regex, single pass),
except a few short, ambiguous names (Go, R, C) which use stricter list-context patterns.
"""

from __future__ import annotations

import re
from functools import lru_cache

_SKILL_TABLE = """
Python | python3, python 3, py
Java | core java, java se, java ee, j2ee, jdk
JavaScript | js, java script, javascript es6, es6, ecmascript, vanilla js
TypeScript | ts, type script
C++ | cpp, c plus plus
C# | c sharp, csharp
.NET | dotnet, dot net, .net core, asp.net, asp.net core, asp .net
PHP | php7, php 8
Ruby | ruby on rails, rails, ror
Kotlin |
Rust |
Scala |
Dart |
Perl |
Bash | shell scripting, shell script, bash scripting, unix shell
PowerShell |
MATLAB |
HTML | html5, html 5
CSS | css3, css 3
Sass | scss
Tailwind CSS | tailwind, tailwindcss
Bootstrap |
React | react.js, reactjs, react js
React Native | react-native
Next.js | nextjs, next js
Angular | angularjs, angular.js, angular js
Vue.js | vue, vuejs, vue js
Svelte |
Redux | redux toolkit
jQuery | jquery
Node.js | node, nodejs, node js
Express.js | expressjs, express js
NestJS | nest.js, nestjs, nest js
Django | django rest framework, drf
Flask |
FastAPI | fast api
Spring Boot | springboot, spring framework, spring mvc
Hibernate | jpa
Laravel |
Flutter |
Android | android development, android sdk
iOS | ios development
REST APIs | rest api, restful, restful api, restful apis, rest apis, web services
GraphQL | graph ql
Microservices | microservice, micro services
SQL | structured query language, sql queries
MySQL | my sql
PostgreSQL | postgres, postgre sql, psql
MongoDB | mongo, mongo db
SQLite |
Oracle Database | oracle db, oracle sql, pl/sql, plsql
SQL Server | ms sql, mssql, microsoft sql server, t-sql, tsql
Redis |
Firebase | firestore
Elasticsearch | elastic search, elk
Cassandra |
DynamoDB | dynamo db
Git | github, gitlab, bitbucket, version control
Docker | containers, containerization, dockerfile
Kubernetes | k8s, kubectl, eks, aks, gke
Jenkins |
CI/CD | ci cd, ci-cd, continuous integration, continuous deployment, continuous delivery, github actions
Terraform | iac, infrastructure as code
Ansible |
Linux | unix, ubuntu, centos, red hat, rhel
AWS | amazon web services, ec2, s3, aws lambda
Azure | microsoft azure
GCP | google cloud, google cloud platform
Cloud Computing | cloud computing, cloud platforms, cloud services
DevOps |
Nginx |
Kafka | apache kafka
RabbitMQ |
Machine Learning | ml, machine-learning
Deep Learning | dl, deep-learning, neural networks, neural network
Artificial Intelligence | ai
Generative AI | genai, gen ai, generative ai, llms, llm, large language models, large language model, prompt engineering
NLP | natural language processing
Computer Vision | cv models, opencv, image processing
TensorFlow | tensor flow, keras
PyTorch | torch
scikit-learn | sklearn, scikit learn
Pandas |
NumPy | numpy
Matplotlib | seaborn
LangChain | lang chain
Data Analysis | data analytics, data analyst, analysing data, analyzing data
Data Science | data scientist
Data Visualization | data visualisation, dashboards, dashboarding
Statistics | statistical analysis, statistical
Big Data | hadoop, hive
Apache Spark | spark, pyspark
ETL | data pipelines, data pipeline, etl pipelines
Data Engineering | data engineer
Power BI | powerbi, power-bi
Tableau |
Looker |
Excel | ms excel, excel sheets, excel formulas, microsoft excel, advanced excel, spreadsheets, vlookup, pivot tables, pivot table
Google Sheets |
MS Office | microsoft office, ms-office, ms word, microsoft word, powerpoint, ms powerpoint, office 365
Unit Testing | unit tests, junit, pytest, jest, mocha, testng
Selenium | selenium webdriver
Manual Testing | software testing, qa testing, test cases, test case design
Automation Testing | test automation, automated testing
Cypress |
Postman | api testing
JIRA | jira
Agile | scrum, agile methodology, sprint, kanban
SDLC | software development life cycle
OOP | oops, object oriented programming, object-oriented programming, object oriented design
Data Structures | dsa, data structures and algorithms, algorithms
System Design | low level design, high level design, lld, hld
Operating Systems | os concepts
Computer Networks | networking, tcp/ip, ccna
DBMS | database management, database management systems, database design
Cybersecurity | cyber security, information security, network security, ethical hacking, vapt
Blockchain | web3, solidity
Figma | figma design
UI/UX Design | ui/ux, ux design, ui design, user experience, user interface design, wireframing, prototyping
Adobe Photoshop | photoshop
Adobe Illustrator | illustrator
Canva |
Video Editing | premiere pro, adobe premiere, after effects, final cut pro
WordPress | wordpress
Shopify |
SEO | search engine optimization, search engine optimisation
SEM | search engine marketing, google ads, ppc, pay per click
Digital Marketing | online marketing, performance marketing
Social Media Marketing | social media, smm, instagram marketing, facebook ads, meta ads
Content Writing | content writer, copywriting, copy writing, blog writing, technical writing
Email Marketing | mailchimp
Google Analytics | ga4
Sales | b2b sales, b2c sales, inside sales, field sales, business development, bde, lead generation
CRM | salesforce, zoho crm, hubspot
Customer Service | customer support, customer care, client servicing, customer handling
Voice Process | international voice, domestic voice, call center, call centre, bpo, telecalling, tele calling, telecaller
Non-Voice Process | chat process, email process, non voice
Communication | communication skills, verbal communication, written communication
English | english fluency, fluent english, spoken english
Hindi |
Odia | oriya
Negotiation |
Accounting | accounts, accountant, bookkeeping, book keeping, financial accounting
Tally | tally erp, tally erp 9, tally prime
GST | gst filing, gst returns, goods and services tax
TDS |
Taxation | income tax, tax filing, direct tax, indirect tax
Auditing | audit, internal audit, statutory audit
Financial Analysis | financial modelling, financial modeling, financial statements
Banking | retail banking, kyc, loan processing
SAP | sap fico, sap mm, sap sd, sap abap, sap erp
ERP |
Payroll | payroll processing
Human Resources | hr, hr operations, hrms, human resource
Recruitment | recruiting, talent acquisition, candidate sourcing, recruiter
Back Office Operations | operations management, back office, back-office
Data Entry | typing, typing speed
Project Management | pmp, project planning, project coordination
Supply Chain | logistics, procurement, inventory management, warehouse management
AutoCAD | auto cad, autocad 2d, autocad 3d
SolidWorks | solid works
CATIA |
ANSYS |
Revit |
STAAD Pro | staad, staad.pro
PLC | plc programming, scada
Embedded Systems | embedded c, microcontrollers, microcontroller, arduino, raspberry pi
VLSI | verilog, vhdl, systemverilog, fpga
Electrical Design | electrical engineering, power systems
IoT | internet of things
Teaching | teacher, tutoring, tutor
Nursing | gnm, anm, b.sc nursing
Pharmacy | pharmacist, b.pharm, d.pharm
ABAP |
AJAX |
Apache Maven | maven
Apache Tomcat | tomcat
Apache Ant |
Apache Solr | solr
Apache Struts | struts
Apache Subversion | svn, subversion
Apache HTTP Server | apache httpd
Groovy | apache groovy
COBOL |
CoffeeScript | coffee script
Erlang |
Haskell |
Prolog |
Fortran |
Objective-C | objective c, objc
VBScript | vb script
Visual Basic | vb.net, vb6
LINQ |
XQuery |
SPARQL |
MDX |
JSP | javaserver pages, java server pages
Enterprise JavaBeans | ejb
JDBC |
Jupyter Notebook | jupyter, jupyter notebooks
Eclipse IDE | eclipse
Visual Studio | microsoft visual studio, ms visual studio
Xcode |
Unreal Engine | unreal engine 4, unreal engine 5, ue5
Unified Modeling Language | uml, unified modelling language
XML | extensible markup language
NoSQL | no sql
IBM DB2 | db2
Teradata |
Informatica PowerCenter | informatica
Oracle Data Integrator |
Pentaho |
IBM DataStage | datastage, infosphere datastage
QlikView | qlik view, qlik
MicroStrategy |
Amazon Redshift | redshift
Apache Pig |
SAS |
Minitab |
Stata |
Mathematica | wolfram mathematica
Simulink |
Microsoft Access | ms access
Business Intelligence | business analytics
Data Mining |
Data Warehousing | data warehouse
OLAP | online analytical processing
Web Analytics |
Marketing Analytics |
Monte Carlo Simulation | monte carlo
Nagios |
VMware | vmware vsphere, vsphere
Wireshark |
Metasploit |
Nessus |
OWASP ZAP | zap proxy
Splunk |
Octopus Deploy |
ServiceNow | service now
Atlassian Confluence | confluence
Atlassian Bamboo |
Active Directory | microsoft active directory
LDAP |
BGP | border gateway protocol
DNS | domain name service, domain name system
Windows Server | microsoft windows server
Solaris | oracle solaris
LAMP Stack |
Penetration Testing | pentesting, pen testing
Computer Forensics | digital forensics
GDPR |
Smart Contracts | smart contract
Cryptocurrency |
Microsoft Outlook | ms outlook
Microsoft Project | ms project
Microsoft Visio | visio
Microsoft SharePoint | sharepoint
Microsoft OneNote | onenote
Microsoft Teams | ms teams
Microsoft Dynamics | dynamics 365, dynamics crm
Google Docs |
Google Slides |
Google Drive |
Airtable |
QuickBooks | intuit quickbooks
Oracle PeopleSoft | peoplesoft
Marketo |
Zoho | zoho books
Adobe InDesign | indesign
Adobe Dreamweaver | dreamweaver
Adobe Audition |
Adobe Creative Suite | adobe creative cloud
Adobe Acrobat | acrobat
Autodesk Maya |
Autodesk 3ds Max | 3ds max
Autodesk Inventor |
Siemens NX | unigraphics
PTC Creo | creo, creo parametric, pro/e, pro-e
SketchUp | trimble sketchup
Rhino 3D | rhinoceros 3d, rhinoceros, rhino3d
MicroStation | bentley microstation
Mastercam | cnc mastercam
LabVIEW | national instruments labview
ArcGIS | esri arcgis, arcmap, arcinfo
GIS | geographic information systems, geographic information system
HEC-RAS | hec ras
CAD | cad software, computer aided design, computer-aided design
Computer-Aided Manufacturing | cam software, computer aided manufacturing, computer-aided manufacturing
Computer-Aided Engineering | cae software, computer aided engineering
Computational Fluid Dynamics | cfd
Signal Processing | dsp
PCB Design | printed circuit boards, pcb
Control Systems | control engineering
Robotics |
3D Modeling | 3d modelling
3D Printing |
Motion Graphics |
Graphic Design |
Moodle |
Google Classroom |
Padlet |
Mentimeter |
Quizlet |
Learning Management Systems | lms
"""

# Short, ambiguous names that need context (case-sensitive, inside a list or with a qualifier).
_SPECIAL_PATTERNS: list[tuple[str, str]] = [
    ("Go", r"(?:\bgolang\b|\bgo lang\b|(?:^|[,/|(•·:]\s*)Go(?=\s*(?:[,/|)]|$|\(golang\)))|\bGo (?:programming|language|developer)\b)"),
    ("R", r"(?:(?:^|[,/|(•·:]\s*)R(?=\s*(?:[,/|)]|$))|\bR (?:programming|language|studio)\b|\bRStudio\b)"),
    ("Swift", r"(?:\bSwiftUI\b|(?:^|[,/|(•·:]\s*)Swift(?=\s*(?:[,/|)]|$))|\bSwift (?:programming|language|developer)\b|\biOS\b[^.\n]{0,30}\bSwift\b)"),
    ("Excel", r"\bExcel\b(?!\s+(?:in|at|as)\b)"),
    ("C", r"(?:(?:^|[,/|(•·:]\s*)C(?=\s*(?:[,/|)]|$))|\bC (?:programming|language)\b)"),
]


# Displays whose bare name is an ordinary English word; matched case-sensitively via specials.
_NO_BARE_DISPLAY = {"Excel"}


def _parse_table() -> dict[str, list[str]]:
    table: dict[str, list[str]] = {}
    for line in _SKILL_TABLE.strip().splitlines():
        if not line.strip():
            continue
        display, _, rest = line.partition("|")
        display = display.strip()
        own = [] if display in _NO_BARE_DISPLAY else [display.lower()]
        variants = own + [v.strip().lower() for v in rest.split(",") if v.strip()]
        seen: list[str] = []
        for v in variants:
            if v not in seen:
                seen.append(v)
        table[display] = seen
    return table


SKILLS: dict[str, list[str]] = _parse_table()
DISPLAY_NAMES: list[str] = list(dict.fromkeys(list(SKILLS.keys()) + [name for name, _ in _SPECIAL_PATTERNS]))


@lru_cache(maxsize=1)
def _compiled() -> tuple[re.Pattern[str], dict[str, str], list[tuple[str, re.Pattern[str]]]]:
    variant_to_display: dict[str, str] = {}
    for display, variants in SKILLS.items():
        for v in variants:
            # First (more specific) owner wins; the table never maps one variant twice on purpose.
            variant_to_display.setdefault(v, display)
    ordered = sorted(variant_to_display.keys(), key=lambda s: (-len(s), s))
    alternation = "|".join(re.escape(v).replace(r"\ ", r"[\s\-]+") for v in ordered)
    big = re.compile(rf"(?<![a-z0-9])(?:{alternation})(?![a-z0-9+#])", re.IGNORECASE)
    specials = [(name, re.compile(pat, re.MULTILINE)) for name, pat in _SPECIAL_PATTERNS]
    return big, variant_to_display, specials


def _norm_variant(raw: str) -> str:
    return re.sub(r"[\s\-]+", " ", raw.strip().lower())


def find_skill_counts(text: str) -> dict[str, int]:
    """Return {canonical display name: occurrence count} for all known skills in ``text``."""
    if not text:
        return {}
    return dict(_find_skill_counts_cached(text))


@lru_cache(maxsize=512)
def _find_skill_counts_cached(text: str) -> tuple[tuple[str, int], ...]:
    return tuple(_find_skill_counts_uncached(text).items())


def _find_skill_counts_uncached(text: str) -> dict[str, int]:
    big, v2d, specials = _compiled()
    counts: dict[str, int] = {}
    spans: list[tuple[int, int]] = []
    for m in big.finditer(text):
        spans.append(m.span())
        key = _norm_variant(m.group(0))
        display = v2d.get(key)
        if display is None:
            # Variant written with hyphens/spaces swapped: compare normalized forms.
            for v, d in v2d.items():
                if _norm_variant(v) == key:
                    display = d
                    break
        if display:
            counts[display] = counts.get(display, 0) + 1
    for name, pat in specials:
        n = sum(
            1
            for sm in pat.finditer(text)
            if not any(a < sm.end() and sm.start() < b for a, b in spans)
        )
        if n:
            counts[name] = counts.get(name, 0) + n
    return counts


def find_skills(text: str) -> set[str]:
    """Canonical skill names present in ``text``."""
    return set(find_skill_counts(text).keys())


def canonicalize(term: str) -> str | None:
    """Map a free-text skill (e.g. from the LLM) to a canonical display name, if known."""
    t = (term or "").strip()
    if not t:
        return None
    found = find_skill_counts(t)
    if not found:
        return None
    # Prefer a match that covers most of the term (e.g. "ReactJS" -> React).
    best = max(found.items(), key=lambda kv: (kv[1], len(kv[0])))[0]
    return best


def term_present(term: str, text: str) -> bool:
    """True if a canonical skill or free-text keyword appears in ``text`` (synonym-aware)."""
    canon = canonicalize(term) if term not in SKILLS else term
    if canon:
        return canon in find_skills(text)
    words = _norm_variant(term)
    if not words:
        return False
    pat = r"(?<![a-z0-9])" + re.escape(words).replace(r"\ ", r"[\s\-]+") + r"(?![a-z0-9])"
    return re.search(pat, text, re.IGNORECASE) is not None

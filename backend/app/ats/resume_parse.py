"""Small deterministic resume-text parsers shared by the readiness and fit scorers."""

from __future__ import annotations

import re

SECTION_HEADINGS: dict[str, list[str]] = {
    "summary": [
        "summary", "profile", "profile summary", "professional summary", "objective", "career objective",
        "about me", "about", "career summary",
    ],
    "experience": [
        "experience", "work experience", "professional experience", "employment", "employment history",
        "work history", "internship", "internships", "internship experience", "industrial training",
        "experience & internships", "experience and internships", "relevant experience",
    ],
    "projects": [
        "projects", "academic projects", "personal projects", "key projects", "project work",
        "major project", "minor project", "project experience", "projects undertaken",
    ],
    "education": [
        "education", "academics", "academic background", "educational qualification",
        "educational qualifications", "academic qualification", "academic qualifications",
        "qualifications", "education & training", "education and training", "academic details",
    ],
    "skills": [
        "skills", "technical skills", "key skills", "core skills", "core competencies", "competencies",
        "skills & tools", "skills and tools", "technologies", "tech stack", "it skills", "computer skills",
        "skill set", "skillset", "technical proficiency", "tools & technologies", "tools and technologies",
    ],
    "certifications": [
        "certifications", "certification", "certificates", "courses", "licenses & certifications",
        "trainings", "training", "certifications & courses", "online courses",
    ],
    "achievements": [
        "achievements", "awards", "accomplishments", "honors", "honours", "extracurricular activities",
        "extra curricular activities", "extracurricular", "positions of responsibility", "activities",
        "leadership", "volunteering", "volunteer experience",
    ],
    "other": [
        "languages", "languages known", "hobbies", "interests", "declaration", "personal details",
        "personal information", "references", "strengths", "publications",
    ],
}

_HEADING_LOOKUP: dict[str, str] = {}
for _key, _names in SECTION_HEADINGS.items():
    for _n in _names:
        _HEADING_LOOKUP[_n] = _key

_BULLET_RE = re.compile(r"^\s*(?:[•●▪◦■□➢➤►▶✓✔*–·]|-(?=\s)|o(?=\s)|\d{1,2}[.)](?=\s))\s*")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?:\+?91[\s\-]?)?\(?0?\)?[\s\-]?[6-9]\d{4}[\s\-]?\d{5}\b|\+\d{1,3}[\s\-]?\d{3,4}[\s\-]?\d{3,4}[\s\-]?\d{3,4}"
)
LINKEDIN_RE = re.compile(r"linkedin\.com/(?:in|pub)/[A-Za-z0-9_\-%]+|\blinkedin\b", re.IGNORECASE)

DEGREE_PATTERNS: list[tuple[str, str]] = [
    ("phd", r"\bph\.?\s?d\b|\bdoctorate\b"),
    ("master", r"\bm\.?\s?tech\b|\bm\.?\s?e\.?(?=\s|\(|,)|\bmca\b|\bmba\b|\bm\.?\s?sc\b|\bm\.?\s?com\b|\bm\.?\s?a\.?(?=\s|\(|,)|\bmaster'?s?\b|\bpgdm\b|\bpost\s?graduate\b|\bm\.?\s?des\b|\bm\.?\s?arch\b|\bm\.?\s?f\.?\s?a\b|\bm\.?\s?plan\b|\bm\.\s?ed\b|\bm\.?\s?voc\b"),
    ("bachelor", r"\bb\.?\s?tech\b|\bb\.?\s?e\.?(?=\s|\(|,)|\bbca\b|\bbba\b|\bb\.?\s?sc\b|\bb\.?\s?com\b|\bb\.?\s?a\.?(?=\s|\(|,)|\bbachelor'?s?\b|\bundergraduate\b|\bgraduat(?:e|ion)\b|\bb\.?\s?pharm\b|\bbds\b|\bmbbs\b|\bllb\b|\bb\.?\s?des\b|\bb\.?\s?arch\b|\bb\.?\s?f\.?\s?a\b|\bb\.?\s?plan\b|\bb\.?\s?voc\b|\bb\.\s?ed\b|\bbms\b|\bb\.?\s?sc\.?\s?\(?animation"),
    ("diploma", r"\bdiploma\b|\bpolytechnic\b|\biti\b"),
    ("12th", r"\b12th\b|\bxii\b|\bhigher secondary\b|\bintermediate\b|\+2\b|\bchse\b"),
    ("10th", r"\b10th\b|\bmatriculation\b|\bssc\b|\bhsc\b|\bbse\b|\bcbse\b|\bicse\b"),
]
DEGREE_RANK = {"10th": 0, "12th": 1, "diploma": 2, "bachelor": 3, "master": 4, "phd": 5}

INDIAN_PLACES = [
    "bhubaneswar", "cuttack", "rourkela", "berhampur", "brahmapur", "sambalpur", "puri", "balasore",
    "baripada", "bhadrak", "jharsuguda", "angul", "koraput", "odisha", "orissa", "bengaluru", "bangalore",
    "mumbai", "pune", "hyderabad", "chennai", "kolkata", "delhi", "new delhi", "noida", "gurugram",
    "gurgaon", "ahmedabad", "jaipur", "lucknow", "kochi", "trivandrum", "thiruvananthapuram", "indore",
    "bhopal", "nagpur", "chandigarh", "coimbatore", "visakhapatnam", "vizag", "patna", "ranchi",
    "jamshedpur", "raipur", "guwahati", "mysuru", "mysore", "surat", "vadodara", "nashik", "mangaluru",
    "mangalore", "madurai", "dehradun", "west bengal", "karnataka", "maharashtra", "telangana",
    "tamil nadu", "kerala", "jharkhand", "bihar", "uttar pradesh", "gujarat", "rajasthan",
    "andhra pradesh", "chhattisgarh", "assam", "haryana", "punjab", "india",
]
_PLACE_RE = re.compile(r"\b(?:" + "|".join(re.escape(p) for p in INDIAN_PLACES) + r")\b", re.IGNORECASE)
_PIN_RE = re.compile(r"\b[1-9]\d{2}\s?\d{3}\b")


def normalize_heading(line: str) -> str:
    s = re.sub(r"[^A-Za-z &]+", " ", line).strip().lower()
    return re.sub(r"\s+", " ", s)


def heading_key(line: str) -> str | None:
    raw = line.strip()
    if not raw or len(raw) > 45:
        return None
    norm = normalize_heading(raw)
    if not norm or len(norm.split()) > 5:
        return None
    return _HEADING_LOOKUP.get(norm)


def split_sections(text: str) -> tuple[dict[str, str], list[str]]:
    """Return ({section key: text}, ordered list of recognised heading keys)."""
    sections: dict[str, list[str]] = {"_top": []}
    order: list[str] = []
    current = "_top"
    for line in (text or "").splitlines():
        key = heading_key(line)
        if key:
            current = key
            if key not in order:
                order.append(key)
            sections.setdefault(key, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}, order


def is_bullet(line: str) -> bool:
    return bool(_BULLET_RE.match(line or ""))


def strip_bullet(line: str) -> str:
    return _BULLET_RE.sub("", line or "", count=1).strip()


def find_degrees(text: str) -> set[str]:
    low = (text or "").lower()
    return {name for name, pat in DEGREE_PATTERNS if re.search(pat, low)}


def highest_degree_rank(text: str) -> int:
    ranks = [DEGREE_RANK[d] for d in find_degrees(text)]
    return max(ranks) if ranks else -1


def has_location(text: str) -> bool:
    head = "\n".join((text or "").splitlines()[:15])
    return bool(_PLACE_RE.search(head) or _PIN_RE.search(head) or _PLACE_RE.search(text or ""))

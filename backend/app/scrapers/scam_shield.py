"""v6 Scam shield: deterministic job-scam risk assessment tuned for Indian job postings.

``assess(job) -> (risk, reasons)`` where risk is ``"none" | "caution" | "high"`` and reasons are short,
human-readable strings shown in the Jobs ledger and the job drawer.

Design rules:
- No network, no LLM, no randomness: the same posting always gets the same verdict.
- Conservative on legit jobs: mentioning a salary in ₹/Rs/LPA, a stipend, or a disclaimer such as
  "we never charge any fee" is *not* a signal. Only asking the candidate to pay is.
- "high" needs a strong signal (pay-to-join, task/like-and-earn scheme, Telegram/WhatsApp-only apply link,
  personal e-mail for a big brand, earn-₹X-daily-from-home) or three weaker ones together.
"""

from __future__ import annotations

import html
import re
from typing import Any

RISK_NONE = "none"
RISK_CAUTION = "caution"
RISK_HIGH = "high"
VALID_RISKS = (RISK_NONE, RISK_CAUTION, RISK_HIGH)

NEVER_PAY_NOTE = "Never pay to get a job. Real employers don't charge registration, training or security fees."

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

# ── 1. Asking the candidate to pay ─────────────────────────────────────────
_FEE_NOUN = (
    r"(?:registration|training|security|joining|processing|onboarding|interview|verification|"
    r"documentation|document|kit|laptop|uniform|id\s*card|certificate|certification|enrol?ment|admission|"
    r"placement|refundable|caution|consultancy|service)\s*(?:fee|fees|charge|charges|deposit|amount|money)"
)
_FEE_PATTERNS = [
    re.compile(r"\b" + _FEE_NOUN + r"\b", re.IGNORECASE),
    re.compile(r"\brefundable\s+(?:security\s+)?(?:deposit|amount|fee)\b", re.IGNORECASE),
    re.compile(r"\bsecurity\s+deposit\b", re.IGNORECASE),
    re.compile(
        r"\b(?:pay|deposit|transfer|submit)\s+(?:a\s+|the\s+|only\s+|just\s+)?(?:(?:₹|rs\.?|inr)\s*\d[\d,]*|\d[\d,]*\s*(?:/-|rs\b|rupees))",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:pay|deposit)\s+(?:a\s+|the\s+|small\s+|one[- ]time\s+|nominal\s+)*(?:fee|fees|amount|deposit|charges)\b", re.IGNORECASE),
    re.compile(r"\b(?:upfront|advance)\s+(?:payment|fee|amount)\b", re.IGNORECASE),
    re.compile(r"\b(?:buy|purchase)\s+(?:a\s+|our\s+|the\s+)?(?:starter\s+)?(?:kit|product|course|package)\b", re.IGNORECASE),
    re.compile(r"\binvestment\s+(?:required|needed|of)\b", re.IGNORECASE),
    # v7: Hinglish and Hindi (WhatsApp job forwards are often written this way)
    re.compile(
        r"\b(?:registration|joining|training|security|kit)\s+(?:shulk|fees?|charge|paise)\s+"
        r"(?:jama|dena|dene|bhejo|bhejna|bhejein|pay)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:\b(?:fees?|shulk|paise|rupaye|rupees|rs\.?)|₹\s*\d[\d,]*)\s+jama\s+(?:karein|karen|karo|karna|kare|krna)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:pehle|advance\s+mein)\s+(?:paise|payment|fees?)\s+(?:dena|bhejo|bhejna|jama)\b", re.IGNORECASE),
    re.compile(r"(?:पंजीकरण|रजिस्ट्रेशन|ज्वाइनिंग|प्रशिक्षण|सिक्योरिटी)\s*(?:शुल्क|फीस|चार्ज)"),
    re.compile(r"(?:फीस|शुल्क|पैसे|रुपये)\s*जमा\s*(?:करें|करना|करो|करे)"),
]
# Disclaimers like "no registration fee" / "we never charge any fee" must not trigger.
_NEGATION_BEFORE_RE = re.compile(
    r"(?:\bno\b|\bnot\b|\bnever\b|\bwithout\b|\bzero\b|\bnil\b|\bfree\b|\bdon'?t\b|\bdo\s+not\b|\bwon'?t\b|"
    r"\bdoes\s+not\b|\bdoesn'?t\b|\bnor\b|\bwill\s+not\b|\bnever\s+ask|\breimburs\w*)[^.!?\n]{0,40}$",
    re.IGNORECASE,
)
_NEGATION_AFTER_RE = re.compile(r"^[^.!?\n]{0,40}\b(?:not\s+(?:required|needed|applicable|charged)|is\s+free|waived|reimbursed|will\s+be\s+reimbursed|paid\s+by\s+(?:the\s+)?company)\b", re.IGNORECASE)
# v7: Hinglish / Hindi "no fee" right after the fee phrase ("registration fees nahi", "फीस नहीं")
_NEGATION_AFTER_HI_RE = re.compile(r"^\s{0,3}(?:(?:nahi|nahin|nhi|nai)\b|bilkul\s+(?:free|nahi)\b|नहीं|नही)", re.IGNORECASE)
# Government recruitment notices legitimately list an application/exam fee: caution, not high.
_APPLICATION_FEE_RE = re.compile(r"\b(?:application|exam|examination)\s+(?:fee|fees|charges?)\b", re.IGNORECASE)

# ── 2. Telegram / WhatsApp contact ─────────────────────────────────────────
_MESSENGER_LINK_RE = re.compile(r"(?:\bt\.me/|\btelegram\.me/|\bwa\.me/|\bchat\.whatsapp\.com/|api\.whatsapp\.com/send)", re.IGNORECASE)
_MESSENGER_ONLY_RE = re.compile(
    r"\b(?:only\s+(?:on|via|through)\s+(?:whats\s*app|telegram)|(?:whats\s*app|telegram)\s+only|"
    r"join\s+(?:our\s+)?telegram|telegram\s+(?:channel|group)|contact\s+(?:hr\s+|us\s+)?(?:on|via)\s+telegram)\b",
    re.IGNORECASE,
)
_WHATSAPP_CONTACT_RE = re.compile(
    r"\b(?:whats\s*app|wa)\s*(?:no\.?|number|us|me|your\s+(?:cv|resume)|at|on)?\s*[:\-]?\s*(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b",
    re.IGNORECASE,
)

# ── 3. Personal e-mail addresses ───────────────────────────────────────────
_FREEMAIL_RE = re.compile(
    r"\b[\w.+-]+@(?:gmail|googlemail|yahoo|ymail|rediffmail|rediff|outlook|hotmail|live|aol|protonmail|proton)\.(?:com|co\.in|in|me)\b",
    re.IGNORECASE,
)
_BIG_BRANDS = (
    "tcs", "tata consultancy", "tata", "infosys", "wipro", "hcl", "tech mahindra", "cognizant", "accenture",
    "capgemini", "deloitte", "ibm", "oracle", "microsoft", "google", "amazon", "flipkart", "meta", "facebook",
    "apple", "adobe", "reliance", "jio", "airtel", "hdfc", "icici", "axis bank", "sbi", "state bank", "kotak",
    "paytm", "phonepe", "swiggy", "zomato", "ola", "uber", "byju", "lic", "indian railways", "isro", "drdo",
    "ntpc", "ongc", "bhel", "l&t", "larsen", "mindtree", "ltimindtree", "mphasis", "hexaware", "zoho",
    "freshworks", "persistent", "ey", "kpmg", "pwc", "genpact", "concentrix", "teleperformance",
)

# ── 4. "No interview / direct joining / earn from home" ────────────────────
_NO_INTERVIEW_RE = re.compile(r"\b(?:no\s+interview|without\s+(?:any\s+)?interview|interview\s+not\s+required)\b", re.IGNORECASE)
_DIRECT_JOIN_RE = re.compile(r"\b(?:direct\s+joining|direct\s+selection|100\s*%\s*(?:job\s+)?(?:guarantee|guaranteed|placement)|guaranteed\s+(?:job|placement|selection))\b", re.IGNORECASE)
_AMOUNT = r"(?:₹|rs\.?|inr)\s*\d[\d,]*(?:\.\d+)?\s*(?:k|/-)?|\d[\d,]*(?:\.\d+)?\s*(?:k\b)?\s*(?:/-|rs\b|rupees|inr)"
_EARN_PERIOD_RE = re.compile(
    r"\b(?:earn|earning|income|make|payout|salary|get\s+paid)\b[^.!?\n]{0,40}?(" + _AMOUNT + r")[^.!?\n]{0,25}?"
    r"\b(daily|per\s+day|a\s+day|/\s*day|weekly|per\s+week|a\s+week|/\s*week|every\s+week|per\s+hour|hourly)\b",
    re.IGNORECASE,
)
_FROM_HOME_RE = re.compile(r"\b(?:from\s+home|work\s+from\s+home|wfh|part[\s-]?time|home\s+based|mobile\s+se|ghar\s+baithe|using\s+(?:your\s+)?(?:mobile|phone))\b", re.IGNORECASE)

# ── 5. Task / typing / like-and-earn schemes ──────────────────────────────
_TASK_SCHEME_RE = re.compile(
    r"\b(?:like\s+(?:and|&)\s+(?:earn|subscribe)|(?:like|subscribe\s+to|follow)\s+(?:youtube|instagram|facebook)\s+(?:videos?|channels?|pages?|posts?)"
    r"|rate\s+(?:hotels?|products?|movies?|apps?)\s+(?:and|&)\s+earn|(?:google\s+)?(?:map|maps)\s+review\s+(?:task|job)|prepaid\s+task"
    r"|task[\s-]based\s+(?:earning|income)|captcha\s+(?:typing|entry|solving)|sms\s+sending\s+job|ad\s+posting\s+job"
    r"|copy[\s-]paste\s+(?:job|work)|form\s+filling\s+(?:job|work)|online\s+typing\s+(?:job|work))\b",
    re.IGNORECASE,
)
_DATA_ENTRY_HOME_RE = re.compile(
    r"\b(?:data\s+entry|typing)\b[^.!?\n]{0,60}\b(?:from\s+home|work\s+from\s+home|part[\s-]?time|mobile)\b"
    r"|\b(?:home\s+based|work\s+from\s+home|part[\s-]?time)\b[^.!?\n]{0,60}\b(?:data\s+entry|typing)\b",
    re.IGNORECASE,
)

# ── 6. Unrealistic pay for freshers ───────────────────────────────────────
_FRESHER_RE = re.compile(r"\b(?:fresher|freshers|no\s+experience|0\s*(?:-\s*\d\s*)?(?:years?|yrs?)|students?|housewives|house\s*wives|10th|12th|any\s+graduate)\b", re.IGNORECASE)
_MONTHLY_RE = re.compile(r"(" + _AMOUNT + r")\s*(?:per\s+month|/\s*month|a\s+month|monthly|pm\b|p\.m\.)", re.IGNORECASE)

# ── 7. Missing company ────────────────────────────────────────────────────
_PLACEHOLDER_COMPANIES = {
    "", "unknown", "unknown company", "confidential", "company confidential", "hiring", "urgent hiring",
    "na", "n/a", "not disclosed", "private", "anonymous", "reputed company", "mnc", "top mnc", "leading mnc",
}


def _plain(text: Any) -> str:
    s = html.unescape(str(text or ""))
    s = _TAG_RE.sub(" ", s)
    return _WS_RE.sub(" ", s).strip()


def _amount_value(raw: str) -> float | None:
    s = raw.lower().replace(",", "")
    m = re.search(r"\d+(?:\.\d+)?", s)
    if not m:
        return None
    val = float(m.group(0))
    if re.search(r"\d\s*k\b", s):
        val *= 1000
    return val


def _fee_hits(text: str) -> list[str]:
    hits: list[str] = []
    for pat in _FEE_PATTERNS:
        for m in pat.finditer(text):
            before = text[max(0, m.start() - 60) : m.start()]
            after = text[m.end() : m.end() + 60]
            if _NEGATION_BEFORE_RE.search(before) or _NEGATION_AFTER_RE.search(after) or _NEGATION_AFTER_HI_RE.search(after):
                continue
            hits.append(m.group(0).strip())
    return hits


def assess(job: dict[str, Any]) -> tuple[str, list[str]]:
    """Return (risk, reasons) for one job dict (keys: title, company, description_*, apply_url, salary_display)."""
    title = _plain(job.get("title"))
    company = _plain(job.get("company"))
    desc = _plain(job.get("description_clean") or "") or _plain(job.get("description_raw") or "")
    salary = _plain(job.get("salary_display"))
    apply_url = str(job.get("apply_url") or "").strip()
    text = f"{title}. {desc}. {salary}"
    low_company = company.lower().strip(" .")

    high: list[str] = []
    caution: list[str] = []

    # 1. Pay to join
    fees = _fee_hits(text)
    if fees:
        high.append(f"Asks you to pay money (\"{fees[0][:40]}\")")
    else:
        app_fee = _APPLICATION_FEE_RE.search(text)
        if app_fee and not _NEGATION_BEFORE_RE.search(text[max(0, app_fee.start() - 60) : app_fee.start()]):
            caution.append("Mentions an application/exam fee: only normal for official government exams")

    # 2. Messenger-only contact
    if _MESSENGER_LINK_RE.search(apply_url):
        high.append("Applications go only through a Telegram/WhatsApp link")
    elif _MESSENGER_LINK_RE.search(text) or _MESSENGER_ONLY_RE.search(text):
        caution.append("Asks you to join or apply on Telegram/WhatsApp")
    elif _WHATSAPP_CONTACT_RE.search(text):
        caution.append("Recruiter contact is a WhatsApp number")

    # 3. Personal e-mail
    mail = _FREEMAIL_RE.search(text)
    if mail:
        brand_hit = next(
            (b for b in _BIG_BRANDS if re.search(r"\b" + re.escape(b) + r"\b", f"{low_company} {title.lower()}")),
            None,
        )
        domain = mail.group(0).split("@", 1)[1].lower()
        if brand_hit:
            high.append(f"Claims to be {company or brand_hit.upper()} but uses a personal {domain} address")
        else:
            caution.append(f"Recruiter uses a personal {domain} address")

    # 4. No interview / guaranteed job / earn-from-home pay
    if _NO_INTERVIEW_RE.search(text):
        caution.append("Promises a job with no interview")
    if _DIRECT_JOIN_RE.search(text):
        caution.append("Promises direct joining or a guaranteed job")
    earn = _EARN_PERIOD_RE.search(text)
    if earn:
        amount = _amount_value(earn.group(1)) or 0
        period = earn.group(2).lower()
        big = (amount >= 1000 and ("day" in period or "hour" in period)) or (amount >= 7000 and "week" in period)
        if big and _FROM_HOME_RE.search(text):
            high.append(f"Promises big easy earnings from home ({earn.group(1).strip()} {period})")
        elif big:
            caution.append(f"Pays per day/week in an unusual way ({earn.group(1).strip()} {period})")

    # 5. Task / typing schemes
    if _TASK_SCHEME_RE.search(text):
        high.append("Looks like a task/like-and-earn or typing scheme")
    elif _DATA_ENTRY_HOME_RE.search(text):
        caution.append("Home-based data-entry/typing work is a common scam pattern")

    # 6. Unrealistic monthly pay for freshers/no experience
    if _FRESHER_RE.search(text) and _FROM_HOME_RE.search(text):
        for m in _MONTHLY_RE.finditer(text):
            val = _amount_value(m.group(1)) or 0
            if val >= 60000:
                caution.append(f"Unrealistic pay for a fresher/home job ({m.group(1).strip()} a month)")
                break

    # 7. Missing company
    if low_company in _PLACEHOLDER_COMPANIES:
        caution.append("No company name given")

    reasons = high + [c for c in caution if c not in high]
    # Deduplicate while keeping order
    seen: set[str] = set()
    reasons = [r for r in reasons if not (r in seen or seen.add(r))][:6]

    if high or len(caution) >= 3:
        return RISK_HIGH, reasons
    if caution:
        return RISK_CAUTION, reasons
    return RISK_NONE, []

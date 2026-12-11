"""v6 Scam shield: realistic Indian scam and legit postings (deterministic, no network)."""

from __future__ import annotations

import pytest

import india_testenv  # noqa: F401

from app.scrapers.scam_shield import assess


def _job(title: str, company: str, desc: str, apply_url: str = "https://careers.example.in/jobs/1", salary: str = "") -> dict:
    return {"title": title, "company": company, "description_clean": desc, "apply_url": apply_url, "salary_display": salary}


SCAMS = [
    (
        "registration fee",
        _job(
            "Data Entry Operator (Work From Home)",
            "Global Solutions",
            "Urgent hiring! Freshers, students and housewives can apply. Pay a one-time registration fee of Rs 1,500 "
            "to receive your ID card and work kit. Earn ₹2,000 daily from home. No interview, direct joining.",
        ),
    ),
    (
        "refundable deposit",
        _job(
            "Back Office Executive",
            "Amazon",
            "Selected candidates must submit a refundable security deposit of ₹3,500 for laptop. "
            "Send CV to amazon.hr.recruit2024@gmail.com",
        ),
    ),
    (
        "like and earn",
        _job(
            "Part Time Job - YouTube Like and Earn",
            "Digital Media",
            "Like YouTube videos and earn ₹150 per like. Simple prepaid task. Earn ₹5,000 per day using your mobile.",
        ),
    ),
    (
        "telegram apply link",
        _job("Online Typing Work", "Confidential", "Join now for typing work.", apply_url="https://t.me/easyjobs_india"),
    ),
    (
        "big brand freemail",
        _job(
            "TCS Off Campus Drive 2026 - Fresher",
            "Tata Consultancy Services",
            "Send your resume to tcs.careers.hiring@gmail.com. Selected candidates get offer letter directly.",
        ),
    ),
    (
        "pay for training",
        _job(
            "Junior Software Developer Trainee",
            "Techno Soft Solutions",
            "6 months training. Training fee ₹25,000 (to be paid before joining), 100% job guarantee after training.",
        ),
    ),
    (
        "weekly from home + whatsapp",
        _job(
            "Work From Home - Form Filling",
            "",
            "Earn Rs 50,000 weekly from home. No experience needed. WhatsApp 9876543210 for details.",
        ),
    ),
]

LEGIT = [
    _job(
        "Assistant System Engineer - Trainee",
        "Tata Consultancy Services",
        "TCS NQT hiring for 2026 graduates. CTC: ₹3.36 LPA. Apply via the official TCS NextStep portal. "
        "TCS does not charge any fee at any stage of the recruitment process. Beware of fraudulent offers.",
        salary="₹3.36 LPA",
    ),
    _job(
        "Python Developer Intern",
        "Bhubaneswar Startup Labs",
        "6-month paid internship in Bhubaneswar. Stipend Rs 15,000 per month. Work with FastAPI and React. "
        "No registration fee. Apply through our careers page; contact hr@bbsrlabs.in.",
        salary="Rs 15,000 per month",
    ),
    _job(
        "Software Engineer I",
        "PhonePe",
        "Bengaluru, Hybrid. 0-2 years experience. Strong DSA, Java/Go. Compensation ₹18-24 LPA. "
        "Certification fees for AWS exams will be reimbursed by the company.",
    ),
    _job(
        "Customer Support Associate (Work From Home)",
        "Teleperformance",
        "Freshers welcome. Salary ₹18,000 - ₹22,000 per month. Interview rounds: HR, versant, operations. "
        "We never ask for money for jobs.",
    ),
    _job(
        "Data Analyst",
        "Odisha Analytics Pvt Ltd",
        "Cuttack office. 1-3 years experience with SQL and Power BI. Salary 4-6 LPA. Walk-in interview on Saturday.",
    ),
]


@pytest.mark.parametrize("name,job", SCAMS, ids=[n for n, _ in SCAMS])
def test_scams_are_high_risk(name, job):
    risk, reasons = assess(job)
    assert risk == "high", (name, reasons)
    assert reasons and all(isinstance(r, str) and r for r in reasons)


@pytest.mark.parametrize("job", LEGIT, ids=[j["company"] for j in LEGIT])
def test_legit_jobs_with_rupee_salaries_are_not_flagged(job):
    risk, reasons = assess(job)
    assert risk == "none", reasons


def test_caution_signals():
    risk, reasons = assess(_job("Sales Executive", "Unknown Company", "Good salary. Contact HR on WhatsApp 9876501234."))
    assert risk == "caution"
    assert any("company name" in r for r in reasons)
    assert any("WhatsApp" in r for r in reasons)

    risk, reasons = assess(
        _job("Junior Clerk", "Odisha Staff Selection Commission", "Application fee: Rs 100 for general candidates.")
    )
    assert risk == "caution"
    assert any("government" in r for r in reasons)

    risk, reasons = assess(_job("Developer", "Small Startup", "Send resume to founder.startup@gmail.com"))
    assert risk == "caution" and any("gmail.com" in r for r in reasons)


def test_reason_text_is_specific():
    _risk, reasons = assess(SCAMS[0][1])
    joined = " | ".join(reasons)
    assert "pay money" in joined
    assert "no interview" in joined.lower()


def test_assess_is_deterministic_and_tolerates_html_and_missing_fields():
    job = {"title": "<b>Typing job</b>", "description_raw": "<p>Pay &#8377;999 registration fee</p>"}
    a = assess(job)
    b = assess(dict(job))
    assert a == b and a[0] == "high"
    assert assess({}) == ("caution", ["No company name given"])


# v7: Hinglish / Hindi fee demands (WhatsApp forwards) and their disclaimers
@pytest.mark.parametrize(
    "desc",
    [
        "Work from home job. Registration fees jama karein Rs 999 aur ID card milega.",
        "Joining ke liye pehle paise bhejo 1500 GPay par.",
        "₹1200 jama karo aur kal se kaam shuru.",
        "घर बैठे नौकरी। रजिस्ट्रेशन फीस ₹999 जमा करें।",
    ],
)
def test_hinglish_and_hindi_fee_demands_are_high(desc: str) -> None:
    risk, reasons = assess(_job("Part Time Job", "Easy Earn", desc))
    assert risk == "high", reasons


def test_hinglish_no_fee_disclaimer_is_not_flagged() -> None:
    risk, _ = assess(_job("Software Trainee", "Odisha Tech", "Koi registration fees nahi. We never charge any fee."))
    assert risk == "none"

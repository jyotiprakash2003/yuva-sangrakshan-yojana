"""Measure Scam Shield against a labelled set of Indian postings.

Labels are the REAL answer ("scam" or "legit"), written from knowledge of how these postings look.
They are never adjusted to match what the rules output, so a miss here is a real gap.

Two thresholds, because they cost the user differently:
- "high"   : the job is hidden or strongly warned. A false alarm here hurts a real opening.
- "flagged": caution or high. A false alarm here is a mild "be careful" note.

Usage:
    python -I scripts/eval_scam_shield.py [--cases <file.jsonl> ...] [-v]
    python -I scripts/eval_scam_shield.py --external <emscad_style.csv>   # private, not committed
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.scrapers.scam_shield import assess  # noqa: E402

DEFAULT_CASES = [
    ROOT / "backend" / "tests" / "data" / "scam_eval.jsonl",
    ROOT / "backend" / "tests" / "data" / "scam_eval_2.jsonl",
]


def load_cases(paths: list[Path]) -> list[dict]:
    cases: list[dict] = []
    for path in paths:
        with path.open(encoding="utf-8") as f:
            cases += [json.loads(line) for line in f if line.strip()]
    return cases


def run(cases: list[dict]) -> list[dict]:
    out = []
    for c in cases:
        job = {
            "title": c.get("title", ""),
            "company": c.get("company", ""),
            "description_clean": c.get("description", ""),
            "apply_url": c.get("apply_url", ""),
            "salary_display": c.get("salary", ""),
        }
        risk, reasons = assess(job)
        out.append({**c, "risk": risk, "reasons": reasons})
    return out


def metrics(rows: list[dict]) -> dict:
    scams = [r for r in rows if r["label"] == "scam"]
    legit = [r for r in rows if r["label"] == "legit"]

    def rate(sub, pred):
        return (sum(1 for r in sub if pred(r)) / len(sub)) if sub else 0.0

    high = lambda r: r["risk"] == "high"
    flagged = lambda r: r["risk"] in ("caution", "high")
    return {
        "n_scam": len(scams),
        "n_legit": len(legit),
        "recall_high": rate(scams, high),
        "recall_flagged": rate(scams, flagged),
        "false_alarm_high": rate(legit, high),
        "false_alarm_flagged": rate(legit, flagged),
    }


def by_group(rows: list[dict], key: str) -> dict[str, dict]:
    groups = defaultdict(list)
    for r in rows:
        groups[r.get(key, "?")].append(r)
    return {k: metrics(v) for k, v in sorted(groups.items())}


def print_report(rows: list[dict], verbose: bool) -> None:
    m = metrics(rows)
    print(f"{m['n_scam']} scams, {m['n_legit']} legit")
    print(f"  scams caught as HIGH   : {m['recall_high']:.0%}")
    print(f"  scams caught (any flag): {m['recall_flagged']:.0%}")
    print(f"  legit wrongly HIGH     : {m['false_alarm_high']:.0%}")
    print(f"  legit wrongly flagged  : {m['false_alarm_flagged']:.0%}")

    print("\nScam recall (any flag) by category and language:")
    scams = [r for r in rows if r["label"] == "scam"]
    for key in ("category", "lang", "difficulty"):
        parts = []
        for k, v in by_group(scams, key).items():
            parts.append(f"{k} {v['recall_flagged']:.0%} ({v['n_scam']})")
        print(f"  {key:10}: " + ", ".join(parts))

    print("\nMISSED scams (risk none):")
    for r in scams:
        if r["risk"] == "none":
            print(f"  {r['id']} [{r['category']}/{r['lang']}/{r['difficulty']}] {r['title']}")
    print("\nScams only CAUTIONED (not high):")
    for r in scams:
        if r["risk"] == "caution":
            print(f"  {r['id']} [{r['category']}/{r['lang']}] {r['title']}  -> {r['reasons']}")
    print("\nLegit wrongly flagged:")
    for r in rows:
        if r["label"] == "legit" and r["risk"] != "none":
            print(f"  {r['id']} {r['risk'].upper():7} {r['title']}  -> {r['reasons']}")
    if verbose:
        print("\nAll results:")
        for r in rows:
            print(f"  {r['id']} {r['label']:5} -> {r['risk']:7} {r['reasons']}")


def load_external(path: Path) -> list[dict]:
    """EMSCAD-style CSV (title, text, label: fraudulent/legitimate). Read privately, never stored."""
    rows = []
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("label") not in ("fraudulent", "legitimate"):
                continue
            rows.append(
                {
                    "id": r.get("id", ""),
                    "label": "scam" if r["label"] == "fraudulent" else "legit",
                    "category": "external",
                    "lang": "en",
                    "difficulty": "external",
                    "title": r.get("title", ""),
                    "company": "External Dataset Co",  # EMSCAD has no usable company field; avoid the missing-company rule
                    "description": r.get("text", ""),
                }
            )
    return rows


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Hindi titles crash the default Windows console
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, nargs="+", default=DEFAULT_CASES)
    ap.add_argument("--external", type=Path)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    cases = load_external(args.external) if args.external else load_cases(args.cases)
    print_report(run(cases), args.verbose)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

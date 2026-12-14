"""Build a reviewable list of candidate skills from O*NET "Software Skills" and ESCO digital skills.

This does NOT edit ``backend/app/ats/synonyms.py``. It writes a CSV of software/tool names that
are popular across occupations and not yet recognised by the current skill table, so a person can
review them before anything is merged. Matching changes affect every user's Fit and ATS scores, so
additions must be deliberate.

Data:
- O*NET Database (CC BY 4.0). Cite the version, e.g. "O*NET 31.0 Database".
  Download: https://www.onetcenter.org/database.html (the Excel zip).
- ESCO v1.2.1 (EU Commission reuse decision 2011/833/EU). If skills from ESCO are merged into the
  product, credit it: "This service uses the ESCO classification of the European Commission."
  Download: https://esco.ec.europa.eu/en/use-esco/download (CSV, English, classification).
Extract each zip into its own empty folder and pass the folders below. Do not run this from inside
an extracted folder. Only ESCO "knowledge" entries from the digital-skills collection are used,
because its other entries are verb phrases ("manage musical staff") that never appear on resumes.

Usage:
    python -I scripts/build_skill_candidates.py --onet-dir <folder> [--esco-dir <folder>]         --out <file.csv> [--min-occ 8]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ats.synonyms import find_skills  # noqa: E402

# Generic labels O*NET lists as "examples" that are not real, matchable skills.
_GENERIC_RE = re.compile(
    r"\b(software|system|systems|platform|tools?|application|applications|program|programs|"
    r"database|databases|suite|package|solutions?|management|email|e-mail|internet|web browser|"
    r"spreadsheet|word processing|presentation|calendar|scheduling)\b",
    re.IGNORECASE,
)
_NAME_OK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .+#/&'\-]{1,38}$")


def _is_candidate_name(name: str) -> bool:
    if not _NAME_OK_RE.match(name):
        return False
    if len(name.split()) > 4:
        return False
    if _GENERIC_RE.search(name):
        return False
    # A fresher resume would not list an all-lowercase, multi-word description as a skill.
    if name == name.lower() and " " in name:
        return False
    return True


def load_rows(onet_dir: Path):
    path = onet_dir / "Software Skills.xlsx"
    wb = openpyxl.load_workbook(path, read_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    header = next(rows)
    idx = {name: i for i, name in enumerate(header)}
    for r in rows:
        yield {
            "occ": r[idx["O*NET-SOC Code"]],
            "name": (r[idx["Workplace Example"]] or "").strip(),
            "category": r[idx["Element Name"]],
            "hot": r[idx["Hot Technology"]] == "Y",
            "demand": r[idx["In Demand"]] == "Y",
        }


def build_esco(esco_dir: Path):
    """Short ESCO digital 'knowledge' entries (tools, languages, platforms) not already known."""
    skills = {}
    with (esco_dir / "skills_en.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            skills[r["conceptUri"]] = r
    with (esco_dir / "digitalSkillsCollection_en.csv").open(encoding="utf-8", newline="") as f:
        digital = {r["conceptUri"] for r in csv.DictReader(f)}

    out = []
    for uri in digital:
        r = skills.get(uri)
        if not r or r["skillType"] != "knowledge":
            continue
        name = r["preferredLabel"].strip()
        if len(name.split()) > 3 or find_skills(name):
            continue
        variants = [
            v.strip()
            for v in r["altLabels"].splitlines()
            if v.strip() and len(v.strip().split()) <= 3 and v.strip().lower() != name.lower()
        ]
        out.append((name, variants[:6]))
    out.sort(key=lambda t: t[0].lower())
    return out


def build(onet_dir: Path, min_occ: int):
    occs: dict[str, set[str]] = defaultdict(set)
    cats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    hot: dict[str, bool] = defaultdict(bool)
    demand: dict[str, bool] = defaultdict(bool)
    for r in load_rows(onet_dir):
        n = r["name"]
        if not n:
            continue
        occs[n].add(r["occ"])
        cats[n][r["category"]] += 1
        hot[n] = hot[n] or r["hot"]
        demand[n] = demand[n] or r["demand"]

    out = []
    for name, o in occs.items():
        if len(o) < min_occ or not _is_candidate_name(name):
            continue
        if find_skills(name):  # already recognised by the shipped table
            continue
        category = max(cats[name].items(), key=lambda kv: kv[1])[0]
        out.append((name, len(o), hot[name], demand[name], category))
    out.sort(key=lambda t: (-t[1], t[0]))
    return out, len(occs)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--onet-dir", required=True, type=Path)
    ap.add_argument("--esco-dir", type=Path, help="folder with the extracted ESCO CSV files")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--min-occ", type=int, default=8, help="min occupations listing the tool")
    args = ap.parse_args()

    cands, total = build(args.onet_dir, args.min_occ)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "name", "occupations", "hot_technology", "in_demand", "category", "decision", "variants"])
        for name, n, h, d, c in cands:
            w.writerow(["onet", name, n, "Y" if h else "", "Y" if d else "", c, "", ""])
        esco = build_esco(args.esco_dir) if args.esco_dir else []
        for name, variants in esco:
            w.writerow(["esco", name, "", "", "", "", "", ", ".join(variants)])
    print(
        f"{total} O*NET software names; {len(cands)} O*NET + {len(esco)} ESCO new candidates "
        f"written to {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

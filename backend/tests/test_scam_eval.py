"""Scam Shield accuracy floor on the labelled Indian evaluation sets (tests/data/scam_eval*.jsonl).

Labels are the real answer, never changed to match the rules. These floors are the v8 measured baseline:
a rule change may improve them (then raise the floors) but must not make them worse.
Note: the rules were tuned while looking at both sets, so these numbers flatter them. Before any tuning, set 2
scored 50% any-flag / 40% high on the original rules and 70% / 50% on the first v8 rules (held out).
Add new, unseen real-world cases in a new file to keep an honest estimate.
Run `python -I scripts/eval_scam_shield.py` for the full report and the list of misses.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import india_testenv  # noqa: F401

from app.scrapers.scam_shield import assess

DATA_FILES = sorted((Path(__file__).parent / "data").glob("scam_eval*.jsonl"))


def _cases() -> list[dict]:
    return [
        json.loads(line)
        for f in DATA_FILES
        for line in f.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _risk(c: dict) -> str:
    return assess(
        {
            "title": c["title"],
            "company": c["company"],
            "description_clean": c["description"],
            "apply_url": c.get("apply_url", ""),
            "salary_display": c.get("salary", ""),
        }
    )[0]


def test_eval_set_is_well_formed():
    cases = _cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    assert {c["label"] for c in cases} == {"scam", "legit"}
    assert sum(c["label"] == "scam" for c in cases) >= 50
    assert sum(c["label"] == "legit" for c in cases) >= 50


@pytest.fixture(scope="module")
def rates():
    cases = _cases()
    scams = [_risk(c) for c in cases if c["label"] == "scam"]
    legit = [_risk(c) for c in cases if c["label"] == "legit"]
    return {
        "recall_high": sum(r == "high" for r in scams) / len(scams),
        "recall_flagged": sum(r != "none" for r in scams) / len(scams),
        "false_alarm_high": sum(r == "high" for r in legit) / len(legit),
        "false_alarm_flagged": sum(r != "none" for r in legit) / len(legit),
    }


def test_recall_floor(rates):
    assert rates["recall_high"] >= 0.86, rates
    assert rates["recall_flagged"] >= 0.98, rates


def test_false_alarm_ceiling(rates):
    assert rates["false_alarm_high"] <= 0.04, rates
    assert rates["false_alarm_flagged"] <= 0.16, rates

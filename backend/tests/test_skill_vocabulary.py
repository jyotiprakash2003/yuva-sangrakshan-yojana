"""Skills merged from O*NET 31.0 (CC BY 4.0) and ESCO v1.2.1: they match, and they don't match words."""

import pytest

from app.ats.synonyms import SKILLS, find_skills


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Worked with Apache Maven and Tomcat, JDBC", {"Apache Maven", "Apache Tomcat", "JDBC"}),
        ("Used MS Outlook and Zoho Books for accounts", {"Microsoft Outlook", "Zoho"}),
        ("Modelled a gearbox in Creo Parametric; CFD of a heat sink", {"PTC Creo", "Computational Fluid Dynamics"}),
        ("Mapping in ArcGIS and ArcMap", {"ArcGIS"}),
        ("Dashboards in QlikView, ETL with Informatica", {"QlikView", "Informatica PowerCenter"}),
        ("Scanned with Nessus and Wireshark, VMware lab", {"Nessus", "Wireshark", "VMware"}),
        ("Computer aided manufacturing on Mastercam", {"Computer-Aided Manufacturing", "Mastercam"}),
    ],
)
def test_new_skills_match(text, expected):
    assert expected <= find_skills(text)


@pytest.mark.parametrize(
    "text",
    [
        "Maya Sharma",  # a person's name, not Autodesk Maya
        "A positive outlook and a good audition",
        "Please cut me some slack",
        "The inventor of the lamp",
        "Rahul Das, Bhubaneswar",
    ],
)
def test_ordinary_words_and_names_do_not_match(text):
    assert find_skills(text) == set()


def test_no_duplicate_variant_between_skills():
    seen = {}
    for display, variants in SKILLS.items():
        for v in variants:
            assert seen.setdefault(v, display) == display, f"{v!r} in both {seen[v]!r} and {display!r}"

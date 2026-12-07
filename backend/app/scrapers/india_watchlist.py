"""v6 India relevance pack: default watchlist of well-known employers hiring in India.

Only companies whose public careers boards run on an ATS that ``ats_scraper.py`` supports
(Greenhouse / Lever / Ashby) and where we are confident of the board slug. A wrong slug is harmless
(the Watchlist page shows the fetch error), but we'd rather list fewer companies than broken ones.
The ATS role/location filter (``india_prefilter.filter_ats_jobs``) keeps only the openings that fit the
user's profile, so global boards with Bengaluru/Hyderabad/Pune offices are useful too.

Seeding runs once per database (new installs and upgrades alike): ``INSERT OR IGNORE`` on the
UNIQUE(ats_type, board_slug_or_url) key means no duplicates, and the ``india_watchlist_seeded``
setting means a company the user removed is not added back.
"""

from __future__ import annotations

import sqlite3

INDIAN_WATCHLIST_SEEDS: tuple[tuple[str, str, str], ...] = (
    # (company_name, ats_type, board_slug)
    ("PhonePe", "greenhouse", "phonepe"),
    ("Postman", "greenhouse", "postman"),
    ("Razorpay", "lever", "razorpay"),
    ("CRED", "lever", "cred"),
    ("Databricks (Bengaluru)", "greenhouse", "databricks"),
    ("Rubrik (Bengaluru)", "greenhouse", "rubrik"),
)

SEEDED_SETTING = "india_watchlist_seeded"


def seed_indian_watchlist(conn: sqlite3.Connection) -> int:
    """Append the Indian seeds once. Returns how many rows were inserted (0 when already seeded)."""
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (SEEDED_SETTING,)).fetchone()
    if row is not None and str(row[0]).strip().lower() == "true":
        return 0
    inserted = 0
    for company, ats_type, slug in INDIAN_WATCHLIST_SEEDS:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO watchlist_sources (company_name, ats_type, board_slug_or_url, enabled)
            VALUES (?, ?, ?, 1)
            """,
            (company, ats_type, slug),
        )
        inserted += int(cur.rowcount or 0)
    conn.execute(
        """
        INSERT INTO app_settings (key, value, updated_at) VALUES (?, 'true', datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value = 'true', updated_at = datetime('now')
        """,
        (SEEDED_SETTING,),
    )
    return inserted

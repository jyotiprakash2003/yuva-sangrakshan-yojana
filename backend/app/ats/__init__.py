"""v6 ATS: deterministic ATS Readiness + Job Fit scoring, and Paste-any-job helpers.

Design rules (decided with the product owner):
- Transparent: every point maps to a visible check the user can fix.
- Deterministic: the same resume + same JD always gives the same number. The LLM is only
  used to *extract* requirements from a JD (cached per job), never to choose a score.
- No fabrication: tips about missing skills say "if you have this experience, add it".
"""

SCORER_VERSION = "ats-v2"  # v2 (v6.1.0): tips quote the user's own resume lines

"""Fixed dates shared by tests. Tests never read the clock."""

from datetime import date

# Equals the DoW excluded-source records' last_verified (2026-12-01, AM).
RECORDS_TODAY = date(2026, 12, 1)

# Equals the last_verified of the rules in rules/ (AM verified the DS4c-1 files, 2026-12-04).
# Every load of the real rule pack uses it: the loader refuses a last_verified date later
# than the date the pack is loaded with. as_of dates for assessments are separate.
RULES_TODAY = date(2026, 12, 4)

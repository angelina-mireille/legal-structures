"""Fixed dates shared by tests. Tests never read the clock."""

from datetime import date

# Equals the DoW excluded-source records' last_verified (2026-12-01, AM).
RECORDS_TODAY = date(2026, 12, 1)

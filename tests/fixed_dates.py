"""Fixed dates shared by tests. Tests never read the clock."""

from datetime import date

# Equals the real excluded-source records' last_verified (2026-11-30, AM).
RECORDS_TODAY = date(2026, 11, 30)

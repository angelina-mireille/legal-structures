"""Fixed dates shared by tests. Tests never read the clock."""

from datetime import date

# Equals the DoW excluded-source records' last_verified (2026-12-01, AM).
RECORDS_TODAY = date(2026, 12, 1)

# Equals the DHS rules' last_verified (AM re-verified the DHS rule files, DS4c-2a).
DHS_RULES_VERIFIED = date(2026, 12, 5)

# Equals the s. 1532 and DoW rules' last_verified (AM verified the DS4c-1 files).
S1532_DOW_RULES_VERIFIED = date(2026, 12, 4)

# Equals the EU rule's last_verified (AM verified the DS5b-rule file).
EU_RULES_VERIFIED = date(2026, 12, 7)

# The latest last_verified of the rules in rules/.
# Every load of the real rule pack uses it: the loader refuses a last_verified date later
# than the date the pack is loaded with. as_of dates for assessments are separate.
RULES_TODAY = max(DHS_RULES_VERIFIED, S1532_DOW_RULES_VERIFIED, EU_RULES_VERIFIED)

# Equals the recorded_on of the five DS4c-2b setting files (examples/product-x/setting-*.yaml
# other than agency-it). Every load of those files uses it.
PRODUCT_X_SETTINGS_TODAY = date(2026, 12, 5)

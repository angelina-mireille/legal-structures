"""DS4a2 data: the "artificial intelligence" definition extracts cited by P.L. 119-60 s. 1532(c)(1).

Checks the P.L. 115-232 s. 238(g) and 15 U.S.C. 9401(1)-(3) entries in notes/b1-extracts.md.
Coverage hashes pin the extract text as copied from AM's checked extracts (D110), computed as
in tests/test_ndaa_dow_records.py (D93). No legal result is computed here.
"""

import hashlib

from test_ndaa_dow_records import deindented_text, missing_headings, page_field

# The two new headings, in file order, with their Page fields.
HEADINGS: tuple[tuple[str, str], ...] = (
    ("P.L. 115-232 s. 238(g)", "PDF p.63-64 / 132 Stat. 1697-1698"),
    ("15 U.S.C. 9401(1)-(3)", "PDF p.1 / US Code 2024 ed. p.2569"),
)

# Coverage hash of each entry's de-indented Text field (D93, D110).
COVERAGE: dict[str, str] = {
    "P.L. 115-232 s. 238(g)": "cecea78c6cc6be9a3770cfc39097a309d2bb9c66cea87cf7b821d30db26d7168",
    "15 U.S.C. 9401(1)-(3)": "20cea15bb29f62d0bd1d50e37c8ae077415b3d23ac5183aced4ef108201db6e0",
}


def test_headings_exist_with_pages() -> None:
    """Both headings exist, each with its Page field."""
    missing = missing_headings(tuple(h for h, _ in HEADINGS))
    assert not missing, "missing headings:\n" + "\n".join(missing)
    for heading, page in HEADINGS:
        assert page_field(heading) == page, heading


def test_coverage_hashes() -> None:
    """Each entry's de-indented Text field hashes to the pinned value."""
    for heading, expected in COVERAGE.items():
        assert not missing_headings((heading,)), f"missing heading: {heading!r}"
        digest = hashlib.sha256(deindented_text(heading).encode("utf-8")).hexdigest()
        assert digest == expected, f"{heading}: coverage hash {digest}, expected {expected}"

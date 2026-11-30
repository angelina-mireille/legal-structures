"""DS4a data: P.L. 119-60 s. 1532 and s. 6604 extracts, the DoW SAM.gov record extracts, and
the four excluded-source records built from them.

Checks the records against data/excluded-sources/ and notes/b1-extracts.md. Coverage hashes
pin the extract text as cut from the inputs (D93). No legal result is computed here.
"""

import hashlib
from pathlib import Path

from fixed_dates import RECORDS_TODAY
from quote_hash import EXTRACTS_PATH, extract_text

from downstream.excluded_sources import ExcludedSource, load_excluded_sources

REPO = Path(__file__).resolve().parent.parent
REAL_RECORDS = REPO / "data" / "excluded-sources"
REAL_SOURCES = REPO / "sources"

# id: (regime, order_source_id, number of printed names)
NEW_RECORDS: dict[str, tuple[str, str, int]] = {
    "us-pl-119-60-s1532-c2a": ("US-NDAA-1532", "pl-119-60", 1),
    "us-pl-119-60-s1532-c2b": ("US-NDAA-1532", "pl-119-60", 1),
    "us-dow-fascsa-named-source": ("US-DOW", "sam-dow-exclusion-2026-11-27", 3),
    "us-dow-fascsa-listed-affiliates": ("US-DOW", "sam-dow-exclusion-2026-11-27", 14),
}

S1532 = "PDF p.442 / 139 Stat. 1158"
S6604 = "PDF p.920 / 139 Stat. 1636"
DOW = "PDF p.1 / SAM.gov record (saved print, not stored)"
COMMENTS = "DoW FASCSA record (SAM.gov), Additional Comments (record text)"
FIELDS = "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)"

# The sixteen new headings, in file order, with their Page fields.
NEW_HEADINGS: tuple[tuple[str, str], ...] = (
    ("P.L. 119-60 s. 1532(a)(1)", "PDF p.441 / 139 Stat. 1157"),
    ("P.L. 119-60 s. 1532(a)(2)", "PDF p.441 / 139 Stat. 1157"),
    ("P.L. 119-60 s. 1532(a)(3)(A)", "PDF p.441 / 139 Stat. 1157"),
    ("P.L. 119-60 s. 1532(a)(3)(B)", "PDF p.441-442 / 139 Stat. 1157-1158"),
    ("P.L. 119-60 s. 1532(b)", S1532),
    ("P.L. 119-60 s. 1532(c)(1)", S1532),
    ("P.L. 119-60 s. 1532(c)(2)", S1532),
    ("P.L. 119-60 s. 1532(c)(3)", S1532),
    ("P.L. 119-60 s. 1532(c)(4)", "PDF p.442-443 / 139 Stat. 1158-1159"),
    ("P.L. 119-60 s. 6604(a)", S6604),
    ("P.L. 119-60 s. 6604(b)", S6604),
    ("P.L. 119-60 s. 6604(c)", S6604),
    ("P.L. 119-60 s. 6604(d)", S6604),
    ("P.L. 119-60 s. 6604(e)", S6604),
    (COMMENTS, DOW),
    (FIELDS, DOW),
)

# Coverage hashes of the de-indented Text fields, joined by "\n" in entry order (D93).
COVERAGE: dict[str, tuple[tuple[str, ...], str]] = {
    "s. 1532": (
        tuple(h for h, _ in NEW_HEADINGS[:9]),
        "6224386e63025e862cb1c6fd004308421f289163d9d79a54573e3763d9a56b8f",
    ),
    "s. 6604": (
        tuple(h for h, _ in NEW_HEADINGS[9:14]),
        "d47ae8fae933390d04aeb7b69cb94a2c924ce28cde7d6b1b3eb36d91c46f9f49",
    ),
    "Additional Comments": (
        (COMMENTS,),
        "e5e587d5b8bc6c273ec15fa6823d13afaa2a1bc3b18b3b121fee2cef3bb8b8ee",
    ),
    "fields": (
        (FIELDS,),
        "5c4868e2cf6366a8b65c72f2ee3f62cfb3472571aca31d5561aa4a3503abb8ad",
    ),
}


# ---- Helpers ------------------------------------------------------------------------


def notes_lines() -> list[str]:
    """The extracts file as lines."""
    return EXTRACTS_PATH.read_text(encoding="utf-8").split("\n")


def heading_index(lines: list[str], heading: str) -> int | None:
    """The index of the one '###'/'####' line for heading, or None if there is none."""
    wanted = {f"### {heading}", f"#### {heading}"}
    found = [i for i, line in enumerate(lines) if line in wanted]
    assert len(found) <= 1, f"{heading!r}: {len(found)} headings in {EXTRACTS_PATH.name}"
    return found[0] if found else None


def missing_headings(headings: tuple[str, ...]) -> list[str]:
    """The headings that have no entry in the extracts file."""
    lines = notes_lines()
    return [h for h in headings if heading_index(lines, h) is None]


def page_field(heading: str) -> str | None:
    """The entry's '- Page: ' value, or None if the entry has no Page line."""
    lines = notes_lines()
    start = heading_index(lines, heading)
    assert start is not None, f"missing heading: {heading!r}"
    for line in lines[start + 1 :]:
        if line.startswith("#"):
            break
        if line.startswith("- Page: "):
            return line[len("- Page: ") :]
    return None


def deindented_text(heading: str) -> str:
    """The Text field as quote_hash reads it, with exactly two spaces removed per continuation."""
    first, *rest = extract_text(heading).split("\n")
    for number, line in enumerate(rest, start=2):
        assert line.startswith("  "), f"{heading!r}: Text line {number} lacks the two-space indent"
    return "\n".join([first, *(line[2:] for line in rest)])


def collapse(text: str) -> str:
    """Runs of whitespace (spaces, line breaks) to one space."""
    return " ".join(text.split())


def new_records() -> dict[str, ExcludedSource]:
    """The four new records, loaded with the repo's records; fails naming any missing."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
    by_id = {r.id: r for r in records}
    missing = [rid for rid in NEW_RECORDS if rid not in by_id]
    assert not missing, f"missing excluded-source records: {', '.join(missing)}"
    return {rid: by_id[rid] for rid in NEW_RECORDS}


# ---- Records -----------------------------------------------------------------------


def test_new_records_ids_regimes_and_counts() -> None:
    """Each new record has its regime, order source and number of printed names."""
    for rid, record in new_records().items():
        regime, order, count = NEW_RECORDS[rid]
        assert (record.regime, record.order_source_id) == (regime, order), rid
        assert len(record.printed_names) == count, rid


def test_affiliate_12_repeats_affiliate_08() -> None:
    """The listed-affiliates record keeps the repeated entry as printed."""
    names = {n.id: n.text for n in new_records()["us-dow-fascsa-listed-affiliates"].printed_names}
    assert names["affiliate_12"] == names["affiliate_08"]


def test_new_printed_names_have_extract_entries_and_pages() -> None:
    """Each printed name's extract heading exists and its page equals the entry's Page."""
    for rid, record in new_records().items():
        for name in record.printed_names:
            assert not missing_headings((name.extract_heading,)), (
                f"{rid}/{name.id}: missing heading {name.extract_heading!r}"
            )
            assert name.page == page_field(name.extract_heading), f"{rid}/{name.id}"


def test_new_printed_names_inside_their_extract_text() -> None:
    """Each printed name is inside its entry's Text, whitespace runs collapsed on both sides."""
    for rid, record in new_records().items():
        for name in record.printed_names:
            text = extract_text(name.extract_heading)
            assert collapse(name.text) in collapse(text), f"{rid}/{name.id}"


# ---- Notes entries -----------------------------------------------------------------


def test_new_headings_exist_in_order_with_pages() -> None:
    """The sixteen new headings exist, in the given order, with the given Page fields."""
    headings = tuple(h for h, _ in NEW_HEADINGS)
    missing = missing_headings(headings)
    assert not missing, "missing headings:\n" + "\n".join(missing)
    lines = notes_lines()
    positions = [heading_index(lines, h) for h in headings]
    assert positions == sorted(positions), "new headings are out of order"
    for heading, page in NEW_HEADINGS:
        assert page_field(heading) == page, heading


def test_coverage_hashes() -> None:
    """Each group's de-indented Text fields, joined by LF, hash to the pinned value (D93)."""
    for group, (headings, expected) in COVERAGE.items():
        missing = missing_headings(headings)
        assert not missing, f"{group}: missing headings: {', '.join(missing)}"
        joined = "\n".join(deindented_text(h) for h in headings)
        digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()
        assert digest == expected, f"{group}: coverage hash {digest}, expected {expected}"

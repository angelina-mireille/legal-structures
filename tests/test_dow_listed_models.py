"""DS4b-match data: the DoW listed models and applications record, and the match bases of the
two DoW entity records.

Checks the records in data/excluded-sources/ against notes/b1-extracts.md. No legal result
is computed here.
"""

from pathlib import Path

from fixed_dates import RECORDS_TODAY
from quote_hash import extract_text
from test_ndaa_dow_records import COMMENTS, DOW, collapse, missing_headings, page_field

from downstream.excluded_sources import ExcludedSource, load_excluded_sources

REPO = Path(__file__).resolve().parent.parent
REAL_RECORDS = REPO / "data" / "excluded-sources"
REAL_SOURCES = REPO / "sources"
MODELS_ID = "us-dow-fascsa-listed-models-apps"
NAMED_ID = "us-dow-fascsa-named-source"
AFFILIATES_ID = "us-dow-fascsa-listed-affiliates"

EXPECTED_NAMES: tuple[str, ...] = (
    "DeepSeek Rl and variants",
    "DeepSeek V3 and variants",
    "DeepSeek Coder (and DeepSeek Coder-V2) and variants",
    "Janus, Janus-Pro, Janus-Pro-7B and variants",
    "DeepSeek VL2 and variants",
    "DeepSeek-Prover-V2 and variants",
    "DeepSeek-Math and variants",
    "DeepSeek-LLM and variants",
    "DeepSeek-MoE and variants",
    "DeepSeek App and variants",
    "DeepSeek Chat and variants",
    "DeepSeek API and variants",
    "DeepSeek Platform and variants",
)

EXPECTED_OPEN_POINTS: tuple[str, ...] = (
    'The list is expressly non-exhaustive ("include, but are not limited to").',
    'Entries are kept as printed, including "and variants" and "Rl"; matches are graded by'
    " the recorder, not by string comparison.",
    "The list names both models and applications or services; v0 lets a model or software"
    " node match any entry.",
    "The text is the SAM.gov record, not the signed order.",
)

EXPECTED_BASES: dict[str, tuple[str, ...]] = {
    NAMED_ID: ("successor", "documented_affiliate", "documented_alias"),
    AFFILIATES_ID: ("successor", "documented_alias"),
    MODELS_ID: (),
}


def dow_records() -> dict[str, ExcludedSource]:
    """The three DoW records, loaded with the repo's records; fails naming any missing."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
    by_id = {r.id: r for r in records}
    missing = [rid for rid in EXPECTED_BASES if rid not in by_id]
    assert not missing, f"missing excluded-source records: {', '.join(missing)}"
    return {rid: by_id[rid] for rid in EXPECTED_BASES}


def test_models_record_fields() -> None:
    """The new record is an asset record with the fixed regime, source, points and terms."""
    record = dow_records()[MODELS_ID]
    assert record.listed_kind == "asset"
    assert (record.regime, record.order_source_id) == ("US-DOW", "sam-dow-exclusion-2026-11-27")
    assert record.verification.status == "secondary"
    assert record.open_points == EXPECTED_OPEN_POINTS
    assert record.search_terms == ("deepseek", "janus")


def test_models_record_printed_names() -> None:
    """Thirteen printed names, listed_01 to listed_13, equal to the expected list."""
    names = dow_records()[MODELS_ID].printed_names
    assert [n.id for n in names] == [f"listed_{i:02d}" for i in range(1, 14)]
    assert tuple(n.text for n in names) == EXPECTED_NAMES
    assert {(n.extract_heading, n.page) for n in names} == {(COMMENTS, DOW)}


def test_models_printed_names_inside_comments_text() -> None:
    """Each printed name is inside the Additional Comments Text, whitespace collapsed."""
    text = collapse(extract_text(COMMENTS))
    for name in dow_records()[MODELS_ID].printed_names:
        assert collapse(name.text) in text, name.id


def test_match_bases_as_fixed() -> None:
    """Each DoW record declares exactly the fixed bases; the entity records stay entity."""
    for rid, record in dow_records().items():
        assert tuple(b.basis for b in record.match_bases) == EXPECTED_BASES[rid], rid
        if rid != MODELS_ID:
            assert record.listed_kind == "entity", rid


def test_match_bases_cite_existing_entries_and_pages() -> None:
    """Every match_bases heading exists in notes and its page equals the entry's Page."""
    for rid, record in dow_records().items():
        for entry in record.match_bases:
            assert not missing_headings((entry.extract_heading,)), (
                f"{rid}/{entry.basis}: missing heading {entry.extract_heading!r}"
            )
            assert entry.page == page_field(entry.extract_heading), f"{rid}/{entry.basis}"

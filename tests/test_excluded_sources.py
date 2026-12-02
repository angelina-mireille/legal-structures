"""Tests for src/downstream/excluded_sources.py: excluded-source records and match files.

The loader and match tests use a synthetic record (regime TEST, invented names). The
real-data tests load the DHS record in data/excluded-sources/ and compare it with
notes/b1-extracts.md. No legal result is computed here.
"""

import re
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml
from fixed_dates import RECORDS_TODAY

from core.graph import Graph, load_graph
from downstream.excluded_sources import (
    ExcludedSource,
    ExcludedSourceError,
    MatchFile,
    load_excluded_sources,
    load_matches,
)

TODAY = date(2026, 11, 28)
TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
FIXTURE_RECORDS = TESTS / "fixtures" / "excluded_sources"
FIXTURE_SOURCES = TESTS / "fixtures" / "rules" / "sources"
FIXTURE_GRAPH = TESTS / "fixtures" / "graph" / "valid" / "08-entities.yaml"
REAL_RECORDS = REPO / "data" / "excluded-sources"
REAL_SOURCES = REPO / "sources"
EXTRACTS = REPO / "notes" / "b1-extracts.md"
DHS_RECORD_ID = "us-dhs-2026-01-named-source"


# ---- Helpers ------------------------------------------------------------------------


def make_printed_name(**overrides: Any) -> dict[str, Any]:
    """Return a valid synthetic printed name, with overrides."""
    item: dict[str, Any] = {
        "id": "entry_full",
        "text": "Example Widget Holdings Ltd. (hereinafter Widgetco)",
        "extract_heading": "Test entry, company name",
        "page": "p.1",
    }
    item.update(overrides)
    return item


def make_record(**overrides: Any) -> dict[str, Any]:
    """Return a complete, valid synthetic record as a dict, with top-level overrides."""
    record: dict[str, Any] = {
        "id": "test-made-source",
        "regime": "TEST",
        "order_source_id": "test-source-1",
        "printed_names": [make_printed_name()],
        "open_points": ["Synthetic open point."],
        "search_terms": ["widgetco"],
        "verification": {"status": "verified", "last_verified": TODAY, "verified_by": "user"},
    }
    record.update(overrides)
    return record


def write_record(records_dir: Path, record: dict[str, Any], name: str | None = None) -> Path:
    """Write a record dict as YAML; the filename defaults to '<id>.yaml'."""
    path = records_dir / (name or f"{record['id']}.yaml")
    path.write_text(yaml.safe_dump(record, sort_keys=False), encoding="utf-8")
    return path


@pytest.fixture
def dirs(tmp_path: Path) -> tuple[Path, Path]:
    """An empty records dir and a sources dir holding the synthetic test source."""
    records_dir = tmp_path / "records"
    records_dir.mkdir()
    sources_dir = tmp_path / "sources"
    shutil.copytree(FIXTURE_SOURCES, sources_dir)
    return records_dir, sources_dir


def load(dirs: tuple[Path, Path], today: date = TODAY):
    """Load the records in dirs."""
    return load_excluded_sources(dirs[0], dirs[1], today)


def load_error(dirs: tuple[Path, Path], today: date = TODAY) -> str:
    """Load the records, expect ExcludedSourceError, and return its message."""
    with pytest.raises(ExcludedSourceError) as excinfo:
        load(dirs, today)
    return str(excinfo.value)


def one_bad_record(dirs: tuple[Path, Path], **overrides: Any) -> str:
    """Write one record with overrides and return the load error message."""
    write_record(dirs[0], make_record(**overrides))
    return load_error(dirs)


def warning_pairs(pack) -> list[tuple[str, str]]:
    """(record id, code) for every warning in a loaded pack."""
    return [(w.record_id, w.code) for w in pack.warnings]


# ---- Records: fields ------------------------------------------------------------------


def test_valid_made_record_loads(dirs: tuple[Path, Path]) -> None:
    """A complete synthetic record loads with no warnings."""
    write_record(dirs[0], make_record())
    pack = load(dirs)
    assert [r.id for r in pack.records] == ["test-made-source"]
    assert pack.warnings == ()


def test_unknown_top_level_field_fails(dirs: tuple[Path, Path]) -> None:
    """A field the model does not define is refused."""
    assert "anchor" in one_bad_record(dirs, anchor="entry_full")


def test_unknown_printed_name_field_fails(dirs: tuple[Path, Path]) -> None:
    """A printed name with an extra field is refused."""
    message = one_bad_record(dirs, printed_names=[make_printed_name(anchor=True)])
    assert "anchor" in message


@pytest.mark.parametrize("record_id", ["Test-Source", "test--source", "test_source", "-test"])
def test_bad_record_id_fails(dirs: tuple[Path, Path], record_id: str) -> None:
    """Record ids are lowercase words joined by single hyphens."""
    write_record(dirs[0], make_record(id=record_id), name="bad.yaml")
    assert "id" in load_error(dirs)


def test_bad_regime_fails(dirs: tuple[Path, Path]) -> None:
    """The regime follows the rule regime pattern."""
    assert "regime" in one_bad_record(dirs, regime="test")


def test_empty_printed_names_fails(dirs: tuple[Path, Path]) -> None:
    """A record needs at least one printed name."""
    assert "printed_names" in one_bad_record(dirs, printed_names=[])


@pytest.mark.parametrize("name_id", ["Full", "1full", "full-name", "a" * 33])
def test_bad_printed_name_id_fails(dirs: tuple[Path, Path], name_id: str) -> None:
    """Printed-name ids match ^[a-z][a-z0-9_]{0,31}$."""
    message = one_bad_record(dirs, printed_names=[make_printed_name(id=name_id)])
    assert "printed_names" in message


@pytest.mark.parametrize("field", ["text", "extract_heading", "page"])
@pytest.mark.parametrize("value", ["", "   "])
def test_empty_printed_name_text_fails(dirs: tuple[Path, Path], field: str, value: str) -> None:
    """text, extract_heading and page must be non-empty."""
    message = one_bad_record(dirs, printed_names=[make_printed_name(**{field: value})])
    assert field in message


def test_duplicate_printed_name_id_fails(dirs: tuple[Path, Path]) -> None:
    """Printed-name ids are unique within a record."""
    names = [make_printed_name(), make_printed_name(text="Widgetco")]
    assert "duplicate printed-name id: entry_full" in one_bad_record(dirs, printed_names=names)


def test_empty_search_terms_fails(dirs: tuple[Path, Path]) -> None:
    """A record needs at least one search term."""
    assert "search_terms" in one_bad_record(dirs, search_terms=[])


def test_uppercase_search_term_fails(dirs: tuple[Path, Path]) -> None:
    """Search terms are lowercase."""
    assert "lowercase" in one_bad_record(dirs, search_terms=["Widgetco"])


@pytest.mark.parametrize("term", ["", "  "])
def test_blank_search_term_fails(dirs: tuple[Path, Path], term: str) -> None:
    """Search terms are non-empty."""
    assert "search_terms" in one_bad_record(dirs, search_terms=[term])


def test_search_term_not_in_any_printed_name_fails(dirs: tuple[Path, Path]) -> None:
    """Every search term appears in some printed name, so no term is invented."""
    message = one_bad_record(dirs, search_terms=["widgetco", "gadgetco"])
    assert "search term 'gadgetco' is not in any printed name" in message


def test_search_term_matches_case_insensitively(dirs: tuple[Path, Path]) -> None:
    """A lowercase term matches a printed name written in mixed case."""
    write_record(dirs[0], make_record(search_terms=["example widget"]))
    assert load(dirs).records[0].search_terms == ("example widget",)


def test_blank_open_point_fails(dirs: tuple[Path, Path]) -> None:
    """Open points are non-empty strings."""
    assert "open_points" in one_bad_record(dirs, open_points=[" "])


def test_bad_verification_status_fails(dirs: tuple[Path, Path]) -> None:
    """verification reuses the rule Verification model."""
    verification = {"status": "checked", "last_verified": TODAY, "verified_by": "user"}
    assert "verification" in one_bad_record(dirs, verification=verification)


# ---- Records: whole-folder checks -----------------------------------------------------


def test_order_source_not_in_sources_fails(dirs: tuple[Path, Path]) -> None:
    """order_source_id must name a record in the sources folder."""
    message = one_bad_record(dirs, order_source_id="no-such-source")
    assert "test-made-source: source not found: no-such-source" in message


def test_filename_not_matching_id_fails(dirs: tuple[Path, Path]) -> None:
    """The file is named '<id>.yaml'."""
    write_record(dirs[0], make_record(), name="other-name.yaml")
    assert "filename other-name.yaml does not match id" in load_error(dirs)


def test_last_verified_after_today_fails(dirs: tuple[Path, Path]) -> None:
    """A check date in the future is refused, as for rules."""
    verification = {
        "status": "verified",
        "last_verified": TODAY + timedelta(days=1),
        "verified_by": "user",
    }
    assert "is after today" in one_bad_record(dirs, verification=verification)


def test_two_bad_files_raise_one_error_naming_both(dirs: tuple[Path, Path]) -> None:
    """Every problem goes into one error."""
    write_record(dirs[0], make_record(id="test-bad-one", regime="lower"))
    write_record(dirs[0], make_record(id="test-bad-two", search_terms=[]))
    message = load_error(dirs)
    assert "test-bad-one.yaml" in message
    assert "test-bad-two.yaml" in message


def test_yml_file_fails(dirs: tuple[Path, Path]) -> None:
    """Only .yaml files are records."""
    write_record(dirs[0], make_record())
    write_record(dirs[0], make_record(id="test-other"), name="test-other.yml")
    assert "test-other.yml: not a .yaml record file" in load_error(dirs)


def test_subfolder_fails(dirs: tuple[Path, Path]) -> None:
    """Folders are not allowed in the records folder."""
    write_record(dirs[0], make_record())
    (dirs[0] / "nested").mkdir()
    assert "nested: folders are not allowed" in load_error(dirs)


def test_empty_folder_fails(dirs: tuple[Path, Path]) -> None:
    """An empty records folder is an error."""
    assert "no record files" in load_error(dirs)


def test_only_ds_store_is_empty(dirs: tuple[Path, Path]) -> None:
    """A folder holding only .DS_Store counts as empty."""
    (dirs[0] / ".DS_Store").write_bytes(b"\x00\x01")
    assert "no record files" in load_error(dirs)


def test_ds_store_is_ignored(dirs: tuple[Path, Path]) -> None:
    """.DS_Store next to a valid record is ignored."""
    write_record(dirs[0], make_record())
    (dirs[0] / ".DS_Store").write_bytes(b"\x00\x01")
    assert [r.id for r in load(dirs).records] == ["test-made-source"]


def test_missing_records_dir_fails(tmp_path: Path) -> None:
    """A records folder that does not exist is an error."""
    with pytest.raises(ExcludedSourceError):
        load_excluded_sources(tmp_path / "absent", FIXTURE_SOURCES, TODAY)


# ---- Records: warnings, order, today ---------------------------------------------------


def with_last_verified(day: date, status: str = "verified") -> dict[str, Any]:
    """A synthetic record checked on day, with the given status."""
    return make_record(verification={"status": status, "last_verified": day, "verified_by": "user"})


def test_90_days_old_has_no_warning(dirs: tuple[Path, Path]) -> None:
    """Exactly 90 days since the check is not stale."""
    write_record(dirs[0], with_last_verified(TODAY - timedelta(days=90)))
    assert warning_pairs(load(dirs)) == []


def test_91_days_old_is_stale(dirs: tuple[Path, Path]) -> None:
    """91 days since the check gives one STALE warning."""
    write_record(dirs[0], with_last_verified(TODAY - timedelta(days=91)))
    assert warning_pairs(load(dirs)) == [("test-made-source", "STALE")]


def test_secondary_record_is_not_verified(dirs: tuple[Path, Path]) -> None:
    """A record with status secondary gives one NOT_VERIFIED warning."""
    write_record(dirs[0], with_last_verified(TODAY, status="secondary"))
    assert warning_pairs(load(dirs)) == [("test-made-source", "NOT_VERIFIED")]


def test_records_sorted_by_id(dirs: tuple[Path, Path]) -> None:
    """Records come back sorted by id, whatever order the files were written in."""
    for record_id in ["test-c", "test-a", "test-b"]:
        write_record(dirs[0], make_record(id=record_id))
    assert [r.id for r in load(dirs).records] == ["test-a", "test-b", "test-c"]


def test_today_must_be_a_date_not_datetime() -> None:
    """Passing a datetime as today is a calling mistake."""
    with pytest.raises(TypeError):
        load_excluded_sources(FIXTURE_RECORDS, FIXTURE_SOURCES, datetime(2026, 11, 28, 12, 0))


# ---- Match files ----------------------------------------------------------------------


@pytest.fixture(scope="module")
def entities_graph() -> Graph:
    """The synthetic entities graph (graph_id valid-08)."""
    return load_graph(FIXTURE_GRAPH)


@pytest.fixture(scope="module")
def fixture_records() -> tuple[ExcludedSource, ...]:
    """The synthetic fixture record, loaded."""
    return load_excluded_sources(FIXTURE_RECORDS, FIXTURE_SOURCES, TODAY).records


def make_match(**overrides: Any) -> dict[str, Any]:
    """Return a valid synthetic match, with overrides."""
    match: dict[str, Any] = {
        "id": "m-1",
        "entity": "dev-co-1",
        "excluded_source": "test-named-source-1",
        "printed_names": ["entry_full", "entry_short"],
        "evidence": {
            "grade": "documented",
            "source_ref": "synthetic: test registry extract",
            "recorded_by": "user",
            "recorded_on": TODAY,
        },
    }
    match.update(overrides)
    return match


def write_matches(
    tmp_path: Path,
    matches: list[dict[str, Any]],
    graph_id: str = "valid-08",
    screenings: list[dict[str, Any]] | None = None,
) -> Path:
    """Write a match file and return its path; screenings are written only when given."""
    path = tmp_path / "matches.yaml"
    data: dict[str, Any] = {"graph_id": graph_id, "matches": matches}
    if screenings is not None:
        data["screenings"] = screenings
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def match_error(path: Path, graph: Graph, records: tuple[ExcludedSource, ...]) -> str:
    """Load the match file, expect ExcludedSourceError, and return its message."""
    with pytest.raises(ExcludedSourceError) as excinfo:
        load_matches(path, graph, records)
    return str(excinfo.value)


def test_valid_match_file_loads(tmp_path, entities_graph, fixture_records) -> None:
    """A valid match file loads."""
    result = load_matches(write_matches(tmp_path, [make_match()]), entities_graph, fixture_records)
    assert isinstance(result, MatchFile)
    assert [(m.id, m.entity, m.excluded_source) for m in result.matches] == [
        ("m-1", "dev-co-1", "test-named-source-1")
    ]


def test_match_entity_missing_fails(tmp_path, entities_graph, fixture_records) -> None:
    """The entity must exist in the graph."""
    path = write_matches(tmp_path, [make_match(entity="ghost-co")])
    assert "match m-1: entity ghost-co does not exist" in match_error(
        path, entities_graph, fixture_records
    )


def test_match_entity_not_entity_node_fails(tmp_path, entities_graph, fixture_records) -> None:
    """The entity must be an entity node."""
    path = write_matches(tmp_path, [make_match(entity="model-1")])
    assert "match m-1: model-1 has kind model, not entity" in match_error(
        path, entities_graph, fixture_records
    )


def test_match_record_missing_fails(tmp_path, entities_graph, fixture_records) -> None:
    """The excluded source must be a loaded record."""
    path = write_matches(tmp_path, [make_match(excluded_source="no-such-record")])
    assert "match m-1: excluded source no-such-record is not loaded" in match_error(
        path, entities_graph, fixture_records
    )


def test_match_printed_name_missing_fails(tmp_path, entities_graph, fixture_records) -> None:
    """Each printed-name id must exist in the record."""
    path = write_matches(tmp_path, [make_match(printed_names=["entry_full", "entry_other"])])
    assert "match m-1: printed name entry_other is not in test-named-source-1" in match_error(
        path, entities_graph, fixture_records
    )


def test_match_duplicate_printed_name_fails(tmp_path, entities_graph, fixture_records) -> None:
    """Printed-name ids within a match are unique."""
    path = write_matches(tmp_path, [make_match(printed_names=["entry_full", "entry_full"])])
    assert "duplicate printed name: entry_full" in match_error(
        path, entities_graph, fixture_records
    )


def test_match_empty_printed_names_fails(tmp_path, entities_graph, fixture_records) -> None:
    """A match relies on at least one printed name."""
    path = write_matches(tmp_path, [make_match(printed_names=[])])
    assert "printed_names" in match_error(path, entities_graph, fixture_records)


def test_duplicate_match_id_fails(tmp_path, entities_graph, fixture_records) -> None:
    """Match ids are unique."""
    path = write_matches(tmp_path, [make_match(), make_match(entity="parent-co-1")])
    assert "duplicate match id: m-1" in match_error(path, entities_graph, fixture_records)


def test_duplicate_entity_record_pair_fails(tmp_path, entities_graph, fixture_records) -> None:
    """No two matches link the same entity to the same record."""
    path = write_matches(tmp_path, [make_match(), make_match(id="m-2")])
    assert "duplicate match: m-2 repeats m-1 (dev-co-1 -> test-named-source-1)" in match_error(
        path, entities_graph, fixture_records
    )


def test_match_grade_missing_fails(tmp_path, entities_graph, fixture_records) -> None:
    """A match grade is never 'missing'."""
    evidence = {**make_match()["evidence"], "grade": "missing"}
    path = write_matches(tmp_path, [make_match(evidence=evidence)])
    assert "cannot be graded missing" in match_error(path, entities_graph, fixture_records)


def test_match_unknown_field_fails(tmp_path, entities_graph, fixture_records) -> None:
    """A match with an extra field is refused."""
    path = write_matches(tmp_path, [make_match(anchor="entry_full")])
    assert "anchor" in match_error(path, entities_graph, fixture_records)


def test_match_graph_id_mismatch_fails(tmp_path, entities_graph, fixture_records) -> None:
    """The match file names the graph it belongs to."""
    path = write_matches(tmp_path, [make_match()], graph_id="other-graph")
    assert "graph_id other-graph does not match the graph (valid-08)" in match_error(
        path, entities_graph, fixture_records
    )


def test_match_problems_in_one_error(tmp_path, entities_graph, fixture_records) -> None:
    """Every match problem goes into one error."""
    matches = [
        make_match(entity="ghost-co"),
        make_match(id="m-2", entity="model-1"),
        make_match(id="m-3", excluded_source="no-such-record"),
    ]
    message = match_error(
        write_matches(tmp_path, matches, graph_id="other-graph"), entities_graph, fixture_records
    )
    for expected in ("ghost-co", "model-1", "no-such-record", "other-graph"):
        assert expected in message


# ---- Screening statements (DS3a: D70) ----------------------------------------------------


def make_screening(**overrides: Any) -> dict[str, Any]:
    """Return a valid synthetic screening statement, with overrides."""
    screening: dict[str, Any] = {
        "id": "scr-1",
        "excluded_source": "test-named-source-1",
        "evidence": {
            "grade": "documented",
            "source_ref": "synthetic: every entity checked against the test record",
            "recorded_by": "user",
            "recorded_on": TODAY,
        },
    }
    screening.update(overrides)
    return screening


def test_screening_loads(tmp_path, entities_graph, fixture_records) -> None:
    """A match file with a screening statement loads."""
    path = write_matches(tmp_path, [make_match()], screenings=[make_screening()])
    result = load_matches(path, entities_graph, fixture_records)
    assert [(s.id, s.excluded_source, s.evidence.grade.value) for s in result.screenings] == [
        ("scr-1", "test-named-source-1", "documented")
    ]


def test_two_screenings_for_one_record_fail(tmp_path, entities_graph, fixture_records) -> None:
    """At most one screening per excluded-source record."""
    path = write_matches(
        tmp_path, [make_match()], screenings=[make_screening(), make_screening(id="scr-2")]
    )
    assert "duplicate screening: scr-2 repeats scr-1 (test-named-source-1)" in match_error(
        path, entities_graph, fixture_records
    )


def test_screening_record_missing_fails(tmp_path, entities_graph, fixture_records) -> None:
    """A screening names a loaded record, as a match does."""
    path = write_matches(
        tmp_path, [make_match()], screenings=[make_screening(excluded_source="no-such-record")]
    )
    assert "screening scr-1: excluded source no-such-record is not loaded" in match_error(
        path, entities_graph, fixture_records
    )


def test_screening_id_equal_to_match_id_fails(tmp_path, entities_graph, fixture_records) -> None:
    """Ids are unique across matches and screenings."""
    path = write_matches(tmp_path, [make_match()], screenings=[make_screening(id="m-1")])
    assert "duplicate id: m-1" in match_error(path, entities_graph, fixture_records)


def test_match_file_without_screenings_loads(tmp_path, entities_graph, fixture_records) -> None:
    """screenings is optional and defaults to empty."""
    result = load_matches(write_matches(tmp_path, [make_match()]), entities_graph, fixture_records)
    assert result.screenings == ()


# ---- Guard: the fixture is synthetic ----------------------------------------------------


def test_guard_fixture_record_is_synthetic() -> None:
    """The fixture record has regime TEST and none of the real record's search terms."""
    paths = sorted(FIXTURE_RECORDS.glob("*.yaml"))
    assert len(paths) == 1
    real_terms = {
        term
        for record in load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
        for term in record.search_terms
    }
    assert real_terms
    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert yaml.safe_load(text)["regime"] == "TEST", path.name
        for term in real_terms:
            assert term not in text.lower(), (path.name, term)


# ---- Real data: the DHS record --------------------------------------------------------


_FIELD = re.compile(r"^- ([A-Za-z][A-Za-z ]*): (.*)$")
_HEADING = re.compile(r"^#{3,4} (.+)$")


def parse_extracts(text: str) -> dict[str, list[dict[str, str]]]:
    """Map each '###'/'####' heading in the extracts file to its entries' fields.

    A field is a '- Name: value' line; following lines that are not a field, a heading
    or blank continue the field's value (one source line per line).
    """
    entries: dict[str, list[dict[str, str]]] = {}
    fields: dict[str, str] | None = None
    current: str | None = None
    for line in text.split("\n"):
        heading = _HEADING.match(line)
        if heading or line.startswith("## "):
            fields = {} if heading else None
            if heading:
                entries.setdefault(heading.group(1), []).append(fields)
            current = None
            continue
        if fields is None:
            continue
        field = _FIELD.match(line)
        if field:
            current = field.group(1)
            fields[current] = field.group(2)
        elif line.strip() and current is not None:
            fields[current] += "\n" + (line[2:] if line.startswith("  ") else line)
        else:
            current = None
    return entries


def extract_entry(heading: str) -> dict[str, str]:
    """The one extracts entry with this heading."""
    found = parse_extracts(EXTRACTS.read_text(encoding="utf-8")).get(heading, [])
    assert len(found) == 1, f"{heading!r}: {len(found)} entries in {EXTRACTS.name}"
    return found[0]


def text_field(entry: dict[str, str]) -> str:
    """An entry's Text field without its outer quotation marks."""
    text = entry["Text"]
    assert text.startswith('"') and text.endswith('"'), text
    return text[1:-1]


@pytest.fixture(scope="module")
def dhs_record() -> ExcludedSource:
    """The real DHS record, loaded with the repo's sources."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
    return {r.id: r for r in records}[DHS_RECORD_ID]


def test_real_records_load_with_expected_warnings() -> None:
    """The real data folder loads with exactly six records; only the three DoW records warn.

    The DoW records have status "secondary" (record text, not the signed order), so each
    gets NOT_VERIFIED and nothing else; no verified record gets any warning.
    """
    pack = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY)
    assert {r.id for r in pack.records} == {
        DHS_RECORD_ID,
        "us-dow-fascsa-listed-affiliates",
        "us-dow-fascsa-listed-models-apps",
        "us-dow-fascsa-named-source",
        "us-pl-119-60-s1532-c2a",
        "us-pl-119-60-s1532-c2b",
    }
    assert warning_pairs(pack) == [
        ("us-dow-fascsa-listed-affiliates", "NOT_VERIFIED"),
        ("us-dow-fascsa-listed-models-apps", "NOT_VERIFIED"),
        ("us-dow-fascsa-named-source", "NOT_VERIFIED"),
    ]
    verified = {r.id for r in pack.records if r.verification.status == "verified"}
    assert not [w for w in pack.warnings if w.record_id in verified]


def test_each_printed_name_is_inside_its_extract_text(dhs_record: ExcludedSource) -> None:
    """Each printed name appears character for character in its entry's Text field."""
    for name in dhs_record.printed_names:
        assert name.text in text_field(extract_entry(name.extract_heading)), name.id


def test_each_printed_name_page_matches_its_extract(dhs_record: ExcludedSource) -> None:
    """Each printed name's page equals the Page line of its extracts entry."""
    for name in dhs_record.printed_names:
        assert name.page == extract_entry(name.extract_heading)["Page"], name.id

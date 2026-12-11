"""Known regimes not built in v0 (DS6d2): the data file, its loader and the docs section."""

import json
from datetime import date
from pathlib import Path

import pytest
from check_sources import check_record

from core.yaml_strict import load_yaml
from downstream.known_regimes import (
    COLUMNS,
    HEADING,
    INTRO,
    KNOWN_REGIME_STATUSES,
    KnownRegimesError,
    load_known_regimes,
    render_section,
    render_table,
)

REPO = Path(__file__).resolve().parent.parent
REAL_FILE = REPO / "data" / "known-regimes.yaml"
REAL_SOURCES = REPO / "sources"
DOCS = REPO / "docs" / "ds0-rules.md"
REMOVE_RULE = REPO / "rules" / "US-NDAA-1532-REMOVE.yaml"
DNI_RECORD_ID = "sam-dni-exclusion-2026-12-09"
DNI_RECORD = REAL_SOURCES / f"{DNI_RECORD_ID}.yaml"
SOURCES_TODAY = date(2026, 12, 11)


def entry(**overrides: object) -> dict[str, object]:
    """A valid synthetic entry, with optional overrides."""
    data: dict[str, object] = {
        "regime": "TEST regime A",
        "status": KNOWN_REGIME_STATUSES[0],
        "source": "TEST source",
        "searches": "TEST searches",
        "note": "TEST note.",
    }
    data.update(overrides)
    return data


def write_file(tmp_path: Path, entries: list[dict[str, object]]) -> Path:
    """Write a known-regimes file (JSON is valid YAML) and return its path."""
    path = tmp_path / "known-regimes.yaml"
    path.write_text(json.dumps({"regimes": entries}), encoding="utf-8")
    return path


def make_sources(tmp_path: Path, *ids: str) -> Path:
    """A sources folder holding an empty-shaped record file per id."""
    sources = tmp_path / "sources"
    sources.mkdir()
    for source_id in ids:
        (sources / f"{source_id}.yaml").write_text(f"id: {source_id}\n", encoding="utf-8")
    return sources


def refusal(tmp_path: Path, entries: list[dict[str, object]], *ids: str) -> str:
    """Load a file that must be refused; return the error message."""
    with pytest.raises(KnownRegimesError) as caught:
        load_known_regimes(write_file(tmp_path, entries), make_sources(tmp_path, *ids))
    return str(caught.value)


def docs_section() -> str:
    """The known-regimes section of docs/ds0-rules.md, to the next '## ' heading or EOF."""
    text = DOCS.read_text(encoding="utf-8")
    start = text.index(HEADING + "\n")
    end = text.find("\n## ", start + 1)
    return text[start:] if end == -1 else text[start : end + 1]


def first_two_sentences(text: str) -> str:
    """The text up to the end of its second sentence (a full stop followed by a space)."""
    first = text.index(". ")
    return text[: text.index(". ", first + 2) + 1]


# ---- Loader -----------------------------------------------------------------------


def test_valid_file_loads(tmp_path: Path) -> None:
    """A valid file loads, in file order, with an optional source_record."""
    path = write_file(
        tmp_path,
        [entry(source_record="test-source"), entry(regime="TEST regime B")],
    )
    known = load_known_regimes(path, make_sources(tmp_path, "test-source"))
    assert [row.regime for row in known.regimes] == ["TEST regime A", "TEST regime B"]
    assert [row.source_record for row in known.regimes] == ["test-source", None]


def test_unknown_key_refused(tmp_path: Path) -> None:
    """An unknown key is refused and named."""
    message = refusal(tmp_path, [entry(extra_field="x")])
    assert "regimes.0.extra_field" in message


def test_unknown_status_refused(tmp_path: Path) -> None:
    """A status outside the three values is refused and named."""
    message = refusal(tmp_path, [entry(status="TEST unknown status")])
    assert "regimes.0.status" in message


def test_missing_source_record_refused(tmp_path: Path) -> None:
    """A source_record with no file in sources/ is refused and named."""
    message = refusal(tmp_path, [entry(source_record="test-missing")])
    assert "TEST regime A: source record not found: test-missing" in message


def test_duplicate_regime_refused(tmp_path: Path) -> None:
    """The same regime twice is refused and named."""
    message = refusal(tmp_path, [entry(), entry()])
    assert "duplicate regime: TEST regime A" in message


@pytest.mark.parametrize("field", ["regime", "source", "searches", "note"])
def test_empty_text_refused(tmp_path: Path, field: str) -> None:
    """Each text field refuses an empty or blank text."""
    message = refusal(tmp_path, [entry(**{field: " "})])
    assert f"regimes.0.{field}" in message


def test_every_problem_listed(tmp_path: Path) -> None:
    """One error lists every problem."""
    message = refusal(tmp_path, [entry(source_record="test-missing"), entry()])
    assert "duplicate regime: TEST regime A" in message
    assert "source record not found: test-missing" in message


# ---- The real file ------------------------------------------------------------------


def test_real_file_loads() -> None:
    """The real file holds two rows: the DNI order, then the s. 1532(a)(2) guidance."""
    rows = load_known_regimes(REAL_FILE, REAL_SOURCES).regimes
    assert [row.source_record for row in rows] == [DNI_RECORD_ID, None]
    assert [row.status for row in rows] == [KNOWN_REGIME_STATUSES[1], KNOWN_REGIME_STATUSES[2]]


def test_row_2_note_begins_with_discretionary_limb() -> None:
    """Row 2's Note begins with the first two sentences of the discretionary_limb flag."""
    rule = load_yaml(REMOVE_RULE.read_text(encoding="utf-8"))
    flag = next(f["text"] for f in rule["counsel_flags"] if f["id"] == "discretionary_limb")
    note = load_known_regimes(REAL_FILE, REAL_SOURCES).regimes[1].note
    assert note.startswith(first_two_sentences(flag) + " ")


# ---- Rendering ----------------------------------------------------------------------


def test_render_table(tmp_path: Path) -> None:
    """The table is the columns, the separator and one row per entry, in order."""
    path = write_file(tmp_path, [entry(), entry(regime="TEST regime B")])
    known = load_known_regimes(path, make_sources(tmp_path))
    status = KNOWN_REGIME_STATUSES[0]
    assert render_table(known) == (
        f"{COLUMNS}\n|---|---|---|---|---|\n"
        f"| TEST regime A | {status} | TEST source | TEST searches | TEST note. |\n"
        f"| TEST regime B | {status} | TEST source | TEST searches | TEST note. |\n"
    )


def test_render_section(tmp_path: Path) -> None:
    """The section is the heading, the intro line and the table, with blank lines between."""
    path = write_file(tmp_path, [entry()])
    known = load_known_regimes(path, make_sources(tmp_path))
    assert render_section(known) == f"{HEADING}\n\n{INTRO}\n\n{render_table(known)}"


def test_docs_section_equals_rendering() -> None:
    """The section in docs/ds0-rules.md equals the rendering of the data file."""
    assert docs_section() == render_section(load_known_regimes(REAL_FILE, REAL_SOURCES))


# ---- The DNI source record ----------------------------------------------------------


def test_dni_source_record() -> None:
    """The DNI record loads strictly, has the recorded fields and passes check_sources."""
    data = load_yaml(DNI_RECORD.read_text(encoding="utf-8"))
    assert data["id"] == DNI_RECORD_ID
    assert data["url"] == "https://sam.gov/exclusion/4cdc7322-2053-45e1-9338-74bc5d57e2ec/view"
    assert data["sha256"] == "9225221ee76e45d7370a74c9f66997cf74dc880034bb135f921595f5b3ff4ac4"
    assert data["retrieved"] == date(2026, 12, 9)
    assert data["stored"] is False
    assert data["text_file"] is None
    assert check_record(DNI_RECORD.name, data, REPO, SOURCES_TODAY) == []

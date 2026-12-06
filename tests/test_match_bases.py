"""DS4b-match schema tests: record listed_kind and match_bases, match bases, asset matches,
screening bases_checked, and the derive_facts guard.

Synthetic data only (regime TEST, invented names, the valid-12 fixture graph). The guard
tests use the Product X graph and setting with a synthetic record. No legal result is
computed here.
"""

import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml
from fixed_dates import RECORDS_TODAY
from pydantic import ValidationError

from core.graph import Graph, load_graph
from downstream.excluded_sources import (
    ExcludedSource,
    ExcludedSourceError,
    MatchFile,
    load_excluded_sources,
    load_matches,
)
from downstream.facts import FACT_SPECS, FACT_TABLES, SUPPLIED_FACTS, FactsError, derive_facts
from downstream.settings import load_setting_file

TODAY = date(2026, 11, 28)
TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
FIXTURE_SOURCES = TESTS / "fixtures" / "rules" / "sources"
FIXTURE_GRAPH = TESTS / "fixtures" / "graph" / "valid" / "12-attestations.yaml"
EXAMPLE = REPO / "examples" / "product-x"
DHS_RECORD_ID = "us-dhs-2026-01-named-source"
ENTITY_ID = "test-entity-source"
ASSET_ID = "test-asset-source"


@pytest.fixture(autouse=True)
def _test_regime_table(monkeypatch: pytest.MonkeyPatch) -> None:
    """The synthetic TEST records read the DHS table (D123); production has no TEST entry."""
    monkeypatch.setitem(FACT_TABLES, ("TEST", "entity"), FACT_SPECS)


# ---- Helpers ------------------------------------------------------------------------


def printed_name(name_id: str, text: str) -> dict[str, Any]:
    """A synthetic printed name."""
    return {"id": name_id, "text": text, "extract_heading": "Test entry", "page": "p.1"}


def match_basis(basis: str) -> dict[str, Any]:
    """A synthetic match_bases entry."""
    return {"basis": basis, "extract_heading": "Test entry", "page": "p.1"}


def entity_record_data(**overrides: Any) -> dict[str, Any]:
    """A synthetic entity record declaring successor and documented_alias."""
    record: dict[str, Any] = {
        "id": ENTITY_ID,
        "regime": "TEST",
        "order_source_id": "test-source-1",
        "printed_names": [printed_name("entry_full", "Example Widget Holdings Ltd.")],
        "match_bases": [match_basis("successor"), match_basis("documented_alias")],
        "open_points": ["Synthetic open point."],
        "search_terms": ["widget"],
        "verification": {"status": "verified", "last_verified": TODAY, "verified_by": "user"},
    }
    record.update(overrides)
    return record


def asset_record_data(**overrides: Any) -> dict[str, Any]:
    """A synthetic asset record listing two models."""
    record: dict[str, Any] = {
        "id": ASSET_ID,
        "regime": "TEST",
        "order_source_id": "test-source-1",
        "listed_kind": "asset",
        "printed_names": [
            printed_name("listed_01", "Widget Model One and variants"),
            printed_name("listed_02", "Widget App and variants"),
        ],
        "open_points": ["Synthetic open point."],
        "search_terms": ["widget"],
        "verification": {"status": "verified", "last_verified": TODAY, "verified_by": "user"},
    }
    record.update(overrides)
    return record


def record_error(data: dict[str, Any]) -> str:
    """Validate a record dict, expect ValidationError, and return its message."""
    with pytest.raises(ValidationError) as excinfo:
        ExcludedSource.model_validate(data)
    return str(excinfo.value)


@pytest.fixture(scope="module")
def graph() -> Graph:
    """The synthetic valid-12 graph: software, model, dataset and entity nodes."""
    return load_graph(FIXTURE_GRAPH)


@pytest.fixture(scope="module")
def records() -> tuple[ExcludedSource, ExcludedSource]:
    """The synthetic entity and asset records."""
    return (
        ExcludedSource.model_validate(entity_record_data()),
        ExcludedSource.model_validate(asset_record_data()),
    )


def evidence() -> dict[str, Any]:
    """A synthetic evidence block."""
    return {
        "grade": "documented",
        "source_ref": "synthetic: test registry extract",
        "recorded_by": "user",
        "recorded_on": "2026-11-28",
    }


def make_match(**overrides: Any) -> dict[str, Any]:
    """A synthetic entity match on printed names."""
    match: dict[str, Any] = {
        "id": "m-1",
        "entity": "dev-co-1",
        "excluded_source": ENTITY_ID,
        "printed_names": ["entry_full"],
        "evidence": evidence(),
    }
    match.update(overrides)
    return match


def make_asset_match(**overrides: Any) -> dict[str, Any]:
    """A synthetic asset match from model-1."""
    match: dict[str, Any] = {
        "id": "a-1",
        "node": "model-1",
        "excluded_source": ASSET_ID,
        "printed_names": ["listed_01"],
        "basis": "declared_name",
        "note": "synthetic: the model card declares the listed name",
        "evidence": evidence(),
    }
    match.update(overrides)
    return match


def make_screening(**overrides: Any) -> dict[str, Any]:
    """A synthetic screening of the entity record."""
    screening: dict[str, Any] = {
        "id": "scr-1",
        "excluded_source": ENTITY_ID,
        "evidence": evidence(),
    }
    screening.update(overrides)
    return screening


def write_matches(tmp_path: Path, **sections: list[dict[str, Any]]) -> Path:
    """Write a match file for valid-12 with the given sections (matches defaults to empty)."""
    data: dict[str, Any] = {"graph_id": "valid-12", "matches": []}
    data.update(sections)
    path = tmp_path / "matches.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def match_error(path: Path, graph: Graph, records: tuple[ExcludedSource, ...]) -> str:
    """Load the match file, expect ExcludedSourceError, and return its message."""
    with pytest.raises(ExcludedSourceError) as excinfo:
        load_matches(path, graph, records)
    return str(excinfo.value)


# ---- 1. Records ------------------------------------------------------------------------


def test_listed_kind_defaults_to_entity() -> None:
    """A record without listed_kind is an entity record with no match bases."""
    data = entity_record_data()
    del data["match_bases"]
    record = ExcludedSource.model_validate(data)
    assert record.listed_kind == "entity"
    assert record.match_bases == ()


def test_asset_record_loads_from_folder(tmp_path: Path) -> None:
    """An asset record loads through load_excluded_sources."""
    records_dir = tmp_path / "records"
    records_dir.mkdir()
    sources_dir = tmp_path / "sources"
    shutil.copytree(FIXTURE_SOURCES, sources_dir)
    data = asset_record_data()
    (records_dir / f"{ASSET_ID}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    pack = load_excluded_sources(records_dir, sources_dir, TODAY)
    assert [(r.id, r.listed_kind) for r in pack.records] == [(ASSET_ID, "asset")]


def test_match_bases_on_asset_record_refused() -> None:
    """An asset record may not declare match bases."""
    message = record_error(asset_record_data(match_bases=[match_basis("successor")]))
    assert "match_bases is not allowed on an asset record" in message


def test_unknown_match_basis_refused() -> None:
    """A basis outside successor, documented_affiliate, documented_alias is refused."""
    message = record_error(entity_record_data(match_bases=[match_basis("declared_name")]))
    assert "match_bases.0.basis" in message


def test_unknown_listed_kind_refused() -> None:
    """listed_kind is entity or asset."""
    message = record_error(entity_record_data(listed_kind="dataset"))
    assert "Input should be 'entity' or 'asset'" in message


def test_basis_declared_twice_refused() -> None:
    """No basis may be declared twice."""
    bases = [match_basis("successor"), match_basis("successor")]
    assert "basis successor is declared twice" in record_error(
        entity_record_data(match_bases=bases)
    )


# ---- 2. Matches ------------------------------------------------------------------------


def test_default_basis_is_printed_name_and_product_x_loads() -> None:
    """The Product X match file loads; every match has basis printed_name and no note, there
    are no asset matches, and each screening checks the listed bases (DS4c-2b)."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    pack = load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    )
    result = load_matches(EXAMPLE / "matches.yaml", graph, pack.records)
    assert [(m.basis, m.note) for m in result.matches] == [("printed_name", None)] * 3
    assert result.asset_matches == ()
    assert {s.id: s.bases_checked for s in result.screenings} == {
        "scr-dhs": (),
        "scr-c2a": (),
        "scr-c2b": (),
        "scr-dow-named": ("printed_name", "successor", "documented_affiliate", "documented_alias"),
        "scr-dow-listed": ("printed_name", "successor", "documented_alias"),
        "scr-dow-assets": ("declared_name", "published_hash"),
    }


def test_declared_basis_loads(tmp_path, graph, records) -> None:
    """A match on a basis the record declares loads, with its note."""
    match = make_match(basis="successor", note="synthetic: merger filing names the successor")
    result = load_matches(write_matches(tmp_path, matches=[match]), graph, records)
    assert [(m.basis, m.note) for m in result.matches] == [
        ("successor", "synthetic: merger filing names the successor")
    ]


def test_undeclared_basis_refused(tmp_path, graph, records) -> None:
    """A basis the record does not declare is refused, naming basis and record."""
    match = make_match(basis="documented_affiliate", note="synthetic: affiliate filing")
    path = write_matches(tmp_path, matches=[match])
    assert (
        f"match m-1: basis documented_affiliate is not declared in {ENTITY_ID}'s match_bases"
        in match_error(path, graph, records)
    )


def test_missing_note_refused(tmp_path, graph, records) -> None:
    """A non-default basis needs a note."""
    match = make_match(basis="successor")
    message = match_error(write_matches(tmp_path, matches=[match]), graph, records)
    assert "note is required when basis is successor" in message


@pytest.mark.parametrize("note", ["", "   "])
def test_blank_note_refused(tmp_path, graph, records, note) -> None:
    """A note is non-empty text."""
    match = make_match(basis="successor", note=note)
    message = match_error(write_matches(tmp_path, matches=[match]), graph, records)
    assert "matches.0.note: String should" in message


def test_match_against_asset_record_refused(tmp_path, graph, records) -> None:
    """A Match may not name an asset record."""
    match = make_match(excluded_source=ASSET_ID, printed_names=["listed_01"])
    path = write_matches(tmp_path, matches=[match])
    assert f"match m-1: {ASSET_ID} is an asset record; use asset_matches" in match_error(
        path, graph, records
    )


# ---- 3. Asset matches --------------------------------------------------------------------


@pytest.mark.parametrize("node", ["model-1", "product-1"])
def test_asset_match_on_model_or_software_loads(tmp_path, graph, records, node) -> None:
    """Model and software nodes may be matched to an asset record."""
    path = write_matches(tmp_path, asset_matches=[make_asset_match(node=node)])
    result = load_matches(path, graph, records)
    assert [(a.node, a.basis) for a in result.asset_matches] == [(node, "declared_name")]


@pytest.mark.parametrize(("node", "kind"), [("dev-co-1", "entity"), ("dataset-1", "dataset")])
def test_asset_match_on_entity_or_dataset_refused(tmp_path, graph, records, node, kind) -> None:
    """Entity and dataset nodes are refused."""
    path = write_matches(tmp_path, asset_matches=[make_asset_match(node=node)])
    assert f"asset match a-1: {node} has kind {kind}, not model or software" in match_error(
        path, graph, records
    )


def test_asset_match_node_missing_refused(tmp_path, graph, records) -> None:
    """The node must exist in the graph."""
    path = write_matches(tmp_path, asset_matches=[make_asset_match(node="ghost-model")])
    assert "asset match a-1: node ghost-model does not exist in the graph" in match_error(
        path, graph, records
    )


def test_asset_match_record_not_loaded_refused(tmp_path, graph, records) -> None:
    """The record must be loaded."""
    path = write_matches(tmp_path, asset_matches=[make_asset_match(excluded_source="no-such")])
    assert "asset match a-1: excluded source no-such is not loaded" in match_error(
        path, graph, records
    )


def test_asset_match_on_entity_record_refused(tmp_path, graph, records) -> None:
    """The record must be an asset record."""
    am = make_asset_match(excluded_source=ENTITY_ID, printed_names=["entry_full"])
    path = write_matches(tmp_path, asset_matches=[am])
    assert f"asset match a-1: {ENTITY_ID} is not an asset record" in match_error(
        path, graph, records
    )


def test_asset_match_unknown_printed_name_refused(tmp_path, graph, records) -> None:
    """Each printed name must be in the record."""
    path = write_matches(tmp_path, asset_matches=[make_asset_match(printed_names=["listed_09"])])
    assert f"asset match a-1: printed name listed_09 is not in {ASSET_ID}" in match_error(
        path, graph, records
    )


def test_asset_match_duplicate_printed_name_refused(tmp_path, graph, records) -> None:
    """Printed names within an asset match are unique."""
    am = make_asset_match(printed_names=["listed_01", "listed_01"])
    message = match_error(write_matches(tmp_path, asset_matches=[am]), graph, records)
    assert "asset_matches.0.printed_names" in message
    assert "duplicate printed name: listed_01" in message


@pytest.mark.parametrize("note", [None, "", "  "])
def test_asset_match_note_required(tmp_path, graph, records, note) -> None:
    """An asset match needs a non-empty note."""
    am = make_asset_match()
    if note is None:
        del am["note"]
    else:
        am["note"] = note
    message = match_error(write_matches(tmp_path, asset_matches=[am]), graph, records)
    expected = "Field required" if note is None else "String should"
    assert f"asset_matches.0.note: {expected}" in message


def test_asset_match_basis_must_be_asset_basis(tmp_path, graph, records) -> None:
    """An asset match's basis is declared_name or published_hash."""
    am = make_asset_match(basis="successor")
    message = match_error(write_matches(tmp_path, asset_matches=[am]), graph, records)
    assert "asset_matches.0.basis: Input should be 'declared_name' or 'published_hash'" in message


def test_duplicate_node_record_pair_refused(tmp_path, graph, records) -> None:
    """One asset match per (node, record)."""
    pair = [make_asset_match(), make_asset_match(id="a-2", printed_names=["listed_02"])]
    path = write_matches(tmp_path, asset_matches=pair)
    assert f"duplicate asset match: a-2 repeats a-1 (model-1 -> {ASSET_ID})" in match_error(
        path, graph, records
    )


def test_asset_match_id_equal_to_match_id_refused(tmp_path, graph, records) -> None:
    """Ids are unique across matches and asset matches."""
    path = write_matches(
        tmp_path, matches=[make_match()], asset_matches=[make_asset_match(id="m-1")]
    )
    assert "duplicate asset match id: m-1" in match_error(path, graph, records)


def test_screening_id_equal_to_asset_match_id_refused(tmp_path, graph, records) -> None:
    """Ids are unique across asset matches and screenings."""
    path = write_matches(
        tmp_path, asset_matches=[make_asset_match()], screenings=[make_screening(id="a-1")]
    )
    assert "duplicate id: a-1" in match_error(path, graph, records)


# ---- 4. Screenings ---------------------------------------------------------------------


def test_entity_screening_without_bases_checked_loads(tmp_path, graph, records) -> None:
    """An entity-record screening with no bases_checked loads (printed names only)."""
    result = load_matches(write_matches(tmp_path, screenings=[make_screening()]), graph, records)
    assert [s.bases_checked for s in result.screenings] == [()]


def test_entity_screening_with_declared_bases_loads(tmp_path, graph, records) -> None:
    """printed_name and declared bases may be listed."""
    checked = ["printed_name", "successor", "documented_alias"]
    path = write_matches(tmp_path, screenings=[make_screening(bases_checked=checked)])
    result = load_matches(path, graph, records)
    assert [s.bases_checked for s in result.screenings] == [tuple(checked)]


def test_entity_screening_undeclared_basis_refused(tmp_path, graph, records) -> None:
    """A basis the record does not declare is refused."""
    path = write_matches(
        tmp_path, screenings=[make_screening(bases_checked=["documented_affiliate"])]
    )
    assert (
        f"screening scr-1: basis documented_affiliate is not declared in {ENTITY_ID}'s"
        " match_bases" in match_error(path, graph, records)
    )


def test_screening_duplicate_basis_refused(tmp_path, graph, records) -> None:
    """A basis is listed once in bases_checked."""
    checked = ["printed_name", "printed_name"]
    path = write_matches(tmp_path, screenings=[make_screening(bases_checked=checked)])
    assert "duplicate basis in bases_checked: printed_name" in match_error(path, graph, records)


def test_asset_screening_without_bases_checked_refused(tmp_path, graph, records) -> None:
    """An asset-record screening must list the bases checked."""
    path = write_matches(tmp_path, screenings=[make_screening(excluded_source=ASSET_ID)])
    assert f"screening scr-1: bases_checked is required for asset record {ASSET_ID}" in (
        match_error(path, graph, records)
    )


def test_asset_screening_with_entity_basis_refused(tmp_path, graph, records) -> None:
    """An asset-record screening lists only declared_name and published_hash."""
    screening = make_screening(excluded_source=ASSET_ID, bases_checked=["printed_name"])
    path = write_matches(tmp_path, screenings=[screening])
    assert (
        "screening scr-1: basis printed_name is not an asset basis (declared_name,"
        " published_hash)" in match_error(path, graph, records)
    )


def test_asset_screening_with_asset_bases_loads(tmp_path, graph, records) -> None:
    """An asset-record screening with asset bases loads."""
    checked = ["declared_name", "published_hash"]
    screening = make_screening(excluded_source=ASSET_ID, bases_checked=checked)
    result = load_matches(write_matches(tmp_path, screenings=[screening]), graph, records)
    assert [s.bases_checked for s in result.screenings] == [tuple(checked)]


# ---- 5. Guard in derive_facts ------------------------------------------------------------


def product_x_inputs() -> tuple[Graph, MatchFile, Any]:
    """Product X's graph, match file (DHS record) and setting."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    pack = load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    )
    matches = load_matches(EXAMPLE / "matches.yaml", graph, pack.records)
    setting = load_setting_file(
        EXAMPLE / "setting-agency-it.yaml", graph, date(2026, 11, 29), SUPPLIED_FACTS
    )
    return graph, matches, setting


def facts_error(record: ExcludedSource, matches: MatchFile | None = None) -> FactsError:
    """derive_facts on Product X with record (and matches), expecting FactsError."""
    graph, base_matches, setting = product_x_inputs()
    with pytest.raises(FactsError) as excinfo:
        derive_facts(graph, "product-x", matches or base_matches, record, setting)
    return excinfo.value


def test_guard_refuses_asset_record(records) -> None:
    """An asset record of a regime with no asset table is refused, naming the record."""
    error = facts_error(records[1])
    assert error.problems == (
        f"record {ASSET_ID} (regime TEST, listed_kind asset) has no fact table",
    )


def test_guard_refuses_non_default_basis_match(records) -> None:
    """A match on a basis other than printed_name is refused, naming the record."""
    _, base_matches, _ = product_x_inputs()
    extra = {
        "id": "m-successor",
        "entity": "source-co",
        "excluded_source": ENTITY_ID,
        "printed_names": ["entry_full"],
        "basis": "successor",
        "note": "synthetic: merger filing names the successor",
        "evidence": evidence(),
    }
    data = base_matches.model_dump(mode="json")
    data["matches"].append(extra)
    error = facts_error(records[0], MatchFile.model_validate(data))
    assert error.problems == (
        f"record {ENTITY_ID}: match m-successor has basis successor; the record's fact table"
        " does not read match bases",
    )


def test_guard_allows_product_x() -> None:
    """Product X with the DHS record still derives every fact."""
    graph, matches, setting = product_x_inputs()
    record = next(
        r
        for r in load_excluded_sources(
            REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
        ).records
        if r.id == DHS_RECORD_ID
    )
    assert derive_facts(graph, "product-x", matches, record, setting).facts

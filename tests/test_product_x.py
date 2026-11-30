"""Tests for examples/product-x/graph.yaml: the synthetic Product X graph (D55).

Also examples/product-x/matches.yaml, which links source-co to the DHS excluded-source
record (DS2). These check the facts recorded in the files only. No legal result is
computed here.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import RECORDS_TODAY

from core.graph import Graph, load_graph
from downstream.excluded_sources import MatchFile, load_excluded_sources, load_matches

REPO = Path(__file__).resolve().parent.parent
PRODUCT_X = REPO / "examples" / "product-x" / "graph.yaml"
PRODUCT_X_MATCHES = REPO / "examples" / "product-x" / "matches.yaml"
REAL_RECORDS = REPO / "data" / "excluded-sources"
REAL_SOURCES = REPO / "sources"
DHS_RECORD_ID = "us-dhs-2026-01-named-source"

# Node id -> (kind, form or entity_type, grade). Models have no subtype.
EXPECTED_NODES: dict[str, tuple[str, str | None, str]] = {
    "product-x": ("software", "application", "declared"),
    "vendor-co": ("entity", "organisation", "declared"),
    "component-m": ("model", None, "declared"),
    "base-b": ("model", None, "documented"),
    "base-dev": ("entity", "organisation", "documented"),
    "teacher-t": ("model", None, "documented"),
    "source-co": ("entity", "organisation", "documented"),
    "owner-1": ("entity", "organisation", "documented"),
    "owner-2": ("entity", "individual", "documented"),
}

# Edge id -> (kind, from, to, grade, extra fields).
EXPECTED_EDGES: dict[str, tuple[str, str, str, str, dict[str, Any]]] = {
    "e-provided": ("provided_by", "product-x", "vendor-co", "declared", {}),
    "e-dev-product": ("developed_by", "product-x", "vendor-co", "declared", {}),
    "e-incorporates": ("incorporates", "product-x", "component-m", "documented", {}),
    "e-dev-component": ("developed_by", "component-m", "vendor-co", "declared", {}),
    "e-fine-tune": (
        "derived_from",
        "component-m",
        "base-b",
        "documented",
        {"method": "fine_tune"},
    ),
    "e-dev-base": ("developed_by", "base-b", "base-dev", "documented", {}),
    "e-trained-on-output": (
        "trained_on_output_of",
        "component-m",
        "teacher-t",
        "declared",
        {},
    ),
    "e-dev-teacher": ("developed_by", "teacher-t", "source-co", "documented", {}),
    "e-own-1": (
        "owns",
        "owner-1",
        "vendor-co",
        "documented",
        {"percent": Decimal("60"), "basis": "equity"},
    ),
    "e-own-2": (
        "owns",
        "owner-2",
        "vendor-co",
        "documented",
        {"percent": Decimal("40"), "basis": "equity"},
    ),
}

# Attestation id -> (scope, subject, coverage, grade).
EXPECTED_ATTESTATIONS: dict[str, tuple[str, str, str, str]] = {
    "att-lineage": ("lineage", "product-x", "upstream", "documented"),
    "att-provider": ("providers", "product-x", "upstream", "declared"),
    "att-developers": ("developers", "product-x", "upstream", "documented"),
    "att-controllers-source-co": ("controllers", "source-co", "upstream", "documented"),
    "att-controllers-vendor-co": ("controllers", "vendor-co", "upstream", "declared"),
}

# Evidence blocks added in DS3a are recorded on 2026-11-29 (D73); all others 2026-11-28.
DS3A_IDS = frozenset(
    {"att-developers", "att-controllers-source-co", "att-controllers-vendor-co", "scr-dhs"}
)

EXTRA_EDGE_FIELDS = ("method", "percent", "basis")


@pytest.fixture(scope="module")
def graph() -> Graph:
    """Product X, loaded once for the module."""
    return load_graph(PRODUCT_X)


def test_product_x_validates(graph: Graph) -> None:
    """The file loads and passes every whole-graph check."""
    assert graph.graph_id == "product-x"


def test_nodes_are_exactly_the_listed_ones(graph: Graph) -> None:
    """Nodes match D55 by id, kind, subtype and grade, with none extra or missing."""
    actual = {
        node.id: (
            node.kind,
            getattr(node, "form", None) or getattr(node, "entity_type", None),
            node.evidence.grade.value,
        )
        for node in graph.nodes
    }
    assert len(graph.nodes) == len(actual)
    assert actual == EXPECTED_NODES


def test_edges_are_exactly_the_listed_ones(graph: Graph) -> None:
    """Edges match D55 by id, kind, endpoints, grade and listed fields."""
    actual = {
        edge.id: (
            edge.kind,
            edge.from_,
            edge.to,
            edge.evidence.grade.value,
            {f: getattr(edge, f) for f in EXTRA_EDGE_FIELDS if hasattr(edge, f)},
        )
        for edge in graph.edges
    }
    assert len(graph.edges) == len(actual)
    assert actual == EXPECTED_EDGES


def test_attestations_are_exactly_the_listed_ones(graph: Graph) -> None:
    """Attestations match D73 by id, scope, subject, coverage and grade."""
    actual = {
        att.id: (att.scope, att.subject, att.coverage, att.evidence.grade.value)
        for att in graph.attestations
    }
    assert len(graph.attestations) == len(actual)
    assert actual == EXPECTED_ATTESTATIONS


def test_only_e_dev_teacher_touches_source_co(graph: Graph) -> None:
    """source-co appears on one edge only: teacher-t developed_by source-co."""
    touching = [e.id for e in graph.edges if "source-co" in (e.from_, e.to)]
    assert touching == ["e-dev-teacher"]


def test_teacher_t_only_incoming_edge_is_e_trained_on_output(graph: Graph) -> None:
    """The only edge pointing at teacher-t is the distillation row."""
    incoming = [e.id for e in graph.edges if e.to == "teacher-t"]
    assert incoming == ["e-trained-on-output"]


def test_no_owns_or_controls_edge_touches_source_co(graph: Graph) -> None:
    """No ownership or control link connects source-co to anything."""
    assert not [
        e.id
        for e in graph.edges
        if e.kind in ("owns", "controls") and "source-co" in (e.from_, e.to)
    ]


def test_every_evidence_block_follows_the_example_conventions(graph: Graph) -> None:
    """Every evidence block: recorded_by user, the expected date, synthetic source_ref."""
    for item in (*graph.nodes, *graph.edges, *graph.attestations):
        evidence = item.evidence
        expected_day = date(2026, 11, 29) if item.id in DS3A_IDS else date(2026, 11, 28)
        assert evidence.recorded_by == "user", item.id
        assert evidence.recorded_on == expected_day, item.id
        assert evidence.source_ref.startswith("synthetic: "), item.id


# ---- matches.yaml (DS2) ---------------------------------------------------------


@pytest.fixture(scope="module")
def matches(graph: Graph) -> MatchFile:
    """Product X's match file, loaded against the graph and the real records."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
    return load_matches(PRODUCT_X_MATCHES, graph, records)


def test_matches_has_one_match_source_co_to_dhs_record(matches: MatchFile) -> None:
    """Exactly one match: source-co to the DHS record, on all its printed names, documented."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
    dhs = {r.id: r for r in records}[DHS_RECORD_ID]
    assert matches.graph_id == "product-x"
    assert len(matches.matches) == 1
    match = matches.matches[0]
    assert (match.entity, match.excluded_source) == ("source-co", DHS_RECORD_ID)
    assert match.printed_names == tuple(name.id for name in dhs.printed_names)
    assert match.evidence.grade.value == "documented"


def test_match_evidence_follows_the_example_conventions(matches: MatchFile) -> None:
    """Match and screening evidence: recorded_by user, the expected date, synthetic ref."""
    for item in (*matches.matches, *matches.screenings):
        expected_day = date(2026, 11, 29) if item.id in DS3A_IDS else date(2026, 11, 28)
        assert item.evidence.recorded_by == "user", item.id
        assert item.evidence.recorded_on == expected_day, item.id
        assert item.evidence.source_ref.startswith("synthetic: "), item.id


def test_matches_has_one_screening_against_dhs_record(matches: MatchFile) -> None:
    """Exactly one screening: scr-dhs, against the DHS record, documented (D73)."""
    actual = [(s.id, s.excluded_source, s.evidence.grade.value) for s in matches.screenings]
    assert actual == [("scr-dhs", DHS_RECORD_ID, "documented")]

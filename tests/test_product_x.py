"""Tests for examples/product-x/graph.yaml: the synthetic Product X graph (D55).

Also examples/product-x/matches.yaml, which links source-co to excluded-source records
(DS2, DS4c-2b), and the DS4c-2b setting files. These check the facts recorded in the files
only. No legal result is computed here.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import PRODUCT_X_SETTINGS_TODAY, RECORDS_TODAY

from core.evaluator import TriValue
from core.graph import Graph, load_graph
from core.yaml_strict import load_yaml
from downstream.excluded_sources import MatchFile, load_excluded_sources, load_matches
from downstream.facts import SUPPLIED_FACTS
from downstream.settings import load_setting_file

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
    "att-owners-vendor-co": ("owners", "vendor-co", "upstream", "documented"),
    "att-funders-vendor-co": ("funders", "vendor-co", "upstream", "declared"),
    "att-supporters-vendor-co": ("supporters", "vendor-co", "upstream", "declared"),
    "att-owners-base-dev": ("owners", "base-dev", "upstream", "documented"),
    "att-funders-base-dev": ("funders", "base-dev", "upstream", "declared"),
    "att-supporters-base-dev": ("supporters", "base-dev", "upstream", "declared"),
    "att-controllers-base-dev": ("controllers", "base-dev", "upstream", "documented"),
}

# Evidence blocks added in DS3a are recorded on 2026-11-29 (D73), those added in DS4c-2b on
# 2026-12-05; all others 2026-11-28.
DS3A_IDS = frozenset(
    {"att-developers", "att-controllers-source-co", "att-controllers-vendor-co", "scr-dhs"}
)
DS4C2B_IDS = frozenset(
    {
        "att-owners-vendor-co",
        "att-funders-vendor-co",
        "att-supporters-vendor-co",
        "att-owners-base-dev",
        "att-funders-base-dev",
        "att-supporters-base-dev",
        "att-controllers-base-dev",
        "m-source-co-c2a",
        "m-source-co-dow",
        "scr-c2a",
        "scr-c2b",
        "scr-dow-named",
        "scr-dow-listed",
        "scr-dow-assets",
    }
)


def expected_day(item_id: str) -> date:
    """The recorded_on date for an evidence block, by the milestone that added it."""
    if item_id in DS4C2B_IDS:
        return date(2026, 12, 5)
    if item_id in DS3A_IDS:
        return date(2026, 11, 29)
    return date(2026, 11, 28)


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
        assert evidence.recorded_by == "user", item.id
        assert evidence.recorded_on == expected_day(item.id), item.id
        assert evidence.source_ref.startswith("synthetic: "), item.id


# ---- matches.yaml (DS2) ---------------------------------------------------------


@pytest.fixture(scope="module")
def matches(graph: Graph) -> MatchFile:
    """Product X's match file, loaded against the graph and the real records."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
    return load_matches(PRODUCT_X_MATCHES, graph, records)


# Match id -> (entity, record, printed names, basis, grade).
EXPECTED_MATCHES: dict[str, tuple[str, str, tuple[str, ...], str, str]] = {
    "m-source-co-dhs": (
        "source-co",
        DHS_RECORD_ID,
        ("order_full", "order_short", "notice_full", "notice_short", "footnote_9", "footnote_12"),
        "printed_name",
        "documented",
    ),
    "m-source-co-c2a": (
        "source-co",
        "us-pl-119-60-s1532-c2a",
        ("c2a",),
        "printed_name",
        "documented",
    ),
    "m-source-co-dow": (
        "source-co",
        "us-dow-fascsa-named-source",
        ("record_name", "cross_reference_aka"),
        "printed_name",
        "documented",
    ),
}

# Screening id -> (record, bases_checked, grade).
EXPECTED_SCREENINGS: dict[str, tuple[str, tuple[str, ...], str]] = {
    "scr-dhs": (DHS_RECORD_ID, (), "documented"),
    "scr-c2a": ("us-pl-119-60-s1532-c2a", (), "documented"),
    "scr-c2b": ("us-pl-119-60-s1532-c2b", (), "documented"),
    "scr-dow-named": (
        "us-dow-fascsa-named-source",
        ("printed_name", "successor", "documented_affiliate", "documented_alias"),
        "documented",
    ),
    "scr-dow-listed": (
        "us-dow-fascsa-listed-affiliates",
        ("printed_name", "successor", "documented_alias"),
        "documented",
    ),
    "scr-dow-assets": (
        "us-dow-fascsa-listed-models-apps",
        ("declared_name", "published_hash"),
        "documented",
    ),
}

# Evidence id -> source_ref, for the DS4c-2b matches and screenings (approved texts).
DS4C2B_SOURCE_REFS: dict[str, str] = {
    "m-source-co-c2a": (
        "synthetic: company registry extract matched to the provision's printed name"
    ),
    "m-source-co-dow": (
        "synthetic: company registry extract matched to the record's printed legal names"
    ),
    "scr-c2a": "synthetic: every entity in the graph checked against the record",
    "scr-c2b": "synthetic: every entity in the graph checked against the record",
    "scr-dow-named": "synthetic: every entity in the graph checked against the record",
    "scr-dow-listed": "synthetic: every entity in the graph checked against the record",
    "scr-dow-assets": (
        "synthetic: every model and software node in the graph checked against the record's list"
    ),
}


def test_matches_are_exactly_the_listed_ones(matches: MatchFile) -> None:
    """Matches by id, entity, record, printed names, basis and grade; no asset matches. The
    DHS match cites all the DHS record's printed names."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
    dhs = {r.id: r for r in records}[DHS_RECORD_ID]
    assert matches.graph_id == "product-x"
    actual = {
        m.id: (m.entity, m.excluded_source, m.printed_names, m.basis, m.evidence.grade.value)
        for m in matches.matches
    }
    assert len(matches.matches) == len(actual)
    assert actual == EXPECTED_MATCHES
    assert EXPECTED_MATCHES["m-source-co-dhs"][2] == tuple(n.id for n in dhs.printed_names)
    assert all(m.note is None for m in matches.matches)
    assert matches.asset_matches == ()


def test_match_evidence_follows_the_example_conventions(matches: MatchFile) -> None:
    """Match and screening evidence: recorded_by user, the expected date, synthetic ref."""
    for item in (*matches.matches, *matches.screenings):
        assert item.evidence.recorded_by == "user", item.id
        assert item.evidence.recorded_on == expected_day(item.id), item.id
        assert item.evidence.source_ref.startswith("synthetic: "), item.id


def test_screenings_are_exactly_the_listed_ones(matches: MatchFile) -> None:
    """Screenings by id, record, bases_checked and grade: one per record (D70, D135)."""
    actual = {
        s.id: (s.excluded_source, s.bases_checked, s.evidence.grade.value)
        for s in matches.screenings
    }
    assert len(matches.screenings) == len(actual)
    assert actual == EXPECTED_SCREENINGS


def test_ds4c2b_evidence_texts(graph: Graph, matches: MatchFile) -> None:
    """The DS4c-2b attestations, matches and screenings carry the approved source_ref texts."""
    found = {
        item.id: item.evidence.source_ref
        for item in (*graph.attestations, *matches.matches, *matches.screenings)
        if item.id in DS4C2B_IDS
    }
    assert found == DS4C2B_SOURCE_REFS | DS4C2B_ATTESTATION_REFS


# Attestation id -> source_ref (approved texts).
DS4C2B_ATTESTATION_REFS: dict[str, str] = {
    "att-owners-vendor-co": "synthetic: company registry extract of the shareholders",
    "att-owners-base-dev": "synthetic: company registry extract of the shareholders",
    "att-controllers-base-dev": (
        "synthetic: company registry extract of the controlling shareholders"
    ),
    "att-funders-vendor-co": "synthetic: questionnaire response on funding",
    "att-funders-base-dev": "synthetic: questionnaire response on funding",
    "att-supporters-vendor-co": "synthetic: questionnaire response on support",
    "att-supporters-base-dev": "synthetic: questionnaire response on support",
}


# ---- Setting files (DS4c-2b) ----------------------------------------------------

QUESTIONNAIRE = "synthetic: deployment questionnaire"
CONTRACT_FILE = "synthetic: contract file"

# Setting id -> (TRUE facts, FALSE facts, source_ref of every fact).
EXPECTED_SETTINGS: dict[str, tuple[frozenset[str], frozenset[str], str]] = {
    "civilian": (
        frozenset(
            {
                "context.civilian_agency_it_or_procurement",
                "context.used_to_provide_to_civilian_agencies",
            }
        ),
        frozenset(
            {
                "context.nss_or_sci_system",
                "context.dod_system_or_device",
                "context.dod_contract_performance_use",
                "context.dow_system",
                "context.civilian_nss",
                "context.federal_contract_performance",
            }
        ),
        QUESTIONNAIRE,
    ),
    "dod-system": (
        frozenset({"context.dod_system_or_device", "context.dow_system"}),
        frozenset(
            {
                "context.sci_system",
                "context.civilian_agency_it_or_procurement",
                "context.dod_contract_performance_use",
                "context.federal_contract_performance",
            }
        ),
        QUESTIONNAIRE,
    ),
    "defense-services-contract": (
        frozenset({"context.dod_contract_performance_use", "context.federal_contract_performance"}),
        frozenset(
            {
                "context.dow_system",
                "context.civilian_nss",
                "context.dod_system_or_device",
                "context.civilian_agency_it_or_procurement",
            }
        ),
        CONTRACT_FILE,
    ),
    "civilian-nss": (
        frozenset({"context.civilian_nss", "context.nss_or_sci_system"}),
        frozenset(
            {
                "context.sci_system",
                "context.dod_system_or_device",
                "context.dod_contract_performance_use",
                "context.federal_contract_performance",
            }
        ),
        QUESTIONNAIRE,
    ),
    "defense-sci": (
        frozenset(
            {"context.dod_system_or_device", "context.sci_system", "context.nss_or_sci_system"}
        ),
        frozenset({"context.dod_contract_performance_use", "context.federal_contract_performance"}),
        QUESTIONNAIRE,
    ),
}


def test_setting_files_are_exactly_the_listed_ones() -> None:
    """The example's setting files are agency-it and the five DS4c-2b files."""
    found = sorted(p.stem.removeprefix("setting-") for p in PRODUCT_X.parent.glob("setting-*.yaml"))
    assert found == sorted({"agency-it", *EXPECTED_SETTINGS})


@pytest.mark.parametrize("setting_id", list(EXPECTED_SETTINGS))
def test_ds4c2b_setting_file(graph: Graph, setting_id: str) -> None:
    """Each DS4c-2b setting: id, subject, exactly the listed facts and values, every fact
    declared, recorded by the user on 2026-12-05, with the approved source_ref."""
    true, false, source_ref = EXPECTED_SETTINGS[setting_id]
    path = PRODUCT_X.parent / f"setting-{setting_id}.yaml"
    setting = load_setting_file(path, graph, PRODUCT_X_SETTINGS_TODAY, SUPPLIED_FACTS)
    assert (setting.setting_id, setting.subject) == (setting_id, "product-x")
    values = {name: item.fact.value for name, item in setting.facts.items()}
    assert values == dict.fromkeys(true, TriValue.TRUE) | dict.fromkeys(false, TriValue.FALSE)
    for name, item in setting.facts.items():
        evidence = item.evidence
        assert evidence.grade.value == "declared", name
        assert evidence.source_ref == source_ref, name
        assert evidence.recorded_by == "user", name
        assert evidence.recorded_on == PRODUCT_X_SETTINGS_TODAY, name
    assert load_yaml(path.read_text(encoding="utf-8"))["graph_id"] == "product-x"


# ---- Compute blocks (DS5b-rule) -------------------------------------------------------------


def test_compute_blocks(graph: Graph) -> None:
    """base-b's training compute (3.0e24, parameter_updates, published) and e-fine-tune's
    compute (2.0e22, parameter_updates), each with its own synthetic evidence recorded by the
    user on 2026-11-28; no other node or edge records compute."""
    nodes = {node.id: node for node in graph.nodes}
    training = nodes["base-b"].training_compute  # type: ignore[union-attr]
    assert training is not None
    assert (training.flop, training.measure, training.basis) == (
        Decimal("3000000000000000000000000"),
        "parameter_updates",
        "published",
    )
    edges = {edge.id: edge for edge in graph.edges}
    compute = edges["e-fine-tune"].compute  # type: ignore[union-attr]
    assert compute is not None
    assert (compute.flop, compute.measure) == (
        Decimal("20000000000000000000000"),
        "parameter_updates",
    )
    for evidence in (training.evidence, compute.evidence):
        assert (evidence.grade.value, evidence.recorded_by, evidence.recorded_on) == (
            "documented",
            "user",
            date(2026, 11, 28),
        )
        assert evidence.source_ref.startswith("synthetic: ")
    others = [n.id for n in graph.nodes if getattr(n, "training_compute", None) is not None]
    others += [e.id for e in graph.edges if getattr(e, "compute", None) is not None]
    assert sorted(others) == ["base-b", "e-fine-tune"]

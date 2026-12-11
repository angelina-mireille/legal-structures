"""Tests for src/core/graph.py: the fact graph, its loader and its JSON Schema."""

import json
import typing
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from export_schema import SCHEMA_PATH, build_schema
from pydantic import ValidationError

from core.graph import EDGE_ENDPOINTS, LINEAGE_KINDS, Edge, GraphError, OwnsEdge, load_graph

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "graph"
VALID = sorted((FIXTURES / "valid").glob("*.yaml"))
INVALID = sorted((FIXTURES / "invalid").glob("*.yaml"))

# Each invalid file must fail for its own reason. Fragments come from the fixture
# (a bad value, an id, a field name) or from our own messages, never pydantic's wording.
INVALID_EXPECTED: dict[str, str] = {
    "01-unknown-top-level-field.yaml": "notes",
    "02-node-extra-field.yaml": "nationality",
    "03-unknown-node-kind.yaml": "checkpoint",
    "04-duplicate-id.yaml": "duplicate id: base-1",
    "05-edge-to-missing-node.yaml": "edge e-1: 'to' node base-9 does not exist",
    "06-derived-from-entity.yaml": "edge e-1 (derived_from): from-node dev-co-1 has kind entity",
    "07-derived-from-bad-method.yaml": "'distill'",
    "08-grade-missing.yaml": "a stated fact cannot be graded missing; leave it out instead",
    "09-owns-over-100.yaml": "120",
    "10-derived-from-cycle.yaml": "lineage cycle: model-1 -> model-2 -> model-1",
    "11-provided-by-from-entity.yaml": "edge e-1 (provided_by): from-node dev-co-1 has kind entity",
    "12-attestation-subject-missing.yaml": "attestation att-1: subject product-9 does not exist",
    "13-attestation-subject-entity.yaml": (
        "attestation att-1 (lineage): subject dev-co-1 has kind entity"
    ),
    "14-attestation-duplicate-scope-subject.yaml": (
        "duplicate attestation: att-2 repeats att-1 (lineage on product-1)"
    ),
    "15-attestation-id-repeats-node-id.yaml": "duplicate id: product-1",
}

# A schema property name fails if it contains any of these (D56).
FORBIDDEN_SUBSTRINGS = (
    "name",
    "label",
    "nationality",
    "citizen",
    "ethnic",
    "language",
    "country",
)

EVIDENCE = "{grade: declared, source_ref: s-1, recorded_by: user, recorded_on: 2026-11-01}"

ATTESTATION_PROBLEMS = f"""\
schema_version: 1
graph_id: inline-attestations
nodes:
  - id: product-1
    kind: software
    form: application
    evidence: {EVIDENCE}
  - id: dev-co-1
    kind: entity
    entity_type: organisation
    evidence: {EVIDENCE}
edges: []
attestations:
  - id: att-1
    scope: lineage
    subject: product-9
    coverage: upstream
    evidence: {EVIDENCE}
  - id: att-2
    scope: providers
    subject: dev-co-1
    coverage: upstream
    evidence: {EVIDENCE}
  - id: att-3
    scope: lineage
    subject: product-1
    coverage: direct
    evidence: {EVIDENCE}
  - id: att-4
    scope: lineage
    subject: product-1
    coverage: direct
    evidence: {EVIDENCE}
"""

OWNS_TEMPLATE = """\
schema_version: 1
graph_id: inline-owns
nodes:
  - id: parent-co-1
    kind: entity
    entity_type: organisation
    evidence: {{grade: declared, source_ref: s-1, recorded_by: user, recorded_on: 2026-11-01}}
  - id: dev-co-1
    kind: entity
    entity_type: organisation
    evidence: {{grade: declared, source_ref: s-1, recorded_by: user, recorded_on: 2026-11-01}}
edges:
  - id: e-1
    kind: owns
    from: parent-co-1
    to: dev-co-1
    percent: {percent}
    basis: equity
    evidence: {{grade: declared, source_ref: s-1, recorded_by: user, recorded_on: 2026-11-01}}
"""


def write(tmp_path: Path, text: str, name: str = "graph.yaml") -> Path:
    """Write text to a YAML file in tmp_path and return its path."""
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def property_names(schema: Any) -> set[str]:
    """Collect every key of every "properties" object anywhere in a JSON Schema."""
    found: set[str] = set()
    if isinstance(schema, dict):
        props = schema.get("properties")
        if isinstance(props, dict):
            found.update(props)
        for value in schema.values():
            found |= property_names(value)
    elif isinstance(schema, list):
        for item in schema:
            found |= property_names(item)
    return found


def test_fixture_counts() -> None:
    """There are exactly 12 valid and 15 invalid fixtures, and every invalid one is mapped."""
    assert len(VALID) == 12
    assert {p.name for p in INVALID} == set(INVALID_EXPECTED)


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.name)
def test_valid_fixture_loads(path: Path) -> None:
    """Each valid fixture loads into a Graph."""
    graph = load_graph(path)
    assert graph.nodes


@pytest.mark.parametrize("path", INVALID, ids=lambda p: p.name)
def test_invalid_fixture_fails_for_its_reason(path: Path) -> None:
    """Each invalid fixture raises GraphError carrying its expected fragment."""
    with pytest.raises(GraphError) as excinfo:
        load_graph(path)
    assert INVALID_EXPECTED[path.name] in str(excinfo.value)


def test_attestations_default_to_empty() -> None:
    """A graph file without an attestations list loads with no attestations."""
    graph = load_graph(FIXTURES / "valid" / "01-one-model.yaml")
    assert graph.attestations == ()


def test_attestation_problems_reported_together(tmp_path: Path) -> None:
    """Missing subject, entity subject and a repeated scope/subject come back in one error."""
    with pytest.raises(GraphError) as excinfo:
        load_graph(write(tmp_path, ATTESTATION_PROBLEMS))
    message = str(excinfo.value)
    assert "attestation att-1: subject product-9 does not exist" in message
    assert "attestation att-2 (providers): subject dev-co-1 has kind entity" in message
    assert "duplicate attestation: att-4 repeats att-3 (lineage on product-1)" in message


def test_provided_by_is_not_a_lineage_kind() -> None:
    """provided_by records who supplies a thing, not what it was built from (D49)."""
    assert "provided_by" in EDGE_ENDPOINTS
    assert "provided_by" not in LINEAGE_KINDS


def test_graph_error_keeps_original_cause() -> None:
    """GraphError is raised 'from' the underlying error, so the cause stays attached."""
    with pytest.raises(GraphError) as excinfo:
        load_graph(FIXTURES / "invalid" / "08-grade-missing.yaml")
    assert excinfo.value.__cause__ is not None


def test_missing_file_raises_graph_error(tmp_path: Path) -> None:
    """A file that does not exist raises GraphError, not OSError."""
    with pytest.raises(GraphError):
        load_graph(tmp_path / "absent.yaml")


def test_duplicate_yaml_key_rejected(tmp_path: Path) -> None:
    """A repeated mapping key fails instead of silently keeping the last value."""
    text = "schema_version: 1\ngraph_id: dup-key\ngraph_id: dup-key-again\nnodes: []\nedges: []\n"
    with pytest.raises(GraphError) as excinfo:
        load_graph(write(tmp_path, text))
    assert "graph_id" in str(excinfo.value)


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.name)
def test_round_trip(path: Path, tmp_path: Path) -> None:
    """Load, dump by alias to YAML, load again: the two graphs are equal."""
    first = load_graph(path)
    dumped = yaml.safe_dump(first.model_dump(by_alias=True, mode="json"), sort_keys=False)
    second = load_graph(write(tmp_path, dumped))
    assert second == first


def test_percent_read_exactly_as_written(tmp_path: Path) -> None:
    """A YAML float percent becomes the exact Decimal written, never a rounded float."""
    graph = load_graph(write(tmp_path, OWNS_TEMPLATE.format(percent="50.0000000000000001")))
    edge = graph.edges[0]
    assert isinstance(edge, OwnsEdge)
    assert edge.percent == Decimal("50.0000000000000001")
    assert edge.percent > Decimal("50")


@pytest.mark.parametrize("percent", [".nan", ".inf"])
def test_percent_nan_and_inf_rejected(tmp_path: Path, percent: str) -> None:
    """Not-a-number and infinity are not valid ownership percents."""
    with pytest.raises(GraphError) as excinfo:
        load_graph(write(tmp_path, OWNS_TEMPLATE.format(percent=percent)))
    assert "percent" in str(excinfo.value)


@pytest.mark.parametrize("text", ["inf", "-inf", "NaN"])
def test_percent_refuses_quoted_non_finite_values(tmp_path: Path, text: str) -> None:
    """A quoted value reaches the model as a string, and the percent field refuses it."""
    with pytest.raises(GraphError) as excinfo:
        load_graph(write(tmp_path, OWNS_TEMPLATE.format(percent=f'"{text}"')))
    assert "owns.percent" in str(excinfo.value)
    assert "Input should be a finite number" in str(excinfo.value)


@pytest.mark.parametrize("text", ["inf", "-inf", "NaN"])
def test_percent_refuses_non_finite_decimals(text: str) -> None:
    """The field refuses a non-finite Decimal itself, which no YAML file can give it now."""
    with pytest.raises(ValidationError) as excinfo:
        OwnsEdge.model_validate({"percent": Decimal(text)})
    assert "Input should be a finite number" in str(excinfo.value)


def test_committed_schema_matches_model() -> None:
    """schemas/graph.schema.json is exactly what export_schema produces now."""
    assert SCHEMA_PATH.read_text(encoding="utf-8") == build_schema()


def test_schema_uses_from_and_to() -> None:
    """Edges appear in the JSON Schema with the YAML names "from" and "to"."""
    names = property_names(json.loads(build_schema()))
    assert {"from", "to"} <= names
    assert "from_" not in names


def test_schema_has_no_identity_properties() -> None:
    """No property name in the schema contains a name, label or identity-group term."""
    names = property_names(json.loads(build_schema()))
    offenders = sorted(n for n in names if any(term in n for term in FORBIDDEN_SUBSTRINGS))
    assert offenders == []


def test_edge_endpoints_cover_exactly_the_edge_kinds() -> None:
    """EDGE_ENDPOINTS has one row per edge kind in the Edge union, no more, no fewer."""
    union = typing.get_args(Edge)[0]
    kinds = {
        typing.get_args(member.model_fields["kind"].annotation)[0]
        for member in typing.get_args(union)
    }
    assert set(EDGE_ENDPOINTS) == kinds


# ---- Attestation coverage and scopes (DS3a: D66-D68) ---------------------------------

SCOPES = ("lineage", "developers", "providers", "controllers")
COVERAGES = ("upstream", "direct")

# One node of each kind, so every scope has a valid subject.
SUBJECTS_GRAPH = f"""\
schema_version: 1
graph_id: inline-scopes
nodes:
  - id: product-1
    kind: software
    form: application
    evidence: {EVIDENCE}
  - id: model-1
    kind: model
    evidence: {EVIDENCE}
  - id: dataset-1
    kind: dataset
    evidence: {EVIDENCE}
  - id: dev-co-1
    kind: entity
    entity_type: organisation
    evidence: {EVIDENCE}
edges: []
"""

# A valid subject for each scope.
VALID_SUBJECT = {
    "lineage": "product-1",
    "developers": "model-1",
    "providers": "dataset-1",
    "controllers": "dev-co-1",
}


def attestation(att_id: str, scope: str, subject: str, coverage: str | None = "upstream") -> str:
    """One attestation as YAML list text; coverage None leaves the field out."""
    lines = [f"  - id: {att_id}", f"    scope: {scope}", f"    subject: {subject}"]
    if coverage is not None:
        lines.append(f"    coverage: {coverage}")
    lines.append(f"    evidence: {EVIDENCE}")
    return "\n".join(lines) + "\n"


def graph_with(*attestations: str) -> str:
    """SUBJECTS_GRAPH plus the given attestations."""
    return SUBJECTS_GRAPH + "attestations:\n" + "".join(attestations)


def load_error(tmp_path: Path, text: str) -> str:
    """Load text as a graph, expect GraphError, and return its message."""
    with pytest.raises(GraphError) as excinfo:
        load_graph(write(tmp_path, text))
    return str(excinfo.value)


def test_coverage_missing_refused(tmp_path: Path) -> None:
    """coverage is required: there is no default (D66)."""
    message = load_error(tmp_path, graph_with(attestation("att-1", "lineage", "product-1", None)))
    assert "coverage" in message


def test_coverage_other_value_refused(tmp_path: Path) -> None:
    """coverage is upstream or direct, nothing else."""
    message = load_error(tmp_path, graph_with(attestation("att-1", "lineage", "product-1", "both")))
    assert "coverage" in message
    assert "'both'" in message
    # Only the new schema's error lists the allowed values, so this cannot pass on an
    # unknown-field error.
    assert "'upstream'" in message
    assert "'direct'" in message


@pytest.mark.parametrize("coverage", COVERAGES)
@pytest.mark.parametrize("scope", SCOPES)
def test_each_scope_loads_with_each_coverage(tmp_path: Path, scope: str, coverage: str) -> None:
    """Every scope loads with either coverage value on a valid subject."""
    subject = VALID_SUBJECT[scope]
    graph = load_graph(write(tmp_path, graph_with(attestation("att-1", scope, subject, coverage))))
    att = graph.attestations[0]
    assert (att.scope, att.subject, att.coverage) == (scope, subject, coverage)


def test_provider_and_control_scope_refused(tmp_path: Path) -> None:
    """provider_and_control was removed in DS3a (D67): it is an unknown scope."""
    message = load_error(
        tmp_path, graph_with(attestation("att-1", "provider_and_control", "product-1"))
    )
    assert "scope" in message
    assert "provider_and_control" in message


def test_controllers_on_entity_accepted(tmp_path: Path) -> None:
    """controllers is about an entity (D67, D68)."""
    graph = load_graph(write(tmp_path, graph_with(attestation("att-1", "controllers", "dev-co-1"))))
    assert graph.attestations[0].subject == "dev-co-1"


@pytest.mark.parametrize(("subject", "kind"), [("model-1", "model"), ("product-1", "software")])
def test_controllers_on_non_entity_refused(tmp_path: Path, subject: str, kind: str) -> None:
    """controllers on a model or software node is refused."""
    message = load_error(tmp_path, graph_with(attestation("att-1", "controllers", subject)))
    assert f"attestation att-1 (controllers): subject {subject} has kind {kind}" in message
    assert "allowed: entity" in message


@pytest.mark.parametrize("scope", ["lineage", "developers", "providers"])
def test_non_controllers_scope_on_entity_refused(tmp_path: Path, scope: str) -> None:
    """lineage, developers and providers need a model, dataset or software subject."""
    message = load_error(tmp_path, graph_with(attestation("att-1", scope, "dev-co-1")))
    assert f"attestation att-1 ({scope}): subject dev-co-1 has kind entity" in message
    assert "allowed: dataset, model, software" in message


def test_several_bad_attestation_subjects_in_one_error(tmp_path: Path) -> None:
    """Every subject-kind problem is reported in one GraphError."""
    message = load_error(
        tmp_path,
        graph_with(
            attestation("att-1", "controllers", "model-1"),
            attestation("att-2", "developers", "dev-co-1"),
            attestation("att-3", "providers", "dev-co-1"),
        ),
    )
    assert "attestation att-1 (controllers): subject model-1 has kind model" in message
    assert "attestation att-2 (developers): subject dev-co-1 has kind entity" in message
    assert "attestation att-3 (providers): subject dev-co-1 has kind entity" in message


@pytest.mark.parametrize("scope", SCOPES)
def test_one_attestation_per_scope_and_subject(tmp_path: Path, scope: str) -> None:
    """Two attestations with the same scope and subject are refused, for every scope."""
    subject = VALID_SUBJECT[scope]
    message = load_error(
        tmp_path,
        graph_with(
            attestation("att-1", scope, subject, "upstream"),
            attestation("att-2", scope, subject, "direct"),
        ),
    )
    assert f"duplicate attestation: att-2 repeats att-1 ({scope} on {subject})" in message


# ---- Identity terms across the graph, match and setting schemas (D56, D74) ----------

# (schema, model, property) triples allowed to contain an identity term.
# D62/D63: Match.printed_names refers to the order's own printed text, not an identity
# field. The exemption is keyed to this exact location only.
# AssetMatch.printed_names: holds ids of entries printed in an order's list of models and
# applications (D115), not name text; same basis as Match.printed_names (D62, D63).
IDENTITY_TERM_EXEMPTIONS = frozenset(
    {("match", "Match", "printed_names"), ("match", "AssetMatch", "printed_names")}
)


def schema_property_triples(label: str, schema: Any) -> set[tuple[str, str, str]]:
    """(schema label, model, property) for every property in a JSON Schema.

    model is the $defs key the property sits under, or the root model's title.
    """
    found: set[tuple[str, str, str]] = set()

    def walk(node: Any, model: str) -> None:
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict):
                found.update((label, model, prop) for prop in props)
            for key, value in node.items():
                if key == "$defs" and isinstance(value, dict):
                    for def_name, definition in value.items():
                        walk(definition, def_name)
                else:
                    walk(value, model)
        elif isinstance(node, list):
            for item in node:
                walk(item, model)

    walk(schema, schema.get("title", "<root>"))
    return found


def all_schema_triples() -> set[tuple[str, str, str]]:
    """Property triples of the graph, match-file and setting-file schemas."""
    from core.graph import Graph
    from downstream.excluded_sources import MatchFile
    from downstream.settings import SettingFile

    triples: set[tuple[str, str, str]] = set()
    for label, model in (("graph", Graph), ("match", MatchFile), ("setting", SettingFile)):
        triples |= schema_property_triples(label, model.model_json_schema())
    return triples


def test_graph_match_and_setting_schemas_have_no_identity_properties() -> None:
    """No property in the three schemas contains an identity term, except the exemption."""
    offenders = sorted(
        triple
        for triple in all_schema_triples()
        if any(term in triple[2] for term in FORBIDDEN_SUBSTRINGS)
        and triple not in IDENTITY_TERM_EXEMPTIONS
    )
    assert offenders == []


def test_identity_term_exemptions_are_not_stale() -> None:
    """Each exempted property still exists; otherwise the exemption should be removed."""
    triples = all_schema_triples()
    for exemption in sorted(IDENTITY_TERM_EXEMPTIONS):
        assert exemption in triples, f"identity-term exemption {exemption} is stale; remove it"


# ---- Funds and supports edges, through lists, entity scopes (DS4b-core: D100-D104) ----

# Three entities, one model, one dataset, one software node; edges and attestations appended.
TRACED_NODES = f"""\
schema_version: 1
graph_id: inline-traced
nodes:
  - id: backer-1
    kind: entity
    entity_type: organisation
    evidence: {EVIDENCE}
  - id: backed-1
    kind: entity
    entity_type: organisation
    evidence: {EVIDENCE}
  - id: route-1
    kind: entity
    entity_type: organisation
    evidence: {EVIDENCE}
  - id: route-2
    kind: entity
    entity_type: individual
    evidence: {EVIDENCE}
  - id: model-1
    kind: model
    evidence: {EVIDENCE}
  - id: dataset-1
    kind: dataset
    evidence: {EVIDENCE}
  - id: product-1
    kind: software
    form: application
    evidence: {EVIDENCE}
"""

ENTITY_SCOPES = ("owners", "funders", "supporters")


def traced_edge(
    edge_id: str,
    kind: str,
    src: str = "backer-1",
    dst: str = "backed-1",
    through: list[str] | None = None,
    means: str | None = "synthetic: shared office space",
) -> str:
    """One funds or supports edge as YAML list text; means is written for supports only."""
    lines = [
        f"  - id: {edge_id}",
        f"    kind: {kind}",
        f"    from: {src}",
        f"    to: {dst}",
    ]
    if kind == "supports" and means is not None:
        lines.append(f"    means: {json.dumps(means)}")
    if through is not None:
        lines.append(f"    through: [{', '.join(through)}]")
    lines.append(f"    evidence: {EVIDENCE}")
    return "\n".join(lines) + "\n"


def traced_graph(*edges: str, attestations: tuple[str, ...] = ()) -> str:
    """TRACED_NODES plus the given edges and attestations."""
    text = TRACED_NODES + ("edges:\n" + "".join(edges) if edges else "edges: []\n")
    if attestations:
        text += "attestations:\n" + "".join(attestations)
    return text


@pytest.mark.parametrize("through", [None, ["route-1", "route-2"]])
def test_funds_edge_loads(tmp_path: Path, through: list[str] | None) -> None:
    """A funds edge loads with or without through; through defaults to empty (direct)."""
    graph = load_graph(write(tmp_path, traced_graph(traced_edge("e-1", "funds", through=through))))
    edge = graph.edges[0]
    assert (edge.kind, edge.from_, edge.to) == ("funds", "backer-1", "backed-1")
    assert edge.through == (tuple(through) if through else ())


@pytest.mark.parametrize("through", [None, ["route-1"]])
def test_supports_edge_loads(tmp_path: Path, through: list[str] | None) -> None:
    """A supports edge loads with means, with or without through."""
    graph = load_graph(
        write(tmp_path, traced_graph(traced_edge("e-1", "supports", through=through)))
    )
    edge = graph.edges[0]
    assert (edge.kind, edge.from_, edge.to) == ("supports", "backer-1", "backed-1")
    assert edge.means == "synthetic: shared office space"
    assert edge.through == (tuple(through) if through else ())


@pytest.mark.parametrize("means", [None, "", "   "])
def test_supports_needs_non_empty_means(tmp_path: Path, means: str | None) -> None:
    """supports without means, or with empty or whitespace-only means, is refused."""
    message = load_error(tmp_path, traced_graph(traced_edge("e-1", "supports", means=means)))
    assert "supports.means" in message


@pytest.mark.parametrize("kind", ["funds", "supports"])
@pytest.mark.parametrize(
    ("end", "src", "dst", "bad"),
    [("from", "model-1", "backed-1", "model-1"), ("to", "backer-1", "dataset-1", "dataset-1")],
)
def test_traced_edge_endpoints_must_be_entities(
    tmp_path: Path, kind: str, end: str, src: str, dst: str, bad: str
) -> None:
    """funds and supports run entity -> entity; any other endpoint kind is refused."""
    message = load_error(tmp_path, traced_graph(traced_edge("e-1", kind, src=src, dst=dst)))
    bad_kind = "model" if bad == "model-1" else "dataset"
    assert f"edge e-1 ({kind}): {end}-node {bad} has kind {bad_kind}; allowed: entity" in message


@pytest.mark.parametrize("kind", ["funds", "supports"])
@pytest.mark.parametrize(
    ("through", "expected"),
    [
        (["route-9"], "edge e-1 ({kind}): through id route-9 does not exist"),
        (["model-1"], "edge e-1 ({kind}): through id model-1 has kind model; allowed: entity"),
        (["backer-1"], "edge e-1 ({kind}): through id backer-1 is the edge's from-node"),
        (["backed-1"], "edge e-1 ({kind}): through id backed-1 is the edge's to-node"),
        (["route-1", "route-2", "route-1"], "edge e-1 ({kind}): through id route-1 is repeated"),
    ],
)
def test_through_problems(tmp_path: Path, kind: str, through: list[str], expected: str) -> None:
    """Each through problem has its own error naming the offending id (D102)."""
    message = load_error(tmp_path, traced_graph(traced_edge("e-1", kind, through=through)))
    assert expected.format(kind=kind) in message


@pytest.mark.parametrize("kind", ["funds", "supports"])
@pytest.mark.parametrize("through", [None, ["route-1"]])
def test_exact_duplicate_traced_edge_refused(
    tmp_path: Path, kind: str, through: list[str] | None
) -> None:
    """Two edges with the same kind, from, to and through are refused (D103)."""
    message = load_error(
        tmp_path,
        traced_graph(
            traced_edge("e-1", kind, through=through), traced_edge("e-2", kind, through=through)
        ),
    )
    assert f"duplicate edge: e-2 repeats e-1 ({kind} backer-1 -> backed-1)" in message


@pytest.mark.parametrize("kind", ["funds", "supports"])
def test_traced_edges_differing_by_through_coexist(tmp_path: Path, kind: str) -> None:
    """Same from and to with different through lists, one empty, all load (D103)."""
    graph = load_graph(
        write(
            tmp_path,
            traced_graph(
                traced_edge("e-1", kind),
                traced_edge("e-2", kind, through=["route-1"]),
                traced_edge("e-3", kind, through=["route-1", "route-2"]),
                traced_edge("e-4", kind, through=["route-2", "route-1"]),
            ),
        )
    )
    assert [edge.id for edge in graph.edges] == ["e-1", "e-2", "e-3", "e-4"]


@pytest.mark.parametrize("coverage", COVERAGES)
@pytest.mark.parametrize("scope", ENTITY_SCOPES)
def test_entity_scopes_accepted_on_entity(tmp_path: Path, scope: str, coverage: str) -> None:
    """owners, funders and supporters are about an entity (D104)."""
    graph = load_graph(
        write(
            tmp_path,
            traced_graph(attestations=(attestation("att-1", scope, "backed-1", coverage),)),
        )
    )
    att = graph.attestations[0]
    assert (att.scope, att.subject, att.coverage) == (scope, "backed-1", coverage)


@pytest.mark.parametrize(
    ("subject", "kind"),
    [("model-1", "model"), ("dataset-1", "dataset"), ("product-1", "software")],
)
@pytest.mark.parametrize("scope", ENTITY_SCOPES)
def test_entity_scopes_refused_on_non_entity(
    tmp_path: Path, scope: str, subject: str, kind: str
) -> None:
    """owners, funders and supporters on a model, dataset or software node are refused."""
    message = load_error(
        tmp_path, traced_graph(attestations=(attestation("att-1", scope, subject),))
    )
    assert f"attestation att-1 ({scope}): subject {subject} has kind {kind}" in message
    assert "allowed: entity" in message

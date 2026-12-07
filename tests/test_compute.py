"""Tests for DS5b-base step 2: training-compute fields on model nodes and derived_from edges.

Every graph here is synthetic; the figures are invented test values. Expected Decimals are
written out literally and compared with as_tuple(), so the digits and exponent are exact,
not only the numeric value. Nothing in src/ reads these fields yet (D48).
"""

from decimal import Decimal
from pathlib import Path

import pytest

from core.graph import (
    DerivedFromEdge,
    GraphError,
    ModelNode,
    ModificationCompute,
    TrainingCompute,
    load_graph,
)

FIXTURE_GRAPH = Path(__file__).resolve().parent / "fixtures" / "model_facts" / "graph.yaml"

EVIDENCE = "{grade: declared, source_ref: s-1, recorded_by: user, recorded_on: 2026-11-01}"

# A model with a training_compute block and a model derived from it with a compute block.
# {node_block} and {edge_block} are the lines of each block, already indented.
TEMPLATE = """\
schema_version: 1
graph_id: inline-compute
nodes:
  - id: base-1
    kind: model
{node_block}    evidence: {evidence}
  - id: mod-1
    kind: model
    evidence: {evidence}
edges:
  - id: e-1
    kind: derived_from
    from: mod-1
    to: base-1
    method: fine_tune
{edge_block}    evidence: {evidence}
"""


def node_block(flop: str, extra: str = "", basis: str = "communicated") -> str:
    """A training_compute block with this flop text (and optional extra lines)."""
    return (
        "    training_compute:\n"
        f"      flop: {flop}\n"
        "      measure: cumulative\n"
        f"      basis: {basis}\n"
        f"{extra}"
        f"      evidence: {EVIDENCE}\n"
    )


def edge_block(flop: str, extra: str = "", measure: str = "parameter_updates") -> str:
    """A compute block on the derived_from edge with this flop text."""
    return (
        "    compute:\n"
        f"      flop: {flop}\n"
        f"      measure: {measure}\n"
        f"{extra}"
        f"      evidence: {EVIDENCE}\n"
    )


def write(tmp_path: Path, node: str = "", edge: str = "") -> Path:
    """Write a graph with the given blocks and return its path."""
    path = tmp_path / "graph.yaml"
    text = TEMPLATE.format(node_block=node, edge_block=edge, evidence=EVIDENCE)
    path.write_text(text, encoding="utf-8")
    return path


def base_node(path: Path) -> ModelNode:
    """The base-1 node of a loaded graph."""
    node = next(n for n in load_graph(path).nodes if n.id == "base-1")
    assert isinstance(node, ModelNode)
    return node


def edge(path: Path) -> DerivedFromEdge:
    """The e-1 edge of a loaded graph."""
    found = next(e for e in load_graph(path).edges if e.id == "e-1")
    assert isinstance(found, DerivedFromEdge)
    return found


def load_error(path: Path) -> str:
    """Load path, expect GraphError, return its message."""
    with pytest.raises(GraphError) as excinfo:
        load_graph(path)
    return str(excinfo.value)


# ---- The fixture graph ---------------------------------------------------------------------


def test_fixture_graph_loads_with_both_blocks() -> None:
    """Both blocks load with their own evidence; nodes and edges without them get None."""
    graph = load_graph(FIXTURE_GRAPH)
    nodes = {n.id: n for n in graph.nodes}
    edges = {e.id: e for e in graph.edges}
    comm = nodes["orig-comm"].training_compute
    assert isinstance(comm, TrainingCompute)
    assert comm.flop.as_tuple() == Decimal("3.0e+24").as_tuple()
    assert (comm.measure, comm.basis) == ("cumulative", "communicated")
    assert (comm.evidence.grade, comm.evidence.source_ref) == ("documented", "s-1")
    assert nodes["orig-pub"].training_compute.basis == "published"
    assert nodes["orig-est"].training_compute.basis == "estimated"
    assert nodes["orig-none"].training_compute is None
    mod = edges["e-mod-comm"].compute
    assert isinstance(mod, ModificationCompute)
    assert mod.flop.as_tuple() == Decimal("1.5e+22").as_tuple()
    assert mod.measure == "parameter_updates"
    assert (mod.evidence.grade, mod.evidence.source_ref) == ("verified", "s-4")
    assert edges["e-mod-pub"].compute is None


def test_graph_without_blocks_has_none(tmp_path: Path) -> None:
    """Both fields are optional and default to None."""
    path = write(tmp_path)
    assert base_node(path).training_compute is None
    assert edge(path).compute is None


# ---- Number forms accepted, each with its exact Decimal -------------------------------------

ACCEPTED: list[tuple[str, Decimal]] = [
    ("1e24", Decimal("1e24")),  # unquoted: a string in YAML 1.1
    ("1.0e+24", Decimal("1.0e+24")),  # unquoted: a YAML float, read from its text
    ('"1e24"', Decimal("1e24")),  # quoted string
    ("1000000000000000000000000", Decimal("1000000000000000000000000")),  # YAML integer
    ("3.0e24", Decimal("3.0e24")),  # unquoted: also a string in YAML 1.1
    ("0", Decimal("0")),
]


@pytest.mark.parametrize(("text", "expected"), ACCEPTED)
def test_training_compute_number_forms(tmp_path: Path, text: str, expected: Decimal) -> None:
    """training_compute.flop keeps the exact Decimal of each accepted form."""
    flop = base_node(write(tmp_path, node=node_block(text))).training_compute.flop
    assert isinstance(flop, Decimal)
    assert flop.as_tuple() == expected.as_tuple()


@pytest.mark.parametrize(("text", "expected"), ACCEPTED)
def test_modification_compute_number_forms(tmp_path: Path, text: str, expected: Decimal) -> None:
    """compute.flop on the edge keeps the exact Decimal of each accepted form."""
    flop = edge(write(tmp_path, edge=edge_block(text))).compute.flop
    assert isinstance(flop, Decimal)
    assert flop.as_tuple() == expected.as_tuple()


# ---- Known loader behaviour, pinned (not chosen) ---------------------------------------------
# The YAML 1.1 loader (src/core/yaml_strict.py) reads these unquoted forms as plain integers
# before graph.py sees them, so graph.py cannot refuse them. See D197 and the DS5b-base open
# item on yaml_strict.py. If a core milestone changes the loader, these pins change with it.

YAML_INTEGER_FORMS: list[tuple[str, int]] = [
    ("-0", 0),  # the sign is lost
    ("1_000", 1000),  # underscores
    ("010", 8),  # octal
    ("0x10", 16),  # hexadecimal
    ("0b101", 5),  # binary
    ("1:30", 90),  # base 60
]


@pytest.mark.parametrize(("text", "number"), YAML_INTEGER_FORMS)
@pytest.mark.parametrize("where", ["node", "edge"])
def test_known_loader_integer_forms_pinned(
    tmp_path: Path, text: str, number: int, where: str
) -> None:
    """Pin of known loader behaviour: each unquoted form loads as that integer (D197)."""
    if where == "node":
        flop = base_node(write(tmp_path, node=node_block(text))).training_compute.flop
    else:
        flop = edge(write(tmp_path, edge=edge_block(text))).compute.flop
    assert flop.as_tuple() == Decimal(number).as_tuple()


# ---- Number forms refused --------------------------------------------------------------------

NEGATIVE = ["-1.0e+24", "-1", "-0.0", '"-0"', '"-1e24"', '"-.0"']
NOT_A_NUMBER = [
    ".nan",
    ".inf",
    "-.inf",
    '"NaN"',
    '"Infinity"',
    "true",
    "false",
    '"lots"',
    '"1e24 "',
    '" 1e24"',
    '"1_000"',
    '""',
    "[1]",
    "null",
]


@pytest.mark.parametrize("text", NEGATIVE)
@pytest.mark.parametrize("where", ["node", "edge"])
def test_signed_value_refused(tmp_path: Path, text: str, where: str) -> None:
    """Any value written with a minus sign is refused, zero included."""
    blocks = {"node": node_block(text)} if where == "node" else {"edge": edge_block(text)}
    message = load_error(write(tmp_path, **blocks))
    assert "flop must not be negative" in message


@pytest.mark.parametrize("text", NOT_A_NUMBER)
@pytest.mark.parametrize("where", ["node", "edge"])
def test_other_values_refused(tmp_path: Path, text: str, where: str) -> None:
    """NaN, infinity, booleans, other strings, lists and null are refused."""
    blocks = {"node": node_block(text)} if where == "node" else {"edge": edge_block(text)}
    message = load_error(write(tmp_path, **blocks))
    assert "flop" in message


# ---- Other fields ------------------------------------------------------------------------------


def test_unknown_measure_refused(tmp_path: Path) -> None:
    """measure is parameter_updates or cumulative."""
    message = load_error(write(tmp_path, edge=edge_block("1e22", measure="total")))
    assert "'total'" in message
    assert "'parameter_updates'" in message


def test_unknown_basis_refused(tmp_path: Path) -> None:
    """basis is communicated, published or estimated."""
    message = load_error(write(tmp_path, node=node_block("1e24", basis="rumoured")))
    assert "'rumoured'" in message
    assert "'estimated'" in message


def test_basis_on_modification_compute_refused(tmp_path: Path) -> None:
    """The modifier's own figure has no basis field."""
    message = load_error(write(tmp_path, edge=edge_block("1e22", extra="      basis: published\n")))
    assert "basis" in message


@pytest.mark.parametrize("where", ["node", "edge"])
def test_unit_field_refused(tmp_path: Path, where: str) -> None:
    """The unit is FLOP only; there is no unit field."""
    extra = "      unit: FLOP\n"
    blocks = (
        {"node": node_block("1e24", extra=extra)}
        if where == "node"
        else {"edge": edge_block("1e22", extra=extra)}
    )
    assert "unit" in load_error(write(tmp_path, **blocks))


def test_block_evidence_required(tmp_path: Path) -> None:
    """Each block has its own evidence, separate from the node's or edge's."""
    block = "    training_compute:\n      flop: 1e24\n      measure: cumulative\n"
    block += "      basis: published\n"
    assert "evidence" in load_error(write(tmp_path, node=block))


def test_training_compute_on_edge_refused(tmp_path: Path) -> None:
    """A derived_from edge takes compute, not training_compute."""
    message = load_error(write(tmp_path, edge=node_block("1e24")))
    assert "training_compute" in message

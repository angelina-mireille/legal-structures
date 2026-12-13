"""Fact graph: nodes, edges and evidence, loaded from YAML.

The graph records facts only (what was built from what, who owns or controls whom,
and how well each fact is evidenced). It holds no legal tests, thresholds, readings
or source names; those belong to rules.

Lineage and party edges run from the dependent thing to its source: "B distilled_from T"
is written from: B, to: T. owns, controls, funds and supports edges run from the owner,
controller or backer to the entity owned, controlled or backed (owns D122, controls D77,
funds D100, supports D101).

Attestations are graded statements that part of the record is complete; what they imply
is decided by the graph-to-facts mapping, not here.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Final, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    WithJsonSchema,
    field_validator,
    model_validator,
)

from core.yaml_strict import StrictYAMLError, load_yaml

# Edge kind -> (allowed from-node kinds, allowed to-node kinds).
# Perimeter kinds (D1) are added here as new rows.
EDGE_ENDPOINTS: Final[dict[str, tuple[frozenset[str], frozenset[str]]]] = {
    "derived_from": (frozenset({"model"}), frozenset({"model"})),
    "distilled_from": (frozenset({"model"}), frozenset({"model"})),
    "trained_on_output_of": (frozenset({"model", "dataset"}), frozenset({"model"})),
    "trained_on": (frozenset({"model"}), frozenset({"dataset"})),
    "uses_code_from": (frozenset({"model", "software"}), frozenset({"software"})),
    "developed_with_tool": (
        frozenset({"model", "dataset", "software"}),
        frozenset({"model", "software"}),
    ),
    "incorporates": (frozenset({"software"}), frozenset({"model", "dataset", "software"})),
    "developed_by": (frozenset({"model", "dataset", "software"}), frozenset({"entity"})),
    "provided_by": (frozenset({"model", "dataset", "software"}), frozenset({"entity"})),
    "owns": (frozenset({"entity"}), frozenset({"entity"})),
    "controls": (frozenset({"entity"}), frozenset({"entity"})),
    "funds": (frozenset({"entity"}), frozenset({"entity"})),
    "supports": (frozenset({"entity"}), frozenset({"entity"})),
}

# Edge kinds that must not form a cycle (owns, controls, funds and supports may be circular).
LINEAGE_KINDS: Final[frozenset[str]] = frozenset(
    {"derived_from", "distilled_from", "trained_on_output_of", "trained_on"}
)

# Edge kinds the lineage scope covers, and the edges every upstream walk for the lineage,
# developers and providers scopes follows (D67). Wider than LINEAGE_KINDS, which is only
# the set checked for cycles.
LINEAGE_SCOPE_KINDS: Final[frozenset[str]] = frozenset(
    {
        "derived_from",
        "distilled_from",
        "trained_on_output_of",
        "trained_on",
        "uses_code_from",
        "developed_with_tool",
        "incorporates",
    }
)

# Node kinds a lineage, developers or providers attestation may be about.
ATTESTATION_SUBJECT_KINDS: Final[frozenset[str]] = frozenset({"model", "dataset", "software"})

# Node kinds a controllers, owners, funders or supporters attestation may be about (D68, D104).
CONTROLLERS_SUBJECT_KINDS: Final[frozenset[str]] = frozenset({"entity"})

# Scopes whose subject is an entity (D68, D104); every other scope needs a model, dataset or
# software subject.
ENTITY_SCOPES: Final[frozenset[str]] = frozenset({"controllers", "owners", "funders", "supporters"})

MISSING_GRADE_MESSAGE: Final[str] = "a stated fact cannot be graded missing; leave it out instead"

Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9._-]{0,63}$")]
NonEmptyText = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]

# Filled with the refused value's type name and repr, for example "got int 0" (yaml_date).
PLAIN_DATE_MESSAGE: Final[str] = (
    "a date must be written as YYYY-MM-DD (quoted or not); got {type} {value!r}"
)

# Exactly YYYY-MM-DD in ASCII digits; [0-9] because \d also matches other scripts' digits.
_ISO_DATE: Final[re.Pattern[str]] = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _plain_date(value: Any) -> Any:
    """Pass a date (not a datetime) or an exact YYYY-MM-DD string; refuse anything else.

    pydantic's lax date type reads numbers, numeric strings and midnight datetimes as
    dates (0 is 1970-01-01), so they are refused here. An accepted string is still checked
    by pydantic as a calendar date, so "2026-02-30" keeps pydantic's own message.
    """
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and _ISO_DATE.fullmatch(value):
        return value
    raise ValueError(PLAIN_DATE_MESSAGE.format(type=type(value).__name__, value=value))


# A date field: a YAML date or a quoted YYYY-MM-DD string, nothing else (yaml_date).
PlainDate = Annotated[date, BeforeValidator(_plain_date)]


class GraphError(Exception):
    """Raised for any failure to load or validate a graph file."""


class EvidenceGrade(StrEnum):
    """How well a fact is evidenced. Shared with the evaluator (C3).

    "missing" exists for the evaluator, which reports facts that were never stated.
    A stated node or edge can never carry it.
    """

    DECLARED = "declared"
    DOCUMENTED = "documented"
    VERIFIED = "verified"
    SUSPECTED = "suspected"
    MISSING = "missing"


StatedGrade = Annotated[
    EvidenceGrade,
    WithJsonSchema({"type": "string", "enum": ["declared", "documented", "verified", "suspected"]}),
]


class _Frozen(BaseModel):
    """Base for every graph model: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Evidence(_Frozen):
    """Where a fact comes from and how strong it is."""

    grade: StatedGrade
    source_ref: NonEmptyText
    recorded_by: NonEmptyText  # a role or handle such as "user", never a person's name
    recorded_on: PlainDate

    @field_validator("grade", mode="before")
    @classmethod
    def _reject_missing(cls, value: Any) -> Any:
        """Refuse the "missing" grade on a stated fact."""
        if value == EvidenceGrade.MISSING:
            raise ValueError(MISSING_GRADE_MESSAGE)
        return value


# ---- Training compute (DS5b-base) ---------------------------------------------

# A number written in plain decimal or exponent form: no spaces, underscores or words.
_PLAIN_DECIMAL: Final[re.Pattern[str]] = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")


def _flop_input(value: Any) -> Decimal:
    """Read a FLOP figure as an exact Decimal, or refuse it.

    Accepts a YAML integer, a YAML float (the strict loader gives an exact Decimal) and a
    string in plain decimal or exponent form. Refuses a boolean, any other type or string,
    NaN, infinity, and any value with a minus sign, -0 included.
    """
    if isinstance(value, bool):
        raise ValueError("flop must be a number, not a boolean")
    if isinstance(value, int):
        value = Decimal(value)
    elif isinstance(value, str):
        if not _PLAIN_DECIMAL.fullmatch(value):
            raise ValueError(f"flop must be a number in decimal or exponent form, not {value!r}")
        value = Decimal(value)
    elif not isinstance(value, Decimal):
        raise ValueError(f"flop must be a number, not {type(value).__name__}")
    if value.is_nan() or value.is_infinite():
        raise ValueError("flop must be a finite number")
    if value.is_signed():
        raise ValueError("flop must not be negative")
    return value


Flop = Annotated[Decimal, BeforeValidator(_flop_input)]


class TrainingCompute(_Frozen):
    """The training compute of a model used as the original model, in FLOP.

    measure:
    parameter_updates: "the total amount of compute directly contributing to parameter updates in the model" (Guidelines para 115, first bullet).
    cumulative: "the cumulative amount of compute used to train the model" (Guidelines para 115, second bullet).

    basis:
    communicated: the provider of the original model communicated the figure to the modifier.
    published: the figure is published.
    estimated: an estimate made as Sections A.1 and A.2 of the Annex to the guidelines describe.

    evidence is this figure's own, separate from the node's. The EU mapping reads it (D218).
    """  # noqa: E501

    flop: Flop
    measure: Literal["parameter_updates", "cumulative"]
    basis: Literal["communicated", "published", "estimated"]
    evidence: Evidence


class ModificationCompute(_Frozen):
    """The compute the modifier used in a derived_from modification, in FLOP.

    measure:
    parameter_updates: "the total amount of compute directly contributing to parameter updates in the model" (Guidelines para 115, first bullet).
    cumulative: "the cumulative amount of compute used to train the model" (Guidelines para 115, second bullet).

    There is no basis: the figure is the modifier's own. evidence is this figure's own,
    separate from the edge's. The EU mapping reads it (D218).
    """  # noqa: E501

    flop: Flop
    measure: Literal["parameter_updates", "cumulative"]
    evidence: Evidence


# ---- Nodes ---------------------------------------------------------------


class EntityNode(_Frozen):
    """An organisation or an individual (no name or identity fields)."""

    id: Id
    kind: Literal["entity"]
    entity_type: Literal["organisation", "individual"]
    evidence: Evidence


class ModelNode(_Frozen):
    """An AI model. training_compute is its figure when used as the original model."""

    id: Id
    kind: Literal["model"]
    evidence: Evidence
    training_compute: TrainingCompute | None = None


class DatasetNode(_Frozen):
    """A dataset."""

    id: Id
    kind: Literal["dataset"]
    evidence: Evidence


class SoftwareNode(_Frozen):
    """A software artefact."""

    id: Id
    kind: Literal["software"]
    form: Literal["application", "service", "library", "source_code"]
    evidence: Evidence


Node = Annotated[
    EntityNode | ModelNode | DatasetNode | SoftwareNode,
    Field(discriminator="kind"),
]


# ---- Edges ---------------------------------------------------------------


class _EdgeBase(_Frozen):
    """Fields every edge has. "from" is a Python keyword, so the field is from_."""

    id: Id
    from_: Id = Field(alias="from")
    to: Id
    evidence: Evidence


class DerivedFromEdge(_EdgeBase):
    """A model built from another model by the stated method.

    compute is the modifier's own compute for this modification, if recorded.
    """

    kind: Literal["derived_from"]
    method: Literal["fine_tune", "continued_pretraining", "quantize", "prune", "merge"]
    compute: ModificationCompute | None = None


class DistilledFromEdge(_EdgeBase):
    """A model distilled from a teacher model."""

    kind: Literal["distilled_from"]


class TrainedOnOutputOfEdge(_EdgeBase):
    """A model or dataset built from another model's outputs."""

    kind: Literal["trained_on_output_of"]


class TrainedOnEdge(_EdgeBase):
    """A model trained on a dataset."""

    kind: Literal["trained_on"]


class UsesCodeFromEdge(_EdgeBase):
    """A model or software that uses code from a software artefact."""

    kind: Literal["uses_code_from"]


class DevelopedWithToolEdge(_EdgeBase):
    """Something developed with the help of a model or software tool."""

    kind: Literal["developed_with_tool"]


class IncorporatesEdge(_EdgeBase):
    """Software that contains a model, dataset or other software."""

    kind: Literal["incorporates"]


class DevelopedByEdge(_EdgeBase):
    """A model, dataset or software developed by an entity."""

    kind: Literal["developed_by"]


class ProvidedByEdge(_EdgeBase):
    """A model, dataset or software offered or supplied by an entity."""

    kind: Literal["provided_by"]


class OwnsEdge(_EdgeBase):
    """A direct stake of one entity in another. No aggregation or indirect calculation."""

    kind: Literal["owns"]
    percent: Annotated[Decimal, Field(gt=0, le=100, allow_inf_nan=False)]
    basis: Literal["equity", "voting", "unknown"]


class ControlsEdge(_EdgeBase):
    """One entity controls, or can control, another.

    A controls edge records actual control or the capacity to control; means says which,
    and how.
    """

    kind: Literal["controls"]
    means: NonEmptyText


class FundsEdge(_EdgeBase):
    """One entity funds another: from the backer to the backed, as for controls (D100).

    through is the ordered route of traced funding, as entity ids; empty means direct.
    through ids are not edges and create no edges (D102).
    """

    kind: Literal["funds"]
    through: tuple[Id, ...] = ()


class SupportsEdge(_EdgeBase):
    """One entity supports another: from the backer to the backed (D101).

    means describes the support. through is the ordered route of traced support, as
    entity ids; empty means direct. through ids are not edges and create no edges (D102).
    """

    kind: Literal["supports"]
    means: NonEmptyText
    through: tuple[Id, ...] = ()


Edge = Annotated[
    DerivedFromEdge
    | DistilledFromEdge
    | TrainedOnOutputOfEdge
    | TrainedOnEdge
    | UsesCodeFromEdge
    | DevelopedWithToolEdge
    | IncorporatesEdge
    | DevelopedByEdge
    | ProvidedByEdge
    | OwnsEdge
    | ControlsEdge
    | FundsEdge
    | SupportsEdge,
    Field(discriminator="kind"),
]


# ---- Attestations ----------------------------------------------------------


class Attestation(_Frozen):
    """A graded statement that the graph's record for this scope around the subject is complete.

    coverage (required, no default; D66) says how far the statement reaches:
    - direct: only the subject's own edges of the scope's kinds;
    - upstream: those edges of the subject and of every node upstream of it (for
      controllers: every entity above it, through chains).

    Each scope is an exact set of edge kinds over an exact set of nodes and is never
    widened later; more coverage means a new scope (D67).
    - lineage: the edges of LINEAGE_SCOPE_KINDS out of the subject (direct), or out of the
      subject and every node reached from it over LINEAGE_SCOPE_KINDS edges (upstream).
    - developers: the developed_by edges of the subject (direct), or of the subject and
      every node reached from it over LINEAGE_SCOPE_KINDS edges (upstream).
    - providers: the provided_by edges of the subject (direct), or of the subject and every
      node reached from it over LINEAGE_SCOPE_KINDS edges (upstream).
    - controllers: the controls edges into the subject entity (direct), or into it and every
      entity above it, through chains (upstream). It covers control however it arises,
      including through ownership; owns edges are not read as control.
    - owners: the owns edges into the subject entity (direct), or into it and every entity
      above it, through chains of owns edges (upstream) (D104).
    - funders: the funds edges into the subject entity (direct), or into it and every entity
      above it, through chains of funds edges (upstream) (D104).
    - supporters: the supports edges into the subject entity (direct), or into it and every
      entity above it, through chains of supports edges (upstream) (D104).
    Each of owners, funders and supporters covers exactly one edge kind; through lists are
    not walked and confer no coverage.

    controllers, owners, funders and supporters are about an entity; the other scopes are
    about a model, dataset or software node. An attestation makes nothing FALSE by itself;
    the graph-to-facts mapping (DS3b, D33) decides how it is used.
    """

    id: Id
    scope: Literal[
        "lineage", "developers", "providers", "controllers", "owners", "funders", "supporters"
    ]
    subject: Id
    coverage: Literal["upstream", "direct"]
    evidence: Evidence


# ---- Graph and whole-graph checks ------------------------------------------


class Graph(_Frozen):
    """A whole graph file. Whole-graph checks run on every construction.

    attestations is optional and defaults to empty.
    """

    schema_version: Literal[1]
    graph_id: Id
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    attestations: tuple[Attestation, ...] = ()

    @model_validator(mode="after")
    def _check_graph(self) -> Graph:
        """Run the whole-graph checks and fail with every problem found."""
        problems = (
            _duplicate_ids(self.nodes, self.edges, self.attestations)
            + _endpoint_problems(self.nodes, self.edges)
            + _through_problems(self.nodes, self.edges)
            + _duplicate_edges(self.edges)
            + _lineage_cycles(self.nodes, self.edges)
            + _attestation_problems(self.nodes, self.attestations)
        )
        if problems:
            raise ValueError("\n".join(problems))
        return self


def _duplicate_ids(
    nodes: tuple[Node, ...], edges: tuple[Edge, ...], attestations: tuple[Attestation, ...]
) -> list[str]:
    """Ids must be unique across nodes, edges and attestations together."""
    seen: set[str] = set()
    problems: list[str] = []
    for item in (*nodes, *edges, *attestations):
        if item.id in seen:
            problems.append(f"duplicate id: {item.id}")
        seen.add(item.id)
    return problems


def _endpoint_problems(nodes: tuple[Node, ...], edges: tuple[Edge, ...]) -> list[str]:
    """Each edge's endpoints exist, have allowed kinds, and are not the same node."""
    kind_of = {node.id: node.kind for node in nodes}
    problems: list[str] = []
    for edge in edges:
        allowed_from, allowed_to = EDGE_ENDPOINTS[edge.kind]
        for end, ref, allowed in (("from", edge.from_, allowed_from), ("to", edge.to, allowed_to)):
            if ref not in kind_of:
                problems.append(f"edge {edge.id}: '{end}' node {ref} does not exist")
            elif kind_of[ref] not in allowed:
                problems.append(
                    f"edge {edge.id} ({edge.kind}): {end}-node {ref} has kind {kind_of[ref]};"
                    f" allowed: {', '.join(sorted(allowed))}"
                )
        if edge.from_ == edge.to:
            problems.append(f"edge {edge.id} ({edge.kind}): self-loop on {edge.from_}")
    return problems


def _through_problems(nodes: tuple[Node, ...], edges: tuple[Edge, ...]) -> list[str]:
    """Each through id exists, is an entity, is neither endpoint, and appears once (D102)."""
    kind_of = {node.id: node.kind for node in nodes}
    problems: list[str] = []
    for edge in edges:
        if not isinstance(edge, (FundsEdge, SupportsEdge)):
            continue
        prefix = f"edge {edge.id} ({edge.kind}): through id"
        seen: set[str] = set()
        for ref in edge.through:
            if ref not in kind_of:
                problems.append(f"{prefix} {ref} does not exist")
            elif kind_of[ref] != "entity":
                problems.append(f"{prefix} {ref} has kind {kind_of[ref]}; allowed: entity")
            if ref == edge.from_:
                problems.append(f"{prefix} {ref} is the edge's from-node")
            if ref == edge.to:
                problems.append(f"{prefix} {ref} is the edge's to-node")
            if ref in seen:
                problems.append(f"{prefix} {ref} is repeated")
            seen.add(ref)
    return problems


def _duplicate_edges(edges: tuple[Edge, ...]) -> list[str]:
    """No two edges share kind, from and to; owns edges may differ by basis, and funds and
    supports edges by through (D103)."""
    first_by_key: dict[tuple[str, str, str, str | tuple[str, ...] | None], str] = {}
    problems: list[str] = []
    for edge in edges:
        extra: str | tuple[str, ...] | None = None
        if isinstance(edge, OwnsEdge):
            extra = edge.basis
        elif isinstance(edge, (FundsEdge, SupportsEdge)):
            extra = edge.through
        key = (edge.kind, edge.from_, edge.to, extra)
        if key in first_by_key:
            problems.append(
                f"duplicate edge: {edge.id} repeats {first_by_key[key]}"
                f" ({edge.kind} {edge.from_} -> {edge.to})"
            )
        else:
            first_by_key[key] = edge.id
    return problems


def _lineage_cycles(nodes: tuple[Node, ...], edges: tuple[Edge, ...]) -> list[str]:
    """Find cycles among lineage edges with a depth-first search.

    Self-loops and edges to missing nodes are reported by other checks, so they are
    skipped here. Each cycle is reported as the path of node ids that closes it.
    """
    successors: dict[str, list[str]] = {node.id: [] for node in nodes}
    for edge in edges:
        if (
            edge.kind in LINEAGE_KINDS
            and edge.from_ != edge.to
            and edge.from_ in successors
            and edge.to in successors
        ):
            successors[edge.from_].append(edge.to)

    on_path: list[str] = []
    finished: set[str] = set()
    problems: list[str] = []

    def visit(node_id: str) -> None:
        on_path.append(node_id)
        for nxt in successors[node_id]:
            if nxt in on_path:
                cycle = [*on_path[on_path.index(nxt) :], nxt]
                problems.append("lineage cycle: " + " -> ".join(cycle))
            elif nxt not in finished:
                visit(nxt)
        on_path.pop()
        finished.add(node_id)

    for node_id in successors:
        if node_id not in finished:
            visit(node_id)
    return problems


def _attestation_problems(
    nodes: tuple[Node, ...], attestations: tuple[Attestation, ...]
) -> list[str]:
    """Each subject exists and has a kind its scope allows (D68); no scope/subject repeats."""
    kind_of = {node.id: node.kind for node in nodes}
    first_by_key: dict[tuple[str, str], str] = {}
    problems: list[str] = []
    for att in attestations:
        allowed = (
            CONTROLLERS_SUBJECT_KINDS if att.scope in ENTITY_SCOPES else ATTESTATION_SUBJECT_KINDS
        )
        if att.subject not in kind_of:
            problems.append(f"attestation {att.id}: subject {att.subject} does not exist")
        elif kind_of[att.subject] not in allowed:
            problems.append(
                f"attestation {att.id} ({att.scope}): subject {att.subject} has kind"
                f" {kind_of[att.subject]}; allowed: {', '.join(sorted(allowed))}"
            )
        key = (att.scope, att.subject)
        if key in first_by_key:
            problems.append(
                f"duplicate attestation: {att.id} repeats {first_by_key[key]}"
                f" ({att.scope} on {att.subject})"
            )
        else:
            first_by_key[key] = att.id
    return problems


# ---- Loader ----------------------------------------------------------------


def load_graph(path: str | Path) -> Graph:
    """Load and validate a graph file. Any failure raises GraphError; nothing partial."""
    try:
        text = Path(path).read_text(encoding="utf-8")
        data = load_yaml(text)
        return Graph.model_validate(data)
    except (OSError, UnicodeDecodeError, StrictYAMLError, ValidationError) as err:
        raise GraphError(f"{path}: {err}") from err

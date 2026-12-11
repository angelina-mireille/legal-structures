"""EU mapping (DS5b-rule, DS5c): the EU facts for one model subject.

derive_eu_model_facts reads EU_FACT_SPECS. Each ModelSupplied fact is taken from the loaded
model-facts file unchanged, or is UNKNOWN when the file leaves it out. Each
ComputeComparison fact compares three times the modification's compute, recorded on the
subject's single derived_from edge, with a figure:
- the original model's training compute (the edge's target, the immediate parent);
- HIGH_IMPACT_THRESHOLD; or
- GENERAL_PURPOSE_THRESHOLD.

Comparisons are exact, in Decimal, with no division, and strictly "greater than".
Distillation and training-on-outputs edges are never read.

A DeveloperDistinct fact (DS5c, developer_distinct) compares the developer of the subject
with the developer of the original model, reading developed_by, provided_by and controls
edges and the developers and controllers attestations. Owns edges are never read.

When the model-facts file records that the modification was performed through a service of
the provider of the original model, the derivations of the DeveloperDistinct facts carry the
situational flag provider_service_modification; no value or grade changes (DS6c-fn13).

Fail closed: a comparison is UNKNOWN when there is no single derived_from edge, no
modification figure, or (against the original) no original figure or figures recorded with
different measures. Each UNKNOWN records its reason as a code. The module decides no legal
outcome; the rule does. Pure: no I/O, no clock, inputs never changed. It names no source.
"""

from __future__ import annotations

import decimal
from collections.abc import Iterator, Mapping
from decimal import Decimal
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from core.evaluator import GRADE_RANK, Fact, TriValue
from core.graph import DerivedFromEdge, Edge, Evidence, EvidenceGrade, Graph, ModelNode
from core.rules import CounselFlag
from downstream.facts import (
    EU_FACT_SPECS,
    GENERAL_PURPOSE_THRESHOLD,
    HIGH_IMPACT_THRESHOLD,
    ONE_THIRD_DIVISOR,
    ComputeComparison,
    DeveloperDistinct,
    FactsError,
    FactSpec,
    ModelSupplied,
    _controllers_above,
    _weakest,
    scope_coverage,
)
from downstream.model_facts import LoadedModelFacts, single_derived_from_edge

_SUBJECT_KIND: Final[str] = "model"
_MIN_PRECISION: Final[int] = 28

# Why a fact is UNKNOWN. The first four are for comparisons, checked in this order (the
# first that holds is recorded); not_recorded is for a supplied fact the file leaves out.
# The last four, with no_single_derived_from_edge, are for developer_distinct (DS5c).
EuUnknownReason = Literal[
    "no_single_derived_from_edge",
    "no_modification_compute",
    "no_original_training_compute",
    "measure_mismatch",
    "not_recorded",
    "provided_by_other_entity",
    "no_single_developer",
    "developers_not_fully_recorded",
    "controllers_not_fully_recorded",
]

# How developer_distinct reached FALSE: the two developers are the same entity, or are
# linked by recorded control.
EuLink = Literal["same_entity", "control"]

# Footnote 13 of the guidelines (DS6c-fn13). Situational: on both developer facts, whatever
# their value, when the model-facts file records the provider-service input true.
FLAG_PROVIDER_SERVICE_MODIFICATION: Final = CounselFlag(
    id="provider_service_modification",
    text=(
        "Footnote 13 of the guidelines states that control over the model's weights may be an"
        " important factor in assessing whether the original provider or a downstream actor"
        ' modifies a general-purpose AI model, "for example, in case of fine-tuning via API". It is'
        " recorded that the modification was performed through a service that the provider of the"
        " original model offers. v0 does not assess whether the modification falls within that"
        " example or who controls the model's weights. How the modification was performed does not"
        " affect v0's results. v0 expresses no view on whether the original provider or a"
        " downstream actor modifies the model."
    ),
)

_THRESHOLDS: Final[dict[str, Decimal]] = {
    "high_impact_threshold": HIGH_IMPACT_THRESHOLD.value,
    "general_purpose_threshold": GENERAL_PURPOSE_THRESHOLD.value,
}


class _Frozen(BaseModel):
    """Base for every model here: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class EuDerivation(_Frozen):
    """How one EU fact was reached.

    Comparison: edge_id and original_id (when there is a single derived_from edge), and the
    grade, the weakest of its inputs. Supplied fact: evidence, the file's evidence block.
    developer_distinct: edge_id and original_id as for a comparison; on FALSE, link, and
    for a control link control_edge_ids, the recorded linking chain in walk order from the
    subject's developer to the original model's developer. UNKNOWN: grade None and
    unknown_reason. flag_ids: the situational counsel flags the derivation carries.
    """

    fact: str
    value: TriValue
    grade: EvidenceGrade | None
    edge_id: str | None = None
    original_id: str | None = None
    evidence: Evidence | None = None
    unknown_reason: EuUnknownReason | None = None
    link: EuLink | None = None
    control_edge_ids: tuple[str, ...] = ()
    flag_ids: tuple[str, ...] = ()


class EuFactSet(_Frozen):
    """The EU facts and their derivations."""

    facts: dict[str, Fact]
    derivations: dict[str, EuDerivation]


def exceeds_one_third(modification: Decimal, figure: Decimal) -> bool:
    """Whether modification is greater than a third of figure: 3 * modification > figure.

    Runs in a local context sized to the operands, with Inexact and Rounded trapped, so any
    rounding raises instead of changing the answer. No division is made.
    """
    digits = max(len(modification.as_tuple().digits), len(figure.as_tuple().digits))
    with decimal.localcontext() as ctx:
        ctx.prec = max(_MIN_PRECISION, digits + 2)
        ctx.traps[decimal.Inexact] = True
        ctx.traps[decimal.Rounded] = True
        return ONE_THIRD_DIVISOR.value * modification > figure


def _input_problems(graph: Graph, subject_id: str, model_facts: LoadedModelFacts) -> list[str]:
    """The subject is a model node of the graph, and the model facts are about it."""
    problems: list[str] = []
    kind_of = {node.id: node.kind for node in graph.nodes}
    if subject_id not in kind_of:
        problems.append(f"subject {subject_id} does not exist in the graph")
    elif kind_of[subject_id] != _SUBJECT_KIND:
        problems.append(f"subject {subject_id} has kind {kind_of[subject_id]}, not model")
    if model_facts.subject != subject_id:
        problems.append(
            f"model facts are for {model_facts.subject}, not for the subject {subject_id}"
        )
    return problems


def _supplied(spec: FactSpec, model_facts: LoadedModelFacts) -> EuDerivation:
    """The file's value, grade and evidence, or UNKNOWN (not_recorded)."""
    item = model_facts.facts.get(spec.fact)
    if item is None:
        return EuDerivation(
            fact=spec.fact, value=TriValue.UNKNOWN, grade=None, unknown_reason="not_recorded"
        )
    return EuDerivation(
        fact=spec.fact, value=item.fact.value, grade=item.fact.grade, evidence=item.evidence
    )


def _comparison(
    spec: FactSpec,
    pattern: ComputeComparison,
    edge: DerivedFromEdge | None,
    original: ModelNode | None,
) -> EuDerivation:
    """One compute comparison, or UNKNOWN with the first reason that holds."""
    if edge is None:
        return EuDerivation(
            fact=spec.fact,
            value=TriValue.UNKNOWN,
            grade=None,
            unknown_reason="no_single_derived_from_edge",
        )

    def unknown(reason: EuUnknownReason) -> EuDerivation:
        return EuDerivation(
            fact=spec.fact,
            value=TriValue.UNKNOWN,
            grade=None,
            edge_id=edge.id,
            original_id=edge.to,
            unknown_reason=reason,
        )

    modification = edge.compute
    if modification is None:
        return unknown("no_modification_compute")
    grades = [edge.evidence.grade, modification.evidence.grade]
    if pattern.against == "original":
        figure = None if original is None else original.training_compute
        if figure is None:
            return unknown("no_original_training_compute")
        if figure.measure != modification.measure:
            return unknown("measure_mismatch")
        grades.append(figure.evidence.grade)
        over = exceeds_one_third(modification.flop, figure.flop)
    else:
        over = exceeds_one_third(modification.flop, _THRESHOLDS[pattern.against])
    return EuDerivation(
        fact=spec.fact,
        value=TriValue.TRUE if over else TriValue.FALSE,
        grade=_weakest(grades),
        edge_id=edge.id,
        original_id=edge.to,
    )


def _indexes(
    graph: Graph,
) -> tuple[dict[str, tuple[Edge, ...]], dict[str, tuple[Edge, ...]]]:
    """Out-edges and in-edges by node id."""
    out_edges: dict[str, list[Edge]] = {}
    in_edges: dict[str, list[Edge]] = {}
    for edge in graph.edges:
        out_edges.setdefault(edge.from_, []).append(edge)
        in_edges.setdefault(edge.to, []).append(edge)
    return (
        {node: tuple(edges) for node, edges in out_edges.items()},
        {node: tuple(edges) for node, edges in in_edges.items()},
    )


def _control_closure(entity: str, in_edges: Mapping[str, tuple[Edge, ...]]) -> set[str]:
    """C(x): x plus every entity with a chain of controls edges leading to x. Owns edges are
    never read."""
    return {entity} | _controllers_above(entity, in_edges)


def _control_chains(
    start: str, end: str, out_edges: Mapping[str, tuple[Edge, ...]]
) -> list[tuple[Edge, ...]]:
    """Every simple chain of controls edges from start to end, in stored direction."""
    found: list[tuple[Edge, ...]] = []

    def walk(node: str, edges: tuple[Edge, ...], visited: frozenset[str]) -> None:
        for edge in out_edges.get(node, ()):
            if edge.kind != "controls" or edge.to in visited:
                continue
            if edge.to == end:
                found.append((*edges, edge))
            else:
                walk(edge.to, (*edges, edge), visited | {edge.to})

    if start != end:
        walk(start, (), frozenset({start}))
    return found


def _linking_walks(
    a: str, b: str, out_edges: Mapping[str, tuple[Edge, ...]], entities: list[str]
) -> Iterator[tuple[Edge, ...]]:
    """Simple controls walks from a to b, in walk order: a controls b (the chain a to b), b
    controls a (the chain b to a, reversed), or a third entity X controls both (the edges
    from a up to X, then from X down to b)."""
    yield from _control_chains(a, b, out_edges)
    for chain in _control_chains(b, a, out_edges):
        yield tuple(reversed(chain))
    for third in entities:
        if third in (a, b):
            continue
        for up in _control_chains(third, a, out_edges):
            for down in _control_chains(third, b, out_edges):
                nodes = [a, *(edge.from_ for edge in reversed(up)), *(e.to for e in down)]
                if len(nodes) == len(set(nodes)):
                    yield (*reversed(up), *down)


def _strongest_walk(walks: list[tuple[Edge, ...]]) -> tuple[Edge, ...]:
    """The walk whose weakest edge is strongest; ties: fewest edges, then smallest sorted
    edge ids."""
    return min(
        walks,
        key=lambda w: (
            -GRADE_RANK[_weakest(edge.evidence.grade for edge in w)],
            len(w),
            tuple(sorted(edge.id for edge in w)),
        ),
    )


def developer_distinct(graph: Graph, subject_id: str, spec: FactSpec) -> EuDerivation:
    """A developer_distinct fact for the model subject S (DS5c): spec's pattern must be
    DeveloperDistinct; reads_control says whether recorded control is read.

    O is the target of S's single derived_from edge. The first case that applies decides:
    1. no single derived_from edge: UNKNOWN (no_single_derived_from_edge);
    2. S or O has a provided_by edge to an entity that is not one of its developed_by
       targets: UNKNOWN (provided_by_other_entity), before every case below;
    3. S or O does not have exactly one developed_by edge: UNKNOWN (no_single_developer);
    4. A (S's developer) is B (O's developer): FALSE, link same_entity. With reads_control,
       also C(A) and C(B) sharing an entity: FALSE, link control, and control_edge_ids is
       the recorded chain;
    5. developers attestations cover S and O and, with reads_control, controllers
       attestations cover every entity in C(A) and C(B): TRUE;
    6. otherwise UNKNOWN: developers_not_fully_recorded if the developers coverage fails,
       else controllers_not_fully_recorded (only with reads_control).
    Graded at the weakest of the derived_from edge and the two developed_by edges, with the
    chain's controls edges (FALSE, control) or the strongest covering attestations (TRUE).
    UNKNOWN has grade None. Owns, distilled_from and trained_on_output_of edges are never
    read; without reads_control, neither are controls edges or controllers attestations.
    """
    pattern = spec.pattern
    if not isinstance(pattern, DeveloperDistinct):
        raise FactsError([f"{spec.fact}: pattern {pattern.type} is not developer_distinct"])
    edge = single_derived_from_edge(graph, subject_id)
    if edge is None:
        return EuDerivation(
            fact=spec.fact,
            value=TriValue.UNKNOWN,
            grade=None,
            unknown_reason="no_single_derived_from_edge",
        )
    s, o = subject_id, edge.to

    def result(value: TriValue, grade: EvidenceGrade | None, **fields: object) -> EuDerivation:
        return EuDerivation(
            fact=spec.fact, value=value, grade=grade, edge_id=edge.id, original_id=o, **fields
        )

    out_edges, in_edges = _indexes(graph)

    def party(model: str, kind: str) -> list[Edge]:
        return [e for e in out_edges.get(model, ()) if e.kind == kind]

    developed = {m: party(m, "developed_by") for m in (s, o)}
    for model in (s, o):
        targets = {e.to for e in developed[model]}
        if any(e.to not in targets for e in party(model, "provided_by")):
            return result(TriValue.UNKNOWN, None, unknown_reason="provided_by_other_entity")
    if len(developed[s]) != 1 or len(developed[o]) != 1:
        return result(TriValue.UNKNOWN, None, unknown_reason="no_single_developer")
    a, b = developed[s][0].to, developed[o][0].to
    grades = [edge.evidence.grade, developed[s][0].evidence.grade, developed[o][0].evidence.grade]
    if a == b:
        return result(TriValue.FALSE, _weakest(grades), link="same_entity")
    closure = (
        _control_closure(a, in_edges) | _control_closure(b, in_edges)
        if pattern.reads_control
        else set()
    )
    if pattern.reads_control and _control_closure(a, in_edges) & _control_closure(b, in_edges):
        entities = sorted(n.id for n in graph.nodes if n.kind == "entity")
        walks = list(_linking_walks(a, b, out_edges, entities))
        if not walks:
            raise RuntimeError(f"internal: C({a}) and C({b}) share an entity but no walk found")
        chain = _strongest_walk(walks)
        grades += [e.evidence.grade for e in chain]
        return result(
            TriValue.FALSE,
            _weakest(grades),
            link="control",
            control_edge_ids=tuple(e.id for e in chain),
        )
    coverage = scope_coverage(graph)
    developers = [coverage["developers"].get(m) for m in (s, o)]
    controllers = [coverage["controllers"].get(x) for x in sorted(closure)]
    if any(att is None for att in developers):
        return result(TriValue.UNKNOWN, None, unknown_reason="developers_not_fully_recorded")
    if any(att is None for att in controllers):
        return result(TriValue.UNKNOWN, None, unknown_reason="controllers_not_fully_recorded")
    grades += [att.evidence.grade for att in (*developers, *controllers) if att is not None]
    return result(TriValue.TRUE, _weakest(grades))


def _service_flag_ids(model_facts: LoadedModelFacts) -> tuple[str, ...]:
    """The developer facts' flag ids: provider_service_modification when the provider-service
    input is recorded true; none when it is recorded false or not recorded."""
    entry = model_facts.modification_through_original_model_provider_service
    if entry is None or not entry.value:
        return ()
    return (FLAG_PROVIDER_SERVICE_MODIFICATION.id,)


def derive_eu_model_facts(
    graph: Graph, subject_id: str, model_facts: LoadedModelFacts
) -> EuFactSet:
    """The EU_FACT_SPECS facts for the model subject, with derivations (DS5b-rule, DS5c).

    model_facts is the subject's loaded model-facts file. The original model is the target
    of the subject's single derived_from edge (single_derived_from_edge). The developer
    facts carry the provider-service flag when its input is recorded true. A subject that is
    not a model node of the graph, or model facts about another subject, raise one
    FactsError listing every problem.
    """
    problems = _input_problems(graph, subject_id, model_facts)
    if problems:
        raise FactsError(problems)
    edge = single_derived_from_edge(graph, subject_id)
    original = None
    if edge is not None:
        node = next(n for n in graph.nodes if n.id == edge.to)
        original = node if isinstance(node, ModelNode) else None
    derivations: dict[str, EuDerivation] = {}
    for spec in EU_FACT_SPECS:
        pattern = spec.pattern
        if isinstance(pattern, ModelSupplied):
            derivations[spec.fact] = _supplied(spec, model_facts)
        elif isinstance(pattern, ComputeComparison):
            derivations[spec.fact] = _comparison(spec, pattern, edge, original)
        elif isinstance(pattern, DeveloperDistinct):
            derivations[spec.fact] = developer_distinct(graph, subject_id, spec).model_copy(
                update={"flag_ids": _service_flag_ids(model_facts)}
            )
        else:
            raise FactsError([f"{spec.fact}: pattern {pattern.type} is not an EU pattern"])
    facts = {name: Fact(value=d.value, grade=d.grade) for name, d in derivations.items()}
    return EuFactSet(facts=facts, derivations=derivations)

"""EU mapping (DS5b-rule): the six EU facts for one model subject.

derive_eu_model_facts reads EU_FACT_SPECS. Each ModelSupplied fact is taken from the loaded
model-facts file unchanged, or is UNKNOWN when the file leaves it out. Each
ComputeComparison fact compares three times the modification's compute, recorded on the
subject's single derived_from edge, with a figure:
- the original model's training compute (the edge's target, the immediate parent);
- HIGH_IMPACT_THRESHOLD; or
- GENERAL_PURPOSE_THRESHOLD.

Comparisons are exact, in Decimal, with no division, and strictly "greater than".
Distillation and training-on-outputs edges are never read.

Fail closed: a comparison is UNKNOWN when there is no single derived_from edge, no
modification figure, or (against the original) no original figure or figures recorded with
different measures. Each UNKNOWN records its reason as a code. The module decides no legal
outcome; the rule does. Pure: no I/O, no clock, inputs never changed. It names no source.
"""

from __future__ import annotations

import decimal
from decimal import Decimal
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from core.evaluator import Fact, TriValue
from core.graph import DerivedFromEdge, Evidence, EvidenceGrade, Graph, ModelNode
from downstream.facts import (
    EU_FACT_SPECS,
    GENERAL_PURPOSE_THRESHOLD,
    HIGH_IMPACT_THRESHOLD,
    ONE_THIRD_DIVISOR,
    ComputeComparison,
    FactsError,
    FactSpec,
    ModelSupplied,
    _weakest,
)
from downstream.model_facts import LoadedModelFacts, single_derived_from_edge

_SUBJECT_KIND: Final[str] = "model"
_MIN_PRECISION: Final[int] = 28

# Why a fact is UNKNOWN. The first four are for comparisons, checked in this order (the
# first that holds is recorded); not_recorded is for a supplied fact the file leaves out.
EuUnknownReason = Literal[
    "no_single_derived_from_edge",
    "no_modification_compute",
    "no_original_training_compute",
    "measure_mismatch",
    "not_recorded",
]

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
    UNKNOWN: grade None and unknown_reason.
    """

    fact: str
    value: TriValue
    grade: EvidenceGrade | None
    edge_id: str | None = None
    original_id: str | None = None
    evidence: Evidence | None = None
    unknown_reason: EuUnknownReason | None = None


class EuFactSet(_Frozen):
    """The six EU facts and their derivations."""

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


def derive_eu_model_facts(
    graph: Graph, subject_id: str, model_facts: LoadedModelFacts
) -> EuFactSet:
    """The six EU facts for the model subject, with derivations (DS5b-rule).

    model_facts is the subject's loaded model-facts file. The original model is the target
    of the subject's single derived_from edge (single_derived_from_edge). A subject that is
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
        else:
            raise FactsError([f"{spec.fact}: pattern {pattern.type} is not an EU pattern"])
    facts = {name: Fact(value=d.value, grade=d.grade) for name, d in derivations.items()}
    return EuFactSet(facts=facts, derivations=derivations)

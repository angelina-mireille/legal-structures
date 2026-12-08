"""Outcomes: one of five labels for a rule, computed from C3a evaluations.

APPLIES, DOES_NOT_APPLY, CONDITIONAL, INSUFFICIENT_FACTS and UNSETTLED, following the
C3b decisions (docs/decisions.md). Every outcome comes from re-running the C3a
evaluator, never from guessing: relevance (D1) enumerates hypothetical verified facts,
and decisive facts (D2) remove one fact at a time.

DS4c-0 (D144-D146): where each unknown fact names one leaf of the rule's formula,
relevance uses an exact shortcut instead of the truth table. Past the truth table's
cap, an assessment lists every unknown fact and is marked relevance_capped, instead of
raising; only the public relevant_facts() still raises.

Exemptions (unless) are not applied here; their ids are carried as exemptions_pending
for C3c. Pure: no I/O, no logging, no clock, and inputs are never changed.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, ConfigDict, model_validator

from core.evaluator import (
    _HYPOTHETICAL,
    GRADE_RANK,
    MAX_RELEVANCE_FACTS,  # truth-table cap, shared with the exact rule value (D204-)
    Fact,
    LeafReason,
    LeafResult,
    RuleEvaluation,
    TriggerExpr,
    TriValue,
    _children,
    _eval_leaf,
    _qualifies,
    evaluate_rule,
)
from core.graph import EvidenceGrade
from core.rules import AllExpr, FactExpr, NotExpr, Rule, RulePack

Evaluate = Callable[[Mapping[str, Fact]], RuleEvaluation]


class OutcomeError(Exception):
    """Raised when an outcome cannot be computed safely (for example, the relevance cap)."""


class Outcome(StrEnum):
    """The five outcomes."""

    APPLIES = "applies"
    DOES_NOT_APPLY = "does_not_apply"
    CONDITIONAL = "conditional"
    INSUFFICIENT_FACTS = "insufficient_facts"
    UNSETTLED = "unsettled"


class Reason(StrEnum):
    """Why a rule does not apply."""

    TEST_NOT_MET = "test_not_met"
    NOT_BOUND = "not_bound"
    EXEMPT = "exempt"  # C3c layer only (core.results); a RuleOutcome rejects it


class Direction(StrEnum):
    """Which way a CONDITIONAL result goes if its suspected facts are confirmed."""

    APPLIES_IF_CONFIRMED = "applies_if_confirmed"
    DOES_NOT_APPLY_IF_CONFIRMED = "does_not_apply_if_confirmed"


class QuestionKind(StrEnum):
    """What an INSUFFICIENT_FACTS question asks for."""

    MISSING = "missing"
    NEEDS_STRONGER_EVIDENCE = "needs_stronger_evidence"


class UnsettledBasis(StrEnum):
    """The shape of an UNSETTLED rule's interpretation results (D238)."""

    DECIDED_DIFFER = "decided_differ"
    PARTLY_OPEN = "partly_open"
    ALL_OPEN = "all_open"


_DEFINITE: Final[frozenset[Outcome]] = frozenset(
    {Outcome.APPLIES, Outcome.DOES_NOT_APPLY, Outcome.CONDITIONAL}
)

_DECIDED: Final[frozenset[Outcome]] = frozenset({Outcome.APPLIES, Outcome.DOES_NOT_APPLY})

_CAPPABLE: Final[frozenset[Outcome]] = frozenset({Outcome.INSUFFICIENT_FACTS, Outcome.CONDITIONAL})


class _Frozen(BaseModel):
    """Base for every outcome model: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


# ---- Models ---------------------------------------------------------------------------


class Question(_Frozen):
    """One fact the user must supply (MISSING) or support better (NEEDS_STRONGER_EVIDENCE)."""

    fact: str
    kind: QuestionKind
    current_grade: EvidenceGrade | None
    required_grade: EvidenceGrade | None

    @model_validator(mode="after")
    def _grades_match_kind(self) -> Question:
        """MISSING has no grades; NEEDS_STRONGER_EVIDENCE has current below required."""
        if self.kind == QuestionKind.MISSING:
            if self.current_grade is not None or self.required_grade is not None:
                raise ValueError("a MISSING question has no grades")
            return self
        current, required = self.current_grade, self.required_grade
        if current not in GRADE_RANK or required not in GRADE_RANK:
            raise ValueError("NEEDS_STRONGER_EVIDENCE needs a stated current and required grade")
        if GRADE_RANK[current] >= GRADE_RANK[required]:
            raise ValueError("current_grade must be below required_grade")
        return self


def _check_sorted(label: str, items: Iterable[str]) -> None:
    """Refuse a tuple that is not sorted or has repeats."""
    values = list(items)
    if values != sorted(set(values)):
        raise ValueError(f"{label} must be sorted with no repeats")


def _check_details(
    outcome: Outcome,
    reason: Reason | None,
    direction: Direction | None,
    decisive: tuple[str, ...],
    confirm: tuple[str, ...],
    questions: tuple[Question, ...],
    capped: bool = False,
    cappable: frozenset[Outcome] = _CAPPABLE,
) -> None:
    """The "only for" constraints shared by rule and interpretation outcomes."""
    if capped and outcome not in cappable:
        names = ", ".join(sorted(o.name for o in cappable))
        raise ValueError(f"relevance_capped only for {names}")
    if (reason is not None) != (outcome == Outcome.DOES_NOT_APPLY):
        raise ValueError("reason is set exactly when the outcome is DOES_NOT_APPLY")
    if (direction is not None) != (outcome == Outcome.CONDITIONAL):
        raise ValueError("direction is set exactly when the outcome is CONDITIONAL")
    if decisive and outcome not in _DEFINITE:
        raise ValueError("decisive_facts only for APPLIES, DOES_NOT_APPLY or CONDITIONAL")
    if confirm and outcome != Outcome.CONDITIONAL:
        raise ValueError("facts_to_confirm only for CONDITIONAL")
    if questions and outcome != Outcome.INSUFFICIENT_FACTS:
        raise ValueError("questions only for INSUFFICIENT_FACTS")
    _check_sorted("decisive_facts", decisive)
    _check_sorted("facts_to_confirm", confirm)
    _check_sorted("questions", (q.fact for q in questions))


class InterpretationOutcome(_Frozen):
    """The D3 outcome of one reading of a rule with interpretations."""

    interpretation_id: str
    outcome: Outcome
    reason: Reason | None
    direction: Direction | None
    decisive_facts: tuple[str, ...]
    facts_to_confirm: tuple[str, ...]
    questions: tuple[Question, ...]
    evaluation: RuleEvaluation
    relevance_capped: bool = False

    @model_validator(mode="after")
    def _check(self) -> InterpretationOutcome:
        """Apply the shared constraints; a single reading is never UNSETTLED."""
        if self.outcome == Outcome.UNSETTLED:
            raise ValueError("a single reading cannot be UNSETTLED")
        _check_details(
            self.outcome,
            self.reason,
            self.direction,
            self.decisive_facts,
            self.facts_to_confirm,
            self.questions,
            self.relevance_capped,
        )
        return self


class RuleOutcome(_Frozen):
    """A rule's outcome, with what decided it or what is needed to decide it."""

    rule_id: str
    outcome: Outcome
    reason: Reason | None = None
    direction: Direction | None = None
    binding_unresolved: bool = False
    decisive_facts: tuple[str, ...] = ()
    facts_to_confirm: tuple[str, ...] = ()
    questions: tuple[Question, ...] = ()
    interpretations: tuple[InterpretationOutcome, ...] = ()
    readings_agree: bool | None = None
    exemptions_pending: tuple[str, ...] = ()
    evaluation: RuleEvaluation | None = None
    relevance_capped: bool = False

    @model_validator(mode="after")
    def _check(self) -> RuleOutcome:
        """Shared constraints, binding_unresolved (S2), readings, evaluation and sorting.

        relevance_capped (D146): only for an open outcome, and for a rule with readings,
        True exactly when any reading is capped.
        """
        if self.reason == Reason.EXEMPT:
            raise ValueError("reason EXEMPT exists only at the C3c layer (core.results)")
        _check_details(
            self.outcome,
            self.reason,
            self.direction,
            self.decisive_facts,
            self.facts_to_confirm,
            self.questions,
            self.relevance_capped,
            _CAPPABLE | {Outcome.UNSETTLED},
        )
        if self.interpretations and self.relevance_capped != any(
            item.relevance_capped for item in self.interpretations
        ):
            raise ValueError("relevance_capped must be True exactly when any reading is capped")
        if self.binding_unresolved and not (
            self.outcome == Outcome.DOES_NOT_APPLY and self.reason == Reason.TEST_NOT_MET
        ):
            raise ValueError("binding_unresolved only with DOES_NOT_APPLY / TEST_NOT_MET")
        if self.interpretations:
            if self.readings_agree is None or self.evaluation is not None:
                raise ValueError("a rule with interpretations has readings_agree and no evaluation")
        elif self.readings_agree is not None or self.evaluation is None:
            raise ValueError("a single-trigger rule has an evaluation and no readings_agree")
        if (self.outcome == Outcome.UNSETTLED) != (self.readings_agree is False):
            raise ValueError("the outcome is UNSETTLED exactly when the readings disagree")
        _check_sorted("interpretations", (i.interpretation_id for i in self.interpretations))
        _check_sorted("exemptions_pending", self.exemptions_pending)
        return self


# ---- Trace helpers --------------------------------------------------------------------


def _trace_leaves(evaluation: RuleEvaluation) -> tuple[LeafResult, ...]:
    """Every leaf of the evaluation: binding levels first, then the trigger."""
    leaves = _trace_leaves(evaluation.binding) if evaluation.binding is not None else ()
    trigger = evaluation.trigger.leaves if evaluation.trigger is not None else ()
    return (*leaves, *trigger)


def _unknown_facts(evaluation: RuleEvaluation) -> tuple[str, ...]:
    """The distinct facts that any leaf reads as UNKNOWN, sorted (S4)."""
    return tuple(sorted({x.fact for x in _trace_leaves(evaluation) if x.value is TriValue.UNKNOWN}))


def _referenced_facts(evaluation: RuleEvaluation) -> tuple[str, ...]:
    """The distinct facts named by any evaluated leaf, sorted."""
    return tuple(sorted({leaf.fact for leaf in _trace_leaves(evaluation)}))


def _without(facts: Mapping[str, Fact], names: Iterable[str]) -> dict[str, Fact]:
    """A new mapping without the named facts; the input is not changed."""
    drop = set(names)
    return {name: item for name, item in facts.items() if name not in drop}


def _evaluator(rule_id: str, pack: RulePack, interpretation_id: str | None) -> Evaluate:
    """A function evaluating one rule (or one reading of it) against a facts mapping."""

    def evaluate(facts: Mapping[str, Fact]) -> RuleEvaluation:
        return evaluate_rule(rule_id, pack, facts, interpretation_id)

    return evaluate


# ---- D144 the rule's formula ----------------------------------------------------------


def _top_trigger(rule: Rule, interpretation_id: str | None) -> TriggerExpr:
    """The rule's trigger, or the named reading's trigger (the evaluator has checked both)."""
    if interpretation_id is None:
        if rule.trigger is None:
            raise OutcomeError(f"{rule.id}: has interpretations instead of a trigger")
        return rule.trigger
    for item in rule.interpretations or ():
        if item.id == interpretation_id:
            return item.trigger
    raise OutcomeError(f"{rule.id}: has no interpretation {interpretation_id!r}")


def _formula(rule_id: str, pack: RulePack, interpretation_id: str | None) -> AllExpr:
    """AND of the top trigger and each binding rule's own trigger, from the pack (D144).

    A rule's value is AND(binding value, trigger value), recursively (C3a D3); AND is
    associative, so the chain is one flat AND. Called only after the evaluator has
    accepted the rule, so ids exist and the chain has no cycle.
    """
    by_id = {rule.id: rule for rule in pack.rules}
    rule = by_id[rule_id]
    parts = [_top_trigger(rule, interpretation_id)]
    ref = rule.binding
    while ref is not None:
        parts.append(_top_trigger(by_id[ref], None))
        ref = by_id[ref].binding
    return AllExpr(all=tuple(parts))


# ---- D144 the exact shortcut ------------------------------------------------------------

_Can = tuple[bool, bool]  # (can be TRUE, can be FALSE)


def _can(expr: TriggerExpr, facts: Mapping[str, Fact], free: frozenset[str]) -> _Can:
    """Whether expr can be TRUE and can be FALSE when the free facts' leaves vary.

    Other leaves keep their C3a value. A leaf reading UNKNOWN whose fact is not free is
    treated as free: that happens only in a trigger the evaluator skipped because a
    binding is FALSE, and there the FALSE binding already makes nothing relevant.
    """
    if isinstance(expr, FactExpr):
        if expr.fact in free:
            return True, True
        value = _eval_leaf(expr, facts).value
        return value is not TriValue.FALSE, value is not TriValue.TRUE
    if isinstance(expr, NotExpr):
        can_true, can_false = _can(expr.not_, facts, free)
        return can_false, can_true
    pairs = [_can(child, facts, free) for child in _children(expr)]
    if isinstance(expr, AllExpr):
        return all(t for t, _ in pairs), any(f for _, f in pairs)
    return any(t for t, _ in pairs), all(f for _, f in pairs)


def _open_leaves(
    expr: TriggerExpr, facts: Mapping[str, Fact], free: frozenset[str]
) -> Iterator[str]:
    """Free facts whose leaf can reach the top: every AND sibling can be TRUE and every
    OR sibling can be FALSE on the way up (NOT passes through)."""
    if isinstance(expr, FactExpr):
        if expr.fact in free:
            yield expr.fact
        return
    if isinstance(expr, NotExpr):
        yield from _open_leaves(expr.not_, facts, free)
        return
    children = _children(expr)
    pairs = [_can(child, facts, free) for child in children]
    side = 0 if isinstance(expr, AllExpr) else 1  # AND needs TRUE siblings, OR FALSE ones
    for i, child in enumerate(children):
        if all(pair[side] for j, pair in enumerate(pairs) if j != i):
            yield from _open_leaves(child, facts, free)


def _shortcut(
    formula: TriggerExpr, facts: Mapping[str, Fact], unknowns: tuple[str, ...]
) -> tuple[str, ...]:
    """D144: the relevant unknown facts when each names one leaf, sorted; equals D1."""
    return tuple(sorted(set(_open_leaves(formula, facts, frozenset(unknowns)))))


# ---- D1 relevance and D2 decisive facts ------------------------------------------------


def _truth_table(
    evaluate: Evaluate, facts: Mapping[str, Fact], unknowns: tuple[str, ...]
) -> dict[tuple[bool, ...], TriValue]:
    """The rule value for every TRUE/FALSE assignment of the unknown facts, at grade verified.

    Each hypothetical fact replaces the supplied one in every leaf (S4). More than
    MAX_RELEVANCE_FACTS unknowns raises OutcomeError (fail closed).
    """
    if len(unknowns) > MAX_RELEVANCE_FACTS:
        raise OutcomeError(
            f"relevance needs {len(unknowns)} distinct unknown facts;"
            f" the maximum is {MAX_RELEVANCE_FACTS}"
        )
    table: dict[tuple[bool, ...], TriValue] = {}
    for bits in itertools.product((False, True), repeat=len(unknowns)):
        hypothetical = {name: _HYPOTHETICAL[bit] for name, bit in zip(unknowns, bits, strict=True)}
        table[bits] = evaluate({**facts, **hypothetical}).value
    return table


def _relevant(
    evaluate: Evaluate, facts: Mapping[str, Fact], unknowns: tuple[str, ...]
) -> tuple[str, ...]:
    """D1: the unknowns whose TRUE and FALSE give different values under some assignment."""
    table = _truth_table(evaluate, facts, unknowns)
    found = []
    for i, name in enumerate(unknowns):
        for bits, value in table.items():
            if not bits[i] and table[(*bits[:i], True, *bits[i + 1 :])] is not value:
                found.append(name)
                break
    return tuple(found)


def _decisive(
    evaluate: Evaluate, facts: Mapping[str, Fact], evaluation: RuleEvaluation
) -> tuple[str, ...]:
    """D2: for a TRUE or FALSE value, the supplied facts whose removal changes it."""
    if evaluation.value is TriValue.UNKNOWN:
        return ()
    return tuple(
        name
        for name in _referenced_facts(evaluation)
        if name in facts and evaluate(_without(facts, (name,))).value is not evaluation.value
    )


@dataclass(frozen=True)
class _Reading:
    """One rule, or one reading of it, in a pack: evaluated and turned into a formula."""

    rule_id: str
    pack: RulePack
    interpretation_id: str | None

    def evaluate(self, facts: Mapping[str, Fact]) -> RuleEvaluation:
        """The C3a evaluation of this rule or reading."""
        return evaluate_rule(self.rule_id, self.pack, facts, self.interpretation_id)

    def formula(self) -> AllExpr:
        """The D144 formula of this rule or reading."""
        return _formula(self.rule_id, self.pack, self.interpretation_id)


@dataclass(frozen=True)
class _Relevance:
    """The relevant facts, and whether the cap was reached (they are then every unknown)."""

    facts: tuple[str, ...]
    capped: bool = False


def _relevance(
    reading: _Reading, facts: Mapping[str, Fact], evaluation: RuleEvaluation
) -> _Relevance:
    """D144/D145: the shortcut, else the truth table, else every unknown fact (capped)."""
    unknowns = _unknown_facts(evaluation)
    formula = reading.formula()
    if _qualifies(formula, unknowns):
        return _Relevance(_shortcut(formula, facts, unknowns))
    if len(unknowns) <= MAX_RELEVANCE_FACTS:
        return _Relevance(_relevant(reading.evaluate, facts, unknowns))
    return _Relevance(unknowns, capped=True)


def relevant_facts(
    rule_id: str,
    pack: RulePack,
    facts: Mapping[str, Fact],
    interpretation_id: str | None = None,
) -> tuple[str, ...]:
    """The unknown facts that could change the rule's value (D1), sorted.

    Uses the shortcut where it applies (D144); otherwise the truth table, which raises
    OutcomeError past MAX_RELEVANCE_FACTS.
    """
    reading = _Reading(rule_id, pack, interpretation_id)
    unknowns = _unknown_facts(reading.evaluate(facts))
    formula = reading.formula()
    if _qualifies(formula, unknowns):
        return _shortcut(formula, facts, unknowns)
    return _relevant(reading.evaluate, facts, unknowns)


def decisive_facts(
    rule_id: str,
    pack: RulePack,
    facts: Mapping[str, Fact],
    interpretation_id: str | None = None,
) -> tuple[str, ...]:
    """The facts whose removal changes a TRUE or FALSE value (D2), sorted; () for UNKNOWN."""
    evaluate = _evaluator(rule_id, pack, interpretation_id)
    return _decisive(evaluate, facts, evaluate(facts))


# ---- D3 for one trigger ----------------------------------------------------------------


@dataclass(frozen=True)
class _Assessment:
    """The D3 result for one trigger, before it is wrapped in a public model."""

    outcome: Outcome
    evaluation: RuleEvaluation
    reason: Reason | None = None
    direction: Direction | None = None
    binding_unresolved: bool = False
    decisive: tuple[str, ...] = ()
    confirm: tuple[str, ...] = ()
    questions: tuple[Question, ...] = ()
    capped: bool = False


def _questions(
    evaluation: RuleEvaluation, relevant: tuple[str, ...], facts: Mapping[str, Fact]
) -> tuple[Question, ...]:
    """One question per relevant unknown fact, in fact order."""
    leaves = _trace_leaves(evaluation)
    found = []
    for name in relevant:
        supplied = facts.get(name)
        if supplied is None or supplied.value is TriValue.UNKNOWN:
            found.append(
                Question(
                    fact=name, kind=QuestionKind.MISSING, current_grade=None, required_grade=None
                )
            )
            continue
        below = [
            leaf.min_grade
            for leaf in leaves
            if leaf.fact == name
            and leaf.reason is LeafReason.BELOW_MIN_GRADE
            and leaf.min_grade is not None
        ]
        found.append(
            Question(
                fact=name,
                kind=QuestionKind.NEEDS_STRONGER_EVIDENCE,
                current_grade=supplied.grade,
                required_grade=max(below, key=GRADE_RANK.__getitem__),
            )
        )
    return tuple(found)


def _to_confirm(
    reading: _Reading,
    reduced_facts: Mapping[str, Fact],
    reduced: RuleEvaluation,
    suspected: frozenset[str],
) -> tuple[tuple[str, ...], bool]:
    """The removed suspected facts relevant (D1) to the reduced result, and the cap flag.

    Past the cap (D145), every removed suspected fact in the reduced unknown set.
    """
    relevance = _relevance(reading, reduced_facts, reduced)
    return tuple(name for name in relevance.facts if name in suspected), relevance.capped


def _assess_one(reading: _Reading, facts: Mapping[str, Fact]) -> _Assessment:
    """D3, with step 1 as revised by S1, for one trigger and its binding."""
    evaluate = reading.evaluate
    evaluation = evaluate(facts)
    if evaluation.value is TriValue.UNKNOWN:
        relevance = _relevance(reading, facts, evaluation)
        return _Assessment(
            outcome=Outcome.INSUFFICIENT_FACTS,
            evaluation=evaluation,
            questions=_questions(evaluation, relevance.facts, facts),
            capped=relevance.capped,
        )
    decisive = _decisive(evaluate, facts, evaluation)
    suspected = frozenset(n for n, f in facts.items() if f.grade == EvidenceGrade.SUSPECTED)
    reduced_facts = _without(facts, suspected)
    reduced = evaluate(reduced_facts) if suspected else evaluation
    if evaluation.bound is TriValue.FALSE:
        if reduced.bound is TriValue.FALSE:
            return _Assessment(
                outcome=Outcome.DOES_NOT_APPLY,
                evaluation=evaluation,
                reason=Reason.NOT_BOUND,
                decisive=decisive,
            )
        if reduced.value is TriValue.FALSE:
            return _Assessment(
                outcome=Outcome.DOES_NOT_APPLY,
                evaluation=evaluation,
                reason=Reason.TEST_NOT_MET,
                binding_unresolved=True,
                decisive=decisive,
            )
        direction = Direction.DOES_NOT_APPLY_IF_CONFIRMED
    elif reduced.value is TriValue.UNKNOWN:
        direction = (
            Direction.APPLIES_IF_CONFIRMED
            if evaluation.value is TriValue.TRUE
            else Direction.DOES_NOT_APPLY_IF_CONFIRMED
        )
    elif evaluation.value is TriValue.TRUE:
        return _Assessment(outcome=Outcome.APPLIES, evaluation=evaluation, decisive=decisive)
    else:
        return _Assessment(
            outcome=Outcome.DOES_NOT_APPLY,
            evaluation=evaluation,
            reason=Reason.TEST_NOT_MET,
            binding_unresolved=evaluation.bound is TriValue.UNKNOWN,
            decisive=decisive,
        )
    confirm, capped = _to_confirm(reading, reduced_facts, reduced, suspected)
    return _Assessment(
        outcome=Outcome.CONDITIONAL,
        evaluation=evaluation,
        direction=direction,
        decisive=decisive,
        confirm=confirm,
        capped=capped,
    )


# ---- D4 interpretations and the public entry point ------------------------------------


def _merge_questions(groups: Iterable[tuple[Question, ...]]) -> tuple[Question, ...]:
    """Union of questions by fact; for one fact, keep the highest required_grade (S3)."""

    def rank(question: Question) -> int:
        grade = question.required_grade
        return -1 if grade is None else GRADE_RANK[grade]

    by_fact: dict[str, Question] = {}
    for group in groups:
        for question in group:
            kept = by_fact.get(question.fact)
            if kept is None or rank(question) > rank(kept):
                by_fact[question.fact] = question
    return tuple(by_fact[name] for name in sorted(by_fact))


def _reading(interpretation_id: str, item: _Assessment) -> InterpretationOutcome:
    """Wrap one reading's assessment in the public model."""
    return InterpretationOutcome(
        interpretation_id=interpretation_id,
        outcome=item.outcome,
        reason=item.reason,
        direction=item.direction,
        decisive_facts=item.decisive,
        facts_to_confirm=item.confirm,
        questions=item.questions,
        evaluation=item.evaluation,
        relevance_capped=item.capped,
    )


def _combine(
    rule_id: str, assessed: list[tuple[str, _Assessment]], exemptions: tuple[str, ...]
) -> RuleOutcome:
    """D4: collapse readings that agree in (outcome, reason, direction), else UNSETTLED."""
    readings = tuple(_reading(reading_id, item) for reading_id, item in assessed)
    items = [item for _, item in assessed]
    capped = any(item.capped for item in items)
    keys = {(item.outcome, item.reason, item.direction) for item in items}
    if len(keys) > 1:
        return RuleOutcome(
            rule_id=rule_id,
            outcome=Outcome.UNSETTLED,
            interpretations=readings,
            readings_agree=False,
            exemptions_pending=exemptions,
            relevance_capped=capped,
        )
    first = items[0]
    shared = set(first.decisive).intersection(*(item.decisive for item in items[1:]))
    return RuleOutcome(
        rule_id=rule_id,
        outcome=first.outcome,
        reason=first.reason,
        direction=first.direction,
        binding_unresolved=any(item.binding_unresolved for item in items),
        decisive_facts=tuple(sorted(shared)),
        facts_to_confirm=tuple(sorted({n for item in items for n in item.confirm})),
        questions=_merge_questions(item.questions for item in items),
        interpretations=readings,
        readings_agree=True,
        exemptions_pending=exemptions,
        relevance_capped=capped,
    )


def assess_rule(rule_id: str, pack: RulePack, facts: Mapping[str, Fact]) -> RuleOutcome:
    """The outcome of one rule of the pack (D3, D4); unless ids are carried, not applied (D5).

    EvaluationError from the evaluator (unknown rule, bad facts, a binding rule with
    interpretations) propagates unchanged.
    """
    rule = next((r for r in pack.rules if r.id == rule_id), None)
    if rule is None or rule.interpretations is None:
        item = _assess_one(_Reading(rule_id, pack, None), facts)  # unknown id raises here
        return RuleOutcome(
            rule_id=rule_id,
            outcome=item.outcome,
            reason=item.reason,
            direction=item.direction,
            binding_unresolved=item.binding_unresolved,
            decisive_facts=item.decisive,
            facts_to_confirm=item.confirm,
            questions=item.questions,
            exemptions_pending=tuple(sorted(rule.unless)) if rule is not None else (),
            evaluation=item.evaluation,
            relevance_capped=item.capped,
        )
    assessed = [
        (reading.id, _assess_one(_Reading(rule_id, pack, reading.id), facts))
        for reading in sorted(rule.interpretations, key=lambda r: r.id)
    ]
    return _combine(rule_id, assessed, tuple(sorted(rule.unless)))


# ---- D238 the shape of an UNSETTLED result --------------------------------------------


def unsettled_basis(outcome: RuleOutcome) -> UnsettledBasis:
    """Classify the shape of an UNSETTLED rule's interpretation results (D238).

    An interpretation is decided if its outcome is APPLIES or DOES_NOT_APPLY, and open if
    it is INSUFFICIENT_FACTS or CONDITIONAL; CONDITIONAL counts as open because it rests on
    suspected facts still to be confirmed. "Agree" means the same outcome, reason and
    direction (the D4 test).

    DECIDED_DIFFER: two decided interpretations differ in outcome, whatever the others are.
    PARTLY_OPEN: the decided interpretations agree and at least one interpretation is open.
    ALL_OPEN: no interpretation is decided (two CONDITIONAL results with opposite
    directions included).

    The class describes the shape of the results, not why they differ: supplying or
    confirming an open interpretation's facts may give the same result as the others or a
    different one. D4 is unchanged, and nothing is stored. Raises OutcomeError if the
    outcome is not UNSETTLED, if two interpretations are DOES_NOT_APPLY with different
    reasons, or if all interpretations agree.
    """
    if outcome.outcome != Outcome.UNSETTLED:
        raise OutcomeError(f"{outcome.rule_id}: unsettled_basis needs an UNSETTLED outcome")
    readings = outcome.interpretations
    if len({i.reason for i in readings if i.outcome == Outcome.DOES_NOT_APPLY}) > 1:
        raise OutcomeError(f"{outcome.rule_id}: DOES_NOT_APPLY readings differ in reason")
    if len({(i.outcome, i.reason, i.direction) for i in readings}) <= 1:
        raise OutcomeError(f"{outcome.rule_id}: the readings agree")
    decided = [i for i in readings if i.outcome in _DECIDED]
    if len({i.outcome for i in decided}) > 1:
        return UnsettledBasis.DECIDED_DIFFER
    if decided and len(decided) < len(readings):
        return UnsettledBasis.PARTLY_OPEN
    if not decided:
        return UnsettledBasis.ALL_OPEN
    # Unreachable: decided readings of one outcome agree in full (step 2), so all decided
    # means all agree (step 3).
    raise OutcomeError(f"{outcome.rule_id}: no unsettled basis fits")

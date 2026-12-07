"""Trigger evaluation: strong Kleene three-valued logic, binding rules first.

The evaluator reads an abstract facts mapping (fact name -> Fact); it never reads the
graph. It returns raw TRUE, FALSE or UNKNOWN values with a trace of every leaf. Turning
those values into outcomes (and handling unless, interpretations and clocks) is C3b.

DS5b-exact (D204-): a rule's Kleene UNKNOWN is replaced by the exact value when the
rule's formula leaves the D144 shortcut and has at most MAX_RELEVANCE_FACTS distinct
unknown facts. The leaf trace and the trigger's own value stay Kleene.

Pure: no I/O, no logging, no clock, and inputs are never changed.
"""

from __future__ import annotations

import itertools
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from enum import Enum, StrEnum
from types import MappingProxyType
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.graph import EvidenceGrade
from core.rules import AllExpr, AnyExpr, FactExpr, NotExpr, Rule, RulePack

TriggerExpr = AllExpr | AnyExpr | NotExpr | FactExpr

# Truth-table cap: bounds the exact rule value here and D1 relevance in outcomes (D144).
MAX_RELEVANCE_FACTS: Final[int] = 12


class TriValue(Enum):
    """A three-valued truth value. It has no truthiness: compare with 'is'."""

    TRUE = "true"
    FALSE = "false"
    UNKNOWN = "unknown"

    def __bool__(self) -> bool:
        """Refuse bool(), so 'if value:' can never silently treat UNKNOWN as true."""
        raise TypeError("TriValue has no truth value; compare with 'is TriValue.TRUE'")


# D2: how the evaluator reads grades, weakest first. graph.py's member order is not a rank.
GRADE_RANK: Final[Mapping[EvidenceGrade, int]] = MappingProxyType(
    {
        EvidenceGrade.SUSPECTED: 0,
        EvidenceGrade.DECLARED: 1,
        EvidenceGrade.DOCUMENTED: 2,
        EvidenceGrade.VERIFIED: 3,
    }
)


class EvaluationError(Exception):
    """Raised when a rule or expression cannot be evaluated as given."""


class _Frozen(BaseModel):
    """Base for every evaluator model: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Fact(_Frozen):
    """One supplied fact: TRUE or FALSE with a grade, or UNKNOWN with no grade."""

    value: TriValue = Field(strict=True)  # a TriValue member only: no bool or string
    grade: EvidenceGrade | None

    @field_validator("grade", mode="before")
    @classmethod
    def _reject_missing(cls, value: Any) -> Any:
        """Refuse "missing": an unstated fact is left out or supplied as UNKNOWN."""
        if value == EvidenceGrade.MISSING:
            raise ValueError("grade cannot be 'missing'; leave the fact out or use UNKNOWN")
        return value

    @model_validator(mode="after")
    def _grade_matches_value(self) -> Fact:
        """UNKNOWN has no grade; TRUE and FALSE must have one."""
        if self.value is TriValue.UNKNOWN and self.grade is not None:
            raise ValueError("an UNKNOWN fact cannot have a grade")
        if self.value is not TriValue.UNKNOWN and self.grade is None:
            raise ValueError("a TRUE or FALSE fact needs a grade")
        return self


class LeafReason(StrEnum):
    """Why a leaf has its effective value."""

    OK = "ok"
    MISSING = "missing"  # absent from the mapping, or supplied as UNKNOWN
    BELOW_MIN_GRADE = "below_min_grade"


class LeafResult(_Frozen):
    """One leaf occurrence: what was supplied, the threshold, and the effective value."""

    fact: str
    supplied: Fact | None
    min_grade: EvidenceGrade | None
    value: TriValue
    reason: LeafReason


class ExprResult(_Frozen):
    """An expression's value and its leaves, depth-first, left to right."""

    value: TriValue
    leaves: tuple[LeafResult, ...]


class RuleEvaluation(_Frozen):
    """A rule's binding result, its trigger result (None when not bound) and its value."""

    rule_id: str
    binding: RuleEvaluation | None
    bound: TriValue
    trigger: ExprResult | None
    value: TriValue

    @model_validator(mode="after")
    def _trigger_skipped_only_when_unbound(self) -> RuleEvaluation:
        """trigger is None exactly when bound is FALSE."""
        if (self.trigger is None) != (self.bound is TriValue.FALSE):
            raise ValueError("trigger must be None exactly when bound is FALSE")
        return self


# ---- Kleene operators -------------------------------------------------------------


def _kleene_and(values: tuple[TriValue, ...]) -> TriValue:
    """FALSE if any is FALSE, else TRUE if all are TRUE, else UNKNOWN."""
    if any(v is TriValue.FALSE for v in values):
        return TriValue.FALSE
    if all(v is TriValue.TRUE for v in values):
        return TriValue.TRUE
    return TriValue.UNKNOWN


def _kleene_or(values: tuple[TriValue, ...]) -> TriValue:
    """TRUE if any is TRUE, else FALSE if all are FALSE, else UNKNOWN."""
    if any(v is TriValue.TRUE for v in values):
        return TriValue.TRUE
    if all(v is TriValue.FALSE for v in values):
        return TriValue.FALSE
    return TriValue.UNKNOWN


def _kleene_not(value: TriValue) -> TriValue:
    """Swap TRUE and FALSE; keep UNKNOWN."""
    if value is TriValue.TRUE:
        return TriValue.FALSE
    if value is TriValue.FALSE:
        return TriValue.TRUE
    return TriValue.UNKNOWN


# ---- Expressions ----------------------------------------------------------------------


def _check_facts(facts: Mapping[Any, Any]) -> None:
    """Every key is a str and every value a Fact."""
    for name, item in facts.items():
        if not isinstance(name, str):
            raise EvaluationError(f"fact name must be a str, not {type(name).__name__}")
        if not isinstance(item, Fact):
            raise EvaluationError(f"fact {name!r} must be a Fact, not {type(item).__name__}")


def _leaf_value(leaf: FactExpr, facts: Mapping[str, Fact]) -> tuple[TriValue, LeafReason]:
    """Apply D1 (absent is UNKNOWN) and D2 (below min_grade is UNKNOWN) to one leaf."""
    supplied = facts.get(leaf.fact)
    if supplied is None or supplied.value is TriValue.UNKNOWN:
        return TriValue.UNKNOWN, LeafReason.MISSING
    if leaf.min_grade is not None and (
        supplied.grade is None or GRADE_RANK[supplied.grade] < GRADE_RANK[leaf.min_grade]
    ):
        return TriValue.UNKNOWN, LeafReason.BELOW_MIN_GRADE
    return supplied.value, LeafReason.OK


def _eval_leaf(leaf: FactExpr, facts: Mapping[str, Fact]) -> LeafResult:
    """One leaf with its trace: what was supplied, the threshold and the effective value."""
    supplied = facts.get(leaf.fact)
    value, reason = _leaf_value(leaf, facts)
    return LeafResult(
        fact=leaf.fact, supplied=supplied, min_grade=leaf.min_grade, value=value, reason=reason
    )


def _walk(expr: TriggerExpr, facts: Mapping[str, Fact], leaves: list[LeafResult]) -> TriValue:
    """Evaluate expr, appending each leaf to leaves. Every child is visited (no short-circuit)."""
    if isinstance(expr, FactExpr):
        result = _eval_leaf(expr, facts)
        leaves.append(result)
        return result.value
    if isinstance(expr, NotExpr):
        return _kleene_not(_walk(expr.not_, facts, leaves))
    is_all = isinstance(expr, AllExpr)
    children = expr.all if is_all else expr.any
    if not children:
        raise EvaluationError(f"empty {'all' if is_all else 'any'} list")
    values = tuple(_walk(child, facts, leaves) for child in children)
    return _kleene_and(values) if is_all else _kleene_or(values)


def _expression(expr: TriggerExpr, facts: Mapping[str, Fact]) -> ExprResult:
    """Evaluate expr against already-checked facts."""
    leaves: list[LeafResult] = []
    value = _walk(expr, facts, leaves)
    return ExprResult(value=value, leaves=tuple(leaves))


def evaluate_expression(expr: TriggerExpr, facts: Mapping[str, Fact]) -> ExprResult:
    """Evaluate a trigger expression with strong Kleene logic, keeping a leaf trace."""
    _check_facts(facts)
    return _expression(expr, facts)


def _children(expr: AllExpr | AnyExpr) -> tuple[TriggerExpr, ...]:
    """The children of an all or any node."""
    return expr.all if isinstance(expr, AllExpr) else expr.any


def _leaves(expr: TriggerExpr) -> Iterator[FactExpr]:
    """Every leaf of an expression, depth-first, left to right."""
    if isinstance(expr, FactExpr):
        yield expr
    elif isinstance(expr, NotExpr):
        yield from _leaves(expr.not_)
    else:
        for child in _children(expr):
            yield from _leaves(child)


def _value(expr: TriggerExpr, facts: Mapping[str, Fact]) -> TriValue:
    """The Kleene value of expr, without a trace (for the exact enumeration)."""
    if isinstance(expr, FactExpr):
        return _leaf_value(expr, facts)[0]
    if isinstance(expr, NotExpr):
        return _kleene_not(_value(expr.not_, facts))
    values = tuple(_value(child, facts) for child in _children(expr))
    return _kleene_and(values) if isinstance(expr, AllExpr) else _kleene_or(values)


# ---- D144 shortcut test and the exact value (DS5b-exact) ---------------------------------


def _qualifies(formula: TriggerExpr, unknowns: Iterable[str]) -> bool:
    """D144: True when every unknown fact names exactly one leaf of the formula.

    Every leaf counts, whatever it reads (known, missing or below min_grade).
    """
    counts = Counter(leaf.fact for leaf in _leaves(formula))
    return all(counts[name] == 1 for name in unknowns)


def _formula_unknowns(formula: TriggerExpr, facts: Mapping[str, Fact]) -> tuple[str, ...]:
    """S4: the distinct facts that any leaf of the formula reads as UNKNOWN, sorted."""
    return tuple(
        sorted({x.fact for x in _leaves(formula) if _leaf_value(x, facts)[0] is TriValue.UNKNOWN})
    )


_HYPOTHETICAL: Final[Mapping[bool, Fact]] = MappingProxyType(
    {
        True: Fact(value=TriValue.TRUE, grade=EvidenceGrade.VERIFIED),
        False: Fact(value=TriValue.FALSE, grade=EvidenceGrade.VERIFIED),
    }
)


def _exact(formula: TriggerExpr, facts: Mapping[str, Fact], unknowns: tuple[str, ...]) -> TriValue:
    """TRUE or FALSE if every TRUE/FALSE assignment of the unknown facts, at grade verified,
    gives that value; otherwise UNKNOWN. Each hypothetical replaces the fact in every leaf (S4).

    A completion that reads UNKNOWN cannot happen once every unknown fact is replaced; it
    raises EvaluationError rather than being counted.
    """
    seen: set[TriValue] = set()
    for bits in itertools.product((False, True), repeat=len(unknowns)):
        hypothetical = {name: _HYPOTHETICAL[bit] for name, bit in zip(unknowns, bits, strict=True)}
        value = _value(formula, {**facts, **hypothetical})
        if value is TriValue.UNKNOWN:
            raise EvaluationError("a completion of the unknown facts read UNKNOWN")
        seen.add(value)
        if len(seen) > 1:
            return TriValue.UNKNOWN
    (value,) = seen
    return value


def _rule_value(kleene: TriValue, formula: AllExpr, facts: Mapping[str, Fact]) -> TriValue:
    """DS5b-exact: the Kleene value, unless it is UNKNOWN on a formula that leaves the
    shortcut within the cap; then the exact value.

    A Kleene TRUE or FALSE always stands; the exact check is not run on it. Past the
    cap the Kleene UNKNOWN is kept (fail closed; outcomes marks it relevance_capped).
    """
    if kleene is not TriValue.UNKNOWN:
        return kleene
    unknowns = _formula_unknowns(formula, facts)
    if _qualifies(formula, unknowns) or len(unknowns) > MAX_RELEVANCE_FACTS:
        return kleene
    return _exact(formula, facts, unknowns)


# ---- Rules ------------------------------------------------------------------------------


def _require_trigger(rule: Rule) -> TriggerExpr:
    """The rule's trigger; a rule with interpretations is not evaluated until C3b."""
    if rule.trigger is None:
        raise EvaluationError(
            f"{rule.id}: has interpretations instead of a trigger;"
            " interpretations are handled in C3b"
        )
    return rule.trigger


def _interpretation_trigger(rule: Rule, interpretation_id: str) -> TriggerExpr:
    """The trigger of the named interpretation; refused if the rule has no such reading."""
    if rule.interpretations is None:
        raise EvaluationError(
            f"{rule.id}: has a trigger, not interpretations;"
            f" interpretation {interpretation_id!r} does not apply"
        )
    for item in rule.interpretations:
        if item.id == interpretation_id:
            return item.trigger
    raise EvaluationError(f"{rule.id}: has no interpretation {interpretation_id!r}")


def _evaluate_rule(
    rule_id: str,
    by_id: Mapping[str, Rule],
    facts: Mapping[str, Fact],
    seen: tuple[str, ...],
    interpretation_id: str | None = None,
) -> tuple[RuleEvaluation, tuple[TriggerExpr, ...]]:
    """Apply D3: the binding rule first (recursively), then the trigger unless unbound.

    With interpretation_id, that reading's trigger replaces the rule's trigger. Binding
    rules are always evaluated by their own trigger. Also returns the level's formula
    parts: its trigger, then the binding's parts (the D144 formula, built as we recurse).
    bound is the binding rule's own value; value is computed over the whole chain.
    """
    if rule_id in seen:
        raise EvaluationError("binding cycle: " + " -> ".join((*seen, rule_id)))
    rule = by_id.get(rule_id)
    if rule is None:
        raise EvaluationError(f"rule {rule_id} is not in the pack")
    if interpretation_id is None:
        trigger_expr = _require_trigger(rule)
    else:
        trigger_expr = _interpretation_trigger(rule, interpretation_id)
    binding: RuleEvaluation | None = None
    bound = TriValue.TRUE
    parts: tuple[TriggerExpr, ...] = (trigger_expr,)
    if rule.binding is not None:
        binding, binding_parts = _evaluate_rule(rule.binding, by_id, facts, (*seen, rule_id))
        bound = binding.value
        parts = (*parts, *binding_parts)
    if bound is TriValue.FALSE:
        evaluation = RuleEvaluation(
            rule_id=rule_id, binding=binding, bound=bound, trigger=None, value=TriValue.FALSE
        )
        return evaluation, parts
    trigger = _expression(trigger_expr, facts)
    kleene = _kleene_and((bound, trigger.value))
    value = _rule_value(kleene, AllExpr(all=parts), facts)
    evaluation = RuleEvaluation(
        rule_id=rule_id, binding=binding, bound=bound, trigger=trigger, value=value
    )
    return evaluation, parts


def _evaluate_with_formula(
    rule_id: str,
    pack: RulePack,
    facts: Mapping[str, Fact],
    interpretation_id: str | None = None,
) -> tuple[RuleEvaluation, AllExpr]:
    """evaluate_rule, also returning the formula its value was computed over."""
    _check_facts(facts)
    by_id = {rule.id: rule for rule in pack.rules}
    evaluation, parts = _evaluate_rule(rule_id, by_id, facts, (), interpretation_id)
    return evaluation, AllExpr(all=parts)


def evaluate_rule(
    rule_id: str,
    pack: RulePack,
    facts: Mapping[str, Fact],
    interpretation_id: str | None = None,
) -> RuleEvaluation:
    """Evaluate one rule of the pack, binding rule first (D3).

    interpretation_id evaluates that reading's trigger with the rule's binding (C3b).
    Without it, a rule with interpretations is refused, as before. The value is exact
    where the formula leaves the shortcut, within the cap (DS5b-exact).
    """
    return _evaluate_with_formula(rule_id, pack, facts, interpretation_id)[0]

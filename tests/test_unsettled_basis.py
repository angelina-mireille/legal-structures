"""Tests for DS6a: unsettled_basis, the shape of an UNSETTLED rule's results (D238).

Every rule and fact here is synthetic (regime TEST, example.org URLs, "test." fact names),
built in memory with the builders of tests/test_exact.py. Hand cases use assess_rule
wherever it can produce the state, and construct a RuleOutcome only where it cannot.
"""

import random
from collections import Counter
from typing import Any

import pytest
from test_exact import (
    NAMES,
    A,
    F,
    G,
    H,
    P,
    Q,
    T,
    Y,
    f_,
    fact_of,
    make_pack,
    random_expr,
    random_facts,
    rule_dict,
)

from core.evaluator import ExprResult, Fact, RuleEvaluation, TriValue
from core.outcomes import (
    Direction,
    InterpretationOutcome,
    Outcome,
    OutcomeError,
    Reason,
    RuleOutcome,
    UnsettledBasis,
    assess_rule,
    unsettled_basis,
)

TOP = "TEST-UM"

APPLIES = (Outcome.APPLIES, None, None)
NOT_MET = (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET, None)
INSUFFICIENT = (Outcome.INSUFFICIENT_FACTS, None, None)
IF_APPLIES = (Outcome.CONDITIONAL, None, Direction.APPLIES_IF_CONFIRMED)
IF_NOT = (Outcome.CONDITIONAL, None, Direction.DOES_NOT_APPLY_IF_CONFIRMED)


# ---- Helpers --------------------------------------------------------------------------


def interpretations(*triggers: dict[str, Any]) -> list[dict[str, Any]]:
    """One interpretation per trigger: reading_a, reading_b, reading_c, ..."""
    return [
        {"id": f"reading_{chr(ord('a') + i)}", "summary": "Test reading.", "trigger": trigger}
        for i, trigger in enumerate(triggers)
    ]


def assess(triggers: tuple[dict[str, Any], ...], facts: dict[str, Fact]) -> RuleOutcome:
    """assess_rule on a one-rule TEST pack whose rule has these interpretations."""
    pack = make_pack([rule_dict(TOP, interpretations=interpretations(*triggers))])
    return assess_rule(TOP, pack, facts)


def keys(result: RuleOutcome) -> list[tuple]:
    """(outcome, reason, direction) of each interpretation, in stored (id) order."""
    return [(i.outcome, i.reason, i.direction) for i in result.interpretations]


EVALUATION = RuleEvaluation(
    rule_id=TOP,
    binding=None,
    bound=TriValue.TRUE,
    trigger=ExprResult(value=TriValue.FALSE, leaves=()),
    value=TriValue.FALSE,
)


def built(interpretation_id: str, outcome: Outcome, reason: Reason | None) -> InterpretationOutcome:
    """An InterpretationOutcome constructed directly (no decisive facts or questions)."""
    return InterpretationOutcome(
        interpretation_id=interpretation_id,
        outcome=outcome,
        reason=reason,
        direction=None,
        decisive_facts=(),
        facts_to_confirm=(),
        questions=(),
        evaluation=EVALUATION,
    )


def unsettled(*readings: InterpretationOutcome) -> RuleOutcome:
    """An UNSETTLED RuleOutcome constructed directly from these readings."""
    return RuleOutcome(
        rule_id=TOP, outcome=Outcome.UNSETTLED, interpretations=readings, readings_agree=False
    )


# ---- Hand cases -----------------------------------------------------------------------


def test_decided_differ_two() -> None:
    """APPLIES and DOES_NOT_APPLY: DECIDED_DIFFER."""
    result = assess((f_(P), f_(H)), {P: fact_of(T), H: fact_of(F)})
    assert keys(result) == [APPLIES, NOT_MET]
    assert unsettled_basis(result) is UnsettledBasis.DECIDED_DIFFER


def test_decided_differ_wins_over_open() -> None:
    """APPLIES, DOES_NOT_APPLY and INSUFFICIENT_FACTS: still DECIDED_DIFFER."""
    result = assess((f_(P), f_(H), f_(G)), {P: fact_of(T), H: fact_of(F)})
    assert keys(result) == [APPLIES, NOT_MET, INSUFFICIENT]
    assert unsettled_basis(result) is UnsettledBasis.DECIDED_DIFFER


def test_partly_open_applies_and_insufficient() -> None:
    """APPLIES and INSUFFICIENT_FACTS: PARTLY_OPEN."""
    result = assess((f_(P), f_(G)), {P: fact_of(T)})
    assert keys(result) == [APPLIES, INSUFFICIENT]
    assert unsettled_basis(result) is UnsettledBasis.PARTLY_OPEN


def test_partly_open_not_met_and_conditional() -> None:
    """DOES_NOT_APPLY and CONDITIONAL (suspected FALSE): PARTLY_OPEN."""
    result = assess((f_(H), f_(Q)), {H: fact_of(F), Q: fact_of(F, "suspected")})
    assert keys(result) == [NOT_MET, IF_NOT]
    assert unsettled_basis(result) is UnsettledBasis.PARTLY_OPEN


def test_partly_open_two_applies_and_insufficient() -> None:
    """APPLIES, APPLIES (different decisive facts) and INSUFFICIENT_FACTS: PARTLY_OPEN."""
    result = assess((f_(P), f_(A), f_(G)), {P: fact_of(T), A: fact_of(T)})
    assert keys(result) == [APPLIES, APPLIES, INSUFFICIENT]
    assert unsettled_basis(result) is UnsettledBasis.PARTLY_OPEN


def test_all_open_insufficient_and_conditional() -> None:
    """INSUFFICIENT_FACTS and CONDITIONAL: ALL_OPEN."""
    result = assess((f_(G), f_(Q)), {Q: fact_of(T, "suspected")})
    assert keys(result) == [INSUFFICIENT, IF_APPLIES]
    assert unsettled_basis(result) is UnsettledBasis.ALL_OPEN


def test_all_open_conditionals_opposite_directions() -> None:
    """CONDITIONAL in both directions: ALL_OPEN."""
    result = assess((f_(Q), f_(Y)), {Q: fact_of(T, "suspected"), Y: fact_of(F, "suspected")})
    assert keys(result) == [IF_APPLIES, IF_NOT]
    assert unsettled_basis(result) is UnsettledBasis.ALL_OPEN


# ---- Refusals -------------------------------------------------------------------------


def test_raises_single_trigger_rule() -> None:
    """A rule with a trigger (APPLIES, no readings) is not UNSETTLED: raises."""
    result = assess_rule(TOP, make_pack([rule_dict(TOP, f_(P))]), {P: fact_of(T)})
    assert result.outcome == Outcome.APPLIES
    with pytest.raises(OutcomeError):
        unsettled_basis(result)


def test_raises_readings_agree() -> None:
    """A rule whose readings agree (APPLIES, readings_agree True) is not UNSETTLED: raises.
    This is the call a renderer is most likely to make by mistake."""
    result = assess((f_(P), f_(A)), {P: fact_of(T), A: fact_of(T)})
    assert (result.outcome, result.readings_agree) == (Outcome.APPLIES, True)
    with pytest.raises(OutcomeError):
        unsettled_basis(result)


def test_raises_two_not_apply_reasons() -> None:
    """DOES_NOT_APPLY with TEST_NOT_MET and with NOT_BOUND (constructed; assess_rule cannot
    produce it): raises."""
    result = unsettled(
        built("reading_a", Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET),
        built("reading_b", Outcome.DOES_NOT_APPLY, Reason.NOT_BOUND),
    )
    with pytest.raises(OutcomeError):
        unsettled_basis(result)


def test_raises_unsettled_readings_agree() -> None:
    """An UNSETTLED outcome whose readings agree (constructed; _combine never produces it):
    raises."""
    result = unsettled(
        built("reading_a", Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET),
        built("reading_b", Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET),
    )
    with pytest.raises(OutcomeError):
        unsettled_basis(result)


# ---- Seeded -------------------------------------------------------------------------------

SEED = 20261208
CASES = 1000


def seeded_case(rng: random.Random) -> tuple[list[dict[str, Any]], dict[str, Fact]]:
    """Top rule TEST-UM with two readings (about 3 in 4) or three; a binding chain of one
    rule (TEST-UB) or two (TEST-UA, TEST-UB) in about half the cases; facts as
    test_exact.random_facts (absent, UNKNOWN, or TRUE/FALSE at any grade incl. suspected)."""
    repeat = rng.sample(NAMES, rng.choice((1, 2)))
    facts = random_facts(rng)

    def trigger() -> dict[str, Any]:
        return random_expr(rng, repeat, 1, 4)

    rules: list[dict[str, Any]] = []
    binding = None
    pick = rng.random()
    if pick < 0.5:
        if pick < 0.25:
            rules.append(rule_dict("TEST-UA", trigger()))
            rules.append(rule_dict("TEST-UB", trigger(), binding="TEST-UA"))
        else:
            rules.append(rule_dict("TEST-UB", trigger()))
        binding = "TEST-UB"
    count = 2 if rng.random() < 0.75 else 3
    triggers = [trigger() for _ in range(count)]
    rules.append(rule_dict(TOP, binding=binding, interpretations=interpretations(*triggers)))
    return rules, facts


def seeded_counts() -> tuple[Counter[UnsettledBasis], int]:
    """Run the seeded cases, asserting per case; return the class counts and the number
    of NOT_BOUND interpretations."""
    rng = random.Random(SEED)
    classes: Counter[UnsettledBasis] = Counter()
    not_bound = 0
    for case in range(CASES):
        rules, facts = seeded_case(rng)
        result = assess_rule(TOP, make_pack(rules), facts)
        reasons = {i.reason for i in result.interpretations if i.outcome == Outcome.DOES_NOT_APPLY}
        assert len(reasons) <= 1, case
        not_bound += sum(i.reason == Reason.NOT_BOUND for i in result.interpretations)
        if result.outcome == Outcome.UNSETTLED:
            classes[unsettled_basis(result)] += 1
    return classes, not_bound


def test_seeded_unsettled_basis() -> None:
    """1,000 seeded rules: no two DOES_NOT_APPLY readings differ in reason; every UNSETTLED
    result is classified without raising; each class and NOT_BOUND occur."""
    classes, not_bound = seeded_counts()
    assert set(classes) == set(UnsettledBasis), classes
    assert not_bound >= 1

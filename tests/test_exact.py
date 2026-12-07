"""Tests for DS5b-exact: the exact rule value for formulas that leave the shortcut.

Every rule and fact here is synthetic (regime TEST, example.org URLs, "test." fact names),
built in memory; nothing is added to tests/fixtures/rules/pack/. The seeded test compares
the code with a reference written here (leaf reading, Kleene, brute force), never with
the code under test. Hand cases write their expected outcomes out literally.
"""

import itertools
import random
from collections import Counter
from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest

from core import evaluator
from core.evaluator import (
    MAX_RELEVANCE_FACTS,
    EvaluationError,
    Fact,
    LeafReason,
    TriValue,
    _evaluate_with_formula,
    _exact,
    _formula_unknowns,
    evaluate_rule,
)
from core.outcomes import (
    Direction,
    Outcome,
    Question,
    QuestionKind,
    Reason,
    RuleOutcome,
    _formula,
    _unknown_facts,
    assess_rule,
    relevant_facts,
)
from core.rules import AllExpr, Rule, RulePack

LAST_VERIFIED = date(2026, 11, 1)
EFFECTIVE_FROM = date(2026, 1, 1)
SOURCE_URL = "https://example.org/test-source-1"
ZERO_HASH = "sha256:" + "0" * 64
SEED = 20261207
CASES = 2000

T = TriValue.TRUE
F = TriValue.FALSE
U = TriValue.UNKNOWN

P, H, G, Q = "test.p", "test.h", "test.g", "test.q"
A, X, Y = "test.alpha", "test.x", "test.y"
K = tuple(f"test.k{i:02d}" for i in range(1, 13))  # 12 names

GRADES = ("suspected", "declared", "documented", "verified")
RANK = {grade: i for i, grade in enumerate(GRADES)}


# ---- Helpers --------------------------------------------------------------------------


def fact_of(value: TriValue, grade: str = "verified") -> Fact:
    """A Fact: TRUE/FALSE get the grade; UNKNOWN gets no grade."""
    if value is U:
        return Fact(value=U, grade=None)
    return Fact(value=value, grade=grade)


def f_(name: str, min_grade: str | None = None) -> dict[str, Any]:
    """A fact leaf as a rule-file dict."""
    return {"fact": name} if min_grade is None else {"fact": name, "min_grade": min_grade}


def all_(*children: dict[str, Any]) -> dict[str, Any]:
    """An all-expression as a rule-file dict."""
    return {"all": list(children)}


def any_(*children: dict[str, Any]) -> dict[str, Any]:
    """An any-expression as a rule-file dict."""
    return {"any": list(children)}


def not_(child: dict[str, Any]) -> dict[str, Any]:
    """A not-expression as a rule-file dict."""
    return {"not": child}


def selector(test: str, then: str, other: str) -> dict[str, Any]:
    """(test and then) or (not test and other)."""
    return any_(all_(f_(test), f_(then)), all_(not_(f_(test)), f_(other)))


def rule_dict(
    rule_id: str,
    trigger: dict[str, Any] | None = None,
    binding: str | None = None,
    interpretations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """A minimal synthetic TEST- rule as a dict."""
    rule: dict[str, Any] = {
        "id": rule_id,
        "version": "1.0.0",
        "regime": "TEST",
        "title": "Synthetic exact-value test rule",
        "law_status": "in_force",
        "applies_to": "model",
        "binding": binding,
        "effect": "TEST_EFFECT",
        "unless": [],
        "citation": {
            "primary": "Test Source s. 1",
            "source_id": "test-source-1",
            "source_url": SOURCE_URL,
            "pinpoint_quote_hash": ZERO_HASH,
        },
        "verification": {
            "status": "verified",
            "last_verified": LAST_VERIFIED,
            "verified_by": "user",
        },
        "clock": None,
        "effective": {"from": EFFECTIVE_FROM, "basis": "synthetic test fixture"},
    }
    if interpretations is not None:
        rule["interpretations"] = interpretations
    else:
        rule["trigger"] = trigger
    return rule


def readings(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, Any]]:
    """Two interpretations, reading_a and reading_b, with the given triggers."""
    return [
        {"id": "reading_a", "summary": "Test reading A.", "trigger": a},
        {"id": "reading_b", "summary": "Test reading B.", "trigger": b},
    ]


def make_pack(rules: list[dict[str, Any]]) -> RulePack:
    """A pack built in memory."""
    return RulePack(rules=tuple(Rule.model_validate(r) for r in rules), warnings=())


def missing(name: str) -> Question:
    """A MISSING question for name."""
    return Question(fact=name, kind=QuestionKind.MISSING, current_grade=None, required_grade=None)


def check_invariant(result: RuleOutcome) -> None:
    """Section 2: INSUFFICIENT_FACTS that is not capped always asks a question,
    for the rule and for each of its readings."""
    if result.outcome == Outcome.INSUFFICIENT_FACTS and not result.relevance_capped:
        assert result.questions, result.rule_id
    for item in result.interpretations:
        if item.outcome == Outcome.INSUFFICIENT_FACTS and not item.relevance_capped:
            assert item.questions, (result.rule_id, item.interpretation_id)


# ---- Reference (independent of the code under test) -----------------------------------


def ref_leaf(leaf: dict[str, Any], facts: dict[str, Fact]) -> TriValue:
    """D1 and D2 for one leaf: absent, UNKNOWN or below min_grade reads UNKNOWN."""
    supplied = facts.get(leaf["fact"])
    if supplied is None or supplied.value is U:
        return U
    need = leaf.get("min_grade")
    if need is not None and RANK[supplied.grade.value] < RANK[need]:
        return U
    return supplied.value


def k_and(values: list[TriValue]) -> TriValue:
    """Kleene AND."""
    if any(v is F for v in values):
        return F
    return T if all(v is T for v in values) else U


def k_or(values: list[TriValue]) -> TriValue:
    """Kleene OR."""
    if any(v is T for v in values):
        return T
    return F if all(v is F for v in values) else U


def ref_kleene(expr: dict[str, Any], facts: dict[str, Fact]) -> TriValue:
    """Strong Kleene value of a rule-file expression dict."""
    if "fact" in expr:
        return ref_leaf(expr, facts)
    if "not" in expr:
        inner = ref_kleene(expr["not"], facts)
        return {T: F, F: T, U: U}[inner]
    if "all" in expr:
        return k_and([ref_kleene(c, facts) for c in expr["all"]])
    return k_or([ref_kleene(c, facts) for c in expr["any"]])


def ref_leaves(expr: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Every leaf dict of an expression."""
    if "fact" in expr:
        yield expr
    elif "not" in expr:
        yield from ref_leaves(expr["not"])
    else:
        for child in expr.get("all", expr.get("any", [])):
            yield from ref_leaves(child)


def ref_unknowns(expr: dict[str, Any], facts: dict[str, Fact]) -> tuple[str, ...]:
    """S4: the distinct facts that any leaf reads UNKNOWN, sorted."""
    return tuple(sorted({x["fact"] for x in ref_leaves(expr) if ref_leaf(x, facts) is U}))


def ref_bool(expr: dict[str, Any], assign: dict[str, bool], facts: dict[str, Fact]) -> bool:
    """Plain boolean value: an assigned fact is read as that value in every leaf (S4)."""
    if "fact" in expr:
        if expr["fact"] in assign:
            return assign[expr["fact"]]
        value = ref_leaf(expr, facts)
        assert value is not U
        return value is T
    if "not" in expr:
        return not ref_bool(expr["not"], assign, facts)
    if "all" in expr:
        return all(ref_bool(c, assign, facts) for c in expr["all"])
    return any(ref_bool(c, assign, facts) for c in expr["any"])


def ref_brute(expr: dict[str, Any], facts: dict[str, Fact]) -> TriValue:
    """TRUE or FALSE if every completion of the unknown facts agrees, else UNKNOWN."""
    names = ref_unknowns(expr, facts)
    seen = {
        ref_bool(expr, dict(zip(names, bits, strict=True)), facts)
        for bits in itertools.product((False, True), repeat=len(names))
    }
    if seen == {True}:
        return T
    return F if seen == {False} else U


def ref_rule(
    rule_id: str,
    by_id: dict[str, dict[str, Any]],
    facts: dict[str, Fact],
    reading: str | None = None,
) -> tuple[TriValue, TriValue, list[dict[str, Any]]]:
    """(bound, value, formula parts) by the DS5b-exact rule, level by level."""
    rule = by_id[rule_id]
    if reading is None:
        trigger = rule["trigger"]
    else:
        trigger = next(i["trigger"] for i in rule["interpretations"] if i["id"] == reading)
    parts = [trigger]
    bound = T
    if rule["binding"] is not None:
        _, bound, binding_parts = ref_rule(rule["binding"], by_id, facts)
        parts += binding_parts
    if bound is F:
        return F, F, parts
    kleene = k_and([bound, ref_kleene(trigger, facts)])
    if kleene is not U:
        return bound, kleene, parts
    whole = all_(*parts)
    names = ref_unknowns(whole, facts)
    counts = Counter(x["fact"] for x in ref_leaves(whole))
    if all(counts[n] == 1 for n in names) or len(names) > MAX_RELEVANCE_FACTS:
        return bound, U, parts
    return bound, ref_brute(whole, facts), parts


# ---- Seeded random formulas -------------------------------------------------------------

NAMES = tuple(f"test.p{i}" for i in range(8))


def random_leaf(rng: random.Random, repeat: list[str]) -> dict[str, Any]:
    """A leaf, biased towards the repeated names; about a third carry a min_grade."""
    name = rng.choice(repeat) if rng.random() < 0.45 else rng.choice(NAMES)
    return f_(name, rng.choice(GRADES) if rng.random() < 0.35 else None)


def random_expr(rng: random.Random, repeat: list[str], depth: int, max_depth: int) -> dict:
    """A random all/any/not expression whose nesting depth is at most max_depth."""
    if depth >= max_depth or rng.random() < 0.3:
        return random_leaf(rng, repeat)
    kind = rng.choice(("all", "any", "not"))
    if kind == "not":
        return not_(random_expr(rng, repeat, depth + 1, max_depth))
    children = [random_expr(rng, repeat, depth + 1, max_depth) for _ in range(rng.randint(2, 3))]
    return all_(*children) if kind == "all" else any_(*children)


def random_facts(rng: random.Random) -> dict[str, Fact]:
    """Each name absent, UNKNOWN, or TRUE/FALSE at a random grade."""
    facts: dict[str, Fact] = {}
    for name in NAMES:
        pick = rng.random()
        if pick < 0.35:
            continue
        if pick < 0.55:
            facts[name] = fact_of(U)
        else:
            facts[name] = fact_of(rng.choice((T, F)), rng.choice(GRADES))
    return facts


def random_case(rng: random.Random, case: int) -> tuple[list[dict[str, Any]], dict[str, Fact]]:
    """Rules TEST-EM (top; a trigger or two readings), maybe TEST-EB and TEST-EA (chain).

    One or two names are repeated across leaves, the binding rules included. Every
    fourth case forces a partly readable fact: one leaf without min_grade and one at
    verified, the fact supplied TRUE or FALSE below verified.
    """
    repeat = rng.sample(NAMES, rng.choice((1, 2)))
    facts = random_facts(rng)

    def trigger() -> dict[str, Any]:
        expr = random_expr(rng, repeat, 1, 4)
        if case % 4 == 0:
            name = repeat[0]
            pair = [f_(name), f_(name, "verified"), expr]
            rng.shuffle(pair)
            expr = all_(*pair) if rng.random() < 0.5 else any_(*pair)
            facts[name] = fact_of(rng.choice((T, F)), rng.choice(GRADES[:3]))
        return expr

    rules: list[dict[str, Any]] = []
    binding = None
    pick = rng.random()
    if pick < 0.5:
        if pick < 0.2:
            rules.append(rule_dict("TEST-EA", trigger()))
            rules.append(rule_dict("TEST-EB", trigger(), binding="TEST-EA"))
        else:
            rules.append(rule_dict("TEST-EB", trigger()))
        binding = "TEST-EB"
    if rng.random() < 0.2:
        rules.append(
            rule_dict("TEST-EM", binding=binding, interpretations=readings(trigger(), trigger()))
        )
    else:
        rules.append(rule_dict("TEST-EM", trigger(), binding=binding))
    return rules, facts


def seeded_cases() -> Iterator[tuple[list[dict[str, Any]], dict[str, Fact]]]:
    """The 2,000 seeded cases."""
    rng = random.Random(SEED)
    for case in range(CASES):
        yield random_case(rng, case)


def reading_ids(top: dict[str, Any]) -> list[str | None]:
    """[None] for a rule with a trigger, else its reading ids."""
    if "interpretations" not in top:
        return [None]
    return [i["id"] for i in top["interpretations"]]


def test_seeded_value_equals_reference(monkeypatch: pytest.MonkeyPatch) -> None:
    """2,000 seeded cases with repeated leaves: value and bound equal the reference;
    the enumerated unknown set equals outcomes' unknown set; the evaluator's formula
    equals outcomes._formula."""
    calls: list[tuple[AllExpr, tuple[str, ...]]] = []
    real_exact = evaluator._exact

    def spy(formula: AllExpr, facts: Any, unknowns: tuple[str, ...]) -> TriValue:
        calls.append((formula, unknowns))
        return real_exact(formula, facts, unknowns)

    monkeypatch.setattr(evaluator, "_exact", spy)
    resolved = exact_unknown = bound_cases = reading_cases = spied = 0
    for case, (rules, facts) in enumerate(seeded_cases()):
        pack = make_pack(rules)
        by_id = {r["id"]: r for r in rules}
        top = by_id["TEST-EM"]
        bound_cases += top["binding"] is not None
        for reading in reading_ids(top):
            reading_cases += reading is not None
            bound, value, parts = ref_rule("TEST-EM", by_id, facts, reading)
            calls.clear()
            evaluation, formula = _evaluate_with_formula("TEST-EM", pack, facts, reading)
            assert (evaluation.bound, evaluation.value) == (bound, value), (case, reading)
            assert formula == _formula("TEST-EM", pack, reading), (case, reading)
            assert formula == AllExpr.model_validate(all_(*parts)), (case, reading)
            whole = all_(*parts)
            if evaluation.trigger is not None:
                assert _formula_unknowns(formula, facts) == _unknown_facts(evaluation), case
            top_calls = [u for f, u in calls if f == formula]
            if top_calls:
                spied += 1
                assert top_calls == [_unknown_facts(evaluation)], case
            kleene = k_and([bound, ref_kleene(whole, facts)]) if bound is not F else F
            resolved += kleene is U and value is not U
            exact_unknown += value is U and ref_brute(whole, facts) is U
    assert bound_cases >= 800 and reading_cases >= 600
    assert resolved >= 100 and spied >= 300 and exact_unknown >= 300


def test_seeded_kleene_never_opposite_of_exact() -> None:
    """Property replacing the runtime guard: on every seeded case, the exact value (the
    code's _exact and the reference) is never the opposite of a definite Kleene value.
    Where the formula qualifies, Kleene equals the exact value."""
    partly = qualifying = 0
    for case, (rules, facts) in enumerate(seeded_cases()):
        pack = make_pack(rules)
        top = next(r for r in rules if r["id"] == "TEST-EM")
        for reading in reading_ids(top):
            _, formula = _evaluate_with_formula("TEST-EM", pack, facts, reading)
            whole = formula.model_dump(mode="json", by_alias=True, exclude_none=True)
            names = _formula_unknowns(formula, facts)
            assert names == ref_unknowns(whole, facts), case
            exact = _exact(formula, facts, names)
            assert exact is ref_brute(whole, facts), case
            kleene = ref_kleene(whole, facts)
            if kleene is not U:
                assert exact in (kleene, U), case
                partly += exact is U
            counts = Counter(x["fact"] for x in ref_leaves(whole))
            if all(counts[n] == 1 for n in names):
                qualifying += 1
                assert kleene is exact, case
    assert partly >= 100 and qualifying >= 300


def test_seeded_invariant_insufficient_always_asks() -> None:
    """Section 2 invariant on every seeded case: INSUFFICIENT_FACTS, not capped, asks."""
    insufficient = 0
    for rules, facts in seeded_cases():
        result = assess_rule("TEST-EM", make_pack(rules), facts)
        check_invariant(result)
        insufficient += result.outcome == Outcome.INSUFFICIENT_FACTS
    assert insufficient >= 300


# ---- Hand cases ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def pack() -> RulePack:
    """Every hand-written rule."""
    return make_pack(
        [
            rule_dict("TEST-SEL", selector(P, H, G)),
            rule_dict("TEST-AXY", selector(A, X, Y)),
            # Binding cases: P repeated across the binding and the trigger.
            rule_dict("TEST-B1", all_(any_(f_(P), f_(X)), any_(not_(f_(P)), f_(Y)))),
            rule_dict("TEST-R1", any_(f_(P), f_(Q)), binding="TEST-B1"),
            rule_dict("TEST-B2", f_(P)),
            rule_dict("TEST-R2", all_(not_(f_(P)), f_(Q)), binding="TEST-B2"),
            rule_dict("TEST-B3", any_(f_(P), not_(f_(P)))),
            rule_dict("TEST-R3", all_(f_(P), not_(f_(P))), binding="TEST-B3"),
            rule_dict("TEST-B4", selector(P, H, G)),
            rule_dict("TEST-R4", selector(P, H, G), binding="TEST-B4"),
            # Readings.
            rule_dict("TEST-RD", interpretations=readings(selector(P, H, G), f_(P))),
            rule_dict("TEST-RD2", interpretations=readings(selector(P, H, G), f_(H))),
            # Partly readable facts.
            rule_dict("TEST-PRA", any_(f_(A), f_(A, "verified"))),
            rule_dict("TEST-PRN", all_(f_(A), not_(f_(A, "verified")))),
            # Past the cap: 13 distinct unknown facts, P in two leaves.
            rule_dict("TEST-CAP", any_(any_(f_(P), not_(f_(P))), all_(*(f_(n) for n in K)))),
        ]
    )


def test_selector_agreeing_branches_applies(pack: RulePack) -> None:
    """(P and H) or (not P and G), H and G TRUE, P unknown: exact TRUE, APPLIES, no question."""
    facts = {H: fact_of(T), G: fact_of(T)}
    result = assess_rule("TEST-SEL", pack, facts)
    assert result.outcome == Outcome.APPLIES
    assert result.questions == ()
    assert result.evaluation is not None and result.evaluation.value is T
    check_invariant(result)


def test_selector_differing_branches_asks_only_p(pack: RulePack) -> None:
    """H FALSE and G TRUE: UNKNOWN, INSUFFICIENT_FACTS asking only P."""
    result = assess_rule("TEST-SEL", pack, {H: fact_of(F), G: fact_of(T)})
    assert result.outcome == Outcome.INSUFFICIENT_FACTS
    assert result.questions == (missing(P),)
    check_invariant(result)


@pytest.mark.parametrize(
    ("x", "y", "outcome", "questions"),
    [
        (T, T, Outcome.APPLIES, ()),
        (F, F, Outcome.DOES_NOT_APPLY, ()),
        (T, F, Outcome.INSUFFICIENT_FACTS, (A,)),
        (F, T, Outcome.INSUFFICIENT_FACTS, (A,)),
    ],
)
def test_two_branch_selector(
    pack: RulePack, x: TriValue, y: TriValue, outcome: Outcome, questions: tuple[str, ...]
) -> None:
    """(A and X) or (not A and Y), A unknown: decided when X and Y agree, else asks A."""
    result = assess_rule("TEST-AXY", pack, {X: fact_of(x), Y: fact_of(y)})
    assert result.outcome == outcome
    assert result.questions == tuple(missing(n) for n in questions)
    check_invariant(result)


def test_binding_exact_false_not_bound(pack: RulePack) -> None:
    """Binding (P or X) and (not P or Y), X and Y FALSE: exact FALSE (Kleene UNKNOWN).
    The trigger is skipped: DOES_NOT_APPLY, NOT_BOUND."""
    result = assess_rule("TEST-R1", pack, {X: fact_of(F), Y: fact_of(F), Q: fact_of(T)})
    assert (result.outcome, result.reason) == (Outcome.DOES_NOT_APPLY, Reason.NOT_BOUND)
    assert result.binding_unresolved is False
    assert result.evaluation is not None
    assert (result.evaluation.bound, result.evaluation.trigger) == (F, None)


def test_binding_unknown_value_false_unresolved(pack: RulePack) -> None:
    """Binding P, trigger (not P and Q), Q TRUE: bound UNKNOWN, value exact FALSE.
    The rule fails however the binding is confirmed: TEST_NOT_MET, binding_unresolved."""
    result = assess_rule("TEST-R2", pack, {Q: fact_of(T)})
    assert (result.outcome, result.reason) == (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET)
    assert result.binding_unresolved is True
    assert result.evaluation is not None
    assert (result.evaluation.bound, result.evaluation.value) == (U, F)
    assert result.decisive_facts == ()


def test_binding_exact_true_test_not_met(pack: RulePack) -> None:
    """Binding (P or not P): exact TRUE, so bound is TRUE. Trigger (P and not P): FALSE.
    TEST_NOT_MET with the binding resolved."""
    result = assess_rule("TEST-R3", pack, {})
    assert (result.outcome, result.reason) == (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET)
    assert result.binding_unresolved is False
    assert result.evaluation is not None
    assert (result.evaluation.bound, result.evaluation.value) == (T, F)


def test_binding_and_trigger_same_selector_applies(pack: RulePack) -> None:
    """The selector as binding and trigger, H and G TRUE: bound TRUE, value TRUE, APPLIES."""
    result = assess_rule("TEST-R4", pack, {H: fact_of(T), G: fact_of(T)})
    assert result.outcome == Outcome.APPLIES
    assert result.evaluation is not None
    assert (result.evaluation.bound, result.evaluation.value) == (T, T)
    assert result.decisive_facts == (G, H)


def test_reading_becomes_exact_unsettled(pack: RulePack) -> None:
    """reading_a (the selector) is exact TRUE and applies; reading_b (P) asks P: UNSETTLED."""
    result = assess_rule("TEST-RD", pack, {H: fact_of(T), G: fact_of(T)})
    assert result.outcome == Outcome.UNSETTLED
    first, second = result.interpretations
    assert (first.outcome, first.questions) == (Outcome.APPLIES, ())
    assert (second.outcome, second.questions) == (Outcome.INSUFFICIENT_FACTS, (missing(P),))
    check_invariant(result)


def test_reading_becomes_exact_agrees(pack: RulePack) -> None:
    """reading_a exact TRUE, reading_b H TRUE: both apply; shared decisive fact H."""
    result = assess_rule("TEST-RD2", pack, {H: fact_of(T), G: fact_of(T)})
    assert (result.outcome, result.readings_agree) == (Outcome.APPLIES, True)
    assert result.interpretations[0].decisive_facts == (G, H)
    assert result.decisive_facts == (H,)


def test_decisive_facts_on_exact_true(pack: RulePack) -> None:
    """D2 on an exact TRUE: removing H or G re-runs the same computation and gives UNKNOWN."""
    facts = {H: fact_of(T), G: fact_of(T)}
    result = assess_rule("TEST-SEL", pack, facts)
    assert result.decisive_facts == (G, H)
    assert evaluate_rule("TEST-SEL", pack, {G: fact_of(T)}).value is U
    assert evaluate_rule("TEST-SEL", pack, {H: fact_of(T)}).value is U


def test_conditional_exact_value_on_suspected_fact(pack: RulePack) -> None:
    """H TRUE suspected, G TRUE, P unknown: exact TRUE rests on H. CONDITIONAL."""
    result = assess_rule("TEST-SEL", pack, {H: fact_of(T, "suspected"), G: fact_of(T)})
    assert result.outcome == Outcome.CONDITIONAL
    assert result.direction == Direction.APPLIES_IF_CONFIRMED
    assert result.facts_to_confirm == (H,)
    assert result.decisive_facts == (G, H)
    assert result.relevance_capped is False


def test_partly_readable_kleene_true_stands(pack: RulePack) -> None:
    """any(A, A@verified), A TRUE at declared: the first leaf accepts declared evidence,
    so Kleene TRUE stands although the S4 completion A FALSE gives FALSE. APPLIES."""
    result = assess_rule("TEST-PRA", pack, {A: fact_of(T, "declared")})
    assert result.outcome == Outcome.APPLIES
    assert result.decisive_facts == (A,)


def test_partly_readable_kleene_unknown_exact_false(pack: RulePack) -> None:
    """all(A, not A@verified), A TRUE at declared: Kleene UNKNOWN, exact FALSE (A TRUE
    gives FALSE in the second leaf, A FALSE in the first). DOES_NOT_APPLY.

    Today's UNKNOWN had no relevant fact: no question. Varying only the leaves that read
    UNKNOWN would keep that UNKNOWN, and so break the invariant.
    """
    facts = {A: fact_of(T, "declared")}
    assert relevant_facts("TEST-PRN", pack, facts) == ()
    result = assess_rule("TEST-PRN", pack, facts)
    assert (result.outcome, result.reason) == (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET)
    assert result.binding_unresolved is False
    assert result.decisive_facts == ()
    assert result.evaluation is not None and result.evaluation.value is F


def test_past_the_cap_keeps_kleene(pack: RulePack) -> None:
    """13 distinct unknown facts, P in two leaves: exact would be TRUE, but past the cap
    the Kleene UNKNOWN is kept. INSUFFICIENT_FACTS, capped, every unknown asked, no error."""
    rule = next(r for r in pack.rules if r.id == "TEST-CAP")
    assert rule.trigger is not None
    expr = rule.trigger.model_dump(mode="json", by_alias=True, exclude_none=True)
    assert len(ref_unknowns(expr, {})) == 13
    assert ref_brute(expr, {}) is T
    assert evaluate_rule("TEST-CAP", pack, {}).value is U
    result = assess_rule("TEST-CAP", pack, {})
    assert result.outcome == Outcome.INSUFFICIENT_FACTS
    assert result.relevance_capped is True
    assert result.questions == tuple(missing(n) for n in sorted((P, *K)))


def test_hand_cases_invariant(pack: RulePack) -> None:
    """The section 2 invariant on every hand rule over a grid of fact values."""
    names = (P, H, G, Q, A, X, Y)
    rng = random.Random(SEED)
    for _ in range(200):
        facts = {
            n: fact_of(rng.choice((T, F, U)), rng.choice(GRADES))
            for n in names
            if rng.random() < 0.6
        }
        for rule in pack.rules:
            if rule.id.startswith("TEST-B"):
                continue
            check_invariant(assess_rule(rule.id, pack, facts))


def test_exact_refuses_an_unknown_completion(
    pack: RulePack, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every completion must be TRUE or FALSE; one that reads UNKNOWN raises."""
    formula = _formula("TEST-SEL", pack, None)
    monkeypatch.setattr(evaluator, "_leaf_value", lambda leaf, facts: (U, LeafReason.MISSING))
    with pytest.raises(EvaluationError, match="UNKNOWN"):
        _exact(formula, {}, (G, H, P))

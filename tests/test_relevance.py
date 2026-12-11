"""Tests for DS4c-0: exact relevance shortcut and a contained relevance cap (src/core).

Every rule and fact here is synthetic (regime TEST, example.org URLs, "test." fact names),
except T11, which loads the real pack in rules/ and checks only the shape of its formulas.
Expected values are written out literally, never computed by the code under test; T1
compares the shortcut with the existing truth table on seeded random formulas.
"""

import random
from collections import Counter
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import RULES_TODAY
from pydantic import ValidationError

from core import outcomes
from core.diff import ChangedFact, RuleChange, _compare_rule
from core.evaluator import Fact, TriValue
from core.outcomes import (
    Direction,
    InterpretationOutcome,
    Outcome,
    OutcomeError,
    Question,
    QuestionKind,
    RuleOutcome,
    _formula,
    _qualifies,
    _Reading,
    _relevance,
    _relevant,
    _unknown_facts,
    assess_rule,
    relevant_facts,
)
from core.render import render_memo
from core.results import ExemptionResult, assess_rule_final, assess_subject
from core.rules import AllExpr, AnyExpr, FactExpr, NotExpr, Rule, RulePack, load_rule_pack
from core.templates import INTERPRETATION_RELEVANCE_CAPPED

REPO = Path(__file__).resolve().parent.parent
REAL_TODAY = RULES_TODAY
LAST_VERIFIED = date(2026, 11, 1)
EFFECTIVE_FROM = date(2026, 1, 1)
AS_OF = date(2026, 6, 1)
SOURCE_URL = "https://example.org/test-source-1"
ZERO_HASH = "sha256:" + "0" * 64
SEED = 20261203
CASES = 2000

T = TriValue.TRUE
F = TriValue.FALSE
U = TriValue.UNKNOWN

A, B, C, D = "test.alpha", "test.beta", "test.gamma", "test.delta"
K = tuple(f"test.k{i:02d}" for i in range(1, 14))  # 13 names; k13 repeats in REPEAT rules
X = tuple(f"test.x{i:02d}" for i in range(1, 14))
WIDE_18 = tuple(f"test.w{i:02d}" for i in range(1, 19))

GRADES = ("suspected", "declared", "documented", "verified")

CAPPED_LINE = (
    "- [{id}] v0 did not narrow this list: it shows every unknown fact the rule reads,"
    " not only those that could change the result."
)
EXEMPTION_CAPPED_LINE = (
    "- [{id}] For exemption [{ex_id}], v0 did not narrow this list: it shows every unknown"
    " fact the exemption reads, not only those that could change its result."
)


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


def repeat13(names: tuple[str, ...]) -> dict[str, Any]:
    """all(n01..n12, n13, n13): 13 distinct facts, the 13th in two leaves."""
    return all_(*(f_(n) for n in names), f_(names[12]))


def rule_dict(
    rule_id: str,
    trigger: dict[str, Any] | None = None,
    binding: str | None = None,
    interpretations: list[dict[str, Any]] | None = None,
    unless: list[str] | None = None,
) -> dict[str, Any]:
    """A minimal synthetic TEST- rule as a dict."""
    rule: dict[str, Any] = {
        "id": rule_id,
        "version": "1.0.0",
        "regime": "TEST",
        "title": "Synthetic relevance test rule",
        "law_status": "in_force",
        "applies_to": "model",
        "binding": binding,
        "effect": "TEST_EFFECT",
        "unless": unless or [],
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


def make_pack(rules: list[dict[str, Any]]) -> RulePack:
    """A pack built in memory (no files; the loader's reference checks are not needed here)."""
    return RulePack(rules=tuple(Rule.model_validate(r) for r in rules), warnings=())


def readings(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, Any]]:
    """Two interpretations, reading_a and reading_b, with the given triggers."""
    return [
        {"id": "reading_a", "summary": "Test reading A.", "trigger": a},
        {"id": "reading_b", "summary": "Test reading B.", "trigger": b},
    ]


def missing(name: str) -> Question:
    """A MISSING question for name."""
    return Question(fact=name, kind=QuestionKind.MISSING, current_grade=None, required_grade=None)


def section(memo: str, rule_id: str) -> list[str]:
    """The statement lines of the "### [rule_id]" section of a memo, without its
    sub-headings and blank lines."""
    found: list[str] = []
    inside = False
    for line in memo.split("\n"):
        if line.startswith("#### "):
            continue
        if line.startswith("#"):
            inside = line.startswith(f"### [{rule_id}] ")
        elif line and inside:
            found.append(line)
    return found


# ---- T1: property test ------------------------------------------------------------------

NAMES = tuple(f"test.p{i}" for i in range(8))


def random_leaf(rng: random.Random) -> dict[str, Any]:
    """A leaf over one of eight names; about a third carry a random min_grade."""
    name = rng.choice(NAMES)
    return f_(name, rng.choice(GRADES) if rng.random() < 0.35 else None)


def random_expr(rng: random.Random, depth: int, max_depth: int) -> dict[str, Any]:
    """A random all/any/not expression whose nesting depth is at most max_depth."""
    if depth >= max_depth or rng.random() < 0.3:
        return random_leaf(rng)
    kind = rng.choice(("all", "any", "not"))
    if kind == "not":
        return not_(random_expr(rng, depth + 1, max_depth))
    children = [random_expr(rng, depth + 1, max_depth) for _ in range(rng.randint(1, 3))]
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


def dict_leaves(expr: dict[str, Any]) -> Iterator[str]:
    """Every fact name in a rule-file expression dict (independent of the code under test)."""
    if "fact" in expr:
        yield expr["fact"]
    elif "not" in expr:
        yield from dict_leaves(expr["not"])
    else:
        for child in expr.get("all", expr.get("any", [])):
            yield from dict_leaves(child)


def random_case(rng: random.Random, forced: bool) -> tuple[RulePack, dict[str, Fact], Counter]:
    """One case: a pack holding TEST-PM (and maybe its binding TEST-PB), facts, leaf counts.

    A forced case puts one name in two leaves, one with no min_grade and one with
    min_grade verified, and supplies that name TRUE or FALSE below verified.
    """
    facts = random_facts(rng)
    if forced:
        name = rng.choice(NAMES)
        pair = [f_(name), f_(name, "verified"), random_expr(rng, 2, 4)]
        rng.shuffle(pair)
        trigger = all_(*pair) if rng.random() < 0.5 else any_(*pair)
        facts[name] = fact_of(rng.choice((T, F)), rng.choice(GRADES[:3]))
    else:
        trigger = random_expr(rng, 1, 4)
    rules = []
    leaves = list(dict_leaves(trigger))
    binding = None
    if rng.random() < 0.5:
        bind_trigger = random_expr(rng, 1, 4)
        rules.append(rule_dict("TEST-PB", bind_trigger))
        leaves += list(dict_leaves(bind_trigger))
        binding = "TEST-PB"
    rules.append(rule_dict("TEST-PM", trigger, binding=binding))
    return make_pack(rules), facts, Counter(leaves)


def test_t1_shortcut_equals_truth_table(monkeypatch: pytest.MonkeyPatch) -> None:
    """2,000 seeded random cases: the shortcut runs exactly when F3 holds, and then
    gives the same facts as the existing truth table."""
    rng = random.Random(SEED)
    calls: list[int] = []
    real_shortcut = outcomes._shortcut

    def spy(*args: Any, **kwargs: Any) -> tuple[str, ...]:
        calls.append(1)
        return real_shortcut(*args, **kwargs)

    monkeypatch.setattr(outcomes, "_shortcut", spy)
    forced_count = shortcut_count = fallback_count = multi_count = partial_count = 0
    for case in range(CASES):
        forced = case % 4 == 0
        forced_count += forced
        pack, facts, counts = random_case(rng, forced)
        reading = _Reading("TEST-PM", pack, None)
        evaluation = reading.evaluate(facts)
        unknowns = _unknown_facts(evaluation)
        f3 = all(counts[name] == 1 for name in unknowns)
        assert _qualifies(reading.formula(), unknowns) is f3, case
        calls.clear()
        result = _relevance(reading, facts, evaluation)
        assert bool(calls) is f3, case
        assert result.capped is False, case
        if f3:
            shortcut_count += 1
            assert result.facts == _relevant(reading.evaluate, facts, unknowns), case
            multi_count += len(unknowns) >= 2
            partial_count += 0 < len(result.facts) < len(unknowns)
        else:
            fallback_count += 1
    assert forced_count >= CASES // 4
    assert shortcut_count >= 300 and fallback_count >= 300
    # The comparison means something: several unknowns, some relevant and some not.
    assert multi_count >= 250 and partial_count >= 30


def test_t1_forced_cases_never_take_the_shortcut_when_unknown() -> None:
    """A fact known in one leaf and below min_grade in another names two leaves (F3)."""
    pack = make_pack([rule_dict("TEST-PM", all_(f_(A), f_(A, "verified"), f_(B)))])
    reading = _Reading("TEST-PM", pack, None)
    facts = {A: fact_of(T, "declared")}
    evaluation = reading.evaluate(facts)
    assert _unknown_facts(evaluation) == (A, B)
    assert _qualifies(reading.formula(), (A, B)) is False


# ---- T2: hand cases ---------------------------------------------------------------------


@pytest.fixture(scope="module")
def pack() -> RulePack:
    """Every hand-written rule used by T2-T10."""
    return make_pack(
        [
            rule_dict("TEST-ANY18", any_(*(f_(n) for n in WIDE_18))),
            rule_dict("TEST-XANY", all_(f_(A), any_(f_(B), f_(C)))),
            rule_dict("TEST-NOTOR", not_(any_(f_(A), f_(B)))),
            rule_dict("TEST-BIND", any_(f_(C), f_(D))),
            rule_dict("TEST-BOUND", f_(A), binding="TEST-BIND"),
            rule_dict("TEST-BIND1", f_(C)),
            rule_dict(
                "TEST-SPLITB",
                binding="TEST-BIND1",
                interpretations=readings(f_(A), all_(f_(A), f_(B))),
            ),
            rule_dict("TEST-TWOLEAF", all_(f_(A), f_(A, "verified"), f_(B))),
            rule_dict("TEST-REPEAT13", repeat13(K)),
            rule_dict("TEST-SPLITCAP", interpretations=readings(repeat13(K), f_(A))),
            rule_dict("TEST-AGREECAP", interpretations=readings(repeat13(K), all_(f_(A), f_(B)))),
            rule_dict("TEST-PLAIN", f_(A)),
        ]
    )


def test_t2_any_of_eighteen_unknowns(pack: RulePack) -> None:
    """any of 18 unknown facts: every one is relevant, and nothing is capped."""
    result = assess_rule("TEST-ANY18", pack, {})
    assert result.outcome == Outcome.INSUFFICIENT_FACTS
    assert result.questions == tuple(missing(n) for n in WIDE_18)
    assert result.relevance_capped is False
    assert relevant_facts("TEST-ANY18", pack, {}) == WIDE_18


def test_t2_all_with_a_false_child(pack: RulePack) -> None:
    """all(alpha, any(beta, gamma)) with alpha FALSE: no unknown fact is relevant."""
    assert relevant_facts("TEST-XANY", pack, {A: fact_of(F)}) == ()
    assert relevant_facts("TEST-XANY", pack, {A: fact_of(T)}) == (B, C)
    assert relevant_facts("TEST-XANY", pack, {C: fact_of(T)}) == (A,)


def test_t2_not_over_or(pack: RulePack) -> None:
    """not(any(alpha, beta)): alpha matters while beta is FALSE, not once beta is TRUE."""
    assert relevant_facts("TEST-NOTOR", pack, {B: fact_of(F)}) == (A,)
    assert relevant_facts("TEST-NOTOR", pack, {B: fact_of(T)}) == ()
    assert relevant_facts("TEST-NOTOR", pack, {}) == (A, B)


def test_t2_binding_with_its_own_facts(pack: RulePack) -> None:
    """A binding's facts count: they sit in the same AND as the rule's trigger."""
    assert relevant_facts("TEST-BOUND", pack, {}) == (A, D, C)  # sorted by name
    assert relevant_facts("TEST-BOUND", pack, {D: fact_of(T)}) == (A,)
    assert relevant_facts("TEST-BOUND", pack, {C: fact_of(F)}) == (A, D)
    assert relevant_facts("TEST-BOUND", pack, {A: fact_of(F)}) == ()


def test_t2_interpretation_trigger_under_binding(pack: RulePack) -> None:
    """An interpretation's trigger replaces the rule's at the top only; the binding stays."""
    assert relevant_facts("TEST-SPLITB", pack, {}, "reading_b") == (A, B, C)
    assert relevant_facts("TEST-SPLITB", pack, {}, "reading_a") == (A, C)
    assert relevant_facts("TEST-SPLITB", pack, {C: fact_of(F)}, "reading_b") == ()
    formula = _formula("TEST-SPLITB", pack, "reading_b")
    assert formula == AllExpr(
        all=(AllExpr(all=(FactExpr(fact=A), FactExpr(fact=B))), FactExpr(fact=C))
    )


def test_t2_known_and_below_grade_falls_back(
    pack: RulePack, monkeypatch: pytest.MonkeyPatch
) -> None:
    """alpha readable in one leaf and below grade in another: the truth table decides."""
    calls: list[int] = []
    monkeypatch.setattr(outcomes, "_shortcut", lambda *a, **k: calls.append(1) or ())
    facts = {A: fact_of(T, "declared")}
    assert relevant_facts("TEST-TWOLEAF", pack, facts) == (A, B)
    result = assess_rule("TEST-TWOLEAF", pack, facts)
    assert calls == []
    assert result.relevance_capped is False
    assert result.questions == (
        Question(
            fact=A,
            kind=QuestionKind.NEEDS_STRONGER_EVIDENCE,
            current_grade="declared",
            required_grade="verified",
        ),
        missing(B),
    )


def test_t2_formula_shapes() -> None:
    """The formula is AND(trigger, binding trigger, ...) built from the pack (F2)."""
    pack = make_pack(
        [
            rule_dict("TEST-ROOT", f_(D)),
            rule_dict("TEST-MID", not_(f_(C)), binding="TEST-ROOT"),
            rule_dict("TEST-LEAF", any_(f_(A), f_(B)), binding="TEST-MID"),
        ]
    )
    assert _formula("TEST-LEAF", pack, None) == AllExpr(
        all=(
            AnyExpr(any=(FactExpr(fact=A), FactExpr(fact=B))),
            NotExpr(**{"not": FactExpr(fact=C)}),
            FactExpr(fact=D),
        )
    )
    assert _formula("TEST-ROOT", pack, None) == AllExpr(all=(FactExpr(fact=D),))


# ---- T3 (in tests/test_outcomes.py) and T4: CONDITIONAL capped --------------------------


def test_t4_conditional_capped(pack: RulePack) -> None:
    """Removing 13 suspected facts (one in two leaves) passes the cap: every removed
    unknown fact is to be confirmed, and the result is marked."""
    facts = {n: fact_of(T, "suspected") for n in K}
    result = assess_rule("TEST-REPEAT13", pack, facts)
    assert result.outcome == Outcome.CONDITIONAL
    assert result.direction == Direction.APPLIES_IF_CONFIRMED
    assert result.facts_to_confirm == K
    assert result.decisive_facts == K
    assert result.relevance_capped is True


def test_t4_conditional_capped_keeps_only_suspected(pack: RulePack) -> None:
    """Facts left unknown on purpose are not to be confirmed; only removed suspected ones."""
    facts = {n: fact_of(T, "suspected") for n in K[1:]}
    facts[K[0]] = fact_of(T)
    result = assess_rule("TEST-REPEAT13", pack, facts)
    assert result.outcome == Outcome.CONDITIONAL
    assert result.facts_to_confirm == K[1:]
    assert result.relevance_capped is False  # 12 unknowns: the truth table runs


# ---- T5: UNSETTLED with one capped reading ------------------------------------------------


def test_t5_unsettled_with_capped_reading(pack: RulePack) -> None:
    """One reading capped, the other APPLIES: UNSETTLED, and the rule is marked."""
    result = assess_rule("TEST-SPLITCAP", pack, {A: fact_of(T)})
    assert result.outcome == Outcome.UNSETTLED
    assert [i.relevance_capped for i in result.interpretations] == [True, False]
    assert result.relevance_capped is True


def test_t5_agreeing_readings_carry_the_marker(pack: RulePack) -> None:
    """Readings that agree (both INSUFFICIENT) carry the marker if any reading is capped."""
    result = assess_rule("TEST-AGREECAP", pack, {})
    assert result.outcome == Outcome.INSUFFICIENT_FACTS
    assert result.readings_agree is True
    assert [i.relevance_capped for i in result.interpretations] == [True, False]
    assert result.relevance_capped is True
    assert result.questions == tuple(missing(n) for n in sorted((A, B, *K)))


def test_t5_unsettled_capped_prints_no_capped_line(pack: RulePack) -> None:
    """An UNSETTLED rule has no rule-level list, so the rule-level capped line is not
    printed; the marker stays in the result. The capped interpretation's own line (W16,
    DS6b) is printed once, directly above that interpretation's missing-fact lines."""
    facts = {A: fact_of(T)}
    result = assess_subject("TEST-SUBJ-001", "model", pack, facts, as_of=AS_OF)
    by_id = {r.rule_id: r for regime in result.regimes for r in regime.rules}
    assert by_id["TEST-SPLITCAP"].base.relevance_capped is True
    memo = render_memo(result, pack, facts)
    lines = section(memo, "TEST-SPLITCAP")
    assert lines[0].startswith("- [TEST-SPLITCAP] Result: UNSETTLED.")
    assert CAPPED_LINE.format(id="TEST-SPLITCAP") not in lines
    w16 = INTERPRETATION_RELEVANCE_CAPPED.format(id="TEST-SPLITCAP", name="reading a")
    assert lines.count(w16) == 1
    assert lines[lines.index(w16) + 1].startswith(
        "- [TEST-SPLITCAP] Missing fact under the reading a interpretation: "
    )


# ---- T6: containment ----------------------------------------------------------------------


def test_t6_capped_rule_does_not_stop_others() -> None:
    """assess_subject returns both a capped rule and an ordinary rule."""
    pack = make_pack([rule_dict("TEST-REPEAT13", repeat13(K)), rule_dict("TEST-PLAIN", f_(A))])
    result = assess_subject("TEST-SUBJ-001", "model", pack, {A: fact_of(T)}, as_of=AS_OF)
    rules = {r.rule_id: r for regime in result.regimes for r in regime.rules}
    assert sorted(rules) == ["TEST-PLAIN", "TEST-REPEAT13"]
    assert rules["TEST-PLAIN"].outcome == Outcome.APPLIES
    assert rules["TEST-REPEAT13"].outcome == Outcome.INSUFFICIENT_FACTS
    assert rules["TEST-REPEAT13"].base.relevance_capped is True
    assert rules["TEST-REPEAT13"].base.questions == tuple(missing(n) for n in K)


# ---- T7: exemptions -----------------------------------------------------------------------


@pytest.fixture(scope="module")
def ex_pack() -> RulePack:
    """A rule with a capped exemption, and a rule whose exemption has a capped carve-back."""
    return make_pack(
        [
            rule_dict("TEST-EXR", f_(A), unless=["TEST-EXC"]),
            rule_dict("TEST-EXR2", f_(A), unless=["TEST-EXA"]),
            rule_dict("TEST-EXA", f_(B), unless=["TEST-EXC"]),
            rule_dict("TEST-EXC", repeat13(X)),
        ]
    )


def test_t7_capped_exemption(ex_pack: RulePack) -> None:
    """An INSUFFICIENT capped exemption is unresolved and marked; the memo says so first."""
    facts = {A: fact_of(T)}
    result = assess_rule_final("TEST-EXR", ex_pack, facts, as_of=AS_OF)
    (ex,) = result.exemptions
    assert ex.rule_id == "TEST-EXC"
    assert ex.unresolved is True and ex.applied is False
    assert ex.relevance_capped is True
    assert ex.questions == tuple(missing(n) for n in X)
    subject = assess_subject("TEST-SUBJ-001", "model", ex_pack, facts, as_of=AS_OF)
    lines = section(render_memo(subject, ex_pack, facts), "TEST-EXR")
    unresolved = lines.index(
        "- [TEST-EXR] Exemption [TEST-EXC] is not resolved on the facts supplied"
        " (INSUFFICIENT_FACTS), so it is not treated as applying."
    )
    assert lines[unresolved + 1] == EXEMPTION_CAPPED_LINE.format(id="TEST-EXR", ex_id="TEST-EXC")
    assert lines[unresolved + 2] == (
        "- [TEST-EXR] Open point for exemption [TEST-EXC]: missing fact test.x01 (not supplied)."
    )


def test_t7_capped_carve_back(ex_pack: RulePack) -> None:
    """An APPLIES exemption with a capped open carve-back is unresolved and marked."""
    facts = {A: fact_of(T), B: fact_of(T)}
    result = assess_rule_final("TEST-EXR2", ex_pack, facts, as_of=AS_OF)
    (ex,) = result.exemptions
    assert (ex.rule_id, ex.outcome) == ("TEST-EXA", Outcome.APPLIES)
    assert ex.unresolved is True
    assert ex.relevance_capped is True
    assert ex.questions == tuple(missing(n) for n in X)


def test_t7_uncapped_exemption_not_marked(ex_pack: RulePack) -> None:
    """With x13 supplied, the exemption takes the shortcut and is not marked."""
    facts = {A: fact_of(T), X[12]: fact_of(T)}
    result = assess_rule_final("TEST-EXR", ex_pack, facts, as_of=AS_OF)
    (ex,) = result.exemptions
    assert ex.relevance_capped is False
    assert ex.questions == tuple(missing(n) for n in X[:12])
    subject = assess_subject("TEST-SUBJ-001", "model", ex_pack, facts, as_of=AS_OF)
    memo = render_memo(subject, ex_pack, facts)
    assert "v0 did not narrow" not in memo


# ---- T8: memo -----------------------------------------------------------------------------


def test_t8_capped_line_before_questions() -> None:
    """RELEVANCE_CAPPED, word for word, immediately before the question lines."""
    pack = make_pack([rule_dict("TEST-REPEAT13", repeat13(K))])
    result = assess_subject("TEST-SUBJ-001", "model", pack, {}, as_of=AS_OF)
    lines = section(render_memo(result, pack, {}), "TEST-REPEAT13")
    assert lines[0].startswith("- [TEST-REPEAT13] Result: INSUFFICIENT_FACTS.")
    assert lines[1] == CAPPED_LINE.format(id="TEST-REPEAT13")
    assert lines[2] == "- [TEST-REPEAT13] Missing fact: test.k01 (not supplied)."
    assert sum("v0 did not narrow" in line for line in lines) == 1


def test_t8_capped_line_before_facts_to_confirm() -> None:
    """For a capped CONDITIONAL, the line comes immediately before Facts to confirm."""
    pack = make_pack([rule_dict("TEST-REPEAT13", repeat13(K))])
    facts = {n: fact_of(T, "suspected") for n in K}
    result = assess_subject("TEST-SUBJ-001", "model", pack, facts, as_of=AS_OF)
    lines = section(render_memo(result, pack, facts), "TEST-REPEAT13")
    capped = lines.index(CAPPED_LINE.format(id="TEST-REPEAT13"))
    assert lines[capped - 1].startswith("- [TEST-REPEAT13] Decisive facts")
    assert lines[capped + 1].startswith("- [TEST-REPEAT13] Facts to confirm: test.k01 ")


def test_t8_no_capped_line_when_not_capped() -> None:
    """The same rule with k13 supplied is not capped, and the line is absent."""
    pack = make_pack([rule_dict("TEST-REPEAT13", repeat13(K))])
    facts = {K[12]: fact_of(T)}
    result = assess_subject("TEST-SUBJ-001", "model", pack, facts, as_of=AS_OF)
    lines = section(render_memo(result, pack, facts), "TEST-REPEAT13")
    assert lines[1] == "- [TEST-REPEAT13] Missing fact: test.k01 (not supplied)."
    assert not any("v0 did not narrow" in line for line in lines)


# ---- T9: diff -----------------------------------------------------------------------------


def test_t9_rule_marker_is_a_detail_change() -> None:
    """Two results differing only in the rule's marker: a relevance_capped detail change."""
    pack = make_pack([rule_dict("TEST-REPEAT13", repeat13(K))])
    before = assess_rule_final("TEST-REPEAT13", pack, {}, as_of=AS_OF)
    after = before.model_copy(
        update={"base": before.base.model_copy(update={"relevance_capped": False})}
    )
    facts = (ChangedFact(fact=K[0], before=None, after=None, reads=()),)
    assert _compare_rule(before, after, facts) == (
        "detail",
        RuleChange(
            rule_id="TEST-REPEAT13", changed_fields=("relevance_capped",), changed_facts=facts
        ),
    )


def test_t9_exemption_marker_is_a_detail_change(ex_pack: RulePack) -> None:
    """Two results differing only in an exemption's marker: also relevance_capped."""
    before = assess_rule_final("TEST-EXR", ex_pack, {A: fact_of(T)}, as_of=AS_OF)
    (ex,) = before.exemptions
    after = before.model_copy(
        update={"exemptions": (ex.model_copy(update={"relevance_capped": False}),)}
    )
    facts = (ChangedFact(fact=X[0], before=None, after=None, reads=()),)
    assert _compare_rule(before, after, facts) == (
        "detail",
        RuleChange(rule_id="TEST-EXR", changed_fields=("relevance_capped",), changed_facts=facts),
    )


# ---- T10: validators ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("facts", "outcome"),
    [({A: fact_of(T)}, Outcome.APPLIES), ({A: fact_of(F)}, Outcome.DOES_NOT_APPLY)],
)
def test_t10_rule_outcome_refuses_capped(
    pack: RulePack, facts: dict[str, Fact], outcome: Outcome
) -> None:
    """relevance_capped=True is refused with APPLIES and DOES_NOT_APPLY."""
    result = assess_rule("TEST-PLAIN", pack, facts)
    assert result.outcome == outcome
    with pytest.raises(ValidationError, match="relevance_capped"):
        RuleOutcome(**{**dict(result), "relevance_capped": True})


@pytest.mark.parametrize(
    ("facts", "outcome"),
    [({A: fact_of(T)}, Outcome.APPLIES), ({A: fact_of(F)}, Outcome.DOES_NOT_APPLY)],
)
def test_t10_interpretation_outcome_refuses_capped(
    pack: RulePack, facts: dict[str, Fact], outcome: Outcome
) -> None:
    """relevance_capped=True is refused on a reading with APPLIES or DOES_NOT_APPLY."""
    reading = assess_rule("TEST-SPLITB", pack, {**facts, C: fact_of(T)}).interpretations[0]
    assert reading.outcome == outcome
    with pytest.raises(ValidationError, match="relevance_capped"):
        InterpretationOutcome(**{**dict(reading), "relevance_capped": True})


def test_t10_rule_marker_must_match_readings(pack: RulePack) -> None:
    """A rule with readings is capped exactly when any reading is."""
    capped = assess_rule("TEST-SPLITCAP", pack, {A: fact_of(T)})
    with pytest.raises(ValidationError, match="relevance_capped"):
        RuleOutcome(**{**dict(capped), "relevance_capped": False})
    plain = assess_rule("TEST-SPLITB", pack, {})
    assert plain.outcome == Outcome.INSUFFICIENT_FACTS
    with pytest.raises(ValidationError, match="relevance_capped"):
        RuleOutcome(**{**dict(plain), "relevance_capped": True})


@pytest.mark.parametrize(
    ("outcome", "applied"),
    [(Outcome.DOES_NOT_APPLY, False), (Outcome.APPLIES, True)],
)
def test_t10_exemption_refuses_capped_unless_unresolved(outcome: Outcome, applied: bool) -> None:
    """An exemption that is not unresolved cannot be marked capped."""
    with pytest.raises(ValidationError, match="relevance_capped"):
        ExemptionResult(
            rule_id="TEST-EXC",
            outcome=outcome,
            applied=applied,
            unresolved=False,
            relevance_capped=True,
        )


def test_t10_public_relevant_facts_still_raises(pack: RulePack) -> None:
    """The public relevant_facts() raises past the cap, naming the count."""
    with pytest.raises(OutcomeError, match="13"):
        relevant_facts("TEST-REPEAT13", pack, {})


# ---- T11: the real pack qualifies (F11) ----------------------------------------------------


def leaf_counts(expr: AllExpr | AnyExpr | NotExpr | FactExpr) -> Counter:
    """Leaves by fact name in an expression (independent of the code under test)."""
    if isinstance(expr, FactExpr):
        return Counter([expr.fact])
    if isinstance(expr, NotExpr):
        return leaf_counts(expr.not_)
    total: Counter = Counter()
    for child in expr.all if isinstance(expr, AllExpr) else expr.any:
        total += leaf_counts(child)
    return total


# The one real rule that names a fact in more than one leaf (DS5b-rule): its value and
# relevance come from the exact truth-table path (D205). tests/test_eu_rule.py checks it.
T11_EXEMPT = "EU-AIA-GPAI-PARA60"


def test_t11_every_real_rule_qualifies() -> None:
    """Every rule and interpretation in rules/, with its binding chain, names each fact
    in at most one leaf, so it takes the shortcut whatever facts are supplied. The one
    exception is T11_EXEMPT, by name."""
    real = load_rule_pack(REPO / "rules", REPO / "sources", REAL_TODAY)
    checked = []
    for rule in real.rules:
        if rule.id == T11_EXEMPT:
            continue
        ids = [None] if rule.interpretations is None else [i.id for i in rule.interpretations]
        for reading_id in ids:
            formula = _formula(rule.id, real, reading_id)
            repeats = [n for n, c in leaf_counts(formula).items() if c > 1]
            assert repeats == [], (rule.id, reading_id, repeats)
            assert _qualifies(formula, tuple(sorted(leaf_counts(formula))))
            checked.append((rule.id, reading_id))
    assert len(checked) >= 1

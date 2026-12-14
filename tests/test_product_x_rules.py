"""Product X end to end: graph to facts to the DHS rules (DS3c: D90).

Facts are derived as in tests/test_product_x_facts.py; each variant changes one thing
from the base. Every graph here is synthetic.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date
from functools import cache, partial
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import PRODUCT_X_SETTINGS_TODAY, RECORDS_TODAY, RULES_TODAY

from core.divergence import divergence_table
from core.evaluator import TriValue
from core.graph import Graph
from core.outcomes import (
    Direction,
    InterpretationOutcome,
    Outcome,
    QuestionKind,
    Reason,
    UnsettledBasis,
    unsettled_basis,
)
from core.presentation import Presentation
from core.results import RuleResult, SubjectResult
from core.rules import RulePack
from downstream import product_x as px
from downstream.excluded_sources import MatchFile
from downstream.facts import FACT_SPECS, SUPPLIED_FACTS, FactGap, Supplied, derive_facts
from downstream.product_x import CIVILIAN, NSS
from downstream.roles import RoleFactSet, derive_role_facts
from downstream.settings import LoadedSetting

TODAY = date(2026, 11, 30)
REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "examples" / "product-x"
EXCLUDE = "US-DHS-2026-01-EXCLUDE"
REMOVE = "US-DHS-2026-01-REMOVE"

OUTPUTS = "dhs.software.lineage_to_named_source_includes_training_on_outputs"
DISTILLATION = "dhs.software.lineage_to_named_source_includes_distillation"
CODE = "dhs.software.lineage_to_named_source_includes_code_use"
PROVIDED = "dhs.software.provided_by_named_source"
PROVIDED_AFF = "dhs.software.provided_by_affiliate_of_named_source"

# Decisive facts (sorted) recorded from HEAD's code (DS4c-2a step 0).
PROVIDED_FACTS = (PROVIDED_AFF, PROVIDED)
SETTING_FACTS = (CIVILIAN, NSS)

APPLIES = (Outcome.APPLIES, None, None)
NOT_MET = (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET, None)
NOT_BOUND = (Outcome.DOES_NOT_APPLY, Reason.NOT_BOUND, None)
INSUFFICIENT = (Outcome.INSUFFICIENT_FACTS, None, None)
CONDITIONAL_APPLIES = (Outcome.CONDITIONAL, None, Direction.APPLIES_IF_CONFIRMED)
UNSETTLED = (Outcome.UNSETTLED, None, None)


# ---- Building and running -------------------------------------------------------------------


PX = px.ProductXSetup(
    example=EXAMPLE,
    excluded_sources=REPO / "data" / "excluded-sources",
    sources=REPO / "sources",
    rules=REPO / "rules",
    known_regimes=REPO / "data" / "known-regimes.yaml",
    rules_today=RULES_TODAY,
    records_today=RECORDS_TODAY,
    settings_today=PRODUCT_X_SETTINGS_TODAY,
    as_of=TODAY,
)


@cache
def px_outputs() -> dict[str, str]:
    """product_x_outputs(PX), built once per test session; the seven builders share it."""
    return px.product_x_outputs(PX)


# Builders and run helpers live in src/downstream/product_x.py (DS6d3). The names below
# forward to them with the test setup; other test modules import them from here.
Inputs = px.Inputs
evidence = px.evidence
edge = px.edge
derive = px.derive
rule = px.rule
reading = px.reading
key = px.key


def rule_pack() -> RulePack:
    """The rule pack in rules/."""
    return px.rule_pack(PX)


def base_data() -> dict[str, Any]:
    """Product X's graph as plain data, ready to change and rebuild."""
    return px.base_data(PX)


def build(
    data: dict[str, Any] | None = None,
    change_matches: Callable[[MatchFile], MatchFile] | None = None,
    change_setting: Callable[[LoadedSetting], LoadedSetting] | None = None,
) -> Inputs:
    """Inputs for product-x, with an optional changed graph, match file or setting."""
    return px.build(PX, data, change_matches, change_setting)


def assess(facts: RoleFactSet) -> SubjectResult:
    """assess_subject for product-x as of TODAY."""
    return px.assess(PX, facts)


def true_facts(item: InterpretationOutcome) -> set[str]:
    """The facts a reading's trigger read as TRUE."""
    trigger = item.evaluation.trigger
    assert trigger is not None
    return {leaf.fact for leaf in trigger.leaves if leaf.value is TriValue.TRUE}


def check(
    result: SubjectResult,
    rule_id: str,
    final: tuple,
    readings: dict[str, tuple],
    *,
    decisive: tuple[str, ...],
    confirm: tuple[str, ...],
) -> None:
    """The rule's final key, its readings' keys, readings_agree, decisive_facts and
    facts_to_confirm to match; relevance_capped False on the rule and on every reading."""
    found = rule(result, rule_id)
    assert key(found) == final, rule_id
    for reading_id, expected in readings.items():
        assert key(reading(found, reading_id)) == expected, (rule_id, reading_id)
    assert found.base.readings_agree is (final[0] != Outcome.UNSETTLED), rule_id
    assert found.base.decisive_facts == decisive, rule_id
    assert found.base.facts_to_confirm == confirm, rule_id
    assert found.base.relevance_capped is False, rule_id
    for item in found.base.interpretations:
        assert item.relevance_capped is False, (rule_id, item.interpretation_id)


def check_base_exclude(result: SubjectResult) -> None:
    """EXCLUDE as on base: both readings do not apply, and agree."""
    check(
        result,
        EXCLUDE,
        NOT_MET,
        {"narrow": NOT_MET, "broad": NOT_MET},
        decisive=PROVIDED_FACTS,
        confirm=(),
    )


def check_base_remove(result: SubjectResult) -> None:
    """REMOVE as on base: narrow does not apply, broad applies, UNSETTLED."""
    check(
        result,
        REMOVE,
        UNSETTLED,
        {"narrow": NOT_MET, "broad": APPLIES},
        decisive=(),
        confirm=(),
    )


# ---- Base -------------------------------------------------------------------------------------


def case_base() -> Inputs:
    """Product X as stored."""
    return px.dhs_base(PX)


def test_base() -> None:
    """EXCLUDE does not apply under both readings; REMOVE is UNSETTLED on training on outputs."""
    result = assess(derive(case_base()))
    check_base_exclude(result)
    check_base_remove(result)
    assert true_facts(reading(rule(result, REMOVE), "broad")) == {OUTPUTS}


# ---- Variants ---------------------------------------------------------------------------------


def test_v1_trained_on_output_suspected() -> None:
    """e-trained-on-output graded suspected: REMOVE broad CONDITIONAL."""
    result = assess(derive(px.dhs_v1(PX)))
    check(
        result,
        REMOVE,
        UNSETTLED,
        {"narrow": NOT_MET, "broad": CONDITIONAL_APPLIES},
        decisive=(),
        confirm=(),
    )


def test_v2_no_lineage_attestation() -> None:
    """att-lineage removed: EXCLUDE broad and REMOVE narrow lack facts."""
    result = assess(derive(px.dhs_v2(PX)))
    check(
        result,
        EXCLUDE,
        UNSETTLED,
        {"narrow": NOT_MET, "broad": INSUFFICIENT},
        decisive=(),
        confirm=(),
    )
    check(
        result,
        REMOVE,
        UNSETTLED,
        {"narrow": INSUFFICIENT, "broad": APPLIES},
        decisive=(),
        confirm=(),
    )


def test_v3_incorporates_teacher() -> None:
    """product-x incorporates teacher-t: broad applies; REMOVE applies under both."""
    result = assess(derive(px.dhs_v3(PX)))
    check(
        result, EXCLUDE, UNSETTLED, {"narrow": NOT_MET, "broad": APPLIES}, decisive=(), confirm=()
    )
    check(
        result,
        REMOVE,
        APPLIES,
        {"narrow": APPLIES, "broad": APPLIES},
        decisive=SETTING_FACTS,
        confirm=(),
    )


def test_v4_incorporates_named_source_software() -> None:
    """A component provided by source-co: EXCLUDE does not apply; REMOVE applies under both."""
    result = assess(derive(px.dhs_v4(PX)))
    check_base_exclude(result)
    check(
        result,
        REMOVE,
        APPLIES,
        {"narrow": APPLIES, "broad": APPLIES},
        decisive=SETTING_FACTS,
        confirm=(),
    )


@pytest.mark.parametrize("change", [px.control_5a, px.control_5b, px.control_5c])
def test_v5_vendor_is_affiliate(change: Callable[[dict[str, Any]], None]) -> None:
    """vendor-co an affiliate by direct, chained or common control: everything applies."""
    result = assess(derive(px.dhs_v5(PX, change)))
    check(
        result,
        EXCLUDE,
        APPLIES,
        {"narrow": APPLIES, "broad": APPLIES},
        decisive=SETTING_FACTS,
        confirm=(),
    )
    check(
        result,
        REMOVE,
        APPLIES,
        {"narrow": APPLIES, "broad": APPLIES},
        decisive=SETTING_FACTS,
        confirm=(),
    )


def test_v6_owns_stake_is_not_control() -> None:
    """source-co owns 30% of vendor-co: outcomes as base; the stake is listed unassessed."""
    facts = derive(px.dhs_v6(PX))
    result = assess(facts)
    check_base_exclude(result)
    check_base_remove(result)
    paths = [[e.id for e in path.edges] for path in facts.unassessed_paths["dhs"]]
    assert paths == [["e-dev-product", "e-own-source"]]


def test_v7_no_controllers_attestation_on_source() -> None:
    """att-controllers-source-co removed: the affiliate facts are UNKNOWN."""
    result = assess(derive(px.dhs_v7(PX)))
    check(
        result,
        EXCLUDE,
        INSUFFICIENT,
        {"narrow": INSUFFICIENT, "broad": INSUFFICIENT},
        decisive=(),
        confirm=(),
    )
    check(
        result,
        REMOVE,
        UNSETTLED,
        {"narrow": INSUFFICIENT, "broad": APPLIES},
        decisive=(),
        confirm=(),
    )


def test_v8_no_screening() -> None:
    """Screening removed: no named-source fact can be FALSE."""
    result = assess(derive(px.dhs_v8(PX)))
    check(
        result,
        EXCLUDE,
        INSUFFICIENT,
        {"narrow": INSUFFICIENT, "broad": INSUFFICIENT},
        decisive=(),
        confirm=(),
    )
    check(
        result,
        REMOVE,
        UNSETTLED,
        {"narrow": INSUFFICIENT, "broad": APPLIES},
        decisive=(),
        confirm=(),
    )


def test_v9_national_security_system() -> None:
    """context.nss_or_sci_system TRUE: neither rule is bound."""
    result = assess(derive(px.dhs_v9(PX)))
    check(
        result,
        EXCLUDE,
        NOT_BOUND,
        {"narrow": NOT_BOUND, "broad": NOT_BOUND},
        decisive=(),
        confirm=(),
    )
    check(
        result,
        REMOVE,
        NOT_BOUND,
        {"narrow": NOT_BOUND, "broad": NOT_BOUND},
        decisive=(),
        confirm=(),
    )


def test_v10_civilian_fact_left_out() -> None:
    """context.civilian_agency_it_or_procurement left out: the binding is unresolved."""
    facts = derive(px.dhs_v10(PX))
    assert facts.facts[CIVILIAN].value is TriValue.UNKNOWN
    result = assess(facts)
    check(
        result,
        EXCLUDE,
        NOT_MET,
        {"narrow": NOT_MET, "broad": NOT_MET},
        decisive=PROVIDED_FACTS,
        confirm=(),
    )
    assert rule(result, EXCLUDE).base.binding_unresolved is True
    check(
        result,
        REMOVE,
        UNSETTLED,
        {"narrow": NOT_MET, "broad": INSUFFICIENT},
        decisive=(),
        confirm=(),
    )
    questions = reading(rule(result, REMOVE), "broad").questions
    assert [(q.fact, q.kind) for q in questions] == [(CIVILIAN, QuestionKind.MISSING)]


@pytest.mark.parametrize(
    ("case", "rule_id"),
    [
        (partial(px.dhs_v2, PX), EXCLUDE),
        (partial(px.dhs_v2, PX), REMOVE),
        (partial(px.dhs_v7, PX), REMOVE),
        (partial(px.dhs_v8, PX), REMOVE),
        (partial(px.dhs_v10, PX), REMOVE),
    ],
)
def test_partly_open_variants(case: Callable[[], Inputs], rule_id: str) -> None:
    """V2 (EXCLUDE, REMOVE), V7, V8 and V10 (REMOVE): one reading decided, the other short
    of facts: PARTLY_OPEN (D238)."""
    found = rule(assess(derive(case())), rule_id)
    assert unsettled_basis(found.base) is UnsettledBasis.PARTLY_OPEN


@pytest.mark.parametrize("rule_id", [EXCLUDE, REMOVE])
def test_v2_reading_decisive_facts(rule_id: str) -> None:
    """V2: each divergence reading carries its interpretation's decisive facts (D239)."""
    result = assess(derive(px.dhs_v2(PX)))
    row = next(r for r in divergence_table(result, rule_pack()).rows if r.rule_id == rule_id)
    assert [(r.interpretation_id, r.decisive_facts) for r in row.readings] == [
        (i.interpretation_id, i.decisive_facts) for i in rule(result, rule_id).base.interpretations
    ]


def test_v11_base_distilled_from_teacher() -> None:
    """base-b distilled from teacher-t: outcomes as base; distillation is TRUE too."""
    result = assess(derive(px.dhs_v11(PX)))
    check_base_exclude(result)
    check_base_remove(result)
    assert DISTILLATION in true_facts(reading(rule(result, REMOVE), "broad"))


def test_v12_uses_code_from_named_source_software() -> None:
    """product-x uses code from software developed by source-co: code use is TRUE too."""
    result = assess(derive(px.dhs_v12(PX)))
    check_base_exclude(result)
    check_base_remove(result)
    assert CODE in true_facts(reading(rule(result, REMOVE), "broad"))


# ---- The s. 1532 and DoW rules on DHS facts alone (DS4c-1) ------------------------------------

NEW_OPERATIVE = (
    "US-NDAA-1532-REMOVE",
    "US-NDAA-1532-CONTRACTOR",
    "US-DOW-FASCSA-PROCUREMENT",
    "US-DOW-FASCSA-CONTRACTOR",
)


def test_new_rules_on_dhs_facts_alone_are_insufficient() -> None:
    """With Product X's DHS facts only, assess_subject completes, the DHS results are as on
    base, and each new operative rule is INSUFFICIENT_FACTS with relevance_capped False."""
    result = assess(derive(case_base()))
    check_base_exclude(result)
    check_base_remove(result)
    for rule_id in NEW_OPERATIVE:
        found = rule(result, rule_id)
        assert key(found) == INSUFFICIENT, rule_id
        assert found.base.relevance_capped is False, rule_id


# ---- Baseline: every DHS-side value pinned from HEAD's code (DS4c-2a step 0) ------------------

BASELINE = REPO / "tests" / "snapshots" / "product_x_dhs_baseline.json"
TOP_LEVEL = (EXCLUDE, REMOVE, *NEW_OPERATIVE)
CASES: dict[str, Callable[[], Inputs]] = {
    "base": case_base,
    "v1": partial(px.dhs_v1, PX),
    "v2": partial(px.dhs_v2, PX),
    "v3": partial(px.dhs_v3, PX),
    "v4": partial(px.dhs_v4, PX),
    "v5a": partial(px.dhs_v5a, PX),
    "v5b": partial(px.dhs_v5b, PX),
    "v5c": partial(px.dhs_v5c, PX),
    "v6": partial(px.dhs_v6, PX),
    "v7": partial(px.dhs_v7, PX),
    "v8": partial(px.dhs_v8, PX),
    "v9": partial(px.dhs_v9, PX),
    "v10": partial(px.dhs_v10, PX),
    "v11": partial(px.dhs_v11, PX),
    "v12": partial(px.dhs_v12, PX),
}

# The renames since HEAD. mapped() is the only place they are expressed.
PREFIX_MOVED = True  # step 1: DHS derived facts gain "dhs."
IDS_RENAMED = True  # step 2: REMOVE's reading_a / reading_b become narrow / broad
FACT_GAPS = True  # DS6c2: Derivation.reasons strings become fact_gaps
DHS_DERIVED = frozenset(spec.fact for spec in FACT_SPECS if not isinstance(spec.pattern, Supplied))
REMOVE_IDS = {"reading_a": "narrow", "reading_b": "broad"}


def dhs_paths(facts: RoleFactSet) -> tuple:
    """The DHS run's unassessed paths and truncation flag."""
    return facts.unassessed_paths["dhs"], facts.unassessed_truncated["dhs"]


def questions_record(questions: tuple) -> list[dict[str, Any]]:
    """Each question, as JSON data."""
    return [q.model_dump(mode="json") for q in questions]


def interpretation_record(item: InterpretationOutcome) -> dict[str, Any]:
    """One interpretation's outcome; true_facts is None when its trigger was not evaluated."""
    trigger = item.evaluation.trigger
    return {
        "id": item.interpretation_id,
        "outcome": item.outcome,
        "reason": item.reason,
        "direction": item.direction,
        "relevance_capped": item.relevance_capped,
        "facts_to_confirm": list(item.facts_to_confirm),
        "questions": questions_record(item.questions),
        "true_facts": None if trigger is None else sorted(true_facts(item)),
    }


def rule_record(found: RuleResult) -> dict[str, Any]:
    """One top-level rule's result."""
    base = found.base
    return {
        "outcome": found.outcome,
        "reason": found.reason,
        "direction": found.direction,
        "readings_agree": base.readings_agree,
        "binding_unresolved": base.binding_unresolved,
        "relevance_capped": base.relevance_capped,
        "decisive_facts": list(base.decisive_facts),
        "facts_to_confirm": list(base.facts_to_confirm),
        "questions": questions_record(base.questions),
        "interpretations": [interpretation_record(i) for i in base.interpretations],
    }


def record(inputs: Inputs) -> dict[str, Any]:
    """Every fact, derivation, unassessed path and top-level rule result for one case."""
    facts = derive(inputs)
    result = assess(facts)
    paths, truncated = dhs_paths(facts)
    data = {
        "facts": {name: fact.model_dump(mode="json") for name, fact in facts.facts.items()},
        "derivations": {
            name: item.model_dump(mode="json") for name, item in facts.derivations.items()
        },
        "unassessed_paths": [[e.model_dump(mode="json") for e in p.edges] for p in paths],
        "unassessed_truncated": truncated,
        "rules": {rule_id: rule_record(rule(result, rule_id)) for rule_id in TOP_LEVEL},
    }
    return json.loads(json.dumps(data))


def write_baseline() -> None:
    """One-off: write the baseline fixture from HEAD's code. Not called by any test."""
    cases = {name: record(build_case()) for name, build_case in CASES.items()}
    text = json.dumps({"cases": cases}, indent=2, sort_keys=True) + "\n"
    BASELINE.write_bytes(text.encode("utf-8"))


# HEAD's seven reason forms (DS6c2). Each pattern is anchored; any other string raises.
_OLD_REASONS: tuple[tuple[str, str], ...] = (
    ("not_attested", r"(?P<node>\S+) is not covered by an? (?P<scope>\S+) attestation"),
    (
        "not_attested_upstream",
        r"(?P<node>\S+) is not covered by an upstream (?P<scope>\S+) attestation",
    ),
    ("no_screening", r"no screening for record (?P<record_id>\S+)"),
    (
        "screening_basis_not_checked",
        r"screening (?P<screening_id>\S+) did not check basis (?P<basis>\S+)",
    ),
    (
        "ownership_basis_unknown",
        r"owns edge (?P<edge>\S+): (?P<holder>\S+) holds (?P<percent>\S+) percent of"
        r" (?P<developer>\S+) on an unknown basis",
    ),
    (
        "ownership_interests_reach_threshold_only_if",
        r"(?P<developer>\S+): owns edges (?P<edges>.+) reach (?P<threshold>\S+) percent only"
        r" if the stakes on an unknown basis are (?P<basis>equity|voting) stakes",
    ),
    ("not_in_setting", r"not in setting (?P<setting_id>\S+)"),
)


def old_fact_gap(text: str, graph: Graph) -> FactGap:
    """HEAD's reason string as a FactGap. The old U6 form has no holders: each edge id's
    holder is looked up in the case's graph. Raises on any other string or a missing edge."""
    found = [
        (code, match)
        for code, pattern in _OLD_REASONS
        if (match := re.fullmatch(pattern, text)) is not None
    ]
    if len(found) != 1:
        raise ValueError(f"not one of HEAD's reason forms: {text!r}")
    code, match = found[0]
    slots: dict[str, Any] = match.groupdict()
    if code == "ownership_interests_reach_threshold_only_if":
        holder_of = {edge.id: edge.from_ for edge in graph.edges}
        edges = tuple(slots["edges"].split(", "))
        missing = [edge for edge in edges if edge not in holder_of]
        if missing:
            raise ValueError(f"edges not in the graph: {missing}")
        slots["edges"] = edges
        slots["holders"] = tuple(sorted({holder_of[edge] for edge in edges}))
    return FactGap(code=code, slots=slots)  # type: ignore[arg-type]


def mapped(case: dict[str, Any], graph: Graph) -> dict[str, Any]:
    """A HEAD record with the renames made since HEAD applied."""

    def name(fact: str) -> str:
        return f"dhs.{fact}" if PREFIX_MOVED and fact in DHS_DERIVED else fact

    def questions(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{**q, "fact": name(q["fact"])} for q in items]

    def interpretation(rule_id: str, item: dict[str, Any]) -> dict[str, Any]:
        renamed = IDS_RENAMED and rule_id == REMOVE
        true = item["true_facts"]
        return {
            **item,
            "id": REMOVE_IDS[item["id"]] if renamed else item["id"],
            "facts_to_confirm": [name(f) for f in item["facts_to_confirm"]],
            "questions": questions(item["questions"]),
            "true_facts": None if true is None else sorted(name(f) for f in true),
        }

    def rule_data(rule_id: str, item: dict[str, Any]) -> dict[str, Any]:
        return {
            **item,
            "decisive_facts": [name(f) for f in item["decisive_facts"]],
            "facts_to_confirm": [name(f) for f in item["facts_to_confirm"]],
            "questions": questions(item["questions"]),
            # RuleOutcome keeps interpretations sorted by id (core/outcomes.py), so the
            # rename of REMOVE's ids also reorders them; no value changes.
            "interpretations": sorted(
                (interpretation(rule_id, i) for i in item["interpretations"]),
                key=lambda i: i["id"],
            ),
        }

    def derivation(item: dict[str, Any]) -> dict[str, Any]:
        if not FACT_GAPS:
            return item
        rest = {k: v for k, v in item.items() if k != "reasons"}
        gaps = sorted(old_fact_gap(text, graph) for text in item["reasons"])
        return {**rest, "fact_gaps": [g.model_dump(mode="json") for g in gaps]}

    return {
        **case,
        "facts": {name(f): v for f, v in case["facts"].items()},
        "derivations": {name(f): derivation(v) for f, v in case["derivations"].items()},
        "rules": {rid: rule_data(rid, item) for rid, item in case["rules"].items()},
    }


@pytest.mark.parametrize("name", list(CASES))
def test_baseline_matches_head(name: str) -> None:
    """The current record equals HEAD's record through mapped() (the renames only)."""
    fixture = json.loads(BASELINE.read_text(encoding="utf-8"))
    inputs = CASES[name]()
    assert record(inputs) == mapped(fixture["cases"][name], inputs.graph)


def test_baseline_covers_every_case() -> None:
    """The fixture holds exactly the fifteen cases."""
    fixture = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert list(fixture["cases"]) == sorted(CASES) == sorted(fixture["cases"])
    assert len(CASES) == 15


def test_old_fact_gap_parses_each_form() -> None:
    """mapped()'s parser reads each of HEAD's seven reason forms, finds U6's holders in
    the graph, and raises on any other string or an edge not in the graph (DS6c2)."""
    graph = case_base().graph
    u6 = (
        "vendor-co: owns edges e-own-1, e-own-2 reach 20 percent only if the stakes on an"
        " unknown basis are equity stakes"
    )
    cases = {
        "m1 is not covered by a lineage attestation": (
            "not_attested",
            {"node": "m1", "scope": "lineage"},
        ),
        "lab is not covered by an owners attestation": (
            "not_attested",
            {"node": "lab", "scope": "owners"},
        ),
        "lab is not covered by an upstream owners attestation": (
            "not_attested_upstream",
            {"node": "lab", "scope": "owners"},
        ),
        "no screening for record r-1": ("no_screening", {"record_id": "r-1"}),
        "screening scr did not check basis successor": (
            "screening_basis_not_checked",
            {"screening_id": "scr", "basis": "successor"},
        ),
        "owns edge e-own: src holds 25 percent of lab on an unknown basis": (
            "ownership_basis_unknown",
            {"edge": "e-own", "holder": "src", "percent": "25", "developer": "lab"},
        ),
        u6: (
            "ownership_interests_reach_threshold_only_if",
            {
                "developer": "vendor-co",
                "edges": ("e-own-1", "e-own-2"),
                "threshold": "20",
                "basis": "equity",
                "holders": ("owner-1", "owner-2"),
            },
        ),
        "not in setting agency-it": ("not_in_setting", {"setting_id": "agency-it"}),
    }
    for text, (code, slots) in cases.items():
        assert old_fact_gap(text, graph) == FactGap(code=code, slots=slots), text  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="not one of"):
        old_fact_gap("some other reason", graph)
    with pytest.raises(ValueError, match="not in the graph"):
        old_fact_gap(u6.replace("e-own-2", "e-own-9"), graph)


@pytest.mark.parametrize("name", list(CASES))
def test_role_run_equals_unprefixed_run(name: str) -> None:
    """derive_role_facts with the DHS record equals derive_facts with "dhs." added: derived
    keys prefixed, context keys unchanged, the same derivation objects (fact field
    unprefixed), the same unassessed paths and truncation under "dhs", and no other role."""
    inputs = CASES[name]()
    plain = derive_facts(inputs.graph, "product-x", inputs.matches, inputs.record, inputs.setting)
    roles = derive_role_facts(
        inputs.graph, "product-x", inputs.matches, [inputs.record], inputs.setting
    )

    def key_of(fact: str) -> str:
        return fact if fact in SUPPLIED_FACTS else f"dhs.{fact}"

    assert roles.facts == {key_of(f): v for f, v in plain.facts.items()}
    assert roles.derivations == {key_of(f): v for f, v in plain.derivations.items()}
    assert all(roles.derivations[key_of(f)].fact == f for f in plain.derivations)
    assert roles.unassessed_paths == {"dhs": plain.unassessed_paths}
    assert roles.unassessed_truncated == {"dhs": plain.unassessed_truncated}


def test_derive_runs_the_dhs_role_only() -> None:
    """derive() returns a RoleFactSet whose only role is "dhs" (DS4c-2a step 1)."""
    facts = derive(case_base())
    assert isinstance(facts, RoleFactSet)
    assert set(facts.unassessed_paths) == set(facts.unassessed_truncated) == {"dhs"}


# ---- Product X DHS snapshots (DS4c-2a step 4) -------------------------------------------------


def product_x_dhs_case() -> tuple[SubjectResult, RulePack, dict, Presentation]:
    """The fixed run: the full pack (RULES_TODAY), the DHS record only, Product X's graph,
    matches and setting-agency-it.yaml, present_role_facts, as_of TODAY (DS6c1)."""
    return px.product_x_dhs_case(PX)


def build_product_x_dhs_memo(tmp_path: Path) -> str:
    """product_x_dhs_memo.md (tmp_path unused; the OUTPUTS signature)."""
    return px_outputs()["product_x_dhs_memo.md"]


def build_product_x_dhs_result(tmp_path: Path) -> str:
    """product_x_dhs_result.json (tmp_path unused; the OUTPUTS signature)."""
    return px_outputs()["product_x_dhs_result.json"]

"""Product X end to end: graph to facts to the DHS rules (DS3c: D90).

Facts are derived as in tests/test_product_x_facts.py; each variant changes one thing
from the base. Every graph here is synthetic.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import RECORDS_TODAY, RULES_TODAY

from core.evaluator import TriValue
from core.graph import Graph, load_graph
from core.outcomes import Direction, InterpretationOutcome, Outcome, QuestionKind, Reason
from core.results import RuleResult, SubjectResult, assess_subject
from core.rules import RulePack, load_rule_pack
from downstream.excluded_sources import (
    ExcludedSource,
    MatchFile,
    load_excluded_sources,
    load_matches,
)
from downstream.facts import SUPPLIED_FACTS, FactSet, derive_facts
from downstream.settings import LoadedSetting, load_setting_file

TODAY = date(2026, 11, 30)
REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "examples" / "product-x"
DHS_RECORD_ID = "us-dhs-2026-01-named-source"
EXCLUDE = "US-DHS-2026-01-EXCLUDE"
REMOVE = "US-DHS-2026-01-REMOVE"

OUTPUTS = "software.lineage_to_named_source_includes_training_on_outputs"
DISTILLATION = "software.lineage_to_named_source_includes_distillation"
CODE = "software.lineage_to_named_source_includes_code_use"
CIVILIAN = "context.civilian_agency_it_or_procurement"
NSS = "context.nss_or_sci_system"

APPLIES = (Outcome.APPLIES, None, None)
NOT_MET = (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET, None)
NOT_BOUND = (Outcome.DOES_NOT_APPLY, Reason.NOT_BOUND, None)
INSUFFICIENT = (Outcome.INSUFFICIENT_FACTS, None, None)
CONDITIONAL_APPLIES = (Outcome.CONDITIONAL, None, Direction.APPLIES_IF_CONFIRMED)
UNSETTLED = (Outcome.UNSETTLED, None, None)


# ---- Building and running -------------------------------------------------------------------


def dhs_record() -> ExcludedSource:
    """The DHS excluded-source record from data/excluded-sources."""
    pack = load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    )
    return next(r for r in pack.records if r.id == DHS_RECORD_ID)


def rule_pack() -> RulePack:
    """The rule pack in rules/."""
    return load_rule_pack(REPO / "rules", REPO / "sources", RULES_TODAY)


def base_data() -> dict[str, Any]:
    """Product X's graph as plain data, ready to change and rebuild."""
    return load_graph(EXAMPLE / "graph.yaml").model_dump(by_alias=True, mode="json")


def evidence(grade: str = "documented") -> dict[str, Any]:
    """A synthetic evidence block for variant additions."""
    return {
        "grade": grade,
        "source_ref": "synthetic: variant",
        "recorded_by": "user",
        "recorded_on": "2026-11-30",
    }


def edge(edge_id: str, kind: str, start: str, end: str, **extra: Any) -> dict[str, Any]:
    """A documented edge for a variant."""
    return {"id": edge_id, "kind": kind, "from": start, "to": end, "evidence": evidence(), **extra}


def node(node_id: str, kind: str, **extra: Any) -> dict[str, Any]:
    """A documented node for a variant."""
    return {"id": node_id, "kind": kind, "evidence": evidence(), **extra}


def entity(node_id: str) -> dict[str, Any]:
    """A documented organisation node."""
    return node(node_id, "entity", entity_type="organisation")


def controls(edge_id: str, start: str, end: str) -> dict[str, Any]:
    """A documented controls edge (controller to controlled)."""
    return edge(edge_id, "controls", start, end, means="synthetic: board appointment right")


def derive(
    data: dict[str, Any] | None = None,
    change_matches: Callable[[MatchFile], MatchFile] | None = None,
    change_setting: Callable[[LoadedSetting], LoadedSetting] | None = None,
) -> FactSet:
    """derive_facts for product-x, with an optional changed graph, match file or setting."""
    graph = Graph.model_validate(data if data is not None else base_data())
    record = dhs_record()
    matches = load_matches(EXAMPLE / "matches.yaml", graph, [record])
    setting = load_setting_file(EXAMPLE / "setting-agency-it.yaml", graph, TODAY, SUPPLIED_FACTS)
    if change_matches is not None:
        matches = change_matches(matches)
    if change_setting is not None:
        setting = change_setting(setting)
    return derive_facts(graph, "product-x", matches, record, setting)


def assess(facts: FactSet) -> SubjectResult:
    """assess_subject for product-x as of TODAY."""
    return assess_subject("product-x", "software", rule_pack(), facts.facts, as_of=TODAY)


def rule(result: SubjectResult, rule_id: str) -> RuleResult:
    """One rule's result."""
    return next(r for regime in result.regimes for r in regime.rules if r.rule_id == rule_id)


def reading(result: RuleResult, reading_id: str) -> InterpretationOutcome:
    """One reading's outcome."""
    return next(i for i in result.base.interpretations if i.interpretation_id == reading_id)


def key(item: RuleResult | InterpretationOutcome) -> tuple:
    """(outcome, reason, direction)."""
    return (item.outcome, item.reason, item.direction)


def true_facts(item: InterpretationOutcome) -> set[str]:
    """The facts a reading's trigger read as TRUE."""
    trigger = item.evaluation.trigger
    assert trigger is not None
    return {leaf.fact for leaf in trigger.leaves if leaf.value is TriValue.TRUE}


def check(result: SubjectResult, rule_id: str, final: tuple, readings: dict[str, tuple]) -> None:
    """The rule's final key, its readings' keys, and readings_agree to match."""
    found = rule(result, rule_id)
    assert key(found) == final, rule_id
    for reading_id, expected in readings.items():
        assert key(reading(found, reading_id)) == expected, (rule_id, reading_id)
    assert found.base.readings_agree is (final[0] != Outcome.UNSETTLED), rule_id


def check_base_exclude(result: SubjectResult) -> None:
    """EXCLUDE as on base: both readings do not apply, and agree."""
    check(result, EXCLUDE, NOT_MET, {"narrow": NOT_MET, "broad": NOT_MET})


def check_base_remove(result: SubjectResult) -> None:
    """REMOVE as on base: reading_a does not apply, reading_b applies, UNSETTLED."""
    check(result, REMOVE, UNSETTLED, {"reading_a": NOT_MET, "reading_b": APPLIES})


# ---- Base -------------------------------------------------------------------------------------


def test_base() -> None:
    """EXCLUDE does not apply under both readings; REMOVE is UNSETTLED on training on outputs."""
    result = assess(derive())
    check_base_exclude(result)
    check_base_remove(result)
    assert true_facts(reading(rule(result, REMOVE), "reading_b")) == {OUTPUTS}


# ---- Variants ---------------------------------------------------------------------------------


def test_v1_trained_on_output_suspected() -> None:
    """e-trained-on-output graded suspected: reading_b CONDITIONAL."""
    data = base_data()
    for item in data["edges"]:
        if item["id"] == "e-trained-on-output":
            item["evidence"] = evidence("suspected")
    result = assess(derive(data))
    check(result, REMOVE, UNSETTLED, {"reading_a": NOT_MET, "reading_b": CONDITIONAL_APPLIES})


def test_v2_no_lineage_attestation() -> None:
    """att-lineage removed: broad and reading_a lack facts."""
    data = base_data()
    data["attestations"] = [a for a in data["attestations"] if a["id"] != "att-lineage"]
    result = assess(derive(data))
    check(result, EXCLUDE, UNSETTLED, {"narrow": NOT_MET, "broad": INSUFFICIENT})
    check(result, REMOVE, UNSETTLED, {"reading_a": INSUFFICIENT, "reading_b": APPLIES})


def test_v3_incorporates_teacher() -> None:
    """product-x incorporates teacher-t: broad applies; REMOVE applies under both."""
    data = base_data()
    data["edges"].append(edge("e-inc-teacher", "incorporates", "product-x", "teacher-t"))
    result = assess(derive(data))
    check(result, EXCLUDE, UNSETTLED, {"narrow": NOT_MET, "broad": APPLIES})
    check(result, REMOVE, APPLIES, {"reading_a": APPLIES, "reading_b": APPLIES})


def test_v4_incorporates_named_source_software() -> None:
    """A component provided by source-co: EXCLUDE does not apply; REMOVE applies under both."""
    data = base_data()
    data["nodes"].append(node("lib-s", "software", form="library"))
    data["edges"] += [
        edge("e-prov-lib", "provided_by", "lib-s", "source-co"),
        edge("e-inc-lib", "incorporates", "product-x", "lib-s"),
    ]
    result = assess(derive(data))
    check_base_exclude(result)
    check(result, REMOVE, APPLIES, {"reading_a": APPLIES, "reading_b": APPLIES})


def control_5a(data: dict[str, Any]) -> None:
    """source-co controls vendor-co."""
    data["edges"].append(controls("e-ctl", "source-co", "vendor-co"))


def control_5b(data: dict[str, Any]) -> None:
    """source-co controls hold-h, which controls vendor-co."""
    data["nodes"].append(entity("hold-h"))
    data["edges"] += [
        controls("e-ctl-1", "source-co", "hold-h"),
        controls("e-ctl-2", "hold-h", "vendor-co"),
    ]


def control_5c(data: dict[str, Any]) -> None:
    """parent-p controls both vendor-co and source-co."""
    data["nodes"].append(entity("parent-p"))
    data["edges"] += [
        controls("e-ctl-v", "parent-p", "vendor-co"),
        controls("e-ctl-s", "parent-p", "source-co"),
    ]


@pytest.mark.parametrize("change", [control_5a, control_5b, control_5c])
def test_v5_vendor_is_affiliate(change: Callable[[dict[str, Any]], None]) -> None:
    """vendor-co an affiliate by direct, chained or common control: everything applies."""
    data = base_data()
    change(data)
    result = assess(derive(data))
    check(result, EXCLUDE, APPLIES, {"narrow": APPLIES, "broad": APPLIES})
    check(result, REMOVE, APPLIES, {"reading_a": APPLIES, "reading_b": APPLIES})


def test_v6_owns_stake_is_not_control() -> None:
    """source-co owns 30% of vendor-co: outcomes as base; the stake is listed unassessed."""
    data = base_data()
    data["edges"].append(
        edge("e-own-source", "owns", "source-co", "vendor-co", percent="30", basis="equity")
    )
    facts = derive(data)
    result = assess(facts)
    check_base_exclude(result)
    check_base_remove(result)
    paths = [[e.id for e in path.edges] for path in facts.unassessed_paths]
    assert paths == [["e-dev-product", "e-own-source"]]


def test_v7_no_controllers_attestation_on_source() -> None:
    """att-controllers-source-co removed: the affiliate facts are UNKNOWN."""
    data = base_data()
    data["attestations"] = [
        a for a in data["attestations"] if a["id"] != "att-controllers-source-co"
    ]
    result = assess(derive(data))
    check(result, EXCLUDE, INSUFFICIENT, {"narrow": INSUFFICIENT, "broad": INSUFFICIENT})
    check(result, REMOVE, UNSETTLED, {"reading_a": INSUFFICIENT, "reading_b": APPLIES})


def test_v8_no_screening() -> None:
    """Screening removed: no named-source fact can be FALSE."""
    result = assess(derive(change_matches=lambda m: m.model_copy(update={"screenings": ()})))
    check(result, EXCLUDE, INSUFFICIENT, {"narrow": INSUFFICIENT, "broad": INSUFFICIENT})
    check(result, REMOVE, UNSETTLED, {"reading_a": INSUFFICIENT, "reading_b": APPLIES})


def with_setting_value(fact: str, value: TriValue) -> Callable[[LoadedSetting], LoadedSetting]:
    """A setting change replacing one supplied fact's value, grade kept."""

    def change(setting: LoadedSetting) -> LoadedSetting:
        facts = dict(setting.facts)
        held = facts[fact]
        facts[fact] = held.model_copy(
            update={"fact": held.fact.model_copy(update={"value": value})}
        )
        return setting.model_copy(update={"facts": facts})

    return change


def without_setting_fact(fact: str) -> Callable[[LoadedSetting], LoadedSetting]:
    """A setting change leaving one supplied fact out (UNKNOWN)."""

    def change(setting: LoadedSetting) -> LoadedSetting:
        facts = {name: item for name, item in setting.facts.items() if name != fact}
        return setting.model_copy(update={"facts": facts})

    return change


def test_v9_national_security_system() -> None:
    """context.nss_or_sci_system TRUE: neither rule is bound."""
    result = assess(derive(change_setting=with_setting_value(NSS, TriValue.TRUE)))
    check(result, EXCLUDE, NOT_BOUND, {"narrow": NOT_BOUND, "broad": NOT_BOUND})
    check(result, REMOVE, NOT_BOUND, {"reading_a": NOT_BOUND, "reading_b": NOT_BOUND})


def test_v10_civilian_fact_left_out() -> None:
    """context.civilian_agency_it_or_procurement left out: the binding is unresolved."""
    facts = derive(change_setting=without_setting_fact(CIVILIAN))
    assert facts.facts[CIVILIAN].value is TriValue.UNKNOWN
    result = assess(facts)
    check(result, EXCLUDE, NOT_MET, {"narrow": NOT_MET, "broad": NOT_MET})
    assert rule(result, EXCLUDE).base.binding_unresolved is True
    check(result, REMOVE, UNSETTLED, {"reading_a": NOT_MET, "reading_b": INSUFFICIENT})
    questions = reading(rule(result, REMOVE), "reading_b").questions
    assert [(q.fact, q.kind) for q in questions] == [(CIVILIAN, QuestionKind.MISSING)]


def test_v11_base_distilled_from_teacher() -> None:
    """base-b distilled from teacher-t: outcomes as base; distillation is TRUE too."""
    data = base_data()
    data["edges"].append(edge("e-distil-base", "distilled_from", "base-b", "teacher-t"))
    result = assess(derive(data))
    check_base_exclude(result)
    check_base_remove(result)
    assert DISTILLATION in true_facts(reading(rule(result, REMOVE), "reading_b"))


def test_v12_uses_code_from_named_source_software() -> None:
    """product-x uses code from software developed by source-co: code use is TRUE too."""
    data = base_data()
    data["nodes"].append(node("code-s", "software", form="source_code"))
    data["edges"] += [
        edge("e-code", "uses_code_from", "product-x", "code-s"),
        edge("e-dev-code", "developed_by", "code-s", "source-co"),
    ]
    result = assess(derive(data))
    check_base_exclude(result)
    check_base_remove(result)
    assert CODE in true_facts(reading(rule(result, REMOVE), "reading_b"))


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
    result = assess(derive())
    check_base_exclude(result)
    check_base_remove(result)
    for rule_id in NEW_OPERATIVE:
        found = rule(result, rule_id)
        assert key(found) == INSUFFICIENT, rule_id
        assert found.base.relevance_capped is False, rule_id

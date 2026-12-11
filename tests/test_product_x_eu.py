"""Product X's model component under EU (DS5b-rule step 3; DS5c step 3).

component-m (kind model) is assessed against the real rule pack as of TODAY (30 November
2026), from examples/product-x/graph.yaml and model-facts-component-m.yaml. No setting file
is read. Variants EU1-EU12 and the fixture cases change one thing each from the base named in
their docstring; they are built in the test from plain data, with model-facts files written
to tmp_path. All data is synthetic.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml
from fixed_dates import PRODUCT_X_SETTINGS_TODAY
from test_product_x_regimes import SCENARIOS
from test_product_x_rules import EXAMPLE, TODAY, base_data, evidence, rule_pack

from core.divergence import divergence_table
from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade, Graph, load_graph
from core.outcomes import Outcome, Reason, UnsettledBasis, unsettled_basis
from core.presentation import Presentation
from core.render import render_memo, render_result_json
from core.results import RuleResult, SubjectResult, assess_subject
from core.rules import RulePack
from downstream.eu_facts import (
    FLAG_PROVIDER_SERVICE_MODIFICATION,
    EuFactSet,
    derive_eu_model_facts,
)
from downstream.facts import MODEL_SUPPLIED_FACTS
from downstream.model_facts import ModelFactsError, load_model_facts_file, single_derived_from_edge
from downstream.present import present_eu_facts

SUBJECT = "component-m"
RULE_ID = "EU-AIA-GPAI-PARA60"
MODEL_FACTS = EXAMPLE / "model-facts-component-m.yaml"

K1 = "model.original_compute_communicated_or_published"
K2 = "model.original_compute_estimated_by_modifier"
P = "model.original_has_systemic_risk"
O = "model.modification_compute_over_one_third_original"  # noqa: E741
D = "model.developer_distinct_from_original_developer"
E = "model.developer_different_entity_from_original_developer"
SERVICE = "modification_through_original_model_provider_service"  # an input, not a fact

APPLIES, DOES_NOT_APPLY = Outcome.APPLIES, Outcome.DOES_NOT_APPLY
INSUFFICIENT, UNSETTLED = Outcome.INSUFFICIENT_FACTS, Outcome.UNSETTLED


# ---- Runs -----------------------------------------------------------------------------------


def eu_run(graph: Graph, model_facts: Path) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The EU run: load the model-facts file, derive the EU facts, assess component-m."""
    loaded = load_model_facts_file(
        model_facts, graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS
    )
    facts = derive_eu_model_facts(graph, SUBJECT, loaded).facts
    pack = rule_pack()
    return assess_subject(SUBJECT, "model", pack, facts, as_of=TODAY), pack, facts


def eu_facts(graph: Graph, model_facts: Path) -> EuFactSet:
    """The EU facts and derivations for component-m."""
    loaded = load_model_facts_file(
        model_facts, graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS
    )
    return derive_eu_model_facts(graph, SUBJECT, loaded)


def the_rule(result: SubjectResult) -> RuleResult:
    """component-m's only rule result: the EU rule."""
    rules = [r for regime in result.regimes for r in regime.rules]
    assert [r.rule_id for r in rules] == [RULE_ID]
    return rules[0]


def outcome_of(graph: Graph, model_facts: Path) -> tuple[Outcome, tuple[str, ...]]:
    """(outcome, sorted question facts) of the EU rule for component-m, whose two readings
    (narrow, broad) must agree."""
    rule = the_rule(eu_run(graph, model_facts)[0])
    assert rule.base.readings_agree is True
    return rule.outcome, tuple(sorted(q.fact for q in rule.base.questions))


def readings_of(
    graph: Graph, model_facts: Path
) -> tuple[Outcome, dict[str, tuple[Outcome, tuple[str, ...]]]]:
    """The EU rule's outcome for component-m and, per reading id, (outcome, sorted question
    facts)."""
    rule = the_rule(eu_run(graph, model_facts)[0])
    readings = {
        reading.interpretation_id: (
            reading.outcome,
            tuple(sorted(q.fact for q in reading.questions)),
        )
        for reading in rule.base.interpretations
    }
    return rule.outcome, readings


# ---- Variant builders -------------------------------------------------------------------


def with_modification(data: dict[str, Any], flop: int | None) -> dict[str, Any]:
    """e-fine-tune's compute set to flop (None: no compute block)."""
    for item in data["edges"]:
        if item["id"] == "e-fine-tune":
            if flop is None:
                item.pop("compute", None)
            else:
                item["compute"]["flop"] = flop
    return data


def base_b(data: dict[str, Any]) -> dict[str, Any]:
    """base-b's node dict in data."""
    return next(n for n in data["nodes"] if n["id"] == "base-b")


def graph_of(data: dict[str, Any]) -> Graph:
    """The graph built from plain data."""
    return Graph.model_validate(data)


def model_facts_file(tmp_path: Path, values: dict[str, bool]) -> Path:
    """A synthetic model-facts file for component-m recording exactly values."""
    evidence = {
        "grade": "declared",
        "source_ref": "synthetic: vendor statement on the base model's training compute",
        "recorded_by": "user",
        "recorded_on": PRODUCT_X_SETTINGS_TODAY,
    }
    data = {
        "graph_id": "product-x",
        "subject": SUBJECT,
        "facts": {name: {"value": value, "evidence": evidence} for name, value in values.items()},
    }
    path = tmp_path / "model-facts-variant.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def with_service(tmp_path: Path, value: bool | None) -> Path:
    """A copy of model-facts-component-m.yaml with the provider-service input recorded as
    value (None: an explicit YAML null), synthetic evidence (DS6c-fn13)."""
    entry = None
    if value is not None:
        entry = {
            "value": value,
            "evidence": {
                "grade": "declared",
                "source_ref": "synthetic: vendor statement on how the base model was fine-tuned",
                "recorded_by": "user",
                "recorded_on": PRODUCT_X_SETTINGS_TODAY,
            },
        }
    data = yaml.safe_load(MODEL_FACTS.read_text(encoding="utf-8")) | {SERVICE: entry}
    path = tmp_path / f"model-facts-service-{value}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def eu3_data(flop: int = 5 * 10**22) -> dict[str, Any]:
    """EU3 sub-base (graph): no figure on base-b; modification flop (default 5.0e22)."""
    data = with_modification(base_data(), flop)
    base_b(data).pop("training_compute")
    return data


EU3_FACTS = {K1: False, K2: False, P: False}


# ---- Base -------------------------------------------------------------------------------------


def test_base_does_not_apply_with_no_question() -> None:
    """Base: DOES_NOT_APPLY (TEST_NOT_MET), no questions. 3 x 2.0e22 is not over 3.0e24, and
    K1 is TRUE."""
    rule = the_rule(eu_run(load_graph(EXAMPLE / "graph.yaml"), MODEL_FACTS)[0])
    assert (rule.outcome, rule.reason, rule.law_status) == (
        DOES_NOT_APPLY,
        Reason.TEST_NOT_MET,
        "guidance",
    )
    assert rule.base.questions == ()
    assert rule.base.readings_agree is True


def test_base_developer_facts_true() -> None:
    """Base (DS5c): both developer facts TRUE, declared. component-m's developer vendor-co and
    base-b's developer base-dev are different entities with no recorded control link."""
    facts = eu_facts(load_graph(EXAMPLE / "graph.yaml"), MODEL_FACTS).facts
    for name in (D, E):
        assert facts[name].value is TriValue.TRUE, name
        assert facts[name].grade == EvidenceGrade.DECLARED, name


def test_base_reads_e_fine_tune_only() -> None:
    """e-fine-tune is the single modification edge, to base-b; e-trained-on-output is not
    counted and no derivation names it."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    assert single_derived_from_edge(graph, SUBJECT).id == "e-fine-tune"  # type: ignore[union-attr]
    result = eu_facts(graph, MODEL_FACTS)
    for derivation in result.derivations.values():
        if derivation.edge_id is not None:
            assert (derivation.edge_id, derivation.original_id) == ("e-fine-tune", "base-b")
    assert "e-trained-on-output" not in str(result.model_dump())


def test_run_needs_no_setting_file(tmp_path: Path) -> None:
    """The EU run reads only the graph and the model-facts file: with no setting file in the
    folder, it gives the base result."""
    shutil.copy(EXAMPLE / "graph.yaml", tmp_path / "graph.yaml")
    shutil.copy(MODEL_FACTS, tmp_path / MODEL_FACTS.name)
    assert not list(tmp_path.glob("setting-*.yaml"))
    alone = eu_run(load_graph(tmp_path / "graph.yaml"), tmp_path / MODEL_FACTS.name)[0]
    assert alone == eu_run(load_graph(EXAMPLE / "graph.yaml"), MODEL_FACTS)[0]


# ---- Variants EU1-EU7 ---------------------------------------------------------------------


def test_eu1_over_a_third_of_the_original() -> None:
    """EU1, from the base: modification 1.2e24 (3 x 1.2e24 over 3.0e24): APPLIES."""
    graph = graph_of(with_modification(base_data(), 12 * 10**23))
    assert outcome_of(graph, MODEL_FACTS) == (APPLIES, ())


@pytest.mark.parametrize(("flop", "expected"), [(10**24, DOES_NOT_APPLY), (10**24 + 1, APPLIES)])
def test_eu2_boundary(flop: int, expected: Outcome) -> None:
    """EU2, from the base: exactly 1.0e24 (a third of 3.0e24) does not apply; one FLOP more
    applies."""
    assert outcome_of(graph_of(with_modification(base_data(), flop)), MODEL_FACTS) == (
        expected,
        (),
    )


def test_eu3_replacement_threshold_without_systemic_risk(tmp_path: Path) -> None:
    """EU3 (sub-base), from the base: K1, K2 and the proxy recorded FALSE; no figure on
    base-b; modification 5.0e22 (3 x 5.0e22 over 10^23): APPLIES."""
    assert outcome_of(graph_of(eu3_data()), model_facts_file(tmp_path, EU3_FACTS)) == (
        APPLIES,
        (),
    )


def test_eu4_proxy_true(tmp_path: Path) -> None:
    """EU4, from EU3: proxy TRUE (3 x 5.0e22 not over 10^25): DOES_NOT_APPLY."""
    facts = model_facts_file(tmp_path, {**EU3_FACTS, P: True})
    assert outcome_of(graph_of(eu3_data()), facts) == (DOES_NOT_APPLY, ())


@pytest.mark.parametrize(
    ("flop", "expected"),
    [
        (5 * 10**22, (INSUFFICIENT, (P,))),
        (4 * 10**24, (APPLIES, ())),
        (2 * 10**22, (DOES_NOT_APPLY, ())),
    ],
)
def test_eu5_proxy_not_recorded(
    tmp_path: Path, flop: int, expected: tuple[Outcome, tuple[str, ...]]
) -> None:
    """EU5, from EU3: the proxy not recorded. 5.0e22 is over 10^23/3 but not 10^25/3, so it
    asks only for the proxy; 4.0e24 is over both and 2.0e22 over neither, with no question."""
    facts = model_facts_file(tmp_path, {K1: False, K2: False})
    assert outcome_of(graph_of(eu3_data(flop)), facts) == expected


def test_eu6_modifier_estimate(tmp_path: Path) -> None:
    """EU6, from EU3: K2 TRUE; base-b's figure restored (3.0e24, parameter_updates) with basis
    estimated; modification 5.0e22 (not over 3.0e24 / 3): DOES_NOT_APPLY."""
    data = eu3_data()
    base_b(data)["training_compute"] = base_b(base_data())["training_compute"] | {
        "basis": "estimated"
    }
    facts = model_facts_file(tmp_path, {**EU3_FACTS, K2: True})
    assert outcome_of(graph_of(data), facts) == (DOES_NOT_APPLY, ())


def test_eu7_measure_mismatch() -> None:
    """EU7, from the base: base-b's measure cumulative against the modification's
    parameter_updates: INSUFFICIENT_FACTS, asking for the original comparison."""
    data = base_data()
    base_b(data)["training_compute"]["measure"] = "cumulative"
    assert outcome_of(graph_of(data), MODEL_FACTS) == (INSUFFICIENT, (O,))


# ---- Variants EU8-EU11 (DS5c): the developer facts under the two readings -------------------


def eu1_data() -> dict[str, Any]:
    """EU1 (graph): the base with modification 1.2e24 (3 x 1.2e24 over 3.0e24)."""
    return with_modification(base_data(), 12 * 10**23)


def add_edge(data: dict[str, Any], edge: dict[str, Any]) -> dict[str, Any]:
    """data with one synthetic edge appended (documented evidence)."""
    data["edges"].append(edge | {"evidence": evidence()})
    return data


def test_eu8_control_link() -> None:
    """EU8, from EU1: a controls edge from base-dev to vendor-co. Narrow: the developers are
    linked by recorded control, so the narrow fact is FALSE (control) and the reading does not
    apply; broad: the broad fact is TRUE and the reading applies. UNSETTLED."""
    edge = {
        "id": "e-variant-control",
        "kind": "controls",
        "from": "base-dev",
        "to": "vendor-co",
        "means": "synthetic board appointment",
    }
    graph = graph_of(add_edge(eu1_data(), edge))
    derivation = eu_facts(graph, MODEL_FACTS).derivations[D]
    assert (derivation.value, derivation.link, derivation.control_edge_ids) == (
        TriValue.FALSE,
        "control",
        ("e-variant-control",),
    )
    assert readings_of(graph, MODEL_FACTS) == (
        UNSETTLED,
        {"narrow": (DOES_NOT_APPLY, ()), "broad": (APPLIES, ())},
    )


def test_eu9_ownership_without_control() -> None:
    """EU9, from EU1: an owns edge, 60 percent, from vendor-co to base-dev. Ownership is not
    read, so both developer facts stay TRUE: APPLIES, the readings agreeing."""
    edge = {
        "id": "e-variant-owns",
        "kind": "owns",
        "from": "vendor-co",
        "to": "base-dev",
        "percent": 60,
        "basis": "equity",
    }
    graph = graph_of(add_edge(eu1_data(), edge))
    facts = eu_facts(graph, MODEL_FACTS).facts
    assert (facts[D].value, facts[E].value) == (TriValue.TRUE, TriValue.TRUE)
    assert outcome_of(graph, MODEL_FACTS) == (APPLIES, ())


def test_eu10_controllers_not_recorded() -> None:
    """EU10, from EU1: att-controllers-base-dev removed. Narrow: the narrow fact is UNKNOWN
    (controllers_not_fully_recorded) and the reading asks only for it; broad: APPLIES.
    UNSETTLED."""
    data = eu1_data()
    data["attestations"] = [
        a for a in data["attestations"] if a["id"] != "att-controllers-base-dev"
    ]
    graph = graph_of(data)
    derivation = eu_facts(graph, MODEL_FACTS).derivations[D]
    assert (derivation.value, derivation.unknown_reason) == (
        TriValue.UNKNOWN,
        "controllers_not_fully_recorded",
    )
    assert readings_of(graph, MODEL_FACTS) == (
        UNSETTLED,
        {"narrow": (INSUFFICIENT, (D,)), "broad": (APPLIES, ())},
    )


def eu8_graph() -> Graph:
    """EU8's graph, as in test_eu8_control_link."""
    edge = {
        "id": "e-variant-control",
        "kind": "controls",
        "from": "base-dev",
        "to": "vendor-co",
        "means": "synthetic board appointment",
    }
    return graph_of(add_edge(eu1_data(), edge))


def eu10_graph() -> Graph:
    """EU10's graph, as in test_eu10_controllers_not_recorded."""
    data = eu1_data()
    data["attestations"] = [
        a for a in data["attestations"] if a["id"] != "att-controllers-base-dev"
    ]
    return graph_of(data)


@pytest.mark.parametrize(
    ("graph", "basis"),
    [(eu8_graph, UnsettledBasis.DECIDED_DIFFER), (eu10_graph, UnsettledBasis.PARTLY_OPEN)],
)
def test_eu8_eu10_unsettled_basis(graph: Any, basis: UnsettledBasis) -> None:
    """EU8 (narrow does not apply, broad applies): DECIDED_DIFFER; EU10 (narrow short of
    facts, broad applies): PARTLY_OPEN (D238)."""
    rule = the_rule(eu_run(graph(), MODEL_FACTS)[0])
    assert unsettled_basis(rule.base) is basis


def test_eu10_memo_lists_each_interpretation() -> None:
    """EU10's memo prints the PARTLY_OPEN sentence and each interpretation's result, and the
    narrow interpretation's missing fact (DS6b)."""
    lines = render_memo(*eu_run(eu10_graph(), MODEL_FACTS)).split("\n")
    rid = f"- [{RULE_ID}] "
    assert (
        rid + "Result: UNSETTLED. The facts supplied show, under at least one interpretation of"
        " this rule, whether its conditions are met. Under at least one other, they are"
        " insufficient to assess the rule, or the result under that interpretation rests"
        " on facts graded only as suspected. The result and summary of each interpretation"
        " are listed below, followed by any decisive facts and open points for each. If"
        " the open points are resolved, the interpretations could give the same result or"
        " different results. If they give different results, v0 expresses no view on the"
        " questions of interpretation on which the summaries differ."
    ) in lines
    assert rid + "Narrow interpretation: INSUFFICIENT_FACTS." in lines
    assert rid + f"Missing fact under the narrow interpretation: {D} (UNKNOWN)." in lines
    assert rid + "Broad interpretation: APPLIES." in lines


@pytest.mark.parametrize("graph", [eu8_graph, eu10_graph])
def test_eu8_eu10_reading_decisive_facts(graph: Any) -> None:
    """EU8 and EU10: each divergence reading carries its interpretation's decisive facts
    (D239)."""
    result, pack, _ = eu_run(graph(), MODEL_FACTS)
    (row,) = divergence_table(result, pack).rows
    assert [(r.interpretation_id, r.decisive_facts) for r in row.readings] == [
        (i.interpretation_id, i.decisive_facts) for i in the_rule(result).base.interpretations
    ]


def test_eu11_provided_by_other_entity() -> None:
    """EU11, from EU1: a provided_by edge from base-b to source-co, which is not base-b's
    developer. Both developer facts are UNKNOWN (provided_by_other_entity): INSUFFICIENT_FACTS,
    asking both."""
    edge = {"id": "e-variant-provided", "kind": "provided_by", "from": "base-b", "to": "source-co"}
    graph = graph_of(add_edge(eu1_data(), edge))
    derivations = eu_facts(graph, MODEL_FACTS).derivations
    for name in (D, E):
        assert (derivations[name].value, derivations[name].unknown_reason) == (
            TriValue.UNKNOWN,
            "provided_by_other_entity",
        ), name
    assert outcome_of(graph, MODEL_FACTS) == (INSUFFICIENT, (E, D))
    assert readings_of(graph, MODEL_FACTS)[1] == {
        "narrow": (INSUFFICIENT, (D,)),
        "broad": (INSUFFICIENT, (E,)),
    }


# ---- Variant EU12 (DS6c-fn13): the provider-service input -------------------------------------


def base_graph() -> Graph:
    """The base's graph."""
    return load_graph(EXAMPLE / "graph.yaml")


@pytest.mark.parametrize("value", [True, False])
@pytest.mark.parametrize("graph", [base_graph, eu8_graph, eu10_graph])
def test_service_input_changes_no_fact_and_no_result(
    tmp_path: Path, graph: Any, value: bool
) -> None:
    """Base, EU8 and EU10: with the input recorded true or false, every fact's value and grade
    and the EU rule's whole result are the same as with the input absent."""
    result, _, facts = eu_run(graph(), with_service(tmp_path, value))
    absent_result, _, absent_facts = eu_run(graph(), MODEL_FACTS)
    assert facts == absent_facts
    assert result == absent_result


def test_eu12_provider_service_flag_in_the_memo(tmp_path: Path) -> None:
    """EU12, from the base: the provider-service input recorded true. The result equals the
    base's; the memo prints one counsel-flag line for provider_service_modification, with its
    text, naming both developer facts, and is otherwise the base's memo with a line for each
    of the two facts' labels and one for each in the facts list."""
    graph = base_graph()
    loaded = load_model_facts_file(
        with_service(tmp_path, True), graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS
    )
    pack = rule_pack()
    facts, presentation = present_eu_facts(graph, SUBJECT, loaded, pack=pack)
    result = assess_subject(SUBJECT, "model", pack, facts.facts, as_of=TODAY)
    base_case = product_x_eu_case()
    assert result == base_case[0]
    lines = render_memo(result, pack, facts.facts, presentation).split("\n")
    base_lines = render_memo(*base_case).split("\n")
    rid = f"- [{RULE_ID}] "
    added = [line for line in lines if line not in base_lines]
    assert added == [
        rid + "Fact named in a counsel flag below: F4 Developer of the modified model distinct"
        " from the original model's developer, with no recorded control relationship (proxy)"
        " (TRUE, declared).",
        rid + "Fact named in a counsel flag below: F5 Developer of the modified model a different"
        " entity from the original model's developer (proxy) (TRUE, declared).",
        rid + "Counsel flag provider_service_modification, for F4, F5:"
        f" {FLAG_PROVIDER_SERVICE_MODIFICATION.text}",
        "- F4 Developer of the modified model distinct from the original model's developer, with"
        f" no recorded control relationship (proxy) (TRUE, declared): `{D}`.",
        "- F5 Developer of the modified model a different entity from the original model's"
        f" developer (proxy) (TRUE, declared): `{E}`.",
    ]
    assert [line for line in lines if line not in added] == base_lines


# ---- Fixture cases -------------------------------------------------------------------------


def test_loader_refuses_published_with_k1_false(tmp_path: Path) -> None:
    """From the base: K1 recorded FALSE while base-b's figure is published is refused."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    with pytest.raises(ModelFactsError):
        eu_run(graph, model_facts_file(tmp_path, {K1: False}))


def test_no_modification_figure_asks_for_it() -> None:
    """From the base: no compute on e-fine-tune: INSUFFICIENT_FACTS, whose only question is
    the original comparison."""
    graph = graph_of(with_modification(base_data(), None))
    assert outcome_of(graph, MODEL_FACTS) == (INSUFFICIENT, (O,))


@pytest.mark.parametrize(
    ("flop", "recorded", "expected"),
    [
        (2 * 10**22, {}, (DOES_NOT_APPLY, ())),
        (8 * 10**23, {P: False}, (INSUFFICIENT, (K1, K2))),
        (4 * 10**24, {P: False}, (APPLIES, ())),
    ],
)
def test_k1_and_k2_not_recorded(
    tmp_path: Path,
    flop: int,
    recorded: dict[str, bool],
    expected: tuple[Outcome, tuple[str, ...]],
) -> None:
    """From the base (basis published): K1 and K2 not recorded. 2.0e22: both branches give
    FALSE, no question (D205). 8.0e23 with the proxy FALSE: the branches disagree, asking K1
    and K2. 4.0e24: both branches give TRUE, no question."""
    graph = graph_of(with_modification(base_data(), flop))
    assert outcome_of(graph, model_facts_file(tmp_path, recorded)) == expected


# ---- V1-V4 (DS4c-2b) ------------------------------------------------------------------------


@pytest.mark.parametrize("scenario", [name for name in SCENARIOS if name != "base"])
def test_v1_to_v4_eu_result_unchanged(scenario: str) -> None:
    """component-m's EU result is unchanged in each of V1-V4."""
    build_data, _ = SCENARIOS[scenario]
    varied = eu_run(graph_of(build_data()), MODEL_FACTS)[0]
    assert varied == eu_run(load_graph(EXAMPLE / "graph.yaml"), MODEL_FACTS)[0]


# ---- Snapshots -------------------------------------------------------------------------------


def product_x_eu_case() -> tuple[SubjectResult, RulePack, dict[str, Fact], Presentation]:
    """The fixed EU run: Product X's graph and model-facts-component-m.yaml, the full pack
    (RULES_TODAY), present_eu_facts, component-m (model), as_of TODAY (DS6c1)."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    loaded = load_model_facts_file(
        MODEL_FACTS, graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS
    )
    pack = rule_pack()
    facts, presentation = present_eu_facts(graph, SUBJECT, loaded, pack=pack)
    result = assess_subject(SUBJECT, "model", pack, facts.facts, as_of=TODAY)
    return result, pack, facts.facts, presentation


def build_product_x_eu_memo(tmp_path: Path) -> str:
    """product_x_eu_memo.md (tmp_path unused; the OUTPUTS signature)."""
    return render_memo(*product_x_eu_case())


def build_product_x_eu_result(tmp_path: Path) -> str:
    """product_x_eu_result.json (tmp_path unused; the OUTPUTS signature)."""
    return render_result_json(*product_x_eu_case())

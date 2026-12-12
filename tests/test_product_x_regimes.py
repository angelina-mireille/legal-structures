"""Product X under DHS, s. 1532 and DoW (DS4c-2b).

A three-regime run: Product X's graph and its one match file, loaded with all six
excluded-source records; derive_role_facts with all six records; one setting file; the
real rule pack (RULES_TODAY); as_of TODAY. Results are laid out as one D17 divergence
table per setting. Every graph, match and setting here is synthetic.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from test_product_x_rules import (
    APPLIES,
    EXCLUDE,
    NEW_OPERATIVE,
    NOT_BOUND,
    NOT_MET,
    PX,
    REMOVE,
    case_base,
    derive,
    key,
    reading,
    rule,
    rule_pack,
    true_facts,
)

from core.divergence import DivergenceRow, divergence_table
from core.evaluator import Fact, TriValue
from core.outcomes import Outcome, UnsettledBasis, unsettled_basis
from core.presentation import Presentation
from core.render import render_memo, render_result_json
from core.results import SubjectResult
from core.rules import RulePack
from downstream import product_x as px
from downstream.roles import RoleFactSet

SR = "US-NDAA-1532-REMOVE"
SC = "US-NDAA-1532-CONTRACTOR"
DP = "US-DOW-FASCSA-PROCUREMENT"
DC = "US-DOW-FASCSA-CONTRACTOR"
OPERATIVE = (EXCLUDE, REMOVE, *NEW_OPERATIVE)

SETTINGS = ("civilian", "dod-system", "defense-services-contract", "civilian-nss", "defense-sci")
NON_DHS_ROLES = ("c2a", "c2b", "dow_named", "dow_listed", "dow_assets")
DHS_CONTEXT = (
    "context.civilian_agency_it_or_procurement",
    "context.nss_or_sci_system",
    "context.used_to_provide_to_civilian_agencies",
)

# Setting -> facts that may be removed without leaving any binding rule unresolved.
# used_to_provide_to_civilian_agencies is read by US-DHS-2026-01-EXCLUDE's broad
# interpretation, not by a binding rule; it decides that interpretation in the derived
# variant, so the civilian setting keeps it.
MINIMAL_ALLOWLIST: dict[str, frozenset[str]] = {
    "civilian": frozenset({"context.used_to_provide_to_civilian_agencies"}),
}


# ---- Building and running -------------------------------------------------------------------


def row_key(row: DivergenceRow) -> tuple:
    """(outcome, reason, direction, readings); readings only for an UNSETTLED row."""
    readings = tuple((r.interpretation_id, r.outcome, r.reason, r.direction) for r in row.readings)
    return (row.outcome, row.reason, row.direction, readings)


def table_keys(result: SubjectResult) -> dict[str, tuple]:
    """The D17 divergence table, as rule id -> row key, for the six operative rules."""
    table = divergence_table(result, rule_pack())
    return {row.rule_id: row_key(row) for row in table.rows}


# ---- Expected rows --------------------------------------------------------------------------

NB = (*NOT_BOUND, ())
DNA = (*NOT_MET, ())
BOTH_APPLY = (*APPLIES, ())
SPLIT = (
    Outcome.UNSETTLED,
    None,
    None,
    (("broad", *APPLIES), ("narrow", *NOT_MET)),
)


def expected(**rows: tuple) -> dict[str, tuple]:
    """Every operative rule NB unless named (E, R, SR, SC, DP, DC)."""
    names = {"E": EXCLUDE, "R": REMOVE, "SR": SR, "SC": SC, "DP": DP, "DC": DC}
    table = dict.fromkeys(OPERATIVE, NB)
    for short, row in rows.items():
        table[names[short]] = row
    return table


BASE_EXPECTED: dict[str, dict[str, tuple]] = {
    "civilian": expected(E=DNA, R=SPLIT),
    "dod-system": expected(SR=DNA, DP=DNA),
    "defense-services-contract": expected(SC=DNA, DC=DNA),
    "civilian-nss": expected(DP=DNA),
    "defense-sci": expected(SR=DNA),
}


# ---- Base -------------------------------------------------------------------------------------


def test_base_all_role_facts_false() -> None:
    """In base, every derived fact for c2a, c2b, dow_named, dow_listed and dow_assets is
    FALSE: none TRUE, none UNKNOWN."""
    facts = px.three_regime_facts(PX, "civilian")
    found = {
        name: (fact.value, facts.derivations[name].fact_gaps)
        for name, fact in facts.facts.items()
        if name.split(".", 1)[0] in NON_DHS_ROLES
    }
    assert {name.split(".", 1)[0] for name in found} == set(NON_DHS_ROLES)
    assert {name: v for name, v in found.items() if v[0] is not TriValue.FALSE} == {}


@pytest.mark.parametrize("setting_name", SETTINGS)
def test_setting_is_sufficient(setting_name: str) -> None:
    """On base, no operative rule's binding is unresolved."""
    result = px.assess_all(PX, px.three_regime_facts(PX, setting_name))
    assert [r for r in OPERATIVE if rule(result, r).base.binding_unresolved] == []


@pytest.mark.parametrize("setting_name", SETTINGS)
def test_setting_is_minimal(setting_name: str) -> None:
    """On base, removing any one recorded fact leaves some operative rule's binding
    unresolved, apart from the allowlisted facts."""
    recorded = px.load_setting(PX, setting_name, px.base_graph(PX)).facts
    allowed = MINIMAL_ALLOWLIST.get(setting_name, frozenset())
    assert allowed <= set(recorded)
    not_needed = []
    for fact in recorded:
        result = px.assess_all(
            PX, px.three_regime_facts(PX, setting_name, change_setting=px.without_fact(fact))
        )
        if not any(rule(result, r).base.binding_unresolved for r in OPERATIVE):
            not_needed.append(fact)
    assert set(not_needed) == allowed


@pytest.mark.parametrize("setting_name", SETTINGS)
def test_base_divergence(setting_name: str) -> None:
    """Base: the D17 table under each setting, row by row."""
    assert (
        table_keys(px.assess_all(PX, px.three_regime_facts(PX, setting_name)))
        == BASE_EXPECTED[setting_name]
    )


def test_base_remove_unsettled_basis() -> None:
    """Base, civilian: US-DHS-2026-01-REMOVE's readings (narrow not met, broad applies) are
    DECIDED_DIFFER (D238)."""
    found = rule(px.assess_all(PX, px.three_regime_facts(PX, "civilian")), REMOVE)
    assert unsettled_basis(found.base) is UnsettledBasis.DECIDED_DIFFER


def test_base_remove_reading_decisive_facts() -> None:
    """Base, civilian: each divergence reading of US-DHS-2026-01-REMOVE carries its
    interpretation's decisive facts (D239)."""
    result = px.assess_all(PX, px.three_regime_facts(PX, "civilian"))
    row = next(r for r in divergence_table(result, rule_pack()).rows if r.rule_id == REMOVE)
    assert [(r.interpretation_id, r.decisive_facts) for r in row.readings] == [
        (i.interpretation_id, i.decisive_facts) for i in rule(result, REMOVE).base.interpretations
    ]


def test_civilian_dhs_equals_agency_it() -> None:
    """On base, the civilian setting gives the DHS facts, derivations and unassessed paths of
    the agency-it run; the three DHS context facts have the same values and grades."""
    three = px.three_regime_facts(PX, "civilian")
    agency = derive(case_base())
    assert {k: v for k, v in three.facts.items() if k.startswith("dhs.")} == {
        k: v for k, v in agency.facts.items() if k.startswith("dhs.")
    }
    assert {k: v for k, v in three.derivations.items() if k.startswith("dhs.")} == {
        k: v for k, v in agency.derivations.items() if k.startswith("dhs.")
    }
    assert {f: three.facts[f] for f in DHS_CONTEXT} == {f: agency.facts[f] for f in DHS_CONTEXT}
    assert three.unassessed_paths["dhs"] == agency.unassessed_paths["dhs"]
    assert three.unassessed_truncated["dhs"] == agency.unassessed_truncated["dhs"]


def test_civilian_dhs_results_equal_agency_it() -> None:
    """On base, each DHS rule's result under civilian (six records) equals its result under
    agency-it (the DHS record only): outcome, reason, direction and each interpretation's
    (interpretation_id, outcome, reason, direction). Backs REPORT_LEGEND_AGENCY_IT_NOTE
    (DS6d3), beside test_civilian_dhs_equals_agency_it, which compares the facts."""
    three = px.assess_all(PX, px.three_regime_facts(PX, "civilian"))
    agency = px.assess(PX, derive(case_base()))

    def result_of(result: SubjectResult, rule_id: str) -> tuple:
        found = rule(result, rule_id)
        readings = tuple(
            (i.interpretation_id, i.outcome, i.reason, i.direction)
            for i in found.base.interpretations
        )
        return (found.outcome, found.reason, found.direction, readings)

    for rule_id in (EXCLUDE, REMOVE):
        assert result_of(three, rule_id) == result_of(agency, rule_id), rule_id


# ---- Variants (DS4c-2b step 2): each one change from base ------------------------------------


# Scenario -> (graph data builder, match change); other test modules import it.
SCENARIOS = px.SCENARIOS


CURATED: dict[tuple[str, str], dict[str, tuple]] = {
    ("direct", "civilian"): expected(E=SPLIT, R=BOTH_APPLY),
    ("direct", "dod-system"): expected(SR=BOTH_APPLY, DP=BOTH_APPLY),
    ("direct", "defense-services-contract"): expected(SC=BOTH_APPLY, DC=SPLIT),
    ("derived", "civilian"): expected(E=SPLIT, R=BOTH_APPLY),
    ("derived", "dod-system"): expected(SR=SPLIT, DP=SPLIT),
    ("listed_teacher", "dod-system"): expected(SR=DNA, DP=DNA),
    ("clause_b_chain", "dod-system"): expected(SR=SPLIT, DP=DNA),
}


@pytest.mark.parametrize(("scenario", "setting_name"), list(CURATED))
def test_curated_divergence(scenario: str, setting_name: str) -> None:
    """Each curated variant: the D17 table under its setting, row by row."""
    result = px.assess_all(PX, px.scenario_facts(PX, scenario, setting_name))
    assert table_keys(result) == CURATED[(scenario, setting_name)]


DOW_NAMED_E1 = "dow_named.software.incorporates_model_developed_or_provided_by_named_source"


def test_direct_contractor_split_is_contractor_scope_alone() -> None:
    """V1 under defense-services-contract: DC's narrow interpretation reads its article fact
    as TRUE and fails only on the procurement-setting test; broad applies."""
    result = px.assess_all(PX, px.scenario_facts(PX, "direct", "defense-services-contract"))
    narrow = reading(rule(result, DC), "narrow")
    assert key(narrow) == NOT_MET
    assert true_facts(narrow) == {DOW_NAMED_E1}
    trigger = narrow.evaluation.trigger
    assert trigger is not None
    values = {leaf.fact: leaf.value for leaf in trigger.leaves}
    assert values["context.dow_system"] is TriValue.FALSE
    assert values["context.civilian_nss"] is TriValue.FALSE
    assert key(reading(rule(result, DC), "broad")) == APPLIES


def paths(facts: RoleFactSet, role: str) -> list[list[str]]:
    """A role's unassessed paths, as lists of edge ids."""
    return [[e.id for e in path.edges] for path in facts.unassessed_paths[role]]


def test_listed_teacher_asset_facts_false_and_route_reported() -> None:
    """V3 under dod-system: both dow_assets facts are FALSE; the only dow_assets unassessed
    route reaches the listed model through training on outputs (D141)."""
    facts = px.scenario_facts(PX, "listed_teacher", "dod-system")
    for fact in (
        "dow_assets.software.is_or_incorporates_listed_model_or_application",
        "dow_assets.software.incorporates_model_derived_from_listed_model",
    ):
        assert facts.facts[fact].value is TriValue.FALSE, fact
    assert paths(facts, "dow_assets") == [["e-incorporates", "e-trained-on-output"]]


def test_clause_b_chain_details() -> None:
    """V4 under dod-system: DHS unassessed paths as base; dow_listed reports the route over
    the two funds edges; c2b funded_by is FALSE; SR broad is TRUE on the chain fact alone."""
    facts = px.scenario_facts(PX, "clause_b_chain", "dod-system")
    base = px.scenario_facts(PX, "base", "dod-system")
    assert facts.unassessed_paths["dhs"] == base.unassessed_paths["dhs"]
    assert paths(facts, "dow_listed") == [
        ["e-dev-product", "e-fund-hold-h-vendor", "e-fund-f-hold-h"]
    ]
    funded_by = "c2b.software.is_or_incorporates_ai_developed_by_entity_funded_by_named_source"
    assert facts.facts[funded_by].value is TriValue.FALSE
    broad = reading(rule(px.assess_all(PX, facts), SR), "broad")
    assert true_facts(broad) == {
        "c2b.software.is_or_incorporates_ai_developed_by_entity_funded_through_chain"
    }


def test_headline_three_lineages_two_settings() -> None:
    """Three lineages from Product X to the same named source, under the civilian and
    dod-system settings, as v0's interpretations produce them. Direct incorporation of the
    named source's model: US-DHS-2026-01-REMOVE, US-NDAA-1532-REMOVE and
    US-DOW-FASCSA-PROCUREMENT apply under both interpretations. Training on the outputs of
    the named source's model: US-DHS-2026-01-REMOVE is UNSETTLED, and the s. 1532 and DoW
    tests are not met. Fine-tuning from the named source's model: US-DHS-2026-01-REMOVE
    applies under both interpretations, and US-NDAA-1532-REMOVE and US-DOW-FASCSA-PROCUREMENT
    are UNSETTLED. US-DHS-2026-01-EXCLUDE is UNSETTLED for the direct and fine-tuned lineages
    and does not apply to training on outputs."""
    found = {}
    for scenario in ("direct", "base", "derived"):
        civilian = px.assess_all(PX, px.scenario_facts(PX, scenario, "civilian"))
        dod = px.assess_all(PX, px.scenario_facts(PX, scenario, "dod-system"))
        found[scenario] = (
            key(rule(civilian, REMOVE)),
            key(rule(civilian, EXCLUDE)),
            key(rule(dod, SR)),
            key(rule(dod, DP)),
        )
    unsettled = (Outcome.UNSETTLED, None, None)
    assert found == {
        "direct": (APPLIES, unsettled, APPLIES, APPLIES),
        "base": (unsettled, NOT_MET, NOT_MET, NOT_MET),
        "derived": (APPLIES, unsettled, unsettled, unsettled),
    }


# ---- The three-regime snapshot (DS6d1) ---------------------------------------------------------


def product_x_three_regime_case() -> tuple[SubjectResult, RulePack, dict[str, Fact], Presentation]:
    """The three-regime run: Product X's base graph, the six records, the match file,
    setting-dod-system.yaml, the real pack (RULES_TODAY), present_role_facts, as_of TODAY."""
    return px.product_x_three_regime_case(PX)


def build_product_x_three_regime_memo(tmp_path: Path) -> str:
    """product_x_three_regime_memo.md (tmp_path unused; the OUTPUTS signature)."""
    return render_memo(*product_x_three_regime_case())


def build_product_x_three_regime_result(tmp_path: Path) -> str:
    """product_x_three_regime_result.json (tmp_path unused; the OUTPUTS signature)."""
    return render_result_json(*product_x_three_regime_case())


TRAINING_ON_OUTPUTS = (
    "product-x -[incorporates]-> component-m -[trained_on_output_of]-> teacher-t"
    " -[developed_by]-> source-co"
)
# Role -> its route-list target, as ROUTE_TARGET prints it.
THREE_REGIME_TARGETS = {
    "c2a": "Clause (A) named source (excluded-source record `us-pl-119-60-s1532-c2a`)",
    "dow_named": "Named source (excluded-source record `us-dow-fascsa-named-source`)",
}


def test_three_regime_training_on_outputs_routes(tmp_path: Path) -> None:
    """Base under dod-system (D81, closing DS6 item C): every route the regime route lists
    print for the c2a and dow_named targets, in order, is the training-on-outputs path; the
    walk reports exactly that one path for each role, as edge ids."""
    memo = build_product_x_three_regime_memo(tmp_path)
    for role, target in THREE_REGIME_TARGETS.items():
        prefix = f"- Route to {target} that no fact found true explains: "
        assert [line for line in memo.split("\n") if line.startswith(prefix)] == [
            prefix + TRAINING_ON_OUTPUTS + "."
        ], role
        assert f"- Routes to {target} that no fact found true explains: v0 stopped" not in memo
    facts = px.scenario_facts(PX, "base", "dod-system")
    assert facts.facts == product_x_three_regime_case()[2]
    for role in THREE_REGIME_TARGETS:
        assert paths(facts, role) == [["e-incorporates", "e-trained-on-output", "e-dev-teacher"]]
        assert facts.unassessed_truncated[role] is False

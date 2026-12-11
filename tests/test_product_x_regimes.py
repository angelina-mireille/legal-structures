"""Product X under DHS, s. 1532 and DoW (DS4c-2b).

A three-regime run: Product X's graph and its one match file, loaded with all six
excluded-source records; derive_role_facts with all six records; one setting file; the
real rule pack (RULES_TODAY); as_of TODAY. Results are laid out as one D17 divergence
table per setting. Every graph, match and setting here is synthetic.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import PRODUCT_X_SETTINGS_TODAY, RECORDS_TODAY
from test_product_x_rules import (
    APPLIES,
    EXAMPLE,
    EXCLUDE,
    NEW_OPERATIVE,
    NOT_BOUND,
    NOT_MET,
    REMOVE,
    REPO,
    TODAY,
    base_data,
    case_base,
    derive,
    edge,
    key,
    reading,
    rule,
    rule_pack,
    true_facts,
)

from core.divergence import DivergenceRow, divergence_table
from core.evaluator import Fact, TriValue
from core.graph import Graph
from core.outcomes import Outcome, UnsettledBasis, unsettled_basis
from core.presentation import Presentation
from core.render import render_memo, render_result_json
from core.results import SubjectResult, assess_subject
from core.rules import RulePack
from downstream.excluded_sources import (
    ExcludedSource,
    MatchFile,
    load_excluded_sources,
    load_matches,
)
from downstream.facts import SUPPLIED_FACTS
from downstream.present import present_role_facts
from downstream.roles import RoleFactSet, derive_role_facts
from downstream.settings import LoadedSetting, load_setting_file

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


def all_records() -> tuple[ExcludedSource, ...]:
    """The six excluded-source records in data/excluded-sources."""
    return load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    ).records


def load_setting(name: str, graph: Graph) -> LoadedSetting:
    """One of the five DS4c-2b setting files, loaded with PRODUCT_X_SETTINGS_TODAY."""
    return load_setting_file(
        EXAMPLE / f"setting-{name}.yaml", graph, PRODUCT_X_SETTINGS_TODAY, SUPPLIED_FACTS
    )


def three_regime_facts(
    setting_name: str,
    data: dict[str, Any] | None = None,
    change_matches: Callable[[dict[str, Any]], None] | None = None,
    change_setting: Callable[[LoadedSetting], LoadedSetting] | None = None,
) -> RoleFactSet:
    """derive_role_facts with all six records, on the (changed) graph, match file and setting."""
    graph = Graph.model_validate(data if data is not None else base_data())
    records = all_records()
    matches = load_matches(EXAMPLE / "matches.yaml", graph, records)
    if change_matches is not None:
        match_data = matches.model_dump(mode="json")
        change_matches(match_data)
        matches = MatchFile.model_validate(match_data)
    setting = load_setting(setting_name, graph)
    if change_setting is not None:
        setting = change_setting(setting)
    return derive_role_facts(graph, "product-x", matches, records, setting)


def base_graph() -> Graph:
    """Product X's graph as stored."""
    return Graph.model_validate(base_data())


def assess_all(facts: RoleFactSet) -> SubjectResult:
    """assess_subject for product-x on the real pack as of TODAY."""
    return assess_subject("product-x", "software", rule_pack(), facts.facts, as_of=TODAY)


def row_key(row: DivergenceRow) -> tuple:
    """(outcome, reason, direction, readings); readings only for an UNSETTLED row."""
    readings = tuple((r.interpretation_id, r.outcome, r.reason, r.direction) for r in row.readings)
    return (row.outcome, row.reason, row.direction, readings)


def table_keys(result: SubjectResult) -> dict[str, tuple]:
    """The D17 divergence table, as rule id -> row key, for the six operative rules."""
    table = divergence_table(result, rule_pack())
    return {row.rule_id: row_key(row) for row in table.rows}


def without_fact(fact: str) -> Callable[[LoadedSetting], LoadedSetting]:
    """A setting change leaving one recorded fact out (UNKNOWN)."""

    def change(setting: LoadedSetting) -> LoadedSetting:
        facts = {name: item for name, item in setting.facts.items() if name != fact}
        return setting.model_copy(update={"facts": facts})

    return change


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
    facts = three_regime_facts("civilian")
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
    result = assess_all(three_regime_facts(setting_name))
    assert [r for r in OPERATIVE if rule(result, r).base.binding_unresolved] == []


@pytest.mark.parametrize("setting_name", SETTINGS)
def test_setting_is_minimal(setting_name: str) -> None:
    """On base, removing any one recorded fact leaves some operative rule's binding
    unresolved, apart from the allowlisted facts."""
    recorded = load_setting(setting_name, base_graph()).facts
    allowed = MINIMAL_ALLOWLIST.get(setting_name, frozenset())
    assert allowed <= set(recorded)
    not_needed = []
    for fact in recorded:
        result = assess_all(three_regime_facts(setting_name, change_setting=without_fact(fact)))
        if not any(rule(result, r).base.binding_unresolved for r in OPERATIVE):
            not_needed.append(fact)
    assert set(not_needed) == allowed


@pytest.mark.parametrize("setting_name", SETTINGS)
def test_base_divergence(setting_name: str) -> None:
    """Base: the D17 table under each setting, row by row."""
    assert table_keys(assess_all(three_regime_facts(setting_name))) == BASE_EXPECTED[setting_name]


def test_base_remove_unsettled_basis() -> None:
    """Base, civilian: US-DHS-2026-01-REMOVE's readings (narrow not met, broad applies) are
    DECIDED_DIFFER (D238)."""
    found = rule(assess_all(three_regime_facts("civilian")), REMOVE)
    assert unsettled_basis(found.base) is UnsettledBasis.DECIDED_DIFFER


def test_base_remove_reading_decisive_facts() -> None:
    """Base, civilian: each divergence reading of US-DHS-2026-01-REMOVE carries its
    interpretation's decisive facts (D239)."""
    result = assess_all(three_regime_facts("civilian"))
    row = next(r for r in divergence_table(result, rule_pack()).rows if r.rule_id == REMOVE)
    assert [(r.interpretation_id, r.decisive_facts) for r in row.readings] == [
        (i.interpretation_id, i.decisive_facts) for i in rule(result, REMOVE).base.interpretations
    ]


def test_civilian_dhs_equals_agency_it() -> None:
    """On base, the civilian setting gives the DHS facts, derivations and unassessed paths of
    the agency-it run; the three DHS context facts have the same values and grades."""
    three = three_regime_facts("civilian")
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


# ---- Variants (DS4c-2b step 2): each one change from base ------------------------------------


def approved(source_ref: str) -> dict[str, Any]:
    """A documented evidence block with an approved synthetic source_ref."""
    return {
        "grade": "documented",
        "source_ref": source_ref,
        "recorded_by": "user",
        "recorded_on": "2026-12-05",
    }


def case_direct() -> dict[str, Any]:
    """V1 direct: product-x incorporates teacher-t (the construction of case_v3)."""
    data = base_data()
    data["edges"].append(edge("e-inc-teacher", "incorporates", "product-x", "teacher-t"))
    return data


def case_derived() -> dict[str, Any]:
    """V2 derived: e-dev-base points to source-co instead of base-dev."""
    data = base_data()
    for item in data["edges"]:
        if item["id"] == "e-dev-base":
            item["to"] = "source-co"
    return data


def listed_teacher(matches: dict[str, Any]) -> None:
    """V3 listed_teacher: teacher-t asset-matched to the DoW listed models and applications."""
    matches["asset_matches"].append(
        {
            "id": "am-teacher-t-listed-02",
            "node": "teacher-t",
            "excluded_source": "us-dow-fascsa-listed-models-apps",
            "printed_names": ["listed_02"],
            "basis": "declared_name",
            "note": "Synthetic: the teacher model's card declares the name of this list entry.",
            "evidence": approved("synthetic: teacher model card"),
        }
    )


def case_clause_b_chain() -> dict[str, Any]:
    """V4 clause_b_chain (graph): fund-f funds hold-h, which funds vendor-co, as two
    separate edges with no through list."""
    data = base_data()
    data["nodes"] += [
        {
            "id": "fund-f",
            "kind": "entity",
            "entity_type": "organisation",
            "evidence": approved("synthetic: fund registry extract"),
        },
        {
            "id": "hold-h",
            "kind": "entity",
            "entity_type": "organisation",
            "evidence": approved("synthetic: company registry extract for the holding company"),
        },
    ]
    for edge_id, start, end in (
        ("e-fund-f-hold-h", "fund-f", "hold-h"),
        ("e-fund-hold-h-vendor", "hold-h", "vendor-co"),
    ):
        data["edges"].append(
            {
                "id": edge_id,
                "kind": "funds",
                "from": start,
                "to": end,
                "evidence": approved("synthetic: funding agreement"),
            }
        )
    return data


def clause_b_chain_matches(matches: dict[str, Any]) -> None:
    """V4 clause_b_chain (matches): fund-f matched to the c2b and DoW listed-affiliates
    records."""
    matches["matches"] += [
        {
            "id": "m-fund-f-c2b",
            "entity": "fund-f",
            "excluded_source": "us-pl-119-60-s1532-c2b",
            "printed_names": ["c2b"],
            "note": "Synthetic. This entity is also matched, separately, to the DoW"
            " listed-affiliates record; v0 does not assess any relation between the two"
            " records.",
            "evidence": approved(
                "synthetic: company registry extract matched to the provision's printed name"
            ),
        },
        {
            "id": "m-fund-f-dow-listed",
            "entity": "fund-f",
            "excluded_source": "us-dow-fascsa-listed-affiliates",
            "printed_names": ["affiliate_05"],
            "note": "Synthetic. This entity is also matched, separately, to the s. 1532(c)(2)(B)"
            " record; v0 does not assess any relation between the two records.",
            "evidence": approved(
                "synthetic: company registry extract matched to the record's printed name"
            ),
        },
    ]


# Scenario -> (graph data builder, match change).
SCENARIOS: dict[
    str, tuple[Callable[[], dict[str, Any]], Callable[[dict[str, Any]], None] | None]
] = {
    "base": (base_data, None),
    "direct": (case_direct, None),
    "derived": (case_derived, None),
    "listed_teacher": (base_data, listed_teacher),
    "clause_b_chain": (case_clause_b_chain, clause_b_chain_matches),
}


def scenario_facts(scenario: str, setting_name: str) -> RoleFactSet:
    """The three-regime facts for one scenario under one setting."""
    build_data, change_matches = SCENARIOS[scenario]
    return three_regime_facts(setting_name, build_data(), change_matches)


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
    result = assess_all(scenario_facts(scenario, setting_name))
    assert table_keys(result) == CURATED[(scenario, setting_name)]


DOW_NAMED_E1 = "dow_named.software.incorporates_model_developed_or_provided_by_named_source"


def test_direct_contractor_split_is_contractor_scope_alone() -> None:
    """V1 under defense-services-contract: DC's narrow interpretation reads its article fact
    as TRUE and fails only on the procurement-setting test; broad applies."""
    result = assess_all(scenario_facts("direct", "defense-services-contract"))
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
    facts = scenario_facts("listed_teacher", "dod-system")
    for fact in (
        "dow_assets.software.is_or_incorporates_listed_model_or_application",
        "dow_assets.software.incorporates_model_derived_from_listed_model",
    ):
        assert facts.facts[fact].value is TriValue.FALSE, fact
    assert paths(facts, "dow_assets") == [["e-incorporates", "e-trained-on-output"]]


def test_clause_b_chain_details() -> None:
    """V4 under dod-system: DHS unassessed paths as base; dow_listed reports the route over
    the two funds edges; c2b funded_by is FALSE; SR broad is TRUE on the chain fact alone."""
    facts = scenario_facts("clause_b_chain", "dod-system")
    base = scenario_facts("base", "dod-system")
    assert facts.unassessed_paths["dhs"] == base.unassessed_paths["dhs"]
    assert paths(facts, "dow_listed") == [
        ["e-dev-product", "e-fund-hold-h-vendor", "e-fund-f-hold-h"]
    ]
    funded_by = "c2b.software.is_or_incorporates_ai_developed_by_entity_funded_by_named_source"
    assert facts.facts[funded_by].value is TriValue.FALSE
    broad = reading(rule(assess_all(facts), SR), "broad")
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
        civilian = assess_all(scenario_facts(scenario, "civilian"))
        dod = assess_all(scenario_facts(scenario, "dod-system"))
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
    graph = base_graph()
    records = all_records()
    matches = load_matches(EXAMPLE / "matches.yaml", graph, records)
    setting = load_setting("dod-system", graph)
    pack = rule_pack()
    facts, presentation = present_role_facts(
        graph, "product-x", matches, records, setting, pack=pack
    )
    result = assess_subject("product-x", "software", pack, facts.facts, as_of=TODAY)
    return result, pack, facts.facts, presentation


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
    facts = scenario_facts("base", "dod-system")
    assert facts.facts == product_x_three_regime_case()[2]
    for role in THREE_REGIME_TARGETS:
        assert paths(facts, role) == [["e-incorporates", "e-trained-on-output", "e-dev-teacher"]]
        assert facts.unassessed_truncated[role] is False

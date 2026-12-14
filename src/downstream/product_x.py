"""Product X builders and runs (DS6d3 step 1: moved from the Product X tests unchanged).

Every graph, match and setting built here is synthetic. Each builder takes a ProductXSetup
first: the example folder, the data folders and the fixed dates are passed in, never read
from a path or a clock fixed in src.

- The DHS-only runs (formerly tests/test_product_x_rules.py): the DHS record only, the
  agency-it setting; dhs_base and the variants dhs_v1 to dhs_v12.
- The three-regime runs (formerly tests/test_product_x_regimes.py): all six excluded-source
  records, one of five setting files; the scenarios base, direct, derived, listed_teacher
  and clause_b_chain.
- The EU runs (formerly tests/test_product_x_eu.py): component-m against the EU rule; the
  variants eu1, eu3, eu8 and eu10.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict

from core.evaluator import Fact, TriValue
from core.graph import Graph, PlainDate, load_graph
from core.outcomes import InterpretationOutcome
from core.presentation import Presentation
from core.render import render_memo, render_result_json
from core.report import (
    HeadlineColumn,
    HeadlineRow,
    ReportInput,
    ReportRun,
    Variant,
    VariantComparison,
    render_report,
)
from core.results import RuleResult, SubjectResult, assess_subject
from core.rules import RulePack, load_rule_pack
from downstream.eu_facts import EuFactSet, derive_eu_model_facts
from downstream.excluded_sources import (
    ExcludedSource,
    MatchFile,
    load_excluded_sources,
    load_matches,
)
from downstream.facts import MODEL_SUPPLIED_FACTS, SUPPLIED_FACTS
from downstream.known_regimes import load_known_regimes, render_table
from downstream.model_facts import load_model_facts_file
from downstream.present import present_eu_facts, present_role_facts
from downstream.roles import RoleFactSet, derive_role_facts
from downstream.settings import LoadedSetting, load_setting_file

DHS_RECORD_ID = "us-dhs-2026-01-named-source"
SUBJECT = "product-x"
EU_SUBJECT = "component-m"


class ProductXSetup(BaseModel):
    """Where Product X's inputs are and the fixed dates its runs use.

    example: the Product X example folder (graph, matches, settings, model facts).
    excluded_sources, sources, rules, known_regimes: the data folders and file.
    rules_today, records_today, settings_today: the dates the loaders are given.
    as_of: the assessment date.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    example: Path
    excluded_sources: Path
    sources: Path
    rules: Path
    known_regimes: Path
    rules_today: PlainDate
    records_today: PlainDate
    settings_today: PlainDate
    as_of: PlainDate


# ---- Shared ---------------------------------------------------------------------------------


def rule_pack(setup: ProductXSetup) -> RulePack:
    """The rule pack in the rules folder."""
    return load_rule_pack(setup.rules, setup.sources, setup.rules_today)


def base_data(setup: ProductXSetup) -> dict[str, Any]:
    """Product X's graph as plain data, ready to change and rebuild."""
    return load_graph(setup.example / "graph.yaml").model_dump(by_alias=True, mode="json")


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


def rule(result: SubjectResult, rule_id: str) -> RuleResult:
    """One rule's result."""
    return next(r for regime in result.regimes for r in regime.rules if r.rule_id == rule_id)


def reading(result: RuleResult, reading_id: str) -> InterpretationOutcome:
    """One reading's outcome."""
    return next(i for i in result.base.interpretations if i.interpretation_id == reading_id)


def key(item: RuleResult | InterpretationOutcome) -> tuple:
    """(outcome, reason, direction)."""
    return (item.outcome, item.reason, item.direction)


# ---- DHS-only runs: the DHS record, setting-agency-it.yaml --------------------------------------


def dhs_record(setup: ProductXSetup) -> ExcludedSource:
    """The DHS excluded-source record from the excluded-sources folder."""
    pack = load_excluded_sources(setup.excluded_sources, setup.sources, setup.records_today)
    return next(r for r in pack.records if r.id == DHS_RECORD_ID)


@dataclass(frozen=True)
class Inputs:
    """One case's inputs: graph, DHS record, match file and setting."""

    graph: Graph
    record: ExcludedSource
    matches: MatchFile
    setting: LoadedSetting


def build(
    setup: ProductXSetup,
    data: dict[str, Any] | None = None,
    change_matches: Callable[[MatchFile], MatchFile] | None = None,
    change_setting: Callable[[LoadedSetting], LoadedSetting] | None = None,
) -> Inputs:
    """Inputs for product-x, with an optional changed graph, match file or setting."""
    graph = Graph.model_validate(data if data is not None else base_data(setup))
    record = dhs_record(setup)
    matches = load_matches(
        setup.example / "matches.yaml",
        graph,
        load_excluded_sources(setup.excluded_sources, setup.sources, setup.records_today).records,
    )
    setting = load_setting_file(
        setup.example / "setting-agency-it.yaml", graph, setup.as_of, SUPPLIED_FACTS
    )
    if change_matches is not None:
        matches = change_matches(matches)
    if change_setting is not None:
        setting = change_setting(setting)
    return Inputs(graph, record, matches, setting)


def derive(inputs: Inputs) -> RoleFactSet:
    """derive_role_facts for product-x on one case's inputs, with the DHS record only."""
    return derive_role_facts(inputs.graph, SUBJECT, inputs.matches, [inputs.record], inputs.setting)


def assess(setup: ProductXSetup, facts: RoleFactSet) -> SubjectResult:
    """assess_subject for product-x as of setup.as_of."""
    return assess_subject(SUBJECT, "software", rule_pack(setup), facts.facts, as_of=setup.as_of)


def dhs_base(setup: ProductXSetup) -> Inputs:
    """Product X as stored."""
    return build(setup)


def dhs_v1(setup: ProductXSetup) -> Inputs:
    """e-trained-on-output graded suspected."""
    data = base_data(setup)
    for item in data["edges"]:
        if item["id"] == "e-trained-on-output":
            item["evidence"] = evidence("suspected")
    return build(setup, data)


def dhs_v2(setup: ProductXSetup) -> Inputs:
    """att-lineage removed."""
    data = base_data(setup)
    data["attestations"] = [a for a in data["attestations"] if a["id"] != "att-lineage"]
    return build(setup, data)


def dhs_v3(setup: ProductXSetup) -> Inputs:
    """product-x incorporates teacher-t."""
    data = base_data(setup)
    data["edges"].append(edge("e-inc-teacher", "incorporates", "product-x", "teacher-t"))
    return build(setup, data)


def dhs_v4(setup: ProductXSetup) -> Inputs:
    """A component provided by source-co."""
    data = base_data(setup)
    data["nodes"].append(node("lib-s", "software", form="library"))
    data["edges"] += [
        edge("e-prov-lib", "provided_by", "lib-s", "source-co"),
        edge("e-inc-lib", "incorporates", "product-x", "lib-s"),
    ]
    return build(setup, data)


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


def dhs_v5(setup: ProductXSetup, change: Callable[[dict[str, Any]], None]) -> Inputs:
    """vendor-co an affiliate by one of the three control shapes."""
    data = base_data(setup)
    change(data)
    return build(setup, data)


def dhs_v5a(setup: ProductXSetup) -> Inputs:
    """dhs_v5 with source-co controlling vendor-co directly."""
    return dhs_v5(setup, control_5a)


def dhs_v5b(setup: ProductXSetup) -> Inputs:
    """dhs_v5 with control through hold-h."""
    return dhs_v5(setup, control_5b)


def dhs_v5c(setup: ProductXSetup) -> Inputs:
    """dhs_v5 with common control by parent-p."""
    return dhs_v5(setup, control_5c)


def dhs_v6(setup: ProductXSetup) -> Inputs:
    """source-co owns 30% of vendor-co."""
    data = base_data(setup)
    data["edges"].append(
        edge("e-own-source", "owns", "source-co", "vendor-co", percent="30", basis="equity")
    )
    return build(setup, data)


def dhs_v7(setup: ProductXSetup) -> Inputs:
    """att-controllers-source-co removed."""
    data = base_data(setup)
    data["attestations"] = [
        a for a in data["attestations"] if a["id"] != "att-controllers-source-co"
    ]
    return build(setup, data)


def dhs_v8(setup: ProductXSetup) -> Inputs:
    """Screening removed."""
    return build(setup, change_matches=lambda m: m.model_copy(update={"screenings": ()}))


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


NSS = "context.nss_or_sci_system"
CIVILIAN = "context.civilian_agency_it_or_procurement"


def dhs_v9(setup: ProductXSetup) -> Inputs:
    """context.nss_or_sci_system TRUE."""
    return build(setup, change_setting=with_setting_value(NSS, TriValue.TRUE))


def dhs_v10(setup: ProductXSetup) -> Inputs:
    """context.civilian_agency_it_or_procurement left out."""
    return build(setup, change_setting=without_setting_fact(CIVILIAN))


def dhs_v11(setup: ProductXSetup) -> Inputs:
    """base-b distilled from teacher-t."""
    data = base_data(setup)
    data["edges"].append(edge("e-distil-base", "distilled_from", "base-b", "teacher-t"))
    return build(setup, data)


def dhs_v12(setup: ProductXSetup) -> Inputs:
    """product-x uses code from software developed by source-co."""
    data = base_data(setup)
    data["nodes"].append(node("code-s", "software", form="source_code"))
    data["edges"] += [
        edge("e-code", "uses_code_from", "product-x", "code-s"),
        edge("e-dev-code", "developed_by", "code-s", "source-co"),
    ]
    return build(setup, data)


def product_x_dhs_case(
    setup: ProductXSetup,
) -> tuple[SubjectResult, RulePack, dict, Presentation]:
    """The fixed run: the full pack, the DHS record only, Product X's graph, matches and
    setting-agency-it.yaml, present_role_facts, as_of setup.as_of (DS6c1)."""
    inputs = dhs_base(setup)
    pack = rule_pack(setup)
    facts, presentation = present_role_facts(
        inputs.graph, SUBJECT, inputs.matches, [inputs.record], inputs.setting, pack=pack
    )
    result = assess_subject(SUBJECT, "software", pack, facts.facts, as_of=setup.as_of)
    return result, pack, facts.facts, presentation


# ---- Three-regime runs: all six records, one setting file ------------------------------------


def all_records(setup: ProductXSetup) -> tuple[ExcludedSource, ...]:
    """The six excluded-source records in the excluded-sources folder."""
    return load_excluded_sources(setup.excluded_sources, setup.sources, setup.records_today).records


def load_setting(setup: ProductXSetup, name: str, graph: Graph) -> LoadedSetting:
    """One of the five DS4c-2b setting files, loaded with setup.settings_today."""
    return load_setting_file(
        setup.example / f"setting-{name}.yaml", graph, setup.settings_today, SUPPLIED_FACTS
    )


def three_regime_inputs(
    setup: ProductXSetup,
    setting_name: str,
    data: dict[str, Any] | None = None,
    change_matches: Callable[[dict[str, Any]], None] | None = None,
    change_setting: Callable[[LoadedSetting], LoadedSetting] | None = None,
) -> tuple[Graph, MatchFile, tuple[ExcludedSource, ...], LoadedSetting]:
    """The (changed) graph, match file, six records and setting of a three-regime run."""
    graph = Graph.model_validate(data if data is not None else base_data(setup))
    records = all_records(setup)
    matches = load_matches(setup.example / "matches.yaml", graph, records)
    if change_matches is not None:
        match_data = matches.model_dump(mode="json")
        change_matches(match_data)
        matches = MatchFile.model_validate(match_data)
    setting = load_setting(setup, setting_name, graph)
    if change_setting is not None:
        setting = change_setting(setting)
    return graph, matches, records, setting


def three_regime_facts(
    setup: ProductXSetup,
    setting_name: str,
    data: dict[str, Any] | None = None,
    change_matches: Callable[[dict[str, Any]], None] | None = None,
    change_setting: Callable[[LoadedSetting], LoadedSetting] | None = None,
) -> RoleFactSet:
    """derive_role_facts with all six records, on the (changed) graph, match file and setting."""
    graph, matches, records, setting = three_regime_inputs(
        setup, setting_name, data, change_matches, change_setting
    )
    return derive_role_facts(graph, SUBJECT, matches, records, setting)


def base_graph(setup: ProductXSetup) -> Graph:
    """Product X's graph as stored."""
    return Graph.model_validate(base_data(setup))


def assess_all(setup: ProductXSetup, facts: RoleFactSet) -> SubjectResult:
    """assess_subject for product-x on the real pack as of setup.as_of."""
    return assess_subject(SUBJECT, "software", rule_pack(setup), facts.facts, as_of=setup.as_of)


def without_fact(fact: str) -> Callable[[LoadedSetting], LoadedSetting]:
    """A setting change leaving one recorded fact out (UNKNOWN)."""

    def change(setting: LoadedSetting) -> LoadedSetting:
        facts = {name: item for name, item in setting.facts.items() if name != fact}
        return setting.model_copy(update={"facts": facts})

    return change


def approved(source_ref: str) -> dict[str, Any]:
    """A documented evidence block with an approved synthetic source_ref."""
    return {
        "grade": "documented",
        "source_ref": source_ref,
        "recorded_by": "user",
        "recorded_on": "2026-12-05",
    }


def direct(setup: ProductXSetup) -> dict[str, Any]:
    """V1 direct: product-x incorporates teacher-t (the construction of dhs_v3)."""
    data = base_data(setup)
    data["edges"].append(edge("e-inc-teacher", "incorporates", "product-x", "teacher-t"))
    return data


def derived(setup: ProductXSetup) -> dict[str, Any]:
    """V2 derived: e-dev-base points to source-co instead of base-dev."""
    data = base_data(setup)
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


def clause_b_chain(setup: ProductXSetup) -> dict[str, Any]:
    """V4 clause_b_chain (graph): fund-f funds hold-h, which funds vendor-co, as two
    separate edges with no through list."""
    data = base_data(setup)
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
    str,
    tuple[
        Callable[[ProductXSetup], dict[str, Any]],
        Callable[[dict[str, Any]], None] | None,
    ],
] = {
    "base": (base_data, None),
    "direct": (direct, None),
    "derived": (derived, None),
    "listed_teacher": (base_data, listed_teacher),
    "clause_b_chain": (clause_b_chain, clause_b_chain_matches),
}


def scenario_facts(setup: ProductXSetup, scenario: str, setting_name: str) -> RoleFactSet:
    """The three-regime facts for one scenario under one setting."""
    build_data, change_matches = SCENARIOS[scenario]
    return three_regime_facts(setup, setting_name, build_data(setup), change_matches)


def product_x_three_regime_case(
    setup: ProductXSetup,
) -> tuple[SubjectResult, RulePack, dict[str, Fact], Presentation]:
    """The three-regime run: Product X's base graph, the six records, the match file,
    setting-dod-system.yaml, the real pack, present_role_facts, as_of setup.as_of."""
    graph = base_graph(setup)
    records = all_records(setup)
    matches = load_matches(setup.example / "matches.yaml", graph, records)
    setting = load_setting(setup, "dod-system", graph)
    pack = rule_pack(setup)
    facts, presentation = present_role_facts(graph, SUBJECT, matches, records, setting, pack=pack)
    result = assess_subject(SUBJECT, "software", pack, facts.facts, as_of=setup.as_of)
    return result, pack, facts.facts, presentation


# ---- EU runs: component-m, model-facts-component-m.yaml ---------------------------------------


def model_facts_path(setup: ProductXSetup) -> Path:
    """Product X's model-facts file for component-m."""
    return setup.example / "model-facts-component-m.yaml"


def eu_run(
    setup: ProductXSetup, graph: Graph, model_facts: Path
) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The EU run: load the model-facts file, derive the EU facts, assess component-m."""
    loaded = load_model_facts_file(model_facts, graph, setup.settings_today, MODEL_SUPPLIED_FACTS)
    facts = derive_eu_model_facts(graph, EU_SUBJECT, loaded).facts
    pack = rule_pack(setup)
    return assess_subject(EU_SUBJECT, "model", pack, facts, as_of=setup.as_of), pack, facts


def eu_facts(setup: ProductXSetup, graph: Graph, model_facts: Path) -> EuFactSet:
    """The EU facts and derivations for component-m."""
    loaded = load_model_facts_file(model_facts, graph, setup.settings_today, MODEL_SUPPLIED_FACTS)
    return derive_eu_model_facts(graph, EU_SUBJECT, loaded)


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


def model_facts_file(setup: ProductXSetup, tmp_path: Path, values: dict[str, bool]) -> Path:
    """A synthetic model-facts file for component-m recording exactly values, written to
    tmp_path."""
    evidence = {
        "grade": "declared",
        "source_ref": "synthetic: vendor statement on the base model's training compute",
        "recorded_by": "user",
        "recorded_on": setup.settings_today,
    }
    data = {
        "graph_id": "product-x",
        "subject": EU_SUBJECT,
        "facts": {name: {"value": value, "evidence": evidence} for name, value in values.items()},
    }
    path = tmp_path / "model-facts-variant.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


SERVICE = "modification_through_original_model_provider_service"  # an input, not a fact


def with_service(setup: ProductXSetup, tmp_path: Path, value: bool | None) -> Path:
    """A copy of model-facts-component-m.yaml with the provider-service input recorded as
    value (None: an explicit YAML null), synthetic evidence (DS6c-fn13), written to
    tmp_path."""
    entry = None
    if value is not None:
        entry = {
            "value": value,
            "evidence": {
                "grade": "declared",
                "source_ref": "synthetic: vendor statement on how the base model was fine-tuned",
                "recorded_by": "user",
                "recorded_on": setup.settings_today,
            },
        }
    data = yaml.safe_load(model_facts_path(setup).read_text(encoding="utf-8")) | {SERVICE: entry}
    path = tmp_path / f"model-facts-service-{value}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def eu3(setup: ProductXSetup, flop: int = 5 * 10**22) -> dict[str, Any]:
    """EU3 sub-base (graph): no figure on base-b; modification flop (default 5.0e22)."""
    data = with_modification(base_data(setup), flop)
    base_b(data).pop("training_compute")
    return data


def eu1(setup: ProductXSetup) -> dict[str, Any]:
    """EU1 (graph): the base with modification 1.2e24 (3 x 1.2e24 over 3.0e24)."""
    return with_modification(base_data(setup), 12 * 10**23)


def add_edge(data: dict[str, Any], edge: dict[str, Any]) -> dict[str, Any]:
    """data with one synthetic edge appended (documented evidence)."""
    data["edges"].append(edge | {"evidence": evidence()})
    return data


def eu8(setup: ProductXSetup) -> Graph:
    """EU8's graph: EU1 with a controls edge from base-dev to vendor-co."""
    edge = {
        "id": "e-variant-control",
        "kind": "controls",
        "from": "base-dev",
        "to": "vendor-co",
        "means": "synthetic board appointment",
    }
    return graph_of(add_edge(eu1(setup), edge))


def eu10(setup: ProductXSetup) -> Graph:
    """EU10's graph: EU1 with att-controllers-base-dev removed."""
    data = eu1(setup)
    data["attestations"] = [
        a for a in data["attestations"] if a["id"] != "att-controllers-base-dev"
    ]
    return graph_of(data)


def eu_base_graph(setup: ProductXSetup) -> Graph:
    """The base's graph, as loaded from the example folder."""
    return load_graph(setup.example / "graph.yaml")


def product_x_eu_case(
    setup: ProductXSetup,
) -> tuple[SubjectResult, RulePack, dict[str, Fact], Presentation]:
    """The fixed EU run: Product X's graph and model-facts-component-m.yaml, the full pack,
    present_eu_facts, component-m (model), as_of setup.as_of (DS6c1)."""
    graph = eu_base_graph(setup)
    loaded = load_model_facts_file(
        model_facts_path(setup), graph, setup.settings_today, MODEL_SUPPLIED_FACTS
    )
    pack = rule_pack(setup)
    facts, presentation = present_eu_facts(graph, EU_SUBJECT, loaded, pack=pack)
    result = assess_subject(EU_SUBJECT, "model", pack, facts.facts, as_of=setup.as_of)
    return result, pack, facts.facts, presentation


# ---- The Product X report (DS6d3) ----------------------------------------------------------------
# Approved texts (AM, 11 December 2026), copied by script.

VARIANT_DESCRIPTIONS: dict[str, str] = {
    "direct": (
        "product-x is recorded as incorporating teacher-t, a model the named source developed."
    ),
    "derived": (
        "base-b, from which component-m is fine-tuned, is recorded as developed by source-co, the"
        " named source, instead of base-dev."
    ),
    "listed-teacher": (
        "teacher-t is matched to an entry in the list of models and applications in the DoW record."
    ),
    "clause-b-chain": (
        "fund-f, matched to the s. 1532(c)(2)(B) record and, separately, to the DoW"
        " listed-affiliates record, funds hold-h, which funds vendor-co, the developer of"
        " component-m. The two funding relationships are recorded separately, with no"
        " intermediary named."
    ),
    "dhs-v1": (
        "The training-on-outputs relationship from component-m to teacher-t is graded suspected"
        " instead of declared."
    ),
    "dhs-v2": "The lineage attestation for product-x (att-lineage) is removed.",
    "dhs-v5a": (
        "source-co is recorded as controlling vendor-co, the provider and developer of product-x."
    ),
    "dhs-v6": "source-co is recorded as owning 30 percent of vendor-co; no control is recorded.",
    "eu8": (
        "base-dev, the developer of base-b, is recorded as controlling vendor-co, the developer"
        " of component-m."
    ),
    "eu10": (
        "The attestation that the controllers of base-dev are fully recorded"
        " (att-controllers-base-dev) is removed."
    ),
    "eu1": (
        "The modification of component-m is recorded with a training compute of 1.2 x 10^24 FLOP,"
        " more than a third of base-b's 3.0 x 10^24 FLOP."
    ),
}
LINEAGE_LABELS: dict[str, str] = {
    "direct": "Incorporates a model the named source developed",
    "base": (
        "Incorporates a model trained on the outputs of a model the named source developed (the"
        " base case)"
    ),
    "derived": "Incorporates a model fine-tuned from a model the named source developed",
}
SETTING_LEGEND: tuple[str, ...] = (
    (
        "- `civilian`: in the information technology or procurement of a federal civilian"
        " executive branch agency."
    ),
    "- `dod-system`: in a system of the Department of Defense.",
    (
        "- `defense-services-contract`: used by a contractor in performing a Department of"
        " Defense services contract that is not for a procurement for a DoW system or a federal"
        " civilian national security system."
    ),
    (
        "- `civilian-nss`: in a national security system of a federal civilian executive branch"
        " agency."
    ),
    (
        "- `defense-sci`: in a sensitive compartmented information (SCI) system of the Department"
        " of Defense."
    ),
    "- `agency-it`: in a civilian agency IT setting.",
)
RECORDS_SIX = "six records"
RECORDS_DHS_ONLY = "DHS record only"

EU_RULE_ID = "EU-AIA-GPAI-PARA60"
REPORT_SETTINGS = (
    "civilian",
    "dod-system",
    "defense-services-contract",
    "civilian-nss",
    "defense-sci",
)
HEADLINE_COLUMNS = (
    ("US-DHS-2026-01-REMOVE", "civilian"),
    ("US-DHS-2026-01-EXCLUDE", "civilian"),
    ("US-NDAA-1532-REMOVE", "dod-system"),
    ("US-DOW-FASCSA-PROCUREMENT", "dod-system"),
)
HEADLINE_LINEAGES = ("direct", "base", "derived")
# Six-record runs beyond the base: scenario as printed -> (SCENARIOS key, settings).
SIX_RECORD_VARIANTS = {
    "direct": ("direct", ("civilian", "dod-system")),
    "derived": ("derived", ("civilian", "dod-system")),
    "listed-teacher": ("listed_teacher", ("dod-system",)),
    "clause-b-chain": ("clause_b_chain", ("dod-system",)),
}
DHS_VARIANTS: dict[str, Callable[[ProductXSetup], Inputs]] = {
    "dhs-v1": dhs_v1,
    "dhs-v2": dhs_v2,
    "dhs-v5a": dhs_v5a,
    "dhs-v6": dhs_v6,
}
EU_VARIANTS: dict[str, Callable[[ProductXSetup], Graph]] = {"eu8": eu8, "eu10": eu10}


def _run_id(scenario: str, records: str | None, setting: str | None) -> str:
    """A run's id in the report input: its three labels."""
    return f"{scenario}/{records or 'EU'}/{setting or 'EU'}"


def _six_record_run(
    setup: ProductXSetup, pack: RulePack, scenario: str, key: str, setting: str
) -> tuple[ReportRun, Presentation]:
    """A three-regime run (six records) of one scenario under one setting."""
    build_data, change_matches = SCENARIOS[key]
    graph, matches, records, loaded = three_regime_inputs(
        setup, setting, build_data(setup), change_matches
    )
    facts, presentation = present_role_facts(graph, SUBJECT, matches, records, loaded, pack=pack)
    run = ReportRun(
        run_id=_run_id(scenario, RECORDS_SIX, setting),
        scenario=scenario,
        records=RECORDS_SIX,
        setting=setting,
        subject_id=SUBJECT,
        subject_kind="software",
        facts=facts.facts,
    )
    return run, presentation


def _dhs_run(
    setup: ProductXSetup, pack: RulePack, scenario: str, inputs: Inputs
) -> tuple[ReportRun, Presentation]:
    """A DHS-only run (setting-agency-it.yaml)."""
    facts, presentation = present_role_facts(
        inputs.graph, SUBJECT, inputs.matches, [inputs.record], inputs.setting, pack=pack
    )
    run = ReportRun(
        run_id=_run_id(scenario, RECORDS_DHS_ONLY, "agency-it"),
        scenario=scenario,
        records=RECORDS_DHS_ONLY,
        setting="agency-it",
        subject_id=SUBJECT,
        subject_kind="software",
        facts=facts.facts,
    )
    return run, presentation


def _eu_run(
    setup: ProductXSetup, pack: RulePack, scenario: str, graph: Graph
) -> tuple[ReportRun, Presentation]:
    """An EU run of component-m on model-facts-component-m.yaml."""
    loaded = load_model_facts_file(
        model_facts_path(setup), graph, setup.settings_today, MODEL_SUPPLIED_FACTS
    )
    facts, presentation = present_eu_facts(graph, EU_SUBJECT, loaded, pack=pack)
    run = ReportRun(
        run_id=_run_id(scenario, None, None),
        scenario=scenario,
        records=None,
        setting=None,
        subject_id=EU_SUBJECT,
        subject_kind="model",
        facts=facts.facts,
    )
    return run, presentation


def _fact_labels(presentations: list[Presentation]) -> dict[str, str]:
    """Every fact's memo label across the runs; a fact with two different labels raises."""
    labels: dict[str, str] = {}
    for presentation in presentations:
        for name, item in presentation.fact_presentations.items():
            if labels.setdefault(name, item.label) != item.label:
                raise ValueError(f"fact {name} has two labels: {labels[name]!r}, {item.label!r}")
    return labels


def product_x_report_input(setup: ProductXSetup) -> ReportInput:
    """The report's runs and words: the base under each setting (six records); direct and
    derived under civilian and dod-system; listed-teacher and clause-b-chain under dod-system;
    the DHS base and dhs-v1, v2, v5a and v6 (DHS record only, agency-it); the EU base, eu1, eu8
    and eu10. Each variant is compared with the base of the same records and setting."""
    pack = rule_pack(setup)
    built = [_six_record_run(setup, pack, "base", "base", s) for s in REPORT_SETTINGS]
    for scenario, (key, settings) in SIX_RECORD_VARIANTS.items():
        built += [_six_record_run(setup, pack, scenario, key, s) for s in settings]
    built.append(_dhs_run(setup, pack, "base", dhs_base(setup)))
    built += [_dhs_run(setup, pack, v, make(setup)) for v, make in DHS_VARIANTS.items()]
    built.append(_eu_run(setup, pack, "base", eu_base_graph(setup)))
    built.append(_eu_run(setup, pack, "eu1", graph_of(eu1(setup))))
    built += [_eu_run(setup, pack, v, make(setup)) for v, make in EU_VARIANTS.items()]

    def six(scenario: str, setting: str) -> str:
        return _run_id(scenario, RECORDS_SIX, setting)

    dhs_base_id = _run_id("base", RECORDS_DHS_ONLY, "agency-it")
    eu1_id = _run_id("eu1", None, None)
    variants = [
        Variant(
            variant_id=scenario,
            description=VARIANT_DESCRIPTIONS[scenario],
            comparisons=tuple(
                VariantComparison(base=six("base", s), variant=six(scenario, s)) for s in settings
            ),
            headline_row_label=LINEAGE_LABELS.get(scenario),
        )
        for scenario, (_, settings) in SIX_RECORD_VARIANTS.items()
        if scenario in HEADLINE_LINEAGES
    ]
    variants += [
        Variant(
            variant_id=v,
            description=VARIANT_DESCRIPTIONS[v],
            comparisons=(
                VariantComparison(
                    base=dhs_base_id, variant=_run_id(v, RECORDS_DHS_ONLY, "agency-it")
                ),
            ),
        )
        for v in DHS_VARIANTS
    ]
    variants += [
        Variant(
            variant_id=scenario,
            description=VARIANT_DESCRIPTIONS[scenario],
            comparisons=(VariantComparison(base=six("base", s), variant=six(scenario, s)),),
        )
        for scenario, (_, settings) in SIX_RECORD_VARIANTS.items()
        if scenario not in HEADLINE_LINEAGES
        for s in settings
    ]
    variants += [
        Variant(
            variant_id=v,
            description=VARIANT_DESCRIPTIONS[v],
            comparisons=(VariantComparison(base=eu1_id, variant=_run_id(v, None, None)),),
        )
        for v in EU_VARIANTS
    ]
    known = load_known_regimes(setup.known_regimes, setup.sources)
    return ReportInput(
        as_of=setup.as_of,
        pack=pack,
        runs=tuple(run for run, _ in built),
        fact_labels=_fact_labels([presentation for _, presentation in built]),
        headline_columns=tuple(HeadlineColumn(rule_id=r, setting=s) for r, s in HEADLINE_COLUMNS),
        headline_rows=tuple(
            HeadlineRow(
                label=LINEAGE_LABELS[lineage],
                runs={s: six(lineage, s) for _, s in HEADLINE_COLUMNS},
            )
            for lineage in HEADLINE_LINEAGES
        ),
        settings_columns=tuple((s, six("base", s)) for s in REPORT_SETTINGS),
        legend=SETTING_LEGEND,
        variants=tuple(variants),
        model_rule_id=EU_RULE_ID,
        model_base_run=_run_id("base", None, None),
        model_eu1_run=eu1_id,
        eu1_description=VARIANT_DESCRIPTIONS["eu1"],
        known_regimes_table=render_table(known),
    )


def product_x_report(setup: ProductXSetup) -> str:
    """The Product X report in Markdown (DS6d3)."""
    return render_report(product_x_report_input(setup))


# ---- All seven pinned outputs (DS10a) -----------------------------------------------------------

OUTPUT_NAMES: tuple[str, ...] = (
    "product_x_report.md",
    "product_x_dhs_memo.md",
    "product_x_dhs_result.json",
    "product_x_three_regime_memo.md",
    "product_x_three_regime_result.json",
    "product_x_eu_memo.md",
    "product_x_eu_result.json",
)
CASES: tuple[tuple[str, Callable[[ProductXSetup], tuple]], ...] = (
    ("dhs", product_x_dhs_case),
    ("three_regime", product_x_three_regime_case),
    ("eu", product_x_eu_case),
)


def product_x_outputs(setup: ProductXSetup) -> dict[str, str]:
    """The seven pinned Product X outputs, keyed by snapshot name in OUTPUT_NAMES order: the
    report, then each case's memo and JSON result (dhs, three_regime, eu). Each case is run
    once and both renders use its result. Reads no path or clock beyond what setup carries
    (D311). Refuses to return keys that differ from OUTPUT_NAMES."""
    outputs = {"product_x_report.md": product_x_report(setup)}
    for name, case in CASES:
        built = case(setup)
        outputs[f"product_x_{name}_memo.md"] = render_memo(*built)
        outputs[f"product_x_{name}_result.json"] = render_result_json(*built)
    assert tuple(outputs) == OUTPUT_NAMES, f"output names differ: {tuple(outputs)}"
    return outputs

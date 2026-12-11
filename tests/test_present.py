"""Tests for src/downstream/present.py: filling the presentation interface (DS6c1).

Runs Product X's synthetic graph, match file, setting and model-facts file against the real
records and rule pack, as tests/test_product_x_rules.py and tests/test_product_x_eu.py do.
Expected labels, paths and texts are written out literally.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from fixed_dates import PRODUCT_X_SETTINGS_TODAY, RECORDS_TODAY
from test_product_x_eu import MODEL_FACTS, eu8_graph, with_service
from test_product_x_rules import REPO, TODAY, build, case_base, rule_pack

from core.evaluator import Fact, TriValue
from core.graph import Graph, load_graph
from core.presentation import (
    CounselFlagNote,
    EvidenceNote,
    MatchBasisNote,
    PathNote,
    Presentation,
)
from core.render import _presentation_json, render_memo, render_result_json
from core.results import SubjectResult, assess_subject
from core.rules import FactExpr, RulePack
from downstream.eu_facts import FLAG_PROVIDER_SERVICE_MODIFICATION, derive_eu_model_facts
from downstream.excluded_sources import (
    ExcludedSource,
    MatchFile,
    load_excluded_sources,
    load_matches,
)
from downstream.facts import FACT_TABLES, MODEL_SUPPLIED_FACTS, SUPPLIED_FACTS
from downstream.model_facts import LoadedModelFacts, load_model_facts_file
from downstream.present import ROUTE_FLAGS, present_eu_facts, present_role_facts
from downstream.roles import (
    RECORD_ROLES,
    ROLE_LABELS,
    ROLE_TERMS,
    SLOT,
    derive_role_facts,
    resolve_text,
)
from downstream.settings import load_setting_file

EXAMPLE = REPO / "examples" / "product-x"
OUTPUTS = "dhs.software.lineage_to_named_source_includes_training_on_outputs"
PROVIDED = "dhs.software.provided_by_named_source"
DOW_LABEL_ONLY = "dow_named.software.incorporates_model_developed_or_provided_by_named_source"
COMPARISON = "model.modification_compute_over_one_third_original"
DISTINCT = "model.developer_distinct_from_original_developer"
DIFFERENT = "model.developer_different_entity_from_original_developer"
LINEAGE_DEPTH_TEXT = (
    "The order states no limit on how many steps of incorporation, derivation or development"
    " may separate a product from [the named source]. v0 treats a recorded path of any length"
    " as linking the product to [the named source]. This is an interpretation, not a"
    " conclusion."
)


# ---- Runs --------------------------------------------------------------------------------------


def records() -> tuple[ExcludedSource, ...]:
    """The six real excluded-source records."""
    return load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    ).records


def us_run(pack: RulePack | None = None, all_records: bool = False) -> tuple[Any, Presentation]:
    """present_role_facts on Product X's base case: the DHS record only, or all six."""
    inputs = case_base()
    chosen = list(records()) if all_records else [inputs.record]
    return present_role_facts(
        inputs.graph,
        "product-x",
        inputs.matches,
        chosen,
        inputs.setting,
        pack=pack or rule_pack(),
    )


def loaded_model_facts(graph: Graph) -> LoadedModelFacts:
    """Product X's model-facts file for component-m."""
    return load_model_facts_file(MODEL_FACTS, graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS)


def eu_run(graph: Graph | None = None, pack: RulePack | None = None) -> tuple[Any, Presentation]:
    """present_eu_facts for component-m."""
    graph = graph or load_graph(EXAMPLE / "graph.yaml")
    return present_eu_facts(
        graph, "component-m", loaded_model_facts(graph), pack=pack or rule_pack()
    )


def with_rule(pack: RulePack, rule_id: str, fact: str, applies_to: str = "software") -> RulePack:
    """The pack with one more rule (a copy of a top-level software rule) reading fact."""
    model = next(r for r in pack.rules if r.applies_to == "software" and r.trigger is not None)
    extra = model.model_copy(
        update={
            "id": rule_id,
            "trigger": FactExpr(fact=fact),
            "interpretations": None,
            "applies_to": applies_to,
        }
    )
    return pack.model_copy(update={"rules": (*pack.rules, extra)})


def texts(presentation: Presentation) -> str:
    """Every presented text, as the JSON of the presentation."""
    return json.dumps(presentation.model_dump(mode="json", by_alias=True), ensure_ascii=False)


# ---- C4: one fact set, one presentation ----------------------------------------------------------


def test_us_presentation_facts_equal_the_fact_set() -> None:
    """present_role_facts returns a presentation built from the fact set it returns, and that
    set is derive_role_facts' own."""
    facts, presentation = us_run()
    inputs = case_base()
    plain = derive_role_facts(
        inputs.graph, "product-x", inputs.matches, [inputs.record], inputs.setting
    )
    assert facts == plain
    assert presentation.facts == facts.facts


def test_eu_presentation_facts_equal_the_fact_set() -> None:
    """present_eu_facts likewise, from derive_eu_model_facts."""
    facts, presentation = eu_run()
    graph = load_graph(EXAMPLE / "graph.yaml")
    assert facts == derive_eu_model_facts(graph, "component-m", loaded_model_facts(graph))
    assert presentation.facts == facts.facts


# ---- US notes ----------------------------------------------------------------------------------


def test_us_true_fact_label_path_match_basis_and_flag() -> None:
    """The TRUE training-on-outputs fact: its label, its path walked from the subject (each
    link in its recorded direction), its match basis and its static flag."""
    _, presentation = us_run()
    found = presentation.fact_presentations[OUTPUTS]
    assert found.label == (
        "Recorded lineage to a model, dataset or software the named source developed includes"
        " training on outputs"
    )
    assert found.group == "dhs"
    (path,) = [n for n in found.notes if isinstance(n, PathNote)]
    assert [(link.edge_id, link.start, link.end, link.direction) for link in path.links] == [
        ("e-incorporates", "product-x", "component-m", "recorded"),
        ("e-trained-on-output", "component-m", "teacher-t", "recorded"),
        ("e-dev-teacher", "teacher-t", "source-co", "recorded"),
    ]
    assert [n for n in found.notes if isinstance(n, MatchBasisNote)] == [
        MatchBasisNote(kind="match_basis", code="printed_name", label="printed name")
    ]
    assert [n for n in found.notes if isinstance(n, CounselFlagNote)] == [
        CounselFlagNote(kind="counsel_flag", flag_id="lineage_depth", text=LINEAGE_DEPTH_TEXT)
    ]
    assert [n.kind for n in found.notes] == ["path", "match_basis", "counsel_flag"]


def test_us_false_fact_evidence_and_no_rests_on() -> None:
    """A FALSE DHS fact carries its evidence ids (JSON only); DHS facts have no rests-on note."""
    _, presentation = us_run()
    found = presentation.fact_presentations[PROVIDED]
    assert found.label == "Provided by the named source"
    assert found.notes == (EvidenceNote(kind="evidence", ids=("att-provider", "scr-dhs")),)


def test_us_dow_facts_rest_on_their_record() -> None:
    """With every record run, each DoW fact's first note is rests-on, with its role's label
    and record id; no other role has a rests-on note."""
    facts, presentation = us_run(all_records=True)
    record_of = {role: record_id for record_id, role in RECORD_ROLES.items()}
    for name in facts.facts:
        role = name.split(".")[0]
        notes = presentation.fact_presentations[name].notes
        rests = [n for n in notes if n.kind == "rests_on"]
        if role in ("dow_named", "dow_listed", "dow_assets"):
            assert notes[0].kind == "rests_on", name
            assert [(n.role_label, n.record_id) for n in rests] == [
                (ROLE_LABELS[role], record_of[role])
            ], name
        else:
            assert rests == [], name


def test_us_route_reports_one_per_role_run() -> None:
    """DHS only: one route report, for dhs, with its new label and record id; groups not run
    have none."""
    _, presentation = us_run()
    assert presentation.group_order == ("dhs",)
    report = presentation.route_reports["dhs"]
    assert (report.role_label, report.record_id, report.max_routes) == (
        "Named source",
        "us-dhs-2026-01-named-source",
        20,
    )
    for route in report.routes:
        assert route[0].start == "product-x"


def test_us_route_reports_follow_record_roles_order() -> None:
    """Every record run: group_order is RECORD_ROLES' order, whatever order records came in."""
    _, presentation = us_run(all_records=True)
    assert presentation.group_order == (
        "dhs",
        "c2a",
        "c2b",
        "dow_named",
        "dow_listed",
        "dow_assets",
    )


def test_new_role_labels() -> None:
    """ROLE_LABELS gains the three named-source labels (AM, 9 December 2026)."""
    assert ROLE_LABELS == {
        "dhs": "Named source",
        "c2a": "Clause (A) named source",
        "c2b": "Clause (B) named source",
        "dow_named": "Named source",
        "dow_listed": "Listed entity",
        "dow_assets": "Listed model or application",
    }


# ---- Label-only facts from the pack (amendment; revision 1) ------------------------------------


def test_us_pack_facts_not_derived_get_label_only() -> None:
    """A fact a software rule reads but the DHS-only run does not derive: label resolved for
    its role prefix, group None, no notes; no route report for its role."""
    facts, presentation = us_run()
    assert DOW_LABEL_ONLY not in facts.facts
    found = presentation.fact_presentations[DOW_LABEL_ONLY]
    assert found.label == "Incorporates a model developed or provided by the named source"
    assert (found.group, found.notes) == (None, ())
    assert "dow_named" not in presentation.route_reports


def test_us_and_eu_label_only_facts_stay_in_their_regime() -> None:
    """Only rules for the subject's kind count: the EU presentation has no software. or
    context. entries, and the US presentation no model. entries."""
    _, us = us_run()
    _, eu = eu_run()
    assert [n for n in us.fact_presentations if n.startswith("model.")] == []
    assert [n for n in eu.fact_presentations if n.startswith(("software.", "context."))] == []
    assert [n for n in eu.fact_presentations if "." in n and n.split(".")[0] in ROLE_LABELS] == []


@pytest.mark.parametrize(
    "fact",
    [
        "dhs.software.no_such_fact",  # a known role, no spec
        "nobody.software.provided_by_named_source",  # not a known role
        "software.provided_by_named_source",  # a role fact with no role prefix
        "dhs.context.civilian_agency_it_or_procurement",  # a context fact with a role prefix
    ],
)
def test_pack_fact_naming_no_spec_raises(fact: str) -> None:
    """A fact a software rule reads that names no fact spec (as presented) raises, naming it."""
    pack = with_rule(rule_pack(), "TEST-PRES-BAD", fact)
    with pytest.raises(ValueError, match=re.escape(fact)):
        us_run(pack=pack)


def test_pack_fact_of_another_kind_is_not_presented() -> None:
    """A bad fact in a rule for another kind is not read for the software subject."""
    pack = with_rule(rule_pack(), "TEST-PRES-OTHER", "dhs.software.no_such_fact", "model")
    _, presentation = us_run(pack=pack)
    assert "dhs.software.no_such_fact" not in presentation.fact_presentations


def test_product_x_dhs_not_supplied_lines_print_labels() -> None:
    """Rendered with the presentation, every "(not supplied)" line of the Product X DHS memo
    prints the fact's number and label: in a rule section with no id, in the facts list with
    the id in backticks after it (the amendment; DS6c3)."""
    facts, presentation = us_run()
    pack = rule_pack()
    result = assess_subject("product-x", "software", pack, facts.facts, as_of=TODAY)
    memo = render_memo(result, pack, facts.facts, presentation=presentation)
    lines = [line for line in memo.split("\n") if "(not supplied)" in line]
    assert len(lines) > 30
    for line in lines:
        assert re.fullmatch(
            r"(?:- \[[A-Z0-9-]+\] [^`]+: F\d+ [^`]+ \(not supplied\)"
            r"|- F\d+ [^`]+ \(not supplied\): `[a-z0-9_.]+`)\.",
            line,
        ), line


# ---- C7: the role slot -------------------------------------------------------------------------


def test_every_label_and_flag_resolves_the_role_slot() -> None:
    """For every role, every label and flag text of its record's table resolves {matched};
    no presented text (every record run) contains it."""
    role_tables = {RECORD_ROLES[r.id]: FACT_TABLES[(r.regime, r.listed_kind)] for r in records()}
    assert set(role_tables) == set(RECORD_ROLES.values())
    _, presentation = us_run(all_records=True)
    for role, table in role_tables.items():
        for spec in table:
            for text in (spec.memo_label, *(f.text for f in spec.flags)):
                if SLOT in text:
                    assert role in ROLE_TERMS, (role, spec.fact)
                    assert SLOT not in resolve_text(role, text), (role, spec.fact)
    assert SLOT not in texts(presentation)
    assert SLOT not in texts(eu_run()[1])


# ---- EU notes ----------------------------------------------------------------------------------


def test_eu_comparison_fact_path_and_labels() -> None:
    """The comparison fact shows its derived_from link from the subject, whatever its value."""
    facts, presentation = eu_run()
    assert facts.facts[COMPARISON].value is TriValue.FALSE
    found = presentation.fact_presentations[COMPARISON]
    assert found.label == "Modification's training compute over a third of the original model's"
    assert found.group is None
    (path,) = [n for n in found.notes if isinstance(n, PathNote)]
    assert [(l.edge_id, l.kind, l.start, l.end, l.direction) for l in path.links] == [  # noqa: E741
        ("e-fine-tune", "derived_from", "component-m", "base-b", "recorded")
    ]
    assert presentation.route_reports == {}
    assert presentation.group_order == ()


def test_eu_developer_fact_false_through_control_shows_the_chain() -> None:
    """EU8: the distinct-developer fact is FALSE through a control link; its path is the
    control chain walked from the subject's developer, here against the recorded direction."""
    facts, presentation = eu_run(graph=eu8_graph())
    assert facts.facts[DISTINCT].value is TriValue.FALSE
    (path,) = [
        n for n in presentation.fact_presentations[DISTINCT].notes if isinstance(n, PathNote)
    ]
    assert [(l.edge_id, l.start, l.end, l.direction, l.means) for l in path.links] == [  # noqa: E741
        ("e-variant-control", "vendor-co", "base-dev", "against", "synthetic board appointment")
    ]


def test_eu_supplied_fact_evidence_block() -> None:
    """A supplied EU fact carries its evidence block (JSON only)."""
    facts, presentation = eu_run()
    supplied = [name for name, d in facts.derivations.items() if d.evidence is not None]
    assert supplied
    for name in supplied:
        notes = presentation.fact_presentations[name].notes
        assert [n for n in notes if isinstance(n, EvidenceNote)] == [
            EvidenceNote(kind="evidence", evidence=facts.derivations[name].evidence)
        ]


@pytest.mark.parametrize("value", [True, False, None])
def test_eu_provider_service_flag_note(tmp_path: Path, value: bool | None) -> None:
    """The provider-service input recorded true: each developer fact has one counsel-flag
    note, with the flag's text, and no other fact has any. Recorded false, or null: none."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    loaded = load_model_facts_file(
        with_service(tmp_path, value), graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS
    )
    _, presentation = present_eu_facts(graph, "component-m", loaded, pack=rule_pack())
    note = CounselFlagNote(
        kind="counsel_flag",
        flag_id="provider_service_modification",
        text=FLAG_PROVIDER_SERVICE_MODIFICATION.text,
    )
    found = {
        name: [n for n in fact.notes if isinstance(n, CounselFlagNote)]
        for name, fact in presentation.fact_presentations.items()
    }
    assert {name: notes for name, notes in found.items() if notes} == (
        {DISTINCT: [note], DIFFERENT: [note]} if value else {}
    )


# ---- Fingerprints (C4) -----------------------------------------------------------------------


def test_us_fingerprint_inputs() -> None:
    """The US fingerprint hashes the graph and the match file."""
    _, presentation = us_run()
    assert sorted(presentation.fingerprint) == ["graph", "match_file"]


def test_fingerprint_changes_with_one_edge() -> None:
    """Changing one edge's evidence changes the graph fingerprint only."""
    base = case_base()
    data = base.graph.model_dump(by_alias=True, mode="json")
    edge = next(e for e in data["edges"] if e["id"] == "e-own-1")
    edge["evidence"]["source_ref"] = "synthetic: changed"
    changed = build(data)
    _, before = us_run()
    _, after = present_role_facts(
        changed.graph,
        "product-x",
        changed.matches,
        [changed.record],
        changed.setting,
        pack=rule_pack(),
    )
    assert after.fingerprint["graph"] != before.fingerprint["graph"]
    assert after.fingerprint["match_file"] == before.fingerprint["match_file"]


def test_fingerprint_changes_with_one_match() -> None:
    """Changing one match's evidence changes the match-file fingerprint only."""

    def change(matches: Any) -> Any:
        first = matches.matches[0]
        evidence = first.evidence.model_copy(update={"source_ref": "synthetic: changed"})
        return matches.model_copy(
            update={
                "matches": (first.model_copy(update={"evidence": evidence}), *matches.matches[1:])
            }
        )

    changed = build(change_matches=change)
    _, before = us_run()
    _, after = present_role_facts(
        changed.graph,
        "product-x",
        changed.matches,
        [changed.record],
        changed.setting,
        pack=rule_pack(),
    )
    assert after.fingerprint["match_file"] != before.fingerprint["match_file"]
    assert after.fingerprint["graph"] == before.fingerprint["graph"]


def test_fingerprint_changes_with_one_model_fact() -> None:
    """Changing one fact of the loaded model-facts file changes its fingerprint only."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    loaded = loaded_model_facts(graph)
    name, item = next(iter(sorted(loaded.facts.items())))
    flipped = item.model_copy(
        update={"evidence": item.evidence.model_copy(update={"source_ref": "synthetic: changed"})}
    )
    changed = loaded.model_copy(update={"facts": {**loaded.facts, name: flipped}})
    _, before = present_eu_facts(graph, "component-m", loaded, pack=rule_pack())
    _, after = present_eu_facts(graph, "component-m", changed, pack=rule_pack())
    assert sorted(before.fingerprint) == ["graph", "model_facts"]
    assert after.fingerprint["model_facts"] != before.fingerprint["model_facts"]
    assert after.fingerprint["graph"] == before.fingerprint["graph"]


# Product X's model_facts fingerprint before DS6c-fn13 (product_x_eu_result.json at a2a548f).
MODEL_FACTS_HASH = "16e29488ea15104aaafb78c7e650063858d9b42998430798c453631d161c618e"


def eu_fingerprint(model_facts: Path) -> dict[str, str]:
    """The EU presentation's fingerprint for a model-facts file of component-m."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    loaded = load_model_facts_file(
        model_facts, graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS
    )
    return present_eu_facts(graph, "component-m", loaded, pack=rule_pack())[1].fingerprint


def test_fingerprint_unchanged_when_service_input_not_recorded(tmp_path: Path) -> None:
    """Absent, or an explicit YAML null, gives the fingerprint from before DS6c-fn13."""
    assert eu_fingerprint(MODEL_FACTS)["model_facts"] == MODEL_FACTS_HASH
    assert eu_fingerprint(with_service(tmp_path, None))["model_facts"] == MODEL_FACTS_HASH


def test_fingerprint_changes_with_the_service_input(tmp_path: Path) -> None:
    """Recording the input true, and recording it false, each change the model-facts
    fingerprint (to different values), and not the graph's."""
    base = eu_fingerprint(MODEL_FACTS)
    recorded = [eu_fingerprint(with_service(tmp_path, value)) for value in (True, False)]
    hashes = {base["model_facts"], *(found["model_facts"] for found in recorded)}
    assert len(hashes) == 3
    assert [found["graph"] for found in recorded] == [base["graph"]] * 2


# ---- memo_presented: the synthetic presented run (step 3) --------------------------------------
# tests/fixtures/presented/ holds the graph and setting. The match file is built here from the
# loaded records: each match cites its record's first printed-name id, so no file retypes a
# printed name. Five of the six records run; the listed models and applications record is
# left out, so its facts print "(not supplied)".

PRESENTED = REPO / "tests" / "fixtures" / "presented"
PRESENTED_SUBJECT = "syn-app"
LEFT_OUT = "us-dow-fascsa-listed-models-apps"
PRESENTED_EVIDENCE = {
    "grade": "documented",
    "source_ref": "synthetic: registry extract matched to the record's printed names",
    "recorded_by": "user",
    "recorded_on": "2026-11-28",
}
# (match id, graph entity, record id)
PRESENTED_MATCHES = (
    ("m-syn-src-dhs", "syn-src", "us-dhs-2026-01-named-source"),
    ("m-syn-src-b-c2b", "syn-src-b", "us-pl-119-60-s1532-c2b"),
    ("m-syn-src-d-dow", "syn-src-d", "us-dow-fascsa-named-source"),
)
# (screening id, record id, bases checked); no screening for c2a or the listed affiliates.
PRESENTED_SCREENINGS = (
    ("scr-dhs", "us-dhs-2026-01-named-source", ()),
    ("scr-c2b", "us-pl-119-60-s1532-c2b", ()),
    (
        "scr-dow-named",
        "us-dow-fascsa-named-source",
        ("printed_name", "successor", "documented_affiliate", "documented_alias"),
    ),
)


def presented_records() -> list[ExcludedSource]:
    """The real records, less the listed models and applications record."""
    return [r for r in records() if r.id != LEFT_OUT]


def presented_matches(graph: Graph, chosen: list[ExcludedSource], tmp_path: Path) -> MatchFile:
    """The synthetic match file, written to tmp_path and loaded with load_matches."""
    by_id = {r.id: r for r in chosen}
    data = {
        "graph_id": graph.graph_id,
        "matches": [
            {
                "id": match_id,
                "entity": entity,
                "excluded_source": record_id,
                "printed_names": [by_id[record_id].printed_names[0].id],
                "evidence": PRESENTED_EVIDENCE,
            }
            for match_id, entity, record_id in PRESENTED_MATCHES
        ],
        "screenings": [
            {
                "id": screening_id,
                "excluded_source": record_id,
                **({"bases_checked": list(bases)} if bases else {}),
                "evidence": PRESENTED_EVIDENCE,
            }
            for screening_id, record_id, bases in PRESENTED_SCREENINGS
        ],
    }
    path = tmp_path / "presented-matches.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return load_matches(path, graph, chosen)


def presented_case(
    tmp_path: Path,
) -> tuple[SubjectResult, RulePack, dict[str, Fact], Presentation]:
    """The fixed presented run: the fixture graph and setting, five records, the full pack
    (RULES_TODAY), present_role_facts, syn-app (software), as_of TODAY."""
    graph = load_graph(PRESENTED / "graph.yaml")
    chosen = presented_records()
    matches = presented_matches(graph, chosen, tmp_path)
    setting = load_setting_file(PRESENTED / "setting.yaml", graph, TODAY, SUPPLIED_FACTS)
    pack = rule_pack()
    facts, presentation = present_role_facts(
        graph, PRESENTED_SUBJECT, matches, chosen, setting, pack=pack
    )
    result = assess_subject(PRESENTED_SUBJECT, "software", pack, facts.facts, as_of=TODAY)
    return result, pack, facts.facts, presentation


def build_memo_presented(tmp_path: Path) -> str:
    """memo_presented.md."""
    return render_memo(*presented_case(tmp_path))


def build_result_presented(tmp_path: Path) -> str:
    """result_presented.json."""
    return render_result_json(*presented_case(tmp_path))


def test_presented_run_leaves_out_one_record() -> None:
    """The presented run's records are the real six less the listed models and applications."""
    assert len(records()) == 6
    assert [r.id for r in presented_records()] == [r.id for r in records() if r.id != LEFT_OUT]
    assert LEFT_OUT in {r.id for r in records()}


def test_presented_route_reports(tmp_path: Path) -> None:
    """Five route reports, in RECORD_ROLES order: dhs truncated at 20, c2a with none."""
    presentation = presented_case(tmp_path)[3]
    assert presentation.group_order == ("dhs", "c2a", "c2b", "dow_named", "dow_listed")
    dhs = presentation.route_reports["dhs"]
    assert (dhs.truncated, len(dhs.routes), dhs.max_routes) == (True, 20, 20)
    c2a = presentation.route_reports["c2a"]
    assert (c2a.truncated, c2a.routes) == (False, ())


# ---- route_flags (DS6d1) ----------------------------------------------------------------------


def test_route_flags_constant() -> None:
    """The two flags that concern the route report, in the order they print."""
    assert ROUTE_FLAGS == ("developed_by_not_using", "distillation_not_variant")


def test_present_role_facts_fills_route_flags_and_present_eu_facts_does_not() -> None:
    """present_role_facts sets route_flags to the constant, with one record or all six;
    present_eu_facts leaves it empty (the EU rule carries neither flag)."""
    assert us_run()[1].route_flags == ROUTE_FLAGS
    assert us_run(all_records=True)[1].route_flags == ROUTE_FLAGS
    assert eu_run()[1].route_flags == ()


def test_route_flags_are_rule_level_flags_of_the_real_pack() -> None:
    """Every id in ROUTE_FLAGS is a rule-level counsel flag of at least one real rule."""
    ids = {flag.id for rule in rule_pack().rules for flag in rule.counsel_flags}
    assert [flag for flag in ROUTE_FLAGS if flag not in ids] == []


def test_route_flags_are_not_written_to_json() -> None:
    """route_flags is a layout hint: the JSON presentation keeps its four keys (B6)."""
    block = _presentation_json(us_run()[1])
    assert block is not None
    assert list(block) == ["fingerprint", "group_order", "facts", "route_reports"]

"""The metamorphic test helper (C8): cases, relations, a runner and the register of known failures.

A relation changes a case's input data (its transform) and states what must hold between the
outcomes before and after (its check). The runner writes both versions of the case data as YAML
files in the case layout, loads them through the real loaders, derives the facts and assesses
them with the real rule pack. The register (tests/metamorphic_failures.yaml) lists known
failures; check_register fails on any problem it does not list and on any entry whose problem
no longer occurs.

This file is a helper, not a test module: pytest collects only test_*.py files. It changes
nothing under src/.
"""

from __future__ import annotations

import copy
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Annotated, Any, NamedTuple

import yaml
from fixed_dates import PRODUCT_X_SETTINGS_TODAY, RECORDS_TODAY, RULES_TODAY
from pydantic import BaseModel, ConfigDict, StringConstraints, TypeAdapter
from test_product_x_rules import TODAY

from core.evaluator import Fact
from core.graph import load_graph
from core.report import _interpretation_label, _label, _state
from core.results import RuleResult, SubjectResult, assess_subject
from core.rules import RulePack, load_rule_pack
from core.yaml_strict import load_yaml
from downstream.eu_facts import derive_eu_model_facts
from downstream.excluded_sources import load_excluded_sources, load_matches
from downstream.facts import MODEL_SUPPLIED_FACTS, SUPPLIED_FACTS
from downstream.model_facts import load_model_facts_file
from downstream.roles import derive_role_facts
from downstream.settings import load_setting_file

REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "examples" / "product-x"
RULES = REPO / "rules"
SOURCES = REPO / "sources"
EXCLUDED_SOURCES = REPO / "data" / "excluded-sources"
REGISTER = REPO / "tests" / "metamorphic_failures.yaml"

# The case layout's file names (DS9's tests/gold/<case>/).
GRAPH = "graph.yaml"
MATCHES = "matches.yaml"
MODEL_FACTS = "model-facts.yaml"

# The helper's texts: M1 to M9 as approved by AM (14 December 2026), copied by script from
# the approved section; never retyped. tests/test_metamorphic.py pins them.
RELATION_UNREGISTERED = (
    "Relation {relation} fails on case {case}, and the register has no entry for this "
    "problem: {problem}"
)
REGISTER_STALE = (
    "The register lists a failure of relation {relation} on case {case} that no "
    "longer occurs: {problem}"
)
REGISTER_HEADER = (
    "# Known failures of the metamorphic relations in tests/metamorphic.py.\n# Each "
    "entry names the relation, the case and the exact problem text, and states the "
    "cause.\n# A test fails if a relation fails with no entry for that problem, or if "
    "an entry's failure no longer occurs."
)
RELATION_NAME = "isolated_node"
RELATION_DESCRIPTION = (
    "Adding an entity with no edges to the graph changes no fact's value or grade and "
    "no result of a rule or of an interpretation."
)
METAMORPHIC_FACT_CHANGED = "{scope}: fact {fact}: {before} before; {after} after."
METAMORPHIC_RESULT_CHANGED = "{scope}: [{rule_id}]: {before} before; {after} after."
METAMORPHIC_INTERPRETATION_CHANGED = (
    "{scope}: [{rule_id}], {name} interpretation: {before} before; {after} after."
)
METAMORPHIC_SCOPE_SETTING = "Setting {setting}"
METAMORPHIC_SCOPE_EU = "EU rule"


# ---- Cases -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class CaseSetting:
    """One setting of a US case: its id, its file and the date its loader is called with."""

    id: str
    path: Path
    today: date


@dataclass(frozen=True)
class Case:
    """One case, in the fields of DS9's tests/gold/<case>/ layout.

    A US case has record ids, settings and a match file; an EU case has a model-facts file
    and none of those. Each file carries the date its loader is called with.
    """

    name: str
    subject: str
    subject_kind: str
    description: str
    as_of: date
    record_ids: tuple[str, ...]
    settings: tuple[CaseSetting, ...]
    graph: Path
    matches: Path | None
    model_facts: Path | None
    model_facts_today: date | None

    def files(self) -> dict[str, Path]:
        """The case's files keyed by their layout names, in a fixed order."""
        found = {GRAPH: self.graph}
        if self.matches is not None:
            found[MATCHES] = self.matches
        for setting in self.settings:
            found[f"setting-{setting.id}.yaml"] = setting.path
        if self.model_facts is not None:
            found[MODEL_FACTS] = self.model_facts
        return found


# The order of the US case's settings: the report's five (REPORT_SETTINGS in
# src/downstream/product_x.py), then agency-it. It fixes the order of the problems, and so the
# texts the register is matched against.
PRODUCT_X_SETTINGS = (
    "civilian",
    "dod-system",
    "defense-services-contract",
    "civilian-nss",
    "defense-sci",
    "agency-it",
)
PRODUCT_X_RECORDS = (
    "us-dhs-2026-01-named-source",
    "us-dow-fascsa-listed-affiliates",
    "us-dow-fascsa-listed-models-apps",
    "us-dow-fascsa-named-source",
    "us-pl-119-60-s1532-c2a",
    "us-pl-119-60-s1532-c2b",
)


def product_x_cases() -> tuple[Case, Case]:
    """product-x under the three US regimes and component-m under the EU rule, as of 30
    November 2026. Each file's date is the one src/downstream/product_x.py loads it with:
    agency-it with the as-of date, the other five settings and the model-facts file with
    PRODUCT_X_SETTINGS_TODAY."""
    settings = tuple(
        CaseSetting(
            id=name,
            path=EXAMPLE / f"setting-{name}.yaml",
            today=TODAY if name == "agency-it" else PRODUCT_X_SETTINGS_TODAY,
        )
        for name in PRODUCT_X_SETTINGS
    )
    us = Case(
        name="product-x",
        subject="product-x",
        subject_kind="software",
        description=(
            "Product X (software) under the three US regimes, with all six settings and all six"
            " excluded-source records."
        ),
        as_of=TODAY,
        record_ids=PRODUCT_X_RECORDS,
        settings=settings,
        graph=EXAMPLE / GRAPH,
        matches=EXAMPLE / MATCHES,
        model_facts=None,
        model_facts_today=None,
    )
    eu = Case(
        name="component-m",
        subject="component-m",
        subject_kind="model",
        description="component-m (model) under the EU rule, with its model-facts file.",
        as_of=TODAY,
        record_ids=(),
        settings=(),
        graph=EXAMPLE / GRAPH,
        matches=None,
        model_facts=EXAMPLE / "model-facts-component-m.yaml",
        model_facts_today=PRODUCT_X_SETTINGS_TODAY,
    )
    return us, eu


# ---- Case data -------------------------------------------------------------------------------


def read_case_data(case: Case) -> dict[str, Any]:
    """The data of each of the case's files, parsed with load_yaml, keyed by layout name."""
    return {
        name: load_yaml(path.read_text(encoding="utf-8")) for name, path in case.files().items()
    }


def write_case_data(data: dict[str, Any], folder: Path) -> None:
    """Write case data as YAML files with the layout's names into folder."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, item in data.items():
        text = yaml.safe_dump(item, sort_keys=False, allow_unicode=True)
        (folder / name).write_text(text, encoding="utf-8")


# ---- Outcomes --------------------------------------------------------------------------------


class ScopeOutcome(NamedTuple):
    """One scope's facts and result."""

    facts: dict[str, Fact]
    result: SubjectResult


def rule_pack() -> RulePack:
    """The real rule pack, loaded as src/downstream/product_x.py's rule_pack loads it."""
    return load_rule_pack(RULES, SOURCES, RULES_TODAY)


def outcomes(case: Case, folder: Path | None = None) -> dict[str, ScopeOutcome]:
    """Each scope's facts and result, in scope order: one per setting (M8) for a US case, one
    (M9) for an EU case. The files are read from folder, by layout name, or from the case's
    own paths if folder is None."""
    paths = case.files() if folder is None else {name: folder / name for name in case.files()}
    pack = rule_pack()
    graph = load_graph(paths[GRAPH])

    def assess(facts: dict[str, Fact]) -> ScopeOutcome:
        result = assess_subject(case.subject, case.subject_kind, pack, facts, as_of=case.as_of)
        return ScopeOutcome(facts, result)

    if case.model_facts is not None:
        assert case.model_facts_today is not None
        loaded = load_model_facts_file(
            paths[MODEL_FACTS], graph, case.model_facts_today, MODEL_SUPPLIED_FACTS
        )
        facts = derive_eu_model_facts(graph, case.subject, loaded).facts
        return {METAMORPHIC_SCOPE_EU: assess(facts)}

    all_records = load_excluded_sources(EXCLUDED_SOURCES, SOURCES, RECORDS_TODAY).records
    records = tuple(r for r in all_records if r.id in case.record_ids)
    assert {r.id for r in records} == set(case.record_ids), "a record id was not found"
    matches = load_matches(paths[MATCHES], graph, records)
    found: dict[str, ScopeOutcome] = {}
    for setting in case.settings:
        loaded = load_setting_file(
            paths[f"setting-{setting.id}.yaml"], graph, setting.today, SUPPLIED_FACTS
        )
        facts = derive_role_facts(graph, case.subject, matches, records, loaded).facts
        found[METAMORPHIC_SCOPE_SETTING.format(setting=setting.id)] = assess(facts)
    return found


# ---- Relations and the runner ----------------------------------------------------------------

Outcomes = dict[str, ScopeOutcome]


@dataclass(frozen=True)
class Relation:
    """A metamorphic relation: a transform of case data (returning new data, its input left
    unchanged) and a check of the outcomes before and after (returning problem texts)."""

    name: str
    description: str
    transform: Callable[[dict[str, Any]], dict[str, Any]]
    check: Callable[[Outcomes, Outcomes], list[str]]


def run_relation(relation: Relation, case: Case) -> list[str]:
    """Write the untransformed and the transformed case data the same way, in two temporary
    folders, load both, and return the relation's check of the two outcomes."""
    data = read_case_data(case)
    changed = relation.transform(data)
    with tempfile.TemporaryDirectory() as before_dir, tempfile.TemporaryDirectory() as after_dir:
        write_case_data(data, Path(before_dir))
        write_case_data(changed, Path(after_dir))
        before = outcomes(case, Path(before_dir))
        after = outcomes(case, Path(after_dir))
    return relation.check(before, after)


def _rules_by_id(result: SubjectResult) -> dict[str, RuleResult]:
    """A result's rule results keyed by rule id."""
    return {r.rule_id: r for regime in result.regimes for r in regime.rules}


def compare_check(before: Outcomes, after: Outcomes) -> list[str]:
    """No change expected. For each scope in order: M5 per fact id (sorted, over both sides)
    whose state differs; M6 per rule (pack order) whose label differs; M7 per interpretation
    (rule-file order) whose label differs. States and labels are printed as the report prints
    them (core.report's _state, _label and _interpretation_label)."""
    pack = rule_pack()
    problems: list[str] = []
    for scope, old in before.items():
        new = after[scope]
        for fact in sorted(set(old.facts) | set(new.facts)):
            was, now = _state(old.facts, fact), _state(new.facts, fact)
            if was != now:
                problems.append(
                    METAMORPHIC_FACT_CHANGED.format(
                        scope=scope, fact=f"`{fact}`", before=was, after=now
                    )
                )
        old_rules, new_rules = _rules_by_id(old.result), _rules_by_id(new.result)
        in_results = [r for r in pack.rules if r.id in old_rules or r.id in new_rules]
        ordered = [r.id for r in in_results]
        for rule_id in ordered:
            assert rule_id in old_rules and rule_id in new_rules, f"{scope}: {rule_id}"
            was, now = _label(old_rules[rule_id]), _label(new_rules[rule_id])
            if was != now:
                problems.append(
                    METAMORPHIC_RESULT_CHANGED.format(
                        scope=scope, rule_id=rule_id, before=was, after=now
                    )
                )
        # The rule file's order of interpretations; a result lists them in its own order.
        for rule in in_results:
            old_readings = {i.interpretation_id: i for i in old_rules[rule.id].base.interpretations}
            new_readings = {i.interpretation_id: i for i in new_rules[rule.id].base.interpretations}
            for interpretation in rule.interpretations or ():
                was = _interpretation_label(old_readings[interpretation.id])
                now = _interpretation_label(new_readings[interpretation.id])
                if was != now:
                    problems.append(
                        METAMORPHIC_INTERPRETATION_CHANGED.format(
                            scope=scope,
                            rule_id=rule.id,
                            name=interpretation.id.replace("_", " "),
                            before=was,
                            after=now,
                        )
                    )
    return problems


# ---- The sample relation ---------------------------------------------------------------------

ISOLATED_ID = "meta-isolated-entity"


def add_isolated_entity(data: dict[str, Any]) -> dict[str, Any]:
    """A copy of the case data with one entity node and no edges added to the graph."""
    changed = copy.deepcopy(data)
    nodes = changed[GRAPH]["nodes"]
    assert all(n["id"] != ISOLATED_ID for n in nodes), f"a node already has id {ISOLATED_ID}"
    nodes.append(
        {
            "id": ISOLATED_ID,
            "kind": "entity",
            "entity_type": "organisation",
            "evidence": {
                "grade": "declared",
                "source_ref": "synthetic: metamorphic relation isolated_node",
                "recorded_by": "user",
                "recorded_on": PRODUCT_X_SETTINGS_TODAY,
            },
        }
    )
    return changed


ISOLATED_NODE = Relation(
    name=RELATION_NAME,
    description=RELATION_DESCRIPTION,
    transform=add_isolated_entity,
    check=compare_check,
)


# ---- The register ----------------------------------------------------------------------------

NonEmpty = Annotated[str, StringConstraints(min_length=1)]


class RegisterEntry(BaseModel):
    """One known failure: the relation, the case, the exact problem text and its cause."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    relation: NonEmpty
    case: NonEmpty
    problem: NonEmpty
    cause: NonEmpty


def load_register(path: Path) -> list[RegisterEntry]:
    """The register's entries; a malformed entry raises pydantic's ValidationError."""
    data = load_yaml(path.read_text(encoding="utf-8"))
    return TypeAdapter(list[RegisterEntry]).validate_python(data)


class Found(NamedTuple):
    """One problem a relation reported on a case."""

    relation: str
    case: str
    problem: str


def collect_problems(relations: Sequence[Relation], cases: Sequence[Case]) -> list[Found]:
    """Every relation run on every case, and each problem it reported."""
    return [
        Found(relation.name, case.name, problem)
        for relation in relations
        for case in cases
        for problem in run_relation(relation, case)
    ]


def register_problems(found: Sequence[Found], register: Sequence[RegisterEntry]) -> list[str]:
    """M1 for each problem with no exactly equal entry, then M2 for each entry whose problem
    did not occur. Exact equality only."""
    listed = {Found(e.relation, e.case, e.problem) for e in register}
    occurred = set(found)
    texts = [
        RELATION_UNREGISTERED.format(relation=f.relation, case=f.case, problem=f.problem)
        for f in found
        if f not in listed
    ]
    texts += [
        REGISTER_STALE.format(relation=e.relation, case=e.case, problem=e.problem)
        for e in register
        if Found(e.relation, e.case, e.problem) not in occurred
    ]
    return texts


def check_register(
    relations: Sequence[Relation], cases: Sequence[Case], register: Sequence[RegisterEntry]
) -> None:
    """Run every relation on every case and assert that the register matches exactly."""
    texts = register_problems(collect_problems(relations, cases), register)
    assert not texts, "\n".join(texts)

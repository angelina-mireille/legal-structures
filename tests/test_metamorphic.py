"""C8: the metamorphic test helper (tests/metamorphic.py), its sample relation and its register.

The register check runs every relation on every case; isolated_node must pass on both Product X
cases with the register empty.
"""

from __future__ import annotations

import copy
import re
import string
from pathlib import Path
from typing import Any

import metamorphic as mm
import pytest
from pydantic import ValidationError
from test_product_x_rules import PX

from core.results import assess_subject
from core.templates import REPORT_FACT_STATE_KNOWN
from downstream import product_x as px
from downstream.excluded_sources import load_matches
from downstream.roles import derive_role_facts

# The helper's texts: M1 to M9 as approved by AM (14 December 2026), copied by script from
# the approved section; never retyped.
APPROVED_TEXTS: dict[str, str] = {
    "RELATION_UNREGISTERED": (
        "Relation {relation} fails on case {case}, and the register has no entry for "
        "this problem: {problem}"
    ),
    "REGISTER_STALE": (
        "The register lists a failure of relation {relation} on case {case} that no "
        "longer occurs: {problem}"
    ),
    "REGISTER_HEADER": (
        "# Known failures of the metamorphic relations in tests/metamorphic.py.\n# "
        "Each entry names the relation, the case and the exact problem text, and "
        "states the cause.\n# A test fails if a relation fails with no entry for that "
        "problem, or if an entry's failure no longer occurs."
    ),
    "RELATION_NAME": "isolated_node",
    "RELATION_DESCRIPTION": (
        "Adding an entity with no edges to the graph changes no fact's value or grade "
        "and no result of a rule or of an interpretation."
    ),
    "METAMORPHIC_FACT_CHANGED": "{scope}: fact {fact}: {before} before; {after} after.",
    "METAMORPHIC_RESULT_CHANGED": "{scope}: [{rule_id}]: {before} before; {after} after.",
    "METAMORPHIC_INTERPRETATION_CHANGED": (
        "{scope}: [{rule_id}], {name} interpretation: {before} before; {after} after."
    ),
    "METAMORPHIC_SCOPE_SETTING": "Setting {setting}",
    "METAMORPHIC_SCOPE_EU": "EU rule",
}

CIVILIAN_FACT = "context.civilian_agency_it_or_procurement"


# ---- The cases and the round trip ----------------------------------------------------------


def test_product_x_cases() -> None:
    """Two cases: product-x (software, six records, six settings in the stated order) and
    component-m (model, no records, no settings, a model-facts file)."""
    us, eu = mm.product_x_cases()
    assert (us.name, us.subject, us.subject_kind) == ("product-x", "product-x", "software")
    assert [s.id for s in us.settings] == [
        "civilian",
        "dod-system",
        "defense-services-contract",
        "civilian-nss",
        "defense-sci",
        "agency-it",
    ]
    assert len(us.record_ids) == 6
    assert (eu.name, eu.subject, eu.subject_kind) == ("component-m", "component-m", "model")
    assert eu.record_ids == () and eu.settings == ()
    assert us.model_facts is None and eu.matches is None


@pytest.mark.parametrize("case", mm.product_x_cases(), ids=lambda c: c.name)
def test_round_trip_equals_original_files(case: mm.Case, tmp_path: Path) -> None:
    """For every scope, the facts and results from the case data written as YAML equal those
    from the original files in examples/product-x/, loaded by the same loaders."""
    mm.write_case_data(mm.read_case_data(case), tmp_path)
    dumped = mm.outcomes(case, tmp_path)
    original = mm.outcomes(case)
    assert list(dumped) == list(original)
    for scope in original:
        assert dumped[scope].facts == original[scope].facts, scope
        assert dumped[scope].result == original[scope].result, scope


def test_original_outcomes_equal_product_x() -> None:
    """Extra check: the outcomes from the original files equal those src/downstream/product_x.py
    builds. agency-it, which product_x.py runs with the DHS record only, is compared with
    product_x.py's own loader calls with all six records (agency-it loaded with as_of)."""
    us, eu = mm.product_x_cases()
    pack = px.rule_pack(PX)
    found = mm.outcomes(us)
    for setting in us.settings:
        if setting.id == "agency-it":
            graph = px.base_graph(PX)
            records = px.all_records(PX)
            matches = load_matches(PX.example / "matches.yaml", graph, records)
            facts = derive_role_facts(
                graph, px.SUBJECT, matches, records, px.build(PX).setting
            ).facts
        else:
            facts = px.three_regime_facts(PX, setting.id).facts
        result = assess_subject(px.SUBJECT, "software", pack, facts, as_of=PX.as_of)
        scope = f"Setting {setting.id}"
        assert found[scope].facts == facts, scope
        assert found[scope].result == result, scope
    result, _, facts = px.eu_run(PX, px.eu_base_graph(PX), px.model_facts_path(PX))
    assert mm.outcomes(eu)["EU rule"].facts == facts
    assert mm.outcomes(eu)["EU rule"].result == result


# ---- The sample relation and the register check ----------------------------------------------


def test_isolated_node_passes_with_the_real_register() -> None:
    """isolated_node on both cases, checked against the real (empty) register."""
    mm.check_register([mm.ISOLATED_NODE], mm.product_x_cases(), mm.load_register(mm.REGISTER))


def flip_civilian(data: dict[str, Any]) -> dict[str, Any]:
    """Made-up transform: one setting fact's value changed in setting-civilian.yaml."""
    changed = copy.deepcopy(data)
    changed["setting-civilian.yaml"]["facts"][CIVILIAN_FACT]["value"] = False
    return changed


FLIP = mm.Relation(
    name="flip_civilian",
    description="Made up: one setting fact changes value.",
    transform=flip_civilian,
    check=mm.compare_check,
)


CIVILIAN = mm.METAMORPHIC_SCOPE_SETTING.format(setting="civilian")


def pattern(template: str, **groups: str) -> re.Pattern[str]:
    """A pattern matching a filled template: each named field matches its given regex, the
    literal text matches itself. Built from the constant, so the text has one source."""
    parts = []
    for literal, field, _, _ in string.Formatter().parse(template):
        parts.append(re.escape(literal))
        if field is not None:
            parts.append(groups[field])
    return re.compile("".join(parts))


ANY = ".+"
M5 = pattern(
    mm.METAMORPHIC_FACT_CHANGED, scope=re.escape(CIVILIAN), fact="`(.+?)`", before=ANY, after=ANY
)
M6 = pattern(
    mm.METAMORPHIC_RESULT_CHANGED, scope=re.escape(CIVILIAN), rule_id="(.+?)", before=ANY, after=ANY
)
M7 = pattern(
    mm.METAMORPHIC_INTERPRETATION_CHANGED,
    scope=re.escape(CIVILIAN),
    rule_id="(.+?)",
    name="(.+?)",
    before=ANY,
    after=ANY,
)


def problem_key(problem: str, pack_ids: list[str], readings: dict[str, list[str]]) -> tuple:
    """(kind, position) of a problem: M5 by fact id, M6 by pack order, M7 by pack order and
    then rule-file order of the interpretation."""
    m7 = M7.fullmatch(problem)
    if m7:
        rule_id, name = m7.groups()
        return (2, (pack_ids.index(rule_id), readings[rule_id].index(name)))
    m6 = M6.fullmatch(problem)
    if m6:
        return (1, (pack_ids.index(m6.group(1)),))
    m5 = M5.fullmatch(problem)
    assert m5, problem
    return (0, (m5.group(1),))


def test_changed_setting_fact_is_reported_in_order() -> None:
    """The changed fact's M5 is present, every problem is in the civilian scope, and the
    problems are M5s by sorted fact id, then M6s in pack order, then M7s in rule-file order."""
    us, _ = mm.product_x_cases()
    problems = mm.run_relation(FLIP, us)
    assert (
        mm.METAMORPHIC_FACT_CHANGED.format(
            scope=CIVILIAN,
            fact=f"`{CIVILIAN_FACT}`",
            before=REPORT_FACT_STATE_KNOWN.format(value="TRUE", grade="declared"),
            after=REPORT_FACT_STATE_KNOWN.format(value="FALSE", grade="declared"),
        )
        in problems
    )
    assert all(p.startswith(CIVILIAN + ": ") for p in problems)
    pack = mm.rule_pack()
    pack_ids = [r.id for r in pack.rules]
    readings = {r.id: [i.id.replace("_", " ") for i in r.interpretations or ()] for r in pack.rules}
    keys = [problem_key(p, pack_ids, readings) for p in problems]
    assert keys == sorted(keys)
    assert len(set(keys)) == len(keys)


# ---- The register ----------------------------------------------------------------------------

FOUND = mm.Found(relation="r", case="c", problem="a made-up problem text.")


def entry(problem: str) -> mm.RegisterEntry:
    """A register entry for relation r on case c."""
    return mm.RegisterEntry(relation="r", case="c", problem=problem, cause="made up")


def m1(problem: str) -> str:
    """M1 filled for relation r on case c."""
    return mm.RELATION_UNREGISTERED.format(relation="r", case="c", problem=problem)


def m2(problem: str) -> str:
    """M2 filled for relation r on case c."""
    return mm.REGISTER_STALE.format(relation="r", case="c", problem=problem)


def test_unregistered_problem() -> None:
    """A problem with no entry gives M1."""
    assert mm.register_problems([FOUND], []) == [m1(FOUND.problem)]


def test_registered_problem_that_occurs() -> None:
    """A registered problem that occurs passes."""
    assert mm.register_problems([FOUND], [entry(FOUND.problem)]) == []


def test_registered_problem_that_does_not_occur() -> None:
    """An entry whose problem did not occur gives M2."""
    assert mm.register_problems([], [entry(FOUND.problem)]) == [m2(FOUND.problem)]


def test_entry_for_a_relation_or_case_not_run() -> None:
    """An entry naming a relation or case that was not run gives M2."""
    other = mm.RegisterEntry(relation="other", case="c", problem="p", cause="made up")
    assert mm.register_problems([], [other]) == [
        mm.REGISTER_STALE.format(relation="other", case="c", problem="p")
    ]


def test_one_character_off_gives_both() -> None:
    """Exact equality only: an entry one character off gives M1 and M2."""
    near = FOUND.problem[:-1]
    assert mm.register_problems([FOUND], [entry(near)]) == [m1(FOUND.problem), m2(near)]


def test_check_register_message(monkeypatch: pytest.MonkeyPatch) -> None:
    """check_register asserts with the problem texts joined by newlines."""
    monkeypatch.setattr(mm, "collect_problems", lambda relations, cases: [FOUND])
    with pytest.raises(AssertionError) as raised:
        mm.check_register([], [], [entry("other")])
    assert str(raised.value).startswith(m1(FOUND.problem) + "\n" + m2("other"))


GOOD = "relation: r\n  case: c\n  problem: p\n  cause: q\n"


@pytest.mark.parametrize(
    "text",
    [
        "- relation: r\n  case: c\n  problem: p\n",
        "- relation: r\n  case: c\n  problem: ''\n  cause: q\n",
        "- relation: r\n  case: c\n  problem: p\n  cause: q\n  note: n\n",
    ],
    ids=["missing", "empty", "extra"],
)
def test_malformed_entry_fails_to_load(tmp_path: Path, text: str) -> None:
    """An entry with a missing, empty or extra field fails to load with pydantic's error."""
    path = tmp_path / "register.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValidationError):
        mm.load_register(path)


def test_well_formed_entry_loads(tmp_path: Path) -> None:
    """A well-formed entry loads."""
    path = tmp_path / "register.yaml"
    path.write_text("- " + GOOD, encoding="utf-8")
    assert mm.load_register(path) == [
        mm.RegisterEntry(relation="r", case="c", problem="p", cause="q")
    ]


def test_real_register() -> None:
    """The real register starts with M3 and loads to an empty list."""
    lines = mm.REGISTER.read_text(encoding="utf-8").split("\n")
    assert "\n".join(lines[:3]) == mm.REGISTER_HEADER
    assert mm.load_register(mm.REGISTER) == []


# ---- Approved texts ----------------------------------------------------------------------


def test_text_constants_are_the_approved_texts() -> None:
    """The helper's text constants equal the approved texts M1 to M9 exactly."""
    assert len(APPROVED_TEXTS) == 10
    for name, text in APPROVED_TEXTS.items():
        assert getattr(mm, name) == text, name
    assert mm.ISOLATED_NODE.name == mm.RELATION_NAME
    assert mm.ISOLATED_NODE.description == mm.RELATION_DESCRIPTION

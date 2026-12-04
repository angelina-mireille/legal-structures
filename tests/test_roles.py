"""Tests for src/downstream/roles.py: record roles and prefixed facts (DS4b-mapping-1, D124).

Synthetic graphs from tests/test_s1532_facts.py and Product X, against the real records.
No legal result is computed here.
"""

from __future__ import annotations

import pytest
from fixed_dates import RECORDS_TODAY
from test_s1532_facts import (
    C2A,
    C2B,
    CONTEXT,
    DERIVED,
    EXAMPLE,
    REACH_1,
    REACH_2,
    base,
    real_records,
)

from core.evaluator import TriValue
from core.graph import load_graph
from downstream.excluded_sources import ExcludedSource, load_matches
from downstream.facts import SUPPLIED_FACTS, FactsError, derive_facts
from downstream.roles import RECORD_ROLES, RoleFactSet, derive_role_facts
from downstream.settings import load_setting_file

DHS = "us-dhs-2026-01-named-source"
DOW = "us-dow-fascsa-named-source"
LISTED = "us-dow-fascsa-listed-affiliates"
ASSETS = "us-dow-fascsa-listed-models-apps"
NO_ROLE = "test-no-role-record"

# The facts each s. 1532 role emits (DS4c-1): c2a only its two "developed by" facts; c2b
# every derived fact except the derived-model equity-stake fact (ROLE_OMITTED_FACTS).
C2A_EMITTED = (REACH_1["developed_by"], REACH_2["developed_by"])
C2B_EMITTED = tuple(fact for fact in DERIVED if fact != REACH_2["stake_equity"])


def no_role_record() -> ExcludedSource:
    """A copy of a real DoW record under an id that has no role."""
    return real_records()[DOW].model_copy(update={"id": NO_ROLE})


def s1532_run() -> RoleFactSet:
    """The s. 1532 base case run for both s. 1532 records."""
    case = base()
    records = real_records()
    return derive_role_facts(
        case.graph(), "sw", case.match_file(), [records[C2A], records[C2B]], case.setting()
    )


def test_record_roles() -> None:
    """The six roles, as data."""
    assert RECORD_ROLES == {
        DHS: "dhs",
        C2A: "c2a",
        C2B: "c2b",
        DOW: "dow_named",
        LISTED: "dow_listed",
        ASSETS: "dow_assets",
    }


def test_derived_facts_are_prefixed_by_role() -> None:
    """Derived facts are keyed '<role>.<fact>'; context facts are unprefixed, once."""
    result = s1532_run()
    expected = (
        {f"c2a.{fact}" for fact in C2A_EMITTED}
        | {f"c2b.{fact}" for fact in C2B_EMITTED}
        | set(CONTEXT)
    )
    assert set(result.facts) == set(result.derivations) == expected
    assert result.derivations[f"c2b.{DERIVED[0]}"].fact == DERIVED[0]


def test_each_role_keeps_its_own_values() -> None:
    """c2b's facts are FALSE (screened, covered); c2a has no screening, so UNKNOWN."""
    case = base()
    records = real_records()
    alone = derive_facts(case.graph(), "sw", case.match_file(), records[C2B], case.setting())
    result = s1532_run()
    for fact in C2B_EMITTED:
        assert result.facts[f"c2b.{fact}"] == alone.facts[fact]
    for fact in C2A_EMITTED:
        assert result.facts[f"c2a.{fact}"].value is TriValue.UNKNOWN


def test_unassessed_paths_keyed_by_role() -> None:
    """Unassessed paths and truncation are keyed by role."""
    result = s1532_run()
    assert set(result.unassessed_paths) == set(result.unassessed_truncated) == {"c2a", "c2b"}


def refusal(records: list[ExcludedSource]) -> FactsError:
    """derive_role_facts on the base case with these records, expecting FactsError."""
    case = base()
    with pytest.raises(FactsError) as excinfo:
        derive_role_facts(case.graph(), "sw", case.match_file(), records, case.setting())
    return excinfo.value


def test_empty_records_refused() -> None:
    """No records is refused."""
    assert refusal([]).problems == ("no records given",)


def test_unknown_record_refused() -> None:
    """A record with no role is refused, naming it."""
    c2b = real_records()[C2B]
    assert refusal([c2b, no_role_record()]).problems == (f"record {NO_ROLE} has no role",)


def test_duplicate_role_refused() -> None:
    """The same role twice is refused."""
    c2b = real_records()[C2B]
    assert refusal([c2b, c2b]).problems == (f"role c2b is given more than once ({C2B}, {C2B})",)


def test_problems_reported_together() -> None:
    """An unknown record and a duplicate role are reported in one error."""
    c2b = real_records()[C2B]
    assert refusal([c2b, no_role_record(), c2b]).problems == (
        f"record {NO_ROLE} has no role",
        f"role c2b is given more than once ({C2B}, {C2B})",
    )


def test_dhs_facts_unchanged_by_roles() -> None:
    """A DHS + c2a + c2b run gives the same DHS facts as derive_facts on the DHS record."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    records = real_records()
    matches = load_matches(EXAMPLE / "matches.yaml", graph, list(records.values()))
    setting = load_setting_file(
        EXAMPLE / "setting-agency-it.yaml", graph, RECORDS_TODAY, SUPPLIED_FACTS
    )
    alone = derive_facts(graph, "product-x", matches, records[DHS], setting)
    result = derive_role_facts(
        graph, "product-x", matches, [records[DHS], records[C2A], records[C2B]], setting
    )
    dhs = {
        key.removeprefix("dhs."): fact
        for key, fact in result.facts.items()
        if key.startswith("dhs.")
    }
    context = {key: fact for key, fact in result.facts.items() if key in alone.facts}
    assert dhs | context == alone.facts
    assert result.unassessed_paths["dhs"] == alone.unassessed_paths

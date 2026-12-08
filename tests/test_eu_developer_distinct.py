"""Tests for the developer-distinct derivation, narrow and broad (DS5c).

Synthetic fixtures only (tests/fixtures/eu/graph-developers.yaml: test- ids, example.org
source refs; one independent pair per case). The derivation is tested directly, through
derive_eu_model_facts (EU_FACT_SPECS holds the seventh spec from step 2), and through
derive_facts' refusal. No rule is evaluated.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError
from test_facts import base

from core.evaluator import TriValue
from core.graph import EvidenceGrade, Graph, load_graph
from downstream.eu_facts import (
    EuDerivation,
    _control_closure,
    _indexes,
    _linking_walks,
    derive_eu_model_facts,
    developer_distinct,
)
from downstream.facts import (
    EU_FACT_SPECS,
    FACT_SPECS,
    FACT_TABLES,
    DeveloperDistinct,
    FactsError,
    FactSpec,
)
from downstream.model_facts import LoadedModelFacts, single_derived_from_edge

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "eu"
D = "model.developer_distinct_from_original_developer"
E = "model.developer_different_entity_from_original_developer"
NARROW = FactSpec(fact=D, pattern=DeveloperDistinct(reads_control=True), memo_label="test")
BROAD = FactSpec(fact=E, pattern=DeveloperDistinct(reads_control=False), memo_label="test")
SPECS = {"narrow": NARROW, "broad": BROAD}

TRUE, FALSE, UNKNOWN = TriValue.TRUE, TriValue.FALSE, TriValue.UNKNOWN
DECLARED = EvidenceGrade.DECLARED
DOCUMENTED = EvidenceGrade.DOCUMENTED


def graph() -> Graph:
    """tests/fixtures/eu/graph-developers.yaml."""
    return load_graph(FIXTURES / "graph-developers.yaml")


def derive(case: str, spec: FactSpec = NARROW) -> EuDerivation:
    """The derivation of spec's fact for test-<case>-mod."""
    return developer_distinct(graph(), f"test-{case}-mod", spec)


def found(
    case: str, spec: FactSpec, value: TriValue, grade: EvidenceGrade | None, **fields: object
) -> EuDerivation:
    """The expected derivation for test-<case>-mod, which has its single derived_from edge."""
    return EuDerivation(
        fact=spec.fact,
        value=value,
        grade=grade,
        edge_id=f"e-{case}-df",
        original_id=f"test-{case}-orig",
        **fields,
    )


# ---- Pattern ----------------------------------------------------------------------------------


def test_pattern_reads_control_is_required() -> None:
    """DeveloperDistinct is discriminated by type developer_distinct and has one required
    field, reads_control."""
    assert DeveloperDistinct(reads_control=True).model_dump() == {
        "type": "developer_distinct",
        "reads_control": True,
    }
    with pytest.raises(ValidationError):
        DeveloperDistinct()  # type: ignore[call-arg]


@pytest.mark.parametrize("reading", ["narrow", "broad"])
def test_derive_facts_refuses_developer_distinct(
    monkeypatch: pytest.MonkeyPatch, reading: str
) -> None:
    """derive_facts refuses a table holding a DeveloperDistinct spec, through its existing
    branch, whatever reads_control is."""
    spec = SPECS[reading]
    monkeypatch.setitem(FACT_TABLES, ("TEST", "entity"), (*FACT_SPECS, spec))
    with pytest.raises(FactsError) as excinfo:
        base().derive()
    assert excinfo.value.problems == (
        f"{spec.fact}: pattern developer_distinct is not derived by derive_facts",
    )


# ---- Every case, both readings ----------------------------------------------------------------

_T = (TRUE, DOCUMENTED, {})


def _f(**fields: object) -> tuple[TriValue, EvidenceGrade, dict[str, object]]:
    """FALSE, documented, with the given link fields."""
    return (FALSE, DOCUMENTED, fields)


def _u(reason: str) -> tuple[TriValue, None, dict[str, object]]:
    """UNKNOWN, no grade, with its reason."""
    return (UNKNOWN, None, {"unknown_reason": reason})


def _control(*chain: str) -> tuple[TriValue, EvidenceGrade, dict[str, object]]:
    """FALSE, linked by control, the chain's edge ids in walk order from A to B."""
    return _f(link="control", control_edge_ids=chain)


# case -> (narrow: reads_control true, broad: reads_control false)
CASES: dict[str, tuple[tuple[TriValue, EvidenceGrade | None, dict[str, object]], ...]] = {
    # different developers, no control, full coverage; A's controllers attestation is
    # declared, read only by narrow
    "distinct": ((TRUE, DECLARED, {}), _T),
    "same": (_f(link="same_entity"), _f(link="same_entity")),
    "actrlb": (_control("e-actrlb-ab"), _T),  # A controls B
    "bctrla": (_control("e-bctrla-ba"), _T),  # B controls A
    "chain": (_control("e-chain-ax", "e-chain-xb"), _T),  # A controls X controls B
    # common controller G two levels up: from A up to G, then from G down to B
    "common": (_control("e-common-ha", "e-common-gh", "e-common-gk", "e-common-kb"), _T),
    # two linking chains: A controls B directly (declared), X controls both (verified); the
    # chain whose weakest edge is strongest is recorded, though it is longer
    "strong": (_control("e-strong-xa", "e-strong-xb"), _T),
    "owns": (_T, _T),  # an owns edge of 60 percent, no controls edge
    "upctrl": (_T, _T),  # P controls A; an upstream attestation on A covers P
    "provown": (_T, _T),  # S provided by its own developer: no effect
    "nodevatt": (_u("developers_not_fully_recorded"),) * 2,
    "noboth": (_u("developers_not_fully_recorded"),) * 2,  # developers checked first
    "noctrl": (_u("controllers_not_fully_recorded"), _T),  # P controls A, P not covered
    "twodev": (_u("no_single_developer"),) * 2,
    "nodev": (_u("no_single_developer"),) * 2,
    "provother": (_u("provided_by_other_entity"),) * 2,
    "provsame": (_u("provided_by_other_entity"),) * 2,  # the guard precedes same_entity
}


@pytest.mark.parametrize("reading", ["narrow", "broad"])
@pytest.mark.parametrize("case", list(CASES))
def test_case(case: str, reading: str) -> None:
    """Each fixture case under each reading: value, grade, reason, link and chain."""
    spec = SPECS[reading]
    value, grade, fields = CASES[case][0 if reading == "narrow" else 1]
    assert derive(case, spec) == found(case, spec, value, grade, **fields)


@pytest.mark.parametrize("reading", ["narrow", "broad"])
def test_no_derived_from_edge(reading: str) -> None:
    """No single derived_from edge: UNKNOWN, no edge or original named."""
    spec = SPECS[reading]
    assert derive("noderived", spec) == EuDerivation(
        fact=spec.fact, value=UNKNOWN, grade=None, unknown_reason="no_single_derived_from_edge"
    )


def test_every_fixture_pair_is_a_case() -> None:
    """CASES and noderived name every pair in the fixture."""
    mods = {n.id for n in graph().nodes if n.id.endswith("-mod")}
    assert mods == {f"test-{case}-mod" for case in (*CASES, "noderived")}


# ---- Walks and closures -----------------------------------------------------------------------


def test_walk_found_iff_closures_share_an_entity() -> None:
    """For every pair with one developer each and A not B, a linking walk is found if and
    only if C(A) and C(B) share an entity."""
    g = graph()
    out_edges, in_edges = _indexes(g)
    entities = sorted(n.id for n in g.nodes if n.kind == "entity")
    checked = linked = 0
    for node in g.nodes:
        if not node.id.endswith("-mod"):
            continue
        edge = single_derived_from_edge(g, node.id)
        if edge is None:
            continue
        a = [e.to for e in out_edges.get(node.id, ()) if e.kind == "developed_by"]
        b = [e.to for e in out_edges.get(edge.to, ()) if e.kind == "developed_by"]
        if len(a) != 1 or len(b) != 1 or a == b:
            continue
        shared = bool(_control_closure(a[0], in_edges) & _control_closure(b[0], in_edges))
        walks = list(_linking_walks(a[0], b[0], out_edges, entities))
        assert bool(walks) == shared, node.id
        checked += 1
        linked += shared
    assert (checked, linked) == (13, 5)


# ---- Through derive_eu_model_facts -------------------------------------------------------------


@pytest.mark.parametrize("case", ["distinct", "actrlb", "nodevatt"])
def test_derive_eu_model_facts_branch(case: str) -> None:
    """derive_eu_model_facts emits the EU_FACT_SPECS facts in order, and each
    developer_distinct fact is the derivation's result for its spec."""
    subject = f"test-{case}-mod"
    result = derive_eu_model_facts(graph(), subject, LoadedModelFacts(subject=subject, facts={}))
    assert list(result.facts) == [spec.fact for spec in EU_FACT_SPECS]
    specs = [s for s in EU_FACT_SPECS if isinstance(s.pattern, DeveloperDistinct)]
    assert specs
    for spec in specs:
        expected = developer_distinct(graph(), subject, spec)
        assert result.derivations[spec.fact] == expected
        assert (result.facts[spec.fact].value, result.facts[spec.fact].grade) == (
            expected.value,
            expected.grade,
        )


# ---- The six existing facts ----------------------------------------------------------------------

# (fixture, subject) -> (value, grade, unknown_reason) of the three comparisons, in
# EU_FACT_SPECS order, as derived before DS5c (captured from 0865e26).
_U = (UNKNOWN, None, "no_single_derived_from_edge")
BEFORE: dict[tuple[str, str], tuple[tuple[TriValue, EvidenceGrade | None, str | None], ...]] = {
    ("graph-cases.yaml", "test-orig"): (_U, _U, _U),
    ("graph-cases.yaml", "test-orig-cum"): (_U, _U, _U),
    ("graph-cases.yaml", "test-orig-none"): (_U, _U, _U),
    ("graph-cases.yaml", "test-grand"): (_U, _U, _U),
    ("graph-cases.yaml", "test-mid"): (
        (TRUE, DECLARED, None),
        (FALSE, DOCUMENTED, None),
        (FALSE, DOCUMENTED, None),
    ),
    ("graph-cases.yaml", "test-mod-ok"): (
        (FALSE, DECLARED, None),
        (FALSE, DOCUMENTED, None),
        (FALSE, DOCUMENTED, None),
    ),
    ("graph-cases.yaml", "test-mod-two"): (_U, _U, _U),
    ("graph-cases.yaml", "test-mod-zero"): (_U, _U, _U),
    ("graph-cases.yaml", "test-mod-nofig"): ((UNKNOWN, None, "no_modification_compute"),) * 3,
    ("graph-cases.yaml", "test-mod-noorig"): (
        (UNKNOWN, None, "no_original_training_compute"),
        (FALSE, DOCUMENTED, None),
        (TRUE, DOCUMENTED, None),
    ),
    ("graph-cases.yaml", "test-mod-mismatch"): (
        (UNKNOWN, None, "measure_mismatch"),
        (FALSE, DOCUMENTED, None),
        (TRUE, DOCUMENTED, None),
    ),
    ("graph-cases.yaml", "test-mod-outputs"): (
        (TRUE, DECLARED, None),
        (FALSE, DOCUMENTED, None),
        (TRUE, DOCUMENTED, None),
    ),
    ("graph-cases.yaml", "test-leaf"): (
        (FALSE, DECLARED, None),
        (FALSE, DOCUMENTED, None),
        (TRUE, DOCUMENTED, None),
    ),
    ("graph-yaml-forms.yaml", "test-form-orig"): (_U, _U, _U),
    **{
        ("graph-yaml-forms.yaml", f"test-form-{x}"): (
            (FALSE, DECLARED, None),
            (FALSE, DOCUMENTED, None),
            (TRUE, DOCUMENTED, None),
        )
        for x in "abcd"
    },
    ("graph-yaml-forms.yaml", "test-form-e"): (
        (TRUE, DECLARED, None),
        (FALSE, DOCUMENTED, None),
        (TRUE, DOCUMENTED, None),
    ),
}


def test_six_existing_facts_unchanged_on_existing_fixtures() -> None:
    """On every model of the existing EU fixtures, the six facts are as before DS5c: the three
    supplied facts UNKNOWN (not_recorded) with no file entry, the comparisons as pinned."""
    seen = set()
    for name in ("graph-cases.yaml", "graph-yaml-forms.yaml"):
        g = load_graph(FIXTURES / name)
        for node in g.nodes:
            if node.kind != "model":
                continue
            result = derive_eu_model_facts(g, node.id, LoadedModelFacts(subject=node.id, facts={}))
            derivations = [result.derivations[spec.fact] for spec in EU_FACT_SPECS]
            for d in derivations[:3]:
                assert (d.value, d.grade, d.unknown_reason) == (UNKNOWN, None, "not_recorded")
            got = tuple((d.value, d.grade, d.unknown_reason) for d in derivations[3:6])
            assert got == BEFORE[(name, node.id)], node.id
            seen.add((name, node.id))
    assert seen == set(BEFORE)

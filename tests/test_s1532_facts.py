"""Tests for the s. 1532 fact table and the DEVELOPER_LIMB pattern (DS4b-mapping-1, D123-D130).

Small synthetic graphs, built with the Case builder of tests/test_facts.py, against the two
real s. 1532 excluded-source records (loaded with RECORDS_TODAY). The base graph makes every
derived s. 1532 fact FALSE; each case adds or removes one thing. No legal result is computed.
"""

from __future__ import annotations

import re
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import RECORDS_TODAY
from pydantic import ValidationError
from quote_hash import extract_text
from test_facts import REGISTER, Case, evidence, gap, register_facts, register_memo_labels

from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade, load_graph
from downstream.excluded_sources import ExcludedSource, load_excluded_sources, load_matches
from downstream.facts import (
    ALL_FACT_SPECS,
    DOW_ASSET_FACT_SPECS,
    DOW_ENTITY_FACT_SPECS,
    FACT_SPECS,
    FACT_TABLES,
    S1532_FACT_SPECS,
    STAKE_THRESHOLD,
    SUPPLIED_FACTS,
    DeveloperLimb,
    FactGap,
    FactsError,
    FactSet,
    Supplied,
    derive_facts,
)
from downstream.settings import load_setting_file

REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "examples" / "product-x"
C2A = "us-pl-119-60-s1532-c2a"
C2B = "us-pl-119-60-s1532-c2b"
PRINTED = {C2A: "c2a", C2B: "c2b"}

DECLARED = EvidenceGrade.DECLARED
DOCUMENTED = EvidenceGrade.DOCUMENTED
TRUE, FALSE, UNKNOWN = TriValue.TRUE, TriValue.FALSE, TriValue.UNKNOWN

# ---- The table, as the brief fixes it ----------------------------------------------------

R1 = "software.is_or_incorporates_ai_developed_by_"
R2 = "software.incorporates_model_derived_from_model_developed_by_"
R1_LABEL = "Is or incorporates artificial intelligence developed by "
R2_LABEL = "Incorporates a model derived from a model developed by "
LIMB_ROWS = (
    ("developed_by", "named_source", "the named source"),
    (
        "owned_by",
        "entity_owned_by_named_source",
        "an entity in which the named source directly holds an ownership interest of any size",
    ),
    (
        "stake_equity",
        "entity_with_named_source_stake_equity",
        "an entity in which the named source holds an equity stake of at least 20 percent",
    ),
    (
        "stake_any_basis",
        "entity_with_named_source_stake_any_basis",
        "an entity in which the named source holds a stake of at least 20 percent on any"
        " recorded basis (equity, voting or unknown)",
    ),
    (
        "funded_by",
        "entity_funded_by_named_source",
        "an entity funded by the named source, directly or through a named intermediary",
    ),
    (
        "funded_through_chain",
        "entity_funded_through_chain",
        "an entity linked to the named source by a chain of separately recorded funding"
        " relationships",
    ),
    (
        "supported_by",
        "entity_supported_by_named_source",
        "an entity supported by the named source, directly or through a named intermediary",
    ),
    (
        "supported_through_chain",
        "entity_supported_through_chain",
        "an entity linked to the named source by a chain of separately recorded support"
        " relationships",
    ),
)
LIMBS = tuple(limb for limb, _, _ in LIMB_ROWS)
REACH_1 = {limb: R1 + suffix for limb, suffix, _ in LIMB_ROWS}
REACH_2 = {limb: R2 + suffix for limb, suffix, _ in LIMB_ROWS}
DERIVED = tuple(REACH_1.values()) + tuple(REACH_2.values())
CONTEXT = ("context.dod_system_or_device", "context.dod_contract_performance_use")
EXPECTED_TABLE = (
    *((R1 + suffix, R1_LABEL + rest) for _, suffix, rest in LIMB_ROWS),
    *((R2 + suffix, R2_LABEL + rest) for _, suffix, rest in LIMB_ROWS),
    ("context.dod_system_or_device", "In a system or device of the Department of Defense"),
    (
        "context.dod_contract_performance_use",
        "Used by a contractor, during its period of performance, with respect to the"
        " performance of a Department of Defense contract",
    ),
)

FACT_1, FACT_9 = REACH_1["developed_by"], REACH_2["developed_by"]
FACT_2, FACT_10 = REACH_1["owned_by"], REACH_2["owned_by"]
FACT_3, FACT_11 = REACH_1["stake_equity"], REACH_2["stake_equity"]
FACT_4, FACT_12 = REACH_1["stake_any_basis"], REACH_2["stake_any_basis"]
FACT_5, FACT_6 = REACH_1["funded_by"], REACH_1["funded_through_chain"]
FACT_7, FACT_8 = REACH_1["supported_by"], REACH_1["supported_through_chain"]
STAKE_FACTS = (FACT_3, FACT_4, FACT_11, FACT_12)

# The brief's flag texts, copied character for character.
FLAG_TEXTS = {
    "indirect_stake": (
        'Section 1532(c)(2)(B) reaches a stake that [the named source] "directly or indirectly'
        ' owns" but states no method for measuring an indirect stake. v0 computes no indirect'
        " stake, records this limb as unknown, and expresses no view on whether it is met."
    ),
    "stake_aggregation": (
        "Two or more entities matched to the record of [the named source] each hold a direct"
        " stake below 20 percent in the developer. Section 1532(c)(2)(B) does not state whether"
        " separate stakes are aggregated. v0 does not aggregate them, records this limb as"
        " unknown, and expresses no view on whether it is met."
    ),
    "funded_by_undefined": (
        'Section 1532(c)(2)(B) defines neither "funded by" nor any threshold for it. v0 treats'
        " any funding recorded from [the named source] to the developer, including funding"
        " recorded as passing through a named intermediary, as within the term, and expresses"
        " no view on whether funding of a given amount or kind falls within it."
    ),
    "supported_by_undefined": (
        'Section 1532(c)(2)(B) defines neither "supported by" nor any threshold for it. v0'
        " treats any support recorded from [the named source] to the developer, including"
        " support recorded as passing through a named intermediary, as within the term, prints"
        " the recorded means of support, and expresses no view on whether the recorded support"
        " falls within it."
    ),
    "funding_chain": (
        'Section 1532(c)(2)(B) says "directly or indirectly" of a stake but not of funding.'
        " Under the broad interpretation, v0 treats a chain of separately recorded funding"
        " relationships from [the named source] to the developer as funding by [the named"
        " source]; the narrow interpretation does not. v0 expresses no view on whether the"
        " provision reaches indirect funding."
    ),
    "support_chain": (
        'Section 1532(c)(2)(B) says "directly or indirectly" of a stake but not of support.'
        " Under the broad interpretation, v0 treats a chain of separately recorded support"
        " relationships from [the named source] to the developer as support by [the named"
        " source], and prints the recorded means of support at each link; the narrow"
        " interpretation does not. v0 expresses no view on whether the provision reaches"
        " indirect support."
    ),
}
STATIC_FLAGS = {
    "developed_by": (),
    "owned_by": (),
    "stake_equity": (),
    "stake_any_basis": (),
    "funded_by": ("funded_by_undefined",),
    "funded_through_chain": ("funded_by_undefined", "funding_chain"),
    "supported_by": ("supported_by_undefined",),
    "supported_through_chain": ("supported_by_undefined", "support_chain"),
}


# ---- Builders ------------------------------------------------------------------------------


@cache
def real_records() -> dict[str, ExcludedSource]:
    """The real excluded-source records, by id."""
    pack = load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    )
    return {record.id: record for record in pack.records}


class S1532Case(Case):
    """The test_facts Case, with owns stakes, s. 1532 matches and derive on a real record."""

    def owns(
        self,
        edge_id: str,
        src: str,
        dst: str,
        percent: str | int,
        basis: str = "equity",
        grade: EvidenceGrade = DOCUMENTED,
    ) -> S1532Case:
        """Add an owns edge with the given percent and basis."""
        self.edge(edge_id, "owns", src, dst, grade=grade)
        self.edges[-1].update({"percent": percent, "basis": basis})
        return self

    def match(
        self,
        match_id: str,
        entity: str,
        grade: EvidenceGrade = DOCUMENTED,
        record: str = C2B,
    ) -> S1532Case:
        """Add a match of entity to an s. 1532 record, citing its printed name."""
        self.matches.append(
            {
                "id": match_id,
                "entity": entity,
                "excluded_source": record,
                "printed_names": [PRINTED.get(record, "entry_full")],
                "evidence": evidence(grade),
            }
        )
        return self

    def screening(
        self, screening_id: str, grade: EvidenceGrade = DOCUMENTED, record: str = C2B
    ) -> S1532Case:
        """Add a screening statement for an s. 1532 record."""
        self.screenings.append(
            {"id": screening_id, "excluded_source": record, "evidence": evidence(grade)}
        )
        return self

    def derive(self, subject: str = "sw", record_id: str = C2B) -> FactSet:  # type: ignore[override]
        """Run derive_facts on this case against a real record."""
        return derive_facts(
            self.graph(), subject, self.match_file(), real_records()[record_id], self.setting()
        )


def base() -> S1532Case:
    """Every derived s. 1532 fact FALSE at documented.

    sw is developed by ven and incorporates m1; m1 is derived from m0; lab developed m1 and
    m0. src is matched to the c2b record. Upstream lineage and developers attestations on
    sw, upstream owners, funders and supporters attestations on ven and lab, and a screening.
    """
    case = S1532Case()
    for node, kind in (
        ("sw", "software"),
        ("m1", "model"),
        ("m0", "model"),
        ("ven", "entity"),
        ("lab", "entity"),
        ("src", "entity"),
    ):
        case.node(node, kind)
    case.edge("e-dev", "developed_by", "sw", "ven")
    case.edge("e-inc", "incorporates", "sw", "m1")
    case.edge("e-der", "derived_from", "m1", "m0")
    case.edge("e-dev-m1", "developed_by", "m1", "lab")
    case.edge("e-dev-m0", "developed_by", "m0", "lab")
    case.att("att-lin", "lineage", "sw").att("att-dev", "developers", "sw")
    for entity in ("ven", "lab"):
        case.att(f"att-own-{entity}", "owners", entity)
        case.att(f"att-fund-{entity}", "funders", entity)
        case.att(f"att-sup-{entity}", "supporters", entity)
    case.match("m-src", "src").screening("scr")
    return case


def with_direct(case: S1532Case, att_id: str, scope: str, subject: str) -> S1532Case:
    """Replace an attestation by a direct one on the same scope and subject."""
    return case.drop(att_id).att(att_id, scope, subject, coverage="direct")  # type: ignore[return-value]


# ---- TRUE, FALSE and UNKNOWN for facts 1-16 ----------------------------------------------

PATH_1 = ("e-inc", "e-dev-m1")
PATH_2 = ("e-inc", "e-der", "e-dev-m0")


def _true(limb: str) -> tuple[S1532Case, tuple[str, ...], str]:
    """A case making both reaches of limb TRUE through lab: case, limb edges, match id."""
    case = base()
    if limb == "developed_by":
        return case.match("m-lab", "lab"), (), "m-lab"
    if limb == "owned_by":
        return case.owns("e-own", "src", "lab", 5), ("e-own",), "m-src"
    if limb == "stake_equity":
        return case.owns("e-own", "src", "lab", 20), ("e-own",), "m-src"
    if limb == "stake_any_basis":
        return case.owns("e-own", "src", "lab", 25, basis="voting"), ("e-own",), "m-src"
    kind = "funds" if limb.startswith("funded") else "supports"
    case.node("x", "entity")
    if limb.endswith("_by"):
        case.edge("e-back", kind, "src", "lab", through=("x",))
        return case, ("e-back",), "m-src"
    case.edge("e-back-sx", kind, "src", "x").edge("e-back-xl", kind, "x", "lab")
    return case, ("e-back-xl", "e-back-sx"), "m-src"


TRUE_PARAMS = [(REACH_1[limb], limb, PATH_1) for limb in LIMBS] + [
    (REACH_2[limb], limb, PATH_2) for limb in LIMBS
]


@pytest.mark.parametrize(("fact", "limb", "walk"), TRUE_PARAMS)
def test_true_case(fact: str, limb: str, walk: tuple[str, ...]) -> None:
    """Each derived fact: one candidate gives TRUE with its path and match."""
    case, limb_edges, match_id = _true(limb)
    derivation = case.derive().derivations[fact]
    assert derivation.value is TRUE
    assert derivation.grade is DOCUMENTED
    assert derivation.path == (*walk, *limb_edges)
    assert derivation.path_length == len(walk) + len(limb_edges)
    assert derivation.match_id == match_id
    assert derivation.fact_gaps == () and derivation.legal_gaps == ()


@pytest.mark.parametrize("fact", DERIVED)
def test_false_case(fact: str) -> None:
    """Each derived fact: no candidate and full completeness evidence gives FALSE."""
    derivation = base().derive().derivations[fact]
    assert (derivation.value, derivation.grade) == (FALSE, DOCUMENTED)
    assert derivation.path == () and derivation.match_id is None
    assert derivation.fact_gaps == () and derivation.legal_gaps == ()
    assert "scr" in derivation.evidence_ids


def test_false_evidence_ids() -> None:
    """FALSE lists the attestations it used: reach 1 needs ven and lab, reach 2 lab only."""
    result = base().derive()
    assert result.derivations[FACT_2].evidence_ids == (
        "att-dev",
        "att-lin",
        "att-own-lab",
        "att-own-ven",
        "scr",
    )
    assert result.derivations[FACT_10].evidence_ids == ("att-dev", "att-lin", "att-own-lab", "scr")
    assert result.derivations[FACT_1].evidence_ids == ("att-dev", "att-lin", "scr")


NO_SCREENING = gap("no_screening", record_id=C2B)
UNKNOWN_CASES = {
    "developed_by": (lambda: base().drop("scr"), NO_SCREENING),
    "owned_by": (
        lambda: base().drop("att-own-lab"),
        gap("not_attested", node="lab", scope="owners"),
    ),
    "stake_equity": (
        lambda: with_direct(base(), "att-own-lab", "owners", "lab"),
        gap("not_attested_upstream", node="lab", scope="owners"),
    ),
    "stake_any_basis": (
        lambda: base().drop("att-own-lab"),
        gap("not_attested_upstream", node="lab", scope="owners"),
    ),
    "funded_by": (
        lambda: base().drop("att-fund-lab"),
        gap("not_attested", node="lab", scope="funders"),
    ),
    "funded_through_chain": (
        lambda: with_direct(base(), "att-fund-lab", "funders", "lab"),
        gap("not_attested_upstream", node="lab", scope="funders"),
    ),
    "supported_by": (
        lambda: base().drop("att-sup-lab"),
        gap("not_attested", node="lab", scope="supporters"),
    ),
    "supported_through_chain": (
        lambda: with_direct(base(), "att-sup-lab", "supporters", "lab"),
        gap("not_attested_upstream", node="lab", scope="supporters"),
    ),
}
UNKNOWN_PARAMS = [(REACH_1[limb], limb) for limb in LIMBS] + [
    (REACH_2[limb], limb) for limb in LIMBS
]


@pytest.mark.parametrize(("fact", "limb"), UNKNOWN_PARAMS)
def test_unknown_case(fact: str, limb: str) -> None:
    """Each derived fact: one missing completeness piece gives UNKNOWN with its fact gap."""
    build, fact_gap = UNKNOWN_CASES[limb]
    derivation = build().derive().derivations[fact]
    assert (derivation.value, derivation.grade) == (UNKNOWN, None)
    assert derivation.fact_gaps == (fact_gap,)
    assert derivation.legal_gaps == ()
    assert derivation.path == () and derivation.evidence_ids == ()


# ---- Reaches ------------------------------------------------------------------------------


def test_software_end_subject_developed_by_matched_entity() -> None:
    """The subject, developed by a matched entity, incorporates a third-party model: TRUE."""
    case = base().drop("e-dev").edge("e-dev-src", "developed_by", "sw", "src")
    derivation = case.derive().derivations[FACT_1]
    assert derivation.value is TRUE
    assert derivation.path == ("e-inc", "e-dev-src")


def test_software_end_without_model_is_false() -> None:
    """The subject, developed by a matched entity, incorporates no model: FALSE."""
    case = (
        S1532Case()
        .node("sw", "software")
        .node("src", "entity")
        .edge("e-dev-src", "developed_by", "sw", "src")
        .att("att-lin", "lineage", "sw")
        .att("att-dev", "developers", "sw")
        .match("m-src", "src")
        .screening("scr")
    )
    derivation = case.derive().derivations[FACT_1]
    assert (derivation.value, derivation.grade) == (FALSE, DOCUMENTED)


def test_software_end_incorporated_component() -> None:
    """A component developed by a matched entity incorporating a third-party model: TRUE."""
    case = base().node("lib", "software").node("m3", "model")
    case.edge("e-inc-lib", "incorporates", "sw", "lib")
    case.edge("e-lib-m3", "incorporates", "lib", "m3")
    case.edge("e-dev-m3", "developed_by", "m3", "lab")
    case.edge("e-dev-lib", "developed_by", "lib", "src")
    derivation = case.derive().derivations[FACT_1]
    assert derivation.value is TRUE
    assert derivation.path == ("e-inc-lib", "e-lib-m3", "e-dev-lib")


def test_reach_2_needs_a_derived_from_step() -> None:
    """A directly incorporated named-source model: fact 1 TRUE, fact 9 not TRUE."""
    case = base().node("m2", "model")
    case.edge("e-inc-m2", "incorporates", "sw", "m2").edge("e-dev-m2", "developed_by", "m2", "src")
    result = case.derive()
    assert result.derivations[FACT_1].path == ("e-inc-m2", "e-dev-m2")
    assert result.facts[FACT_9] == Fact(value=FALSE, grade=DOCUMENTED)


def test_software_without_model_is_not_an_end_node() -> None:
    """(a) A developer of software with no model under it: no end node, no legal gap."""
    case = S1532Case()
    for node, kind in (
        ("sw", "software"),
        ("lib", "software"),
        ("x", "entity"),
        ("y", "entity"),
        ("src", "entity"),
    ):
        case.node(node, kind)
    case.edge("e-inc-lib", "incorporates", "sw", "lib").edge(
        "e-dev-lib", "developed_by", "lib", "x"
    )
    case.owns("e-own-sy", "src", "y", 50).owns("e-own-yx", "y", "x", 50)
    case.att("att-lin", "lineage", "sw").att("att-dev", "developers", "sw")
    case.match("m-src", "src").screening("scr")
    derivation = case.derive().derivations[FACT_3]
    assert (derivation.value, derivation.legal_gaps) == (FALSE, ())


def test_directly_incorporated_model_is_not_a_reach_2_end_node() -> None:
    """(b) An indirect owns chain to the developer of a directly incorporated model only."""
    case = base().node("m3", "model").node("z", "entity").node("y", "entity")
    case.edge("e-inc-m3", "incorporates", "sw", "m3").edge("e-dev-m3", "developed_by", "m3", "z")
    case.owns("e-own-sy", "src", "y", 50).owns("e-own-yz", "y", "z", 50)
    result = case.derive()
    assert result.derivations[FACT_11].value is FALSE
    assert result.derivations[FACT_11].legal_gaps == ()
    assert result.derivations[FACT_3].legal_gaps == ("indirect_stake_method_not_stated",)


# ---- Stakes ------------------------------------------------------------------------------


def test_stake_boundary_equity() -> None:
    """Equity 20 is TRUE; equity 19.99 with full coverage is FALSE."""
    assert base().owns("e-own", "src", "lab", 20).derive().facts[FACT_3].value is TRUE
    result = base().owns("e-own", "src", "lab", "19.99").derive()
    assert result.facts[FACT_3] == Fact(value=FALSE, grade=DOCUMENTED)
    assert result.facts[FACT_4] == Fact(value=FALSE, grade=DOCUMENTED)


def test_voting_stake_counts_on_any_basis_only() -> None:
    """Voting 25: fact 3 FALSE, fact 4 TRUE."""
    result = base().owns("e-own", "src", "lab", 25, basis="voting").derive()
    assert result.facts[FACT_3] == Fact(value=FALSE, grade=DOCUMENTED)
    assert result.facts[FACT_4].value is TRUE


def test_unknown_basis_stake_is_a_fact_gap_for_equity() -> None:
    """Unknown basis 25: fact 3 UNKNOWN with a fact gap and no legal gap; fact 4 TRUE."""
    result = base().owns("e-own", "src", "lab", 25, basis="unknown").derive()
    derivation = result.derivations[FACT_3]
    assert derivation.value is UNKNOWN
    assert derivation.legal_gaps == ()
    assert derivation.fact_gaps == (
        gap(
            "ownership_basis_unknown",
            holder="src",
            percent="25",
            developer="lab",
            edge="e-own",
        ),
    )
    assert result.facts[FACT_4].value is TRUE


def indirect() -> S1532Case:
    """src owns y, y owns lab (equity), and no direct stake."""
    case = base().node("y", "entity")
    return case.owns("e-own-sy", "src", "y", 50).owns("e-own-yl", "y", "lab", 50)


def test_indirect_stake_is_a_legal_gap() -> None:
    """An owns chain to the developer: facts 3 and 4 UNKNOWN on the indirect-stake code."""
    result = indirect().derive()
    for fact in (FACT_3, FACT_4):
        derivation = result.derivations[fact]
        assert (derivation.value, derivation.grade) == (UNKNOWN, None)
        assert derivation.legal_gaps == ("indirect_stake_method_not_stated",)
        assert derivation.fact_gaps == ()
        assert derivation.flag_ids == ("indirect_stake",)


def test_direct_stake_overrides_indirect_gap() -> None:
    """Adding a direct equity 30 stake makes facts 3 and 4 TRUE with no gap or flag."""
    result = indirect().owns("e-own-sl", "src", "lab", 30).derive()
    for fact in (FACT_3, FACT_4):
        derivation = result.derivations[fact]
        assert derivation.value is TRUE
        assert derivation.legal_gaps == ()
        assert "indirect_stake" not in derivation.flag_ids


def two_holders(first: tuple[Any, str], second: tuple[Any, str]) -> S1532Case:
    """src and src2, both matched, each hold one direct stake (percent, basis) in lab."""
    case = base().node("src2", "entity").match("m-src2", "src2")
    case.owns("e-own-1", "src", "lab", first[0], basis=first[1])
    return case.owns("e-own-2", "src2", "lab", second[0], basis=second[1])


def test_aggregation_is_a_legal_gap() -> None:
    """Equity 10 and 10: facts 3 and 4 UNKNOWN on the aggregation code, with its flag."""
    result = two_holders((10, "equity"), (10, "equity")).derive()
    for fact in (FACT_3, FACT_4):
        derivation = result.derivations[fact]
        assert derivation.value is UNKNOWN
        assert derivation.legal_gaps == ("stake_aggregation_not_stated",)
        assert derivation.flag_ids == ("stake_aggregation",)


@pytest.mark.parametrize(
    ("first", "second"), [((10, "equity"), (9, "equity")), ((10, "equity"), (10, "voting"))]
)
def test_no_aggregation_below_threshold_or_across_bases(first: Any, second: Any) -> None:
    """A total below the threshold, or stakes on different bases: FALSE."""
    result = two_holders(first, second).derive()
    for fact in (FACT_3, FACT_4):
        assert result.facts[fact] == Fact(value=FALSE, grade=DOCUMENTED)


def one_holder(first: tuple[Any, str], second: tuple[Any, str]) -> S1532Case:
    """src, matched, holds two direct stakes (percent, basis) in lab, on different bases."""
    case = base().owns("e-own-1", "src", "lab", first[0], basis=first[1])
    return case.owns("e-own-2", "src", "lab", second[0], basis=second[1])


def unknown_basis_gap(basis: str, holders: tuple[str, ...]) -> FactGap:
    """The fact gap for e-own-1 and e-own-2 in lab, held by holders, counted on basis."""
    return gap(
        "ownership_interests_reach_threshold_only_if",
        holders=holders,
        developer="lab",
        threshold="20",
        basis=basis,
        edges=("e-own-1", "e-own-2"),
    )


# The holders of e-own-1 and e-own-2 that each builder records.
HOLDERS = {one_holder: ("src",), two_holders: ("src", "src2")}


@pytest.mark.parametrize("holders", [one_holder, two_holders])
def test_unknown_basis_stake_counts_as_missing_fact(holders: Any) -> None:
    """(a), (b) Equity 10 and unknown 15, one or two holders: facts 3 and 4 UNKNOWN as a
    fact gap, with no legal-gap code."""
    result = holders((10, "equity"), (15, "unknown")).derive()
    for fact in (FACT_3, FACT_4):
        derivation = result.derivations[fact]
        assert (derivation.value, derivation.grade) == (UNKNOWN, None)
        assert derivation.legal_gaps == ()
        assert derivation.fact_gaps == (unknown_basis_gap("equity", HOLDERS[holders]),)
        assert derivation.flag_ids == ()


def test_unknown_basis_with_voting_stake() -> None:
    """(c) One holder, voting 10 and unknown 15: fact 4 UNKNOWN (fact gap); fact 3 FALSE."""
    result = one_holder((10, "voting"), (15, "unknown")).derive()
    derivation = result.derivations[FACT_4]
    assert derivation.value is UNKNOWN
    assert derivation.legal_gaps == ()
    assert derivation.fact_gaps == (unknown_basis_gap("voting", ("src",)),)
    assert result.facts[FACT_3] == Fact(value=FALSE, grade=DOCUMENTED)


@pytest.mark.parametrize("holders", [one_holder, two_holders])
@pytest.mark.parametrize(
    ("first", "second"),
    [((10, "equity"), (15, "voting")), ((5, "equity"), (10, "unknown"))],
)
def test_no_fact_gap_across_known_bases_or_below_threshold(
    holders: Any, first: Any, second: Any
) -> None:
    """(d) Equity 10 and voting 15, (e) equity 5 and unknown 10: facts 3 and 4 FALSE."""
    result = holders(first, second).derive()
    for fact in (FACT_3, FACT_4):
        assert result.facts[fact] == Fact(value=FALSE, grade=DOCUMENTED)


def test_legal_gap_on_one_developer_keeps_fact_gap_on_another() -> None:
    """lab (developer of m1): equity 10 + 10 from two holders (aggregation code). ven
    (developer of sw): equity 10 + unknown 15 from one holder. Fact 3 keeps both."""
    case = two_holders((10, "equity"), (10, "equity"))
    case.owns("e-own-v1", "src", "ven", 10).owns("e-own-v2", "src", "ven", 15, basis="unknown")
    derivation = case.derive().derivations[FACT_3]
    assert derivation.value is UNKNOWN
    assert derivation.legal_gaps == ("stake_aggregation_not_stated",)
    assert (
        gap(
            "ownership_interests_reach_threshold_only_if",
            holders=("src",),
            developer="ven",
            threshold="20",
            basis="equity",
            edges=("e-own-v1", "e-own-v2"),
        )
        in derivation.fact_gaps
    )


def test_direct_owners_coverage_suffices_for_owned_by_only() -> None:
    """Direct-only owners coverage of lab: fact 2 FALSE, facts 3 and 4 UNKNOWN."""
    result = with_direct(base(), "att-own-lab", "owners", "lab").derive()
    assert result.facts[FACT_2] == Fact(value=FALSE, grade=DOCUMENTED)
    assert result.facts[FACT_3].value is UNKNOWN
    assert result.facts[FACT_4].value is UNKNOWN


# ---- Funding and support -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "direct", "chain"), [("funds", FACT_5, FACT_6), ("supports", FACT_7, FACT_8)]
)
def test_backing_edges(kind: str, direct: str, chain: str) -> None:
    """A through list counts for the direct fact; one edge never makes the chain fact TRUE;
    a two-link chain makes only the chain fact TRUE."""
    case = base().node("x", "entity").edge("e-back", kind, "src", "lab", through=("x",))
    result = case.derive()
    assert result.facts[direct].value is TRUE
    assert result.facts[chain] == Fact(value=FALSE, grade=DOCUMENTED)
    case = base().node("x", "entity")
    case.edge("e-back-sx", kind, "src", "x").edge("e-back-xl", kind, "x", "lab")
    result = case.derive()
    assert result.facts[chain].value is TRUE
    assert result.derivations[chain].path == (*PATH_1, "e-back-xl", "e-back-sx")
    assert result.facts[direct] == Fact(value=FALSE, grade=DOCUMENTED)


@pytest.mark.parametrize("kind", ["funds", "supports", "owns"])
def test_edge_from_developer_to_named_source_never_counts(kind: str) -> None:
    """An edge from the developer to the matched entity makes no fact TRUE."""
    case = base()
    if kind == "owns":
        case.owns("e-back", "lab", "src", 50)
    else:
        case.edge("e-back", kind, "lab", "src")
    result = case.derive()
    assert not any(result.facts[fact].value is TRUE for fact in DERIVED)


# ---- Maximin -----------------------------------------------------------------------------


def test_limb_edge_and_match_lower_the_grade() -> None:
    """A declared limb edge, or a declared match, makes the path declared."""
    case = base().owns("e-own", "src", "lab", 5, grade=DECLARED)
    assert case.derive().facts[FACT_2] == Fact(value=TRUE, grade=DECLARED)
    case = base().drop("m-src").match("m-src", "src", grade=DECLARED)
    case.owns("e-own", "src", "lab", 5)
    assert case.derive().facts[FACT_2] == Fact(value=TRUE, grade=DECLARED)


def test_strongest_candidate_wins() -> None:
    """A declared stake in lab and a documented stake in ven: the ven path is reported."""
    case = base().owns("e-own-l", "src", "lab", 5, grade=DECLARED).owns("e-own-v", "src", "ven", 5)
    derivation = case.derive().derivations[FACT_2]
    assert derivation.grade is DOCUMENTED
    assert derivation.path == ("e-inc", "e-dev", "e-own-v")


# ---- Flags -------------------------------------------------------------------------------


def test_flag_texts() -> None:
    """Every s. 1532 flag text, character for character."""
    import downstream.facts as facts

    flags = {
        flag.id: flag.text
        for flag in (
            facts.FLAG_INDIRECT_STAKE,
            facts.FLAG_STAKE_AGGREGATION,
            facts.FLAG_FUNDED_BY_UNDEFINED,
            facts.FLAG_SUPPORTED_BY_UNDEFINED,
            facts.FLAG_FUNDING_CHAIN,
            facts.FLAG_SUPPORT_CHAIN,
        )
    }
    assert flags == FLAG_TEXTS


def test_static_flags_on_every_derivation() -> None:
    """Each fact lists its static flags in TRUE, FALSE and UNKNOWN derivations."""
    cases = (base(), _true("funded_by")[0], _true("supported_through_chain")[0], base().drop("scr"))
    for case in cases:
        result = case.derive()
        for limb in LIMBS:
            for fact in (REACH_1[limb], REACH_2[limb]):
                assert result.derivations[fact].flag_ids == STATIC_FLAGS[limb], fact


def test_spec_flags_are_static_only() -> None:
    """indirect_stake and stake_aggregation are never fact-level flags."""
    for spec in S1532_FACT_SPECS:
        assert {f.id for f in spec.flags} <= set(FLAG_TEXTS) - {
            "indirect_stake",
            "stake_aggregation",
        }


def test_situational_flags_absent_without_their_code() -> None:
    """Stake facts list no flag when FALSE, TRUE, or UNKNOWN for another reason."""
    cases = (
        base(),
        base().owns("e-own", "src", "lab", 30),
        base().drop("att-own-lab"),
        base().owns("e-own", "src", "lab", 25, basis="unknown"),
    )
    for case in cases:
        result = case.derive()
        for fact in STAKE_FACTS:
            assert result.derivations[fact].flag_ids == ()


# ---- Threshold ---------------------------------------------------------------------------


def register_row(fact: str) -> list[str]:
    """The cells of the register row for fact."""
    for line in REGISTER.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"| `{fact}` |"):
            return [cell.strip() for cell in line.strip().strip("|").split(" | ")]
    raise AssertionError(f"no register row for {fact}")


def test_threshold_constant() -> None:
    """The stake threshold, its citation and its printed words."""
    assert STAKE_THRESHOLD.value == Decimal("20")
    assert STAKE_THRESHOLD.citation == "P.L. 119-60 s. 1532(c)(2)(B), 139 Stat. 1158"
    assert STAKE_THRESHOLD.extract_heading == "P.L. 119-60 s. 1532(c)(2)"
    assert STAKE_THRESHOLD.printed == "at least a 20 percent stake"


def test_threshold_pinned_to_register_rows() -> None:
    """Each stake row's Derived from cell carries the printed words and the citation."""
    for fact in STAKE_FACTS:
        cell = register_row(fact)[3]
        assert f'"{STAKE_THRESHOLD.printed}"' in cell, fact
        assert STAKE_THRESHOLD.citation in cell, fact
        assert STAKE_THRESHOLD.extract_heading in cell, fact


def test_threshold_printed_words_in_extract() -> None:
    """The printed words appear in the notes entry's Text (whitespace runs collapsed)."""
    text = re.sub(r"\s+", " ", extract_text(STAKE_THRESHOLD.extract_heading))
    assert STAKE_THRESHOLD.printed in text


# ---- Pattern validator -------------------------------------------------------------------


@pytest.mark.parametrize("limb", ["stake_equity", "stake_any_basis"])
def test_stake_limb_needs_threshold(limb: str) -> None:
    """A stake limb without a threshold is refused."""
    with pytest.raises(ValidationError):
        DeveloperLimb(reach="is_or_incorporates", limb=limb, threshold=None)


@pytest.mark.parametrize("limb", [limb for limb in LIMBS if not limb.startswith("stake")])
def test_other_limb_refuses_threshold(limb: str) -> None:
    """Any other limb with a threshold is refused."""
    with pytest.raises(ValidationError):
        DeveloperLimb(reach="incorporates_derived", limb=limb, threshold=Decimal("1"))


# ---- Tables and register -----------------------------------------------------------------


def test_s1532_table_order_and_labels() -> None:
    """S1532_FACT_SPECS is exactly the 18 facts and labels, in order."""
    assert tuple((s.fact, s.memo_label) for s in S1532_FACT_SPECS) == EXPECTED_TABLE
    assert all(isinstance(s.pattern, Supplied) for s in S1532_FACT_SPECS[16:])
    assert not any(isinstance(s.pattern, Supplied) for s in S1532_FACT_SPECS[:16])


def test_fact_tables_keys() -> None:
    """With no test fixture active, FACT_TABLES has exactly the four production keys."""
    assert set(FACT_TABLES) == {
        ("US-DHS", "entity"),
        ("US-NDAA-1532", "entity"),
        ("US-DOW", "entity"),
        ("US-DOW", "asset"),
    }
    assert FACT_TABLES[("US-DHS", "entity")] is FACT_SPECS
    assert FACT_TABLES[("US-NDAA-1532", "entity")] is S1532_FACT_SPECS
    assert FACT_TABLES[("US-DOW", "entity")] is DOW_ENTITY_FACT_SPECS
    assert FACT_TABLES[("US-DOW", "asset")] is DOW_ASSET_FACT_SPECS
    head = len(FACT_SPECS) + len(S1532_FACT_SPECS)
    assert ALL_FACT_SPECS[:head] == FACT_SPECS + S1532_FACT_SPECS


def test_supplied_facts_union() -> None:
    """SUPPLIED_FACTS is the union of every table's supplied entries."""
    expected = {s.fact for s in ALL_FACT_SPECS if isinstance(s.pattern, Supplied)}
    assert SUPPLIED_FACTS == frozenset(expected)
    assert set(CONTEXT) <= SUPPLIED_FACTS


def test_all_tables_equal_register() -> None:
    """All tables' software. and context. facts equal the register's; labels equal."""
    table = {s.fact for s in ALL_FACT_SPECS}
    assert {f for f in table if f.startswith("software.")} == register_facts("software.")
    assert {f for f in table if f.startswith("context.")} == register_facts("context.")
    labels = register_memo_labels("software.") | register_memo_labels("context.")
    for spec in S1532_FACT_SPECS:
        assert spec.memo_label == labels[spec.fact], spec.fact


def test_every_s1532_fact_is_emitted() -> None:
    """An s. 1532 record gets every s. 1532 fact and no DHS fact."""
    result = base().derive()
    assert set(result.facts) == set(result.derivations) == {s.fact for s in S1532_FACT_SPECS}


def test_no_source_name_in_table() -> None:
    """No s. 1532 memo label or flag text contains a search term of the s. 1532 records."""
    terms = [t for r in (C2A, C2B) for t in real_records()[r].search_terms]
    texts = [s.memo_label for s in S1532_FACT_SPECS] + list(FLAG_TEXTS.values())
    assert not any(term in text.lower() for term in terms for text in texts)


# ---- Refusals ----------------------------------------------------------------------------


def test_record_without_table_is_refused() -> None:
    """A record whose (regime, listed_kind) has no table is refused, naming all three."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    records = real_records()
    matches = load_matches(EXAMPLE / "matches.yaml", graph, list(records.values()))
    setting = load_setting_file(
        EXAMPLE / "setting-agency-it.yaml", graph, RECORDS_TODAY, SUPPLIED_FACTS
    )
    asset_c2b = records[C2B].model_copy(update={"listed_kind": "asset"})
    with pytest.raises(FactsError) as excinfo:
        derive_facts(graph, "product-x", matches, asset_c2b, setting)
    assert excinfo.value.problems == (
        f"record {C2B} (regime US-NDAA-1532, listed_kind asset) has no fact table",
    )


def test_c2a_record_reads_only_its_own_matches() -> None:
    """The c2b match does not count for the c2a record: no match, no screening, UNKNOWN."""
    result = _true("owned_by")[0].derive(record_id=C2A)
    assert result.facts[FACT_2].value is UNKNOWN

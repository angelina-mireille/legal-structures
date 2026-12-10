"""Tests for the DoW fact tables (DS4b-mapping-2): AFFILIATE_LINEAGE and ASSET_WALK, match
bases, asset matches, screening bases, situational flags, roles and the setting check.

Small synthetic graphs, built with the Case builder of tests/test_facts.py, against the three
real DoW excluded-source records (loaded with RECORDS_TODAY). The base graph makes every
derived DoW fact FALSE; each case adds or removes one thing. No legal result is computed.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
from fixed_dates import RECORDS_TODAY
from test_facts import Case, evidence, gap, register_facts, register_memo_labels
from test_s1532_facts import EXAMPLE, LIMBS, _true, real_records
from test_s1532_facts import base as s1532_base

import downstream.facts as facts
import downstream.roles as roles
from core.evaluator import Fact, TriValue
from core.graph import Evidence, EvidenceGrade, load_graph
from downstream.excluded_sources import load_matches
from downstream.facts import SUPPLIED_FACTS, FactsError, FactSet, derive_facts
from downstream.settings import LoadedSetting, SettingFact, load_setting_file

NAMED = "us-dow-fascsa-named-source"
LISTED = "us-dow-fascsa-listed-affiliates"
ASSETS = "us-dow-fascsa-listed-models-apps"
DHS = "us-dhs-2026-01-named-source"
C2A = "us-pl-119-60-s1532-c2a"
C2B = "us-pl-119-60-s1532-c2b"
PRINTED = {NAMED: "record_name", LISTED: "affiliate_01"}
ALL_BASES = {
    NAMED: ("printed_name", "successor", "documented_affiliate", "documented_alias"),
    LISTED: ("printed_name", "successor", "documented_alias"),
    ASSETS: ("declared_name", "published_hash"),
}
SCREENING_ID = {NAMED: "scr-named", LISTED: "scr-listed", ASSETS: "scr-assets"}

DECLARED = EvidenceGrade.DECLARED
DOCUMENTED = EvidenceGrade.DOCUMENTED
TRUE, FALSE, UNKNOWN = TriValue.TRUE, TriValue.FALSE, TriValue.UNKNOWN

# ---- The tables, as the brief fixes them --------------------------------------------------

E1 = "software.incorporates_model_developed_or_provided_by_named_source"
E2 = "software.incorporates_model_derived_from_model_developed_or_provided_by_named_source"
E3 = "software.incorporates_model_developed_or_provided_by_control_affiliate_of_named_source"
E4 = (
    "software.incorporates_model_derived_from_model_developed_or_provided_by_control_affiliate"
    "_of_named_source"
)
A1 = "software.is_or_incorporates_listed_model_or_application"
A2 = "software.incorporates_model_derived_from_listed_model"
ENTITY_DERIVED = (E1, E2, E3, E4)
ASSET_DERIVED = (A1, A2)
SETTING_ROWS = (
    ("context.dow_system", "For a DoW system (the record's term)"),
    (
        "context.civilian_nss",
        "For a national security system of a federal civilian executive branch agency",
    ),
    ("context.sci_system", "A sensitive compartmented information (SCI) system"),
    (
        "context.federal_contract_performance",
        "Provided or used in the performance of a federal contract, as prime contractor or"
        " subcontractor at any tier",
    ),
)
CONTEXT = tuple(fact for fact, _ in SETTING_ROWS)
ENTITY_TABLE = (
    (E1, "Incorporates a model developed or provided by {matched}"),
    (E2, "Incorporates a model derived from a model developed or provided by {matched}"),
    (
        E3,
        "Incorporates a model developed or provided by an entity linked to the named source by"
        " a chain of control",
    ),
    (
        E4,
        "Incorporates a model derived from a model developed or provided by an entity linked to"
        " the named source by a chain of control",
    ),
    *SETTING_ROWS,
)
ASSET_TABLE = (
    (A1, "Is or incorporates a listed model or application"),
    (A2, "Incorporates a model derived from a listed model"),
    *SETTING_ROWS,
)
STATIC_FLAGS = {
    E1: ("otherwise_provided",),
    E2: ("otherwise_provided",),
    E3: ("otherwise_provided", "ownership_not_control"),
    E4: ("otherwise_provided", "ownership_not_control"),
    A1: (),
    A2: (),
    **{fact: () for fact in CONTEXT},
}

# The brief's flag texts (2.10), copied character for character.
DOW_FLAG_TEXTS = {
    "otherwise_provided": (
        'The record covers models "developed or otherwise provided by" the named source and'
        ' does not define "otherwise provided". v0 treats a model or application recorded as'
        " provided by {matched} as within the term and expresses no view on whether other forms"
        " of provision fall within it."
    ),
    "ownership_not_control": (
        'The record states no test for a "subordinate, subsidiary, or affiliated" entity. Under'
        " the broad interpretation, v0 links an entity to [the named source] only through"
        " recorded control, does not treat ownership of any size as control, and expresses no"
        " view on whether ownership alone brings an entity within the definition. v0 reports"
        " routes to [the named source] through ownership that no fact found true explains. The"
        " report is not exhaustive."
    ),
    "successor_match": (
        'The record extends to "any successor entity" and does not define the term. This fact'
        " rests on an entity recorded as a successor of {matched} on the evidence cited in the"
        " match, not on a name the record prints. v0 does not assess that evidence and"
        " expresses no view on succession."
    ),
    "documented_affiliate_match": (
        "This fact rests on an entity recorded, on the evidence cited in the match, as a"
        " subordinate, subsidiary or affiliated entity of the named source; the record does not"
        " list that entity. v0 does not assess that evidence and expresses no view on"
        " affiliation."
    ),
    "documented_alias_match": (
        'The record refers to entities "doing business under various names". This fact rests'
        " on a name that the record does not print, recorded as used by {matched} on the"
        " evidence cited in the match. v0 does not assess that evidence and expresses no view"
        " on whether that name is so used."
    ),
    "listed_asset_match": (
        "This fact rests on a model or application matched to an entry in the record's list,"
        " on the basis cited in the match (a declared name or a hash stated by the publisher)."
        " The list is non-exhaustive. v0 does not assess the match evidence beyond its recorded"
        " grade."
    ),
}
FLAG_CONSTANTS = {
    "otherwise_provided": "FLAG_OTHERWISE_PROVIDED",
    "ownership_not_control": "FLAG_OWNERSHIP_NOT_CONTROL",
    "successor_match": "FLAG_SUCCESSOR_MATCH",
    "documented_affiliate_match": "FLAG_DOCUMENTED_AFFILIATE_MATCH",
    "documented_alias_match": "FLAG_DOCUMENTED_ALIAS_MATCH",
    "listed_asset_match": "FLAG_LISTED_ASSET_MATCH",
}
BASIS_FLAG = {
    "printed_name": (),
    "successor": ("successor_match",),
    "documented_affiliate": ("documented_affiliate_match",),
    "documented_alias": ("documented_alias_match",),
}


# ---- Builders ------------------------------------------------------------------------------


class DowCase(Case):
    """The test_facts Case, with match bases, asset matches and screening bases, run
    against a real DoW record."""

    def __init__(self) -> None:
        super().__init__()
        self.asset_matches: list[dict[str, Any]] = []

    def match(  # type: ignore[override]
        self,
        match_id: str,
        entity: str,
        grade: EvidenceGrade = DOCUMENTED,
        record: str = NAMED,
        basis: str = "printed_name",
    ) -> DowCase:
        """Add a match of entity to an entity record, on basis (a note when not printed)."""
        item: dict[str, Any] = {
            "id": match_id,
            "entity": entity,
            "excluded_source": record,
            "printed_names": [PRINTED[record]],
            "basis": basis,
            "evidence": evidence(grade),
        }
        if basis != "printed_name":
            item["note"] = f"synthetic: evidence for {basis}"
        self.matches.append(item)
        return self

    def asset_match(
        self,
        match_id: str,
        node: str,
        basis: str = "declared_name",
        grade: EvidenceGrade = DOCUMENTED,
    ) -> DowCase:
        """Add an asset match of a model or software node to the listed-models record."""
        self.asset_matches.append(
            {
                "id": match_id,
                "node": node,
                "excluded_source": ASSETS,
                "printed_names": ["listed_01"],
                "basis": basis,
                "note": "synthetic: the model card declares the listed name",
                "evidence": evidence(grade),
            }
        )
        return self

    def screening(  # type: ignore[override]
        self,
        screening_id: str,
        grade: EvidenceGrade = DOCUMENTED,
        record: str = NAMED,
        bases: tuple[str, ...] | None = None,
    ) -> DowCase:
        """Add a screening of record; bases defaults to every basis the record can use."""
        self.screenings.append(
            {
                "id": screening_id,
                "excluded_source": record,
                "bases_checked": list(ALL_BASES[record] if bases is None else bases),
                "evidence": evidence(grade),
            }
        )
        return self

    def drop(self, item_id: str) -> DowCase:  # type: ignore[override]
        """Remove the item with this id, asset matches included."""
        super().drop(item_id)
        self.asset_matches[:] = [item for item in self.asset_matches if item["id"] != item_id]
        return self

    def match_file(self):  # type: ignore[no-untyped-def]
        """The built MatchFile, with asset matches."""
        from downstream.excluded_sources import MatchFile

        return MatchFile.model_validate(
            {
                "graph_id": self.match_graph_id,
                "matches": self.matches,
                "asset_matches": self.asset_matches,
                "screenings": self.screenings,
            }
        )

    def set_fact(self, fact: str, value: bool, grade: EvidenceGrade = DECLARED) -> DowCase:
        """Put a supplied fact in the setting."""
        self.setting_facts[fact] = SettingFact(
            fact=Fact(value=TRUE if value else FALSE, grade=grade),
            evidence=Evidence.model_validate(evidence(grade)),
        )
        return self

    def derive(  # type: ignore[override]
        self, subject: str = "sw", record_id: str = NAMED, omit: frozenset[str] = frozenset()
    ) -> FactSet:
        """Run derive_facts on this case against a real record."""
        return derive_facts(
            self.graph(),
            subject,
            self.match_file(),
            real_records()[record_id],
            self.setting(),
            omit=omit,
        )


def base() -> DowCase:
    """Every derived DoW fact FALSE at documented.

    sw incorporates m1; m1 is derived from m0; lab developed and provides m1 and m0. src is
    matched to the named-source record on its printed name. Upstream lineage, developers and
    providers attestations on sw, upstream controllers attestations on lab and src, and a
    screening of each DoW record on every basis it can use.
    """
    case = DowCase()
    for node, kind in (
        ("sw", "software"),
        ("m1", "model"),
        ("m0", "model"),
        ("lab", "entity"),
        ("src", "entity"),
    ):
        case.node(node, kind)
    case.edge("e-inc", "incorporates", "sw", "m1")
    case.edge("e-der", "derived_from", "m1", "m0")
    for model in ("m1", "m0"):
        case.edge(f"e-dev-{model}", "developed_by", model, "lab")
        case.edge(f"e-prov-{model}", "provided_by", model, "lab")
    case.att("att-lin", "lineage", "sw").att("att-dev", "developers", "sw")
    case.att("att-prov", "providers", "sw")
    case.att("att-ctl-lab", "controllers", "lab").att("att-ctl-src", "controllers", "src")
    case.match("m-src", "src")
    for record, screening_id in SCREENING_ID.items():
        case.screening(screening_id, record=record)
    return case


def named_model(case: DowCase, party: str = "developed_by", entity: str = "src") -> DowCase:
    """sw incorporates m2, which has a party edge to entity."""
    case.node("m2", "model").edge("e-inc-m2", "incorporates", "sw", "m2")
    edge_id = "e-dev-m2" if party == "developed_by" else "e-prov-m2"
    return case.edge(edge_id, party, "m2", entity)  # type: ignore[return-value]


def with_direct(case: DowCase, att_id: str, scope: str, subject: str) -> DowCase:
    """Replace an attestation by a direct one on the same scope and subject."""
    return case.drop(att_id).att(att_id, scope, subject, coverage="direct")  # type: ignore[return-value]


def rebase(case: DowCase, match_id: str, entity: str, basis: str) -> DowCase:
    """Replace a match by one on another basis."""
    return case.drop(match_id).match(match_id, entity, basis=basis)


# ---- 1. TRUE, FALSE and UNKNOWN for E1-E4, A1 and A2 ---------------------------------------


def _true_e1() -> DowCase:
    return named_model(base())


def _true_e2() -> DowCase:
    case = base().node("m3", "model")
    return case.edge("e-der-m3", "derived_from", "m1", "m3").edge(  # type: ignore[return-value]
        "e-dev-m3", "developed_by", "m3", "src"
    )


def _true_e3() -> DowCase:
    return base().edge("e-ctl", "controls", "src", "lab")  # type: ignore[return-value]


def _true_a1() -> DowCase:
    return base().asset_match("a-m1", "m1")


def _true_a2() -> DowCase:
    return base().asset_match("a-m0", "m0")


TRUE_CASES = {
    E1: (_true_e1, NAMED, ("e-inc-m2", "e-dev-m2"), "m-src", "printed_name"),
    E2: (_true_e2, NAMED, ("e-inc", "e-der-m3", "e-dev-m3"), "m-src", "printed_name"),
    E3: (_true_e3, NAMED, ("e-inc", "e-dev-m1", "e-ctl"), "m-src", "printed_name"),
    E4: (_true_e3, NAMED, ("e-inc", "e-der", "e-dev-m0", "e-ctl"), "m-src", "printed_name"),
    A1: (_true_a1, ASSETS, ("e-inc",), "a-m1", "declared_name"),
    A2: (_true_a2, ASSETS, ("e-inc", "e-der"), "a-m0", "declared_name"),
}


@pytest.mark.parametrize("fact", list(TRUE_CASES))
def test_true_case(fact: str) -> None:
    """Each derived fact: one path gives TRUE with its path, match, basis and grade."""
    build, record, path, match_id, basis = TRUE_CASES[fact]
    derivation = build().derive(record_id=record).derivations[fact]
    assert (derivation.value, derivation.grade) == (TRUE, DOCUMENTED)
    assert derivation.path == path
    assert derivation.path_length == len(path)
    assert derivation.match_id == match_id
    assert derivation.match_basis == basis


@pytest.mark.parametrize(
    ("fact", "record"), [(f, NAMED) for f in ENTITY_DERIVED] + [(f, ASSETS) for f in ASSET_DERIVED]
)
def test_false_case(fact: str, record: str) -> None:
    """Each derived fact: no path and full completeness evidence gives FALSE."""
    derivation = base().derive(record_id=record).derivations[fact]
    assert (derivation.value, derivation.grade) == (FALSE, DOCUMENTED)
    assert derivation.path == () and derivation.match_id is None
    assert derivation.match_basis is None
    assert derivation.fact_gaps == ()
    assert SCREENING_ID[record] in derivation.evidence_ids


def test_false_evidence_ids() -> None:
    """FALSE lists what it used: E1 lineage, developers, providers; E3 also controllers;
    A1 lineage only."""
    named = base().derive().derivations
    assert named[E1].evidence_ids == ("att-dev", "att-lin", "att-prov", "scr-named")
    assert named[E3].evidence_ids == (
        "att-ctl-lab",
        "att-ctl-src",
        "att-dev",
        "att-lin",
        "att-prov",
        "scr-named",
    )
    assets = base().derive(record_id=ASSETS).derivations
    assert assets[A1].evidence_ids == ("att-lin", "scr-assets")


UNKNOWN_CASES = {
    E1: (
        lambda: base().drop("att-prov"),
        NAMED,
        (gap("not_attested", node="m1", scope="providers"),),
    ),
    E2: (
        lambda: base().drop("scr-named"),
        NAMED,
        (gap("no_screening", record_id=NAMED),),
    ),
    E3: (
        lambda: base().drop("att-ctl-lab"),
        NAMED,
        (gap("not_attested", node="lab", scope="controllers"),),
    ),
    E4: (
        lambda: base().drop("att-ctl-src"),
        NAMED,
        (gap("not_attested", node="src", scope="controllers"),),
    ),
    A1: (
        lambda: base().drop("att-lin"),
        ASSETS,
        (
            gap("not_attested", node="m1", scope="lineage"),
            gap("not_attested", node="sw", scope="lineage"),
        ),
    ),
    A2: (
        lambda: base().drop("scr-assets"),
        ASSETS,
        (gap("no_screening", record_id=ASSETS),),
    ),
}


@pytest.mark.parametrize("fact", list(UNKNOWN_CASES))
def test_unknown_case(fact: str) -> None:
    """Each derived fact: one missing completeness piece gives UNKNOWN with its fact gaps."""
    build, record, fact_gaps = UNKNOWN_CASES[fact]
    derivation = build().derive(record_id=record).derivations[fact]
    assert (derivation.value, derivation.grade) == (UNKNOWN, None)
    assert derivation.fact_gaps == fact_gaps
    assert derivation.path == () and derivation.evidence_ids == ()
    assert derivation.match_basis is None


# ---- 2. E1 ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("party", "edge"), [("developed_by", "e-dev-m2"), ("provided_by", "e-prov-m2")]
)
def test_e1_on_each_party(party: str, edge: str) -> None:
    """E1 is TRUE on a developed_by edge and, separately, on a provided_by edge."""
    derivation = named_model(base(), party).derive().derivations[E1]
    assert derivation.value is TRUE
    assert derivation.path == ("e-inc-m2", edge)


def test_e1_through_nested_software() -> None:
    """sw incorporates lib, lib incorporates m2, m2 developed by src: E1 TRUE."""
    case = base().node("lib", "software").node("m2", "model")
    case.edge("e-inc-lib", "incorporates", "sw", "lib").edge(
        "e-lib-m2", "incorporates", "lib", "m2"
    )
    case.edge("e-dev-m2", "developed_by", "m2", "src")
    derivation = case.derive().derivations[E1]
    assert derivation.value is TRUE
    assert derivation.path == ("e-inc-lib", "e-lib-m2", "e-dev-m2")


@pytest.mark.parametrize("kind", ["distilled_from", "trained_on_output_of", "developed_with_tool"])
def test_other_lineage_from_named_model_is_not_e1_or_e2(kind: str) -> None:
    """m1 distilled from, trained on outputs of, or developed with m2 (developed by src):
    neither E1 nor E2 is TRUE; both are FALSE with full coverage."""
    case = base().node("m2", "model").edge("e-lin", kind, "m1", "m2")
    case.edge("e-dev-m2", "developed_by", "m2", "src")
    result = case.derive()
    for fact in (E1, E2):
        assert result.facts[fact] == Fact(value=FALSE, grade=DOCUMENTED), fact


# ---- 3. E2 ---------------------------------------------------------------------------------


def test_e2_needs_a_derived_from_step() -> None:
    """A directly incorporated named-source model: E1 TRUE, E2 FALSE."""
    result = _true_e1().derive()
    assert result.facts[E1].value is TRUE
    assert result.facts[E2] == Fact(value=FALSE, grade=DOCUMENTED)


def test_e2_two_step_derived_chain() -> None:
    """m1 derived from m0, m0 derived from m3, m3 developed by src: E2 TRUE."""
    case = base().node("m3", "model")
    case.edge("e-der-03", "derived_from", "m0", "m3").edge("e-dev-m3", "developed_by", "m3", "src")
    derivation = case.derive().derivations[E2]
    assert derivation.value is TRUE
    assert derivation.path == ("e-inc", "e-der", "e-der-03", "e-dev-m3")


# ---- 4. E3 and E4 --------------------------------------------------------------------------


def _shape(shape: str) -> tuple[DowCase, tuple[str, ...]]:
    """A control link between lab and src: the case and the controls edges, walk order."""
    case = base()
    if shape == "src_controls_lab":
        return case.edge("e-ctl", "controls", "src", "lab"), ("e-ctl",)  # type: ignore[return-value]
    if shape == "lab_controls_src":
        return case.edge("e-ctl", "controls", "lab", "src"), ("e-ctl",)  # type: ignore[return-value]
    case.node("x", "entity")
    case.edge("e-ctl-xl", "controls", "x", "lab").edge("e-ctl-xs", "controls", "x", "src")
    return case, ("e-ctl-xl", "e-ctl-xs")


@pytest.mark.parametrize("shape", ["src_controls_lab", "lab_controls_src", "common_controller"])
def test_e3_e4_control_shapes(shape: str) -> None:
    """Each of the three control shapes makes E3 and E4 TRUE; E1 and E2 stay FALSE."""
    case, controls = _shape(shape)
    result = case.derive()
    assert result.derivations[E3].path == ("e-inc", "e-dev-m1", *controls)
    assert result.derivations[E4].path == ("e-inc", "e-der", "e-dev-m0", *controls)
    for fact in (E3, E4):
        assert result.derivations[fact].value is TRUE
        assert result.derivations[fact].match_id == "m-src"
    assert result.facts[E1] == Fact(value=FALSE, grade=DOCUMENTED)


def test_owns_edge_never_makes_e3_true() -> None:
    """src owns 60 percent of lab: E3 and E4 FALSE (ownership is not control)."""
    case = base().edge("e-own", "owns", "src", "lab")
    case.edges[-1].update({"percent": 60, "basis": "voting"})
    result = case.derive()
    for fact in (E3, E4):
        assert result.facts[fact] == Fact(value=FALSE, grade=DOCUMENTED), fact


def test_v_in_s_is_never_a_candidate() -> None:
    """lab matched on its printed name and controlled by src: E1 TRUE, E3 FALSE."""
    case = base().match("m-lab", "lab").edge("e-ctl", "controls", "src", "lab")
    result = case.derive()
    assert result.facts[E1].value is TRUE
    assert result.facts[E3] == Fact(value=FALSE, grade=DOCUMENTED)


def test_anchor_documented_affiliate_developer() -> None:
    """(a) lab matched as a documented affiliate, controlled by src: E1 TRUE on that match;
    E3 FALSE with full coverage."""
    case = base().match("m-lab", "lab", basis="documented_affiliate")
    result = case.edge("e-ctl", "controls", "src", "lab").derive()
    assert result.derivations[E1].match_id == "m-lab"
    assert result.derivations[E1].match_basis == "documented_affiliate"
    assert result.facts[E3] == Fact(value=FALSE, grade=DOCUMENTED)


def test_anchor_successor_only_match_does_not_anchor() -> None:
    """(b) src matched only as a successor, controlling lab: E3 not TRUE; FALSE with full
    coverage."""
    case = rebase(base(), "m-src", "src", "successor").edge("e-ctl", "controls", "src", "lab")
    result = case.derive()
    assert result.facts[E3] == Fact(value=FALSE, grade=DOCUMENTED)
    assert result.facts[E4] == Fact(value=FALSE, grade=DOCUMENTED)


def test_anchor_documented_alias_anchors() -> None:
    """(c) src matched on a documented alias, controlling lab: E3 TRUE on that match."""
    case = rebase(base(), "m-src", "src", "documented_alias").edge(
        "e-ctl", "controls", "src", "lab"
    )
    derivation = case.derive().derivations[E3]
    assert derivation.value is TRUE
    assert derivation.match_basis == "documented_alias"


def test_every_v_needs_controllers_coverage() -> None:
    """A second end model developed by lab2, with no controllers coverage and on no TRUE
    path, makes E3 UNKNOWN."""
    case = named_model(base(), entity="lab2")
    case.node("lab2", "entity")
    derivation = case.derive().derivations[E3]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (gap("not_attested", node="lab2", scope="controllers"),)


def test_e4_needs_coverage_of_v_on_a_non_ending_model() -> None:
    """m1 (which cannot end an E4 walk) also developed by lab2, uncovered: E4 UNKNOWN."""
    case = base().node("lab2", "entity").edge("e-dev-m1-lab2", "developed_by", "m1", "lab2")
    derivation = case.derive().derivations[E4]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (gap("not_attested", node="lab2", scope="controllers"),)


# ---- 5. A1 and A2 --------------------------------------------------------------------------


def test_a1_subject_itself() -> None:
    """The subject itself has the asset match: A1 TRUE on an empty path."""
    derivation = base().asset_match("a-sw", "sw").derive(record_id=ASSETS).derivations[A1]
    assert derivation.value is TRUE
    assert (derivation.path, derivation.path_length) == ((), 0)
    assert derivation.match_id == "a-sw"


def test_a1_through_incorporated_software() -> None:
    """sw incorporates lib, lib incorporates m2 (asset-matched): A1 TRUE."""
    case = base().node("lib", "software").node("m2", "model")
    case.edge("e-inc-lib", "incorporates", "sw", "lib").edge(
        "e-lib-m2", "incorporates", "lib", "m2"
    )
    derivation = case.asset_match("a-m2", "m2").derive(record_id=ASSETS).derivations[A1]
    assert derivation.value is TRUE
    assert derivation.path == ("e-inc-lib", "e-lib-m2")


def test_a2_needs_a_derived_from_step() -> None:
    """m1 asset-matched: A1 TRUE, A2 FALSE. m0 asset-matched: A2 TRUE, A1 FALSE."""
    result = _true_a1().derive(record_id=ASSETS)
    assert result.facts[A1].value is TRUE
    assert result.facts[A2] == Fact(value=FALSE, grade=DOCUMENTED)
    result = _true_a2().derive(record_id=ASSETS)
    assert result.facts[A2].value is TRUE
    assert result.facts[A1] == Fact(value=FALSE, grade=DOCUMENTED)


def test_entity_run_ignores_asset_matches_and_asset_run_ignores_matches() -> None:
    """An asset match does not count for the named-source record, and an entity match does
    not count for the listed-models record."""
    result = base().asset_match("a-m1", "m1").derive()
    assert all(result.facts[f] == Fact(value=FALSE, grade=DOCUMENTED) for f in ENTITY_DERIVED)
    assert result.unassessed_paths == ()
    result = _true_e1().derive(record_id=ASSETS)
    assert all(result.facts[f] == Fact(value=FALSE, grade=DOCUMENTED) for f in ASSET_DERIVED)
    assert result.unassessed_paths == ()


# ---- 6. Fail-open checks -------------------------------------------------------------------

MISSING_BASIS = [
    (record, basis)
    for record in (NAMED, LISTED)
    for basis in ALL_BASES[record]
    if basis != "printed_name"
]


@pytest.mark.parametrize(("record", "basis"), MISSING_BASIS)
def test_entity_screening_missing_a_declared_basis(record: str, basis: str) -> None:
    """A screening that did not check one declared basis gives UNKNOWN, never FALSE."""
    screening_id = SCREENING_ID[record]
    bases = tuple(b for b in ALL_BASES[record] if b != basis)
    case = base().drop(screening_id).screening(screening_id, record=record, bases=bases)
    derivation = case.derive(record_id=record).derivations[E1]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (
        gap("screening_basis_not_checked", screening_id=screening_id, basis=basis),
    )


def test_entity_screening_without_printed_name() -> None:
    """A non-empty bases_checked without printed_name: UNKNOWN, naming printed_name."""
    bases = ("successor", "documented_affiliate", "documented_alias")
    case = base().drop("scr-named").screening("scr-named", bases=bases)
    derivation = case.derive().derivations[E1]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (
        gap("screening_basis_not_checked", screening_id="scr-named", basis="printed_name"),
    )


@pytest.mark.parametrize(
    ("checked", "missing"),
    [("declared_name", "published_hash"), ("published_hash", "declared_name")],
)
def test_asset_screening_missing_a_basis(checked: str, missing: str) -> None:
    """An asset screening on one basis only gives UNKNOWN for A1 and A2."""
    case = base().drop("scr-assets").screening("scr-assets", record=ASSETS, bases=(checked,))
    result = case.derive(record_id=ASSETS)
    for fact in ASSET_DERIVED:
        assert result.derivations[fact].value is UNKNOWN
        assert result.derivations[fact].fact_gaps == (
            gap("screening_basis_not_checked", screening_id="scr-assets", basis=missing),
        )


def test_end_model_with_developers_but_no_providers_coverage() -> None:
    """Developers coverage without providers coverage of an end model: E1 UNKNOWN."""
    derivation = base().drop("att-prov").derive().derivations[E1]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (gap("not_attested", node="m1", scope="providers"),)


def test_model_in_derived_chain_without_party_coverage() -> None:
    """Developers and providers coverage reaches m1 but not m0: E2 UNKNOWN; E1 FALSE."""
    case = with_direct(base(), "att-dev", "developers", "sw")
    case = with_direct(case, "att-prov", "providers", "sw")
    case.att("att-dev-m1", "developers", "m1", coverage="direct")
    case.att("att-prov-m1", "providers", "m1", coverage="direct")
    result = case.derive()
    assert result.derivations[E2].value is UNKNOWN
    assert result.derivations[E2].fact_gaps == (
        gap("not_attested", node="m0", scope="developers"),
        gap("not_attested", node="m0", scope="providers"),
    )
    assert result.facts[E1] == Fact(value=FALSE, grade=DOCUMENTED)


def test_missing_controllers_on_member_of_c_v() -> None:
    """x controls lab and lab's controllers coverage is direct: E3 UNKNOWN on x."""
    case = with_direct(base(), "att-ctl-lab", "controllers", "lab").node("x", "entity")
    case.edge("e-ctl-xl", "controls", "x", "lab")
    derivation = case.derive().derivations[E3]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (gap("not_attested", node="x", scope="controllers"),)


def test_missing_controllers_on_member_of_c_anchor() -> None:
    """y controls src and src's controllers coverage is direct: E3 UNKNOWN on y."""
    case = with_direct(base(), "att-ctl-src", "controllers", "src").node("y", "entity")
    case.edge("e-ctl-ys", "controls", "y", "src")
    derivation = case.derive().derivations[E3]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (gap("not_attested", node="y", scope="controllers"),)


def test_no_anchor_with_complete_coverage_is_false() -> None:
    """No match at all (so no anchor) and complete coverage: E3 and E4 FALSE."""
    result = base().drop("m-src").derive()
    for fact in (E3, E4):
        assert result.facts[fact] == Fact(value=FALSE, grade=DOCUMENTED), fact


@pytest.mark.parametrize("record", [NAMED, LISTED, ASSETS])
def test_no_screening(record: str) -> None:
    """No screening of the record: every derived fact UNKNOWN."""
    result = base().drop(SCREENING_ID[record]).derive(record_id=record)
    derived = ASSET_DERIVED if record == ASSETS else (E1, E2)
    for fact in derived:
        assert result.derivations[fact].value is UNKNOWN
        assert result.derivations[fact].fact_gaps == (gap("no_screening", record_id=record),)


# ---- 7. Situational flags ------------------------------------------------------------------


@pytest.mark.parametrize("basis", list(BASIS_FLAG))
def test_basis_flag_on_true(basis: str) -> None:
    """E1 TRUE on a match of each basis lists that basis's flag after the static flag."""
    case = rebase(_true_e1(), "m-src", "src", basis)
    derivation = case.derive().derivations[E1]
    assert derivation.match_basis == basis
    assert derivation.flag_ids == ("otherwise_provided", *BASIS_FLAG[basis])


@pytest.mark.parametrize("basis", ["successor", "documented_affiliate", "documented_alias"])
def test_no_basis_flag_on_false_or_unknown(basis: str) -> None:
    """A non-printed match on the graph lists no basis flag on FALSE or UNKNOWN."""
    case = rebase(base(), "m-src", "src", basis)
    for result in (case.derive(), case.drop("att-prov").derive()):
        for fact in ENTITY_DERIVED:
            assert result.derivations[fact].value is not TRUE
            assert result.derivations[fact].flag_ids == STATIC_FLAGS[fact], fact


def test_listed_asset_match_on_true_asset_facts_only() -> None:
    """A1 TRUE lists listed_asset_match; A2 FALSE and an UNKNOWN A1 do not."""
    result = _true_a1().derive(record_id=ASSETS)
    assert result.derivations[A1].flag_ids == ("listed_asset_match",)
    assert result.derivations[A2].flag_ids == ()
    unknown = _true_a1().drop("a-m1").drop("att-lin").derive(record_id=ASSETS)
    assert unknown.derivations[A1].flag_ids == ()


def test_printed_name_tie_break() -> None:
    """At equal grade a longer printed-name path is reported over a shorter successor path,
    and no basis flag is listed."""
    case = (
        named_model(base(), entity="suc")
        .node("suc", "entity")
        .match("m-suc", "suc", basis="successor")
    )
    case.node("lib", "software").node("m3", "model")
    case.edge("e-inc-lib", "incorporates", "sw", "lib").edge(
        "e-lib-m3", "incorporates", "lib", "m3"
    )
    case.edge("e-dev-m3", "developed_by", "m3", "src")
    derivation = case.derive().derivations[E1]
    assert derivation.path == ("e-inc-lib", "e-lib-m3", "e-dev-m3")
    assert derivation.match_basis == "printed_name"
    assert derivation.flag_ids == ("otherwise_provided",)


# ---- 8. Static flags -----------------------------------------------------------------------


def test_static_flags_on_every_derivation() -> None:
    """Each fact lists its static flags on TRUE (printed-name), FALSE and UNKNOWN."""
    for case in (base(), _true_e1(), _true_e3(), base().drop("scr-named")):
        result = case.derive()
        for spec_fact in (*ENTITY_DERIVED, *CONTEXT):
            assert result.derivations[spec_fact].flag_ids == STATIC_FLAGS[spec_fact], spec_fact
    for case in (base(), base().drop("scr-assets")):
        result = case.derive(record_id=ASSETS)
        for spec_fact in (*ASSET_DERIVED, *CONTEXT):
            assert result.derivations[spec_fact].flag_ids == STATIC_FLAGS[spec_fact], spec_fact


def test_situational_flags_never_in_specs() -> None:
    """No FactSpec carries a situational flag."""
    situational = {
        "successor_match",
        "documented_affiliate_match",
        "documented_alias_match",
        "listed_asset_match",
    }
    for spec in facts.ALL_FACT_SPECS:
        assert not {flag.id for flag in spec.flags} & situational, spec.fact


# ---- 9. Setting check ----------------------------------------------------------------------


@pytest.mark.parametrize("fact", ["context.civilian_nss", "context.sci_system"])
def test_setting_pair_broken_is_refused(fact: str) -> None:
    """X true with context.nss_or_sci_system false is refused, naming both facts."""
    case = base().set_fact(fact, True).set_fact("context.nss_or_sci_system", False)
    with pytest.raises(FactsError) as excinfo:
        case.derive()
    assert excinfo.value.problems == (
        f"setting test-setting: {fact} is true but context.nss_or_sci_system is false",
    )


@pytest.mark.parametrize("fact", ["context.civilian_nss", "context.sci_system"])
def test_setting_pair_unchecked_when_one_fact_absent(fact: str) -> None:
    """X true with context.nss_or_sci_system absent is not checked."""
    result = base().set_fact(fact, True).derive()
    assert result.facts[fact] == Fact(value=TRUE, grade=DECLARED)


def test_valid_dow_setting_passes() -> None:
    """A consistent DoW setting derives, each context fact as supplied."""
    case = base().set_fact("context.civilian_nss", True).set_fact("context.nss_or_sci_system", True)
    case.set_fact("context.dow_system", False).set_fact("context.sci_system", False)
    result = case.derive()
    assert result.facts["context.civilian_nss"] == Fact(value=TRUE, grade=DECLARED)
    assert result.facts["context.dow_system"] == Fact(value=FALSE, grade=DECLARED)
    assert result.facts["context.sci_system"] == Fact(value=FALSE, grade=DECLARED)
    assert result.derivations["context.federal_contract_performance"].fact_gaps == (
        gap("not_in_setting", setting_id="test-setting"),
    )


# ---- 10. Roles -----------------------------------------------------------------------------


def test_record_roles() -> None:
    """The six roles, as data."""
    assert roles.RECORD_ROLES == {
        DHS: "dhs",
        C2A: "c2a",
        C2B: "c2b",
        NAMED: "dow_named",
        LISTED: "dow_listed",
        ASSETS: "dow_assets",
    }


def test_role_labels() -> None:
    """ROLE_LABELS, exactly."""
    assert roles.ROLE_LABELS == {
        "dhs": "Named source",
        "c2a": "Clause (A) named source",
        "c2b": "Clause (B) named source",
        "dow_named": "Named source",
        "dow_listed": "Listed entity",
        "dow_assets": "Listed model or application",
    }


def dow_run(case: DowCase) -> Any:
    """derive_role_facts on case with the three DoW records."""
    records = real_records()
    return roles.derive_role_facts(
        case.graph(),
        "sw",
        case.match_file(),
        [records[NAMED], records[LISTED], records[ASSETS]],
        case.setting(),
    )


def test_three_record_dow_run() -> None:
    """dow_named has E1-E4, dow_listed E1 and E2, dow_assets A1 and A2; context once."""
    result = dow_run(base())
    expected = (
        {f"dow_named.{f}" for f in ENTITY_DERIVED}
        | {f"dow_listed.{f}" for f in (E1, E2)}
        | {f"dow_assets.{f}" for f in ASSET_DERIVED}
        | set(CONTEXT)
    )
    assert set(result.facts) == set(result.derivations) == expected
    assert set(result.unassessed_paths) == {"dow_named", "dow_listed", "dow_assets"}


def test_dow_listed_omits_e3_and_reports_the_route() -> None:
    """aff (a listed entity) controls lab: without the omission E3 would be TRUE for the
    listed record; in the role run the route is an unassessed path of dow_listed."""
    case = base().node("aff", "entity").match("m-aff", "aff", record=LISTED)
    case.edge("e-ctl", "controls", "aff", "lab")
    alone = case.derive(record_id=LISTED)
    assert alone.derivations[E3].path == ("e-inc", "e-dev-m1", "e-ctl")
    result = dow_run(case)
    assert f"dow_listed.{E3}" not in result.facts
    assert f"dow_listed.{E4}" not in result.facts
    paths = [[(e.id, e.kind) for e in p.edges] for p in result.unassessed_paths["dow_listed"]]
    assert paths == [
        [("e-inc", "incorporates"), ("e-dev-m1", "developed_by"), ("e-ctl", "controls")]
    ]


S1532_IS = "software.is_or_incorporates_ai_developed_by_"
S1532_DER = "software.incorporates_model_derived_from_model_developed_by_"
C2A_OMITTED = frozenset(
    start + end
    for start in (S1532_IS, S1532_DER)
    for end in (
        "entity_owned_by_named_source",
        "entity_with_named_source_stake_equity",
        "entity_with_named_source_stake_any_basis",
        "entity_funded_by_named_source",
        "entity_funded_through_chain",
        "entity_supported_by_named_source",
        "entity_supported_through_chain",
    )
)


def test_role_omitted_facts() -> None:
    """dow_listed omits E3 and E4; c2a omits every s. 1532 fact but its two "developed by"
    facts; c2b omits the derived-model equity-stake fact (DS4c-1). No other role omits."""
    assert len(C2A_OMITTED) == 14
    assert roles.ROLE_OMITTED_FACTS == {
        "dow_listed": frozenset({E3, E4}),
        "c2a": C2A_OMITTED,
        "c2b": frozenset({S1532_DER + "entity_with_named_source_stake_equity"}),
    }


@pytest.mark.parametrize("fact", ["software.nope", A1])
def test_omit_entry_not_in_table_is_refused(fact: str) -> None:
    """An omit entry not in the record's table is refused."""
    with pytest.raises(FactsError) as excinfo:
        base().derive(omit=frozenset({fact}))
    assert excinfo.value.problems == (
        f"omit: fact {fact} is not in the fact table for record {NAMED}",
    )


def slotted_texts() -> list[str]:
    """Every memo label and flag text with the {matched} slot."""
    texts = [label for _, label in ENTITY_TABLE + ASSET_TABLE] + list(DOW_FLAG_TEXTS.values())
    return [text for text in dict.fromkeys(texts) if "{matched}" in text]


TERMS = {
    "dhs": "the named source",
    "c2a": "the named source",
    "c2b": "the named source",
    "dow_named": "the named source",
    "dow_listed": "a listed entity",
}


def test_slotted_texts_are_the_expected_five() -> None:
    """E1 and E2 labels and three flags carry the slot."""
    assert len(slotted_texts()) == 5


@pytest.mark.parametrize("role", list(TERMS))
def test_resolve_text(role: str) -> None:
    """Each role with a term fills the slot in every slotted text."""
    for text in slotted_texts():
        assert roles.resolve_text(role, text) == text.replace("{matched}", TERMS[role])


def test_resolve_text_raises_for_dow_assets() -> None:
    """dow_assets has no term: a slotted text raises; an unslotted one is returned as is."""
    for text in slotted_texts():
        with pytest.raises(ValueError):
            roles.resolve_text("dow_assets", text)
    assert roles.resolve_text("dow_assets", ASSET_TABLE[0][1]) == ASSET_TABLE[0][1]


def test_role_terms() -> None:
    """ROLE_TERMS, exactly."""
    assert roles.ROLE_TERMS == TERMS


def test_role_prefixed_fact_names_fit_fact_name() -> None:
    """Every '<role>.<fact>' fits core.rules FactName (at most 128 characters)."""
    pattern = re.compile(r"^[a-z][a-z0-9_.]{0,127}$")
    records = real_records()
    for record_id, role in roles.RECORD_ROLES.items():
        record = records[record_id]
        for spec in facts.FACT_TABLES[(record.regime, record.listed_kind)]:
            assert pattern.fullmatch(f"{role}.{spec.fact}"), (role, spec.fact)


# ---- 11. Tables ----------------------------------------------------------------------------


def test_dow_entity_table() -> None:
    """DOW_ENTITY_FACT_SPECS: exact order, fact names and memo labels."""
    assert tuple((s.fact, s.memo_label) for s in facts.DOW_ENTITY_FACT_SPECS) == ENTITY_TABLE


def test_dow_asset_table() -> None:
    """DOW_ASSET_FACT_SPECS: exact order, fact names and memo labels."""
    assert tuple((s.fact, s.memo_label) for s in facts.DOW_ASSET_FACT_SPECS) == ASSET_TABLE


def test_dow_patterns() -> None:
    """E1/E2 are LINEAGE_WALK on both parties; E3/E4 AFFILIATE_LINEAGE anchored on printed
    names and documented aliases; A1/A2 ASSET_WALK; A1 starts with incorporates 0+."""
    specs = {s.fact: s.pattern for s in facts.DOW_ENTITY_FACT_SPECS + facts.DOW_ASSET_FACT_SPECS}
    for fact in (E1, E2):
        assert specs[fact].type == "lineage_walk"
        assert specs[fact].end_parties == frozenset({"developed_by", "provided_by"})
        assert specs[fact].end_kinds == frozenset({"model"})
    for fact in (E3, E4):
        assert specs[fact].type == "affiliate_lineage"
        assert specs[fact].anchor_bases == frozenset({"printed_name", "documented_alias"})
    assert specs[A1].type == specs[A2].type == "asset_walk"
    assert specs[A1].end_kinds == frozenset({"model", "software"})
    assert [(s.kinds, s.min_count) for s in specs[A1].segments] == [
        (frozenset({"incorporates"}), 0)
    ]
    assert specs[A2].end_kinds == frozenset({"model"})


def test_setting_specs_shared_by_both_tables() -> None:
    """The four setting specs are the same objects in both DoW tables."""
    for left, right in zip(
        facts.DOW_ENTITY_FACT_SPECS[4:], facts.DOW_ASSET_FACT_SPECS[2:], strict=True
    ):
        assert left is right


def test_fact_tables_keys() -> None:
    """FACT_TABLES has exactly the four production keys."""
    assert set(facts.FACT_TABLES) == {
        ("US-DHS", "entity"),
        ("US-NDAA-1532", "entity"),
        ("US-DOW", "entity"),
        ("US-DOW", "asset"),
    }
    assert facts.FACT_TABLES[("US-DOW", "entity")] is facts.DOW_ENTITY_FACT_SPECS
    assert facts.FACT_TABLES[("US-DOW", "asset")] is facts.DOW_ASSET_FACT_SPECS


def test_all_fact_specs_list_each_spec_once() -> None:
    """ALL_FACT_SPECS holds every table's specs and the EU specs (in no table), each
    distinct spec once."""
    names = [s.fact for s in facts.ALL_FACT_SPECS]
    assert len(names) == len(set(names))
    expected = {s.fact for table in facts.FACT_TABLES.values() for s in table}
    eu = {s.fact for s in facts.EU_FACT_SPECS}
    assert expected.isdisjoint(eu)
    assert set(names) == expected | eu


def test_supplied_facts_include_dow_context() -> None:
    """SUPPLIED_FACTS includes the four DoW context facts."""
    assert set(CONTEXT) <= facts.SUPPLIED_FACTS


def test_dow_tables_equal_register() -> None:
    """The DoW tables' facts and memo labels equal the register's rows."""
    software = register_facts("software.")
    context = register_facts("context.")
    labels = register_memo_labels("software.") | register_memo_labels("context.")
    for fact, label in ENTITY_TABLE + ASSET_TABLE:
        assert fact in (software | context), fact
        assert labels[fact] == label, fact


def test_no_search_term_in_dow_texts() -> None:
    """No DoW memo label or DoW flag text contains a search term of any DoW record."""
    records = real_records()
    terms = [t for r in (NAMED, LISTED, ASSETS) for t in records[r].search_terms]
    texts = [label for _, label in ENTITY_TABLE + ASSET_TABLE] + list(DOW_FLAG_TEXTS.values())
    assert not any(term in text.lower() for term in terms for text in texts)


def test_dow_flag_texts() -> None:
    """Every new flag text, character for character."""
    found = {flag_id: getattr(facts, name) for flag_id, name in FLAG_CONSTANTS.items()}
    assert {flag.id: flag.text for flag in found.values()} == DOW_FLAG_TEXTS


# ---- Unassessed paths for asset records (D81 extension) -----------------------------------


def test_distillation_route_to_listed_model_is_reported() -> None:
    """m1 distilled from a listed model: A1 and A2 FALSE; the route is reported."""
    case = base().node("m2", "model").edge("e-dist", "distilled_from", "m1", "m2")
    result = case.asset_match("a-m2", "m2").derive(record_id=ASSETS)
    assert result.facts[A1] == Fact(value=FALSE, grade=DOCUMENTED)
    paths = [[(e.id, e.kind) for e in p.edges] for p in result.unassessed_paths]
    assert paths == [[("e-inc", "incorporates"), ("e-dist", "distilled_from")]]
    assert result.unassessed_truncated is False


def test_asset_matched_subject_reports_no_empty_route() -> None:
    """The subject itself asset-matched: no unassessed path, not truncated."""
    result = base().asset_match("a-sw", "sw").derive(record_id=ASSETS)
    assert result.facts[A1].value is TRUE
    assert result.unassessed_paths == ()
    assert result.unassessed_truncated is False


# ---- 12. DHS and s. 1532 unchanged ---------------------------------------------------------

# Recorded from the DS4b-mapping-1 code (commit 2195695) before this milestone's changes:
# (value, grade, path, match_id, evidence_ids, fact_gaps, legal_gaps, flag_ids); fact_gaps
# were reasons at that commit (DS6c2).
PRODUCT_X_DHS = {
    "software.provided_by_named_source": (
        "false",
        "declared",
        (),
        None,
        ("att-provider", "scr-dhs"),
        (),
        (),
        (),
    ),
    "software.developed_by_named_source": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "scr-dhs"),
        (),
        (),
        (),
    ),
    "software.provided_by_affiliate_of_named_source": (
        "false",
        "declared",
        (),
        None,
        ("att-controllers-source-co", "att-controllers-vendor-co", "att-provider", "scr-dhs"),
        (),
        (),
        ("indirect_control", "owns_not_control"),
    ),
    "software.developed_by_affiliate_of_named_source": (
        "false",
        "declared",
        (),
        None,
        ("att-controllers-source-co", "att-controllers-vendor-co", "att-developers", "scr-dhs"),
        (),
        (),
        ("indirect_control", "owns_not_control"),
    ),
    "software.incorporates_named_source_model": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "att-lineage", "scr-dhs"),
        (),
        (),
        ("lineage_depth",),
    ),
    "software.incorporates_model_derived_from_named_source_model": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "att-lineage", "scr-dhs"),
        (),
        (),
        ("lineage_depth",),
    ),
    "software.is_third_party_implementation_of_named_source_model": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "att-lineage", "scr-dhs"),
        (),
        (),
        ("implementation_pattern", "lineage_depth"),
    ),
    "software.incorporates_named_source_software": (
        "false",
        "documented",
        (),
        None,
        ("att-lineage", "scr-dhs"),
        (),
        (),
        ("component_as_provided", "lineage_depth"),
    ),
    "software.lineage_to_named_source_includes_distillation": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "att-lineage", "scr-dhs"),
        (),
        (),
        ("lineage_depth",),
    ),
    "software.lineage_to_named_source_includes_training_on_outputs": (
        "true",
        "declared",
        ("e-incorporates", "e-trained-on-output", "e-dev-teacher"),
        "m-source-co-dhs",
        (),
        (),
        (),
        ("lineage_depth",),
    ),
    "software.lineage_to_named_source_includes_tool_use": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "att-lineage", "scr-dhs"),
        (),
        (),
        ("lineage_depth",),
    ),
    "software.lineage_to_named_source_includes_code_use": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "att-lineage", "scr-dhs"),
        (),
        (),
        ("code_first", "lineage_depth"),
    ),
    "software.lineage_to_named_source_includes_dataset_training": (
        "false",
        "documented",
        (),
        None,
        ("att-developers", "att-lineage", "scr-dhs"),
        (),
        (),
        ("lineage_depth",),
    ),
    "context.civilian_agency_it_or_procurement": ("true", "declared", (), None, (), (), (), ()),
    "context.nss_or_sci_system": ("false", "declared", (), None, (), (), (), ()),
    "context.used_to_provide_to_civilian_agencies": ("true", "declared", (), None, (), (), (), ()),
}

_R1 = "software.is_or_incorporates_ai_developed_by_"
_R2 = "software.incorporates_model_derived_from_model_developed_by_"
_FALSE_IDS = {
    "named_source": ("att-dev", "att-lin", "scr"),
    "entity_owned_by_named_source": ("att-dev", "att-lin", "att-own-lab", "att-own-ven", "scr"),
    "entity_with_named_source_stake_equity": (
        "att-dev",
        "att-lin",
        "att-own-lab",
        "att-own-ven",
        "scr",
    ),
    "entity_with_named_source_stake_any_basis": (
        "att-dev",
        "att-lin",
        "att-own-lab",
        "att-own-ven",
        "scr",
    ),
    "entity_funded_by_named_source": ("att-dev", "att-fund-lab", "att-fund-ven", "att-lin", "scr"),
    "entity_funded_through_chain": ("att-dev", "att-fund-lab", "att-fund-ven", "att-lin", "scr"),
    "entity_supported_by_named_source": ("att-dev", "att-lin", "att-sup-lab", "att-sup-ven", "scr"),
    "entity_supported_through_chain": ("att-dev", "att-lin", "att-sup-lab", "att-sup-ven", "scr"),
}
_FLAGS = {
    "named_source": (),
    "entity_owned_by_named_source": (),
    "entity_with_named_source_stake_equity": (),
    "entity_with_named_source_stake_any_basis": (),
    "entity_funded_by_named_source": ("funded_by_undefined",),
    "entity_funded_through_chain": ("funded_by_undefined", "funding_chain"),
    "entity_supported_by_named_source": ("supported_by_undefined",),
    "entity_supported_through_chain": ("supported_by_undefined", "support_chain"),
}


def _reach_2_ids(ids: tuple[str, ...]) -> tuple[str, ...]:
    """Reach 2 uses lab only: the ven attestations drop out."""
    return tuple(i for i in ids if not i.endswith("-ven"))


S1532_BASE = {
    **{
        _R1 + end: ("false", "documented", (), None, ids, (), (), _FLAGS[end])
        for end, ids in _FALSE_IDS.items()
    },
    **{
        _R2 + end: ("false", "documented", (), None, _reach_2_ids(ids), (), (), _FLAGS[end])
        for end, ids in _FALSE_IDS.items()
    },
    "context.dod_system_or_device": (
        "unknown",
        None,
        (),
        None,
        (),
        (gap("not_in_setting", setting_id="test-setting"),),
        (),
        (),
    ),
    "context.dod_contract_performance_use": (
        "unknown",
        None,
        (),
        None,
        (),
        (gap("not_in_setting", setting_id="test-setting"),),
        (),
        (),
    ),
}


def snapshot(result: FactSet) -> dict[str, tuple[Any, ...]]:
    """Each derivation as (value, grade, path, match id, evidence ids, fact gaps, legal gaps,
    flags)."""
    return {
        fact: (
            d.value.value,
            d.grade.value if d.grade else None,
            d.path,
            d.match_id,
            d.evidence_ids,
            d.fact_gaps,
            d.legal_gaps,
            d.flag_ids,
        )
        for fact, d in result.derivations.items()
    }


def product_x_dhs() -> FactSet:
    """derive_facts on Product X with the DHS record."""
    graph = load_graph(EXAMPLE / "graph.yaml")
    records = real_records()
    matches = load_matches(EXAMPLE / "matches.yaml", graph, list(records.values()))
    setting: LoadedSetting = load_setting_file(
        EXAMPLE / "setting-agency-it.yaml", graph, RECORDS_TODAY, SUPPLIED_FACTS
    )
    return derive_facts(graph, "product-x", matches, records[DHS], setting)


def test_product_x_dhs_unchanged() -> None:
    """Product X (DHS): every derivation as before; derived TRUE ones carry match_basis
    printed_name, and supplied facts (no match) carry none."""
    result = product_x_dhs()
    assert snapshot(result) == PRODUCT_X_DHS
    assert result.unassessed_paths == () and result.unassessed_truncated is False
    for derivation in result.derivations.values():
        derived = derivation.fact.startswith("software.")
        expected = "printed_name" if derived and derivation.value is TRUE else None
        assert derivation.match_basis == expected, derivation.fact


def test_s1532_base_unchanged() -> None:
    """The s. 1532 base case: every derivation as before, no unassessed path."""
    result = s1532_base().derive()
    assert snapshot(result) == S1532_BASE
    assert result.unassessed_paths == ()


@pytest.mark.parametrize("limb", LIMBS)
def test_s1532_true_cases_keep_paths_and_gain_printed_name(limb: str) -> None:
    """Each s. 1532 TRUE case, with an extra controls edge src -> ven: the same one
    unassessed path as before, and match_basis printed_name on every TRUE derivation."""
    result = _true(limb)[0].edge("e-ctl-x", "controls", "src", "ven").derive()
    paths = [[(e.id, e.kind) for e in p.edges] for p in result.unassessed_paths]
    assert paths == [[("e-dev", "developed_by"), ("e-ctl-x", "controls")]]
    true = [d for d in result.derivations.values() if d.value is TRUE]
    assert true
    assert all(d.match_basis == "printed_name" for d in true)

"""Tests for src/downstream/facts.py: the graph-to-facts mapping (DS3b, D75-D83).

Small synthetic graphs are built in the tests, with the synthetic TEST record and fixed
dates. The base graph makes every derived fact FALSE; each case adds or removes one thing.
No legal result is computed here.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade, Graph
from downstream.excluded_sources import ExcludedSource, MatchFile, load_excluded_sources
from downstream.facts import (
    ALL_FACT_SPECS,
    FACT_SPECS,
    FACT_TABLES,
    SUPPLIED_FACTS,
    FactGap,
    FactsError,
    FactSet,
    Supplied,
    derive_facts,
    scope_coverage,
)
from downstream.settings import LoadedSetting, SettingFact

TODAY = date(2026, 11, 29)
RECORDED = date(2026, 11, 29)
TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
FIXTURE_RECORDS = TESTS / "fixtures" / "excluded_sources"
FIXTURE_SOURCES = TESTS / "fixtures" / "rules" / "sources"
REGISTER = REPO / "docs" / "facts-register.md"
RECORD_ID = "test-named-source-1"


def gap(code: str, **slots: Any) -> FactGap:
    """A fact gap with these slots (DS6c2)."""
    return FactGap(code=code, slots=slots)  # type: ignore[arg-type]


DECLARED = EvidenceGrade.DECLARED
DOCUMENTED = EvidenceGrade.DOCUMENTED
VERIFIED = EvidenceGrade.VERIFIED
TRUE, FALSE, UNKNOWN = TriValue.TRUE, TriValue.FALSE, TriValue.UNKNOWN

PROVIDED = "software.provided_by_named_source"
DEVELOPED = "software.developed_by_named_source"
PROVIDED_AFF = "software.provided_by_affiliate_of_named_source"
DEVELOPED_AFF = "software.developed_by_affiliate_of_named_source"
INC_MODEL = "software.incorporates_named_source_model"
INC_DERIVED = "software.incorporates_model_derived_from_named_source_model"
IMPLEMENTATION = "software.is_third_party_implementation_of_named_source_model"
INC_SOFTWARE = "software.incorporates_named_source_software"
DISTILLATION = "software.lineage_to_named_source_includes_distillation"
OUTPUTS = "software.lineage_to_named_source_includes_training_on_outputs"
TOOL = "software.lineage_to_named_source_includes_tool_use"
CODE = "software.lineage_to_named_source_includes_code_use"
DATASET = "software.lineage_to_named_source_includes_dataset_training"
CONTEXT_FACTS = (
    "context.civilian_agency_it_or_procurement",
    "context.nss_or_sci_system",
    "context.used_to_provide_to_civilian_agencies",
)
DERIVED_FACTS = (
    PROVIDED,
    DEVELOPED,
    PROVIDED_AFF,
    DEVELOPED_AFF,
    INC_MODEL,
    INC_DERIVED,
    IMPLEMENTATION,
    INC_SOFTWARE,
    DISTILLATION,
    OUTPUTS,
    TOOL,
    CODE,
    DATASET,
)

# The fact-level flag texts of the DS4c-2a brief (section E), copied exactly.
SECTION_F = {
    "lineage_depth": (
        "The order states no limit on how many steps of incorporation, derivation or development"
        " may separate a product from [the named source]. v0 treats a recorded path of any length"
        " as linking the product to [the named source]. This is an interpretation, not a"
        " conclusion."
    ),
    "indirect_control": (
        "Footnotes 9 and 12 treat an individual or business as an affiliate of [the named source]"
        ' if, "directly or indirectly, either one controls or can control the other; or a third'
        ' party controls or can control both", and refer to 48 C.F.R. § 2.101. The footnotes'
        " themselves state no test of control or of the capacity to control. v0 treats an entity"
        " as an affiliate if a recorded control relationship, or a chain of them, links it to [the"
        " named source], or if recorded control links a third entity to both. v0 relies on each"
        " recorded relationship, whether it is recorded as control or as the capacity to control."
        ' v0 expresses no view on what "controls or can control" requires.'
    ),
    "owns_not_control": (
        'Footnotes 9 and 12 define an affiliate by control ("controls or can control") and do not'
        " refer to ownership. v0 links an entity to [the named source] only through recorded"
        " control, does not treat ownership of any size as control, and expresses no view on"
        " whether ownership alone can amount to control or to the capacity to control. v0 relies"
        " on the recorded statement that the controllers of each entity concerned are fully"
        " recorded, including control that arises through ownership. v0 reports routes to [the"
        " named source] through ownership that no fact found true explains. The report is not"
        " exhaustive."
    ),
    "implementation_pattern": (
        'Footnotes 10 and 13 refer to "third party implementations" of [the named source] and do'
        ' not define "implementations". v0 treats software as a third-party implementation of'
        " [the named source] if it incorporates a model that [the named source] developed, or a"
        " model derived from one. v0 does not treat distillation, training on outputs, or use of"
        " code, tools or datasets as implementation. This is an interpretation, not a conclusion."
    ),
    "component_as_provided": (
        'Required Action 2 directs the removal of "products provided by" [the named source] and'
        " does not state whether a product that incorporates other software from [the named"
        " source] is itself so provided. v0 treats software that incorporates, at any level, other"
        " software that [the named source] provided or only developed as a product provided by"
        " [the named source]. This is an interpretation, not a conclusion."
    ),
    "code_first": (
        'Required Action 2 directs the removal of third-party products "developed using"'
        ' implementations of [the named source] and does not define "implementations". v0 treats'
        " a product whose development used code that [the named source] developed as within that"
        " phrase under the broad interpretation only. v0 expresses no view on whether"
        ' "implementations" refers to code.'
    ),
}

EXPECTED_FLAGS = {
    PROVIDED: (),
    DEVELOPED: (),
    PROVIDED_AFF: ("indirect_control", "owns_not_control"),
    DEVELOPED_AFF: ("indirect_control", "owns_not_control"),
    INC_MODEL: ("lineage_depth",),
    INC_DERIVED: ("lineage_depth",),
    IMPLEMENTATION: ("implementation_pattern", "lineage_depth"),
    INC_SOFTWARE: ("component_as_provided", "lineage_depth"),
    DISTILLATION: ("lineage_depth",),
    OUTPUTS: ("lineage_depth",),
    TOOL: ("lineage_depth",),
    CODE: ("code_first", "lineage_depth"),
    DATASET: ("lineage_depth",),
    **{name: () for name in CONTEXT_FACTS},
}


@pytest.fixture(autouse=True)
def _test_regime_table(monkeypatch: pytest.MonkeyPatch) -> None:
    """The synthetic TEST record reads the DHS table (D123); production has no TEST entry."""
    monkeypatch.setitem(FACT_TABLES, ("TEST", "entity"), FACT_SPECS)


# ---- Builders ------------------------------------------------------------------------


def evidence(grade: EvidenceGrade = DOCUMENTED) -> dict[str, Any]:
    """A synthetic evidence block at the given grade."""
    return {
        "grade": grade.value,
        "source_ref": "synthetic: test",
        "recorded_by": "user",
        "recorded_on": RECORDED,
    }


_EDGE_EXTRAS: dict[str, dict[str, Any]] = {
    "derived_from": {"method": "fine_tune"},
    "owns": {"percent": 10, "basis": "equity"},
    "controls": {"means": "synthetic: board appointment right"},
    "supports": {"means": "synthetic: shared office space"},
}


class Case:
    """A mutable synthetic graph, match file and setting, built into the real models."""

    def __init__(self) -> None:
        self.nodes: list[dict[str, Any]] = []
        self.edges: list[dict[str, Any]] = []
        self.attestations: list[dict[str, Any]] = []
        self.matches: list[dict[str, Any]] = []
        self.screenings: list[dict[str, Any]] = []
        self.setting_facts: dict[str, SettingFact] = {}
        self.match_graph_id = "test-graph"
        self.setting_subject = "sw"

    def node(self, node_id: str, kind: str) -> Case:
        """Add a node of the given kind."""
        item: dict[str, Any] = {"id": node_id, "kind": kind, "evidence": evidence()}
        if kind == "entity":
            item["entity_type"] = "organisation"
        if kind == "software":
            item["form"] = "application"
        self.nodes.append(item)
        return self

    def edge(
        self,
        edge_id: str,
        kind: str,
        src: str,
        dst: str,
        grade: EvidenceGrade = DOCUMENTED,
        through: tuple[str, ...] = (),
    ) -> Case:
        """Add an edge from src to dst; through is written only when non-empty."""
        item = {"id": edge_id, "kind": kind, "from": src, "to": dst, "evidence": evidence(grade)}
        item.update(_EDGE_EXTRAS.get(kind, {}))
        if through:
            item["through"] = list(through)
        self.edges.append(item)
        return self

    def att(
        self,
        att_id: str,
        scope: str,
        subject: str,
        coverage: str = "upstream",
        grade: EvidenceGrade = DOCUMENTED,
    ) -> Case:
        """Add an attestation."""
        self.attestations.append(
            {
                "id": att_id,
                "scope": scope,
                "subject": subject,
                "coverage": coverage,
                "evidence": evidence(grade),
            }
        )
        return self

    def match(
        self,
        match_id: str,
        entity: str,
        grade: EvidenceGrade = DOCUMENTED,
        record: str = RECORD_ID,
    ) -> Case:
        """Add a match of entity to a record."""
        self.matches.append(
            {
                "id": match_id,
                "entity": entity,
                "excluded_source": record,
                "printed_names": ["entry_full"],
                "evidence": evidence(grade),
            }
        )
        return self

    def screening(
        self, screening_id: str, grade: EvidenceGrade = DOCUMENTED, record: str = RECORD_ID
    ) -> Case:
        """Add a screening statement for a record."""
        self.screenings.append(
            {"id": screening_id, "excluded_source": record, "evidence": evidence(grade)}
        )
        return self

    def drop(self, item_id: str) -> Case:
        """Remove the node, edge, attestation, match or screening with this id."""
        for items in (self.nodes, self.edges, self.attestations, self.matches, self.screenings):
            items[:] = [item for item in items if item["id"] != item_id]
        return self

    def graph(self) -> Graph:
        """The built Graph."""
        return Graph.model_validate(
            {
                "schema_version": 1,
                "graph_id": "test-graph",
                "nodes": self.nodes,
                "edges": self.edges,
                "attestations": self.attestations,
            }
        )

    def match_file(self) -> MatchFile:
        """The built MatchFile."""
        return MatchFile.model_validate(
            {
                "graph_id": self.match_graph_id,
                "matches": self.matches,
                "screenings": self.screenings,
            }
        )

    def setting(self) -> LoadedSetting:
        """The LoadedSetting."""
        return LoadedSetting(
            setting_id="test-setting", subject=self.setting_subject, facts=self.setting_facts
        )

    def derive(self, subject: str = "sw") -> FactSet:
        """Run derive_facts on this case."""
        return derive_facts(self.graph(), subject, self.match_file(), record(), self.setting())


def record() -> ExcludedSource:
    """The synthetic TEST record."""
    records = load_excluded_sources(FIXTURE_RECORDS, FIXTURE_SOURCES, TODAY).records
    return next(r for r in records if r.id == RECORD_ID)


def base() -> Case:
    """Every derived fact FALSE at documented.

    sw (software) is provided and developed by ven and incorporates m1, developed by ven.
    src is matched to the record. Upstream lineage, developers and providers attestations
    on sw, upstream controllers attestations on ven and src, and a screening.
    """
    return (
        Case()
        .node("sw", "software")
        .node("ven", "entity")
        .node("src", "entity")
        .node("m1", "model")
        .edge("e-prov", "provided_by", "sw", "ven")
        .edge("e-dev", "developed_by", "sw", "ven")
        .edge("e-inc", "incorporates", "sw", "m1")
        .edge("e-dev-m1", "developed_by", "m1", "ven")
        .att("att-lin", "lineage", "sw")
        .att("att-dev", "developers", "sw")
        .att("att-prov", "providers", "sw")
        .att("att-ctl-ven", "controllers", "ven")
        .att("att-ctl-src", "controllers", "src")
        .match("m-src", "src")
        .screening("scr")
    )


def named_model(case: Case, model_id: str = "m2") -> Case:
    """Add a model developed by src."""
    return case.node(model_id, "model").edge(f"e-dev-{model_id}", "developed_by", model_id, "src")


# ---- The 13 derived facts: TRUE, FALSE, UNKNOWN ------------------------------------------


def _true_provided() -> Case:
    return base().edge("e-prov-src", "provided_by", "sw", "src")


def _true_developed() -> Case:
    return base().edge("e-dev-src", "developed_by", "sw", "src")


def _true_provided_aff() -> Case:
    return base().edge("e-ctl", "controls", "src", "ven")


def _true_developed_aff() -> Case:
    return base().edge("e-ctl", "controls", "ven", "src")


def _true_inc_model() -> Case:
    return named_model(base()).edge("e-inc-m2", "incorporates", "sw", "m2")


def _true_inc_derived() -> Case:
    return named_model(base()).edge("e-der", "derived_from", "m1", "m2")


def _true_implementation() -> Case:
    return named_model(base()).edge("e-der", "derived_from", "m1", "m2")


def _true_inc_software() -> Case:
    return (
        base()
        .node("lib", "software")
        .edge("e-inc-lib", "incorporates", "sw", "lib")
        .edge("e-prov-lib", "provided_by", "lib", "src")
    )


def _true_distillation() -> Case:
    return named_model(base()).edge("e-dist", "distilled_from", "m1", "m2")


def _true_outputs() -> Case:
    return named_model(base()).edge("e-out", "trained_on_output_of", "m1", "m2")


def _true_tool() -> Case:
    return (
        base()
        .node("tool", "software")
        .edge("e-dwt", "developed_with_tool", "sw", "tool")
        .edge("e-dev-tool", "developed_by", "tool", "src")
    )


def _true_code() -> Case:
    return (
        base()
        .node("lib", "software")
        .edge("e-code", "uses_code_from", "sw", "lib")
        .edge("e-dev-lib", "developed_by", "lib", "src")
    )


def _true_dataset() -> Case:
    return (
        base()
        .node("d1", "dataset")
        .edge("e-on", "trained_on", "m1", "d1")
        .edge("e-dev-d1", "developed_by", "d1", "src")
    )


TRUE_CASES = {
    PROVIDED: (_true_provided, ("e-prov-src",)),
    DEVELOPED: (_true_developed, ("e-dev-src",)),
    PROVIDED_AFF: (_true_provided_aff, ("e-prov", "e-ctl")),
    DEVELOPED_AFF: (_true_developed_aff, ("e-dev", "e-ctl")),
    INC_MODEL: (_true_inc_model, ("e-inc-m2", "e-dev-m2")),
    INC_DERIVED: (_true_inc_derived, ("e-inc", "e-der", "e-dev-m2")),
    IMPLEMENTATION: (_true_implementation, ("e-inc", "e-der", "e-dev-m2")),
    INC_SOFTWARE: (_true_inc_software, ("e-inc-lib", "e-prov-lib")),
    DISTILLATION: (_true_distillation, ("e-inc", "e-dist", "e-dev-m2")),
    OUTPUTS: (_true_outputs, ("e-inc", "e-out", "e-dev-m2")),
    TOOL: (_true_tool, ("e-dwt", "e-dev-tool")),
    CODE: (_true_code, ("e-code", "e-dev-lib")),
    DATASET: (_true_dataset, ("e-inc", "e-on", "e-dev-d1")),
}


@pytest.mark.parametrize("fact", DERIVED_FACTS)
def test_true_case(fact: str) -> None:
    """Each derived fact: one qualifying path gives TRUE with that path and the match."""
    build, path = TRUE_CASES[fact]
    result = build().derive()
    assert result.facts[fact] == Fact(value=TRUE, grade=DOCUMENTED)
    derivation = result.derivations[fact]
    assert derivation.value is TRUE
    assert derivation.path == path
    assert derivation.path_length == len(path)
    assert derivation.match_id == "m-src"
    assert derivation.fact_gaps == ()


@pytest.mark.parametrize("fact", DERIVED_FACTS)
def test_false_case(fact: str) -> None:
    """Each derived fact: no path plus full completeness evidence gives FALSE, documented."""
    result = base().derive()
    assert result.facts[fact] == Fact(value=FALSE, grade=DOCUMENTED)
    derivation = result.derivations[fact]
    assert derivation.path == ()
    assert derivation.match_id is None
    assert derivation.path_length is None
    assert "scr" in derivation.evidence_ids
    assert derivation.fact_gaps == ()


def _unknown_provided() -> Case:
    return base().drop("att-prov")


def _unknown_developed() -> Case:
    return base().drop("scr")


def _unknown_provided_aff() -> Case:
    return base().drop("att-ctl-ven")


def _unknown_developed_aff() -> Case:
    return base().drop("att-ctl-src")


def _unknown_inc_model() -> Case:
    return base().drop("att-dev")


def _unknown_inc_derived() -> Case:
    return base().drop("att-lin").att("att-lin", "lineage", "sw", coverage="direct")


def _unknown_implementation() -> Case:
    return base().drop("scr")


def _unknown_inc_software() -> Case:
    return (
        base()
        .node("lib", "software")
        .edge("e-inc-lib", "incorporates", "sw", "lib")
        .edge("e-dev-lib", "developed_by", "lib", "ven")
        .drop("att-prov")
    )


def _unknown_distillation() -> Case:
    return base().drop("att-lin").att("att-lin", "lineage", "sw", coverage="direct")


def _unknown_outputs() -> Case:
    return base().drop("scr")


def _unknown_tool() -> Case:
    return (
        base()
        .node("tool", "software")
        .edge("e-dwt", "developed_with_tool", "sw", "tool")
        .drop("att-dev")
        .att("att-dev", "developers", "sw", coverage="direct")
    )


def _unknown_code() -> Case:
    return (
        base()
        .node("lib", "software")
        .edge("e-code", "uses_code_from", "sw", "lib")
        .drop("att-lin")
        .att("att-lin", "lineage", "sw", coverage="direct")
    )


def _unknown_dataset() -> Case:
    return base().drop("att-dev")


NO_SCREENING = gap("no_screening", record_id=RECORD_ID)

UNKNOWN_CASES = {
    PROVIDED: (_unknown_provided, (gap("not_attested", node="sw", scope="providers"),)),
    DEVELOPED: (_unknown_developed, (NO_SCREENING,)),
    PROVIDED_AFF: (_unknown_provided_aff, (gap("not_attested", node="ven", scope="controllers"),)),
    DEVELOPED_AFF: (
        _unknown_developed_aff,
        (gap("not_attested", node="src", scope="controllers"),),
    ),
    INC_MODEL: (_unknown_inc_model, (gap("not_attested", node="m1", scope="developers"),)),
    INC_DERIVED: (_unknown_inc_derived, (gap("not_attested", node="m1", scope="lineage"),)),
    IMPLEMENTATION: (_unknown_implementation, (NO_SCREENING,)),
    INC_SOFTWARE: (_unknown_inc_software, (gap("not_attested", node="lib", scope="providers"),)),
    DISTILLATION: (_unknown_distillation, (gap("not_attested", node="m1", scope="lineage"),)),
    OUTPUTS: (_unknown_outputs, (NO_SCREENING,)),
    TOOL: (
        _unknown_tool,
        (
            gap("not_attested", node="m1", scope="developers"),
            gap("not_attested", node="tool", scope="developers"),
        ),
    ),
    CODE: (
        _unknown_code,
        (
            gap("not_attested", node="lib", scope="lineage"),
            gap("not_attested", node="m1", scope="lineage"),
        ),
    ),
    DATASET: (_unknown_dataset, (gap("not_attested", node="m1", scope="developers"),)),
}


@pytest.mark.parametrize("fact", DERIVED_FACTS)
def test_unknown_case(fact: str) -> None:
    """Each derived fact: missing completeness evidence gives UNKNOWN with its fact gaps."""
    build, fact_gaps = UNKNOWN_CASES[fact]
    result = build().derive()
    assert result.facts[fact] == Fact(value=UNKNOWN, grade=None)
    derivation = result.derivations[fact]
    assert derivation.fact_gaps == fact_gaps
    assert derivation.path == ()
    assert derivation.evidence_ids == ()


def test_false_evidence_ids_list_attestations_and_screening() -> None:
    """A FALSE derivation lists the attestations and screening it used, sorted."""
    result = base().derive()
    assert result.derivations[PROVIDED].evidence_ids == ("att-prov", "scr")
    assert result.derivations[PROVIDED_AFF].evidence_ids == (
        "att-ctl-src",
        "att-ctl-ven",
        "att-prov",
        "scr",
    )
    assert result.derivations[INC_MODEL].evidence_ids == ("att-dev", "att-lin", "scr")


def test_false_grade_is_weakest_requirement() -> None:
    """FALSE is graded at the weakest piece of evidence used."""
    case = base().drop("att-prov").att("att-prov", "providers", "sw", grade=DECLARED)
    result = case.derive()
    assert result.facts[PROVIDED] == Fact(value=FALSE, grade=DECLARED)
    assert result.facts[DEVELOPED] == Fact(value=FALSE, grade=DOCUMENTED)


def test_path_plus_completeness_gives_true() -> None:
    """A path wins over completeness evidence: the fact is TRUE."""
    result = _true_outputs().derive()
    assert result.facts[OUTPUTS].value is TRUE


# ---- Maximin and tie-breaks ---------------------------------------------------------------


def test_maximin_takes_stronger_path() -> None:
    """Two qualifying paths at different grades: the fact takes the stronger."""
    case = named_model(named_model(base(), "m2"), "m3")
    case.edge("e-out-a", "trained_on_output_of", "m1", "m2", grade=DECLARED)
    case.edge("e-out-b", "trained_on_output_of", "m1", "m3", grade=DOCUMENTED)
    result = case.derive()
    assert result.facts[OUTPUTS] == Fact(value=TRUE, grade=DOCUMENTED)
    assert result.derivations[OUTPUTS].path == ("e-inc", "e-out-b", "e-dev-m3")


def test_tie_break_fewer_edges() -> None:
    """Same grade: the path with fewer edges is reported."""
    case = named_model(base())
    case.edge("e-out", "trained_on_output_of", "m1", "m2")
    case.node("m4", "model").node("m5", "model")
    case.edge("e-inc-m4", "incorporates", "sw", "m4")
    case.edge("e-der-m4", "derived_from", "m4", "m5")
    case.edge("e-out-m5", "trained_on_output_of", "m5", "m2")
    result = case.derive()
    assert result.derivations[OUTPUTS].path == ("e-inc", "e-out", "e-dev-m2")
    assert result.derivations[OUTPUTS].path_length == 3


def test_tie_break_sorted_edge_ids() -> None:
    """Same grade and length: the path whose sorted edge ids come first is reported."""
    case = named_model(named_model(base(), "m3"), "m2")
    case.edge("e-out-b", "trained_on_output_of", "m1", "m3")
    case.edge("e-out-a", "trained_on_output_of", "m1", "m2")
    result = case.derive()
    assert result.derivations[OUTPUTS].path == ("e-inc", "e-out-a", "e-dev-m2")


def test_match_grade_lowers_path_grade() -> None:
    """The match is the last link: a declared match makes a documented path declared."""
    case = _true_outputs().drop("m-src").match("m-src", "src", grade=DECLARED)
    result = case.derive()
    assert result.facts[OUTPUTS] == Fact(value=TRUE, grade=DECLARED)


def test_verified_path_takes_documented_match() -> None:
    """Grades are compared by GRADE_RANK: verified edges with a documented match."""
    case = (
        base()
        .node("tool", "software")
        .edge("e-dwt", "developed_with_tool", "sw", "tool", grade=VERIFIED)
        .edge("e-dev-tool", "developed_by", "tool", "src", grade=VERIFIED)
    )
    assert case.derive().facts[TOOL] == Fact(value=TRUE, grade=DOCUMENTED)


# ---- Cycles -------------------------------------------------------------------------------


def test_uses_code_from_cycle_terminates() -> None:
    """A cycle over uses_code_from edges terminates and no node repeats in the path."""
    case = (
        base()
        .node("lib1", "software")
        .node("lib2", "software")
        .edge("e-code-1", "uses_code_from", "sw", "lib1")
        .edge("e-code-12", "uses_code_from", "lib1", "lib2")
        .edge("e-code-21", "uses_code_from", "lib2", "lib1")
        .edge("e-code-1sw", "uses_code_from", "lib1", "sw")
    )
    assert case.derive().facts[CODE] == Fact(value=FALSE, grade=DOCUMENTED)
    case.edge("e-dev-lib2", "developed_by", "lib2", "src")
    derivation = case.derive().derivations[CODE]
    assert derivation.value is TRUE
    assert derivation.path == ("e-code-1", "e-code-12", "e-dev-lib2")


# ---- Coverage -----------------------------------------------------------------------------


def test_upstream_covers_reached_nodes() -> None:
    """An upstream lineage attestation on sw covers m1, reached over incorporates."""
    derivation = base().derive().derivations[INC_MODEL]
    assert derivation.value is FALSE
    assert "att-lin" in derivation.evidence_ids


def test_direct_covers_only_its_subject() -> None:
    """A direct lineage attestation on sw leaves m1 uncovered: UNKNOWN naming m1."""
    case = base().drop("att-lin").att("att-lin", "lineage", "sw", coverage="direct")
    derivation = case.derive().derivations[INC_MODEL]
    assert derivation.value is UNKNOWN
    assert derivation.fact_gaps == (gap("not_attested", node="m1", scope="lineage"),)


def test_direct_attestation_on_each_node_covers_all() -> None:
    """Direct lineage attestations on sw and m1 together cover the walk set."""
    case = base().drop("att-lin")
    case.att("att-lin-sw", "lineage", "sw", coverage="direct")
    case.att("att-lin-m1", "lineage", "m1", coverage="direct")
    derivation = case.derive().derivations[INC_MODEL]
    assert derivation.value is FALSE
    assert derivation.evidence_ids == ("att-dev", "att-lin-m1", "att-lin-sw", "scr")


def test_stronger_of_two_covering_attestations_is_used() -> None:
    """m1 covered by a declared upstream and a documented direct attestation: documented."""
    case = base().drop("att-dev")
    case.att("att-dev", "developers", "sw", grade=DECLARED)
    case.att("att-dev-m1", "developers", "m1", coverage="direct", grade=DOCUMENTED)
    derivation = case.derive().derivations[INC_MODEL]
    assert derivation.value is FALSE
    assert derivation.grade is DOCUMENTED
    assert derivation.evidence_ids == ("att-dev-m1", "att-lin", "scr")


# ---- Controllers --------------------------------------------------------------------------


def test_two_step_control_chain_gives_true() -> None:
    """src controls x, x controls ven: ven is an affiliate through a chain."""
    case = base().node("x", "entity")
    case.edge("e-ctl-src-x", "controls", "src", "x")
    case.edge("e-ctl-x-ven", "controls", "x", "ven")
    derivation = case.derive().derivations[PROVIDED_AFF]
    assert derivation.value is TRUE
    assert derivation.path == ("e-prov", "e-ctl-x-ven", "e-ctl-src-x")
    assert derivation.path_length == 3


def test_common_third_party_controller_gives_true() -> None:
    """t controls both ven and src: TRUE through the common controller."""
    case = base().node("t", "entity")
    case.edge("e-ctl-t-ven", "controls", "t", "ven")
    case.edge("e-ctl-t-src", "controls", "t", "src")
    derivation = case.derive().derivations[PROVIDED_AFF]
    assert derivation.value is TRUE
    assert derivation.path == ("e-prov", "e-ctl-t-ven", "e-ctl-t-src")


def test_owns_edge_alone_gives_no_control() -> None:
    """src owns ven: not control, so the affiliate facts stay FALSE."""
    result = base().edge("e-own", "owns", "src", "ven").derive()
    assert result.facts[PROVIDED_AFF] == Fact(value=FALSE, grade=DOCUMENTED)
    assert result.facts[DEVELOPED_AFF] == Fact(value=FALSE, grade=DOCUMENTED)


def test_missing_controllers_on_named_source_gives_unknown() -> None:
    """Without a controllers attestation on src, the affiliate facts are UNKNOWN."""
    result = base().drop("att-ctl-src").derive()
    for fact in (PROVIDED_AFF, DEVELOPED_AFF):
        assert result.derivations[fact].fact_gaps == (
            gap("not_attested", node="src", scope="controllers"),
        )


# ---- Screening and record isolation -------------------------------------------------------


def test_missing_screening_gives_unknown() -> None:
    """No screening: a FALSE that needs it becomes UNKNOWN."""
    result = base().drop("scr").derive()
    assert all(result.facts[fact].value is UNKNOWN for fact in DERIVED_FACTS)
    assert result.derivations[PROVIDED].fact_gaps == (NO_SCREENING,)


def test_screening_for_other_record_does_not_count() -> None:
    """A screening for a different record is ignored."""
    result = base().drop("scr").screening("scr-other", record="other-record").derive()
    assert result.derivations[PROVIDED].fact_gaps == (NO_SCREENING,)


def test_match_to_other_record_does_not_count() -> None:
    """An entity matched to a different record is not a named source here."""
    case = base().node("other", "entity").match("m-other", "other", record="other-record")
    case.edge("e-prov-other", "provided_by", "sw", "other")
    assert case.derive().facts[PROVIDED] == Fact(value=FALSE, grade=DOCUMENTED)


def test_record_with_no_match_and_no_screening_is_not_an_error() -> None:
    """No match and no screening for the record: facts are UNKNOWN, not an error."""
    result = base().drop("m-src").drop("scr").derive()
    assert result.facts[PROVIDED].value is UNKNOWN


# ---- Supplied facts -----------------------------------------------------------------------


def test_supplied_fact_present_and_absent() -> None:
    """A supplied fact takes the setting's value and grade; a missing one is UNKNOWN."""
    case = base()
    supplied = Fact(value=TRUE, grade=DECLARED)
    case.setting_facts = {CONTEXT_FACTS[0]: SettingFact(fact=supplied, evidence=evidence(DECLARED))}
    result = case.derive()
    assert result.facts[CONTEXT_FACTS[0]] == supplied
    assert result.derivations[CONTEXT_FACTS[0]].grade is DECLARED
    assert result.facts[CONTEXT_FACTS[1]] == Fact(value=UNKNOWN, grade=None)
    assert result.derivations[CONTEXT_FACTS[1]].fact_gaps == (
        gap("not_in_setting", setting_id="test-setting"),
    )


# ---- Fact gaps (DS6c2) ----------------------------------------------------------------------

U6 = "ownership_interests_reach_threshold_only_if"
U6_SLOTS: dict[str, Any] = {
    "holders": ("src",),
    "developer": "lab",
    "threshold": "20",
    "basis": "equity",
    "edges": ("e-own-1", "e-own-2"),
}


def test_fact_gap_refuses_a_missing_slot() -> None:
    """A fact gap without one of its code's slots is refused at construction."""
    with pytest.raises(ValueError, match="missing slot"):
        gap("not_attested", node="m1")


def test_fact_gap_refuses_an_unknown_slot() -> None:
    """A fact gap with a slot its code does not have is refused at construction."""
    with pytest.raises(ValueError, match="unknown slot"):
        gap("no_screening", record_id="r", node="m1")


def test_fact_gap_refuses_a_string_for_a_list_slot() -> None:
    """holders and edges must be tuples, not strings."""
    with pytest.raises(ValueError, match="holders"):
        gap(U6, **{**U6_SLOTS, "holders": "src"})


def test_fact_gap_refuses_a_tuple_for_a_string_slot() -> None:
    """Every slot other than holders and edges must be a string."""
    with pytest.raises(ValueError, match="node"):
        gap("not_attested", node=("m1",), scope="lineage")


def test_fact_gap_refuses_an_empty_string() -> None:
    """A string slot may not be empty."""
    with pytest.raises(ValueError, match="record_id"):
        gap("no_screening", record_id="")


def test_fact_gap_refuses_an_empty_tuple() -> None:
    """A list slot may not be empty."""
    with pytest.raises(ValueError, match="edges"):
        gap(U6, **{**U6_SLOTS, "edges": ()})


def test_fact_gap_refuses_an_empty_string_in_a_tuple() -> None:
    """A list slot's items may not be empty."""
    with pytest.raises(ValueError, match="holders"):
        gap(U6, **{**U6_SLOTS, "holders": ("src", "")})


def test_fact_gap_slots_sorted_and_lists_become_tuples() -> None:
    """Slots are stored as (name, value) pairs sorted by name; a list value becomes a tuple."""
    found = gap(U6, **{**U6_SLOTS, "edges": ["e-own-1", "e-own-2"]})
    assert found.slots == (
        ("basis", "equity"),
        ("developer", "lab"),
        ("edges", ("e-own-1", "e-own-2")),
        ("holders", ("src",)),
        ("threshold", "20"),
    )


def test_fact_gap_is_hashable() -> None:
    """Equal fact gaps hash equal, so a set keeps one."""
    first = gap("not_attested", node="m1", scope="lineage")
    second = gap("not_attested", scope="lineage", node="m1")
    assert first == second
    assert len({first, second}) == 1


def test_fact_gap_sorts_by_code_then_slots() -> None:
    """sorted() orders fact gaps by code, then by slots."""
    a = gap("no_screening", record_id="r")
    b = gap("not_attested", node="lib", scope="lineage")
    c = gap("not_attested", node="m1", scope="developers")
    d = gap("not_attested", node="m1", scope="lineage")
    assert sorted([d, c, b, a]) == [a, b, c, d]
    assert sorted([d, c, b, a], key=FactGap.sort_key) == [a, b, c, d]


def test_fact_gap_json_round_trip() -> None:
    """Slots serialize as a JSON object with sorted keys, list slots as arrays; a dump
    reloads to the same fact gap."""
    found = gap(U6, **U6_SLOTS)
    dumped = found.model_dump(mode="json")
    assert dumped == {
        "code": U6,
        "slots": {
            "basis": "equity",
            "developer": "lab",
            "edges": ["e-own-1", "e-own-2"],
            "holders": ["src"],
            "threshold": "20",
        },
    }
    assert list(dumped["slots"]) == sorted(dumped["slots"])
    assert FactGap.model_validate(dumped) == found
    assert FactGap.model_validate_json(found.model_dump_json()) == found


# ---- FactsError ---------------------------------------------------------------------------


def test_facts_error_lists_every_problem() -> None:
    """A non-software subject, a wrong match graph_id and a setting subject mismatch."""
    case = base()
    case.match_graph_id = "other-graph"
    with pytest.raises(FactsError) as excinfo:
        case.derive(subject="m1")
    problems = excinfo.value.problems
    assert len(problems) == 3
    text = str(excinfo.value)
    assert "subject m1 has kind model, not software" in text
    assert "graph_id other-graph does not match the graph (test-graph)" in text
    assert "setting subject sw is not the subject m1" in text


def test_facts_error_missing_subject() -> None:
    """A subject missing from the graph is refused."""
    case = base()
    case.setting_subject = "nope"
    with pytest.raises(FactsError) as excinfo:
        case.derive(subject="nope")
    assert excinfo.value.problems == ("subject nope does not exist in the graph",)


def test_facts_error_setting_subject_mismatch_alone() -> None:
    """A setting about another software node is refused."""
    case = base().node("sw2", "software")
    case.setting_subject = "sw2"
    with pytest.raises(FactsError) as excinfo:
        case.derive()
    assert excinfo.value.problems == ("setting subject sw2 is not the subject sw",)


# ---- Table, register, flags ---------------------------------------------------------------


def test_every_table_fact_is_emitted() -> None:
    """facts and derivations hold exactly the table's facts, 13 derived and 3 supplied."""
    result = base().derive()
    table = {spec.fact for spec in FACT_SPECS}
    assert len(FACT_SPECS) == len(table) == 16
    assert set(result.facts) == set(result.derivations) == table
    assert table == set(DERIVED_FACTS) | set(CONTEXT_FACTS)


def test_supplied_facts_constant() -> None:
    """SUPPLIED_FACTS is every table's supplied entries; the DHS ones are its three."""
    expected = {spec.fact for spec in ALL_FACT_SPECS if isinstance(spec.pattern, Supplied)}
    assert SUPPLIED_FACTS == frozenset(expected)
    dhs = {spec.fact for spec in FACT_SPECS if isinstance(spec.pattern, Supplied)}
    assert dhs == set(CONTEXT_FACTS)


def register_facts(section: str) -> set[str]:
    """Backticked first-column fact strings of one '## <section>' table in the register."""
    text = REGISTER.read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(section)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert match, f"section {section} not found in the register"
    return set(re.findall(r"^\| `([^`]+)` \|", match.group(1), re.M))


def test_table_equals_register() -> None:
    """All tables' software. and context. facts equal the register's rows (D123)."""
    table = {spec.fact for spec in ALL_FACT_SPECS}
    assert {f for f in table if f.startswith("software.")} == register_facts("software.")
    assert {f for f in table if f.startswith("context.")} == register_facts("context.")


def register_memo_labels(section: str) -> dict[str, str]:
    """Fact string -> Memo label cell for each row of one '## <section>' table."""
    text = REGISTER.read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(section)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert match, f"section {section} not found in the register"
    labels: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if line.startswith("| `"):
            cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
            labels[cells[0].strip("`")] = cells[6]
    return labels


def test_memo_labels_equal_register() -> None:
    """Each table memo label equals the register's Memo label for that fact."""
    register = register_memo_labels("software.") | register_memo_labels("context.")
    for spec in FACT_SPECS:
        assert spec.memo_label == register[spec.fact], spec.fact


def test_flags_match_section_f() -> None:
    """Every flag used exists in section F with its exact text; each fact has its flags."""
    for spec in FACT_SPECS:
        for flag in spec.flags:
            assert flag.id in SECTION_F, flag.id
            assert flag.text == SECTION_F[flag.id]
        assert tuple(sorted(flag.id for flag in spec.flags)) == EXPECTED_FLAGS[spec.fact]
    used = {flag.id for spec in FACT_SPECS for flag in spec.flags}
    assert used == set(SECTION_F)


def test_each_derivation_lists_its_flag_ids() -> None:
    """A derivation's flag_ids are its fact's flag ids, in TRUE, FALSE and UNKNOWN cases."""
    for case in (base(), _true_outputs(), base().drop("scr")):
        result = case.derive()
        for spec in FACT_SPECS:
            assert result.derivations[spec.fact].flag_ids == tuple(f.id for f in spec.flags)


def test_no_source_name_in_table() -> None:
    """No memo label or flag text contains the TEST record's search term."""
    terms = record().search_terms
    for spec in FACT_SPECS:
        texts = [spec.memo_label, *(flag.text for flag in spec.flags)]
        assert not any(term in text.lower() for term in terms for text in texts)


# ---- Unassessed paths ---------------------------------------------------------------------


def edges_of(result: FactSet) -> list[list[tuple[str, str]]]:
    """Each unassessed path as a list of (edge id, kind)."""
    return [[(e.id, e.kind) for e in path.edges] for path in result.unassessed_paths]


def test_no_unassessed_paths_when_every_connection_is_explained() -> None:
    """The only link to src is a TRUE fact's path: nothing is left."""
    result = _true_outputs().derive()
    assert result.unassessed_paths == ()
    assert result.unassessed_truncated is False


def test_owns_only_link_is_reported() -> None:
    """src owns ven: the shortest route sw-ven-src is reported, with each edge's kind.

    [e-dev, e-own] and [e-prov, e-own] tie on length; sorted edge ids pick e-dev. The
    provided_by route is then gone, because its owns edge was removed.
    """
    result = base().edge("e-own", "owns", "src", "ven").derive()
    assert edges_of(result) == [[("e-dev", "developed_by"), ("e-own", "owns")]]
    assert result.unassessed_truncated is False


def test_unassessed_paths_truncate_at_20() -> None:
    """21 separate routes: 20 are reported and truncation is flagged; no edge repeats."""
    case = Case().node("sw", "software").node("src", "entity").match("m-src", "src")
    for i in range(21):
        entity = f"v{i:02d}"
        case.node(entity, "entity")
        case.edge(f"e-prov-{entity}", "provided_by", "sw", entity)
        case.edge(f"e-own-{entity}", "owns", entity, "src")
    result = case.derive()
    assert len(result.unassessed_paths) == 20
    assert result.unassessed_truncated is True
    ids = [e.id for path in result.unassessed_paths for e in path.edges]
    assert len(ids) == len(set(ids))
    assert edges_of(result)[0] == [("e-prov-v00", "provided_by"), ("e-own-v00", "owns")]


def test_reported_paths_share_no_edges() -> None:
    """Routes sharing an edge are not all reported.

    [e-dev, e-own-src-ven] is reported first; [e-prov, e-own-src-ven] shares its owns edge
    and is not reported; the route through x uses fresh edges and is.
    """
    case = base().node("x", "entity")
    case.edge("e-own-x-ven", "owns", "x", "ven")
    case.edge("e-own-src-x", "owns", "src", "x")
    case.edge("e-own-src-ven", "owns", "src", "ven")
    paths = edges_of(case.derive())
    ids = [edge_id for path in paths for edge_id, _ in path]
    assert len(ids) == len(set(ids))
    assert paths == [
        [("e-dev", "developed_by"), ("e-own-src-ven", "owns")],
        [("e-prov", "provided_by"), ("e-own-x-ven", "owns"), ("e-own-src-x", "owns")],
    ]


def test_affiliate_true_path_edges_are_removed() -> None:
    """An affiliate TRUE fact's P edge and controls chain are removed before the search."""
    case = base().edge("e-ctl", "controls", "src", "ven")
    result = case.derive()
    assert result.facts[PROVIDED_AFF].value is TRUE
    assert result.facts[DEVELOPED_AFF].value is TRUE
    assert result.unassessed_paths == ()


# ---- Owners, funders and supporters coverage (DS4b-core: D104, D105) --------------------

OLD_SCOPES = ("lineage", "developers", "providers", "controllers")
NEW_SCOPES = ("owners", "funders", "supporters")


def mixed(new_coverage: str = "upstream", with_new: bool = True) -> Case:
    """A graph mixing lineage, owns, controls, funds and supports edges around ven.

    Owners of ven: a, then b above a. Controllers: c, then d above c. Funders: f (traced
    through t), then g above f. Supporters: h (traced through t), then c above h. t appears
    only in through lists. with_new=False leaves out the funds and supports edges and the
    owners, funders and supporters attestations.
    """
    case = Case().node("sw", "software").node("m1", "model").node("m0", "model")
    for entity in ("ven", "a", "b", "c", "d", "f", "g", "h", "t"):
        case.node(entity, "entity")
    (
        case.edge("e-inc", "incorporates", "sw", "m1")
        .edge("e-der", "derived_from", "m1", "m0")
        .edge("e-dev", "developed_by", "sw", "ven")
        .edge("e-prov", "provided_by", "sw", "ven")
        .edge("e-dev-m0", "developed_by", "m0", "a")
        .edge("e-own-a-ven", "owns", "a", "ven")
        .edge("e-own-b-a", "owns", "b", "a")
        .edge("e-ctl-c-ven", "controls", "c", "ven")
        .edge("e-ctl-d-c", "controls", "d", "c")
        .att("att-lin", "lineage", "sw")
        .att("att-dev", "developers", "sw")
        .att("att-prov", "providers", "sw")
        .att("att-ctl", "controllers", "ven")
    )
    if with_new:
        (
            case.edge("e-fund-f-ven", "funds", "f", "ven", through=("t",))
            .edge("e-fund-g-f", "funds", "g", "f")
            .edge("e-sup-h-ven", "supports", "h", "ven", through=("t",))
            .edge("e-sup-c-h", "supports", "c", "h")
            .att("att-own", "owners", "ven", coverage=new_coverage)
            .att("att-fund", "funders", "ven", coverage=new_coverage)
            .att("att-sup", "supporters", "ven", coverage=new_coverage)
        )
    return case


def covered(case: Case) -> dict[str, set[str]]:
    """Scope -> the set of nodes it covers."""
    return {scope: set(nodes) for scope, nodes in scope_coverage(case.graph()).items()}


def test_new_scopes_direct_cover_only_the_subject() -> None:
    """direct owners, funders and supporters cover exactly the subject entity."""
    result = covered(mixed(new_coverage="direct"))
    for scope in NEW_SCOPES:
        assert result[scope] == {"ven"}, scope


def test_new_scopes_upstream_walk_their_own_kind_only() -> None:
    """upstream walks backwards over the scope's own edge kind and nothing else (D104)."""
    result = covered(mixed())
    assert result["owners"] == {"ven", "a", "b"}
    assert result["funders"] == {"ven", "f", "g"}
    assert result["supporters"] == {"ven", "h", "c"}
    assert result["controllers"] == {"ven", "c", "d"}


def test_new_scopes_cover_strongest_attestation() -> None:
    """Each covered node maps to the scope's attestation, as for the existing scopes."""
    coverage = scope_coverage(mixed().graph())
    assert {node: att.id for node, att in coverage["owners"].items()} == {
        "ven": "att-own",
        "a": "att-own",
        "b": "att-own",
    }


def test_through_only_entity_is_never_covered() -> None:
    """An entity named only in a through list is covered by no scope (D104)."""
    for coverage in ("upstream", "direct"):
        result = covered(mixed(new_coverage=coverage))
        for scope, nodes in result.items():
            assert "t" not in nodes, (coverage, scope)


def test_existing_scope_coverage_unchanged_by_new_edges() -> None:
    """lineage, developers, providers and controllers cover the same nodes as without them."""
    with_new = scope_coverage(mixed().graph())
    without = scope_coverage(mixed(with_new=False).graph())
    for scope in OLD_SCOPES:
        assert {n: a.id for n, a in with_new[scope].items()} == {
            n: a.id for n, a in without[scope].items()
        }, scope
    assert set(without["lineage"]) == {"sw", "m1", "m0"}
    assert set(without["controllers"]) == {"ven", "c", "d"}


def test_derive_facts_unchanged_by_new_scopes_and_edges() -> None:
    """derive_facts runs with the new scopes present, and its facts do not move (D105)."""
    plain = base().derive()
    extended = (
        base()
        .node("fun", "entity")
        .node("sup", "entity")
        .node("via", "entity")
        .edge("e-fund", "funds", "fun", "ven", through=("via",))
        .edge("e-sup", "supports", "sup", "ven")
        .edge("e-fund-src", "funds", "src", "fun")
        .att("att-own", "owners", "ven")
        .att("att-fund", "funders", "ven")
        .att("att-sup", "supporters", "src", coverage="direct")
        .derive()
    )
    assert extended.facts == plain.facts

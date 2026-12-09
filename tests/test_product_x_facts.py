"""Tests for the graph-to-facts mapping on Product X (DS3b, D75-D83).

Base Product X: graph, matches, the DHS excluded-source record and the agency-it setting.
Each variant is built from the base by one change. No legal result is computed here.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import RECORDS_TODAY

from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade, Graph, load_graph
from downstream.excluded_sources import ExcludedSource, load_excluded_sources, load_matches
from downstream.facts import SUPPLIED_FACTS, FactGap, FactSet, derive_facts
from downstream.settings import load_setting_file

TODAY = date(2026, 11, 29)
REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "examples" / "product-x"
DHS_RECORD_ID = "us-dhs-2026-01-named-source"

DECLARED = EvidenceGrade.DECLARED
DOCUMENTED = EvidenceGrade.DOCUMENTED
TRUE, FALSE, UNKNOWN = TriValue.TRUE, TriValue.FALSE, TriValue.UNKNOWN

OUTPUTS = "software.lineage_to_named_source_includes_training_on_outputs"
DISTILLATION = "software.lineage_to_named_source_includes_distillation"
TOOL = "software.lineage_to_named_source_includes_tool_use"
CODE = "software.lineage_to_named_source_includes_code_use"
DATASET = "software.lineage_to_named_source_includes_dataset_training"
INC_DERIVED = "software.incorporates_model_derived_from_named_source_model"
PROVIDED_AFF = "software.provided_by_affiliate_of_named_source"
DEVELOPED_AFF = "software.developed_by_affiliate_of_named_source"

READING_A_FACTS = (
    "software.provided_by_named_source",
    "software.developed_by_named_source",
    PROVIDED_AFF,
    DEVELOPED_AFF,
    "software.incorporates_named_source_model",
    INC_DERIVED,
    "software.is_third_party_implementation_of_named_source_model",
    "software.incorporates_named_source_software",
)
READING_B_FALSE_FACTS = (DISTILLATION, TOOL, CODE, DATASET)

BASE_EXPECTED: dict[str, Fact] = {
    OUTPUTS: Fact(value=TRUE, grade=DECLARED),
    "software.provided_by_named_source": Fact(value=FALSE, grade=DECLARED),
    PROVIDED_AFF: Fact(value=FALSE, grade=DECLARED),
    DEVELOPED_AFF: Fact(value=FALSE, grade=DECLARED),
    "software.developed_by_named_source": Fact(value=FALSE, grade=DOCUMENTED),
    "software.incorporates_named_source_model": Fact(value=FALSE, grade=DOCUMENTED),
    INC_DERIVED: Fact(value=FALSE, grade=DOCUMENTED),
    "software.incorporates_named_source_software": Fact(value=FALSE, grade=DOCUMENTED),
    "software.is_third_party_implementation_of_named_source_model": Fact(
        value=FALSE, grade=DOCUMENTED
    ),
    DISTILLATION: Fact(value=FALSE, grade=DOCUMENTED),
    TOOL: Fact(value=FALSE, grade=DOCUMENTED),
    CODE: Fact(value=FALSE, grade=DOCUMENTED),
    DATASET: Fact(value=FALSE, grade=DOCUMENTED),
    "context.civilian_agency_it_or_procurement": Fact(value=TRUE, grade=DECLARED),
    "context.nss_or_sci_system": Fact(value=FALSE, grade=DECLARED),
    "context.used_to_provide_to_civilian_agencies": Fact(value=TRUE, grade=DECLARED),
}


def dhs_record() -> ExcludedSource:
    """The DHS excluded-source record from data/excluded-sources."""
    pack = load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    )
    return next(r for r in pack.records if r.id == DHS_RECORD_ID)


def base_data() -> dict[str, Any]:
    """Product X's graph as plain data, ready to change and rebuild."""
    return load_graph(EXAMPLE / "graph.yaml").model_dump(by_alias=True, mode="json")


def evidence(grade: str = "documented") -> dict[str, Any]:
    """A synthetic evidence block for variant additions."""
    return {
        "grade": grade,
        "source_ref": "synthetic: variant",
        "recorded_by": "user",
        "recorded_on": "2026-11-29",
    }


def derive(data: dict[str, Any] | None = None) -> FactSet:
    """derive_facts for product-x on the base files, with the graph rebuilt from data."""
    graph = Graph.model_validate(data) if data is not None else load_graph(EXAMPLE / "graph.yaml")
    record = dhs_record()
    matches = load_matches(
        EXAMPLE / "matches.yaml",
        graph,
        load_excluded_sources(
            REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
        ).records,
    )
    setting = load_setting_file(EXAMPLE / "setting-agency-it.yaml", graph, TODAY, SUPPLIED_FACTS)
    return derive_facts(graph, "product-x", matches, record, setting)


@pytest.fixture(scope="module")
def base() -> FactSet:
    """The base Product X result."""
    return derive()


# ---- Base ----------------------------------------------------------------------------


def test_base_values_and_grades(base: FactSet) -> None:
    """Every fact's value and grade on base Product X."""
    assert base.facts == BASE_EXPECTED


def test_base_training_on_outputs_derivation(base: FactSet) -> None:
    """The one TRUE derived fact: its path, match and length."""
    derivation = base.derivations[OUTPUTS]
    assert derivation.path == ("e-incorporates", "e-trained-on-output", "e-dev-teacher")
    assert derivation.match_id == "m-source-co-dhs"
    assert derivation.path_length == 3


def test_base_no_unassessed_paths(base: FactSet) -> None:
    """Every connection to source-co is explained by a TRUE fact's path."""
    assert base.unassessed_paths == ()
    assert base.unassessed_truncated is False


# ---- Variants -------------------------------------------------------------------------


def test_variant_named_source_tool(base: FactSet) -> None:
    """component-m developed with a software tool developed by source-co."""
    data = base_data()
    data["nodes"].append(
        {"id": "tool-s", "kind": "software", "form": "library", "evidence": evidence()}
    )
    data["edges"] += [
        {
            "id": "e-tool",
            "kind": "developed_with_tool",
            "from": "component-m",
            "to": "tool-s",
            "evidence": evidence(),
        },
        {
            "id": "e-dev-tool",
            "kind": "developed_by",
            "from": "tool-s",
            "to": "source-co",
            "evidence": evidence(),
        },
    ]
    result = derive(data)
    assert result.facts[TOOL] == Fact(value=TRUE, grade=DOCUMENTED)
    assert result.derivations[TOOL].path == ("e-incorporates", "e-tool", "e-dev-tool")
    for fact in READING_A_FACTS:
        assert result.facts[fact] == base.facts[fact], fact


def direct_lineage_data(subjects: tuple[str, ...]) -> dict[str, Any]:
    """Base data with att-lineage replaced by direct lineage attestations on subjects."""
    data = base_data()
    data["attestations"] = [a for a in data["attestations"] if a["id"] != "att-lineage"]
    data["attestations"] += [
        {
            "id": f"att-lineage-{subject}",
            "scope": "lineage",
            "subject": subject,
            "coverage": "direct",
            "evidence": evidence(),
        }
        for subject in subjects
    ]
    return data


def test_variant_direct_lineage_attestations(base: FactSet) -> None:
    """Direct lineage attestations on all four nodes: same result; without teacher-t, the
    broad-interpretation FALSE facts become UNKNOWN naming teacher-t."""
    four = ("product-x", "component-m", "base-b", "teacher-t")
    assert derive(direct_lineage_data(four)).facts == base.facts
    result = derive(direct_lineage_data(four[:3]))
    for fact in READING_B_FALSE_FACTS:
        assert result.facts[fact] == Fact(value=UNKNOWN, grade=None), fact
        assert result.derivations[fact].fact_gaps == (
            FactGap(code="not_attested", slots={"node": "teacher-t", "scope": "lineage"}),
        )
    for fact in READING_A_FACTS:
        assert result.facts[fact] == base.facts[fact], fact
    assert result.facts[OUTPUTS] == Fact(value=TRUE, grade=DECLARED)


def test_variant_owns_edge_to_vendor(base: FactSet) -> None:
    """source-co owns part of vendor-co: affiliate facts unchanged, the stake is listed.

    The provided_by route is not reported because it shares the owns edge with the reported
    path (reported paths share no edges).
    """
    data = base_data()
    data["edges"].append(
        {
            "id": "e-own-source",
            "kind": "owns",
            "from": "source-co",
            "to": "vendor-co",
            "percent": "10",
            "basis": "equity",
            "evidence": evidence(),
        }
    )
    result = derive(data)
    assert result.facts[PROVIDED_AFF] == base.facts[PROVIDED_AFF]
    assert result.facts[DEVELOPED_AFF] == base.facts[DEVELOPED_AFF]
    paths = [[(e.id, e.kind) for e in path.edges] for path in result.unassessed_paths]
    assert paths == [[("e-dev-product", "developed_by"), ("e-own-source", "owns")]]
    assert result.unassessed_truncated is False


def test_variant_second_path_to_teacher() -> None:
    """A documented distilled_from edge to teacher-t: distillation TRUE/documented, while
    training on outputs stays TRUE/declared."""
    data = base_data()
    data["edges"].append(
        {
            "id": "e-distilled",
            "kind": "distilled_from",
            "from": "component-m",
            "to": "teacher-t",
            "evidence": evidence(),
        }
    )
    result = derive(data)
    assert result.facts[DISTILLATION] == Fact(value=TRUE, grade=DOCUMENTED)
    assert result.derivations[DISTILLATION].path == (
        "e-incorporates",
        "e-distilled",
        "e-dev-teacher",
    )
    assert result.facts[OUTPUTS] == Fact(value=TRUE, grade=DECLARED)


def test_variant_four_step_lineage_path() -> None:
    """base-b derived from a model developed by source-co: a four-edge path."""
    data = base_data()
    data["nodes"].append({"id": "root-r", "kind": "model", "evidence": evidence()})
    data["edges"] += [
        {
            "id": "e-root",
            "kind": "derived_from",
            "from": "base-b",
            "to": "root-r",
            "method": "fine_tune",
            "evidence": evidence(),
        },
        {
            "id": "e-dev-root",
            "kind": "developed_by",
            "from": "root-r",
            "to": "source-co",
            "evidence": evidence(),
        },
    ]
    derivation = derive(data).derivations[INC_DERIVED]
    assert derivation.value is TRUE
    assert derivation.grade is DOCUMENTED
    assert derivation.path == ("e-incorporates", "e-fine-tune", "e-root", "e-dev-root")
    assert derivation.path_length == 4

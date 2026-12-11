"""Tests for the EU fact specs, cited thresholds and EU mapping (DS5b-rule step 1).

Synthetic fixtures only (tests/fixtures/eu/: test- ids, example.org source refs). The
mapping turns a graph, a model subject and a loaded model-facts file into the EU facts;
no rule is evaluated here and no legal result is computed.
"""

from __future__ import annotations

import decimal
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from quote_hash import extract_text
from test_facts import base

from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade, Graph, load_graph
from downstream.eu_facts import (
    FLAG_PROVIDER_SERVICE_MODIFICATION,
    EuDerivation,
    EuFactSet,
    derive_eu_model_facts,
    exceeds_one_third,
)
from downstream.facts import (
    ALL_FACT_SPECS,
    EU_FACT_SPECS,
    FACT_SPECS,
    FACT_TABLES,
    GENERAL_PURPOSE_THRESHOLD,
    HIGH_IMPACT_THRESHOLD,
    MODEL_SUPPLIED_FACTS,
    ONE_THIRD_DIVISOR,
    SUPPLIED_FACTS,
    ComputeComparison,
    DeveloperDistinct,
    FactsError,
    ModelSupplied,
)
from downstream.model_facts import (
    ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED,
    LoadedModelFacts,
    load_model_facts_file,
)
from downstream.settings import SettingValue

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "eu"
TODAY = date(2026, 11, 30)

TRUE, FALSE, UNKNOWN = TriValue.TRUE, TriValue.FALSE, TriValue.UNKNOWN
DECLARED = EvidenceGrade.DECLARED
DOCUMENTED = EvidenceGrade.DOCUMENTED
VERIFIED = EvidenceGrade.VERIFIED

K1 = "model.original_compute_communicated_or_published"
K2 = "model.original_compute_estimated_by_modifier"
PROXY = "model.original_has_systemic_risk"
ORIGINAL = "model.modification_compute_over_one_third_original"
HIGH = "model.modification_compute_over_one_third_high_impact_threshold"
GENERAL = "model.modification_compute_over_one_third_general_purpose_threshold"
COMPARISONS = (ORIGINAL, HIGH, GENERAL)
DISTINCT = "model.developer_distinct_from_original_developer"
DIFFERENT = "model.developer_different_entity_from_original_developer"
EIGHT = (K1, K2, PROXY, ORIGINAL, HIGH, GENERAL, DISTINCT, DIFFERENT)

# The approved memo labels (L1-L8), exact.
LABELS = {
    K1: "Original model's training compute communicated to the modifier or published",
    K2: (
        "Modifier holds an estimate of the original model's training compute (Annex to the"
        " guidelines, Sections A.1 and A.2)"
    ),
    PROXY: (
        "Original model designated by the Commission under Article 52, or considered a"
        " general-purpose AI model with systemic risk under Article 52(3) (proxy)"
    ),
    ORIGINAL: "Modification's training compute over a third of the original model's",
    HIGH: (
        "Modification's training compute over a third of 10^25 FLOP (replacement threshold,"
        " original model with systemic risk)"
    ),
    GENERAL: (
        "Modification's training compute over a third of 10^23 FLOP (replacement threshold,"
        " original model without systemic risk)"
    ),
    DISTINCT: (
        "Developer of the modified model distinct from the original model's developer, with no"
        " recorded control relationship (proxy)"
    ),
    DIFFERENT: (
        "Developer of the modified model a different entity from the original model's developer"
        " (proxy)"
    ),
}


# ---- Helpers ----------------------------------------------------------------------------


def cases_graph() -> Graph:
    """tests/fixtures/eu/graph-cases.yaml."""
    return load_graph(FIXTURES / "graph-cases.yaml")


def no_facts(subject: str) -> LoadedModelFacts:
    """A model-facts result with no fact recorded."""
    return LoadedModelFacts(subject=subject, facts={})


def run(graph: Graph, subject: str) -> EuFactSet:
    """The mapping for subject with no supplied fact recorded."""
    return derive_eu_model_facts(graph, subject, no_facts(subject))


def evidence(grade: str = "documented") -> dict[str, Any]:
    """A synthetic evidence block."""
    return {
        "grade": grade,
        "source_ref": "synthetic: https://example.org/test",
        "recorded_by": "user",
        "recorded_on": date(2026, 11, 1),
    }


def pair_graph(original: int | None, modification: int | None) -> Graph:
    """test-mod derived from test-orig, with the two figures given (None: no figure)."""
    orig: dict[str, Any] = {"id": "test-orig", "kind": "model", "evidence": evidence()}
    if original is not None:
        orig["training_compute"] = {
            "flop": original,
            "measure": "parameter_updates",
            "basis": "published",
            "evidence": evidence("declared"),
        }
    edge: dict[str, Any] = {
        "id": "e-mod",
        "kind": "derived_from",
        "from": "test-mod",
        "to": "test-orig",
        "method": "fine_tune",
        "evidence": evidence(),
    }
    if modification is not None:
        edge["compute"] = {
            "flop": modification,
            "measure": "parameter_updates",
            "evidence": evidence("verified"),
        }
    return Graph.model_validate(
        {
            "schema_version": 1,
            "graph_id": "test-eu-pair",
            "nodes": [orig, {"id": "test-mod", "kind": "model", "evidence": evidence()}],
            "edges": [edge],
        }
    )


def value(graph: Graph, fact: str) -> TriValue:
    """The value of one fact for test-mod."""
    return run(graph, "test-mod").facts[fact].value


# ---- Cited thresholds (D29, D129) ----------------------------------------------------------


def test_threshold_constants() -> None:
    """The three constants hold the approved P1 data."""
    assert ONE_THIRD_DIVISOR.value == Decimal(3)
    assert ONE_THIRD_DIVISOR.citation == (
        "Commission GPAI guidelines, C(2025) 7719 final, paras 60 and 61"
    )
    assert ONE_THIRD_DIVISOR.extract_heading == "Guidelines para 60"
    assert ONE_THIRD_DIVISOR.printed == (
        "greater than a third of the training compute of the original model"
    )
    assert HIGH_IMPACT_THRESHOLD.value == Decimal(10**25)
    assert HIGH_IMPACT_THRESHOLD.citation == (
        "Regulation (EU) 2024/1689, Art. 51(2), as referred to in Commission GPAI guidelines,"
        " para 61"
    )
    assert HIGH_IMPACT_THRESHOLD.extract_heading == "AI Act Art. 51(2)"
    assert HIGH_IMPACT_THRESHOLD.printed == "greater than 10^25"
    assert GENERAL_PURPOSE_THRESHOLD.value == Decimal(10**23)
    assert GENERAL_PURPOSE_THRESHOLD.citation == (
        "Commission GPAI guidelines, C(2025) 7719 final, para 17, as referred to in para 61"
    )
    assert GENERAL_PURPOSE_THRESHOLD.extract_heading == "Guidelines para 17"
    assert GENERAL_PURPOSE_THRESHOLD.printed == "greater than 10^23 FLOP"


@pytest.mark.parametrize(
    "threshold", [ONE_THIRD_DIVISOR, HIGH_IMPACT_THRESHOLD, GENERAL_PURPOSE_THRESHOLD]
)
def test_printed_is_in_its_extract(threshold: Any) -> None:
    """Each constant's printed words appear in the Text of its extract heading's entry."""
    assert threshold.printed in extract_text(threshold.extract_heading)


def test_exceeds_one_third_is_strict() -> None:
    """Greater than, never at least: exactly a third is not over it."""
    assert exceeds_one_third(Decimal(10**24), Decimal(3 * 10**24)) is False
    assert exceeds_one_third(Decimal(10**24 + 1), Decimal(3 * 10**24)) is True


def test_exceeds_one_third_beyond_28_digits() -> None:
    """A 41-digit figure is compared exactly; the default 28-digit context would round it."""
    modification = Decimal(10**40 + 1)
    figure = Decimal(3 * 10**40 + 2)
    with decimal.localcontext(decimal.Context(prec=28)):
        assert (Decimal(3) * modification > figure) is False  # the rounding this avoids
    assert exceeds_one_third(modification, figure) is True
    assert exceeds_one_third(Decimal(10**40), Decimal(3 * 10**40)) is False


def test_exceeds_one_third_leaves_the_context_alone() -> None:
    """The comparison runs in a local context; the caller's context is unchanged."""
    before = decimal.getcontext().copy()
    exceeds_one_third(Decimal(10**40 + 1), Decimal(3 * 10**40 + 2))
    after = decimal.getcontext()
    assert (after.prec, after.traps) == (before.prec, before.traps)


# ---- Fact specs -------------------------------------------------------------------------------


def test_eu_fact_specs() -> None:
    """Eight facts in B order with the two DS5c facts last (narrow, then broad), the approved
    memo labels, no fact-level flags, and the pattern types: three model-supplied facts, three
    comparisons and two developer-distinct facts, one reading control and one not."""
    assert tuple(spec.fact for spec in EU_FACT_SPECS) == EIGHT
    for spec in EU_FACT_SPECS:
        assert spec.memo_label == LABELS[spec.fact], spec.fact
        assert spec.flags == (), spec.fact
    patterns = {spec.fact: spec.pattern for spec in EU_FACT_SPECS}
    assert all(isinstance(patterns[f], ModelSupplied) for f in (K1, K2, PROXY))
    assert patterns[ORIGINAL] == ComputeComparison(against="original")
    assert patterns[HIGH] == ComputeComparison(against="high_impact_threshold")
    assert patterns[GENERAL] == ComputeComparison(against="general_purpose_threshold")
    assert patterns[DISTINCT] == DeveloperDistinct(reads_control=True)
    assert patterns[DIFFERENT] == DeveloperDistinct(reads_control=False)


def test_k1_name_is_the_loader_constant() -> None:
    """The K1 spec's fact equals model_facts.ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED."""
    assert EU_FACT_SPECS[0].fact == ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED


def test_eu_specs_join_all_fact_specs_but_no_table() -> None:
    """EU_FACT_SPECS is in ALL_FACT_SPECS (last) and in no FACT_TABLES entry."""
    assert ALL_FACT_SPECS[-len(EU_FACT_SPECS) :] == EU_FACT_SPECS
    tabled = {spec.fact for table in FACT_TABLES.values() for spec in table}
    assert not tabled & set(EIGHT)


def test_supplied_facts_unchanged() -> None:
    """SUPPLIED_FACTS is exactly the nine context facts it held before DS5b-rule."""
    assert SUPPLIED_FACTS == frozenset(
        {
            "context.civilian_agency_it_or_procurement",
            "context.civilian_nss",
            "context.dod_contract_performance_use",
            "context.dod_system_or_device",
            "context.dow_system",
            "context.federal_contract_performance",
            "context.nss_or_sci_system",
            "context.sci_system",
            "context.used_to_provide_to_civilian_agencies",
        }
    )


def test_model_supplied_facts() -> None:
    """MODEL_SUPPLIED_FACTS is exactly K1, K2 and the proxy."""
    assert MODEL_SUPPLIED_FACTS == frozenset({K1, K2, PROXY})


def test_derive_facts_refuses_other_patterns(monkeypatch: pytest.MonkeyPatch) -> None:
    """derive_facts derives no EU pattern: a table holding one is refused with FactsError."""
    for spec in (EU_FACT_SPECS[0], EU_FACT_SPECS[3]):
        monkeypatch.setitem(FACT_TABLES, ("TEST", "entity"), (*FACT_SPECS, spec))
        with pytest.raises(FactsError) as excinfo:
            base().derive()
        assert excinfo.value.problems == (
            f"{spec.fact}: pattern {spec.pattern.type} is not derived by derive_facts",
        )


# ---- The mapping: supplied facts ------------------------------------------------------------


def test_supplied_facts_come_from_the_file_unchanged() -> None:
    """Each recorded fact keeps its value and grade, and its derivation carries its evidence."""
    graph = cases_graph()
    loaded = load_model_facts_file(
        FIXTURES / "model-facts-recorded.yaml", graph, TODAY, MODEL_SUPPLIED_FACTS
    )
    result = derive_eu_model_facts(graph, "test-mod-ok", loaded)
    assert result.facts[K1] == Fact(value=TRUE, grade=DOCUMENTED)
    assert result.facts[K2] == Fact(value=FALSE, grade=DECLARED)
    assert result.facts[PROXY] == Fact(value=FALSE, grade=VERIFIED)
    for fact in (K1, K2, PROXY):
        derivation = result.derivations[fact]
        assert derivation.evidence == loaded.facts[fact].evidence
        assert (derivation.edge_id, derivation.original_id, derivation.unknown_reason) == (
            None,
            None,
            None,
        )


def test_supplied_facts_left_out_are_unknown() -> None:
    """A fact the file leaves out is UNKNOWN, no grade, reason not_recorded."""
    graph = cases_graph()
    loaded = load_model_facts_file(
        FIXTURES / "model-facts-empty.yaml", graph, TODAY, MODEL_SUPPLIED_FACTS
    )
    result = derive_eu_model_facts(graph, "test-mod-ok", loaded)
    for fact in (K1, K2, PROXY):
        assert result.facts[fact] == Fact(value=UNKNOWN, grade=None)
        assert result.derivations[fact] == EuDerivation(
            fact=fact, value=UNKNOWN, grade=None, unknown_reason="not_recorded"
        )


def test_every_fact_is_emitted_once() -> None:
    """The result holds exactly the eight facts, each with its derivation."""
    result = run(cases_graph(), "test-mod-ok")
    assert set(result.facts) == set(result.derivations) == set(EIGHT)
    assert all(result.derivations[f].fact == f for f in EIGHT)


# ---- The mapping: comparisons --------------------------------------------------------------


def test_comparisons_record_edge_original_and_weakest_grade() -> None:
    """test-mod-ok: 3 x 2e22 against 3e24, 1e25 and 1e23, all FALSE. Each derivation names
    the edge and the original model. The original comparison is graded at the weakest of
    the edge (documented), the modification figure (verified) and the original's figure
    (declared); the threshold comparisons at the weakest of the edge and the modification
    figure."""
    result = run(cases_graph(), "test-mod-ok")
    assert result.derivations[ORIGINAL] == EuDerivation(
        fact=ORIGINAL, value=FALSE, grade=DECLARED, edge_id="e-ok", original_id="test-orig"
    )
    for fact in (HIGH, GENERAL):
        assert result.derivations[fact] == EuDerivation(
            fact=fact, value=FALSE, grade=DOCUMENTED, edge_id="e-ok", original_id="test-orig"
        )


@pytest.mark.parametrize("subject", ["test-mod-two", "test-mod-zero"])
def test_no_single_derived_from_edge(subject: str) -> None:
    """Two derived_from edges, or none (only distillation and training on outputs): all three
    comparisons UNKNOWN, reason no_single_derived_from_edge, no edge or original named."""
    result = run(cases_graph(), subject)
    for fact in COMPARISONS:
        assert result.derivations[fact] == EuDerivation(
            fact=fact, value=UNKNOWN, grade=None, unknown_reason="no_single_derived_from_edge"
        )


def test_no_modification_figure() -> None:
    """No compute on the edge: all three comparisons UNKNOWN, no_modification_compute."""
    result = run(cases_graph(), "test-mod-nofig")
    for fact in COMPARISONS:
        assert result.derivations[fact] == EuDerivation(
            fact=fact,
            value=UNKNOWN,
            grade=None,
            edge_id="e-nofig",
            original_id="test-orig",
            unknown_reason="no_modification_compute",
        )


def test_no_original_figure() -> None:
    """No training_compute on the original: the original comparison UNKNOWN
    (no_original_training_compute); the thresholds still compare 3 x 5e22."""
    result = run(cases_graph(), "test-mod-noorig")
    assert result.derivations[ORIGINAL] == EuDerivation(
        fact=ORIGINAL,
        value=UNKNOWN,
        grade=None,
        edge_id="e-noorig",
        original_id="test-orig-none",
        unknown_reason="no_original_training_compute",
    )
    assert result.facts[HIGH] == Fact(value=FALSE, grade=DOCUMENTED)
    assert result.facts[GENERAL] == Fact(value=TRUE, grade=DOCUMENTED)


def test_measure_mismatch() -> None:
    """parameter_updates against cumulative: the original comparison UNKNOWN
    (measure_mismatch); the thresholds use the modification's figure as recorded."""
    result = run(cases_graph(), "test-mod-mismatch")
    assert result.derivations[ORIGINAL] == EuDerivation(
        fact=ORIGINAL,
        value=UNKNOWN,
        grade=None,
        edge_id="e-mismatch",
        original_id="test-orig-cum",
        unknown_reason="measure_mismatch",
    )
    assert result.facts[HIGH].value is FALSE
    assert result.facts[GENERAL].value is TRUE


def test_unknown_reasons_are_distinct() -> None:
    """No single edge, missing figures and a measure mismatch give four different codes."""
    graph = cases_graph()
    reasons = {
        subject: run(graph, subject).derivations[ORIGINAL].unknown_reason
        for subject in ("test-mod-two", "test-mod-nofig", "test-mod-noorig", "test-mod-mismatch")
    }
    assert reasons == {
        "test-mod-two": "no_single_derived_from_edge",
        "test-mod-nofig": "no_modification_compute",
        "test-mod-noorig": "no_original_training_compute",
        "test-mod-mismatch": "measure_mismatch",
    }


def test_immediate_parent_counts_not_grandparent() -> None:
    """test-leaf (5e23) is compared with its parent test-mid (3e24: FALSE), not with the
    grandparent test-grand (1e21, which would give TRUE)."""
    derivation = run(cases_graph(), "test-leaf").derivations[ORIGINAL]
    assert (derivation.value, derivation.edge_id, derivation.original_id) == (
        FALSE,
        "e-leaf-mid",
        "test-mid",
    )


def test_trained_on_output_of_edge_not_counted() -> None:
    """test-mod-outputs has one derived_from edge and one trained_on_output_of edge to a model
    with a cumulative figure: only the derived_from edge is read (3 x 1.2e24 over 3e24)."""
    derivation = run(cases_graph(), "test-mod-outputs").derivations[ORIGINAL]
    assert (derivation.value, derivation.edge_id, derivation.original_id) == (
        TRUE,
        "e-outputs-derived",
        "test-orig",
    )


# ---- Boundaries, as integer pairs ------------------------------------------------------------


def test_boundary_against_the_original() -> None:
    """Exactly a third of 3e24 (1e24) is FALSE; one FLOP more is TRUE."""
    assert value(pair_graph(3 * 10**24, 10**24), ORIGINAL) is FALSE
    assert value(pair_graph(3 * 10**24, 10**24 + 1), ORIGINAL) is TRUE


@pytest.mark.parametrize(
    ("fact", "below", "above"),
    [
        (HIGH, 3_333_333_333_333_333_333_333_333, 3_333_333_333_333_333_333_333_334),
        (GENERAL, 33_333_333_333_333_333_333_333, 33_333_333_333_333_333_333_334),
    ],
)
def test_boundary_against_the_replacement_thresholds(fact: str, below: int, above: int) -> None:
    """No integer is exactly a third of 10^25 or 10^23: the integers either side of it."""
    assert value(pair_graph(None, below), fact) is FALSE
    assert value(pair_graph(None, above), fact) is TRUE


# ---- YAML forms -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("subject", "flop", "original", "high", "general"),
    [
        ("test-form-a", Decimal("1E+24"), FALSE, FALSE, TRUE),  # 1e24
        ("test-form-b", Decimal("1.0E+24"), FALSE, FALSE, TRUE),  # 1.0e+24
        ("test-form-c", Decimal("1E+24"), FALSE, FALSE, TRUE),  # "1e24"
        ("test-form-d", Decimal("1000000000000000000000000"), FALSE, FALSE, TRUE),
        ("test-form-e", Decimal("3.0E+24"), TRUE, FALSE, TRUE),  # 3.0e24
    ],
)
def test_yaml_forms(
    subject: str, flop: Decimal, original: TriValue, high: TriValue, general: TriValue
) -> None:
    """Each YAML form reads as its exact Decimal and gives its exact comparison: a figure of
    exactly a third of 3e24 is FALSE whatever its form."""
    graph = load_graph(FIXTURES / "graph-yaml-forms.yaml")
    edge = next(e for e in graph.edges if e.from_ == subject)
    assert str(edge.compute.flop) == str(flop)  # type: ignore[union-attr]
    facts = run(graph, subject).facts
    assert (facts[ORIGINAL].value, facts[HIGH].value, facts[GENERAL].value) == (
        original,
        high,
        general,
    )


# ---- The provider-service flag (DS6c-fn13) ---------------------------------------------------

FLAG_ID = "provider_service_modification"

# The approved flag text (AM, 9 December 2026), exact.
FLAG_TEXT = (
    "Footnote 13 of the guidelines states that control over the model's weights may be an important"
    " factor in assessing whether the original provider or a downstream actor modifies a"
    ' general-purpose AI model, "for example, in case of fine-tuning via API". It is recorded that'
    " the modification was performed through a service that the provider of the original model"
    " offers. v0 does not assess whether the modification falls within that example or who controls"
    " the model's weights. How the modification was performed does not affect v0's results. v0"
    " expresses no view on whether the original provider or a downstream actor modifies the model."
)


def service_run(case: str, value: bool | None) -> EuFactSet:
    """The mapping for test-<case>-mod of graph-developers.yaml, with the provider-service
    input recorded as value (None: not recorded)."""
    subject = f"test-{case}-mod"
    entry = None
    if value is not None:
        entry = SettingValue.model_validate({"value": value, "evidence": evidence()})
    loaded = LoadedModelFacts(
        subject=subject, facts={}, modification_through_original_model_provider_service=entry
    )
    return derive_eu_model_facts(load_graph(FIXTURES / "graph-developers.yaml"), subject, loaded)


# case -> the values of the two developer facts (narrow, broad)
SERVICE_CASES = {
    "distinct": (TRUE, TRUE),
    "actrlb": (FALSE, TRUE),  # the narrow fact FALSE through a control link
    "same": (FALSE, FALSE),
    "noctrl": (UNKNOWN, TRUE),
    "nodevatt": (UNKNOWN, UNKNOWN),
}


def test_service_flag_text() -> None:
    """The flag's id and its approved text."""
    assert FLAG_PROVIDER_SERVICE_MODIFICATION.id == FLAG_ID
    assert FLAG_PROVIDER_SERVICE_MODIFICATION.text == FLAG_TEXT


def test_service_flag_quotation_is_in_its_extract() -> None:
    """The flag's one quotation is in the Text of the footnote 13, second-sentence entry."""
    quotation = "for example, in case of fine-tuning via API"
    assert FLAG_PROVIDER_SERVICE_MODIFICATION.text.split('"')[1::2] == [quotation]
    assert quotation in extract_text("Guidelines footnote 13, second sentence")


@pytest.mark.parametrize("case", list(SERVICE_CASES))
def test_service_input_true_flags_both_developer_facts(case: str) -> None:
    """Recorded true: both developer facts' derivations carry the flag, whatever their value;
    no other derivation does."""
    result = service_run(case, True)
    assert (result.facts[DISTINCT].value, result.facts[DIFFERENT].value) == SERVICE_CASES[case]
    assert {name: d.flag_ids for name, d in result.derivations.items()} == {
        name: (FLAG_ID,) if name in (DISTINCT, DIFFERENT) else () for name in EIGHT
    }


@pytest.mark.parametrize("value", [False, None])
@pytest.mark.parametrize("case", list(SERVICE_CASES))
def test_service_input_false_or_absent_gives_no_flag(case: str, value: bool | None) -> None:
    """Recorded false, or not recorded: no derivation carries a flag."""
    assert all(d.flag_ids == () for d in service_run(case, value).derivations.values())


@pytest.mark.parametrize("case", list(SERVICE_CASES))
def test_service_input_changes_only_the_flag_ids(case: str) -> None:
    """Recorded true, recorded false and not recorded give the same facts, and the same
    derivations apart from flag_ids."""
    absent = service_run(case, None)
    for value in (True, False):
        found = service_run(case, value)
        assert found.facts == absent.facts
        assert {
            name: d.model_copy(update={"flag_ids": ()}) for name, d in found.derivations.items()
        } == absent.derivations


# ---- Input check --------------------------------------------------------------------------


def test_refuses_a_model_facts_file_for_another_subject() -> None:
    """The model-facts subject must be the subject mapped."""
    with pytest.raises(FactsError) as excinfo:
        derive_eu_model_facts(cases_graph(), "test-mod-ok", no_facts("test-mod-nofig"))
    assert excinfo.value.problems == (
        "model facts are for test-mod-nofig, not for the subject test-mod-ok",
    )


@pytest.mark.parametrize(
    ("subject", "problem"),
    [
        ("test-entity", "subject test-entity has kind entity, not model"),
        ("test-missing", "subject test-missing does not exist in the graph"),
    ],
)
def test_refuses_a_subject_that_is_not_a_model(subject: str, problem: str) -> None:
    """The subject must be a model node of the graph."""
    with pytest.raises(FactsError) as excinfo:
        run(cases_graph(), subject)
    assert excinfo.value.problems == (problem,)

"""Tests for DS5b-base step 3: model-facts files (src/downstream/model_facts.py).

Every graph and fact here is synthetic. The allowed fact set is passed by the tests;
nothing is added to SUPPLIED_FACTS. Expected values are written out literally.
"""

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from core.evaluator import Fact, TriValue
from core.graph import Graph, load_graph
from downstream.model_facts import (
    ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED,
    LoadedModelFacts,
    ModelFactsError,
    load_model_facts_file,
    single_derived_from_edge,
)

TODAY = date(2026, 11, 15)
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "model_facts"
FIXTURE_GRAPH = FIXTURES / "graph.yaml"
FIXTURE_FILE = FIXTURES / "model-facts-mod-comm.yaml"

K1 = "model.original_compute_communicated_or_published"
OTHER = "model.test_other"
SERVICE = "modification_through_original_model_provider_service"
ALLOWED = frozenset({K1, OTHER})


@pytest.fixture(scope="module")
def graph() -> Graph:
    """The model-facts fixture graph."""
    return load_graph(FIXTURE_GRAPH)


def evidence(**overrides: Any) -> dict[str, Any]:
    """An evidence block as a dict."""
    block: dict[str, Any] = {
        "grade": "declared",
        "source_ref": "s-1",
        "recorded_by": "user",
        "recorded_on": date(2026, 11, 10),
    }
    return {**block, **overrides}


def make_file(subject: str = "mod-comm", **overrides: Any) -> dict[str, Any]:
    """A model-facts file as a dict, with K1 TRUE unless facts is overridden."""
    data: dict[str, Any] = {
        "graph_id": "test-model-facts",
        "subject": subject,
        "facts": {K1: {"value": True, "evidence": evidence()}},
    }
    return {**data, **overrides}


def with_facts(subject: str = "mod-comm", **facts: bool) -> dict[str, Any]:
    """A file for subject whose facts are the keyword names (dots as __) and values."""
    entries = {
        name.replace("__", "."): {"value": value, "evidence": evidence()}
        for name, value in facts.items()
    }
    return make_file(subject, facts=entries)


def write(tmp_path: Path, data: dict[str, Any]) -> Path:
    """Write data as a model-facts file and return its path."""
    path = tmp_path / "model-facts-test.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def error(path: Path, graph: Graph, allowed: frozenset[str] = ALLOWED) -> str:
    """Load path, expect ModelFactsError, return its message."""
    with pytest.raises(ModelFactsError) as excinfo:
        load_model_facts_file(path, graph, TODAY, allowed)
    return str(excinfo.value)


def k1(value: bool) -> dict[str, Any]:
    """A facts mapping with K1 alone."""
    return {K1: {"value": value, "evidence": evidence()}}


# ---- The constant -----------------------------------------------------------------------


def test_k1_constant_is_its_name() -> None:
    """ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED holds K1's fact name (W4)."""
    assert ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED == K1


# ---- A valid file -------------------------------------------------------------------------


def test_valid_file_loads(graph: Graph) -> None:
    """The fixture file loads: its subject and one SettingFact per fact, keyed by name."""
    loaded = load_model_facts_file(FIXTURE_FILE, graph, TODAY, ALLOWED)
    assert isinstance(loaded, LoadedModelFacts)
    assert loaded.subject == "mod-comm"
    assert list(loaded.facts) == [K1, OTHER]
    assert loaded.facts[K1].fact == Fact(value=TriValue.TRUE, grade="documented")
    assert loaded.facts[K1].evidence.source_ref == "s-5"
    assert loaded.facts[OTHER].fact == Fact(value=TriValue.FALSE, grade="declared")


def test_fact_left_out_is_absent(tmp_path: Path, graph: Graph) -> None:
    """A fact left out of the file is absent (UNKNOWN to the caller)."""
    loaded = load_model_facts_file(write(tmp_path, make_file(facts={})), graph, TODAY, ALLOWED)
    assert loaded.facts == {}


def test_today_must_be_a_date(graph: Graph) -> None:
    """today is a plain date, never a datetime."""
    with pytest.raises(TypeError):
        load_model_facts_file(FIXTURE_FILE, graph, datetime(2026, 11, 15), ALLOWED)


# ---- Refusals -----------------------------------------------------------------------------


def test_wrong_graph_id_refused(tmp_path: Path, graph: Graph) -> None:
    """graph_id must match the graph."""
    message = error(write(tmp_path, make_file(graph_id="other-graph")), graph)
    assert "graph_id other-graph does not match the graph (test-model-facts)" in message


def test_unknown_subject_refused(tmp_path: Path, graph: Graph) -> None:
    """The subject must exist in the graph."""
    message = error(write(tmp_path, make_file("model-9")), graph)
    assert "subject model-9 does not exist in the graph" in message


def test_non_model_subject_refused(tmp_path: Path, graph: Graph) -> None:
    """The subject must be a model."""
    message = error(write(tmp_path, make_file("product-1")), graph)
    assert "subject product-1 has kind software, not model" in message


def test_fact_not_allowed_refused(tmp_path: Path, graph: Graph) -> None:
    """Each fact must be in the allowed set the caller passes."""
    message = error(write(tmp_path, with_facts(model__test_c=True)), graph)
    assert "fact model.test_c is not in the allowed facts" in message


def test_fact_without_model_prefix_refused(tmp_path: Path, graph: Graph) -> None:
    """Each fact must start with 'model.'."""
    path = write(tmp_path, with_facts(context__test_a=True))
    message = error(path, graph, ALLOWED | {"context.test_a"})
    assert "fact context.test_a does not start with 'model.'" in message


def test_bad_fact_pattern_refused(tmp_path: Path, graph: Graph) -> None:
    """Each fact must match the D32 pattern."""
    name = "model.Test-A"
    data = make_file(facts={name: {"value": True, "evidence": evidence()}})
    message = error(write(tmp_path, data), graph, ALLOWED | {name})
    assert "fact model.Test-A is not a valid fact name (D32)" in message


def test_recorded_on_after_today_refused(tmp_path: Path, graph: Graph) -> None:
    """A fact recorded after today is refused."""
    data = make_file(
        facts={K1: {"value": True, "evidence": evidence(recorded_on=date(2026, 11, 16))}}
    )
    message = error(write(tmp_path, data), graph)
    assert f"fact {K1}: recorded_on 2026-11-16 is after today (2026-11-15)" in message


def test_value_not_yaml_bool_refused(tmp_path: Path, graph: Graph) -> None:
    """value is YAML true or false only (SettingValue)."""
    data = make_file(facts={K1: {"value": "yes", "evidence": evidence()}})
    assert "value" in error(write(tmp_path, data), graph)


def test_unknown_field_refused(tmp_path: Path, graph: Graph) -> None:
    """Unknown top-level fields are refused."""
    assert "notes" in error(write(tmp_path, make_file(notes="extra")), graph)


def test_schema_errors_reported_before_cross_checks(tmp_path: Path, graph: Graph) -> None:
    """A schema error stops loading before the graph checks run (as load_setting_file)."""
    message = error(write(tmp_path, make_file("model-9", notes="extra")), graph)
    assert "notes" in message
    assert "does not exist in the graph" not in message


def test_several_problems_in_one_error(tmp_path: Path, graph: Graph) -> None:
    """Every cross-check problem is reported in one ModelFactsError."""
    data = with_facts("product-1", model__test_c=True)
    data["graph_id"] = "other-graph"
    message = error(write(tmp_path, data), graph)
    assert "graph_id other-graph does not match" in message
    assert "subject product-1 has kind software, not model" in message
    assert "fact model.test_c is not in the allowed facts" in message


# ---- K1 consistency check ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("subject", "original", "basis"),
    [
        ("mod-comm", "orig-comm", "communicated"),
        ("mod-pub", "orig-pub", "published"),
    ],
)
def test_k1_false_contradicts_communicated_or_published(
    tmp_path: Path, graph: Graph, subject: str, original: str, basis: str
) -> None:
    """K1 FALSE is refused when the original's figure is communicated or published."""
    message = error(write(tmp_path, make_file(subject, facts=k1(False))), graph)
    assert (
        f"fact {K1} is FALSE, but the original model {original} has training_compute"
        f" basis {basis}" in message
    )


@pytest.mark.parametrize(
    ("subject", "value"),
    [
        ("mod-est", False),  # estimated: the assessor may hold an estimate the modifier does not
        ("mod-est", True),
        ("mod-comm", True),
        ("mod-pub", True),
        ("mod-none", False),  # the original has no training_compute
        ("merged-1", False),  # two derived_from edges: no single original
        ("lone-1", False),  # no derived_from edge
    ],
)
def test_k1_no_contradiction(tmp_path: Path, graph: Graph, subject: str, value: bool) -> None:
    """No refusal for estimated, K1 TRUE, no figure, two parents or no parent."""
    loaded = load_model_facts_file(
        write(tmp_path, make_file(subject, facts=k1(value))), graph, TODAY, ALLOWED
    )
    expected = TriValue.TRUE if value else TriValue.FALSE
    assert loaded.facts[K1].fact.value is expected


def test_k1_not_recorded_no_check(tmp_path: Path, graph: Graph) -> None:
    """Without K1 in the file, no consistency check runs."""
    loaded = load_model_facts_file(
        write(tmp_path, with_facts("mod-comm", model__test_other=False)), graph, TODAY, ALLOWED
    )
    assert list(loaded.facts) == [OTHER]


# ---- The provider-service input (DS6c-fn13) -------------------------------------------------


def service(value: Any, **overrides: Any) -> dict[str, Any]:
    """A file's top-level entry for the input: its value and evidence, beside facts."""
    return {SERVICE: {"value": value, "evidence": evidence(**overrides)}}


@pytest.mark.parametrize("value", [True, False])
def test_service_input_loads(tmp_path: Path, graph: Graph, value: bool) -> None:
    """The input loads with its value and evidence, and is not one of the facts."""
    path = write(tmp_path, make_file(**service(value)))
    loaded = load_model_facts_file(path, graph, TODAY, ALLOWED)
    recorded = loaded.modification_through_original_model_provider_service
    assert recorded is not None
    assert recorded.value is value
    assert recorded.evidence.source_ref == "s-1"
    assert list(loaded.facts) == [K1]


@pytest.mark.parametrize("entry", [{}, {SERVICE: None}])
def test_service_input_not_recorded(tmp_path: Path, graph: Graph, entry: dict[str, Any]) -> None:
    """Absent, or an explicit YAML null: not recorded, and the key is left out of the dump."""
    loaded = load_model_facts_file(write(tmp_path, make_file(**entry)), graph, TODAY, ALLOWED)
    assert loaded.modification_through_original_model_provider_service is None
    assert list(loaded.model_dump(mode="json")) == ["subject", "facts"]


def test_service_input_recorded_after_today_refused(tmp_path: Path, graph: Graph) -> None:
    """Evidence for the input dated after today is refused, whatever the value, together with
    the other problems."""
    entry = service(False, recorded_on=date(2026, 11, 16))
    message = error(write(tmp_path, make_file(graph_id="other-graph", **entry)), graph)
    assert f"{SERVICE}: recorded_on 2026-11-16 is after today (2026-11-15)" in message
    assert "graph_id other-graph does not match" in message


def test_service_input_value_not_yaml_bool_refused(tmp_path: Path, graph: Graph) -> None:
    """The input's value is YAML true or false only (SettingValue)."""
    message = error(write(tmp_path, make_file(**service("yes"))), graph)
    assert f"{SERVICE}.value" in message


def test_service_input_without_evidence_refused(tmp_path: Path, graph: Graph) -> None:
    """The input needs its evidence block."""
    message = error(write(tmp_path, make_file(**{SERVICE: {"value": True}})), graph)
    assert f"{SERVICE}.evidence" in message


def test_service_input_is_refused_among_the_facts(tmp_path: Path, graph: Graph) -> None:
    """The input is not a fact: its key inside facts is not an allowed fact."""
    data = make_file(facts=service(True))
    assert f"fact {SERVICE} is not in the allowed facts" in error(write(tmp_path, data), graph)


def test_misspelt_service_input_refused(tmp_path: Path, graph: Graph) -> None:
    """An unknown top-level key is still refused, a misspelling of the input's included."""
    misspelt = SERVICE + "s"
    data = make_file(**{misspelt: service(True)[SERVICE]})
    assert misspelt in error(write(tmp_path, data), graph)


# ---- single_derived_from_edge -------------------------------------------------------------


def test_single_edge_zero(graph: Graph) -> None:
    """No derived_from edge: None."""
    assert single_derived_from_edge(graph, "lone-1") is None


def test_single_edge_one(graph: Graph) -> None:
    """Exactly one derived_from edge: that edge, leading to the immediate parent."""
    found = single_derived_from_edge(graph, "mod-comm")
    assert found is not None
    assert (found.id, found.from_, found.to) == ("e-mod-comm", "mod-comm", "orig-comm")


def test_single_edge_two(graph: Graph) -> None:
    """Two derived_from edges: None."""
    assert single_derived_from_edge(graph, "merged-1") is None


def test_single_edge_ignores_edges_into_the_model(graph: Graph) -> None:
    """Only edges from the model count: an original with children has none of its own."""
    assert single_derived_from_edge(graph, "orig-comm") is None

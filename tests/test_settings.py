"""Tests for src/downstream/settings.py: the setting-facts file loader (DS3a, D71).

Synthetic facts only (context.test_*), against the valid/12 graph fixture, plus the
Product X setting file. No legal result is computed here.
"""

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade, Graph, load_graph
from downstream.settings import SettingFact, SettingsError, load_settings

TODAY = date(2026, 11, 29)
TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
FIXTURE_GRAPH = TESTS / "fixtures" / "graph" / "valid" / "12-attestations.yaml"
PRODUCT_X = REPO / "examples" / "product-x" / "graph.yaml"
PRODUCT_X_SETTING = REPO / "examples" / "product-x" / "setting-agency-it.yaml"

ALLOWED = frozenset({"context.test_a", "context.test_b"})
PRODUCT_X_FACTS = frozenset(
    {
        "context.civilian_agency_it_or_procurement",
        "context.nss_or_sci_system",
        "context.used_to_provide_to_civilian_agencies",
    }
)


def evidence(**overrides: Any) -> dict[str, Any]:
    """A valid synthetic evidence block, with overrides."""
    block: dict[str, Any] = {
        "grade": "declared",
        "source_ref": "synthetic: test questionnaire",
        "recorded_by": "user",
        "recorded_on": TODAY,
    }
    block.update(overrides)
    return block


def make_setting(**overrides: Any) -> dict[str, Any]:
    """A valid synthetic setting file as a dict, with top-level overrides."""
    setting: dict[str, Any] = {
        "setting_id": "test-setting-1",
        "graph_id": "valid-12",
        "subject": "product-1",
        "facts": {
            "context.test_a": {"value": True, "evidence": evidence()},
            "context.test_b": {"value": False, "evidence": evidence(grade="documented")},
        },
    }
    setting.update(overrides)
    return setting


def write_setting(tmp_path: Path, setting: dict[str, Any]) -> Path:
    """Write a setting dict as YAML and return its path."""
    path = tmp_path / "setting-test.yaml"
    path.write_text(yaml.safe_dump(setting, sort_keys=False), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def graph() -> Graph:
    """The valid/12 fixture graph (graph_id valid-12; product-1 is software)."""
    return load_graph(FIXTURE_GRAPH)


def setting_error(path: Path, graph: Graph, allowed: frozenset[str] = ALLOWED) -> str:
    """Load the setting file, expect SettingsError, and return its message."""
    with pytest.raises(SettingsError) as excinfo:
        load_settings(path, graph, TODAY, allowed)
    return str(excinfo.value)


def with_fact(fact: str, entry: dict[str, Any] | None = None) -> dict[str, Any]:
    """make_setting with one extra fact added to the valid ones."""
    setting = make_setting()
    setting["facts"][fact] = entry or {"value": True, "evidence": evidence()}
    return setting


# ---- Loads -----------------------------------------------------------------------------


def test_valid_setting_loads(tmp_path: Path, graph: Graph) -> None:
    """A valid file gives a core Fact and the evidence for each fact."""
    result = load_settings(write_setting(tmp_path, make_setting()), graph, TODAY, ALLOWED)
    assert set(result) == {"context.test_a", "context.test_b"}
    assert all(isinstance(item, SettingFact) for item in result.values())
    assert result["context.test_a"].fact == Fact(value=TriValue.TRUE, grade=EvidenceGrade.DECLARED)
    assert result["context.test_b"].fact == Fact(
        value=TriValue.FALSE, grade=EvidenceGrade.DOCUMENTED
    )
    assert result["context.test_a"].evidence.source_ref == "synthetic: test questionnaire"


def test_fact_left_out_is_absent(tmp_path: Path, graph: Graph) -> None:
    """An allowed fact not in the file is absent from the result (DS3b makes it UNKNOWN)."""
    setting = make_setting()
    del setting["facts"]["context.test_b"]
    result = load_settings(write_setting(tmp_path, setting), graph, TODAY, ALLOWED)
    assert set(result) == {"context.test_a"}


def test_product_x_setting_loads() -> None:
    """Product X's setting: three Facts, each graded declared."""
    result = load_settings(PRODUCT_X_SETTING, load_graph(PRODUCT_X), TODAY, PRODUCT_X_FACTS)
    assert {name: item.fact for name, item in result.items()} == {
        "context.civilian_agency_it_or_procurement": Fact(
            value=TriValue.TRUE, grade=EvidenceGrade.DECLARED
        ),
        "context.nss_or_sci_system": Fact(value=TriValue.FALSE, grade=EvidenceGrade.DECLARED),
        "context.used_to_provide_to_civilian_agencies": Fact(
            value=TriValue.TRUE, grade=EvidenceGrade.DECLARED
        ),
    }


# ---- Refusals, one per test ----------------------------------------------------------------


def test_fact_not_in_allowed_fails(tmp_path: Path, graph: Graph) -> None:
    """A fact the caller did not allow is refused."""
    path = write_setting(tmp_path, with_fact("context.test_c"))
    assert "fact context.test_c is not in the allowed facts" in setting_error(path, graph)


def test_fact_outside_context_fails(tmp_path: Path, graph: Graph) -> None:
    """A setting fact must be in the context. namespace (D32)."""
    path = write_setting(tmp_path, with_fact("software.test_a"))
    allowed = ALLOWED | {"software.test_a"}
    assert "fact software.test_a does not start with 'context.'" in setting_error(
        path, graph, allowed
    )


def test_malformed_fact_string_fails(tmp_path: Path, graph: Graph) -> None:
    """A fact string must match D32's pattern."""
    path = write_setting(tmp_path, with_fact("context.Test-A"))
    allowed = ALLOWED | {"context.Test-A"}
    assert "fact context.Test-A is not a valid fact name" in setting_error(path, graph, allowed)


def test_graph_id_mismatch_fails(tmp_path: Path, graph: Graph) -> None:
    """graph_id must match the graph."""
    path = write_setting(tmp_path, make_setting(graph_id="other-graph"))
    assert "graph_id other-graph does not match the graph (valid-12)" in setting_error(path, graph)


def test_subject_missing_fails(tmp_path: Path, graph: Graph) -> None:
    """The subject must exist in the graph."""
    path = write_setting(tmp_path, make_setting(subject="product-9"))
    assert "subject product-9 does not exist in the graph" in setting_error(path, graph)


def test_subject_not_software_fails(tmp_path: Path, graph: Graph) -> None:
    """The subject must be a software node."""
    path = write_setting(tmp_path, make_setting(subject="model-1"))
    assert "subject model-1 has kind model, not software" in setting_error(path, graph)


@pytest.mark.parametrize("value", ["unknown", "true", "yes", 1, None])
def test_value_not_yaml_bool_fails(tmp_path: Path, graph: Graph, value: Any) -> None:
    """value is YAML true or false only: no "unknown", no strings, numbers or null."""
    setting = make_setting()
    setting["facts"]["context.test_a"]["value"] = value
    assert "value" in setting_error(write_setting(tmp_path, setting), graph)


def test_recorded_on_after_today_fails(tmp_path: Path, graph: Graph) -> None:
    """Evidence cannot be recorded after today (today is fixed in tests)."""
    setting = make_setting()
    setting["facts"]["context.test_a"]["evidence"] = evidence(recorded_on=date(2026, 11, 30))
    assert "fact context.test_a: recorded_on 2026-11-30 is after today (2026-11-29)" in (
        setting_error(write_setting(tmp_path, setting), graph)
    )


def test_unknown_field_fails(tmp_path: Path, graph: Graph) -> None:
    """Unknown fields are refused."""
    path = write_setting(tmp_path, make_setting(notes="extra"))
    assert "notes" in setting_error(path, graph)


def test_duplicate_key_fails(tmp_path: Path, graph: Graph) -> None:
    """A key written twice is refused instead of the last value winning."""
    path = tmp_path / "setting-dup.yaml"
    path.write_text(
        "setting_id: test-setting-1\n"
        "graph_id: valid-12\n"
        "subject: product-1\n"
        "facts:\n"
        "  context.test_a: {value: true, evidence: {grade: declared, source_ref: s-1,"
        " recorded_by: user, recorded_on: 2026-11-29}}\n"
        "  context.test_a: {value: false, evidence: {grade: declared, source_ref: s-1,"
        " recorded_by: user, recorded_on: 2026-11-29}}\n",
        encoding="utf-8",
    )
    assert "duplicate key 'context.test_a'" in setting_error(path, graph)


def test_several_problems_in_one_error(tmp_path: Path, graph: Graph) -> None:
    """Every cross-check problem is reported in one SettingsError."""
    setting = make_setting(graph_id="other-graph", subject="model-1")
    setting["facts"]["context.test_c"] = {"value": True, "evidence": evidence()}
    setting["facts"]["context.test_a"]["evidence"] = evidence(recorded_on=date(2026, 12, 1))
    message = setting_error(write_setting(tmp_path, setting), graph)
    for expected in (
        "fact context.test_c is not in the allowed facts",
        "graph_id other-graph does not match the graph (valid-12)",
        "subject model-1 has kind model, not software",
        "fact context.test_a: recorded_on 2026-12-01 is after today (2026-11-29)",
    ):
        assert expected in message


def test_today_must_be_a_date_not_datetime(tmp_path: Path, graph: Graph) -> None:
    """today is a date; a datetime is refused, as in the other loaders."""
    path = write_setting(tmp_path, make_setting())
    with pytest.raises(TypeError):
        load_settings(path, graph, datetime(2026, 11, 29, 12, 0), ALLOWED)


# ---- load_setting_file (DS3b, D75) -----------------------------------------------------


def test_load_setting_file_returns_id_subject_and_facts(tmp_path: Path, graph: Graph) -> None:
    """load_setting_file returns setting_id, subject and the same facts as load_settings."""
    from downstream.settings import LoadedSetting, load_setting_file

    path = write_setting(tmp_path, make_setting())
    loaded = load_setting_file(path, graph, TODAY, ALLOWED)
    assert isinstance(loaded, LoadedSetting)
    assert loaded.setting_id == "test-setting-1"
    assert loaded.subject == "product-1"
    assert loaded.facts == load_settings(path, graph, TODAY, ALLOWED)


def test_load_setting_file_product_x() -> None:
    """Product X's setting: id agency-it, subject product-x, three facts."""
    from downstream.settings import load_setting_file

    loaded = load_setting_file(PRODUCT_X_SETTING, load_graph(PRODUCT_X), TODAY, PRODUCT_X_FACTS)
    assert loaded.setting_id == "agency-it"
    assert loaded.subject == "product-x"
    assert set(loaded.facts) == PRODUCT_X_FACTS


def test_load_setting_file_refuses_like_load_settings(tmp_path: Path, graph: Graph) -> None:
    """load_setting_file raises the same SettingsError for a bad file."""
    from downstream.settings import load_setting_file

    path = write_setting(tmp_path, make_setting(graph_id="other-graph"))
    with pytest.raises(SettingsError) as excinfo:
        load_setting_file(path, graph, TODAY, ALLOWED)
    assert str(excinfo.value) == setting_error(path, graph)

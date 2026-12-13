"""Tests for PlainDate: every date field accepts only a date (yaml_date).

A date field takes a datetime.date that is not a datetime, or a string of exactly
YYYY-MM-DD that is a real calendar date. Everything else is refused, so a number is never
read as Unix time. The loader tests build each file from a valid file's text with one date
replaced; no fixture is edited.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import RECORDS_TODAY
from pydantic import BaseModel, TypeAdapter, ValidationError
from test_model_facts import ALLOWED as MODEL_FACTS_ALLOWED
from test_model_facts import TODAY as MODEL_FACTS_TODAY
from test_product_x_rules import PX
from test_report import AS_OF, BASE, KIND, SUBJECT, pack, small_input

from core.divergence import divergence_table
from core.graph import GraphError, load_graph
from core.results import assess_subject
from core.rules import RuleError, load_rule_pack
from downstream.excluded_sources import (
    ExcludedSourceError,
    load_excluded_sources,
    load_matches,
)
from downstream.facts import SUPPLIED_FACTS
from downstream.model_facts import ModelFactsError, load_model_facts_file
from downstream.settings import SettingsError, load_setting_file

REPO = Path(__file__).resolve().parent.parent
FIXTURES = REPO / "tests" / "fixtures"
FIXTURE_SOURCES = FIXTURES / "rules" / "sources"
EXAMPLE = REPO / "examples" / "product-x"
GUIDE_RULE = FIXTURES / "rules" / "guidance" / "pack" / "TEST-GUIDE-001.yaml"


def plain_date() -> tuple[Any, str]:
    """Return PlainDate and PLAIN_DATE_MESSAGE, imported when a test runs."""
    from core.graph import PLAIN_DATE_MESSAGE, PlainDate

    return PlainDate, PLAIN_DATE_MESSAGE


# ---- PlainDate ----------------------------------------------------------------------------

REFUSED: list[tuple[object, str]] = [
    (0, "got int 0"),
    (86400, "got int 86400"),
    (-86400, "got int -86400"),
    (1765843200, "got int 1765843200"),
    (Decimal("0.0"), "got Decimal Decimal('0.0')"),
    (0.0, "got float 0.0"),
    (True, "got bool True"),
    (False, "got bool False"),
    (datetime(2026, 11, 28), "got datetime datetime.datetime(2026, 11, 28, 0, 0)"),
    (datetime(2026, 11, 28, 12, 30), "got datetime datetime.datetime(2026, 11, 28, 12, 30)"),
    (b"2026-11-28", "got bytes b'2026-11-28'"),
    ("0", "got str '0'"),
    ("86400", "got str '86400'"),
    ("2026-11-28T00:00:00Z", "got str '2026-11-28T00:00:00Z'"),
    ("2026-11-28 00:00:00", "got str '2026-11-28 00:00:00'"),
    ("", "got str ''"),
    (" 2026-11-28", "got str ' 2026-11-28'"),
    ("2026-11-28 ", "got str '2026-11-28 '"),
    ("2026-11-28\n", "got str '2026-11-28\\n'"),
    ("2026-1-28", "got str '2026-1-28'"),
    ("20261128", "got str '20261128'"),
    ("2026/11/28", "got str '2026/11/28'"),
    ("２０２６-11-28", "got str '２０２６-11-28'"),
    (None, "got NoneType None"),
]


@pytest.mark.parametrize(("value", "tail"), REFUSED, ids=[repr(v) for v, _ in REFUSED])
def test_plain_date_refuses(value: object, tail: str) -> None:
    """Every form but a date or an exact YYYY-MM-DD string is refused, naming type and value."""
    plain, message = plain_date()
    with pytest.raises(ValidationError) as excinfo:
        TypeAdapter(plain).validate_python(value)
    (error,) = excinfo.value.errors()
    expected = message.format(type=type(value).__name__, value=value)
    assert error["msg"] == f"Value error, {expected}"
    assert error["msg"].endswith(tail)


@pytest.mark.parametrize("value", [date(2026, 11, 28), "2026-11-28"])
def test_plain_date_accepts_a_date_and_an_iso_string(value: object) -> None:
    """A date and an exact YYYY-MM-DD string give the same date."""
    plain, _ = plain_date()
    assert TypeAdapter(plain).validate_python(value) == date(2026, 11, 28)


def test_plain_date_refuses_a_day_that_does_not_exist() -> None:
    """A well-formed string that is not a calendar date keeps pydantic's own message."""
    plain, _ = plain_date()
    with pytest.raises(ValidationError) as excinfo:
        TypeAdapter(plain).validate_python("2026-02-30")
    (error,) = excinfo.value.errors()
    assert error["type"] != "value_error"
    assert "a date must be written" not in error["msg"]


# ---- Loaders ------------------------------------------------------------------------------


def _load_graph(path: Path) -> None:
    load_graph(path)


def _load_setting(path: Path) -> None:
    graph = load_graph(FIXTURES / "presented" / "graph.yaml")
    load_setting_file(path, graph, date(2026, 11, 28), SUPPLIED_FACTS)


def _load_model_facts(path: Path) -> None:
    graph = load_graph(FIXTURES / "model_facts" / "graph.yaml")
    load_model_facts_file(path, graph, MODEL_FACTS_TODAY, MODEL_FACTS_ALLOWED)


def _load_rule(path: Path) -> None:
    load_rule_pack(path.parent, FIXTURE_SOURCES, date(2026, 12, 1))


def _load_record(path: Path) -> None:
    load_excluded_sources(path.parent, FIXTURE_SOURCES, date(2026, 11, 28))


def _load_matches(path: Path) -> None:
    graph = load_graph(EXAMPLE / "graph.yaml")
    records = load_excluded_sources(
        REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
    ).records
    load_matches(path, graph, list(records))


# (case id, valid file, text holding the date, location, loader, error class).
# The first occurrence of the text is the one replaced.
LOADER_CASES: list[tuple[str, Path, str, str, Callable[[Path], None], type[Exception]]] = [
    (
        "graph",
        FIXTURES / "graph" / "valid" / "01-one-model.yaml",
        "recorded_on: 2026-11-01",
        "nodes.0.model.evidence.recorded_on",
        _load_graph,
        GraphError,
    ),
    (
        "setting",
        FIXTURES / "presented" / "setting.yaml",
        "recorded_on: '2026-11-28'",
        "facts.context.civilian_agency_it_or_procurement.evidence.recorded_on",
        _load_setting,
        SettingsError,
    ),
    (
        "model-facts",
        FIXTURES / "model_facts" / "model-facts-mod-comm.yaml",
        "source_ref: s-5, recorded_by: user, recorded_on: 2026-11-10",
        "facts.model.original_compute_communicated_or_published.evidence.recorded_on",
        _load_model_facts,
        ModelFactsError,
    ),
    (
        "rule-last-verified",
        GUIDE_RULE,
        "last_verified: 2026-11-01",
        "verification.last_verified",
        _load_rule,
        RuleError,
    ),
    ("rule-from", GUIDE_RULE, "from: 2026-01-01", "effective.from", _load_rule, RuleError),
    (
        "rule-published",
        GUIDE_RULE,
        "published: 2026-12-01",
        "effective.published",
        _load_rule,
        RuleError,
    ),
    (
        "excluded-source-record",
        FIXTURES / "excluded_sources" / "test-named-source-1.yaml",
        "last_verified: 2026-11-28",
        "verification.last_verified",
        _load_record,
        ExcludedSourceError,
    ),
    (
        "match-file",
        EXAMPLE / "matches.yaml",
        "recorded_on: 2026-11-28",
        "matches.0.evidence.recorded_on",
        _load_matches,
        ExcludedSourceError,
    ),
]

# (written value, the end of the message).
BAD_VALUES: list[tuple[str, str]] = [("0", "got int 0"), ("'0'", "got str '0'")]


def write_copy(tmp_path: Path, source: Path, text: str) -> Path:
    """Write text under source's file name in a folder of its own, and return the path."""
    folder = tmp_path / "files"
    folder.mkdir()
    path = folder / source.name
    path.write_text(text, encoding="utf-8")
    return path


def assert_names(message: str, name: str, location: str, tail: str) -> None:
    """The message names the file, the field location and the value."""
    assert name in message
    assert location in message
    assert tail in message


@pytest.mark.parametrize(("written", "tail"), BAD_VALUES, ids=["unquoted", "quoted"])
@pytest.mark.parametrize(
    ("source", "old", "location", "loader", "error"),
    [case[1:] for case in LOADER_CASES],
    ids=[case[0] for case in LOADER_CASES],
)
def test_loader_refuses_a_number_as_a_date(
    tmp_path: Path,
    source: Path,
    old: str,
    location: str,
    loader: Callable[[Path], None],
    error: type[Exception],
    written: str,
    tail: str,
) -> None:
    """A number, quoted or not, in place of a date is refused by the file's own loader."""
    text = source.read_text(encoding="utf-8")
    assert old in text
    new = old.rsplit(" ", 1)[0] + " " + written
    path = write_copy(tmp_path, source, text.replace(old, new, 1))
    with pytest.raises(error) as excinfo:
        loader(path)
    assert_names(str(excinfo.value), source.name, location, tail)


@pytest.mark.parametrize(("written", "tail"), BAD_VALUES, ids=["unquoted", "quoted"])
def test_rule_loader_refuses_a_number_as_effective_to(
    tmp_path: Path, written: str, tail: str
) -> None:
    """effective.to: no fixture has a dated to, so a to line is inserted after from."""
    text = GUIDE_RULE.read_text(encoding="utf-8")
    old = "  from: 2026-01-01\n"
    assert text.count(old) == 1
    path = write_copy(tmp_path, GUIDE_RULE, text.replace(old, f"{old}  to: {written}\n"))
    with pytest.raises(RuleError) as excinfo:
        _load_rule(path)
    assert_names(str(excinfo.value), GUIDE_RULE.name, "effective.to", tail)


# ---- Models filled in code ----------------------------------------------------------------


def _product_x_setup() -> BaseModel:
    return PX


def _subject_result() -> BaseModel:
    return assess_subject(SUBJECT, KIND, pack(), BASE, as_of=AS_OF)


def _divergence_table() -> BaseModel:
    return divergence_table(_subject_result(), pack())


def _report_input() -> BaseModel:
    return small_input()


MODEL_FIELDS: list[tuple[str, Callable[[], BaseModel], str]] = [
    ("ProductXSetup.rules_today", _product_x_setup, "rules_today"),
    ("ProductXSetup.records_today", _product_x_setup, "records_today"),
    ("ProductXSetup.settings_today", _product_x_setup, "settings_today"),
    ("ProductXSetup.as_of", _product_x_setup, "as_of"),
    ("SubjectResult.as_of", _subject_result, "as_of"),
    ("DivergenceTable.as_of", _divergence_table, "as_of"),
    ("ReportInput.as_of", _report_input, "as_of"),
]

MODEL_BAD_VALUES: list[tuple[object, str]] = [
    (0, "got int 0"),
    (datetime(2026, 11, 30), "got datetime datetime.datetime(2026, 11, 30, 0, 0)"),
]


@pytest.mark.parametrize(("value", "tail"), MODEL_BAD_VALUES, ids=["int", "datetime"])
@pytest.mark.parametrize(
    ("build", "field"),
    [case[1:] for case in MODEL_FIELDS],
    ids=[case[0] for case in MODEL_FIELDS],
)
def test_model_date_field_refuses(
    build: Callable[[], BaseModel], field: str, value: object, tail: str
) -> None:
    """A valid instance, rebuilt with one date replaced, is refused at that field only."""
    model = build()
    data = model.model_dump(by_alias=True)
    assert type(model).model_validate(data) == model
    data[field] = value
    with pytest.raises(ValidationError) as excinfo:
        type(model).model_validate(data)
    (error,) = excinfo.value.errors()
    assert error["loc"] == (field,)
    assert error["msg"].endswith(tail)


# ---- Guard --------------------------------------------------------------------------------

SCANNED = ("src", "scripts")

# The 13 date fields (module path, class, field) and the annotation each must have.
DATE_FIELDS: dict[tuple[str, str, str], str] = {
    ("src/core/graph.py", "Evidence", "recorded_on"): "PlainDate",
    ("src/core/rules.py", "Verification", "last_verified"): "PlainDate",
    ("src/core/rules.py", "Effective", "from_"): "PlainDate | None",
    ("src/core/rules.py", "Effective", "to"): "PlainDate | None",
    ("src/core/rules.py", "Effective", "published"): "PlainDate | None",
    ("src/downstream/product_x.py", "ProductXSetup", "rules_today"): "PlainDate",
    ("src/downstream/product_x.py", "ProductXSetup", "records_today"): "PlainDate",
    ("src/downstream/product_x.py", "ProductXSetup", "settings_today"): "PlainDate",
    ("src/downstream/product_x.py", "ProductXSetup", "as_of"): "PlainDate",
    ("src/core/results.py", "SubjectResult", "as_of"): "PlainDate",
    ("src/core/divergence.py", "DivergenceTable", "as_of"): "PlainDate",
    ("src/core/report.py", "ReportInput", "as_of"): "PlainDate",
    ("scripts/check_sources.py", "SourceRecord", "retrieved"): "PlainDate",
}


def class_fields(path: Path) -> list[tuple[str, str, ast.expr]]:
    """Return (class, field, annotation) for every annotated field in a class body."""
    fields = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ClassDef):
            for statement in node.body:
                if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
                    fields.append((node.name, statement.target.id, statement.annotation))
    return fields


def names_date(annotation: ast.expr) -> bool:
    """True if the annotation names date, as a name, an attribute or inside a string."""
    for node in ast.walk(annotation):
        if isinstance(node, ast.Name) and node.id == "date":
            return True
        if isinstance(node, ast.Attribute) and node.attr == "date":
            return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                inner = ast.parse(node.value, mode="eval").body
            except SyntaxError:
                continue
            if names_date(inner):
                return True
    return False


def scanned_files() -> list[Path]:
    """Every .py file under src/ and scripts/."""
    return sorted(path for folder in SCANNED for path in (REPO / folder).rglob("*.py"))


def test_no_class_field_is_annotated_with_date() -> None:
    """Every date field uses PlainDate; a field annotated with date fails this test."""
    files = scanned_files()
    assert files
    offenders = [
        f"{path.relative_to(REPO)}: {cls}.{field}: {ast.unparse(annotation)}"
        for path in files
        for cls, field, annotation in class_fields(path)
        if names_date(annotation)
    ]
    assert offenders == []


def test_guard_sees_date_and_not_plain_date() -> None:
    """The scan catches date in each form and lets PlainDate through."""
    for text in ("date", "date | None", "datetime.date", "list[date]", "'date'"):
        assert names_date(ast.parse(text, mode="eval").body), text
    for text in ("PlainDate", "PlainDate | None", "datetime", "'PlainDate'"):
        assert not names_date(ast.parse(text, mode="eval").body), text


def test_the_thirteen_date_fields_use_plain_date() -> None:
    """Each field of fixed decision 3 is annotated PlainDate (or PlainDate | None)."""
    found: dict[tuple[str, str, str], str] = {}
    for rel in sorted({key[0] for key in DATE_FIELDS}):
        for cls, field, annotation in class_fields(REPO / rel):
            if (rel, cls, field) in DATE_FIELDS:
                found[(rel, cls, field)] = ast.unparse(annotation)
    assert found == DATE_FIELDS

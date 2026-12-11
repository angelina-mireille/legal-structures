"""Tests for src/core/presentation.py: the presentation interface models (DS6c1).

Every value here is synthetic. The models carry structured data only; the memo layout is
core.render's (tests/test_render.py).
"""

import ast
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from core.evaluator import Fact, TriValue
from core.graph import Evidence
from core.presentation import (
    EvidenceNote,
    FactPresentation,
    PathLink,
    PathNote,
    Presentation,
    RouteReport,
)

SRC = Path(__file__).resolve().parent.parent / "src" / "core"
HEX = "0" * 64


def link(edge_id: str, start: str, end: str, direction: str = "recorded", **extra: Any) -> PathLink:
    """A link walked from start to end; from/to follow the direction."""
    ends = {"from": start, "to": end} if direction == "recorded" else {"from": end, "to": start}
    return PathLink.model_validate(
        {"edge_id": edge_id, "kind": "owns", "direction": direction, **ends, **extra}
    )


def evidence() -> Evidence:
    """A synthetic evidence block."""
    return Evidence(
        grade="documented",
        source_ref="syn-ref",
        recorded_by="user",
        recorded_on=date(2026, 12, 1),
    )


# ---- Imports ----------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["render.py", "presentation.py"])
def test_core_module_imports_nothing_from_downstream(name: str) -> None:
    """render.py and presentation.py import nothing from downstream (read from the source)."""
    tree = ast.parse((SRC / name).read_text(encoding="utf-8"))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules.append(node.module or "")
    assert modules, name
    assert [m for m in modules if m.split(".")[0] == "downstream"] == []


# ---- PathLink and paths -----------------------------------------------------------------------


def test_path_link_start_and_end_follow_direction() -> None:
    """A recorded link starts at from; a link walked against its direction starts at to."""
    forward = link("e1", "syn-a", "syn-b")
    against = link("e2", "syn-b", "syn-c", direction="against")
    assert (forward.start, forward.end) == ("syn-a", "syn-b")
    assert (against.from_, against.to) == ("syn-c", "syn-b")
    assert (against.start, against.end) == ("syn-b", "syn-c")


def test_path_link_dumps_from_by_alias() -> None:
    """The JSON key is "from", as in the graph files."""
    data = link("e1", "syn-a", "syn-b").model_dump(mode="json", by_alias=True)
    assert data == {
        "edge_id": "e1",
        "kind": "owns",
        "from": "syn-a",
        "to": "syn-b",
        "direction": "recorded",
        "means": None,
        "through": [],
    }


def test_path_note_refuses_a_broken_walk() -> None:
    """Each link must start where the previous one ended; an empty path is refused."""
    PathNote(kind="path", links=(link("e1", "syn-a", "syn-b"), link("e2", "syn-b", "syn-c")))
    with pytest.raises(ValidationError, match="contiguous"):
        PathNote(kind="path", links=(link("e1", "syn-a", "syn-b"), link("e2", "syn-x", "syn-c")))
    with pytest.raises(ValidationError):
        PathNote(kind="path", links=())


def test_route_report_refuses_a_broken_or_empty_route() -> None:
    """Each route is non-empty and contiguous."""
    good = (link("e1", "syn-a", "syn-b"),)
    RouteReport(role_label="R", record_id="r", routes=(good,), truncated=False, max_routes=20)
    with pytest.raises(ValidationError):
        RouteReport(role_label="R", record_id="r", routes=((),), truncated=False, max_routes=20)
    broken = (link("e1", "syn-a", "syn-b"), link("e2", "syn-c", "syn-d"))
    with pytest.raises(ValidationError, match="contiguous"):
        RouteReport(role_label="R", record_id="r", routes=(broken,), truncated=False, max_routes=20)


# ---- EvidenceNote (approved revision 2) --------------------------------------------------------


def test_evidence_note_takes_ids_or_an_evidence_block() -> None:
    """Exactly one of ids (non-empty) or evidence."""
    EvidenceNote(kind="evidence", ids=("att-1",))
    EvidenceNote(kind="evidence", evidence=evidence())


def test_evidence_note_refuses_both() -> None:
    """ids and evidence together are refused."""
    with pytest.raises(ValidationError, match="exactly one"):
        EvidenceNote(kind="evidence", ids=("att-1",), evidence=evidence())


def test_evidence_note_refuses_neither() -> None:
    """Neither ids nor evidence is refused (an empty ids tuple counts as none)."""
    with pytest.raises(ValidationError, match="exactly one"):
        EvidenceNote(kind="evidence")
    with pytest.raises(ValidationError, match="exactly one"):
        EvidenceNote(kind="evidence", ids=())


# ---- Presentation ------------------------------------------------------------------------------


def presentation(**changes: Any) -> dict[str, Any]:
    """A valid Presentation as keyword data, with changes applied."""
    data: dict[str, Any] = {
        "facts": {"test.a": Fact(value=TriValue.TRUE, grade="verified")},
        "fact_presentations": {"test.a": FactPresentation(label="Label A", group="g1")},
        "route_reports": {
            "g1": RouteReport(
                role_label="Group one", record_id="rec-1", routes=(), truncated=False, max_routes=20
            )
        },
        "group_order": ("g1",),
        "fingerprint": {"graph": HEX},
    }
    data.update(changes)
    return data


def test_presentation_valid() -> None:
    """The base data validates."""
    Presentation(**presentation())


def test_presentation_group_order_matches_route_reports() -> None:
    """group_order lists exactly the route_reports keys, once each."""
    with pytest.raises(ValidationError, match="group_order"):
        Presentation(**presentation(group_order=()))
    with pytest.raises(ValidationError, match="group_order"):
        Presentation(**presentation(group_order=("g1", "g1")))
    with pytest.raises(ValidationError, match="group_order"):
        Presentation(**presentation(group_order=("g1", "g2")))


def test_presentation_route_flags_refuse_repeats() -> None:
    """route_flags defaults to (); an id listed twice is refused (DS6d1)."""
    assert Presentation(**presentation()).route_flags == ()
    assert Presentation(**presentation(route_flags=("b", "a"))).route_flags == ("b", "a")
    with pytest.raises(ValidationError, match="route_flags"):
        Presentation(**presentation(route_flags=("a", "b", "a")))


@pytest.mark.parametrize("value", ["0" * 63, "A" * 64, "g" * 64])
def test_presentation_fingerprint_is_sha256_hex(value: str) -> None:
    """Each fingerprint value is 64 lower-case hex characters."""
    with pytest.raises(ValidationError, match="fingerprint"):
        Presentation(**presentation(fingerprint={"graph": value}))


def test_models_are_frozen_and_closed() -> None:
    """Unknown fields are refused and instances are immutable."""
    with pytest.raises(ValidationError):
        FactPresentation(label="L", group=None, colour="red")  # type: ignore[call-arg]
    item = FactPresentation(label="L", group=None)
    with pytest.raises(ValidationError):
        item.label = "M"  # type: ignore[misc]

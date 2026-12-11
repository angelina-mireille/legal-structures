"""The presentation interface (DS6c1): structured data a renderer may print with a result.

Core defines these models and owns the layout (core.render); a caller outside core fills
them with approved words and recorded data only. A presentation holds no finished lines:
labels, notes, links and route reports, keyed by fact string and by group.

Pure data: no I/O, no clock, and nothing is imported from outside core.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.evaluator import Fact
from core.graph import Evidence

LinkDirection = Literal["recorded", "against"]

_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")


class _Frozen(BaseModel):
    """Base for every presentation model: unknown fields are rejected, instances immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class PathLink(_Frozen):
    """One edge as a walk crossed it: in its recorded direction or against it.

    means is the recorded text of a supports or controls edge; through lists the entity ids
    a funds or supports edge records (possibly empty).
    """

    edge_id: str
    kind: str
    from_: str = Field(alias="from")
    to: str
    direction: LinkDirection
    means: str | None = None
    through: tuple[str, ...] = ()

    @property
    def start(self) -> str:
        """The node the walk left from."""
        return self.from_ if self.direction == "recorded" else self.to

    @property
    def end(self) -> str:
        """The node the walk reached."""
        return self.to if self.direction == "recorded" else self.from_


def _check_walk(links: Sequence[PathLink]) -> None:
    """Refuse an empty walk, or one whose link does not start where the previous ended."""
    if not links:
        raise ValueError("a path or route needs at least one link")
    for before, after in zip(links, links[1:], strict=False):
        if after.start != before.end:
            raise ValueError(
                f"links are not contiguous: {before.edge_id} ends at {before.end},"
                f" {after.edge_id} starts at {after.start}"
            )


# ---- Notes ---------------------------------------------------------------------------------


class RestsOnNote(_Frozen):
    """The excluded-source record a fact rests on, with its role's label."""

    kind: Literal["rests_on"]
    role_label: str
    record_id: str


class PathNote(_Frozen):
    """The path that makes a fact true (or the link a fact is about), in walk order."""

    kind: Literal["path"]
    links: tuple[PathLink, ...]

    @model_validator(mode="after")
    def _check(self) -> PathNote:
        """Non-empty and contiguous."""
        _check_walk(self.links)
        return self


class MatchBasisNote(_Frozen):
    """The basis of the match ending a true fact's path, with its label."""

    kind: Literal["match_basis"]
    code: str
    label: str


class LegalGapNote(_Frozen):
    """An open question of law, with its label."""

    kind: Literal["legal_gap"]
    code: str
    label: str


class FactGapNote(_Frozen):
    """A gap in the recorded facts: its code, all its slots and its label."""

    kind: Literal["fact_gap"]
    code: str
    slots: dict[str, str | tuple[str, ...]]
    label: str


class CounselFlagNote(_Frozen):
    """A fact-level counsel flag, its text already resolved for the fact's role."""

    kind: Literal["counsel_flag"]
    flag_id: str
    text: str


class EvidenceNote(_Frozen):
    """What a fact's value was found on: ids (attestations, screenings) or an evidence
    block. Exactly one is given. Printed only in JSON."""

    kind: Literal["evidence"]
    ids: tuple[str, ...] = ()
    evidence: Evidence | None = None

    @model_validator(mode="after")
    def _check(self) -> EvidenceNote:
        """Exactly one of ids (non-empty) or evidence."""
        if bool(self.ids) == (self.evidence is not None):
            raise ValueError("an evidence note has exactly one of ids or evidence")
        return self


Note = Annotated[
    RestsOnNote
    | PathNote
    | MatchBasisNote
    | LegalGapNote
    | FactGapNote
    | CounselFlagNote
    | EvidenceNote,
    Field(discriminator="kind"),
]


# ---- Facts, route reports and the presentation -------------------------------------------------


class FactPresentation(_Frozen):
    """One fact as presented: its label, its group (a role, or None) and its notes."""

    label: str
    group: str | None
    notes: tuple[Note, ...] = ()


class RouteReport(_Frozen):
    """The routes to a group's record that no fact found true explains."""

    role_label: str
    record_id: str
    routes: tuple[tuple[PathLink, ...], ...]
    truncated: bool
    max_routes: int

    @model_validator(mode="after")
    def _check(self) -> RouteReport:
        """Each route non-empty and contiguous."""
        for route in self.routes:
            _check_walk(route)
        return self


class Presentation(_Frozen):
    """Everything a renderer may print beyond the result: the facts it was built from,
    each fact's presentation, route reports by group, and the inputs' fingerprints.

    route_flags is a layout hint (DS6d1): the ids of the counsel flags that concern the route
    report, which print last in a regime's block of shared flags, in this order. It is not
    written to the JSON."""

    facts: dict[str, Fact]
    fact_presentations: dict[str, FactPresentation]
    route_reports: dict[str, RouteReport]
    group_order: tuple[str, ...]
    fingerprint: dict[str, str]
    route_flags: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _check(self) -> Presentation:
        """group_order lists each route-report group once; fingerprints are SHA-256 hex;
        route_flags has no repeats."""
        if len(set(self.group_order)) != len(self.group_order) or set(self.group_order) != set(
            self.route_reports
        ):
            raise ValueError("group_order must list each route_reports group exactly once")
        bad = sorted(
            name for name, value in self.fingerprint.items() if not _SHA256_HEX.match(value)
        )
        if bad:
            raise ValueError(f"fingerprint values must be SHA-256 hex: {', '.join(bad)}")
        if len(set(self.route_flags)) != len(self.route_flags):
            raise ValueError("route_flags must not list an id twice")
        return self

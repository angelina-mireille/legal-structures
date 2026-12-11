"""Filling the presentation interface (DS6c1): approved words and recorded data only.

present_role_facts and present_eu_facts derive a fact set and build the presentation from
that one set, so the two always match (C4). core.render owns the layout; this module only
supplies labels, notes, links and route reports, and the inputs' fingerprints.

Facts a rule for the subject's kind reads but the run did not derive get a label-only
presentation (group None, no notes), so a memo can print "(not supplied)" with a label.
Only this module works out those names, so callers cannot get them wrong.

Pure: no I/O, no clock, and inputs are never changed. This module names no source.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator, Mapping, Sequence
from typing import Final

from pydantic import BaseModel

from core.evaluator import TriValue
from core.graph import ControlsEdge, Edge, FundsEdge, Graph, SupportsEdge
from core.presentation import (
    CounselFlagNote,
    EvidenceNote,
    FactGapNote,
    FactPresentation,
    LegalGapNote,
    MatchBasisNote,
    Note,
    PathLink,
    PathNote,
    Presentation,
    RestsOnNote,
    RouteReport,
)
from core.rules import AllExpr, AnyExpr, Expr, FactExpr, NotExpr, RulePack
from downstream.eu_facts import (
    FLAG_PROVIDER_SERVICE_MODIFICATION,
    EuDerivation,
    EuFactSet,
    derive_eu_model_facts,
)
from downstream.excluded_sources import ExcludedSource, MatchFile
from downstream.facts import (
    ALL_FACT_SPECS,
    EU_FACT_SPECS,
    FLAG_DOCUMENTED_AFFILIATE_MATCH,
    FLAG_DOCUMENTED_ALIAS_MATCH,
    FLAG_INDIRECT_STAKE,
    FLAG_LISTED_ASSET_MATCH,
    FLAG_STAKE_AGGREGATION,
    FLAG_SUCCESSOR_MATCH,
    MAX_UNASSESSED_PATHS,
    SUPPLIED_FACTS,
    ComputeComparison,
    Derivation,
    DeveloperDistinct,
    FactSpec,
    UnassessedPath,
)
from downstream.labels import LEGAL_GAP_LABELS, MATCH_BASIS_LABELS, fact_gap_text
from downstream.model_facts import LoadedModelFacts
from downstream.roles import (
    RECORD_ROLES,
    ROLE_LABELS,
    SLOT,
    RoleFactSet,
    derive_role_facts,
    resolve_text,
)
from downstream.settings import LoadedSetting

# The rule-level counsel flags that concern the route report (DS6d1): they print last in a
# regime's block of shared flags, in this order, beside the regime route list.
ROUTE_FLAGS: Final[tuple[str, ...]] = ("developed_by_not_using", "distillation_not_variant")

# The roles whose facts carry a rests-on note (DoW roles only).
_RESTS_ON_ROLES: Final[frozenset[str]] = frozenset({"dow_named", "dow_listed", "dow_assets"})

_SPECS: Final[Mapping[str, FactSpec]] = {spec.fact: spec for spec in ALL_FACT_SPECS}
_EU_FACTS: Final[frozenset[str]] = frozenset(spec.fact for spec in EU_FACT_SPECS)
# Facts keyed without a role prefix: the supplied context facts and the EU facts.
_UNPREFIXED: Final[frozenset[str]] = SUPPLIED_FACTS | _EU_FACTS
_ROLES: Final[tuple[str, ...]] = tuple(dict.fromkeys(RECORD_ROLES.values()))
_RECORD_OF: Final[Mapping[str, str]] = {role: rid for rid, role in RECORD_ROLES.items()}


def _flag_table() -> dict[str, str]:
    """Flag id -> text, for every fact-level flag a derivation can list: each spec's flags
    and the situational flags. One id with two texts raises."""
    situational = (
        FLAG_SUCCESSOR_MATCH,
        FLAG_DOCUMENTED_AFFILIATE_MATCH,
        FLAG_DOCUMENTED_ALIAS_MATCH,
        FLAG_LISTED_ASSET_MATCH,
        FLAG_INDIRECT_STAKE,
        FLAG_STAKE_AGGREGATION,
        FLAG_PROVIDER_SERVICE_MODIFICATION,
    )
    table: dict[str, str] = {}
    for flag in (*(f for spec in ALL_FACT_SPECS for f in spec.flags), *situational):
        if table.setdefault(flag.id, flag.text) != flag.text:
            raise ValueError(f"counsel flag {flag.id} has two texts")
    return table


_FLAG_TEXTS: Final[Mapping[str, str]] = _flag_table()


# ---- Names, labels and texts ----------------------------------------------------------------


def _resolve(role: str | None, text: str) -> str:
    """text with the role slot filled; text with the slot and no role raises."""
    if role is None:
        if SLOT in text:
            raise ValueError(f"text has {SLOT} but the fact has no role: {text!r}")
        return text
    return resolve_text(role, text)


def _spec_of(name: str) -> tuple[str | None, FactSpec]:
    """(role, spec) for a fact name as keyed in a fact set: "<role>.<fact>" for a derived
    US fact, the bare fact for a supplied context fact or an EU fact. Raises ValueError
    naming the fact if it names no fact spec so keyed."""
    head, _, rest = name.partition(".")
    if head in _ROLES and rest in _SPECS and rest not in _UNPREFIXED:
        return head, _SPECS[rest]
    if name in _UNPREFIXED:
        return None, _SPECS[name]
    raise ValueError(
        f"fact {name} names no fact spec (a role prefix from RECORD_ROLES and a derived fact,"
        " or a supplied or EU fact with no prefix)"
    )


def _label(name: str) -> tuple[str | None, str]:
    """(role, the memo label resolved for the role) of a fact name."""
    role, spec = _spec_of(name)
    return role, _resolve(role, spec.memo_label)


def _expr_facts(expr: Expr) -> Iterator[str]:
    """Every fact a trigger expression reads, depth-first, left to right."""
    if isinstance(expr, FactExpr):
        yield expr.fact
    elif isinstance(expr, NotExpr):
        yield from _expr_facts(expr.not_)
    elif isinstance(expr, AllExpr):
        for child in expr.all:
            yield from _expr_facts(child)
    elif isinstance(expr, AnyExpr):
        for child in expr.any:
            yield from _expr_facts(child)


def _pack_facts(pack: RulePack, kind: str) -> list[str]:
    """Every fact a rule for kind reads (trigger or interpretations), each once, sorted."""
    names: set[str] = set()
    for rule in pack.rules:
        if rule.applies_to != kind:
            continue
        triggers = [rule.trigger] if rule.trigger is not None else []
        triggers += [item.trigger for item in rule.interpretations or ()]
        for trigger in triggers:
            names.update(_expr_facts(trigger))
    return sorted(names)


def _label_only(pack: RulePack, kind: str, derived: Mapping[str, object]) -> dict:
    """A label-only presentation for each fact the pack's rules for kind read that the run
    did not derive (group None, no notes, no route report)."""
    return {
        name: FactPresentation(label=_label(name)[1], group=None)
        for name in _pack_facts(pack, kind)
        if name not in derived
    }


def _subject_kind(graph: Graph, subject_id: str) -> str:
    """The subject node's kind."""
    return next(node.kind for node in graph.nodes if node.id == subject_id)


def _flag_notes(
    role: str | None, derivation: Derivation | EuDerivation
) -> Iterator[CounselFlagNote]:
    """A counsel-flag note for each of a derivation's flag ids, its text resolved for the
    role. An id with no flag text raises ValueError."""
    for flag_id in derivation.flag_ids:
        if flag_id not in _FLAG_TEXTS:
            raise ValueError(f"{derivation.fact}: unknown counsel flag {flag_id}")
        text = _resolve(role, _FLAG_TEXTS[flag_id])
        yield CounselFlagNote(kind="counsel_flag", flag_id=flag_id, text=text)


# ---- Links ------------------------------------------------------------------------------------


def _walk(graph: Graph, start: str, edge_ids: Sequence[str]) -> tuple[PathLink, ...]:
    """The edges, walked from start in order, each in its recorded direction or against it,
    with a supports or controls edge's means and a funds or supports edge's through."""
    by_id: dict[str, Edge] = {edge.id: edge for edge in graph.edges}
    node = start
    links: list[PathLink] = []
    for edge_id in edge_ids:
        edge = by_id[edge_id]
        if edge.from_ == node:
            direction, node = "recorded", edge.to
        elif edge.to == node:
            direction, node = "against", edge.from_
        else:
            raise ValueError(f"edge {edge_id} does not touch {node}: the path is not a walk")
        links.append(
            PathLink(
                edge_id=edge.id,
                kind=edge.kind,
                from_=edge.from_,
                to=edge.to,
                direction=direction,
                means=edge.means if isinstance(edge, ControlsEdge | SupportsEdge) else None,
                through=edge.through if isinstance(edge, FundsEdge | SupportsEdge) else (),
            )
        )
    return tuple(links)


# ---- Fingerprints -------------------------------------------------------------------------------


def _sha256(model: BaseModel) -> str:
    """SHA-256 hex of the model's JSON dump, keys sorted, no spaces."""
    text = json.dumps(model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---- US ------------------------------------------------------------------------------------------


def _role_of(key: str) -> str | None:
    """A fact-set key's role: None for a supplied context fact, else its prefix."""
    return None if key in SUPPLIED_FACTS else key.split(".", 1)[0]


def _us_notes(
    graph: Graph, subject_id: str, role: str | None, derivation: Derivation
) -> tuple[Note, ...]:
    """A derivation's notes: rests on (DoW roles), path and match basis (TRUE), legal and
    fact gaps, counsel flags resolved for the role, evidence ids (FALSE)."""
    notes: list[Note] = []
    if role in _RESTS_ON_ROLES:
        notes.append(
            RestsOnNote(kind="rests_on", role_label=ROLE_LABELS[role], record_id=_RECORD_OF[role])
        )
    is_true = derivation.value is TriValue.TRUE
    if is_true and derivation.path:
        notes.append(PathNote(kind="path", links=_walk(graph, subject_id, derivation.path)))
    if is_true and derivation.match_basis is not None:
        code = derivation.match_basis
        notes.append(MatchBasisNote(kind="match_basis", code=code, label=MATCH_BASIS_LABELS[code]))
    notes += [
        LegalGapNote(kind="legal_gap", code=code, label=LEGAL_GAP_LABELS[code])
        for code in derivation.legal_gaps
    ]
    notes += [
        FactGapNote(
            kind="fact_gap",
            code=gap.code,
            slots=dict(gap.slots),
            label=fact_gap_text(gap.code, dict(gap.slots)),
        )
        for gap in derivation.fact_gaps
    ]
    notes += _flag_notes(role, derivation)
    if derivation.value is TriValue.FALSE and derivation.evidence_ids:
        notes.append(EvidenceNote(kind="evidence", ids=derivation.evidence_ids))
    return tuple(notes)


def _route_report(
    graph: Graph, subject_id: str, role: str, paths: Sequence[UnassessedPath], truncated: bool
) -> RouteReport:
    """One role's unassessed routes, each walked from the subject (D81)."""
    return RouteReport(
        role_label=ROLE_LABELS[role],
        record_id=_RECORD_OF[role],
        routes=tuple(_walk(graph, subject_id, [e.id for e in path.edges]) for path in paths),
        truncated=truncated,
        max_routes=MAX_UNASSESSED_PATHS,
    )


def present_role_facts(
    graph: Graph,
    subject_id: str,
    matches: MatchFile,
    records: Sequence[ExcludedSource],
    setting: LoadedSetting,
    *,
    pack: RulePack,
) -> tuple[RoleFactSet, Presentation]:
    """derive_role_facts, and the presentation built from that one fact set (DS6c1).

    Every derived fact gets its label (resolved for its role) and notes; each role run gets
    a route report; each fact a rule for the subject's kind reads that the run did not
    derive gets a label-only presentation. The fingerprint hashes the graph and the match
    file; route_flags is ROUTE_FLAGS. Raises ValueError for a fact that names no fact spec.
    """
    facts = derive_role_facts(graph, subject_id, matches, records, setting)
    presented: dict[str, FactPresentation] = {}
    for key, derivation in facts.derivations.items():
        role, label = _label(key)
        if role != _role_of(key):
            raise ValueError(f"fact {key}: its role does not match its key")
        presented[key] = FactPresentation(
            label=label, group=role, notes=_us_notes(graph, subject_id, role, derivation)
        )
    presented.update(_label_only(pack, _subject_kind(graph, subject_id), facts.facts))
    order = tuple(role for role in _ROLES if role in facts.unassessed_paths)
    reports = {
        role: _route_report(
            graph,
            subject_id,
            role,
            facts.unassessed_paths[role],
            facts.unassessed_truncated[role],
        )
        for role in order
    }
    presentation = Presentation(
        facts=facts.facts,
        fact_presentations=dict(sorted(presented.items())),
        route_reports=reports,
        group_order=order,
        fingerprint={"graph": _sha256(graph), "match_file": _sha256(matches)},
        route_flags=ROUTE_FLAGS,
    )
    return facts, presentation


# ---- EU ----------------------------------------------------------------------------------------


def _subject_developer(graph: Graph, subject_id: str) -> str:
    """The subject's one developer; none or several raises."""
    found = [e.to for e in graph.edges if e.kind == "developed_by" and e.from_ == subject_id]
    if len(found) != 1:
        raise ValueError(f"{subject_id} has {len(found)} developers; a control chain needs one")
    return found[0]


def _eu_notes(
    graph: Graph, subject_id: str, spec: FactSpec, derivation: EuDerivation
) -> tuple[Note, ...]:
    """An EU derivation's notes: the derived_from link of a comparison; the control chain
    of a developer fact FALSE through control; the fact gap; counsel flags; a supplied fact's
    evidence."""
    notes: list[Note] = []
    if isinstance(spec.pattern, ComputeComparison) and derivation.edge_id is not None:
        notes.append(PathNote(kind="path", links=_walk(graph, subject_id, [derivation.edge_id])))
    if (
        isinstance(spec.pattern, DeveloperDistinct)
        and derivation.value is TriValue.FALSE
        and derivation.link == "control"
    ):
        start = _subject_developer(graph, subject_id)
        notes.append(PathNote(kind="path", links=_walk(graph, start, derivation.control_edge_ids)))
    if derivation.unknown_reason is not None:
        code = derivation.unknown_reason
        notes.append(
            FactGapNote(kind="fact_gap", code=code, slots={}, label=fact_gap_text(code, {}))
        )
    notes += _flag_notes(None, derivation)
    if derivation.evidence is not None:
        notes.append(EvidenceNote(kind="evidence", evidence=derivation.evidence))
    return tuple(notes)


def present_eu_facts(
    graph: Graph,
    subject_id: str,
    model_facts: LoadedModelFacts,
    *,
    pack: RulePack,
) -> tuple[EuFactSet, Presentation]:
    """derive_eu_model_facts, and the presentation built from that one fact set (DS6c1).

    Labels from the EU fact specs (no group); notes as _eu_notes; no route reports. The
    fingerprint hashes the graph and the loaded model-facts file.
    """
    facts = derive_eu_model_facts(graph, subject_id, model_facts)
    presented: dict[str, FactPresentation] = {}
    for name, derivation in facts.derivations.items():
        role, spec = _spec_of(name)
        presented[name] = FactPresentation(
            label=_resolve(role, spec.memo_label),
            group=None,
            notes=_eu_notes(graph, subject_id, spec, derivation),
        )
    presented.update(_label_only(pack, _subject_kind(graph, subject_id), facts.facts))
    presentation = Presentation(
        facts=facts.facts,
        fact_presentations=dict(sorted(presented.items())),
        route_reports={},
        group_order=(),
        fingerprint={"graph": _sha256(graph), "model_facts": _sha256(model_facts)},
    )
    return facts, presentation

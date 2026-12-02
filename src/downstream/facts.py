"""Graph-to-facts mapping (DS3b, D75-D83).

derive_facts turns a graph, a match file, one excluded-source record and a loaded setting
into the evaluator's facts for one software subject, with a derivation record for each
fact and a list of unassessed paths. It decides no legal outcome; rules do (DS3c).

The fact-spec table (FACT_SPECS) is data only: each entry names a fact, one of four
pattern types with its parameters, a memo label and the fact-level counsel flags.

Fail closed (D33, D76): a derived fact is TRUE when a qualifying path exists, graded at
the weakest link of the strongest path (the match counts as the last link). It is FALSE
only when no path exists and the completeness evidence for its pattern (attestations and
the record's screening) is present, graded at the weakest piece used. Otherwise UNKNOWN.

Pure: no I/O, no clock, and inputs are never changed. This module names no source.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from core.evaluator import GRADE_RANK, Fact, TriValue
from core.graph import LINEAGE_SCOPE_KINDS, Attestation, Edge, EvidenceGrade, Graph
from core.rules import CounselFlag
from downstream.excluded_sources import ExcludedSource, Match, MatchFile, Screening
from downstream.settings import LoadedSetting

Party = Literal["provided_by", "developed_by"]

_SUBJECT_KIND: Final[str] = "software"
_PARTY_SCOPE: Final[Mapping[str, str]] = {"provided_by": "providers", "developed_by": "developers"}
MAX_UNASSESSED_PATHS: Final[int] = 20


class FactsError(Exception):
    """Raised when facts cannot be derived as asked. problems lists every reason."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        super().__init__("\n".join(self.problems))


class _Frozen(BaseModel):
    """Base for every model here: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


# ---- Pattern types (data only) ---------------------------------------------------------


class Segment(_Frozen):
    """One step of a lineage walk: a set of edge kinds, taken min_count or more times."""

    kinds: frozenset[str]
    min_count: Literal[0, 1]


class DirectParty(_Frozen):
    """TRUE if the subject has a party edge (provided_by or developed_by) to a named source."""

    type: Literal["direct_party"] = "direct_party"
    party: Party


class AffiliateParty(_Frozen):
    """TRUE if an entity the subject's party edges reach is linked to a named source by
    chains of controls edges (either way, or through a common controller)."""

    type: Literal["affiliate_party"] = "affiliate_party"
    party: Party


class LineageWalk(_Frozen):
    """TRUE if ordered segments lead from the subject to an end node, then an end edge
    (one of end_parties) leads to a named source. contains, if set, is an edge kind the
    segments must use at least once."""

    type: Literal["lineage_walk"] = "lineage_walk"
    segments: tuple[Segment, ...]
    contains: str | None = None
    end_kinds: frozenset[str]
    end_parties: frozenset[Party]


class Supplied(_Frozen):
    """Taken from the setting file; UNKNOWN when the setting leaves it out."""

    type: Literal["supplied"] = "supplied"


Pattern = Annotated[
    DirectParty | AffiliateParty | LineageWalk | Supplied, Field(discriminator="type")
]


class FactSpec(_Frozen):
    """One fact: its string, pattern, memo label and fact-level counsel flags."""

    fact: str
    pattern: Pattern
    memo_label: str
    flags: tuple[CounselFlag, ...] = ()


# ---- Counsel flags (D80) ----------------------------------------------------------------

FLAG_LINEAGE_DEPTH: Final = CounselFlag(
    id="lineage_depth",
    text=(
        "The order sets no limit on how remote 'developed using' can be; v0 counts a lineage"
        " path of any length. A reading, for counsel."
    ),
)
FLAG_INDIRECT_CONTROL: Final = CounselFlag(
    id="indirect_control",
    text=(
        "Footnotes 9 and 12 say 'directly or indirectly'; v0 treats a chain of controls edges"
        " as indirect control. A reading, for counsel."
    ),
)
FLAG_OWNS_NOT_CONTROL: Final = CounselFlag(
    id="owns_not_control",
    text=(
        "Ownership stakes are not read as control; control is recorded only by controls edges,"
        " and completeness statements cover control however it arises. A stake linking the"
        " subject to the named source appears in the unassessed-paths list."
    ),
)
FLAG_IMPLEMENTATION_PATTERN: Final = CounselFlag(
    id="implementation_pattern",
    text=(
        "'Third party implementations' (footnote 13) is read as running a named-source model"
        " or a model derived from its weights; distillation and training on outputs do not"
        " count. A reading, for counsel."
    ),
)
FLAG_COMPONENT_AS_PROVIDED: Final = CounselFlag(
    id="component_as_provided",
    text=(
        "Treating a component inside the product as a product provided by the named source is"
        " a reading, for counsel."
    ),
)
FLAG_CODE_FIRST: Final = CounselFlag(
    id="code_first",
    text=(
        "'Implementations' could be read as referring first to code; v0 counts code use under"
        " the broad reading only. A reading, for counsel."
    ),
)

# ---- The fact-spec table (D79) ------------------------------------------------------------

_INCORPORATES_1 = Segment(kinds=frozenset({"incorporates"}), min_count=1)
_DERIVED_1 = Segment(kinds=frozenset({"derived_from"}), min_count=1)
_DERIVED_0 = Segment(kinds=frozenset({"derived_from"}), min_count=0)
_LINEAGE_1 = Segment(kinds=LINEAGE_SCOPE_KINDS, min_count=1)
_MODEL = frozenset({"model"})
_ANY_END = frozenset({"model", "dataset", "software"})
_DEVELOPED = frozenset({"developed_by"})


def _reading_b(kind: str) -> LineageWalk:
    """A reading_b walk: any lineage-scope steps, containing one edge of kind."""
    return LineageWalk(
        segments=(_LINEAGE_1,), contains=kind, end_kinds=_ANY_END, end_parties=_DEVELOPED
    )


FACT_SPECS: Final[tuple[FactSpec, ...]] = (
    FactSpec(
        fact="software.provided_by_named_source",
        pattern=DirectParty(party="provided_by"),
        memo_label="Provided by the named source",
    ),
    FactSpec(
        fact="software.developed_by_named_source",
        pattern=DirectParty(party="developed_by"),
        memo_label="Developed by the named source",
    ),
    FactSpec(
        fact="software.provided_by_affiliate_of_named_source",
        pattern=AffiliateParty(party="provided_by"),
        memo_label="Provided by an affiliate of the named source",
        flags=(FLAG_INDIRECT_CONTROL, FLAG_OWNS_NOT_CONTROL),
    ),
    FactSpec(
        fact="software.developed_by_affiliate_of_named_source",
        pattern=AffiliateParty(party="developed_by"),
        memo_label="Developed by an affiliate of the named source",
        flags=(FLAG_INDIRECT_CONTROL, FLAG_OWNS_NOT_CONTROL),
    ),
    FactSpec(
        fact="software.incorporates_named_source_model",
        pattern=LineageWalk(segments=(_INCORPORATES_1,), end_kinds=_MODEL, end_parties=_DEVELOPED),
        memo_label="Incorporates a named-source model",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.incorporates_model_derived_from_named_source_model",
        pattern=LineageWalk(
            segments=(_INCORPORATES_1, _DERIVED_1), end_kinds=_MODEL, end_parties=_DEVELOPED
        ),
        memo_label="Incorporates a model derived from a named-source model",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.is_third_party_implementation_of_named_source_model",
        pattern=LineageWalk(
            segments=(_INCORPORATES_1, _DERIVED_0), end_kinds=_MODEL, end_parties=_DEVELOPED
        ),
        memo_label="Third-party implementation of a named-source model",
        flags=(FLAG_IMPLEMENTATION_PATTERN, FLAG_LINEAGE_DEPTH),
    ),
    FactSpec(
        fact="software.incorporates_named_source_software",
        pattern=LineageWalk(
            segments=(_INCORPORATES_1,),
            end_kinds=frozenset({"software"}),
            end_parties=frozenset({"provided_by", "developed_by"}),
        ),
        memo_label="Incorporates named-source software",
        flags=(FLAG_COMPONENT_AS_PROVIDED, FLAG_LINEAGE_DEPTH),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_distillation",
        pattern=_reading_b("distilled_from"),
        memo_label="Lineage path to the named source includes distillation",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_training_on_outputs",
        pattern=_reading_b("trained_on_output_of"),
        memo_label="Lineage path to the named source includes training on model outputs",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_tool_use",
        pattern=_reading_b("developed_with_tool"),
        memo_label="Lineage path to the named source includes development with a tool",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_code_use",
        pattern=_reading_b("uses_code_from"),
        memo_label="Lineage path to the named source includes use of code",
        flags=(FLAG_CODE_FIRST, FLAG_LINEAGE_DEPTH),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_dataset_training",
        pattern=_reading_b("trained_on"),
        memo_label="Lineage path to the named source includes training on a dataset",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="context.civilian_agency_it_or_procurement",
        pattern=Supplied(),
        memo_label="In civilian agency IT or procurement",
    ),
    FactSpec(
        fact="context.nss_or_sci_system",
        pattern=Supplied(),
        memo_label=(
            "National security system, or compartmented information system ('secure' in the"
            " order's Applies To; 'sensitive' in footnote 8 and the statute)"
        ),
    ),
    FactSpec(
        fact="context.used_to_provide_to_civilian_agencies",
        pattern=Supplied(),
        memo_label="Used to provide products and services to civilian agencies",
    ),
)

SUPPLIED_FACTS: Final[frozenset[str]] = frozenset(
    spec.fact for spec in FACT_SPECS if isinstance(spec.pattern, Supplied)
)


# ---- Results ------------------------------------------------------------------------------


class Derivation(_Frozen):
    """How one fact was reached.

    TRUE: path (ordered edge ids), match_id and path_length (edges). FALSE: evidence_ids
    (attestations and screening used). UNKNOWN: reasons in plain words. Always flag_ids.
    """

    fact: str
    value: TriValue
    grade: EvidenceGrade | None
    path: tuple[str, ...] = ()
    match_id: str | None = None
    path_length: int | None = None
    evidence_ids: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()
    flag_ids: tuple[str, ...] = ()


class UnassessedEdge(_Frozen):
    """One edge on an unassessed path."""

    id: str
    kind: str


class UnassessedPath(_Frozen):
    """A route from the subject to a named source that no TRUE fact explains (D81)."""

    edges: tuple[UnassessedEdge, ...]


class FactSet(_Frozen):
    """Every table fact, its derivation, and the unassessed paths."""

    facts: dict[str, Fact]
    derivations: dict[str, Derivation]
    unassessed_paths: tuple[UnassessedPath, ...]
    unassessed_truncated: bool


# ---- Context --------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Context:
    """What every pattern reads: the graph indexes, the named sources and the coverage."""

    subject: str
    record_id: str
    kind_of: Mapping[str, str]
    out_edges: Mapping[str, tuple[Edge, ...]]
    in_edges: Mapping[str, tuple[Edge, ...]]
    named: Mapping[str, Match]  # S: entity id -> its match to the record
    screening: Screening | None
    coverage: Mapping[str, Mapping[str, Attestation]]  # scope -> node -> strongest


@dataclass(frozen=True)
class _Candidate:
    """A qualifying path: its edges in walk order and the match at its end."""

    edges: tuple[Edge, ...]
    match: Match


def _rank(grade: EvidenceGrade) -> int:
    """The grade's rank, weakest first (D2)."""
    return GRADE_RANK[grade]


def _weakest(grades: Iterable[EvidenceGrade]) -> EvidenceGrade:
    """The weakest of the grades."""
    return min(grades, key=_rank)


def _candidate_grade(candidate: _Candidate) -> EvidenceGrade:
    """A path's grade: the weakest of its edges and its match (D76)."""
    return _weakest(
        [*(edge.evidence.grade for edge in candidate.edges), candidate.match.evidence.grade]
    )


def _best(candidates: Iterable[_Candidate]) -> _Candidate | None:
    """The strongest path, then fewest edges, then smallest sorted edge ids."""
    return min(
        candidates,
        key=lambda c: (
            -_rank(_candidate_grade(c)),
            len(c.edges),
            tuple(sorted(edge.id for edge in c.edges)),
        ),
        default=None,
    )


def _reach(start: str, out_edges: Mapping[str, tuple[Edge, ...]], kinds: frozenset[str]) -> set:
    """Every node reached from start over edges of kinds, in stored direction (not start)."""
    seen: set[str] = set()
    todo = [start]
    while todo:
        for edge in out_edges.get(todo.pop(), ()):
            if edge.kind in kinds and edge.to not in seen and edge.to != start:
                seen.add(edge.to)
                todo.append(edge.to)
    return seen


def _controllers_above(entity: str, in_edges: Mapping[str, tuple[Edge, ...]]) -> set[str]:
    """Every entity with a chain of controls edges leading to entity (not entity itself)."""
    seen: set[str] = set()
    todo = [entity]
    while todo:
        for edge in in_edges.get(todo.pop(), ()):
            if edge.kind == "controls" and edge.from_ not in seen and edge.from_ != entity:
                seen.add(edge.from_)
                todo.append(edge.from_)
    return seen


def _closure(entity: str, ctx: _Context) -> set[str]:
    """C(x): x plus every entity with a controls chain to x. Owns edges are never read."""
    return {entity} | _controllers_above(entity, ctx.in_edges)


# Entity scope -> the one edge kind its upstream coverage walks backwards (D77, D104).
_ENTITY_SCOPE_EDGE: Final[Mapping[str, str]] = {
    "controllers": "controls",
    "owners": "owns",
    "funders": "funds",
    "supporters": "supports",
}


def _entities_above(entity: str, in_edges: Mapping[str, tuple[Edge, ...]], kind: str) -> set:
    """Every entity with a chain of edges of kind leading to entity (not entity itself).

    Only edge endpoints are read; through lists are never walked (D104).
    """
    seen: set[str] = set()
    todo = [entity]
    while todo:
        for edge in in_edges.get(todo.pop(), ()):
            if edge.kind == kind and edge.from_ not in seen and edge.from_ != entity:
                seen.add(edge.from_)
                todo.append(edge.from_)
    return seen


def _coverage(
    graph: Graph,
    out_edges: Mapping[str, tuple[Edge, ...]],
    in_edges: Mapping[str, tuple[Edge, ...]],
) -> dict[str, dict[str, Attestation]]:
    """For each scope, each covered node mapped to its strongest attestation (D77, D105).

    Ties keep the attestation with the smallest id.
    """
    coverage: dict[str, dict[str, Attestation]] = {
        scope: {}
        for scope in (
            "lineage",
            "developers",
            "providers",
            "controllers",
            "owners",
            "funders",
            "supporters",
        )
    }
    for att in sorted(graph.attestations, key=lambda a: a.id):
        nodes = {att.subject}
        if att.coverage == "upstream":
            if att.scope in _ENTITY_SCOPE_EDGE:
                nodes |= _entities_above(att.subject, in_edges, _ENTITY_SCOPE_EDGE[att.scope])
            else:
                nodes |= _reach(att.subject, out_edges, LINEAGE_SCOPE_KINDS)
        by_node = coverage[att.scope]
        for node in nodes:
            held = by_node.get(node)
            if held is None or _rank(att.evidence.grade) > _rank(held.evidence.grade):
                by_node[node] = att
    return coverage


def _context(graph: Graph, subject_id: str, matches: MatchFile, record: ExcludedSource) -> _Context:
    """Index the graph and select the record's matches and screening."""
    out_edges: dict[str, list[Edge]] = {}
    in_edges: dict[str, list[Edge]] = {}
    for edge in graph.edges:
        out_edges.setdefault(edge.from_, []).append(edge)
        in_edges.setdefault(edge.to, []).append(edge)
    out_t = {node: tuple(edges) for node, edges in out_edges.items()}
    in_t = {node: tuple(edges) for node, edges in in_edges.items()}
    return _Context(
        subject=subject_id,
        record_id=record.id,
        kind_of={node.id: node.kind for node in graph.nodes},
        out_edges=out_t,
        in_edges=in_t,
        named={m.entity: m for m in matches.matches if m.excluded_source == record.id},
        screening=next((s for s in matches.screenings if s.excluded_source == record.id), None),
        coverage=_coverage(graph, out_t, in_t),
    )


def scope_coverage(graph: Graph) -> dict[str, dict[str, Attestation]]:
    """Scope -> covered node -> its strongest attestation, for every scope (D77, D105)."""
    out_edges: dict[str, list[Edge]] = {}
    in_edges: dict[str, list[Edge]] = {}
    for edge in graph.edges:
        out_edges.setdefault(edge.from_, []).append(edge)
        in_edges.setdefault(edge.to, []).append(edge)
    return _coverage(
        graph,
        {node: tuple(edges) for node, edges in out_edges.items()},
        {node: tuple(edges) for node, edges in in_edges.items()},
    )


# ---- Completeness and derivations -----------------------------------------------------------


def _completeness(
    ctx: _Context, needs: Iterable[tuple[str, str]]
) -> tuple[list[EvidenceGrade], set[str], set[str]]:
    """Check each (node, scope) need and the screening: grades used, ids used, reasons."""
    grades: list[EvidenceGrade] = []
    ids: set[str] = set()
    reasons: set[str] = set()
    for node, scope in needs:
        att = ctx.coverage[scope].get(node)
        if att is None:
            reasons.add(f"{node} is not covered by a {scope} attestation")
        else:
            grades.append(att.evidence.grade)
            ids.add(att.id)
    if ctx.screening is None:
        reasons.add(f"no screening for record {ctx.record_id}")
    else:
        grades.append(ctx.screening.evidence.grade)
        ids.add(ctx.screening.id)
    return grades, ids, reasons


def _derive(
    spec: FactSpec, ctx: _Context, candidates: Iterable[_Candidate], needs: Iterable[tuple]
) -> tuple[Derivation, _Candidate | None]:
    """TRUE from the best candidate; else FALSE if every need is met; else UNKNOWN."""
    flag_ids = tuple(flag.id for flag in spec.flags)
    best = _best(candidates)
    if best is not None:
        derivation = Derivation(
            fact=spec.fact,
            value=TriValue.TRUE,
            grade=_candidate_grade(best),
            path=tuple(edge.id for edge in best.edges),
            match_id=best.match.id,
            path_length=len(best.edges),
            flag_ids=flag_ids,
        )
        return derivation, best
    grades, ids, reasons = _completeness(ctx, needs)
    if reasons:
        derivation = Derivation(
            fact=spec.fact,
            value=TriValue.UNKNOWN,
            grade=None,
            reasons=tuple(sorted(reasons)),
            flag_ids=flag_ids,
        )
    else:
        derivation = Derivation(
            fact=spec.fact,
            value=TriValue.FALSE,
            grade=_weakest(grades),
            evidence_ids=tuple(sorted(ids)),
            flag_ids=flag_ids,
        )
    return derivation, None


# ---- DIRECT_PARTY and AFFILIATE_PARTY ---------------------------------------------------------


def _party_edges(ctx: _Context, party: str) -> list[Edge]:
    """The subject's edges of the party kind."""
    return [edge for edge in ctx.out_edges.get(ctx.subject, ()) if edge.kind == party]


def _direct_party(spec: FactSpec, pattern: DirectParty, ctx: _Context) -> tuple:
    """E16: a party edge from the subject to S."""
    candidates = [
        _Candidate(edges=(edge,), match=ctx.named[edge.to])
        for edge in _party_edges(ctx, pattern.party)
        if edge.to in ctx.named
    ]
    needs = [(ctx.subject, _PARTY_SCOPE[pattern.party])]
    return _derive(spec, ctx, candidates, needs)


def _chains(start: str, end: str, ctx: _Context) -> list[tuple[Edge, ...]]:
    """Every simple chain of controls edges from start to end, in stored direction."""
    found: list[tuple[Edge, ...]] = []

    def walk(node: str, edges: tuple[Edge, ...], visited: frozenset[str]) -> None:
        for edge in ctx.out_edges.get(node, ()):
            if edge.kind != "controls" or edge.to in visited:
                continue
            if edge.to == end:
                found.append((*edges, edge))
            else:
                walk(edge.to, (*edges, edge), visited | {edge.to})

    if start != end:
        walk(start, (), frozenset({start}))
    return found


def _walk_nodes(start: str, edges: Sequence[Edge]) -> list[str]:
    """The nodes visited walking edges (taken either way) from start."""
    nodes = [start]
    for edge in edges:
        nodes.append(edge.to if edge.from_ == nodes[-1] else edge.from_)
    return nodes


def _affiliate_walks(v: str, s: str, ctx: _Context) -> Iterator[tuple[Edge, ...]]:
    """Controls walks from V to s: s controls V, V controls s, or a third entity both."""
    for chain in _chains(s, v, ctx):
        yield tuple(reversed(chain))
    yield from _chains(v, s, ctx)
    for third in sorted(ctx.kind_of):
        if third in (v, s) or ctx.kind_of[third] != "entity":
            continue
        for up in _chains(third, v, ctx):
            for down in _chains(third, s, ctx):
                walk = (*reversed(up), *down)
                nodes = _walk_nodes(v, walk)
                if len(nodes) == len(set(nodes)):
                    yield walk


def _affiliate_party(spec: FactSpec, pattern: AffiliateParty, ctx: _Context) -> tuple:
    """E17: a party edge to V outside S, with V and some s in S affiliated by control."""
    party_edges = [edge for edge in _party_edges(ctx, pattern.party) if edge.to not in ctx.named]
    candidates = [
        _Candidate(edges=(edge, *walk), match=ctx.named[s])
        for edge in party_edges
        for s in sorted(ctx.named)
        for walk in _affiliate_walks(edge.to, s, ctx)
    ]
    needs: list[tuple[str, str]] = [(ctx.subject, _PARTY_SCOPE[pattern.party])]
    for entity in [edge.to for edge in party_edges] + sorted(ctx.named):
        needs += [(member, "controllers") for member in sorted(_closure(entity, ctx))]
    return _derive(spec, ctx, candidates, needs)


# ---- LINEAGE_WALK ------------------------------------------------------------------------------


def _steps(pattern: LineageWalk, seg: int, count: int, kind: str) -> Iterator[tuple[int, int]]:
    """Segment states an edge of kind can move to from (seg, count)."""
    segments = pattern.segments
    if kind in segments[seg].kinds:
        yield seg, min(count + 1, 1)
    if count < segments[seg].min_count:
        return
    for nxt in range(seg + 1, len(segments)):
        if kind in segments[nxt].kinds:
            yield nxt, 1
        if segments[nxt].min_count > 0:
            return


def _can_end(pattern: LineageWalk, seg: int, count: int) -> bool:
    """The segments are satisfied at (seg, count): this and every later minimum is met."""
    segments = pattern.segments
    return count >= segments[seg].min_count and all(
        later.min_count == 0 for later in segments[seg + 1 :]
    )


def _lineage_candidates(pattern: LineageWalk, ctx: _Context) -> list[_Candidate]:
    """Every simple path matching the segments, then an end edge to S."""
    found: list[_Candidate] = []

    def walk(
        node: str, seg: int, count: int, seen_kind: bool, edges: tuple, visited: frozenset
    ) -> None:
        if _can_end(pattern, seg, count) and seen_kind and ctx.kind_of[node] in pattern.end_kinds:
            for edge in ctx.out_edges.get(node, ()):
                if edge.kind in pattern.end_parties and edge.to in ctx.named:
                    found.append(_Candidate(edges=(*edges, edge), match=ctx.named[edge.to]))
        for edge in ctx.out_edges.get(node, ()):
            if edge.to in visited:
                continue
            for nxt_seg, nxt_count in _steps(pattern, seg, count, edge.kind):
                walk(
                    edge.to,
                    nxt_seg,
                    nxt_count,
                    seen_kind or edge.kind == pattern.contains,
                    (*edges, edge),
                    visited | {edge.to},
                )

    walk(ctx.subject, 0, 0, pattern.contains is None, (), frozenset({ctx.subject}))
    unique = {tuple(e.id for e in c.edges): c for c in found}
    return list(unique.values())


def _walk_set(pattern: LineageWalk, ctx: _Context) -> set[str]:
    """W: the subject plus every node reachable by a prefix of the segments."""
    start = (ctx.subject, 0, 0)
    seen = {start}
    todo = [start]
    while todo:
        node, seg, count = todo.pop()
        for edge in ctx.out_edges.get(node, ()):
            for nxt_seg, nxt_count in _steps(pattern, seg, count, edge.kind):
                state = (edge.to, nxt_seg, nxt_count)
                if state not in seen:
                    seen.add(state)
                    todo.append(state)
    return {node for node, _, _ in seen}


def _lineage_walk(spec: FactSpec, pattern: LineageWalk, ctx: _Context) -> tuple:
    """E18: a segment path to a named-source node; FALSE needs W's coverage and screening."""
    walk_set = _walk_set(pattern, ctx)
    skip_subject = pattern.segments[0].min_count >= 1
    ends = sorted(
        node
        for node in walk_set
        if ctx.kind_of[node] in pattern.end_kinds and not (skip_subject and node == ctx.subject)
    )
    needs = [(node, "lineage") for node in sorted(walk_set)]
    for party in sorted(pattern.end_parties):
        needs += [(node, _PARTY_SCOPE[party]) for node in ends]
    return _derive(spec, ctx, _lineage_candidates(pattern, ctx), needs)


# ---- SUPPLIED ----------------------------------------------------------------------------------


def _supplied(spec: FactSpec, setting: LoadedSetting) -> Derivation:
    """E19: the setting's value and grade, or UNKNOWN when the setting leaves it out."""
    flag_ids = tuple(flag.id for flag in spec.flags)
    item = setting.facts.get(spec.fact)
    if item is None:
        return Derivation(
            fact=spec.fact,
            value=TriValue.UNKNOWN,
            grade=None,
            reasons=(f"not in setting {setting.setting_id}",),
            flag_ids=flag_ids,
        )
    return Derivation(
        fact=spec.fact, value=item.fact.value, grade=item.fact.grade, flag_ids=flag_ids
    )


# ---- Unassessed paths (D81) ---------------------------------------------------------------------


def _shortest_route(ctx: _Context, edges: Sequence[Edge]) -> tuple[Edge, ...] | None:
    """The shortest simple undirected route from the subject to S over edges.

    Ties: fewer edges, then smallest sorted edge ids. None if there is no route.
    """
    adjacent: dict[str, list[tuple[Edge, str]]] = {}
    for edge in edges:
        adjacent.setdefault(edge.from_, []).append((edge, edge.to))
        adjacent.setdefault(edge.to, []).append((edge, edge.from_))
    depth = {ctx.subject: 0}
    frontier = [ctx.subject]
    length = None
    while frontier and length is None:
        nxt: list[str] = []
        for node in frontier:
            for _, other in adjacent.get(node, ()):
                if other not in depth:
                    depth[other] = depth[node] + 1
                    nxt.append(other)
                    if other in ctx.named and length is None:
                        length = depth[other]
        frontier = nxt
    if length is None:
        return None
    routes: list[tuple[Edge, ...]] = []

    def walk(node: str, route: tuple[Edge, ...], visited: frozenset[str]) -> None:
        if len(route) == length:
            if node in ctx.named:
                routes.append(route)
            return
        for edge, other in adjacent.get(node, ()):
            if other not in visited:
                walk(other, (*route, edge), visited | {other})

    walk(ctx.subject, (), frozenset({ctx.subject}))
    return min(routes, key=lambda r: tuple(sorted(edge.id for edge in r)))


def _unassessed(
    graph: Graph, ctx: _Context, explained: set[str]
) -> tuple[tuple[UnassessedPath, ...], bool]:
    """Routes to S left after removing every TRUE fact's path edges; at most 20.

    Each reported route's edges are removed before the next search, so the paths share
    no edges and overlapping routes are not all shown: the list is for visibility, not
    completeness. It changes no fact.
    """
    remaining = [edge for edge in graph.edges if edge.id not in explained]
    paths: list[UnassessedPath] = []
    while True:
        route = _shortest_route(ctx, remaining)
        if route is None:
            return tuple(paths), False
        if len(paths) == MAX_UNASSESSED_PATHS:
            return tuple(paths), True
        paths.append(
            UnassessedPath(edges=tuple(UnassessedEdge(id=e.id, kind=e.kind) for e in route))
        )
        used = {edge.id for edge in route}
        remaining = [edge for edge in remaining if edge.id not in used]


# ---- Entry point -----------------------------------------------------------------------------


def _input_problems(
    graph: Graph, subject_id: str, matches: MatchFile, setting: LoadedSetting
) -> list[str]:
    """A4: subject present and software; match file and setting about this graph and subject."""
    problems: list[str] = []
    kind_of = {node.id: node.kind for node in graph.nodes}
    if subject_id not in kind_of:
        problems.append(f"subject {subject_id} does not exist in the graph")
    elif kind_of[subject_id] != _SUBJECT_KIND:
        problems.append(f"subject {subject_id} has kind {kind_of[subject_id]}, not {_SUBJECT_KIND}")
    if matches.graph_id != graph.graph_id:
        problems.append(f"graph_id {matches.graph_id} does not match the graph ({graph.graph_id})")
    if setting.subject != subject_id:
        problems.append(f"setting subject {setting.subject} is not the subject {subject_id}")
    return sorted(problems)


def _unread_record_problems(matches: MatchFile, record: ExcludedSource) -> list[str]:
    """Fail closed (D117): asset records and non-default-basis matches are not yet read."""
    later = "not yet read by the graph-to-facts mapping (DS4b-mapping)"
    if record.listed_kind == "asset":
        return [f"record {record.id} is an asset record; asset records are {later}"]
    return [
        f"record {record.id}: match {m.id} has basis {m.basis}; matches on a basis other than"
        f" printed_name are {later}"
        for m in matches.matches
        if m.excluded_source == record.id and m.basis != "printed_name"
    ]


def derive_facts(
    graph: Graph,
    subject_id: str,
    matches: MatchFile,
    record: ExcludedSource,
    setting: LoadedSetting,
) -> FactSet:
    """Derive every table fact for the software subject, with derivations (D75-D81).

    Only matches and screenings for record's id count. Any input problem raises one
    FactsError listing all problems.
    """
    problems = _input_problems(graph, subject_id, matches, setting)
    problems += _unread_record_problems(matches, record)
    if problems:
        raise FactsError(problems)
    ctx = _context(graph, subject_id, matches, record)
    derivations: dict[str, Derivation] = {}
    explained: set[str] = set()
    for spec in FACT_SPECS:
        pattern = spec.pattern
        best: _Candidate | None = None
        if isinstance(pattern, Supplied):
            derivation = _supplied(spec, setting)
        elif isinstance(pattern, DirectParty):
            derivation, best = _direct_party(spec, pattern, ctx)
        elif isinstance(pattern, AffiliateParty):
            derivation, best = _affiliate_party(spec, pattern, ctx)
        else:
            derivation, best = _lineage_walk(spec, pattern, ctx)
        if best is not None:
            explained |= {edge.id for edge in best.edges}
        derivations[spec.fact] = derivation
    facts = {name: Fact(value=d.value, grade=d.grade) for name, d in derivations.items()}
    paths, truncated = _unassessed(graph, ctx, explained)
    return FactSet(
        facts=facts,
        derivations=derivations,
        unassessed_paths=paths,
        unassessed_truncated=truncated,
    )

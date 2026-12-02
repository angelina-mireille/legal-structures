"""Excluded-source records and match files (DS2).

An excluded-source record holds, for one named source of one order, every name the order
prints and where it prints it. Records are data files, one per file, named "<id>.yaml";
this module holds no names. Which printed name anchors any test is not decided here.

A match file sits next to a graph and links a graph entity to a record, with an evidence
block grading how well the user has shown that the entity is the one behind the cited
printed names, on the printed names or on a basis the record declares (DS4b-match). Asset
matches link a model or software node to an asset record in the same way. It may also hold
screening statements (DS3a): graded statements that the graph was checked against a record.
The graph itself never holds names.

Both loaders fail closed: they return a whole, valid result or raise one
ExcludedSourceError listing every problem.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Final, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

from core.graph import Evidence, Graph, Id, NonEmptyText
from core.rules import IGNORED_NAMES, STALE_AFTER_DAYS, Regime, SourceId, Verification
from core.yaml_strict import StrictYAMLError, load_yaml

PrintedNameId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,31}$")]
ListedKind = Literal["entity", "asset"]
EntityBasis = Literal["successor", "documented_affiliate", "documented_alias"]
MatchBasisName = Literal["printed_name", "successor", "documented_affiliate", "documented_alias"]
AssetBasis = Literal["declared_name", "published_hash"]

_ENTITY_KIND: Final[str] = "entity"
_ASSET_NODE_KINDS: Final[frozenset[str]] = frozenset({"model", "software"})
_ASSET_BASES: Final[tuple[str, ...]] = ("declared_name", "published_hash")


class ExcludedSourceError(Exception):
    """Raised when records or a match file cannot be loaded. problems lists every reason."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        super().__init__("\n".join(self.problems))


class _Frozen(BaseModel):
    """Base for every model here: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


# ---- Records ---------------------------------------------------------------------


class PrintedName(_Frozen):
    """One name as the order prints it, with the extracts entry and page it comes from."""

    id: PrintedNameId
    text: NonEmptyText
    extract_heading: NonEmptyText
    page: NonEmptyText


class MatchBasis(_Frozen):
    """A basis, beyond the printed names, on which an entity may be matched to the record,
    with the extracts entry and page that support it (D113)."""

    basis: EntityBasis
    extract_heading: NonEmptyText
    page: NonEmptyText


class ExcludedSource(_Frozen):
    """One named source of one order: its printed names and the terms code must not use.

    listed_kind says what the printed names list: entities (the default) or assets, that
    is models or applications, matched from model and software nodes (D112).
    """

    id: SourceId
    regime: Regime
    order_source_id: SourceId
    listed_kind: ListedKind = "entity"
    printed_names: Annotated[tuple[PrintedName, ...], Field(min_length=1)]
    match_bases: tuple[MatchBasis, ...] = ()
    open_points: tuple[NonEmptyText, ...]
    search_terms: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    verification: Verification

    @field_validator("search_terms")
    @classmethod
    def _lowercase_terms(cls, terms: tuple[str, ...]) -> tuple[str, ...]:
        """Search terms are written in lowercase."""
        upper = [term for term in terms if term != term.lower()]
        if upper:
            raise ValueError(f"search terms must be lowercase: {', '.join(upper)}")
        return terms

    @model_validator(mode="after")
    def _check_record(self) -> ExcludedSource:
        """Unique printed-name ids; every search term appears in some printed name;
        match_bases only on entity records, each basis declared once."""
        problems: list[str] = []
        seen: set[str] = set()
        for name in self.printed_names:
            if name.id in seen:
                problems.append(f"duplicate printed-name id: {name.id}")
            seen.add(name.id)
        if self.listed_kind == "asset" and self.match_bases:
            problems.append("match_bases is not allowed on an asset record")
        declared: set[str] = set()
        for entry in self.match_bases:
            if entry.basis in declared:
                problems.append(f"basis {entry.basis} is declared twice")
            declared.add(entry.basis)
        texts = [name.text.lower() for name in self.printed_names]
        for term in self.search_terms:
            if not any(term in text for text in texts):
                problems.append(f"search term {term!r} is not in any printed name")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def declared_bases(self) -> frozenset[str]:
        """The bases in match_bases."""
        return frozenset(entry.basis for entry in self.match_bases)


class ExcludedSourceWarning(_Frozen):
    """A non-fatal note about a loaded record."""

    record_id: SourceId
    code: Literal["STALE", "NOT_VERIFIED"]
    message: str


class ExcludedSourcePack(_Frozen):
    """A whole, valid set of records (ordered by id) and their warnings."""

    records: tuple[ExcludedSource, ...]
    warnings: tuple[ExcludedSourceWarning, ...]


# ---- Shared loading helpers ---------------------------------------------------------


def _format_validation_error(err: ValidationError) -> str:
    """One line per pydantic error, as 'field.path: message'."""
    parts = []
    for item in err.errors():
        loc = ".".join(str(p) for p in item["loc"])
        parts.append(f"{loc}: {item['msg']}" if loc else item["msg"])
    return "; ".join(parts)


def _read_yaml(path: Path) -> Any:
    """Read and parse one YAML file; errors propagate to the caller."""
    return load_yaml(path.read_text(encoding="utf-8"))


# ---- Record loading -----------------------------------------------------------------


def _list_record_files(records_dir: Path) -> tuple[list[Path], list[str]]:
    """Return the *.yaml files in records_dir and a problem for every other entry."""
    if not records_dir.is_dir():
        return [], [f"{records_dir}: records folder does not exist"]
    files: list[Path] = []
    problems: list[str] = []
    for entry in sorted(records_dir.iterdir(), key=lambda p: p.name):
        if entry.name in IGNORED_NAMES:
            continue
        if entry.is_file() and entry.suffix == ".yaml":
            files.append(entry)
        elif entry.is_dir():
            problems.append(f"{entry.name}: folders are not allowed in the records folder")
        else:
            problems.append(f"{entry.name}: not a .yaml record file")
    if not files:
        problems.append(f"{records_dir}: no record files in the records folder")
    return files, problems


def _parse_records(
    files: list[Path],
) -> tuple[list[tuple[str, ExcludedSource]], list[str], Exception | None]:
    """Parse every file; return (filename, record) pairs, problems, and the first cause."""
    parsed: list[tuple[str, ExcludedSource]] = []
    problems: list[str] = []
    first_cause: Exception | None = None
    for path in files:
        try:
            parsed.append((path.name, ExcludedSource.model_validate(_read_yaml(path))))
        except ValidationError as err:
            problems.append(f"{path.name}: {_format_validation_error(err)}")
            first_cause = first_cause or err
        except (OSError, UnicodeDecodeError, StrictYAMLError) as err:
            problems.append(f"{path.name}: {err}")
            first_cause = first_cause or err
    return parsed, problems, first_cause


def _order_source_problems(record: ExcludedSource, sources_dir: Path) -> list[str]:
    """order_source_id names a well-formed record in sources_dir with the same id."""
    source_id = record.order_source_id
    path = sources_dir / f"{source_id}.yaml"
    if not path.is_file():
        return [f"{record.id}: source not found: {source_id}"]
    try:
        data = _read_yaml(path)
    except (OSError, UnicodeDecodeError, StrictYAMLError) as err:
        reason = str(err).replace("\n", " ")
        return [f"{record.id}: source record {source_id}.yaml is malformed: {reason}"]
    found = data.get("id") if isinstance(data, dict) else None
    if found != source_id:
        return [f"{record.id}: source record id mismatch: {source_id}.yaml has id {found!r}"]
    return []


def _record_problems(
    parsed: list[tuple[str, ExcludedSource]], sources_dir: Path, today: date
) -> list[str]:
    """Whole-folder checks; each problem starts with the record id."""
    problems: list[str] = []
    for filename, record in parsed:
        if filename != f"{record.id}.yaml":
            problems.append(
                f"{record.id}: filename {filename} does not match id ({record.id}.yaml)"
            )
        problems += _order_source_problems(record, sources_dir)
        if record.verification.last_verified > today:
            problems.append(
                f"{record.id}: last_verified {record.verification.last_verified}"
                f" is after today ({today})"
            )
    return problems


def _record_warnings(
    records: tuple[ExcludedSource, ...], today: date
) -> tuple[ExcludedSourceWarning, ...]:
    """STALE and NOT_VERIFIED warnings, as for rules, sorted by record id then code."""
    found: list[ExcludedSourceWarning] = []
    for record in records:
        checked = record.verification.last_verified
        if today - checked > timedelta(days=STALE_AFTER_DAYS):
            found.append(
                ExcludedSourceWarning(
                    record_id=record.id,
                    code="STALE",
                    message=f"last verified {checked}, {(today - checked).days} days before"
                    f" {today} (more than {STALE_AFTER_DAYS})",
                )
            )
        if record.verification.status != "verified":
            found.append(
                ExcludedSourceWarning(
                    record_id=record.id,
                    code="NOT_VERIFIED",
                    message=f"verification status is {record.verification.status}",
                )
            )
    return tuple(sorted(found, key=lambda w: (w.record_id, w.code)))


def load_excluded_sources(
    records_dir: str | Path, sources_dir: str | Path, today: date
) -> ExcludedSourcePack:
    """Load every record in records_dir, checked against sources_dir, as of today.

    today is passed in (never read from the clock) so results are deterministic.
    Any problem raises one ExcludedSourceError listing all problems.
    """
    if isinstance(today, datetime) or not isinstance(today, date):
        raise TypeError(f"today must be a date, not {type(today).__name__}")
    files, problems = _list_record_files(Path(records_dir))
    parsed, parse_problems, first_cause = _parse_records(files)
    problems += parse_problems
    if problems:
        raise ExcludedSourceError(sorted(problems)) from first_cause
    folder_problems = _record_problems(parsed, Path(sources_dir), today)
    if folder_problems:
        raise ExcludedSourceError(sorted(folder_problems))
    records = tuple(sorted((record for _, record in parsed), key=lambda r: r.id))
    return ExcludedSourcePack(records=records, warnings=_record_warnings(records, today))


# ---- Match files --------------------------------------------------------------------


def _check_unique_names(names: tuple[str, ...]) -> tuple[str, ...]:
    """Each printed-name id is cited once."""
    seen: set[str] = set()
    for name in names:
        if name in seen:
            raise ValueError(f"duplicate printed name: {name}")
        seen.add(name)
    return names


class Match(_Frozen):
    """A graph entity matched to an entity record, on the cited printed names.

    basis is printed_name (the default) or a basis the record declares (D114); a
    non-default basis needs a note, and printed_names then cites the names the entity
    succeeds, is affiliated with, or is another name of. The evidence grade says how well
    the user has shown the match. It is not a grade on the order.
    """

    id: Id
    entity: Id
    excluded_source: SourceId
    printed_names: Annotated[tuple[PrintedNameId, ...], Field(min_length=1)]
    basis: MatchBasisName = "printed_name"
    note: NonEmptyText | None = None
    evidence: Evidence

    @field_validator("printed_names")
    @classmethod
    def _unique_names(cls, names: tuple[str, ...]) -> tuple[str, ...]:
        """Each printed-name id is cited once."""
        return _check_unique_names(names)

    @model_validator(mode="after")
    def _note_for_basis(self) -> Match:
        """A basis other than printed_name needs a note."""
        if self.basis != "printed_name" and self.note is None:
            raise ValueError(f"note is required when basis is {self.basis}")
        return self


class AssetMatch(_Frozen):
    """A model or software node matched to an asset record's printed names (D115)."""

    id: Id
    node: Id
    excluded_source: SourceId
    printed_names: Annotated[tuple[PrintedNameId, ...], Field(min_length=1)]
    basis: AssetBasis
    note: NonEmptyText
    evidence: Evidence

    @field_validator("printed_names")
    @classmethod
    def _unique_names(cls, names: tuple[str, ...]) -> tuple[str, ...]:
        """Each printed-name id is cited once."""
        return _check_unique_names(names)


class Screening(_Frozen):
    """A graded statement that the graph was checked against a record (D70, D116).

    Entity record: every entity node was checked; an entity with no match counts as
    "checked, not matched" at the screening's grade. bases_checked lists the bases
    checked; empty means printed names only. Asset record: every model and software node
    was checked on bases_checked, which is then required. How this is used is decided by
    the graph-to-facts mapping.
    """

    id: Id
    excluded_source: SourceId
    bases_checked: tuple[MatchBasisName | AssetBasis, ...] = ()
    evidence: Evidence

    @field_validator("bases_checked")
    @classmethod
    def _unique_bases(cls, bases: tuple[str, ...]) -> tuple[str, ...]:
        """Each basis is listed once."""
        seen: set[str] = set()
        for basis in bases:
            if basis in seen:
                raise ValueError(f"duplicate basis in bases_checked: {basis}")
            seen.add(basis)
        return bases


class MatchFile(_Frozen):
    """A whole match file: the graph it belongs to, its matches, asset matches and
    screenings.

    asset_matches and screenings are optional and default to empty.
    """

    graph_id: Id
    matches: tuple[Match, ...]
    asset_matches: tuple[AssetMatch, ...] = ()
    screenings: tuple[Screening, ...] = ()


def _match_problems(
    match_file: MatchFile, graph: Graph, records: Sequence[ExcludedSource]
) -> list[str]:
    """Cross-checks against the graph and the loaded records."""
    problems: list[str] = []
    if match_file.graph_id != graph.graph_id:
        problems.append(
            f"graph_id {match_file.graph_id} does not match the graph ({graph.graph_id})"
        )
    kind_of = {node.id: node.kind for node in graph.nodes}
    by_id = {record.id: record for record in records}
    seen_ids: set[str] = set()
    first_by_pair: dict[tuple[str, str], str] = {}
    for match in match_file.matches:
        if match.id in seen_ids:
            problems.append(f"duplicate match id: {match.id}")
        seen_ids.add(match.id)
        pair = (match.entity, match.excluded_source)
        if pair in first_by_pair:
            problems.append(
                f"duplicate match: {match.id} repeats {first_by_pair[pair]}"
                f" ({match.entity} -> {match.excluded_source})"
            )
        else:
            first_by_pair[pair] = match.id
        if match.entity not in kind_of:
            problems.append(f"match {match.id}: entity {match.entity} does not exist in the graph")
        elif kind_of[match.entity] != _ENTITY_KIND:
            problems.append(
                f"match {match.id}: {match.entity} has kind {kind_of[match.entity]}, not entity"
            )
        record = by_id.get(match.excluded_source)
        if record is None:
            problems.append(
                f"match {match.id}: excluded source {match.excluded_source} is not loaded"
            )
            continue
        problems += _match_record_problems(match, record)
    problems += _asset_match_problems(match_file.asset_matches, seen_ids, kind_of, by_id)
    return problems + _screening_problems(match_file.screenings, seen_ids, by_id)


def _match_record_problems(match: Match, record: ExcludedSource) -> list[str]:
    """An entity record, a declared basis, and printed names in the record."""
    problems: list[str] = []
    if record.listed_kind == "asset":
        problems.append(f"match {match.id}: {record.id} is an asset record; use asset_matches")
    if match.basis != "printed_name" and match.basis not in record.declared_bases():
        problems.append(
            f"match {match.id}: basis {match.basis} is not declared in {record.id}'s match_bases"
        )
    known = {name.id for name in record.printed_names}
    problems += [
        f"match {match.id}: printed name {name} is not in {record.id}"
        for name in match.printed_names
        if name not in known
    ]
    return problems


def _asset_match_problems(
    asset_matches: tuple[AssetMatch, ...],
    seen_ids: set[str],
    kind_of: dict[str, str],
    by_id: dict[str, ExcludedSource],
) -> list[str]:
    """Model or software nodes, asset records, known printed names, one per pair (D115)."""
    problems: list[str] = []
    first_by_pair: dict[tuple[str, str], str] = {}
    for item in asset_matches:
        if item.id in seen_ids:
            problems.append(f"duplicate asset match id: {item.id}")
        seen_ids.add(item.id)
        pair = (item.node, item.excluded_source)
        if pair in first_by_pair:
            problems.append(
                f"duplicate asset match: {item.id} repeats {first_by_pair[pair]}"
                f" ({item.node} -> {item.excluded_source})"
            )
        else:
            first_by_pair[pair] = item.id
        if item.node not in kind_of:
            problems.append(f"asset match {item.id}: node {item.node} does not exist in the graph")
        elif kind_of[item.node] not in _ASSET_NODE_KINDS:
            problems.append(
                f"asset match {item.id}: {item.node} has kind {kind_of[item.node]},"
                " not model or software"
            )
        record = by_id.get(item.excluded_source)
        if record is None:
            problems.append(
                f"asset match {item.id}: excluded source {item.excluded_source} is not loaded"
            )
            continue
        if record.listed_kind != "asset":
            problems.append(f"asset match {item.id}: {record.id} is not an asset record")
        known = {name.id for name in record.printed_names}
        problems += [
            f"asset match {item.id}: printed name {name} is not in {record.id}"
            for name in item.printed_names
            if name not in known
        ]
    return problems


def _screening_problems(
    screenings: tuple[Screening, ...], seen_ids: set[str], by_id: dict[str, ExcludedSource]
) -> list[str]:
    """Ids unique across matches, asset matches and screenings; one screening per loaded
    record (D70); bases_checked fits the record (D116)."""
    problems: list[str] = []
    first_by_record: dict[str, str] = {}
    for screening in screenings:
        if screening.id in seen_ids:
            problems.append(f"duplicate id: {screening.id}")
        seen_ids.add(screening.id)
        record_id = screening.excluded_source
        if record_id in first_by_record:
            problems.append(
                f"duplicate screening: {screening.id} repeats {first_by_record[record_id]}"
                f" ({record_id})"
            )
        else:
            first_by_record[record_id] = screening.id
        if record_id not in by_id:
            problems.append(f"screening {screening.id}: excluded source {record_id} is not loaded")
        else:
            problems += _bases_checked_problems(screening, by_id[record_id])
    return problems


def _bases_checked_problems(screening: Screening, record: ExcludedSource) -> list[str]:
    """Entity record: printed_name or declared bases. Asset record: required, asset bases."""
    if record.listed_kind == "asset":
        if not screening.bases_checked:
            return [
                f"screening {screening.id}: bases_checked is required for asset record {record.id}"
            ]
        return [
            f"screening {screening.id}: basis {basis} is not an asset basis"
            f" ({', '.join(_ASSET_BASES)})"
            for basis in screening.bases_checked
            if basis not in _ASSET_BASES
        ]
    allowed = record.declared_bases() | {"printed_name"}
    return [
        f"screening {screening.id}: basis {basis} is not declared in {record.id}'s match_bases"
        for basis in screening.bases_checked
        if basis not in allowed
    ]


def load_matches(path: str | Path, graph: Graph, records: Sequence[ExcludedSource]) -> MatchFile:
    """Load a match file and check it against graph and records.

    Any problem raises one ExcludedSourceError listing all problems; nothing partial.
    """
    path = Path(path)
    try:
        match_file = MatchFile.model_validate(_read_yaml(path))
    except ValidationError as err:
        raise ExcludedSourceError([f"{path.name}: {_format_validation_error(err)}"]) from err
    except (OSError, UnicodeDecodeError, StrictYAMLError) as err:
        raise ExcludedSourceError([f"{path.name}: {err}"]) from err
    problems = _match_problems(match_file, graph, records)
    if problems:
        raise ExcludedSourceError(sorted(problems))
    return match_file

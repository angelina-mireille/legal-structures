"""Excluded-source records and match files (DS2).

An excluded-source record holds, for one named source of one order, every name the order
prints and where it prints it. Records are data files, one per file, named "<id>.yaml";
this module holds no names. Which printed name anchors any test is not decided here.

A match file sits next to a graph and links a graph entity to a record, with an evidence
block grading how well the user has shown that the entity is the one behind the cited
printed names. It may also hold screening statements (DS3a): graded statements that every
entity in the graph was checked against a record. The graph itself never holds names.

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

_ENTITY_KIND: Final[str] = "entity"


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


class ExcludedSource(_Frozen):
    """One named source of one order: its printed names and the terms code must not use."""

    id: SourceId
    regime: Regime
    order_source_id: SourceId
    printed_names: Annotated[tuple[PrintedName, ...], Field(min_length=1)]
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
        """Unique printed-name ids; every search term appears in some printed name."""
        problems: list[str] = []
        seen: set[str] = set()
        for name in self.printed_names:
            if name.id in seen:
                problems.append(f"duplicate printed-name id: {name.id}")
            seen.add(name.id)
        texts = [name.text.lower() for name in self.printed_names]
        for term in self.search_terms:
            if not any(term in text for text in texts):
                problems.append(f"search term {term!r} is not in any printed name")
        if problems:
            raise ValueError("; ".join(problems))
        return self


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


class Match(_Frozen):
    """A graph entity matched to an excluded-source record, on the cited printed names.

    The evidence grade says how well the user has shown that this entity is the entity
    behind those printed names. It is not a grade on the order.
    """

    id: Id
    entity: Id
    excluded_source: SourceId
    printed_names: Annotated[tuple[PrintedNameId, ...], Field(min_length=1)]
    evidence: Evidence

    @field_validator("printed_names")
    @classmethod
    def _unique_names(cls, names: tuple[str, ...]) -> tuple[str, ...]:
        """Each printed-name id is cited once."""
        seen: set[str] = set()
        for name in names:
            if name in seen:
                raise ValueError(f"duplicate printed name: {name}")
            seen.add(name)
        return names


class Screening(_Frozen):
    """A graded statement that every entity node in the graph was checked against a record.

    An entity with no match for that record counts as "checked, not matched" at the
    screening's grade (D70). How that is used is decided by the graph-to-facts mapping.
    """

    id: Id
    excluded_source: SourceId
    evidence: Evidence


class MatchFile(_Frozen):
    """A whole match file: the graph it belongs to, its matches and its screenings.

    screenings is optional and defaults to empty.
    """

    graph_id: Id
    matches: tuple[Match, ...]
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
        known = {name.id for name in record.printed_names}
        problems += [
            f"match {match.id}: printed name {name} is not in {record.id}"
            for name in match.printed_names
            if name not in known
        ]
    return problems + _screening_problems(match_file.screenings, seen_ids, by_id)


def _screening_problems(
    screenings: tuple[Screening, ...], seen_ids: set[str], by_id: dict[str, ExcludedSource]
) -> list[str]:
    """Ids unique across matches and screenings; one screening per loaded record (D70)."""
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
    return problems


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

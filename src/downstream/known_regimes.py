"""Known regimes not built in v0 (DS6d2): the data file, its loader and its rendering.

data/known-regimes.yaml lists, one entry per row, regimes that v0 does not build (D39):
each with a status, its sources, the searches behind it and a note. It is the single
source for the table in docs/ds0-rules.md and for the Product X report. The renderer
lives here because the rows are regime data, not engine.

The loader fails closed: it returns a whole, valid file or raises one KnownRegimesError
listing every problem.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.graph import NonEmptyText
from core.rules import SourceId
from core.yaml_strict import StrictYAMLError, load_yaml

KnownRegimeStatus = Literal[
    "text not public",
    "text public, not built",
    "none found",
]
KNOWN_REGIME_STATUSES: Final[tuple[str, ...]] = KnownRegimeStatus.__args__

HEADING: Final[str] = "## Known regimes not built in v0"
INTRO: Final[str] = (
    "Listed under D39. These are not rule files: v0 builds a rule only from a source record and a quote hash. Each row gives the regime's status, its sources and the searches behind it, with their dates."  # noqa: E501
)
COLUMNS: Final[str] = "| Regime | Status | Source | Searches | Note |"
SEPARATOR: Final[str] = "|---|---|---|---|---|"


class KnownRegimesError(Exception):
    """Raised when the known-regimes file cannot be loaded. problems lists every reason."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        super().__init__("\n".join(self.problems))


class KnownRegime(BaseModel):
    """One row: a regime v0 does not build, its status, sources, searches and note.

    source_record names a record in sources/ by id, or is absent.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    regime: NonEmptyText
    status: KnownRegimeStatus
    source: NonEmptyText
    source_record: SourceId | None = None
    searches: NonEmptyText
    note: NonEmptyText


class KnownRegimes(BaseModel):
    """The whole file: its rows, in table order."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    regimes: Annotated[tuple[KnownRegime, ...], Field(min_length=1)]


def _format_validation_error(err: ValidationError) -> list[str]:
    """One problem per pydantic error, as 'field.path: message'."""
    problems = []
    for item in err.errors():
        loc = ".".join(str(p) for p in item["loc"])
        problems.append(f"{loc}: {item['msg']}" if loc else item["msg"])
    return problems


def _file_problems(known: KnownRegimes, sources_dir: Path) -> list[str]:
    """Each regime listed once; each source_record names a file in sources_dir."""
    problems: list[str] = []
    seen: set[str] = set()
    for row in known.regimes:
        if row.regime in seen:
            problems.append(f"duplicate regime: {row.regime}")
        seen.add(row.regime)
        if row.source_record and not (sources_dir / f"{row.source_record}.yaml").is_file():
            problems.append(f"{row.regime}: source record not found: {row.source_record}")
    return problems


def load_known_regimes(path: str | Path, sources_dir: str | Path) -> KnownRegimes:
    """Load the known-regimes file, checked against sources_dir.

    Any problem raises one KnownRegimesError listing all problems; nothing partial.
    """
    path = Path(path)
    try:
        known = KnownRegimes.model_validate(load_yaml(path.read_text(encoding="utf-8")))
    except ValidationError as err:
        problems = [f"{path.name}: {p}" for p in _format_validation_error(err)]
        raise KnownRegimesError(sorted(problems)) from err
    except (OSError, UnicodeDecodeError, StrictYAMLError) as err:
        raise KnownRegimesError([f"{path.name}: {err}"]) from err
    problems = _file_problems(known, Path(sources_dir))
    if problems:
        raise KnownRegimesError(sorted(f"{path.name}: {p}" for p in problems))
    return known


def render_table(known: KnownRegimes) -> str:
    """The table: the columns line, the separator and one row per entry."""
    rows = [
        f"| {r.regime} | {r.status} | {r.source} | {r.searches} | {r.note} |" for r in known.regimes
    ]
    return "\n".join([COLUMNS, SEPARATOR, *rows]) + "\n"


def render_section(known: KnownRegimes) -> str:
    """The docs section: the heading, a blank line, the intro, a blank line and the table."""
    return f"{HEADING}\n\n{INTRO}\n\n{render_table(known)}"

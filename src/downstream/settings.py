"""Setting-facts files (DS3a, D71).

A setting file sits next to a graph (examples/<graph>/setting-<id>.yaml) and records
facts about one deployment or contract setting that the graph does not hold, such as
the kind of system the software is used in. Each fact is keyed by its fact string in
the context. namespace (D32), with a YAML true or false value and an evidence block.
A fact left out of the file is UNKNOWN; there is no "unknown" value.

The loader names no facts itself: the caller passes the set of allowed fact strings.
It fails closed: it returns a whole, valid result or raises one SettingsError listing
every problem. Schema errors are reported before the cross-checks run, as in
load_matches.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable
from datetime import date, datetime
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, StrictBool, ValidationError

from core.evaluator import Fact, TriValue
from core.graph import Evidence, Graph, Id
from core.yaml_strict import StrictYAMLError, load_yaml

CONTEXT_PREFIX: Final[str] = "context."
FACT_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[a-z][a-z0-9_.]{0,127}$")  # D32
_SUBJECT_KIND: Final[str] = "software"


class SettingsError(Exception):
    """Raised when a setting file cannot be loaded. problems lists every reason."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        super().__init__("\n".join(self.problems))


class _Frozen(BaseModel):
    """Base for every model here: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class SettingValue(_Frozen):
    """One supplied setting fact: YAML true or false only, with its evidence."""

    value: StrictBool
    evidence: Evidence


class SettingFile(_Frozen):
    """A whole setting file. facts maps a fact string to its value and evidence.

    Fact strings are checked by load_settings, so their problems are reported together
    with the checks against the graph.
    """

    setting_id: Id
    graph_id: Id
    subject: Id
    facts: dict[str, SettingValue]


class SettingFact(_Frozen):
    """A loaded setting fact: the core Fact (TRUE or FALSE, graded) and its evidence."""

    fact: Fact
    evidence: Evidence


class LoadedSetting(_Frozen):
    """A loaded setting file: its id, its subject, and its facts keyed by fact string (D75)."""

    setting_id: str
    subject: str
    facts: dict[str, SettingFact]


def _format_validation_error(err: ValidationError) -> str:
    """One line per pydantic error, as 'field.path: message'."""
    parts = []
    for item in err.errors():
        loc = ".".join(str(p) for p in item["loc"])
        parts.append(f"{loc}: {item['msg']}" if loc else item["msg"])
    return "; ".join(parts)


def _fact_problems(
    name: str, entry: SettingValue, allowed: Collection[str], today: date
) -> list[str]:
    """Checks on one fact: allowed, context. namespace, D32 pattern, recorded_on."""
    problems: list[str] = []
    if name not in allowed:
        problems.append(f"fact {name} is not in the allowed facts")
    if not name.startswith(CONTEXT_PREFIX):
        problems.append(f"fact {name} does not start with '{CONTEXT_PREFIX}'")
    if not FACT_PATTERN.fullmatch(name):
        problems.append(f"fact {name} is not a valid fact name (D32)")
    if entry.evidence.recorded_on > today:
        problems.append(
            f"fact {name}: recorded_on {entry.evidence.recorded_on} is after today ({today})"
        )
    return problems


def _setting_problems(
    setting: SettingFile, graph: Graph, today: date, allowed: Collection[str]
) -> list[str]:
    """Cross-checks against the graph, the allowed facts and today."""
    problems: list[str] = []
    if setting.graph_id != graph.graph_id:
        problems.append(f"graph_id {setting.graph_id} does not match the graph ({graph.graph_id})")
    kind_of = {node.id: node.kind for node in graph.nodes}
    if setting.subject not in kind_of:
        problems.append(f"subject {setting.subject} does not exist in the graph")
    elif kind_of[setting.subject] != _SUBJECT_KIND:
        problems.append(
            f"subject {setting.subject} has kind {kind_of[setting.subject]}, not {_SUBJECT_KIND}"
        )
    for name, entry in setting.facts.items():
        problems += _fact_problems(name, entry, allowed, today)
    return problems


def _to_setting_fact(entry: SettingValue) -> SettingFact:
    """A core Fact graded from the evidence, plus the evidence."""
    value = TriValue.TRUE if entry.value else TriValue.FALSE
    return SettingFact(fact=Fact(value=value, grade=entry.evidence.grade), evidence=entry.evidence)


def load_setting_file(
    path: str | Path, graph: Graph, today: date, allowed: Collection[str]
) -> LoadedSetting:
    """Load a setting file, checked against graph, today and the allowed fact strings.

    today is passed in (never read from the clock) so results are deterministic.
    Returns the setting's id, its subject and a SettingFact for each fact in the file,
    keyed by fact string; a fact left out is absent. Any problem raises one SettingsError
    listing all problems.
    """
    if isinstance(today, datetime) or not isinstance(today, date):
        raise TypeError(f"today must be a date, not {type(today).__name__}")
    path = Path(path)
    try:
        setting = SettingFile.model_validate(load_yaml(path.read_text(encoding="utf-8")))
    except ValidationError as err:
        raise SettingsError([f"{path.name}: {_format_validation_error(err)}"]) from err
    except (OSError, UnicodeDecodeError, StrictYAMLError) as err:
        raise SettingsError([f"{path.name}: {err}"]) from err
    problems = _setting_problems(setting, graph, today, allowed)
    if problems:
        raise SettingsError(sorted(problems))
    facts = {name: _to_setting_fact(entry) for name, entry in sorted(setting.facts.items())}
    return LoadedSetting(setting_id=setting.setting_id, subject=setting.subject, facts=facts)


def load_settings(
    path: str | Path, graph: Graph, today: date, allowed: Collection[str]
) -> dict[str, SettingFact]:
    """Load a setting file and return only its facts (D71; see load_setting_file).

    Returns a SettingFact for each fact in the file, keyed by fact string; a fact left
    out is absent. Any problem raises one SettingsError listing all problems.
    """
    return load_setting_file(path, graph, today, allowed).facts

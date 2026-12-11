"""Model-facts files (DS5b-base).

A model-facts file sits next to a graph (examples/<graph>/model-facts-<subject>.yaml) and
records supplied facts about one model subject that the graph does not hold, as a setting
file does for a software subject (D71). Each fact is keyed by its fact string in the
model. namespace (D32), with a YAML true or false value and an evidence block. A fact left
out of the file is UNKNOWN; there is no "unknown" value.

Beside its facts, a file may record one input that is not a fact (DS6c-fn13):
modification_through_original_model_provider_service, whether the modification was performed
through a service that the provider of the original model offers. No rule reads it. Left out,
or an explicit YAML null, it is not recorded.

The loader names no facts itself: the caller passes the set of allowed fact strings. It
fails closed: it returns a whole, valid result or raises one ModelFactsError listing every
problem. Schema errors are reported before the cross-checks run, as in load_setting_file.
It reuses settings.py's SettingValue, SettingFact and helpers, so settings.py is unchanged.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from datetime import date, datetime
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.graph import DerivedFromEdge, Graph, Id, ModelNode
from core.yaml_strict import StrictYAMLError, load_yaml
from downstream.settings import (
    FACT_PATTERN,
    SettingFact,
    SettingValue,
    _format_validation_error,
    _to_setting_fact,
)

MODEL_PREFIX: Final[str] = "model."
_SUBJECT_KIND: Final[str] = "model"
_COMMUNICATED_OR_PUBLISHED: Final[frozenset[str]] = frozenset({"communicated", "published"})

ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED: Final[str] = (
    "model.original_compute_communicated_or_published"
)
"""model.original_compute_communicated_or_published: The training compute of the original model has been communicated to the modifier by the provider of the original model, or has been published."""  # noqa: E501


class ModelFactsError(Exception):
    """Raised when a model-facts file cannot be loaded. problems lists every reason."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        super().__init__("\n".join(self.problems))


class _Frozen(BaseModel):
    """Base for every model here: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ModelFactsFile(_Frozen):
    """A whole model-facts file. facts maps a fact string to its value and evidence.

    Fact strings are checked by load_model_facts_file, so their problems are reported
    together with the checks against the graph. The provider-service input is beside facts
    because it is not a fact; null means not recorded.
    """

    graph_id: Id
    subject: Id
    facts: dict[str, SettingValue]
    modification_through_original_model_provider_service: SettingValue | None = None


class LoadedModelFacts(_Frozen):
    """A loaded model-facts file: its subject, its facts keyed by fact string, and the
    provider-service input (None: not recorded).

    When it is not recorded, the input is left out of the model's dump, so the fingerprint of
    a file without it (D258) is the same as before the input existed.
    """

    subject: str
    facts: dict[str, SettingFact]
    modification_through_original_model_provider_service: SettingValue | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


def single_derived_from_edge(graph: Graph, model_id: str) -> DerivedFromEdge | None:
    """The model's derived_from edge if it has exactly one; None for none or several.

    The edge leads from model_id to its immediate parent, the original model.
    """
    found = [
        edge for edge in graph.edges if isinstance(edge, DerivedFromEdge) and edge.from_ == model_id
    ]
    return found[0] if len(found) == 1 else None


def _fact_problems(
    name: str, entry: SettingValue, allowed: Collection[str], today: date
) -> list[str]:
    """Checks on one fact: allowed, model. namespace, D32 pattern, recorded_on."""
    problems: list[str] = []
    if name not in allowed:
        problems.append(f"fact {name} is not in the allowed facts")
    if not name.startswith(MODEL_PREFIX):
        problems.append(f"fact {name} does not start with '{MODEL_PREFIX}'")
    if not FACT_PATTERN.fullmatch(name):
        problems.append(f"fact {name} is not a valid fact name (D32)")
    if entry.evidence.recorded_on > today:
        problems.append(
            f"fact {name}: recorded_on {entry.evidence.recorded_on} is after today ({today})"
        )
    return problems


def _service_problems(entry: SettingValue | None, today: date) -> list[str]:
    """The check on the provider-service input: recorded_on. It is not a fact, so the checks
    on fact names do not apply."""
    if entry is None or entry.evidence.recorded_on <= today:
        return []
    return [
        "modification_through_original_model_provider_service: recorded_on"
        f" {entry.evidence.recorded_on} is after today ({today})"
    ]


def _compute_consistency_problems(data: ModelFactsFile, graph: Graph) -> list[str]:
    """D138 style: K1 FALSE contradicts an original whose figure was communicated or published.

    No check runs without a single derived_from edge, without a training_compute on the
    original, or without K1 in the file. Basis "estimated" is no contradiction: the
    assessor may hold an estimate that the modifier does not.
    """
    entry = data.facts.get(ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED)
    edge = single_derived_from_edge(graph, data.subject)
    if entry is None or entry.value or edge is None:
        return []
    original = next((n for n in graph.nodes if n.id == edge.to), None)
    if not isinstance(original, ModelNode) or original.training_compute is None:
        return []
    basis = original.training_compute.basis
    if basis not in _COMMUNICATED_OR_PUBLISHED:
        return []
    return [
        f"fact {ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED} is FALSE, but the original model"
        f" {original.id} has training_compute basis {basis}"
    ]


def _file_problems(
    data: ModelFactsFile, graph: Graph, today: date, allowed: Collection[str]
) -> list[str]:
    """Cross-checks against the graph, the allowed facts, today and the K1 consistency."""
    problems: list[str] = []
    if data.graph_id != graph.graph_id:
        problems.append(f"graph_id {data.graph_id} does not match the graph ({graph.graph_id})")
    kind_of = {node.id: node.kind for node in graph.nodes}
    if data.subject not in kind_of:
        problems.append(f"subject {data.subject} does not exist in the graph")
    elif kind_of[data.subject] != _SUBJECT_KIND:
        problems.append(
            f"subject {data.subject} has kind {kind_of[data.subject]}, not {_SUBJECT_KIND}"
        )
    for name, entry in data.facts.items():
        problems += _fact_problems(name, entry, allowed, today)
    problems += _service_problems(data.modification_through_original_model_provider_service, today)
    return problems + _compute_consistency_problems(data, graph)


def load_model_facts_file(
    path: str | Path, graph: Graph, today: date, allowed: Collection[str]
) -> LoadedModelFacts:
    """Load a model-facts file, checked against graph, today and the allowed fact strings.

    today is passed in (never read from the clock) so results are deterministic.
    Returns the subject and a SettingFact for each fact in the file, keyed by fact string;
    a fact left out is absent. The provider-service input is returned as recorded, or None.
    Any problem raises one ModelFactsError listing all problems.
    """
    if isinstance(today, datetime) or not isinstance(today, date):
        raise TypeError(f"today must be a date, not {type(today).__name__}")
    path = Path(path)
    try:
        data = ModelFactsFile.model_validate(load_yaml(path.read_text(encoding="utf-8")))
    except ValidationError as err:
        raise ModelFactsError([f"{path.name}: {_format_validation_error(err)}"]) from err
    except (OSError, UnicodeDecodeError, StrictYAMLError) as err:
        raise ModelFactsError([f"{path.name}: {err}"]) from err
    problems = _file_problems(data, graph, today, allowed)
    if problems:
        raise ModelFactsError(sorted(problems))
    facts = {name: _to_setting_fact(entry) for name, entry in sorted(data.facts.items())}
    return LoadedModelFacts(
        subject=data.subject,
        facts=facts,
        modification_through_original_model_provider_service=(
            data.modification_through_original_model_provider_service
        ),
    )

"""Record roles and role-prefixed facts (DS4b-mapping-1, D124).

A regime can need facts about more than one excluded-source record (s. 1532(c)(2) names
two sources). derive_role_facts runs derive_facts once per record and keys each derived
fact "<role>.<fact>", so facts about different records never collide. Supplied context.
facts come from the setting, not a record, so they stay unprefixed and appear once.

Pure: no I/O, no clock, and inputs are never changed. This module names no source.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict

from core.evaluator import Fact
from core.graph import Graph
from downstream.excluded_sources import ExcludedSource, MatchFile
from downstream.facts import (
    SUPPLIED_FACTS,
    Derivation,
    FactsError,
    UnassessedPath,
    derive_facts,
)
from downstream.settings import LoadedSetting

# Record id -> role (data only).
RECORD_ROLES: Final[dict[str, str]] = {
    "us-dhs-2026-01-named-source": "dhs",
    "us-pl-119-60-s1532-c2a": "c2a",
    "us-pl-119-60-s1532-c2b": "c2b",
}


class RoleFactSet(BaseModel):
    """Facts and derivations from several records: derived facts keyed "<role>.<fact>",
    context facts unprefixed; unassessed paths and truncation keyed by role."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    facts: dict[str, Fact]
    derivations: dict[str, Derivation]
    unassessed_paths: dict[str, tuple[UnassessedPath, ...]]
    unassessed_truncated: dict[str, bool]


def _role_problems(records: Sequence[ExcludedSource]) -> list[str]:
    """No records; a record with no role; a role given more than once."""
    if not records:
        return ["no records given"]
    problems: list[str] = []
    by_role: dict[str, list[str]] = {}
    for record in records:
        role = RECORD_ROLES.get(record.id)
        if role is None:
            problems.append(f"record {record.id} has no role")
        else:
            by_role.setdefault(role, []).append(record.id)
    for role, ids in by_role.items():
        if len(ids) > 1:
            problems.append(f"role {role} is given more than once ({', '.join(ids)})")
    return problems


def derive_role_facts(
    graph: Graph,
    subject_id: str,
    matches: MatchFile,
    records: Sequence[ExcludedSource],
    setting: LoadedSetting,
) -> RoleFactSet:
    """Run derive_facts once per record and merge the results by role (D124).

    Raises one FactsError listing every role problem, or naming a context fact that two
    records' runs derive differently. derive_facts' own FactsError passes through.
    """
    problems = _role_problems(records)
    if problems:
        raise FactsError(problems)
    facts: dict[str, Fact] = {}
    derivations: dict[str, Derivation] = {}
    paths: dict[str, tuple[UnassessedPath, ...]] = {}
    truncated: dict[str, bool] = {}
    for record in records:
        role = RECORD_ROLES[record.id]
        result = derive_facts(graph, subject_id, matches, record, setting)
        for fact, derivation in result.derivations.items():
            key = fact if fact in SUPPLIED_FACTS else f"{role}.{fact}"
            held = derivations.get(key)
            if held is not None and held != derivation:
                raise FactsError([f"context fact {fact} differs between records"])
            derivations[key] = derivation
            facts[key] = result.facts[fact]
        paths[role] = result.unassessed_paths
        truncated[role] = result.unassessed_truncated
    return RoleFactSet(
        facts=facts,
        derivations=derivations,
        unassessed_paths=paths,
        unassessed_truncated=truncated,
    )

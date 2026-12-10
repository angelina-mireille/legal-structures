"""Record roles and role-prefixed facts (DS4b-mapping-1, D124).

A regime can need facts about more than one excluded-source record (s. 1532(c)(2) names
two sources). derive_role_facts runs derive_facts once per record and keys each derived
fact "<role>.<fact>", so facts about different records never collide. Supplied context.
facts come from the setting, not a record, so they stay unprefixed and appear once.

A role may omit facts of its table (ROLE_OMITTED_FACTS); those are not derived at all.
ROLE_TERMS fills the "{matched}" slot of memo labels and flag texts (resolve_text), and
ROLE_LABELS names each DoW role; rendering is DS6.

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
    S1532_FACT_SPECS,
    SUPPLIED_FACTS,
    Derivation,
    DeveloperLimb,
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
    "us-dow-fascsa-named-source": "dow_named",
    "us-dow-fascsa-listed-affiliates": "dow_listed",
    "us-dow-fascsa-listed-models-apps": "dow_assets",
}

# Role -> facts of its table that are not derived for it (data only, DS4b-mapping-2).
ROLE_OMITTED_FACTS: Final[dict[str, frozenset[str]]] = {
    "dow_listed": frozenset(
        {
            "software.incorporates_model_developed_or_provided_by_control_affiliate_of"
            "_named_source",
            "software.incorporates_model_derived_from_model_developed_or_provided_by_control"
            "_affiliate_of_named_source",
        }
    ),
    # Clause (A) covers only artificial intelligence "developed by" the source it names, so
    # c2a derives only the two developed_by facts (DS4c-1). Without this, a TRUE owned,
    # funded or supported fact that no rule reads would remove its edges from the
    # unassessed-paths search (D81, D139).
    "c2a": frozenset(
        spec.fact
        for spec in S1532_FACT_SPECS
        if isinstance(spec.pattern, DeveloperLimb) and spec.pattern.limb != "developed_by"
    ),
    # No rule reads it: narrow reads no derived-model facts, and broad reads the any-basis
    # stake fact, which is TRUE on every path that makes this one TRUE (DS4c-1).
    "c2b": frozenset(
        {
            "software.incorporates_model_derived_from_model_developed_by_entity_with_named"
            "_source_stake_equity"
        }
    ),
}

# The slot in memo labels and flag texts that a role's term fills.
SLOT: Final[str] = "{matched}"

# Role -> the words that fill SLOT (data only). dow_assets has none.
ROLE_TERMS: Final[dict[str, str]] = {
    "dhs": "the named source",
    "c2a": "the named source",
    "c2b": "the named source",
    "dow_named": "the named source",
    "dow_listed": "a listed entity",
}

# Role -> its label (data only).
ROLE_LABELS: Final[dict[str, str]] = {
    "dhs": "Named source",
    "c2a": "Clause (A) named source",
    "c2b": "Clause (B) named source",
    "dow_named": "Named source",
    "dow_listed": "Listed entity",
    "dow_assets": "Listed model or application",
}


def resolve_text(role: str, text: str) -> str:
    """text with SLOT filled by the role's term; raises ValueError if text has the slot
    and the role has no term."""
    if SLOT not in text:
        return text
    term = ROLE_TERMS.get(role)
    if term is None:
        raise ValueError(f"role {role} has no term for {SLOT}")
    return text.replace(SLOT, term)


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
        omit = ROLE_OMITTED_FACTS.get(role, frozenset())
        result = derive_facts(graph, subject_id, matches, record, setting, omit=omit)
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

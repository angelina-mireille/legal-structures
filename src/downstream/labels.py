"""Approved labels as data (DS6c2): fact gaps (US and EU), legal gaps and match bases.

Each text is the approved text (AM, 8 and 9 December 2026; the legal-gap labels approved
2 December 2026), copied here by script. Nothing prints them in DS6c2; DS6c1 does.

This module imports only from downstream.facts and downstream.eu_facts. downstream.facts does
not import it, and nothing in src/core does.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final, get_args

from downstream.eu_facts import EuUnknownReason
from downstream.facts import FACT_GAP_SLOTS

# Code -> (printed slots, unprinted slots), for the seven US codes (facts.FACT_GAP_SLOTS) and
# the nine EU unknown_reason codes, which have no slots.
ALL_FACT_GAP_SLOTS: Final[Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]]] = {
    **FACT_GAP_SLOTS,
    **{code: ((), ()) for code in get_args(EuUnknownReason)},
}

# Fact-gap code (US U1-U7, EU E1-E9) -> its label; {name} is a printed slot.
FACT_GAP_LABELS: Final[dict[str, str]] = {
    "not_attested": "No recorded {scope} attestation extends to {node}.",
    "not_attested_upstream": "No recorded upstream {scope} attestation extends to {node}.",
    "no_screening": "No screening against the excluded-source record {record_id} is recorded.",
    "screening_basis_not_checked": (
        "Screening {screening_id} does not record a check on this basis: {basis}."
    ),
    "ownership_basis_unknown": (
        "{holder} holds a {percent} percent ownership interest in {developer}, recorded on an"
        " unknown basis."
    ),
    "ownership_interests_reach_threshold_only_if": (
        "The ownership interests of {holders} in {developer}, each below {threshold} percent,"
        " together reach {threshold} percent only if those recorded on an unknown basis are {basis}"
        " interests."
    ),
    "not_in_setting": "Setting {setting_id} does not record this fact.",
    "no_single_derived_from_edge": (
        "The model assessed is not recorded as derived from exactly one other model."
    ),
    "no_modification_compute": "No training compute is recorded for the modification.",
    "no_original_training_compute": "No training compute is recorded for the original model.",
    "measure_mismatch": (
        "The training compute figures for the modification and for the original model are recorded"
        " with different meanings."
    ),
    "not_recorded": "This fact is not recorded.",
    "provided_by_other_entity": (
        "One or both models are recorded as provided by an entity other than their developer."
    ),
    "no_single_developer": "One or both models do not have a single recorded developer.",
    "developers_not_fully_recorded": "The developers of one or both models are not fully recorded.",
    "controllers_not_fully_recorded": (
        "The controllers of one or both developers are not fully recorded."
    ),
}

# The printed slots whose values are ids (DS6c3): fact_gap_text prints each id in backticks.
# scope, basis, percent and threshold are not ids.
FACT_GAP_ID_SLOTS: Final[frozenset[str]] = frozenset(
    {"node", "record_id", "screening_id", "setting_id", "holder", "holders", "developer"}
)

# Legal-gap code (D126) -> its label (approved 2 December 2026).
LEGAL_GAP_LABELS: Final[dict[str, str]] = {
    "indirect_stake_method_not_stated": (
        "Not resolved: the provision states no method for measuring an indirect stake."
    ),
    "stake_aggregation_not_stated": (
        "Not resolved: the provision does not state whether separate stakes are aggregated."
    ),
}

# Match basis (MatchBasisName and AssetBasis) -> its label.
MATCH_BASIS_LABELS: Final[dict[str, str]] = {
    "printed_name": "printed name",
    "successor": "successor",
    "documented_affiliate": "documented affiliate",
    "documented_alias": "documented alias",
    "declared_name": "declared name",
    "published_hash": "hash stated by the publisher",
}


def _join(values: tuple[str, ...]) -> str:
    """The values joined with ", " and with " and " before the last (no serial comma)."""
    if len(values) == 1:
        return values[0]
    return ", ".join(values[:-1]) + " and " + values[-1]


def fact_gap_text(code: str, slots: Mapping[str, str | tuple[str, ...]]) -> str:
    """The code's label with its printed slots filled.

    Each id of an id slot (FACT_GAP_ID_SLOTS) is in backticks. A tuple value is joined
    (_join). For screening_basis_not_checked, basis prints its MATCH_BASIS_LABELS entry.
    Raises ValueError for an unknown code, a missing printed or unprinted slot, or an unknown
    slot. EU codes take an empty mapping.
    """
    if code not in ALL_FACT_GAP_SLOTS:
        raise ValueError(f"unknown fact-gap code {code}")
    printed, unprinted = ALL_FACT_GAP_SLOTS[code]
    expected = set(printed) | set(unprinted)
    problems: list[str] = []
    if missing := sorted(expected - set(slots)):
        problems.append(f"missing slot(s) {', '.join(missing)}")
    if unknown := sorted(set(slots) - expected):
        problems.append(f"unknown slot(s) {', '.join(unknown)}")
    if problems:
        raise ValueError(f"fact gap {code}: {'; '.join(problems)}")
    values: dict[str, str] = {}
    for name in printed:
        value = slots[name]
        parts = value if isinstance(value, tuple) else (value,)
        if name in FACT_GAP_ID_SLOTS:
            parts = tuple(f"`{part}`" for part in parts)
        text = _join(parts)
        if code == "screening_basis_not_checked" and name == "basis":
            text = MATCH_BASIS_LABELS[text]
        values[name] = text
    return FACT_GAP_LABELS[code].format(**values)

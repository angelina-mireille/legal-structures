"""Tests for src/downstream/labels.py: approved labels as data (DS6c2).

The pinned dicts below were copied by script from the approved texts (AM, 8 and 9 December
2026; legal-gap labels approved 2 December 2026), never retyped.
"""

from __future__ import annotations

import string
from collections.abc import Iterable
from typing import Any, get_args

import pytest
from test_facts import REGISTER
from test_product_x_rules import CASES
from test_product_x_rules import derive as product_x_derive
from test_s1532_facts import LIMBS, UNKNOWN_CASES, _true, base, indirect, one_holder, two_holders

import downstream.facts as facts
from downstream.eu_facts import EuUnknownReason
from downstream.excluded_sources import AssetBasis, MatchBasisName
from downstream.facts import Derivation, FactGap, FactGapCode, LegalGap
from downstream.labels import (
    ALL_FACT_GAP_SLOTS,
    FACT_GAP_ID_SLOTS,
    FACT_GAP_LABELS,
    LEGAL_GAP_LABELS,
    MATCH_BASIS_LABELS,
    fact_gap_text,
)

EXPECTED_FACT_GAP_LABELS: dict[str, str] = {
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

EXPECTED_LEGAL_GAP_LABELS: dict[str, str] = {
    "indirect_stake_method_not_stated": (
        "Not resolved: the provision states no method for measuring an indirect stake."
    ),
    "stake_aggregation_not_stated": (
        "Not resolved: the provision does not state whether separate stakes are aggregated."
    ),
}

EXPECTED_MATCH_BASIS_LABELS: dict[str, str] = {
    "printed_name": "printed name",
    "successor": "successor",
    "documented_affiliate": "documented affiliate",
    "documented_alias": "documented alias",
    "declared_name": "declared name",
    "published_hash": "hash stated by the publisher",
}

US_CODES = set(get_args(FactGapCode))
EU_CODES = set(get_args(EuUnknownReason))


# ---- Keys and pinned texts ------------------------------------------------------------------


def test_one_label_and_slot_entry_per_code() -> None:
    """Every US and EU code has one label and one slot entry, and there are no other keys;
    facts.FACT_GAP_SLOTS has exactly the seven US codes."""
    assert len(US_CODES) == 7 and len(EU_CODES) == 9
    assert set(FACT_GAP_LABELS) == US_CODES | EU_CODES
    assert set(ALL_FACT_GAP_SLOTS) == US_CODES | EU_CODES
    assert set(facts.FACT_GAP_SLOTS) == US_CODES
    assert all(ALL_FACT_GAP_SLOTS[code] == ((), ()) for code in EU_CODES)


def test_labels_equal_approved_texts() -> None:
    """The three label dicts equal the approved texts, pinned above."""
    assert FACT_GAP_LABELS == EXPECTED_FACT_GAP_LABELS
    assert LEGAL_GAP_LABELS == EXPECTED_LEGAL_GAP_LABELS
    assert MATCH_BASIS_LABELS == EXPECTED_MATCH_BASIS_LABELS


def test_placeholders_equal_printed_slots() -> None:
    """For each code, the placeholders in its label are its printed slots."""
    for code, label in FACT_GAP_LABELS.items():
        fields = {name for _, name, _, _ in string.Formatter().parse(label) if name is not None}
        assert fields == set(ALL_FACT_GAP_SLOTS[code][0]), code


def test_match_basis_and_legal_gap_keys() -> None:
    """MATCH_BASIS_LABELS covers every match and asset basis; LEGAL_GAP_LABELS every code."""
    assert set(MATCH_BASIS_LABELS) == set(get_args(MatchBasisName)) | set(get_args(AssetBasis))
    assert set(LEGAL_GAP_LABELS) == set(get_args(LegalGap))


def test_no_label_uses_banned_words() -> None:
    """No label says "reading", "counts" or "covered"."""
    labels = [*FACT_GAP_LABELS.values(), *LEGAL_GAP_LABELS.values(), *MATCH_BASIS_LABELS.values()]
    for label in labels:
        for word in ("reading", "counts", "covered"):
            assert word not in label.lower(), (word, label)


# ---- Fact gaps the cases produce --------------------------------------------------------------


def s1532_cases() -> list[Any]:
    """The s. 1532 test cases: base, each UNKNOWN case, each TRUE case, the indirect stake,
    and the one- and two-holder stakes and the unknown-basis cases the tests use."""
    # (builder, first stake, second stake), as the s. 1532 tests call them.
    stakes = [
        (two_holders, (10, "equity"), (10, "equity")),
        (two_holders, (10, "equity"), (9, "equity")),
        (two_holders, (10, "equity"), (10, "voting")),
        (one_holder, (10, "voting"), (15, "unknown")),
        *(
            (holders, first, second)
            for holders in (one_holder, two_holders)
            for first, second in (
                ((10, "equity"), (15, "unknown")),
                ((10, "equity"), (15, "voting")),
                ((5, "equity"), (10, "unknown")),
            )
        ),
    ]
    ven = two_holders((10, "equity"), (10, "equity"))
    ven.owns("e-own-v1", "src", "ven", 10).owns("e-own-v2", "src", "ven", 15, basis="unknown")
    return [
        base(),
        *(build() for build, _ in UNKNOWN_CASES.values()),
        *(_true(limb)[0] for limb in LIMBS),
        indirect(),
        *(holders(first, second) for holders, first, second in stakes),
        base().owns("e-own", "src", "lab", 25, basis="unknown"),
        ven,
    ]


def gaps_of(derivations: Iterable[Derivation]) -> list[FactGap]:
    """Every fact gap of the derivations."""
    return [found for derivation in derivations for found in derivation.fact_gaps]


def produced_gaps() -> list[FactGap]:
    """Every fact gap the Product X cases and the s. 1532 cases produce."""
    found: list[FactGap] = []
    for build in CASES.values():
        found += gaps_of(product_x_derive(build()).derivations.values())
    for case in s1532_cases():
        found += gaps_of(case.derive().derivations.values())
    return found


def test_produced_fact_gaps_have_their_slots_and_a_text() -> None:
    """Each produced fact gap has exactly its code's slots, and fact_gap_text gives a
    string for it."""
    found = produced_gaps()
    assert found
    for item in found:
        printed, unprinted = ALL_FACT_GAP_SLOTS[item.code]
        assert {name for name, _ in item.slots} == set(printed) | set(unprinted), item
        assert isinstance(fact_gap_text(item.code, dict(item.slots)), str), item


# ---- fact_gap_text ------------------------------------------------------------------------------

U6 = "ownership_interests_reach_threshold_only_if"


def u6_slots(holders: tuple[str, ...]) -> dict[str, Any]:
    """U6 slots with these holders."""
    return {
        "holders": holders,
        "developer": "lab",
        "threshold": "20",
        "basis": "equity",
        "edges": ("e-1", "e-2", "e-3"),
    }


@pytest.mark.parametrize(
    ("holders", "printed"),
    [(("a",), "`a`"), (("a", "b"), "`a` and `b`"), (("a", "b", "c"), "`a`, `b` and `c`")],
)
def test_tuple_slot_joining(holders: tuple[str, ...], printed: str) -> None:
    """A tuple slot is joined with ", " and " and " before its last item (no serial comma),
    each id in its own backticks (DS6c3)."""
    assert fact_gap_text(U6, u6_slots(holders)) == (
        f"The ownership interests of {printed} in `lab`, each below 20 percent, together reach"
        " 20 percent only if those recorded on an unknown basis are equity interests."
    )


def test_screening_basis_prints_its_label() -> None:
    """screening_basis_not_checked prints the match basis's label, not its code."""
    slots = {"screening_id": "scr", "basis": "published_hash"}
    assert fact_gap_text("screening_basis_not_checked", slots) == (
        "Screening `scr` does not record a check on this basis: hash stated by the publisher."
    )


def test_unprinted_slots_are_not_printed() -> None:
    """An unprinted slot is required but not printed."""
    slots = {"holder": "src", "percent": "25", "developer": "lab", "edge": "e-own"}
    text = fact_gap_text("ownership_basis_unknown", slots)
    assert text == (
        "`src` holds a 25 percent ownership interest in `lab`, recorded on an unknown basis."
    )
    assert "e-own" not in text


def test_id_slots_are_printed_slots() -> None:
    """The id slots are the seven approved, and each is a printed slot of some fact gap; the
    other printed slots are scope, basis, percent and threshold."""
    assert FACT_GAP_ID_SLOTS == {
        "node",
        "record_id",
        "screening_id",
        "setting_id",
        "holder",
        "holders",
        "developer",
    }
    printed = {name for slots, _ in facts.FACT_GAP_SLOTS.values() for name in slots}
    assert printed - FACT_GAP_ID_SLOTS == {"scope", "basis", "percent", "threshold"}
    assert FACT_GAP_ID_SLOTS <= printed


def test_id_slot_prints_in_backticks_and_scope_does_not() -> None:
    """A scalar id slot prints in backticks; scope and basis, which are not ids, do not."""
    assert fact_gap_text("no_screening", {"record_id": "rec-1"}) == (
        "No screening against the excluded-source record `rec-1` is recorded."
    )
    assert fact_gap_text("not_attested", {"node": "m1", "scope": "provider"}) == (
        "No recorded provider attestation extends to `m1`."
    )
    slots = {"screening_id": "scr", "basis": "successor"}
    assert fact_gap_text("screening_basis_not_checked", slots).endswith("on this basis: successor.")


def test_missing_slot_raises() -> None:
    """A missing printed or unprinted slot raises ValueError."""
    with pytest.raises(ValueError, match="missing"):
        fact_gap_text("not_attested", {"node": "m1"})
    with pytest.raises(ValueError, match="missing"):
        fact_gap_text("ownership_basis_unknown", {"holder": "s", "percent": "1", "developer": "d"})


def test_unknown_slot_raises() -> None:
    """An unknown slot raises ValueError, for a US and for an EU code."""
    with pytest.raises(ValueError, match="unknown"):
        fact_gap_text("no_screening", {"record_id": "r", "node": "m1"})
    with pytest.raises(ValueError, match="unknown"):
        fact_gap_text("not_recorded", {"node": "m1"})


def test_eu_codes_with_no_slots() -> None:
    """Each EU code is called with an empty mapping and gives its label."""
    for code in EU_CODES:
        assert fact_gap_text(code, {}) == FACT_GAP_LABELS[code]


# ---- Register (G3) ------------------------------------------------------------------------------


def test_no_reading_in_software_derived_from_cells() -> None:
    """No "Derived from" cell in the register's software. table says "Reading:"."""
    text = REGISTER.read_text(encoding="utf-8")
    section = text.split("## software.\n", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in section.splitlines() if line.startswith("| `")]
    assert rows
    for line in rows:
        cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        assert "Reading:" not in cells[3], cells[0]

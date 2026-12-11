"""Counsel flags shared within a regime (DS6d1): the regime block and the pointer line.

A synthetic pack (regimes TEST, TEST-A and TEST-B, example.org URLs, "test." facts) is
rendered with and without a hand-built presentation; the presented memos are rendered by the
snapshot builders. Expected lines are written out literally.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from test_memo_layout import BUILDERS, PRESENTED, groups
from test_product_x_rules import rule_pack
from test_render import AS_OF, KIND, SUBJECT, check_rule_ids, f_, fact_of, rule_dict, write_pack

from core.evaluator import Fact, TriValue
from core.presentation import Presentation
from core.render import render_memo
from core.results import assess_subject
from core.rules import RulePack

T = TriValue.TRUE

ROUTE_R = {"id": "route_r", "text": "Synthetic route flag R."}
ROUTE_Q = {"id": "route_q", "text": "Synthetic route flag Q."}
ALL_THREE = {"id": "all_three", "text": "Synthetic flag on three rules."}
BOTH_B = {"id": "both_b", "text": "Synthetic flag on both TEST-B rules."}
SOLO_A = {"id": "solo_a", "text": "Synthetic flag on one rule."}


def flagged(rule_id: str, fact: str, flags: list[dict[str, str]], regime: str) -> dict[str, Any]:
    """A synthetic rule reading one fact, with these rule-level counsel flags."""
    return {**rule_dict(rule_id, f_(fact), regime=regime), "counsel_flags": flags}


# TEST: three rules; all_three on all three, route_r and route_q on 001 and 002, solo_a on 001
# only, same_id on 001 and 002 with different texts; 003 reads a fact with no note.
# TEST-A: one rule, with route_r. TEST-B: two rules sharing route_r and both_b, no routes.
SHARE_RULES: list[dict[str, Any]] = [
    flagged(
        "TEST-SHARE-001",
        "test.sa",
        [ROUTE_R, ROUTE_Q, SOLO_A, ALL_THREE, {"id": "same_id", "text": "Synthetic text one."}],
        "TEST",
    ),
    flagged(
        "TEST-SHARE-002",
        "test.sa",
        [ALL_THREE, ROUTE_Q, ROUTE_R, {"id": "same_id", "text": "Synthetic text two."}],
        "TEST",
    ),
    flagged("TEST-SHARE-003", "test.sc", [ALL_THREE], "TEST"),
    flagged("TEST-A-ONE-001", "test.sb", [ROUTE_R], "TEST-A"),
    flagged("TEST-B-SHARE-001", "test.sb", [ROUTE_R, BOTH_B], "TEST-B"),
    flagged("TEST-B-SHARE-002", "test.sb", [BOTH_B, ROUTE_R], "TEST-B"),
]
SHARE_FACTS: dict[str, Fact] = {"test.sa": fact_of(T), "test.sb": fact_of(T), "test.sc": fact_of(T)}

SHARE_ROUTE = {
    "edge_id": "e-syn-route",
    "kind": "owns",
    "from": "syn-src",
    "to": "syn-app",
    "direction": "against",
}


def share_presentation(route_flags: tuple[str, ...] | None = None) -> Presentation:
    """The hand-built presentation: test.sa in group g1, whose report has one route."""
    data: dict[str, Any] = {
        "facts": SHARE_FACTS,
        "fact_presentations": {
            "test.sa": {"label": "Label SA", "group": "g1"},
            "test.sb": {"label": "Label SB", "group": None},
            "test.sc": {"label": "Label SC", "group": None},
        },
        "route_reports": {
            "g1": {
                "role_label": "Group one",
                "record_id": "rec-1",
                "routes": [[SHARE_ROUTE]],
                "truncated": False,
                "max_routes": 20,
            }
        },
        "group_order": ["g1"],
        "fingerprint": {"graph": "a" * 64},
    }
    if route_flags is not None:
        data["route_flags"] = route_flags
    return Presentation.model_validate(data)


def share_case(tmp_path: Path) -> tuple[Any, RulePack, dict[str, Fact]]:
    """The synthetic result, pack and facts."""
    pack = write_pack(tmp_path, SHARE_RULES)
    return assess_subject(SUBJECT, KIND, pack, SHARE_FACTS, as_of=AS_OF), pack, SHARE_FACTS


def share_memo(tmp_path: Path, presentation: Presentation | None = None) -> str:
    """The synthetic memo, with or without a presentation."""
    return render_memo(*share_case(tmp_path), presentation=presentation)


def block(memo: str, regime: str) -> list[str]:
    """The lines of a regime's block of shared counsel flags: its heading and what follows up to
    the next heading, blank lines dropped; [] if the regime has none."""
    heading = f"### Regime {regime}: counsel flags on more than one rule"
    lines = memo.split("\n")
    if heading not in lines:
        return []
    start = lines.index(heading)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
    return [heading, *(line for line in lines[start + 1 : end] if line)]


def flag_group(memo: str, rule_id: str) -> list[str]:
    """A rule section's Counsel flags group; [] if it has none."""
    return dict(groups(memo)[rule_id]).get("#### Counsel flags", [])


B_LINE = "- Counsel flag {}, on [TEST-B-SHARE-001] and [TEST-B-SHARE-002]: {}"
TWO = "[TEST-SHARE-001] and [TEST-SHARE-002]"
THREE = "[TEST-SHARE-001], [TEST-SHARE-002] and [TEST-SHARE-003]"


# ---- The regime block -------------------------------------------------------------------------


@pytest.mark.parametrize("presented", [False, True])
def test_shared_flags_print_once_in_first_appearance_order(presented: bool, tmp_path: Path) -> None:
    """Without route_flags, each shared (id, text) prints once in its regime's block, in order of
    first appearance (rule order, then rule-file order). The rule list follows section order,
    with ", " between and " and " before the last."""
    memo = share_memo(tmp_path, share_presentation() if presented else None)
    assert block(memo, "TEST") == [
        "### Regime TEST: counsel flags on more than one rule",
        f"- Counsel flag route_r, on {TWO}: Synthetic route flag R.",
        f"- Counsel flag route_q, on {TWO}: Synthetic route flag Q.",
        f"- Counsel flag all_three, on {THREE}: Synthetic flag on three rules.",
    ]
    assert block(memo, "TEST-A") == []
    assert block(memo, "TEST-B") == [
        "### Regime TEST-B: counsel flags on more than one rule",
        B_LINE.format("route_r", "Synthetic route flag R."),
        B_LINE.format("both_b", "Synthetic flag on both TEST-B rules."),
    ]
    for flag in ("route_q", "all_three", "both_b"):
        assert len(re.findall(rf"Counsel flag {flag}\b", memo)) == 1, flag
    # route_r: once in each of the TEST and TEST-B blocks, and in the TEST-A section.
    assert len(re.findall(r"Counsel flag route_r\b", memo)) == 3
    check_rule_ids(memo, [], [])


def test_flag_on_one_printed_rule_stays_in_its_section(tmp_path: Path) -> None:
    """solo_a (on one rule) and TEST-A's route_r (the regime's only rule) print in their sections
    only, as COUNSEL_FLAG; a section's flags not shared come before the pointer."""
    memo = share_memo(tmp_path, share_presentation())
    assert flag_group(memo, "TEST-A-ONE-001") == [
        "- [TEST-A-ONE-001] Counsel flag route_r: Synthetic route flag R."
    ]
    assert "Counsel flag solo_a" not in "\n".join(block(memo, "TEST"))
    assert flag_group(memo, "TEST-SHARE-001")[0] == (
        "- [TEST-SHARE-001] Counsel flag solo_a: Synthetic flag on one rule."
    )


def test_same_id_with_different_text_prints_separately(tmp_path: Path) -> None:
    """same_id has different texts on 001 and 002: no merge; each prints in its own section."""
    memo = share_memo(tmp_path, share_presentation())
    assert "- [TEST-SHARE-001] Counsel flag same_id: Synthetic text one." in flag_group(
        memo, "TEST-SHARE-001"
    )
    assert "- [TEST-SHARE-002] Counsel flag same_id: Synthetic text two." in flag_group(
        memo, "TEST-SHARE-002"
    )
    assert "same_id" not in "\n".join(block(memo, "TEST"))


def test_block_place(tmp_path: Path) -> None:
    """The block follows the regime's last rule section and precedes its route list; with no
    route list it precedes the next regime or the facts list. One blank line around it."""
    memo = share_memo(tmp_path, share_presentation())
    headings = [line for line in memo.split("\n") if re.match(r"#{2,3} ", line)]
    title = "Synthetic render test rule"
    assert headings == [
        "## Regime TEST",
        f"### [TEST-SHARE-001] {title}",
        f"### [TEST-SHARE-002] {title}",
        f"### [TEST-SHARE-003] {title}",
        "### Regime TEST: counsel flags on more than one rule",
        "### Regime TEST: routes that no fact found true explains",
        "## Regime TEST-A",
        f"### [TEST-A-ONE-001] {title}",
        "## Regime TEST-B",
        f"### [TEST-B-SHARE-001] {title}",
        f"### [TEST-B-SHARE-002] {title}",
        "### Regime TEST-B: counsel flags on more than one rule",
        "## Facts referred to in this memo",
    ]
    lines = memo.split("\n")
    for regime in ("TEST", "TEST-B"):
        i = lines.index(f"### Regime {regime}: counsel flags on more than one rule")
        assert lines[i - 1] == lines[i + 1] == "" and lines[i - 2] and lines[i + 2]


def test_block_before_memo_level_blocks_without_presentation(tmp_path: Path) -> None:
    """Without a presentation, the last regime's block is the last block of the memo."""
    memo = share_memo(tmp_path)
    assert memo.endswith(
        "### Regime TEST-B: counsel flags on more than one rule\n\n"
        + B_LINE.format("route_r", "Synthetic route flag R.")
        + "\n"
        + B_LINE.format("both_b", "Synthetic flag on both TEST-B rules.")
        + "\n"
    )


@pytest.mark.parametrize("presented", [False, True])
def test_route_flags_print_last_in_route_flags_order(presented: bool, tmp_path: Path) -> None:
    """With route_flags ("route_q", "route_r"), those flags print last, in that order, in a
    regime with routes (TEST, directly before its route list) and in one without (TEST-B);
    without a presentation there is no route_flags and first appearance applies. Pointers
    follow the block order."""
    memo = share_memo(tmp_path, share_presentation(("route_q", "route_r")) if presented else None)
    first, last = ("route_r", "route_q"), ("route_q", "route_r")
    order = ("all_three", *last) if presented else (*first, "all_three")
    assert [x.split(",")[0] for x in block(memo, "TEST")[1:]] == [
        f"- Counsel flag {flag}" for flag in order
    ]
    b_order = ("both_b", "route_r") if presented else ("route_r", "both_b")
    assert [x.split(",")[0] for x in block(memo, "TEST-B")[1:]] == [
        f"- Counsel flag {flag}" for flag in b_order
    ]
    assert flag_group(memo, "TEST-SHARE-002")[-1] == (
        f"- [TEST-SHARE-002] Counsel flags listed at the end of regime TEST: {', '.join(order)}."
    )
    if presented:
        assert (
            f"- Counsel flag route_r, on {TWO}: Synthetic route flag R.\n\n"
            "### Regime TEST: routes that no fact found true explains\n"
        ) in memo


@pytest.mark.parametrize(
    ("regime", "flag"),
    [("US-NDAA-1532", "developed_by_not_using"), ("US-DOW", "distillation_not_variant")],
)
def test_three_regime_route_flag_sits_before_the_route_list(
    regime: str, flag: str, tmp_path: Path
) -> None:
    """In the three-regime memo, the regime block ends with the route flag, and the regime's
    route list follows it directly."""
    memo = BUILDERS["product_x_three_regime_memo.md"](tmp_path)
    lines = block(memo, regime)
    assert lines[-1].startswith(f"- Counsel flag {flag}, on ")
    assert f"{lines[-1]}\n\n### Regime {regime}: routes that no fact found true explains\n" in memo


# ---- The pointer line ---------------------------------------------------------------------------


@pytest.mark.parametrize("presented", [False, True])
def test_pointer_names_the_section_flags_in_block_order(presented: bool, tmp_path: Path) -> None:
    """Each section with a flag in its regime's block ends its Counsel flags group with the
    pointer, naming its own shared flags in block order; other flags come first."""
    memo = share_memo(tmp_path, share_presentation() if presented else None)
    pointer = "- [{}] Counsel flags listed at the end of regime {}: {}."
    assert flag_group(memo, "TEST-SHARE-001") == [
        "- [TEST-SHARE-001] Counsel flag solo_a: Synthetic flag on one rule.",
        "- [TEST-SHARE-001] Counsel flag same_id: Synthetic text one.",
        pointer.format("TEST-SHARE-001", "TEST", "route_r, route_q, all_three"),
    ]
    assert flag_group(memo, "TEST-SHARE-002") == [
        "- [TEST-SHARE-002] Counsel flag same_id: Synthetic text two.",
        pointer.format("TEST-SHARE-002", "TEST", "route_r, route_q, all_three"),
    ]
    for rule_id in ("TEST-B-SHARE-001", "TEST-B-SHARE-002"):
        assert flag_group(memo, rule_id) == [pointer.format(rule_id, "TEST-B", "route_r, both_b")]
    assert not any("listed at the end" in x for x in flag_group(memo, "TEST-A-ONE-001"))


def test_pointer_alone_prints_the_group_heading(tmp_path: Path) -> None:
    """TEST-SHARE-003: its only rule-level flag is shared and it has no fact-level flag, so the
    Counsel flags heading prints with the pointer alone, naming only all_three."""
    parts = groups(share_memo(tmp_path, share_presentation()))["TEST-SHARE-003"]
    assert (
        "#### Counsel flags",
        ["- [TEST-SHARE-003] Counsel flags listed at the end of regime TEST: all_three."],
    ) in parts


# ---- The presented memos ----------------------------------------------------------------------


def regime_parts(memo: str) -> dict[str, str]:
    """Each "## Regime" part of the memo, up to the next "## " heading, keyed by regime."""
    found = {}
    for part in re.split(r"^## Regime ", memo, flags=re.M)[1:]:
        regime, _, body = part.partition("\n")
        found[regime] = body.split("\n## ", 1)[0]
    return found


@pytest.mark.parametrize("name", PRESENTED)
def test_presented_memo_prints_each_shared_flag_once(name: str, tmp_path: Path) -> None:
    """In each presented memo, every (id, text) that two or more printed rules of a regime carry
    (from the pack) prints exactly once, in that regime's block, naming those rules in section
    order, and in no rule section; each section names exactly its shared flags in its pointer."""
    pack = rule_pack()
    by_id = {rule.id: rule for rule in pack.rules}
    memo = BUILDERS[name](tmp_path)
    shared_seen = 0
    for regime, part in regime_parts(memo).items():
        printed = re.findall(r"^### \[([A-Z0-9-]+)\] ", part, flags=re.M)
        carriers: dict[tuple[str, str], list[str]] = {}
        for rule_id in printed:
            for flag in by_id[rule_id].counsel_flags:
                carriers.setdefault((flag.id, flag.text), []).append(rule_id)
        shared = {key: ids for key, ids in carriers.items() if len(ids) > 1}
        lines = block(part, regime)
        assert bool(lines) == bool(shared), regime
        assert len(lines[1:]) == len(shared), regime
        for (flag_id, text), ids in shared.items():
            refs = [f"[{i}]" for i in ids]
            rules = ", ".join(refs[:-1]) + " and " + refs[-1]
            assert lines.count(f"- Counsel flag {flag_id}, on {rules}: {text}") == 1, flag_id
            assert f"] Counsel flag {flag_id}: " not in part, flag_id
            shared_seen += 1
        block_ids = [re.match(r"- Counsel flag (\w+),", x).group(1) for x in lines[1:]]  # type: ignore[union-attr]
        for rule_id in printed:
            own = [flag_id for (flag_id, _), ids in shared.items() if rule_id in ids]
            mine = [x for x in flag_group(memo, rule_id) if "Counsel flags listed at" in x]
            if own:
                expected = [i for i in block_ids if i in own]
                assert flag_group(memo, rule_id)[-1] == (
                    f"- [{rule_id}] Counsel flags listed at the end of regime {regime}:"
                    f" {', '.join(expected)}."
                )
            else:
                assert mine == []
    assert (
        shared_seen
        == {
            "memo_presented.md": 16,
            "product_x_dhs_memo.md": 16,
            "product_x_eu_memo.md": 0,
            "product_x_three_regime_memo.md": 16,
        }[name]
    )

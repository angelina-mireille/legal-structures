"""Memo signposting (DS6c3): groups and headings, fact numbers, regime route lists, coverage.

Every memo here is rendered by the snapshot builders or from a synthetic case, not read from
the snapshot files. Expected headings, groups and lines are written out literally.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fixed_dates import PRODUCT_X_SETTINGS_TODAY
from test_present import presented_case
from test_product_x_eu import RULE_ID as EU_RULE
from test_product_x_eu import SUBJECT as EU_SUBJECT
from test_product_x_eu import add_edge, graph_of, product_x_eu_case, with_service
from test_product_x_regimes import product_x_three_regime_case
from test_product_x_rules import TODAY as PRODUCT_X_TODAY
from test_product_x_rules import base_data, product_x_dhs_case, rule_pack
from test_render import (
    AS_OF,
    FACTS_LIST_HEADING,
    FACTS_LIST_INTRO,
    KIND,
    OUTPUTS,
    PRES_FACTS,
    PRES_RULES,
    SUB_HEADINGS,
    SUBJECT,
    any_,
    build_memo_guidance,
    check_rule_ids,
    f_,
    pres_case,
    pres_presentation,
    rule_dict,
    template_constants,
    write_pack,
)

from core.evaluator import TriValue
from core.presentation import Presentation
from core.render import render_memo
from core.results import assess_subject
from downstream.eu_facts import FLAG_PROVIDER_SERVICE_MODIFICATION
from downstream.facts import MODEL_SUPPLIED_FACTS
from downstream.model_facts import load_model_facts_file
from downstream.present import present_eu_facts

BUILDERS: dict[str, Callable[[Path], str]] = {**OUTPUTS, "memo_guidance.md": build_memo_guidance}
PRESENTED = (
    "memo_presented.md",
    "product_x_dhs_memo.md",
    "product_x_eu_memo.md",
    "product_x_three_regime_memo.md",
)
UNPRESENTED = ("memo_interpretations.md", "memo_guidance.md", "memo_full.md")

# The approved layout: each group's heading and the templates of its lines.
GROUPS: dict[str, tuple[str, ...]] = {
    "#### Warnings": ("WARNING", "HELPER_WARNING"),
    "#### Result": (
        "RESULT",
        "IN_FORCE_UNPUBLISHED",
        "PROPOSED_ASSESSED",
        "GUIDANCE_NOT_BINDING",
        "BASE_UNDER_EXEMPTION",
        "BINDING_UNRESOLVED",
        "INTERPRETATIONS_AGREE",
        "INTERPRETATION",
        "INTERPRETATION_SUMMARY",
        "CLOCK",
    ),
    "#### Decisive facts": (
        "DECISIVE",
        "DECISIVE_ITEM",
        "NO_DECISIVE",
        "DECISIVE_NONE_ALL_INTERPRETATIONS",
        "INTERPRETATION_DECISIVE",
        "INTERPRETATION_DECISIVE_ITEM",
        "INTERPRETATION_NO_DECISIVE",
    ),
    "#### Open points": (
        "RELEVANCE_CAPPED",
        "FACTS_TO_CONFIRM",
        "FACT_TO_CONFIRM_ITEM",
        "QUESTION_MISSING",
        "QUESTION_STRONGER",
        "INTERPRETATION_RELEVANCE_CAPPED",
        "INTERPRETATION_FACTS_TO_CONFIRM",
        "INTERPRETATION_FACT_TO_CONFIRM_ITEM",
        "INTERPRETATION_QUESTION_MISSING",
        "INTERPRETATION_QUESTION_STRONGER",
    ),
    "#### Exemptions": (
        "EXEMPTION_APPLIED",
        "EXEMPTION_NOT_APPLYING",
        "EXEMPTION_UNRESOLVED",
        "EXEMPTION_RELEVANCE_CAPPED",
        "EXEMPTION_OPEN_MISSING",
        "EXEMPTION_OPEN_STRONGER",
        "EXEMPTION_OPEN_CONFIRM",
    ),
    "#### Notes on the facts": (
        "NOTES_FOR",
        "NOTE_RESTS_ON",
        "NOTE_PATH_ONE",
        "NOTE_PATH_MANY",
        "NOTE_MATCH_BASIS",
        "NOTE_LEGAL_GAP",
        "NOTE_FACT_GAP",
        "NOTE_FLAG_FACT",
    ),
    "#### Routes that no fact found true explains": (
        "ROUTES_NONE",
        "ROUTES_LISTED",
        "ROUTES_LISTED_TRUNCATED",
    ),
    "#### Counsel flags": ("NOTE_COUNSEL_FLAG", "COUNSEL_FLAG", "FLAGS_LISTED"),
    "#### Source and dates": ("SOURCE", "EFFECTIVE", "EFFECTIVE_UNTIL", "EFFECTIVE_NONE"),
}


# ---- Helpers ------------------------------------------------------------------------------


def groups(memo: str) -> dict[str, list[tuple[str, list[str]]]]:
    """Each rule section as its (sub-heading, lines) pairs in order, keyed by rule id. Lines
    before the first sub-heading would appear under ""."""
    found: dict[str, list[tuple[str, list[str]]]] = {}
    current: list[tuple[str, list[str]]] | None = None
    for line in memo.split("\n"):
        if heading := re.match(r"^### \[([A-Z][A-Z0-9-]+)\] ", line):
            current = found.setdefault(heading.group(1), [])
        elif line.startswith("#### ") and current is not None:
            current.append((line, []))
        elif line.startswith("#"):
            current = None
        elif line and current is not None:
            if not current:
                current.append(("", []))
            current[-1][1].append(line)
    return found


def kind(line: str) -> str:
    """The template a statement line is filled from: of those that match the whole line, the
    one with the most fixed text."""
    constants = template_constants()
    matches = []
    for names in GROUPS.values():
        for name in names:
            parts = re.split(r"\{[A-Za-z_]+\}", constants[name])
            if re.fullmatch(".+?".join(re.escape(part) for part in parts), line):
                matches.append((sum(len(part) for part in parts), name))
    assert matches, line
    return max(matches)[1]


# ---- Groups and headings -------------------------------------------------------------------


@pytest.mark.parametrize("name", (*PRESENTED, *UNPRESENTED))
def test_sections_follow_the_approved_layout(name: str, tmp_path: Path) -> None:
    """Every rule section's headings are some of the nine, in order and each once; each has
    at least one line, and every line is of a kind its group holds."""
    assert tuple(GROUPS) == SUB_HEADINGS
    by_rule = groups(BUILDERS[name](tmp_path))
    assert by_rule
    for rule_id, parts in by_rule.items():
        headings = [heading for heading, _ in parts]
        assert headings == [h for h in SUB_HEADINGS if h in headings], rule_id
        for heading, lines in parts:
            assert lines, (rule_id, heading)
            for line in lines:
                assert kind(line) in GROUPS[heading], (heading, line)


@pytest.mark.parametrize("name", (*PRESENTED, *UNPRESENTED))
def test_one_blank_line_around_each_heading(name: str, tmp_path: Path) -> None:
    """Every heading has exactly one blank line before it and one after it."""
    lines = BUILDERS[name](tmp_path).split("\n")
    found = [i for i, line in enumerate(lines) if line.startswith("#### ")]
    assert found
    for i in found:
        assert lines[i - 1] == lines[i + 1] == "", lines[i]
        assert lines[i - 2] and lines[i + 2], lines[i]


@pytest.mark.parametrize(
    ("name", "rule_id", "status"),
    [
        ("memo_guidance.md", "TEST-GUIDE-001", "This rule is based on guidance"),
        ("memo_small.md", "TEST-PROP-002", "Proposed law, not in force;"),
        ("memo_full.md", "TEST-B-SPLIT-001", "In force on 2026-06-01 but not published until"),
    ],
)
def test_status_line_directly_follows_the_result(
    name: str, rule_id: str, status: str, tmp_path: Path
) -> None:
    """The one status line that applies is the second line of Result."""
    lines = dict(groups(BUILDERS[name](tmp_path))[rule_id])["#### Result"]
    assert lines[0].startswith(f"- [{rule_id}] Result: ")
    assert lines[1].startswith(f"- [{rule_id}] {status}")


@pytest.mark.parametrize(("name", "clocks"), [("memo_full.md", 3), ("memo_interpretations.md", 1)])
def test_clock_is_the_last_line_of_result(name: str, clocks: int, tmp_path: Path) -> None:
    """Wherever a clock prints, it is the last line of Result."""
    found = 0
    for rule_id, parts in groups(BUILDERS[name](tmp_path)).items():
        for heading, lines in parts:
            for i, line in enumerate(lines):
                if line.startswith(f"- [{rule_id}] Clock: "):
                    assert (heading, i) == ("#### Result", len(lines) - 1)
                    found += 1
    assert found == clocks


def test_interpretation_lines_are_grouped_by_kind(tmp_path: Path) -> None:
    """Interpretations that disagree: results and summaries together in Result, decisive lines
    together, open points together, each in rule-file order."""
    parts = dict(groups(BUILDERS["memo_interpretations.md"](tmp_path))["TEST-INT-THREE-001"])
    rid = "- [TEST-INT-THREE-001] "
    assert parts["#### Result"][1:] == [
        rid + "Narrow interpretation: APPLIES.",
        rid + "Summary of the narrow interpretation: Synthetic narrow summary for tests.",
        rid + "Broad interpretation: DOES_NOT_APPLY (TEST_NOT_MET).",
        rid + "Summary of the broad interpretation: Synthetic broad summary for tests.",
        rid + "Third interpretation: INSUFFICIENT_FACTS.",
        rid + "Summary of the third interpretation: Synthetic third summary for tests.",
    ]
    assert parts["#### Decisive facts"] == [
        rid + "Decisive facts under the narrow interpretation (removing any one would change its"
        " result): test.t1 (TRUE, verified).",
        rid + "Decisive facts under the broad interpretation (removing any one would change its"
        " result): test.t2 (FALSE, verified).",
    ]
    assert parts["#### Open points"] == [
        rid + "Missing fact under the third interpretation: test.t3 (not supplied).",
    ]


# ---- Fact numbers and the facts list ---------------------------------------------------------


def presented(name: str, tmp_path: Path) -> tuple[str, Presentation]:
    """A presented memo, rendered, with its presentation."""
    cases: dict[str, Callable[[], tuple]] = {
        "memo_presented.md": lambda: presented_case(tmp_path),
        "product_x_dhs_memo.md": product_x_dhs_case,
        "product_x_eu_memo.md": product_x_eu_case,
        "product_x_three_regime_memo.md": product_x_three_regime_case,
        "synthetic": lambda: (*pres_case(tmp_path), pres_presentation()),
    }
    case = cases[name]()
    return render_memo(*case), case[3]


def body_and_list(memo: str) -> tuple[str, list[str]]:
    """The memo before its facts list, and the facts-list lines. The list is the last block,
    with one blank line after its heading and one after its intro."""
    body, _, rest = memo.partition(f"\n{FACTS_LIST_HEADING}\n\n{FACTS_LIST_INTRO}\n\n")
    assert rest and FACTS_LIST_HEADING not in body
    lines = rest.removesuffix("\n").split("\n")
    assert all(line.startswith("- F") for line in lines)
    return body, lines


NUMBERED = (*PRESENTED, "synthetic")


@pytest.mark.parametrize("name", NUMBERED)
def test_facts_list_defines_every_number(name: str, tmp_path: Path) -> None:
    """The list numbers facts F1, F2, ... with no gap, one line per fact: the number, the
    fact's label, its value and grade, and its id. The numbers used above are those listed."""
    memo, presentation = presented(name, tmp_path)
    body, lines = body_and_list(memo)
    ids = []
    for n, line in enumerate(lines, start=1):
        fact = line.rsplit("`", 2)[1]
        label = presentation.fact_presentations[fact].label
        item = presentation.facts.get(fact)
        if item is None:
            value = "not supplied"
        elif item.value is TriValue.UNKNOWN:
            value = "UNKNOWN"
        else:
            value = f"{item.value.name}, {item.grade}"
        assert line == f"- F{n} {label} ({value}): `{fact}`."
        ids.append(fact)
    assert len(set(ids)) == len(ids)
    used = {int(n) for n in re.findall(r"\bF(\d+)\b", body)}
    assert used == set(range(1, len(lines) + 1))


@pytest.mark.parametrize("name", NUMBERED)
def test_first_use_of_a_number_is_the_full_form(name: str, tmp_path: Path) -> None:
    """Numbers run in order of first appearance, and the first appearance of each is the form
    its facts-list line begins with: number, label, value and grade."""
    body, lines = body_and_list(presented(name, tmp_path)[0])
    first: dict[int, int] = {}
    for match in re.finditer(r"\bF(\d+)\b", body):
        first.setdefault(int(match.group(1)), match.start())
    assert list(first) == list(range(1, len(lines) + 1))
    for n, line in enumerate(lines, start=1):
        form = line.removeprefix("- ").rsplit(": `", 1)[0]
        assert body[first[n] :].startswith(form), form


@pytest.mark.parametrize("name", NUMBERED)
def test_notes_for_uses_the_short_form_after_the_fact_is_printed(name: str, tmp_path: Path) -> None:
    """ "Notes for" prints the number alone exactly when the same section printed the fact
    earlier; otherwise it prints the full form."""
    body, listed = body_and_list(presented(name, tmp_path)[0])
    forms = {line.split(" ")[1]: line.removeprefix("- ").rsplit(": `", 1)[0] for line in listed}
    seen_notes = 0
    for rule_id, parts in groups(body).items():
        earlier = ""
        for line in (line for _, lines in parts for line in lines):
            if found := re.fullmatch(rf"- \[{rule_id}\] Notes for (F\d+)(.*):", line):
                number, rest = found.groups()
                assert (rest == "") == (forms[number] in earlier), line
                assert rest == "" or number + rest == forms[number], line
                seen_notes += 1
            earlier += line + "\n"
    assert seen_notes


@pytest.mark.parametrize("name", NUMBERED)
def test_counsel_flag_numbers_ascend(name: str, tmp_path: Path) -> None:
    """A fact-level counsel flag names its facts in ascending number order."""
    body, _ = body_and_list(presented(name, tmp_path)[0])
    for names in re.findall(r"^- \[[A-Z0-9-]+\] Counsel flag \w+, for ([^:]+): ", body, re.M):
        numbers = [int(part.removeprefix("F")) for part in names.split(", ")]
        assert numbers == sorted(set(numbers)), names


@pytest.mark.parametrize("name", NUMBERED)
def test_no_fact_id_outside_the_facts_list(name: str, tmp_path: Path) -> None:
    """No fact id of the presentation appears above the facts list."""
    memo, presentation = presented(name, tmp_path)
    body, _ = body_and_list(memo)
    ids = set(presentation.facts) | set(presentation.fact_presentations)
    assert sorted(fact for fact in ids if fact in body) == []


def test_no_facts_list_when_no_fact_prints(tmp_path: Path) -> None:
    """A presented memo that prints no fact has no facts list."""
    rule = rule_dict("TEST-NOFACT-001", any_(f_("test.pg"), f_("test.pbind")))
    pack = write_pack(tmp_path, [rule])
    result = assess_subject(SUBJECT, KIND, pack, PRES_FACTS, as_of=AS_OF)
    memo = render_memo(result, pack, PRES_FACTS, presentation=pres_presentation())
    assert "No single fact is decisive" in memo
    assert FACTS_LIST_HEADING not in memo
    assert re.search(r"\bF\d", memo) is None


@pytest.mark.parametrize("name", UNPRESENTED)
def test_no_numbers_without_a_presentation(name: str, tmp_path: Path) -> None:
    """Without a presentation, no fact has a number and there is no facts list."""
    memo = BUILDERS[name](tmp_path)
    assert FACTS_LIST_HEADING not in memo
    assert re.search(r"\bF\d", memo) is None


# ---- Routes once per regime ------------------------------------------------------------------

EXPLAINS = " that no fact found true explains: "


def route_lists(memo: str) -> dict[str, list[str]]:
    """Each regime route list's lines, keyed by regime; a second list for a regime fails."""
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in memo.split("\n"):
        if heading := re.fullmatch(
            r"### Regime (\S+): routes that no fact found true explains", line
        ):
            assert heading.group(1) not in found
            current = found.setdefault(heading.group(1), [])
        elif line.startswith("#"):
            current = None
        elif line and current is not None:
            current.append(line)
    return found


# (memo, regime -> target record -> (routes listed, cut off at the maximum))
ROUTES = (
    (
        "memo_presented.md",
        {
            "US-DHS": {"us-dhs-2026-01-named-source": (20, True)},
            "US-NDAA-1532": {"us-pl-119-60-s1532-c2b": (1, False)},
        },
    ),
    ("product_x_dhs_memo.md", {}),
    ("product_x_eu_memo.md", {}),
    (
        "product_x_three_regime_memo.md",
        {
            "US-DOW": {"us-dow-fascsa-named-source": (1, False)},
            "US-NDAA-1532": {"us-pl-119-60-s1532-c2a": (1, False)},
        },
    ),
    ("synthetic", {"TEST": {"rec-1": (2, False), "rec-2": (1, True)}}),
)


@pytest.mark.parametrize(("name", "expected"), ROUTES)
def test_routes_print_once_per_regime(
    name: str, expected: dict[str, dict[str, tuple[int, bool]]], tmp_path: Path
) -> None:
    """Each regime with routes has one route list, giving each role's routes once and then
    its cut-off line if it was cut off."""
    lists = route_lists(presented(name, tmp_path)[0])
    assert list(lists) == list(expected)
    for regime, targets in expected.items():
        lines = lists[regime]
        for record, (count, cut_off) in targets.items():
            mine = [line for line in lines if f"record `{record}`){EXPLAINS}" in line]
            assert [line.startswith("- Route to ") for line in mine[:count]] == [True] * count
            assert mine[count:] == (
                [mine[count]] if cut_off and "v0 stopped after 20 routes;" in mine[count] else []
            )
            lines = [line for line in lines if line not in mine]
        assert lines == []


@pytest.mark.parametrize("name", NUMBERED)
def test_rule_sections_point_to_the_regime_list(name: str, tmp_path: Path) -> None:
    """A rule section prints no route: one line per role says none, how many are listed, or
    that the search stopped at the maximum, as the regime's list does. The list comes after
    the regime's last rule section and its counsel-flag block, if any."""
    memo, _ = presented(name, tmp_path)
    for part in re.split(r"^## Regime ", memo, flags=re.M)[1:]:
        regime = part.split("\n", 1)[0]
        part = part.split("\n## ", 1)[0]
        listed = route_lists(part).get(regime, [])
        used = set()
        for parts in groups(part).values():
            for line in dict(parts).get("#### Routes that no fact found true explains", []):
                target, said = re.sub(r"^- \[[A-Z0-9-]+\] Routes to ", "", line).split(EXPLAINS)
                routes = [x for x in listed if x.startswith(f"- Route to {target}{EXPLAINS}")]
                stopped = f"- Routes to {target}{EXPLAINS}v0 stopped after"
                cut_off = [x for x in listed if x.startswith(stopped)]
                if said == "none.":
                    assert routes == cut_off == []
                    continue
                used.add(target)
                if said.startswith("v0 stopped after 20 routes, which are listed"):
                    assert routes and len(cut_off) == 1
                else:
                    assert said == f"{len(routes)}, listed at the end of regime {regime}."
                    assert cut_off == []
        assert bool(used) == bool(listed)
        if listed:
            assert "### [" not in part.split(f"### Regime {regime}: ", 1)[1]
    in_sections = [x for parts in groups(memo).values() for _, lines in parts for x in lines]
    assert not any("Route to " in line for line in in_sections)


def test_route_list_then_list_sections_then_facts_list(tmp_path: Path) -> None:
    """The regime route list comes before "Not in effect" and "Proposed law not assessed",
    and the facts list after them, as the last block."""
    later = {"from": date(2026, 9, 1), "basis": "synthetic test fixture"}
    rules = [
        *PRES_RULES,
        rule_dict("TEST-LATER-001", f_("test.pa"), effective=later),
        rule_dict("TEST-PROP-009", f_("test.pa"), law_status="proposed", effective={}),
    ]
    pack = write_pack(tmp_path, rules)
    result = assess_subject(SUBJECT, KIND, pack, PRES_FACTS, as_of=AS_OF)
    memo = render_memo(result, pack, PRES_FACTS, presentation=pres_presentation())
    check_rule_ids(memo, ["TEST-LATER-001"], ["TEST-PROP-009"])
    headings = [line for line in memo.split("\n") if re.match(r"#{2,3} ", line)]
    assert headings[-5:] == [
        "### [TEST-PRES-007] Synthetic presented rule with flag-only facts",
        "### Regime TEST: routes that no fact found true explains",
        "## Not in effect on 2026-06-01",
        "## Proposed law not assessed",
        "## Facts referred to in this memo",
    ]


# ---- Coverage: a fact the rule reads that carries a counsel flag, whatever its value ----------

DISTINCT_LABEL = (
    "Developer of the modified model distinct from the original model's developer, with no"
    " recorded control relationship (proxy)"
)
DIFFERENT_LABEL = (
    "Developer of the modified model a different entity from the original model's developer (proxy)"
)
GAP = "Gap in the facts (not an open question of law). "


def eu_memo_with_service(data: dict[str, Any], tmp_path: Path) -> str:
    """component-m's presented memo for this graph, with the provider-service input recorded
    true."""
    graph = graph_of(data)
    loaded = load_model_facts_file(
        with_service(tmp_path, True), graph, PRODUCT_X_SETTINGS_TODAY, MODEL_SUPPLIED_FACTS
    )
    pack = rule_pack()
    facts, presentation = present_eu_facts(graph, EU_SUBJECT, loaded, pack=pack)
    result = assess_subject(EU_SUBJECT, "model", pack, facts.facts, as_of=PRODUCT_X_TODAY)
    return render_memo(result, pack, facts.facts, presentation)


def flagged_once(section: dict[str, list[str]], rule_id: str, flag_id: str) -> list[str]:
    """The fact numbers the section's one line for flag_id names, each checked to be presented
    in full exactly once in the section: through "Notes for" or through NOTE_FLAG_FACT."""
    prefix = f"- [{rule_id}] "
    (line,) = [
        x for x in section["#### Counsel flags"] if x.startswith(f"{prefix}Counsel flag {flag_id}")
    ]
    numbers = re.match(r".*?, for ([^:]+): ", line).group(1).split(", ")  # type: ignore[union-attr]
    lines = [x for group in section.values() for x in group]
    for number in numbers:
        full = [x for x in lines if re.search(rf"\b{number} [^:]+ \([A-Z]", x)]
        assert len(full) == 1, (number, full)
        assert full[0].startswith(
            (f"{prefix}Notes for {number} ", f"{prefix}Fact named in a counsel flag below: ")
        ), full[0]
    return numbers


def test_flag_prints_with_both_developer_facts_unknown(tmp_path: Path) -> None:
    """D269's example: the base with EU11's provided_by edge and the input recorded true. Both
    developer facts are UNKNOWN and the rule does not apply on the compute comparison alone.
    The flag names both; each prints once, through "Notes for" with its gap line, so neither
    has a NOTE_FLAG_FACT line (D260)."""
    edge = {"id": "e-variant-provided", "kind": "provided_by", "from": "base-b", "to": "source-co"}
    memo = eu_memo_with_service(add_edge(base_data(), edge), tmp_path)
    section = dict(groups(memo)[EU_RULE])
    rid = f"- [{EU_RULE}] "
    assert section["#### Result"][0].startswith(rid + "Result: DOES_NOT_APPLY (TEST_NOT_MET).")
    gap = (
        f"{rid}{GAP}One or both models are recorded as provided by an entity other than their"
        " developer."
    )
    notes = section["#### Notes on the facts"]
    assert notes.count(gap) == 2
    for number, label in (("F2", DISTINCT_LABEL), ("F5", DIFFERENT_LABEL)):
        assert notes[notes.index(f"{rid}Notes for {number} {label} (UNKNOWN):") + 1] == gap
    assert not any("Fact named in a counsel flag below" in line for line in notes)
    assert (
        f"{rid}Counsel flag provider_service_modification, for F2, F5:"
        f" {FLAG_PROVIDER_SERVICE_MODIFICATION.text}"
    ) in section["#### Counsel flags"]
    assert flagged_once(section, EU_RULE, "provider_service_modification") == ["F2", "F5"]


def test_flag_names_the_unknown_developer_fact_too(tmp_path: Path) -> None:
    """D269's second case: the base with its controllers attestation removed and the input
    recorded true. The distinct-developer fact (UNKNOWN) prints through "Notes for" with its
    gap, the different-entity fact (TRUE) through NOTE_FLAG_FACT, and the flag names both."""
    data = base_data()
    kept = [a for a in data["attestations"] if a["id"] != "att-controllers-base-dev"]
    assert len(kept) == len(data["attestations"]) - 1
    section = dict(groups(eu_memo_with_service({**data, "attestations": kept}, tmp_path))[EU_RULE])
    rid = f"- [{EU_RULE}] "
    notes = section["#### Notes on the facts"]
    assert notes[notes.index(f"{rid}Notes for F2 {DISTINCT_LABEL} (UNKNOWN):") + 1] == (
        f"{rid}{GAP}The controllers of one or both developers are not fully recorded."
    )
    assert [line for line in notes if "Fact named in a counsel flag below" in line] == [
        f"{rid}Fact named in a counsel flag below: F5 {DIFFERENT_LABEL} (TRUE, declared)."
    ]
    assert flagged_once(section, EU_RULE, "provider_service_modification") == ["F2", "F5"]


def test_us_situational_flag_names_an_unknown_read_fact(tmp_path: Path) -> None:
    """memo_presented.md's clause (B) contractor rule: the any-basis stake fact is UNKNOWN,
    read, printed nowhere else, and carries the situational flag indirect_stake. It now
    prints its note, and the flag names it."""
    memo, presentation = presented("memo_presented.md", tmp_path)
    fact = (
        "c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_any_basis"
    )
    assert presentation.facts[fact].value is TriValue.UNKNOWN
    (listed,) = [line for line in body_and_list(memo)[1] if line.endswith(f": `{fact}`.")]
    form = listed.removeprefix("- ").rsplit(": `", 1)[0]
    number = form.split(" ")[0]
    rid = "- [US-NDAA-1532-CONTRACTOR] "
    section = dict(groups(memo)["US-NDAA-1532-CONTRACTOR"])
    above = [
        line for heading in SUB_HEADINGS[:5] for line in section.get(heading, []) if form in line
    ]
    assert above == []
    assert f"{rid}Notes for {form}:" in section["#### Notes on the facts"]
    (flag,) = [x for x in section["#### Counsel flags"] if "Counsel flag indirect_stake, for" in x]
    assert number in re.match(r".*?, for ([^:]+): ", flag).group(1).split(", ")  # type: ignore[union-attr]


@pytest.mark.parametrize("rule_id", ["US-DOW-FASCSA-CONTRACTOR", "US-NDAA-1532-REMOVE"])
def test_not_bound_section_has_no_notes(rule_id: str, tmp_path: Path) -> None:
    """A NOT_BOUND section reads only its binding condition: still no notes, no route line and
    no fact-level flag."""
    section = dict(groups(presented("memo_presented.md", tmp_path)[0])[rule_id])
    assert " Result: DOES_NOT_APPLY (NOT_BOUND). " in section["#### Result"][0]
    assert "#### Notes on the facts" not in section
    assert "#### Routes that no fact found true explains" not in section
    assert not any(", for F" in line for line in section.get("#### Counsel flags", []))

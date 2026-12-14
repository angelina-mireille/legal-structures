"""The Product X report (DS6d3): tests/snapshots/product_x_report.md.

The report is built by downstream.product_x.product_x_report from the tested Product X runs
and laid out by core.report. These tests check it against those runs, the approved texts and
the data files. Every graph, match and setting is synthetic.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import pytest
from test_no_source_names import search_terms
from test_product_x_rules import EXAMPLE, PX, REPO, derive, px_outputs
from test_report import build_report_small

from core import templates as tpl
from core.outcomes import Outcome, unsettled_basis
from core.render import outcome_text
from core.results import RuleResult, SubjectResult
from downstream import product_x as px
from downstream.known_regimes import load_known_regimes, render_table

SNAPSHOTS = REPO / "tests" / "snapshots"
EU_RULE = "EU-AIA-GPAI-PARA60"
REMOVE = "US-DHS-2026-01-REMOVE"
EXCLUDE = "US-DHS-2026-01-EXCLUDE"
SR = "US-NDAA-1532-REMOVE"
DP = "US-DOW-FASCSA-PROCUREMENT"

# ---- Approved texts (AM, 11 December 2026), copied by script -------------------------------------
VARIANT_DESCRIPTIONS: dict[str, str] = {
    "direct": (
        "product-x is recorded as incorporating teacher-t, a model the named source developed."
    ),
    "derived": (
        "base-b, from which component-m is fine-tuned, is recorded as developed by source-co, the"
        " named source, instead of base-dev."
    ),
    "listed-teacher": (
        "teacher-t is matched to an entry in the list of models and applications in the DoW record."
    ),
    "clause-b-chain": (
        "fund-f, matched to the s. 1532(c)(2)(B) record and, separately, to the DoW"
        " listed-affiliates record, funds hold-h, which funds vendor-co, the developer of"
        " component-m. The two funding relationships are recorded separately, with no"
        " intermediary named."
    ),
    "dhs-v1": (
        "The training-on-outputs relationship from component-m to teacher-t is graded suspected"
        " instead of declared."
    ),
    "dhs-v2": "The lineage attestation for product-x (att-lineage) is removed.",
    "dhs-v5a": (
        "source-co is recorded as controlling vendor-co, the provider and developer of product-x."
    ),
    "dhs-v6": "source-co is recorded as owning 30 percent of vendor-co; no control is recorded.",
    "eu8": (
        "base-dev, the developer of base-b, is recorded as controlling vendor-co, the developer"
        " of component-m."
    ),
    "eu10": (
        "The attestation that the controllers of base-dev are fully recorded"
        " (att-controllers-base-dev) is removed."
    ),
    "eu1": (
        "The modification of component-m is recorded with a training compute of 1.2 x 10^24 FLOP,"
        " more than a third of base-b's 3.0 x 10^24 FLOP."
    ),
}
LINEAGE_LABELS: dict[str, str] = {
    "direct": "Incorporates a model the named source developed",
    "base": (
        "Incorporates a model trained on the outputs of a model the named source developed (the"
        " base case)"
    ),
    "derived": "Incorporates a model fine-tuned from a model the named source developed",
}
SETTING_LEGEND: tuple[str, ...] = (
    (
        "- `civilian`: in the information technology or procurement of a federal civilian"
        " executive branch agency."
    ),
    "- `dod-system`: in a system of the Department of Defense.",
    (
        "- `defense-services-contract`: used by a contractor in performing a Department of"
        " Defense services contract that is not for a procurement for a DoW system or a federal"
        " civilian national security system."
    ),
    (
        "- `civilian-nss`: in a national security system of a federal civilian executive branch"
        " agency."
    ),
    (
        "- `defense-sci`: in a sensitive compartmented information (SCI) system of the Department"
        " of Defense."
    ),
    "- `agency-it`: in a civilian agency IT setting.",
)
RECORDS_SIX = "six records"
RECORDS_DHS_ONLY = "DHS record only"


def build_product_x_report(tmp_path: Path) -> str:
    """product_x_report.md (tmp_path unused; the OUTPUTS signature)."""
    return px_outputs()["product_x_report.md"]


@cache
def report() -> str:
    """The report, built once per test session."""
    return px.product_x_report(PX)


def lines() -> list[str]:
    """The report's lines."""
    return report().split("\n")


def section(heading: str) -> list[str]:
    """The non-blank lines after heading up to the next heading of the same or higher level."""
    found = lines()
    start = found.index(heading) + 1
    level = len(heading) - len(heading.lstrip("#"))
    end = next(
        (
            i
            for i in range(start, len(found))
            if found[i].startswith("#") and len(found[i]) - len(found[i].lstrip("#")) <= level
        ),
        len(found),
    )
    return [line for line in found[start:end] if line]


def cells(line: str) -> list[str]:
    """A table row's cells."""
    return line.strip("| ").split(" | ")


def label(item: RuleResult) -> str:
    """A rule result's label, as RESULT prints it."""
    basis = unsettled_basis(item.base) if item.outcome == Outcome.UNSETTLED else None
    return outcome_text(item.outcome, item.reason, item.direction, basis)[0]


def bare(cell: str) -> str:
    """A table cell without its entry number."""
    return re.sub(r" \(U[0-9]+\)$", "", cell)


# ---- The tested runs, built here independently of the report -------------------------------------

SIX = {
    "base": "base",
    "direct": "direct",
    "derived": "derived",
    "listed-teacher": "listed_teacher",
    "clause-b-chain": "clause_b_chain",
}
DHS = {
    "base": px.dhs_base,
    "dhs-v1": px.dhs_v1,
    "dhs-v2": px.dhs_v2,
    "dhs-v5a": px.dhs_v5a,
    "dhs-v6": px.dhs_v6,
}
EU = {
    "base": px.eu_base_graph,
    "eu1": lambda setup: px.graph_of(px.eu1(setup)),
    "eu8": px.eu8,
    "eu10": px.eu10,
}


@cache
def run_result(run: str) -> SubjectResult:
    """The result of a run named as the report prints it, from the tested builders."""
    parts = run.split(", ")
    if parts[-1] == "EU rule":
        graph = EU[parts[0]](PX)
        return px.eu_run(PX, graph, px.model_facts_path(PX))[0]
    scenario, records, setting = parts
    if records == RECORDS_DHS_ONLY:
        assert setting == "agency-it"
        return px.assess(PX, derive(DHS[scenario](PX)))
    assert records == RECORDS_SIX
    return px.assess_all(PX, px.scenario_facts(PX, SIX[scenario], setting))


def rule_result(run: str, rule_id: str) -> RuleResult:
    """One rule's result in a tested run."""
    return px.rule(run_result(run), rule_id)


def run_name(scenario: str, records: str, setting: str) -> str:
    """A run as REPORT_RUN prints it."""
    return tpl.REPORT_RUN.format(scenario=scenario, records=records, setting=setting)


# ---- Headline and settings -----------------------------------------------------------------------

# What tests/test_product_x_regimes.py::test_headline_three_lineages_two_settings pins, as labels:
# per lineage, (REMOVE civilian, EXCLUDE civilian, SR dod-system, DP dod-system).
A, U, N = "APPLIES", "UNSETTLED", "DOES_NOT_APPLY (TEST_NOT_MET)"
PINNED = {"direct": (A, U, A, A), "base": (U, N, N, N), "derived": (A, U, U, U)}
COLUMNS = ((REMOVE, "civilian"), (EXCLUDE, "civilian"), (SR, "dod-system"), (DP, "dod-system"))


def test_headline_cells_equal_the_pinned_test() -> None:
    """The headline table: its header, the approved row labels and the pinned cells."""
    block = section(tpl.REPORT_HEADLINE_HEADING)
    assert cells(block[0]) == [
        tpl.REPORT_HEADLINE_FIRST_COLUMN,
        *(tpl.REPORT_HEADLINE_COLUMN.format(rule_id=r, setting=s) for r, s in COLUMNS),
    ]
    rows = [cells(line) for line in block[2:]]
    assert [row[0] for row in rows] == [LINEAGE_LABELS[k] for k in ("direct", "base", "derived")]
    assert {
        k: tuple(bare(c) for c in row[1:]) for k, row in zip(PINNED, rows, strict=True)
    } == PINNED


def test_table_cells_equal_their_runs() -> None:
    """Every headline and settings cell equals its tested run's result."""
    headline = section(tpl.REPORT_HEADLINE_HEADING)[2:]
    for lineage, line in zip(("direct", "base", "derived"), headline, strict=True):
        for (rule_id, setting), cell in zip(COLUMNS, cells(line)[1:], strict=True):
            run = run_name(lineage, RECORDS_SIX, setting)
            assert bare(cell) == label(rule_result(run, rule_id)), (run, rule_id)
    block = section(tpl.REPORT_SETTINGS_HEADING)
    settings = cells(block[0])[1:]
    assert settings == [
        "civilian",
        "dod-system",
        "defense-services-contract",
        "civilian-nss",
        "defense-sci",
    ]
    rows = [cells(line) for line in block[2:8]]
    for row in rows:
        rule_id = row[0].strip("[]")
        for setting, cell in zip(settings, row[1:], strict=True):
            run = run_name("base", RECORDS_SIX, setting)
            assert bare(cell) == label(rule_result(run, rule_id)), (run, rule_id)


def test_legend_matches_the_setting_files() -> None:
    """Each legend line equals its setting file's first line, rebuilt: the setting's name in
    backticks and the phrase after "facts for product-x " (or "product-x, "), without the
    decision reference."""
    pattern = re.compile(
        r"^# Synthetic example\. (?:Deployment|Contract)-setting facts for product-x"
        r",? (?P<text>.+) \([^()]*\)\.$"
    )
    rebuilt = []
    for name in (*SETTINGS, "agency-it"):
        first = (EXAMPLE / f"setting-{name}.yaml").read_text(encoding="utf-8").split("\n")[0]
        match = pattern.match(first)
        assert match, name
        rebuilt.append(f"- `{name}`: {match.group('text')}.")
    assert rebuilt == list(SETTING_LEGEND) == list(px.SETTING_LEGEND)
    block = section(tpl.REPORT_SETTINGS_HEADING)
    assert block[8:] == [
        *SETTING_LEGEND,
        tpl.REPORT_LEGEND_AGENCY_IT_NOTE,
        tpl.REPORT_BOUNDARY_NOTE,
    ]


SETTINGS = ("civilian", "dod-system", "defense-services-contract", "civilian-nss", "defense-sci")


def test_data_equals_the_approved_texts() -> None:
    """The variant descriptions, lineage labels and records terms in downstream.product_x equal
    the approved texts."""
    assert px.VARIANT_DESCRIPTIONS == VARIANT_DESCRIPTIONS
    assert px.LINEAGE_LABELS == LINEAGE_LABELS
    assert (px.RECORDS_SIX, px.RECORDS_DHS_ONLY) == (RECORDS_SIX, RECORDS_DHS_ONLY)


# ---- Disagreements -------------------------------------------------------------------------------


def entry_headings() -> list[str]:
    """The entry headings, in order."""
    return [line for line in lines() if line.startswith("### U")]


def test_entries_are_the_five_unsettled_cells_in_order() -> None:
    """One entry per UNSETTLED (run, rule) in a table, in order of first appearance."""
    six = RECORDS_SIX
    assert entry_headings() == [
        f"### U1: [{EXCLUDE}] in {run_name('direct', six, 'civilian')}",
        f"### U2: [{REMOVE}] in {run_name('base', six, 'civilian')}",
        f"### U3: [{EXCLUDE}] in {run_name('derived', six, 'civilian')}",
        f"### U4: [{SR}] in {run_name('derived', six, 'dod-system')}",
        f"### U5: [{DP}] in {run_name('derived', six, 'dod-system')}",
    ]


def test_every_u_number_has_one_entry_and_every_entry_is_used() -> None:
    """Every U number in a table has exactly one entry, and every entry is used."""
    text = report()
    used = {int(n) for n in re.findall(r"UNSETTLED \(U([0-9]+)\)", text)}
    numbered = [int(re.match(r"### U([0-9]+):", h).group(1)) for h in entry_headings()]
    assert numbered == list(range(1, len(numbered) + 1))
    assert set(numbered) == used


def test_entry_results_equal_their_runs() -> None:
    """Each entry's interpretation lines equal its run's interpretation results, in rule-file
    order (narrow, then broad)."""
    for heading in entry_headings():
        match = re.fullmatch(r"### U[0-9]+: \[([A-Z0-9-]+)\] in (.+)", heading)
        rule_id, run = match.groups()
        found = {i.interpretation_id: i for i in rule_result(run, rule_id).base.interpretations}
        expected = [
            f"- {name.capitalize()} interpretation:"
            f" {outcome_text(found[name].outcome, found[name].reason, found[name].direction)[0]}."
            for name in ("narrow", "broad")
        ]
        block = section(heading)
        assert block[:2] == expected, heading
        assert block[2] == tpl.REPORT_ENTRY_TABLE_HEADER


# ---- Variants ------------------------------------------------------------------------------------


def variant(variant_id: str) -> list[str]:
    """The lines under a variant's heading."""
    heading = tpl.REPORT_VARIANT_HEADING.format(
        variant_id=variant_id, description=VARIANT_DESCRIPTIONS[variant_id]
    )
    return section(heading)


VARIANT_ORDER = (
    "direct",
    "derived",
    "dhs-v1",
    "dhs-v2",
    "dhs-v5a",
    "dhs-v6",
    "listed-teacher",
    "clause-b-chain",
    "eu8",
    "eu10",
)


def test_ten_variants_in_order() -> None:
    """The ten variants print in the approved order, each with its approved description."""
    found = [line for line in lines() if line.startswith("### ") and not line.startswith("### U")]
    assert found == [
        tpl.REPORT_VARIANT_HEADING.format(variant_id=v, description=VARIANT_DESCRIPTIONS[v])
        for v in VARIANT_ORDER
    ]


VARIANT_BASES = {
    "direct": [
        run_name("base", RECORDS_SIX, "civilian"),
        run_name("base", RECORDS_SIX, "dod-system"),
    ],
    "derived": [
        run_name("base", RECORDS_SIX, "civilian"),
        run_name("base", RECORDS_SIX, "dod-system"),
    ],
    "dhs-v1": [run_name("base", RECORDS_DHS_ONLY, "agency-it")],
    "dhs-v2": [run_name("base", RECORDS_DHS_ONLY, "agency-it")],
    "dhs-v5a": [run_name("base", RECORDS_DHS_ONLY, "agency-it")],
    "dhs-v6": [run_name("base", RECORDS_DHS_ONLY, "agency-it")],
    "listed-teacher": [run_name("base", RECORDS_SIX, "dod-system")],
    "clause-b-chain": [run_name("base", RECORDS_SIX, "dod-system")],
    "eu8": [tpl.REPORT_RUN_EU.format(scenario="eu1")],
    "eu10": [tpl.REPORT_RUN_EU.format(scenario="eu1")],
}


def test_each_variant_has_the_base_of_its_own_run() -> None:
    """Each variant's base lines name the run its tests use, and in the report input each
    comparison's two runs share records and setting."""
    for variant_id, bases in VARIANT_BASES.items():
        printed = [line for line in variant(variant_id) if line.startswith("- Base: ")]
        assert printed == [tpl.REPORT_VARIANT_BASE.format(run=b) for b in bases], variant_id
    data = px.product_x_report_input(PX)
    runs = {run.run_id: run for run in data.runs}
    assert [v.variant_id for v in data.variants] == list(VARIANT_ORDER)
    for item in data.variants:
        for comparison in item.comparisons:
            base, other = runs[comparison.base], runs[comparison.variant]
            assert (base.records, base.setting) == (other.records, other.setting), item.variant_id


def variant_run(variant_id: str, base: str) -> str:
    """The variant's run: its id in place of the base's scenario."""
    scenario = base.split(", ")[0]
    return variant_id + base[len(scenario) :]


def interpretation_label(run: str, rule_id: str, name: str) -> str:
    """One interpretation's label in a tested run; name as printed (spaces)."""
    (found,) = [
        i
        for i in rule_result(run, rule_id).base.interpretations
        if i.interpretation_id == name.replace(" ", "_")
    ]
    return outcome_text(found.outcome, found.reason, found.direction)[0]


def test_variant_result_lines_equal_their_runs() -> None:
    """Every changed-rule and changed-interpretation line equals the results of its base run
    and its variant run."""
    checked = 0
    for variant_id in VARIANT_BASES:
        base = None
        for line in variant(variant_id):
            if line.startswith("- Base: "):
                base = line.removeprefix("- Base: ").removesuffix(".")
                continue
            rule_line = re.fullmatch(r"- \[([A-Z0-9-]+)\]: (.+) in the base; (.+) here\.", line)
            interp = re.fullmatch(
                r"- \[([A-Z0-9-]+)\], ([a-z ]+) interpretation: (.+) in the base; (.+) here\.", line
            )
            assert base is not None
            other = variant_run(variant_id, base)
            if rule_line:
                rule_id, was, now = rule_line.groups()
                assert (was, now) == (
                    label(rule_result(base, rule_id)),
                    label(rule_result(other, rule_id)),
                ), line
                checked += 1
            elif interp:
                rule_id, name, was, now = interp.groups()
                assert (was, now) == tuple(
                    interpretation_label(run, rule_id, name) for run in (base, other)
                ), line
                checked += 1
    assert checked > 0


def test_dhs_v1_and_v2_interpretation_lines() -> None:
    """dhs-v1 prints REMOVE's broad-interpretation line; dhs-v2 prints REMOVE's
    narrow-interpretation line and EXCLUDE's changed-rule line (AM, 11 December 2026)."""
    v1 = variant("dhs-v1")
    assert (
        f"- [{REMOVE}], broad interpretation: APPLIES in the base;"
        " CONDITIONAL (APPLIES_IF_CONFIRMED) here."
    ) in v1
    assert tpl.REPORT_VARIANT_NO_CHANGE not in v1
    v2 = variant("dhs-v2")
    assert f"- [{EXCLUDE}]: DOES_NOT_APPLY (TEST_NOT_MET) in the base; UNSETTLED here." in v2
    assert (
        f"- [{REMOVE}], narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET) in the base;"
        " INSUFFICIENT_FACTS here."
    ) in v2


def test_dhs_v6_prints_no_change() -> None:
    """dhs-v6 changes no fact a rule refers to: only the no-change line."""
    assert variant("dhs-v6") == [
        tpl.REPORT_VARIANT_BASE.format(run=run_name("base", RECORDS_DHS_ONLY, "agency-it")),
        tpl.REPORT_VARIANT_NO_CHANGE,
    ]


@pytest.mark.parametrize(
    ("variant_id", "rule_id", "fact", "base_state"),
    [
        ("eu10", EU_RULE, "model.developer_distinct_from_original_developer", "(TRUE, declared)"),
        (
            "dhs-v2",
            EXCLUDE,
            "dhs.software.is_third_party_implementation_of_named_source_model",
            "(FALSE, documented)",
        ),
    ],
)
def test_fact_changing_to_unknown_prints_both_states(
    variant_id: str, rule_id: str, fact: str, base_state: str
) -> None:
    """A fact that becomes UNKNOWN prints its base state and (UNKNOWN) here."""
    n = fact_numbers()[fact]
    pattern = (
        rf"- Changed fact for \[{rule_id}\]: F{n} .+: {re.escape(base_state)} in the base;"
        r" \(UNKNOWN\) here\."
    )
    assert [line for line in variant(variant_id) if re.fullmatch(pattern, line)], (variant_id, fact)


# ---- Model section, known regimes and the facts list ---------------------------------------------


def fact_numbers() -> dict[str, int]:
    """Fact id -> number, from the facts list."""
    found = {}
    for line in section(tpl.REPORT_FACTS_LIST_HEADING)[1:]:
        match = re.fullmatch(r"- F([0-9]+) .+: `([a-z0-9_.]+)`\.", line)
        assert match, line
        found[match.group(2)] = int(match.group(1))
    return found


def test_model_section_results_equal_their_runs() -> None:
    """The model section: the base and eu1 runs' RESULT lines equal their tested results; the
    eu1 description follows its run line; the unchanged line is last."""
    block = section(tpl.REPORT_MODEL_HEADING)
    rid = f"- [{EU_RULE}] "
    eu1 = block.index(tpl.REPORT_MODEL_EU1_RUN)
    assert block[0] == tpl.REPORT_MODEL_RUN
    assert block[1].startswith(rid + f"Result: {label(rule_result('base, EU rule', EU_RULE))}. ")
    assert block[eu1 + 1] == f"- {VARIANT_DESCRIPTIONS['eu1']}"
    assert block[eu1 + 2].startswith(
        rid + f"Result: {label(rule_result('eu1, EU rule', EU_RULE))}. "
    )
    assert block[-1] == tpl.REPORT_MODEL_UNCHANGED


def test_model_base_decisive_item_matches_the_eu_memo() -> None:
    """The base run's DECISIVE_ITEM names the EU rule's decisive fact with the report's F number
    and the same label and state as in product_x_eu_memo.md."""
    (decisive,) = rule_result("base, EU rule", EU_RULE).base.decisive_facts
    prefix = f"- [{EU_RULE}] Decisive fact (removing it would change the result): "
    memo = (SNAPSHOTS / "product_x_eu_memo.md").read_text(encoding="utf-8").split("\n")
    (memo_line,) = [line for line in memo if line.startswith(prefix)]
    block = section(tpl.REPORT_MODEL_HEADING)
    eu1 = block.index(tpl.REPORT_MODEL_EU1_RUN)
    (report_line,) = [line for line in block[:eu1] if line.startswith(prefix)]
    n = fact_numbers()[decisive]
    assert report_line.startswith(prefix + f"F{n} ")
    strip = lambda line: re.sub(r"^F[0-9]+ ", "", line.removeprefix(prefix))  # noqa: E731
    assert strip(report_line) == strip(memo_line)


def test_known_regimes_table_equals_the_data_file() -> None:
    """The known-regimes table equals render_table on data/known-regimes.yaml (DS6d2)."""
    known = load_known_regimes(REPO / "data" / "known-regimes.yaml", REPO / "sources")
    assert section(tpl.REPORT_KNOWN_REGIMES_HEADING) == render_table(known).rstrip("\n").split("\n")


def test_facts_list_lists_every_number_once() -> None:
    """Every F number used is in the facts list, in number order, and every listed number is
    used."""
    found = lines()
    start = found.index(tpl.REPORT_FACTS_LIST_HEADING)
    numbers = sorted(fact_numbers().values())
    assert numbers == list(range(1, len(numbers) + 1))
    assert section(tpl.REPORT_FACTS_LIST_HEADING)[0] == tpl.REPORT_FACTS_LIST_INTRO
    used = {int(n) for line in found[:start] for n in re.findall(r"\bF([0-9]+) ", line)}
    assert used == set(numbers)


# ---- Structure and source names ------------------------------------------------------------------

HEADINGS = (
    tpl.REPORT_HEADLINE_HEADING,
    tpl.REPORT_SETTINGS_HEADING,
    tpl.REPORT_DISAGREEMENTS_HEADING,
    tpl.REPORT_VARIANTS_HEADING,
    tpl.REPORT_MODEL_HEADING,
    tpl.REPORT_KNOWN_REGIMES_HEADING,
    tpl.REPORT_FACTS_LIST_HEADING,
)


def test_structure() -> None:
    """The opening lines, then the seven headings in order; every "###" heading is an entry or
    a variant; lines starting with a rule id appear only in the model section."""
    found = lines()
    assert [line for line in found[:7] if line] == [
        tpl.REPORT_TITLE.format(as_of="2026-11-30"),
        tpl.DISCLAIMER,
        tpl.REPORT_NO_AGGREGATION,
        tpl.REPORT_SCOPE,
    ]
    assert [line for line in found if line.startswith("## ")] == list(HEADINGS)
    assert [
        line
        for line in found
        if line.startswith("#") and not line.startswith(("# ", "## ", "### "))
    ] == []
    model = found.index(tpl.REPORT_MODEL_HEADING)
    known = found.index(tpl.REPORT_KNOWN_REGIMES_HEADING)
    prefixed = [i for i, line in enumerate(found) if re.match(r"- \[[A-Z][A-Z0-9-]+\] ", line)]
    assert prefixed and all(model < i < known for i in prefixed)


def f_runs(text: str) -> list[list[int]]:
    """The F numbers of each entry table, and of each rule's run of changed-fact lines."""
    runs: list[list[int]] = []
    previous = None
    for line in text.split("\n"):
        row = re.match(r"\| F([0-9]+) ", line)
        changed = re.match(r"- Changed fact for \[([A-Z0-9-]+)\]: F([0-9]+) ", line)
        if row:
            kind = "table"
            n = int(row.group(1))
        elif changed:
            kind = changed.group(1)
            n = int(changed.group(2))
        else:
            previous = None
            continue
        if kind != previous:
            runs.append([])
            previous = kind
        runs[-1].append(n)
    return runs


@pytest.mark.parametrize("build", [build_product_x_report, build_report_small])
def test_f_numbers_ascend_within_each_table_and_rule(build, tmp_path: Path) -> None:
    """Within each entry table, and within each rule's changed-fact lines in a variant, rows
    are in ascending F order (AM, 11 December 2026)."""
    runs = f_runs(build(tmp_path))
    assert runs
    assert [r for r in runs if r != sorted(r)] == []


def test_report_names_no_excluded_source() -> None:
    """The report snapshot names no excluded source."""
    text = (SNAPSHOTS / "product_x_report.md").read_text(encoding="utf-8").lower()
    assert [term for term in search_terms() if term.lower() in text] == []

"""The core report renderer (DS6d3): layout, numbering and fail-closed checks.

Every run here is synthetic: the TEST interpretations fixture pack (regime TEST,
example.org sources), subject TEST-SUBJ-001, settings s1 and s2. No name from
data/excluded-sources appears.
"""

from __future__ import annotations

import ast
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from test_no_source_names import search_terms

from core import templates as tpl
from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade
from core.render import RenderError
from core.report import (
    HeadlineColumn,
    HeadlineRow,
    ReportInput,
    ReportRun,
    Variant,
    VariantComparison,
    render_report,
)
from core.rules import RulePack, load_rule_pack

TESTS = Path(__file__).resolve().parent
SRC = TESTS.parent / "src" / "core"
SNAPSHOTS = TESTS / "snapshots"
PACK_DIR = TESTS / "fixtures" / "rules" / "interpretations" / "pack"
SOURCES = TESTS / "fixtures" / "rules" / "sources"
TODAY = date(2026, 11, 24)
AS_OF = date(2026, 6, 1)
SUBJECT = "TEST-SUBJ-001"
KIND = "model"
DIFFER = "TEST-INT-DIFFER-001"
THREE = "TEST-INT-THREE-001"
COND = "TEST-INT-COND-001"
AGREE = "TEST-INT-AGREE-001"
RECORDS = "all records"


def pack() -> RulePack:
    """The synthetic interpretations pack."""
    return load_rule_pack(PACK_DIR, SOURCES, TODAY)


def t(grade: str = "verified") -> Fact:
    """A TRUE fact."""
    return Fact(value=TriValue.TRUE, grade=EvidenceGrade(grade))


def f(grade: str = "verified") -> Fact:
    """A FALSE fact."""
    return Fact(value=TriValue.FALSE, grade=EvidenceGrade(grade))


UNKNOWN = Fact(value=TriValue.UNKNOWN, grade=None)

# Base facts: AGREE applies; ALLOPEN applies under both; COND narrow applies, broad
# conditional; DIFFER narrow not met, broad applies; OPEN narrow short of test.k13, broad
# applies; THREE narrow applies, broad not met, third short of test.t3.
BASE: dict[str, Fact] = {
    "test.g1": t(),
    "test.g2": t(),
    "test.a1": t(),
    "test.a2": t(),
    "test.c1": t(),
    "test.c2": t("suspected"),
    "test.d1": f(),
    "test.d2": t(),
    "test.d3": t(),
    **{f"test.k{i:02d}": t() for i in range(1, 13)},
    "test.p1": t(),
    "test.t1": t(),
    "test.t2": f(),
}


def changed(facts: dict[str, Fact], **values: Fact | None) -> dict[str, Fact]:
    """facts with each named fact (test.<name>) replaced, or left out when None."""
    out = dict(facts)
    for name, value in values.items():
        if value is None:
            out.pop(f"test.{name}", None)
        else:
            out[f"test.{name}"] = value
    return out


S2 = changed(BASE, d2=f(), d3=f())  # s2: DIFFER not met under both interpretations
ALT_S1 = changed(BASE, d1=t())  # alt: DIFFER applies under both
ALT_S2 = changed(S2, t1=f())  # alt under s2: THREE narrow not met too


def label_of(name: str) -> str:
    """The synthetic label of a test fact."""
    return f"Synthetic fact {name.removeprefix('test.')}"


ALL_FACTS = sorted({*BASE, "test.t3", "test.k13", "test.zz"})
LABELS = {name: label_of(name) for name in ALL_FACTS}
LEGEND = ("- `s1`: synthetic setting one.", "- `s2`: synthetic setting two.")
KNOWN_TABLE = "| Regime | Status |\n|---|---|\n| Synthetic regime | none found |\n"


def run(run_id: str, scenario: str, setting: str | None, facts: dict[str, Fact]) -> ReportRun:
    """A synthetic run; setting None makes an EU-form run (no records either)."""
    return ReportRun(
        run_id=run_id,
        scenario=scenario,
        records=None if setting is None else RECORDS,
        setting=setting,
        subject_id=SUBJECT,
        subject_kind=KIND,
        facts=facts,
    )


def runs() -> tuple[ReportRun, ...]:
    """Every synthetic run."""
    return (
        run("base-s1", "base", "s1", BASE),
        run("base-s2", "base", "s2", S2),
        run("alt-s1", "alt", "s1", ALT_S1),
        run("alt-s2", "alt", "s2", ALT_S2),
        run("flip-s1", "flip", "s1", changed(BASE, d1=t())),
        run("third-s1", "third", "s1", changed(BASE, t3=f())),
        run("unknown-s1", "unknown", "s1", changed(BASE, d2=UNKNOWN, d3=f())),
        run("unread-s1", "unread", "s1", changed(BASE, zz=t())),
        run("decisive-s1", "decisive", "s1", changed(BASE, d3=f())),
        run("model-base", "base", None, BASE),
        run("model-eu1", "eu1", None, changed(BASE, g1=f(), g2=f())),
    )


def variants() -> tuple[Variant, ...]:
    """The synthetic variants: a headline row, a flip, an interpretation change, an UNKNOWN
    change, an unread fact and a decisive-only change."""

    def one(variant_id: str, description: str, variant_run: str) -> Variant:
        return Variant(
            variant_id=variant_id,
            description=description,
            comparisons=(VariantComparison(base="base-s1", variant=variant_run),),
        )

    return (
        Variant(
            variant_id="alt",
            description="Synthetic: test.d1 recorded TRUE.",
            comparisons=(
                VariantComparison(base="base-s1", variant="alt-s1"),
                VariantComparison(base="base-s2", variant="alt-s2"),
            ),
            headline_row_label="Alt row",
        ),
        one("flip", "Synthetic: test.d1 recorded TRUE under s1.", "flip-s1"),
        one("third", "Synthetic: test.t3 recorded FALSE.", "third-s1"),
        one("unknown", "Synthetic: test.d2 UNKNOWN and test.d3 FALSE.", "unknown-s1"),
        one("unread", "Synthetic: a fact no rule reads is recorded.", "unread-s1"),
        one("decisive", "Synthetic: test.d3 recorded FALSE.", "decisive-s1"),
    )


def small_input(**changes: Any) -> ReportInput:
    """The synthetic report input, with any field replaced (validated again)."""
    fields: dict[str, Any] = {
        "as_of": AS_OF,
        "pack": pack(),
        "runs": runs(),
        "fact_labels": LABELS,
        "headline_columns": (
            HeadlineColumn(rule_id=DIFFER, setting="s1"),
            HeadlineColumn(rule_id=THREE, setting="s2"),
        ),
        "headline_rows": (
            HeadlineRow(label="Base row", runs={"s1": "base-s1", "s2": "base-s2"}),
            HeadlineRow(label="Alt row", runs={"s1": "alt-s1", "s2": "alt-s2"}),
        ),
        "settings_columns": (("s1", "base-s1"), ("s2", "base-s2")),
        "legend": LEGEND,
        "variants": variants(),
        "model_rule_id": AGREE,
        "model_base_run": "model-base",
        "model_eu1_run": "model-eu1",
        "eu1_description": "Synthetic: test.g1 and test.g2 recorded FALSE.",
        "known_regimes_table": KNOWN_TABLE,
    }
    fields.update(changes)
    return ReportInput(**fields)


def build_report_small(tmp_path: Path) -> str:
    """report_small.md (tmp_path unused; the OUTPUTS signature)."""
    return render_report(small_input())


def lines() -> list[str]:
    """The synthetic report's lines."""
    return build_report_small(Path()).split("\n")


def block_after(heading: str) -> list[str]:
    """The lines after heading up to the next heading of the same or higher level."""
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


# ---- Imports and templates ---------------------------------------------------------------------


def test_report_imports_nothing_from_downstream() -> None:
    """core/report.py imports nothing from downstream (read from the source)."""
    tree = ast.parse((SRC / "report.py").read_text(encoding="utf-8"))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules.append(node.module or "")
    assert modules
    assert [m for m in modules if m.split(".")[0] == "downstream"] == []


def test_state_templates_match_the_memo_forms() -> None:
    """Each REPORT_FACT_STATE_ template equals the parenthesised part of the memo's presented
    form (AM, 11 December 2026)."""
    assert tpl.PRESENTED_FACT_STATED == "F{n} {label} " + tpl.REPORT_FACT_STATE_KNOWN
    assert tpl.PRESENTED_FACT_UNKNOWN == "F{n} {label} " + tpl.REPORT_FACT_STATE_UNKNOWN
    assert tpl.PRESENTED_FACT_NOT_SUPPLIED == "F{n} {label} " + tpl.REPORT_FACT_STATE_NOT_SUPPLIED


# ---- Sections ------------------------------------------------------------------------------------

HEADINGS = (
    tpl.REPORT_HEADLINE_HEADING,
    tpl.REPORT_SETTINGS_HEADING,
    tpl.REPORT_DISAGREEMENTS_HEADING,
    tpl.REPORT_VARIANTS_HEADING,
    tpl.REPORT_MODEL_HEADING,
    tpl.REPORT_KNOWN_REGIMES_HEADING,
    tpl.REPORT_FACTS_LIST_HEADING,
)


def test_opening_lines() -> None:
    """Title, disclaimer, the no-aggregation line and the scope line, in that order."""
    assert [line for line in lines()[:7] if line] == [
        tpl.REPORT_TITLE.format(as_of="2026-06-01"),
        tpl.DISCLAIMER,
        tpl.REPORT_NO_AGGREGATION,
        tpl.REPORT_SCOPE,
    ]


def test_section_headings_in_order() -> None:
    """The seven "## " headings appear once each, in the order of the DS6d3 prompt."""
    assert [line for line in lines() if line.startswith("## ")] == list(HEADINGS)


def test_headline_table() -> None:
    """The headline table: Lineage, one column per (rule, setting); UNSETTLED cells numbered."""
    assert block_after(tpl.REPORT_HEADLINE_HEADING) == [
        f"| Lineage | [{DIFFER}] (s1) | [{THREE}] (s2) |",
        "|---|---|---|",
        "| Base row | UNSETTLED (U1) | UNSETTLED (U2) |",
        "| Alt row | APPLIES | UNSETTLED (U3) |",
    ]


def test_settings_table_legend_and_notes() -> None:
    """One row per assessed rule in (regime, rule_id) order, one column per setting; the
    legend, then the agency-it note and the boundary note. The (base-s1, DIFFER) cell reuses
    U1 from the headline."""
    block = block_after(tpl.REPORT_SETTINGS_HEADING)
    assert block[:2] == ["| Rule | s1 | s2 |", "|---|---|---|"]
    rows = block[2:8]
    assert [row.split(" | ")[0] for row in rows] == [
        "| [TEST-INT-AGREE-001]",
        "| [TEST-INT-ALLOPEN-001]",
        "| [TEST-INT-COND-001]",
        "| [TEST-INT-DIFFER-001]",
        "| [TEST-INT-OPEN-001]",
        "| [TEST-INT-THREE-001]",
    ]
    assert rows[3] == f"| [{DIFFER}] | UNSETTLED (U1) | DOES_NOT_APPLY (TEST_NOT_MET) |"
    assert rows[5].endswith("| UNSETTLED (U2) |")
    assert block[8:] == [*LEGEND, tpl.REPORT_LEGEND_AGENCY_IT_NOTE, tpl.REPORT_BOUNDARY_NOTE]


# ---- Disagreements -----------------------------------------------------------------------------


def entry_headings() -> list[str]:
    """The entry headings, in order."""
    return [line for line in lines() if line.startswith("### U")]


def test_every_u_number_has_one_entry_and_every_entry_is_used() -> None:
    """Entries are numbered U1, U2, ... in order of first appearance; every number used in a
    table has exactly one entry, and every entry is used."""
    text = "\n".join(lines())
    used = {int(n) for n in re.findall(r"UNSETTLED \(U([0-9]+)\)", text)}
    numbered = [int(re.match(r"### U([0-9]+):", h).group(1)) for h in entry_headings()]
    assert numbered == list(range(1, len(numbered) + 1))
    assert set(numbered) == used


def test_entry_layout() -> None:
    """U1: its heading names the run; one result line per interpretation in rule-file order;
    the table of decisive facts with their values."""
    assert entry_headings()[0] == f"### U1: [{DIFFER}] in base, all records, s1"
    assert block_after(entry_headings()[0]) == [
        "- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).",
        "- Broad interpretation: APPLIES.",
        tpl.REPORT_ENTRY_TABLE_HEADER,
        "|---|---|---|---|",
        "| F1 Synthetic fact d1 | (FALSE, verified) | yes |  |",
    ]


def test_three_interpretations_generate_the_header_and_list_the_missing_fact() -> None:
    """THREE has three interpretations: the header gains a third decisive column, built from
    the approved header's cells; the interpretation short of facts lists its missing fact."""
    block = block_after(entry_headings()[1])
    assert entry_headings()[1] == f"### U2: [{THREE}] in base, all records, s2"
    assert block[:3] == [
        "- Narrow interpretation: APPLIES.",
        "- Broad interpretation: DOES_NOT_APPLY (TEST_NOT_MET).",
        "- Third interpretation: INSUFFICIENT_FACTS.",
    ]
    assert block[3] == (
        "| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad"
        " interpretation | Decisive under the third interpretation |"
    )
    assert block[4] == "|---|---|---|---|---|"
    assert re.fullmatch(
        r"- Missing fact under the third interpretation: F[0-9]+ Synthetic fact t3\.", block[-1]
    )


# ---- Variants ------------------------------------------------------------------------------------


def variant_block(variant_id: str) -> list[str]:
    """The lines under a variant's heading."""
    heading = next(line for line in lines() if line.startswith(f"### {variant_id}: "))
    return block_after(heading)


def test_variants_intro() -> None:
    """The variants section opens with its intro line (amended, AM, 11 December 2026)."""
    assert block_after(tpl.REPORT_VARIANTS_HEADING)[0] == tpl.REPORT_VARIANTS_INTRO


def test_variant_flip_prints_the_changed_rule_and_its_changed_facts() -> None:
    """A flip: the changed-rule line, no interpretation lines, then each changed fact the rule
    refers to, with its state in the base and here."""
    assert variant_block("flip") == [
        "- Base: base, all records, s1.",
        f"- [{DIFFER}]: UNSETTLED in the base; APPLIES here.",
        f"- Changed fact for [{DIFFER}]: F1 Synthetic fact d1: (FALSE, verified) in the base;"
        " (TRUE, verified) here.",
    ]


def test_interpretation_only_change_prints_one_line_per_changed_interpretation() -> None:
    """THREE stays UNSETTLED, but its third interpretation's result changes: one
    interpretation line; a fact not supplied in the base prints as such."""
    block = variant_block("third")
    assert block[0] == "- Base: base, all records, s1."
    assert block[1] == (
        f"- [{THREE}], third interpretation: INSUFFICIENT_FACTS in the base;"
        " DOES_NOT_APPLY (TEST_NOT_MET) here."
    )
    assert re.fullmatch(
        rf"- Changed fact for \[{THREE}\]: F[0-9]+ Synthetic fact t3: \(not supplied\) in the"
        r" base; \(FALSE, verified\) here\.",
        block[2],
    )
    assert len(block) == 3


def test_a_fact_changing_to_unknown_prints_both_states() -> None:
    """test.d2 TRUE to UNKNOWN and test.d3 TRUE to FALSE: DIFFER's broad interpretation goes
    from APPLIES to INSUFFICIENT_FACTS while the rule stays UNSETTLED."""
    block = variant_block("unknown")
    assert block[1] == (
        f"- [{DIFFER}], broad interpretation: APPLIES in the base; INSUFFICIENT_FACTS here."
    )
    assert re.fullmatch(
        rf"- Changed fact for \[{DIFFER}\]: F[0-9]+ Synthetic fact d2: \(TRUE, verified\) in the"
        r" base; \(UNKNOWN\) here\.",
        block[2],
    )
    assert re.fullmatch(
        rf"- Changed fact for \[{DIFFER}\]: F[0-9]+ Synthetic fact d3: \(TRUE, verified\) in the"
        r" base; \(FALSE, verified\) here\.",
        block[3],
    )


@pytest.mark.parametrize("variant_id", ["unread", "decisive"])
def test_no_result_change_prints_the_no_change_line(variant_id: str) -> None:
    """A fact no rule reads, and a change that leaves every result (rule and interpretation)
    as it was, print only the no-change line."""
    assert variant_block(variant_id) == [
        "- Base: base, all records, s1.",
        tpl.REPORT_VARIANT_NO_CHANGE,
    ]


def test_headline_variant_names_its_row_for_each_setting() -> None:
    """A variant with a headline row: per comparison, the base, the headline-row line, then the
    changed facts of each changed rule; no changed-rule lines."""
    block = variant_block("alt")
    assert block[0] == "- Base: base, all records, s1."
    assert block[1] == '- Results: the headline row "Alt row".'
    assert block[2].startswith(f"- Changed fact for [{DIFFER}]: F1 Synthetic fact d1:")
    second = block.index("- Base: base, all records, s2.")
    assert block[second + 1] == '- Results: the headline row "Alt row".'
    assert not [line for line in block if re.match(r"- \[[A-Z0-9-]+\]", line)]


def test_variant_base_must_share_records_and_setting() -> None:
    """A comparison whose two runs differ in records or setting is refused."""
    bad = Variant(
        variant_id="bad",
        description="Synthetic.",
        comparisons=(VariantComparison(base="base-s1", variant="alt-s2"),),
    )
    with pytest.raises(ValidationError, match="same records and setting"):
        small_input(variants=(*variants(), bad))


# ---- Model section, known regimes and the facts list ---------------------------------------------


def test_model_section() -> None:
    """The model runs: the run line, then RESULT; the eu1 run line and its description; the
    unchanged line last. Both runs are settled, so no INTERPRETATION line prints. No fact of
    AGREE is decisive under both interpretations, so no DECISIVE_ITEM prints here; the Product X
    report covers it (tests/test_product_x_report.py)."""
    rid = f"- [{AGREE}] "
    assert block_after(tpl.REPORT_MODEL_HEADING) == [
        tpl.REPORT_MODEL_RUN,
        rid + f"Result: APPLIES. {tpl.SENTENCE_APPLIES}",
        tpl.REPORT_MODEL_EU1_RUN,
        "- Synthetic: test.g1 and test.g2 recorded FALSE.",
        rid + f"Result: DOES_NOT_APPLY (TEST_NOT_MET). {tpl.SENTENCE_TEST_NOT_MET}",
        tpl.REPORT_MODEL_UNCHANGED,
    ]


def test_unsettled_model_result_refused() -> None:
    """An UNSETTLED result in a model run raises RenderError: the reused RESULT sentence for
    UNSETTLED promises summaries and open points that the report does not print."""
    unsettled = run("model-eu1", "eu1", None, changed(BASE, g1=f()))
    others = tuple(r for r in runs() if r.run_id != "model-eu1")
    with pytest.raises(RenderError, match="UNSETTLED"):
        render_report(small_input(runs=(*others, unsettled)))


def test_known_regimes_table_printed_as_given() -> None:
    """The known-regimes table is printed exactly as supplied, under its heading."""
    assert block_after(tpl.REPORT_KNOWN_REGIMES_HEADING) == KNOWN_TABLE.rstrip("\n").split("\n")


def test_facts_list_lists_every_number_once_in_order() -> None:
    """Every F number used is in the facts list, in number order, with label and id only, and
    every listed number is used."""
    found = lines()
    start = found.index(tpl.REPORT_FACTS_LIST_HEADING)
    body = found[:start]
    listed = [line for line in found[start + 1 :] if line]
    assert listed[0] == tpl.REPORT_FACTS_LIST_INTRO
    numbers = [int(re.match(r"- F([0-9]+) ", line).group(1)) for line in listed[1:]]
    assert numbers == list(range(1, len(numbers) + 1))
    used = {int(n) for line in body for n in re.findall(r"\bF([0-9]+) ", line)}
    assert used == set(numbers)
    for line in listed[1:]:
        assert re.fullmatch(r"- F[0-9]+ Synthetic fact [a-z0-9]+: `test\.[a-z0-9]+`\.", line)


# ---- Structure and fail-closed checks ------------------------------------------------------------


def test_fixed_lines_carry_no_rule_id_prefix_outside_the_model_section() -> None:
    """Only the model section has lines that start with a rule id in square brackets."""
    found = lines()
    model = found.index(tpl.REPORT_MODEL_HEADING)
    known = found.index(tpl.REPORT_KNOWN_REGIMES_HEADING)
    prefixed = [i for i, line in enumerate(found) if re.match(r"- \[[A-Z][A-Z0-9-]+\] ", line)]
    assert prefixed
    assert all(model < i < known for i in prefixed)


def test_report_small_names_no_excluded_source() -> None:
    """The synthetic report snapshot names no excluded source."""
    text = (SNAPSHOTS / "report_small.md").read_text(encoding="utf-8").lower()
    assert [term for term in search_terms() if term.lower() in text] == []


def test_fact_without_label_refused() -> None:
    """A fact the report prints with no label raises RenderError; nothing is rendered."""
    labels = {k: v for k, v in LABELS.items() if k != "test.d1"}
    with pytest.raises(RenderError, match=r"test\.d1"):
        render_report(small_input(fact_labels=labels))


def test_pipe_in_a_table_cell_refused() -> None:
    """A label containing "|" would break a table: RenderError."""
    labels = {**LABELS, "test.d1": "Synthetic | fact"}
    with pytest.raises(RenderError, match=r"\|"):
        render_report(small_input(fact_labels=labels))


def test_duplicate_run_refused() -> None:
    """Two runs with the same id, or the same scenario, records and setting, are refused."""
    with pytest.raises(ValidationError, match="run"):
        small_input(runs=(*runs(), run("base-s1", "other", "s1", BASE)))
    with pytest.raises(ValidationError, match="run"):
        small_input(runs=(*runs(), run("copy", "base", "s1", BASE)))


def test_unknown_run_refused() -> None:
    """A reference to a run id that is not in runs is refused."""
    with pytest.raises(ValidationError, match="nope"):
        small_input(model_eu1_run="nope")

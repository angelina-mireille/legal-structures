"""The report renderer (DS6d3): one Markdown report laid out from labelled runs.

A run is one assessment: a scenario, its records and its setting (or the EU form, with
neither) and the facts supplied. The caller (downstream) supplies the runs, their labels,
the fact labels, the legend lines, the variant descriptions and the known-regimes table;
this module owns the layout and every fixed line, which are templates in core.templates.

- Each run is assessed here, with assess_subject on the pack and facts given, so a printed
  result is never paired with other facts (as D14). Tables use divergence_table rows (D17);
  variants use diff_subjects (D15, D16) against a base of the same records and setting.
- UNSETTLED cells are numbered U1, U2, ... in order of first appearance in the tables (the
  headline, then the settings table, row by row), one number per (run, rule). Facts are
  numbered F1, F2, ... the first time the report prints them; the facts list gives each
  number's label and identifier only.
- Nothing is aggregated across regimes or runs. Table markup (pipes and the separator row)
  carries no words and is built by _table.

Pure: no I/O, no logging, no clock, and inputs are never changed. Imports nothing from
downstream.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, model_validator

from core import templates as tpl
from core.diff import SubjectDiff, diff_subjects
from core.divergence import DivergenceRow, DivergenceTable, divergence_table
from core.evaluator import Fact, TriValue
from core.graph import PlainDate
from core.outcomes import (
    InterpretationOutcome,
    Outcome,
    QuestionKind,
    Reason,
    unsettled_basis,
)
from core.render import RenderError, outcome_text
from core.results import RuleResult, SubjectResult, assess_subject
from core.rules import Rule, RulePack

_DEFINITE = frozenset({Outcome.APPLIES, Outcome.DOES_NOT_APPLY, Outcome.CONDITIONAL})


class _Frozen(BaseModel):
    """Base for every report model: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)


# ---- Models ------------------------------------------------------------------------------------


class ReportRun(_Frozen):
    """One assessment: its labels and the facts supplied.

    records and setting are both given (REPORT_RUN) or both None (REPORT_RUN_EU).
    """

    run_id: str
    scenario: str
    records: str | None
    setting: str | None
    subject_id: str
    subject_kind: str
    facts: dict[str, Fact]

    @model_validator(mode="after")
    def _check(self) -> ReportRun:
        """records and setting both given or both None."""
        if (self.records is None) != (self.setting is None):
            raise ValueError(
                f"run {self.run_id}: records and setting must both be given or both None"
            )
        return self


class HeadlineColumn(_Frozen):
    """A headline column: one rule under one setting."""

    rule_id: str
    setting: str


class HeadlineRow(_Frozen):
    """A headline row: its label and its run under each setting."""

    label: str
    runs: dict[str, str]


class VariantComparison(_Frozen):
    """One diff: the variant run against its base run."""

    base: str
    variant: str


class Variant(_Frozen):
    """A variant: its id, description and comparisons. A variant with a headline row prints
    REPORT_VARIANT_HEADLINE_ROW in place of the changed-rule and interpretation lines."""

    variant_id: str
    description: str
    comparisons: tuple[VariantComparison, ...]
    headline_row_label: str | None = None


class ReportInput(_Frozen):
    """Everything the report prints, as runs and supplied words."""

    as_of: PlainDate
    pack: RulePack
    runs: tuple[ReportRun, ...]
    fact_labels: dict[str, str]
    headline_columns: tuple[HeadlineColumn, ...]
    headline_rows: tuple[HeadlineRow, ...]
    settings_columns: tuple[tuple[str, str], ...]
    legend: tuple[str, ...]
    variants: tuple[Variant, ...]
    model_rule_id: str
    model_base_run: str
    model_eu1_run: str
    eu1_description: str
    known_regimes_table: str

    @model_validator(mode="after")
    def _check(self) -> ReportInput:
        """Run ids and run labels unique; every reference names a run; each comparison's runs
        share records and setting."""
        by_id: dict[str, ReportRun] = {}
        labels: set[tuple[str, str | None, str | None]] = set()
        for run in self.runs:
            if run.run_id in by_id:
                raise ValueError(f"run id {run.run_id} is used twice")
            label = (run.scenario, run.records, run.setting)
            if label in labels:
                raise ValueError(f"run {run.run_id}: another run has the same label {label}")
            by_id[run.run_id] = run
            labels.add(label)
        refs = [run_id for row in self.headline_rows for run_id in row.runs.values()]
        refs += [run_id for _, run_id in self.settings_columns]
        refs += [self.model_base_run, self.model_eu1_run]
        for variant in self.variants:
            for item in variant.comparisons:
                refs += [item.base, item.variant]
        missing = sorted({r for r in refs if r not in by_id})
        if missing:
            raise ValueError(f"no run with id {', '.join(missing)}")
        for variant in self.variants:
            for item in variant.comparisons:
                base, other = by_id[item.base], by_id[item.variant]
                if (base.records, base.setting) != (other.records, other.setting):
                    raise ValueError(
                        f"variant {variant.variant_id}: {item.variant} and its base {item.base}"
                        " must have the same records and setting"
                    )
        for row in self.headline_rows:
            if set(row.runs) != {c.setting for c in self.headline_columns}:
                raise ValueError(f"headline row {row.label!r} must name a run for each setting")
        return self


# ---- Small helpers ------------------------------------------------------------------------------


def _name(interpretation_id: str) -> str:
    """An interpretation id as printed ({name}): underscores as spaces."""
    return interpretation_id.replace("_", " ")


def _capitalised(name: str) -> str:
    """name with its first character in upper case ({Name})."""
    return name[:1].upper() + name[1:]


def _label(item: RuleResult) -> str:
    """A rule result's label, as RESULT prints it."""
    basis = unsettled_basis(item.base) if item.outcome == Outcome.UNSETTLED else None
    return outcome_text(item.outcome, item.reason, item.direction, basis)[0]


def _interpretation_label(item: InterpretationOutcome) -> str:
    """An interpretation's label, as INTERPRETATION prints it."""
    return outcome_text(item.outcome, item.reason, item.direction)[0]


def _state(facts: Mapping[str, Fact], name: str) -> str:
    """A fact's state in one run: known, UNKNOWN or not supplied."""
    item = facts.get(name)
    if item is None:
        return tpl.REPORT_FACT_STATE_NOT_SUPPLIED
    if item.value is TriValue.UNKNOWN or item.grade is None:
        return tpl.REPORT_FACT_STATE_UNKNOWN
    return tpl.REPORT_FACT_STATE_KNOWN.format(value=item.value.name, grade=item.grade.value)


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    """A Markdown table; a cell containing "|" raises RenderError."""
    for cell in [*header, *(c for row in rows for c in row)]:
        if "|" in cell:
            raise RenderError(f"a table cell contains '|': {cell!r}; nothing was rendered")
    line = lambda cells: "| " + " | ".join(cells) + " |"  # noqa: E731
    return [line(header), "|" + "---|" * len(header), *(line(row) for row in rows)]


def _header_cells(names: list[str]) -> list[str]:
    """The entry table's header cells, built from REPORT_ENTRY_TABLE_HEADER: its first two
    cells, then its decisive cell with each interpretation's name in place of "narrow"."""
    cells = tpl.REPORT_ENTRY_TABLE_HEADER.strip("| ").split(" | ")
    pattern = cells[2].replace(" narrow ", " {name} ")
    if cells[3] != pattern.format(name="broad"):
        raise RenderError("REPORT_ENTRY_TABLE_HEADER does not have the expected form")
    return [*cells[:2], *(pattern.format(name=n) for n in names)]


def _finish(blocks: list[list[str]]) -> str:
    """Blocks joined by one blank line, with exactly one trailing newline."""
    text = "\n\n".join("\n".join(block) for block in blocks if block) + "\n"
    if "\r" in text:
        raise RenderError("output would contain a carriage return")
    return text


# ---- The report --------------------------------------------------------------------------------


@dataclass
class _Report:
    """One rendering: the runs assessed, the U and F numbers given so far."""

    data: ReportInput
    rules: dict[str, Rule] = field(default_factory=dict)
    runs: dict[str, ReportRun] = field(default_factory=dict)
    results: dict[str, SubjectResult] = field(default_factory=dict)
    tables: dict[str, DivergenceTable] = field(default_factory=dict)
    entries: dict[tuple[str, str], int] = field(default_factory=dict)
    facts: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.rules = {rule.id: rule for rule in self.data.pack.rules}
        for run in self.data.runs:
            self.runs[run.run_id] = run
            result = assess_subject(
                run.subject_id, run.subject_kind, self.data.pack, run.facts, as_of=self.data.as_of
            )
            self.results[run.run_id] = result
            self.tables[run.run_id] = divergence_table(result, self.data.pack)

    # -- labels and numbers --

    def run_label(self, run_id: str) -> str:
        """The run as REPORT_RUN or REPORT_RUN_EU prints it."""
        run = self.runs[run_id]
        if run.records is None:
            return tpl.REPORT_RUN_EU.format(scenario=run.scenario)
        return tpl.REPORT_RUN.format(
            scenario=run.scenario, records=run.records, setting=run.setting
        )

    def number(self, name: str) -> int:
        """The fact's report-wide number, given the first time it is printed."""
        if name not in self.data.fact_labels:
            raise RenderError(f"no label for fact {name}; nothing was rendered")
        return self.facts.setdefault(name, len(self.facts) + 1)

    def fact(self, name: str) -> str:
        """The fact as "F{n} {label}"."""
        n = self.number(name)
        return f"{tpl.FACT_NUMBER.format(n=n)} {self.data.fact_labels[name]}"

    def presented(self, name: str, facts: Mapping[str, Fact]) -> str:
        """The fact in the memo's presented form, with its value in one run."""
        n = self.number(name)
        label = self.data.fact_labels[name]
        item = facts.get(name)
        if item is None:
            return tpl.PRESENTED_FACT_NOT_SUPPLIED.format(n=n, label=label)
        if item.value is TriValue.UNKNOWN or item.grade is None:
            return tpl.PRESENTED_FACT_UNKNOWN.format(n=n, label=label)
        return tpl.PRESENTED_FACT_STATED.format(
            n=n, label=label, value=item.value.name, grade=item.grade.value
        )

    def row(self, run_id: str, rule_id: str) -> DivergenceRow:
        """One rule's divergence row in one run."""
        for found in self.tables[run_id].rows:
            if found.rule_id == rule_id:
                return found
        raise RenderError(f"rule {rule_id} was not assessed in run {run_id}")

    def rule_result(self, run_id: str, rule_id: str) -> RuleResult:
        """One rule's result in one run."""
        for regime in self.results[run_id].regimes:
            for item in regime.rules:
                if item.rule_id == rule_id:
                    return item
        raise RenderError(f"rule {rule_id} was not assessed in run {run_id}")

    def cell(self, run_id: str, rule_id: str) -> str:
        """A table cell: the result label, or REPORT_CELL_UNSETTLED with its entry number."""
        item = self.rule_result(run_id, rule_id)
        if item.outcome != Outcome.UNSETTLED:
            return _label(item)
        n = self.entries.setdefault((run_id, rule_id), len(self.entries) + 1)
        return tpl.REPORT_CELL_UNSETTLED.format(n=n)

    # -- sections --

    def headline(self) -> list[list[str]]:
        """The headline table."""
        data = self.data
        header = [tpl.REPORT_HEADLINE_FIRST_COLUMN] + [
            tpl.REPORT_HEADLINE_COLUMN.format(rule_id=c.rule_id, setting=c.setting)
            for c in data.headline_columns
        ]
        rows = [
            [row.label, *(self.cell(row.runs[c.setting], c.rule_id) for c in data.headline_columns)]
            for row in data.headline_rows
        ]
        return [[tpl.REPORT_HEADLINE_HEADING], _table(header, rows)]

    def settings(self) -> list[list[str]]:
        """The settings table, the legend and its two notes."""
        columns = self.data.settings_columns
        rule_ids = [r.rule_id for r in self.tables[columns[0][1]].rows]
        for _, run_id in columns:
            if [r.rule_id for r in self.tables[run_id].rows] != rule_ids:
                raise RenderError(f"run {run_id} did not assess the same rules as the others")
        header = [tpl.REPORT_SETTINGS_FIRST_COLUMN, *(setting for setting, _ in columns)]
        rows = [
            [tpl.ID_REF.format(id=rule_id), *(self.cell(run_id, rule_id) for _, run_id in columns)]
            for rule_id in rule_ids
        ]
        return [
            [tpl.REPORT_SETTINGS_HEADING],
            _table(header, rows),
            list(self.data.legend),
            [tpl.REPORT_LEGEND_AGENCY_IT_NOTE],
            [tpl.REPORT_BOUNDARY_NOTE],
        ]

    def entry(self, n: int, run_id: str, rule_id: str) -> list[list[str]]:
        """One disagreement: results, the side-by-side table and missing facts."""
        rule = self.rules[rule_id]
        row = self.row(run_id, rule_id)
        readings = {r.interpretation_id: r for r in row.readings}
        order = [i.id for i in rule.interpretations or ()]
        outcomes = {
            i.interpretation_id: i for i in self.rule_result(run_id, rule_id).base.interpretations
        }
        results = [
            tpl.REPORT_ENTRY_RESULT.format(
                Name=_capitalised(_name(i)), label=_interpretation_label(outcomes[i])
            )
            for i in order
        ]
        names = [_name(i) for i in order]
        header = (
            tpl.REPORT_ENTRY_TABLE_HEADER.strip("| ").split(" | ")
            if names == ["narrow", "broad"]
            else _header_cells(names)
        )
        facts = self.runs[run_id].facts
        decisive = sorted({f for r in row.readings for f in r.decisive_facts})
        for name in decisive:  # numbers given in fact-id order, as before; rows in F order
            self.number(name)
        decisive.sort(key=self.number)
        rows = [
            [
                self.fact(name),
                _state(facts, name),
                *(
                    tpl.REPORT_ENTRY_DECISIVE_MARK if name in readings[i].decisive_facts else ""
                    for i in order
                ),
            ]
            for name in decisive
        ]
        table = _table(header, rows)
        if names == ["narrow", "broad"] and table[0] != tpl.REPORT_ENTRY_TABLE_HEADER:
            raise RenderError("the entry table header does not match REPORT_ENTRY_TABLE_HEADER")
        missing: list[str] = []
        for i in order:
            outcome = outcomes[i]
            if outcome.outcome != Outcome.INSUFFICIENT_FACTS:
                continue
            for question in outcome.questions:
                if question.kind != QuestionKind.MISSING:
                    raise RenderError(
                        f"{rule_id} in run {run_id}: the report prints missing facts only;"
                        f" {question.fact} needs stronger evidence"
                    )
                missing.append(
                    tpl.REPORT_ENTRY_MISSING.format(
                        name=_name(i),
                        n=self.number(question.fact),
                        label=self.data.fact_labels[question.fact],
                    )
                )
        heading = tpl.REPORT_ENTRY_HEADING.format(n=n, rule_id=rule_id, run=self.run_label(run_id))
        return [[heading], results, table, missing]

    def disagreements(self) -> list[list[str]]:
        """Every UNSETTLED (run, rule) shown in a table, in number order."""
        blocks = [[tpl.REPORT_DISAGREEMENTS_HEADING], [tpl.REPORT_DISAGREEMENTS_INTRO]]
        for (run_id, rule_id), n in sorted(self.entries.items(), key=lambda kv: kv[1]):
            blocks += self.entry(n, run_id, rule_id)
        return blocks

    def changes(
        self, diff: SubjectDiff, base: ReportRun, other: ReportRun, rule_lines: bool
    ) -> list[str]:
        """The lines for one comparison: per changed rule, in (regime, rule id) order, its
        changed-rule or interpretation lines (when rule_lines) and its changed facts."""
        if diff.entered_effect or diff.left_effect:
            raise RenderError("a variant's runs must assess the same rules")
        before = {r.rule_id: r for regime in diff.before.regimes for r in regime.rules}
        after = {r.rule_id: r for regime in diff.after.regimes for r in regime.rules}
        flips = {c.rule_id for c in diff.flips}
        changes = sorted(
            [*diff.flips, *diff.detail_changes],
            key=lambda c: (self.rules[c.rule_id].regime, c.rule_id),
        )
        lines: list[str] = []
        for change in changes:
            rule_id = change.rule_id
            old, new = before[rule_id], after[rule_id]
            if rule_id in flips:
                head = [
                    tpl.REPORT_VARIANT_CHANGED_RULE.format(
                        rule_id=rule_id, base_label=_label(old), variant_label=_label(new)
                    )
                ]
            else:
                was = {i.interpretation_id: i for i in old.base.interpretations}
                now = {i.interpretation_id: i for i in new.base.interpretations}
                head = [
                    tpl.REPORT_VARIANT_CHANGED_INTERPRETATION.format(
                        rule_id=rule_id,
                        name=_name(i.id),
                        base_label=_interpretation_label(was[i.id]),
                        variant_label=_interpretation_label(now[i.id]),
                    )
                    for i in self.rules[rule_id].interpretations or ()
                    if _key(was[i.id]) != _key(now[i.id])
                ]
                if not head:
                    continue  # decisive facts or other details alone: nothing printed
            if rule_lines:
                lines += head
            changed = [item.fact for item in change.changed_facts]
            for name in changed:  # numbers given in the diff's order, as before; lines in F order
                self.number(name)
            lines += [
                tpl.REPORT_VARIANT_CHANGED_FACT.format(
                    rule_id=rule_id,
                    n=self.number(name),
                    label=self.data.fact_labels[name],
                    base_state=_state(base.facts, name),
                    variant_state=_state(other.facts, name),
                )
                for name in sorted(changed, key=self.number)
            ]
        return lines

    def variant(self, variant: Variant) -> list[list[str]]:
        """One variant: its heading, then for each comparison its base and its changes."""
        lines: list[str] = []
        for item in variant.comparisons:
            base, other = self.runs[item.base], self.runs[item.variant]
            diff = diff_subjects(
                base.subject_id,
                base.subject_kind,
                self.data.pack,
                base.facts,
                other.facts,
                as_of_before=self.data.as_of,
                as_of_after=self.data.as_of,
            )
            lines.append(tpl.REPORT_VARIANT_BASE.format(run=self.run_label(item.base)))
            changed = self.changes(diff, base, other, variant.headline_row_label is None)
            if variant.headline_row_label is not None:
                lines.append(
                    tpl.REPORT_VARIANT_HEADLINE_ROW.format(row_label=variant.headline_row_label)
                )
            lines += changed or [tpl.REPORT_VARIANT_NO_CHANGE]
        heading = tpl.REPORT_VARIANT_HEADING.format(
            variant_id=variant.variant_id, description=variant.description
        )
        return [[heading], lines]

    def variants(self) -> list[list[str]]:
        """The variants section."""
        blocks = [[tpl.REPORT_VARIANTS_HEADING], [tpl.REPORT_VARIANTS_INTRO]]
        for variant in self.data.variants:
            blocks += self.variant(variant)
        return blocks

    def model_lines(self, run_id: str) -> list[str]:
        """The model rule's settled result in one run, with the memo's lines: RESULT, then
        DECISIVE_ITEM per decisive fact in the presented form. An UNSETTLED result raises
        RenderError: RESULT's UNSETTLED sentence promises each interpretation's summary and open
        points, which the report does not print."""
        rule = self.rules[self.data.model_rule_id]
        item = self.rule_result(run_id, rule.id)
        if item.outcome == Outcome.UNSETTLED:
            raise RenderError(
                f"{rule.id} is UNSETTLED in run {run_id}; the model section prints settled"
                " results only; nothing was rendered"
            )
        label, sentence = outcome_text(item.outcome, item.reason, item.direction)
        exempted = tpl.LIST_SEPARATOR.join(
            tpl.ID_REF.format(id=i) for i in sorted(item.exempted_by)
        )
        sentence = sentence.format(binding_id=rule.binding or "", exempted_by=exempted)
        lines = [tpl.RESULT.format(id=rule.id, label=label, sentence=sentence)]
        if item.outcome in _DEFINITE and item.reason != Reason.EXEMPT:
            facts = self.runs[run_id].facts
            lines += [
                tpl.DECISIVE_ITEM.format(id=rule.id, fact=self.presented(name, facts))
                for name in item.base.decisive_facts
            ]
        return lines

    def model(self) -> list[list[str]]:
        """The model subject: the base run, the eu1 run and its description, the unchanged line."""
        data = self.data
        lines = [tpl.REPORT_MODEL_RUN, *self.model_lines(data.model_base_run)]
        lines += [tpl.REPORT_MODEL_EU1_RUN, f"- {data.eu1_description}"]
        lines += [*self.model_lines(data.model_eu1_run), tpl.REPORT_MODEL_UNCHANGED]
        return [[tpl.REPORT_MODEL_HEADING], lines]

    def known_regimes(self) -> list[list[str]]:
        """The known-regimes table, printed as given."""
        return [
            [tpl.REPORT_KNOWN_REGIMES_HEADING],
            self.data.known_regimes_table.rstrip("\n").split("\n"),
        ]

    def facts_list(self) -> list[list[str]]:
        """One line per fact number: label and identifier only."""
        lines = [
            tpl.REPORT_FACTS_LIST_LINE.format(n=n, label=self.data.fact_labels[name], fact=name)
            for name, n in self.facts.items()
        ]
        return [[tpl.REPORT_FACTS_LIST_HEADING], [tpl.REPORT_FACTS_LIST_INTRO], lines]


def _key(item: InterpretationOutcome) -> tuple:
    """An interpretation's result: (outcome, reason, direction)."""
    return (item.outcome, item.reason, item.direction)


def render_report(data: ReportInput) -> str:
    """The report in Markdown (DS6d3). Sections are built in printing order, so U and F numbers
    follow first appearance."""
    report = _Report(data)
    blocks: list[list[str]] = [
        [tpl.REPORT_TITLE.format(as_of=data.as_of.isoformat())],
        [tpl.DISCLAIMER],
        [tpl.REPORT_NO_AGGREGATION],
        [tpl.REPORT_SCOPE],
    ]
    blocks += report.headline()
    blocks += report.settings()
    blocks += report.disagreements()
    blocks += report.variants()
    blocks += report.model()
    blocks += report.known_regimes()
    blocks += report.facts_list()
    return _finish(blocks)

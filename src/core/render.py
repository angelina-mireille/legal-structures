"""Renderers: the counsel memo in Markdown and JSON envelopes (C6, D19-D25).

- render_memo: the memo for one SubjectResult, built only from core.templates plus rule
  and fact data (D21, D22). Every statement line starts with "- [<rule id>] "; each rule
  section prints its lines in up to nine groups, each under a heading (DS6c3). Counsel flags
  that two or more printed rules of a regime carry print once, after the regime's rule
  sections (DS6d1).
- render_result_json: the SubjectResult with the facts and the pack's rules (D25).
- render_json: a SubjectDiff or DivergenceTable in the same envelope (D25).

Before rendering a SubjectResult, the result is re-run from the pack and facts given
(D20): a memo never shows facts that did not produce its result.

Pure: no I/O, no logging, no clock, and inputs are never changed.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from core import templates as tpl
from core.diff import SubjectDiff
from core.divergence import DivergenceTable
from core.evaluator import Fact, RuleEvaluation, TriValue
from core.outcomes import (
    Direction,
    InterpretationOutcome,
    Outcome,
    Question,
    QuestionKind,
    Reason,
    RuleOutcome,
    UnsettledBasis,
    unsettled_basis,
)
from core.presentation import (
    CounselFlagNote,
    FactGapNote,
    FactPresentation,
    LegalGapNote,
    MatchBasisNote,
    Note,
    PathLink,
    PathNote,
    Presentation,
    RestsOnNote,
    RouteReport,
)
from core.results import (
    ClockNote,
    ClockStatus,
    ExemptionResult,
    ResultError,
    RuleResult,
    SubjectResult,
    assess_subject,
)
from core.rules import Interpretation, Rule, RulePack

# One version for every envelope. Bump the minor version when the JSON gains, loses or
# renames a key at the envelope level or in rules_in_pack (DS6c1).
FORMAT_VERSION: Final[str] = "0.2"

_OUTCOME_TEXT: Final[dict[tuple[Outcome, Reason | None, Direction | None], tuple[str, str]]] = {
    (Outcome.APPLIES, None, None): (tpl.LABEL_APPLIES, tpl.SENTENCE_APPLIES),
    (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET, None): (
        tpl.LABEL_TEST_NOT_MET,
        tpl.SENTENCE_TEST_NOT_MET,
    ),
    (Outcome.DOES_NOT_APPLY, Reason.NOT_BOUND, None): (tpl.LABEL_NOT_BOUND, tpl.SENTENCE_NOT_BOUND),
    (Outcome.DOES_NOT_APPLY, Reason.EXEMPT, None): (tpl.LABEL_EXEMPT, tpl.SENTENCE_EXEMPT),
    (Outcome.CONDITIONAL, None, Direction.APPLIES_IF_CONFIRMED): (
        tpl.LABEL_APPLIES_IF_CONFIRMED,
        tpl.SENTENCE_APPLIES_IF_CONFIRMED,
    ),
    (Outcome.CONDITIONAL, None, Direction.DOES_NOT_APPLY_IF_CONFIRMED): (
        tpl.LABEL_DOES_NOT_APPLY_IF_CONFIRMED,
        tpl.SENTENCE_DOES_NOT_APPLY_IF_CONFIRMED,
    ),
    (Outcome.INSUFFICIENT_FACTS, None, None): (
        tpl.LABEL_INSUFFICIENT_FACTS,
        tpl.SENTENCE_INSUFFICIENT_FACTS,
    ),
}

_UNSETTLED_SENTENCE: Final[dict[UnsettledBasis, str]] = {
    UnsettledBasis.DECIDED_DIFFER: tpl.SENTENCE_UNSETTLED_DECIDED_DIFFER,
    UnsettledBasis.PARTLY_OPEN: tpl.SENTENCE_UNSETTLED_PARTLY_OPEN,
    UnsettledBasis.ALL_OPEN: tpl.SENTENCE_UNSETTLED_ALL_OPEN,
}

_UNRESOLVED_LABEL: Final[dict[Outcome, str]] = {
    Outcome.APPLIES: tpl.EXEMPTION_D6A_LABEL,
    Outcome.CONDITIONAL: tpl.EXEMPTION_LABEL_CONDITIONAL,
    Outcome.INSUFFICIENT_FACTS: tpl.LABEL_INSUFFICIENT_FACTS,
    Outcome.UNSETTLED: tpl.LABEL_UNSETTLED,
}

_DEFINITE: Final[frozenset[Outcome]] = frozenset(
    {Outcome.APPLIES, Outcome.DOES_NOT_APPLY, Outcome.CONDITIONAL}
)


class RenderError(Exception):
    """Raised when a result cannot be rendered faithfully (mismatch or unknown combination)."""


# ---- Small formatting helpers ------------------------------------------------------------


def outcome_text(
    outcome: Outcome,
    reason: Reason | None,
    direction: Direction | None,
    basis: UnsettledBasis | None = None,
) -> tuple[str, str]:
    """(label, sentence template) for a valid final combination (D22).

    UNSETTLED needs its unsettled_basis class, which picks the sentence (DS6b); any other
    outcome takes no class. A missing or unexpected class raises RenderError, so no
    UNSETTLED sentence can be printed without a basis.
    """
    if outcome == Outcome.UNSETTLED:
        if basis is None or reason is not None or direction is not None:
            raise RenderError(
                f"UNSETTLED needs an unsettled_basis class and no reason or direction;"
                f" got reason {reason}, direction {direction}, basis {basis}"
            )
        return tpl.LABEL_UNSETTLED, _UNSETTLED_SENTENCE[basis]
    if basis is not None:
        raise RenderError(f"an unsettled_basis class is only for UNSETTLED, not {outcome}")
    try:
        return _OUTCOME_TEXT[(outcome, reason, direction)]
    except KeyError:
        raise RenderError(
            f"no template for outcome {outcome}, reason {reason}, direction {direction}"
        ) from None


def _result_text(
    outcome: Outcome, reason: Reason | None, direction: Direction | None, base: RuleOutcome
) -> tuple[str, str]:
    """outcome_text, with the unsettled_basis class of base when the outcome is UNSETTLED."""
    basis = unsettled_basis(base) if outcome == Outcome.UNSETTLED else None
    return outcome_text(outcome, reason, direction, basis)


def _name(interpretation_id: str) -> str:
    """An interpretation id as printed: each underscore replaced by a space ({name})."""
    return interpretation_id.replace("_", " ")


def _capitalised(name: str) -> str:
    """name with its first character in upper case ({Name})."""
    return name[:1].upper() + name[1:]


def _with_full_stop(line: str) -> str:
    """line ending in a full stop: one is added only if it does not end with one (W8)."""
    return line if line.endswith(".") else line + "."


def _ids(ids: Iterable[str]) -> str:
    """Rule ids in square brackets, sorted, comma-separated."""
    return tpl.LIST_SEPARATOR.join(tpl.ID_REF.format(id=i) for i in sorted(ids))


def _and_list(items: list[str]) -> str:
    """Items joined by LIST_SEPARATOR, with AND_SEPARATOR before the last (no serial comma)."""
    if len(items) < 2:
        return "".join(items)
    return tpl.LIST_SEPARATOR.join(items[:-1]) + tpl.AND_SEPARATOR + items[-1]


def _presented(name: str, presentation: Presentation) -> FactPresentation:
    """The fact's presentation; a fact without one is refused (no fallback to the id)."""
    found = presentation.fact_presentations.get(name)
    if found is None:
        raise RenderError(f"the presentation has no entry for fact {name}; nothing was rendered")
    return found


def _fact_text(name: str, facts: Mapping[str, Fact]) -> str:
    """Without a presentation, one fact as "<name> (<VALUE>, <grade>)", "(UNKNOWN)" or "(not
    supplied)" (D21)."""
    item = facts.get(name)
    if item is None:
        return tpl.FACT_NOT_SUPPLIED.format(name=name)
    if item.value is TriValue.UNKNOWN or item.grade is None:
        return tpl.FACT_UNKNOWN.format(name=name)
    return tpl.FACT_STATED.format(name=name, value=item.value.name, grade=item.grade.value)


# The stated, unknown and not-supplied forms of a presented fact: in the body, and in the
# facts list.
_BODY_FORMS: Final[tuple[str, str, str]] = (
    tpl.PRESENTED_FACT_STATED,
    tpl.PRESENTED_FACT_UNKNOWN,
    tpl.PRESENTED_FACT_NOT_SUPPLIED,
)
_LIST_FORMS: Final[tuple[str, str, str]] = (
    tpl.FACTS_LIST_STATED,
    tpl.FACTS_LIST_UNKNOWN,
    tpl.FACTS_LIST_NOT_SUPPLIED,
)


@dataclass
class _FactNumbers:
    """The memo-wide fact numbers of a presented memo (DS6c3): each fact gets the next number
    the first time it is formatted, so the memo must be built in printing order."""

    facts: Mapping[str, Fact]
    presentation: Presentation
    numbers: dict[str, int] = field(default_factory=dict)

    def full(self, name: str, forms: tuple[str, str, str] = _BODY_FORMS) -> str:
        """The fact's number, label and value, in the form that fits its value."""
        stated, unknown, not_supplied = forms
        label = _presented(name, self.presentation).label
        n = self.numbers.setdefault(name, len(self.numbers) + 1)
        item = self.facts.get(name)
        if item is None:
            return not_supplied.format(n=n, label=label, fact=name)
        if item.value is TriValue.UNKNOWN or item.grade is None:
            return unknown.format(n=n, label=label, fact=name)
        return stated.format(
            n=n, label=label, fact=name, value=item.value.name, grade=item.grade.value
        )

    def short(self, name: str) -> str:
        """The number alone, for a fact the memo has already printed."""
        return tpl.FACT_NUMBER.format(n=self.numbers[name])

    def list_blocks(self) -> list[list[str]]:
        """The facts list: heading, intro and one line per number; nothing if no fact was
        printed."""
        if not self.numbers:
            return []
        lines = [self.full(name, _LIST_FORMS) for name in self.numbers]
        return [[tpl.FACTS_LIST_HEADING], [tpl.FACTS_LIST_INTRO], lines]


@dataclass
class _Printer:
    """How one rule section prints facts, and the facts it has printed, in order. numbers is
    the memo's, shared by its sections; None without a presentation."""

    facts: Mapping[str, Fact]
    numbers: _FactNumbers | None
    printed: list[str] = field(default_factory=list)

    def fact(self, name: str) -> str:
        """The fact as printed; it is recorded as printed by this section."""
        self.printed.append(name)
        return _fact_text(name, self.facts) if self.numbers is None else self.numbers.full(name)


def _facts_text(names: Iterable[str], printer: _Printer) -> str:
    """Several facts, sorted by name, comma-separated."""
    return tpl.LIST_SEPARATOR.join(printer.fact(n) for n in sorted(names))


def _list_lines(
    names: Iterable[str], printer: _Printer, joined: str, item: str, **values: str
) -> list[str]:
    """A fact list: one comma-joined line, or with a presentation one line per fact, in
    the same order (DS6c1)."""
    if printer.numbers is None:
        return [joined.format(**values, facts=_facts_text(names, printer))]
    return [item.format(**values, fact=printer.fact(n)) for n in sorted(names)]


def _sentence(template: str, rule: Rule, exempted_by: tuple[str, ...]) -> str:
    """Fill an outcome sentence's binding id and exemption ids."""
    return template.format(binding_id=rule.binding or "", exempted_by=_ids(exempted_by))


# ---- D20 inputs match --------------------------------------------------------------------


def _check_inputs(result: SubjectResult, pack: RulePack, facts: Mapping[str, Fact]) -> None:
    """Re-run the result with include_proposed False, then True; raise unless one matches.

    A ResultError on either attempt counts as "not equal". Other errors propagate.
    """
    last_error: ResultError | None = None
    for include_proposed in (False, True):
        try:
            again = assess_subject(
                result.subject_id,
                result.subject_kind,
                pack,
                facts,
                as_of=result.as_of,
                include_proposed=include_proposed,
            )
        except ResultError as err:
            last_error = err
            continue
        if again == result:
            return
    raise RenderError(
        "the result does not follow from the pack and facts given; nothing was rendered"
    ) from last_error


# ---- Rule sections ----------------------------------------------------------------------


def _relied_on(root: Rule, by_id: Mapping[str, Rule]) -> set[str]:
    """Ids of rules root relies on: its binding chain, and each unless rule at any depth
    with its binding chain (binding links only, as in diff._fact_reads)."""
    found: set[str] = set()

    def chain(rule: Rule) -> None:
        seen: set[str] = set()
        ref = rule.binding
        while ref is not None and ref in by_id and ref not in seen:
            seen.add(ref)
            found.add(ref)
            ref = by_id[ref].binding

    exempt_seen: set[str] = {root.id}

    def exemption(ref: str) -> None:
        if ref in exempt_seen or ref not in by_id:
            return
        exempt_seen.add(ref)
        found.add(ref)
        chain(by_id[ref])
        for inner in sorted(by_id[ref].unless):
            exemption(inner)

    chain(root)
    for ref in sorted(root.unless):
        exemption(ref)
    found.discard(root.id)
    return found


def _warning_lines(rule: Rule, pack: RulePack) -> list[str]:
    """The rule's own warnings (by code), then its helpers' (by helper id, code) (D23)."""
    by_id = {r.id: r for r in pack.rules}
    helpers = _relied_on(rule, by_id)
    own = sorted((w for w in pack.warnings if w.rule_id == rule.id), key=lambda w: w.code)
    relied = sorted(
        (w for w in pack.warnings if w.rule_id in helpers), key=lambda w: (w.rule_id, w.code)
    )
    lines = [tpl.WARNING.format(id=rule.id, code=w.code, message=w.message) for w in own]
    lines += [
        tpl.HELPER_WARNING.format(id=rule.id, code=w.code, helper_id=w.rule_id, message=w.message)
        for w in relied
    ]
    return lines


def _paired(item: RuleResult, rule: Rule) -> list[tuple[Interpretation, InterpretationOutcome]]:
    """Each interpretation with its outcome, in the order the rule file lists them (D237).

    The result stores interpretations in id order; they are looked up by id.
    """
    by_id = {i.interpretation_id: i for i in item.base.interpretations}
    return [(interp, by_id[interp.id]) for interp in rule.interpretations or ()]


def _interpretation_result_lines(item: RuleResult, rule: Rule) -> list[str]:
    """In rule-file order: each interpretation's result and summary when they disagree
    (UNSETTLED); the agree line and each summary when they agree; nothing without
    interpretations."""
    rid = item.rule_id
    pairs = _paired(item, rule)
    if not pairs:
        return []
    agree = item.base.readings_agree is True
    lines = [tpl.INTERPRETATIONS_AGREE.format(id=rid)] if agree else []
    for interp, outcome in pairs:
        name = _name(interp.id)
        if not agree:
            label, _ = outcome_text(outcome.outcome, outcome.reason, outcome.direction)
            lines.append(tpl.INTERPRETATION.format(id=rid, Name=_capitalised(name), label=label))
        lines.append(tpl.INTERPRETATION_SUMMARY.format(id=rid, name=name, summary=interp.summary))
    return lines


def _disagreeing(
    item: RuleResult, rule: Rule
) -> list[tuple[Interpretation, InterpretationOutcome]]:
    """The interpretations whose own decisive facts and open lists print: all of them, in
    rule-file order, when they disagree; none when they agree."""
    return [] if item.base.readings_agree is True else _paired(item, rule)


def _interpretation_decisive_lines(item: RuleResult, rule: Rule, printer: _Printer) -> list[str]:
    """Each disagreeing interpretation's decisive facts (W14, W15): not for
    INSUFFICIENT_FACTS, and not under EXEMPT, as (d)2 (D243)."""
    if item.reason == Reason.EXEMPT:
        return []
    rid = item.rule_id
    lines: list[str] = []
    for interp, outcome in _disagreeing(item, rule):
        if outcome.outcome not in _DEFINITE:
            continue
        name = _name(interp.id)
        if outcome.decisive_facts:
            lines += _list_lines(
                outcome.decisive_facts,
                printer,
                tpl.INTERPRETATION_DECISIVE,
                tpl.INTERPRETATION_DECISIVE_ITEM,
                id=rid,
                name=name,
            )
        else:
            lines.append(tpl.INTERPRETATION_NO_DECISIVE.format(id=rid, name=name))
    return lines


def _interpretation_open_lines(item: RuleResult, rule: Rule, printer: _Printer) -> list[str]:
    """Each disagreeing interpretation's own open lists (W16-W19)."""
    rid = item.rule_id
    lines: list[str] = []
    for interp, outcome in _disagreeing(item, rule):
        name = _name(interp.id)
        if outcome.relevance_capped and (outcome.facts_to_confirm or outcome.questions):
            lines.append(tpl.INTERPRETATION_RELEVANCE_CAPPED.format(id=rid, name=name))
        if outcome.facts_to_confirm:
            lines += _list_lines(
                outcome.facts_to_confirm,
                printer,
                tpl.INTERPRETATION_FACTS_TO_CONFIRM,
                tpl.INTERPRETATION_FACT_TO_CONFIRM_ITEM,
                id=rid,
                name=name,
            )
        for question in outcome.questions:
            fact = printer.fact(question.fact)
            if question.kind == QuestionKind.MISSING:
                lines.append(
                    tpl.INTERPRETATION_QUESTION_MISSING.format(id=rid, name=name, fact=fact)
                )
            else:
                required = question.required_grade.value if question.required_grade else ""
                lines.append(
                    tpl.INTERPRETATION_QUESTION_STRONGER.format(
                        id=rid, name=name, fact=fact, required=required
                    )
                )
    return lines


def _decisive_lines(item: RuleResult, printer: _Printer) -> list[str]:
    """Decisive facts, or the right no-decisive line; none under EXEMPT ((d)2) or open results."""
    if item.outcome not in _DEFINITE or item.reason == Reason.EXEMPT:
        return []
    base = item.base
    if base.decisive_facts:
        return _list_lines(
            base.decisive_facts, printer, tpl.DECISIVE, tpl.DECISIVE_ITEM, id=item.rule_id
        )
    if base.interpretations:
        return [tpl.DECISIVE_NONE_ALL_INTERPRETATIONS.format(id=item.rule_id)]
    return [tpl.NO_DECISIVE.format(id=item.rule_id)]


def _question_line(rule_id: str, question: Question, printer: _Printer) -> str:
    """A rule's question: a missing fact or stronger evidence needed."""
    fact = printer.fact(question.fact)
    if question.kind == QuestionKind.MISSING:
        return tpl.QUESTION_MISSING.format(id=rule_id, fact=fact)
    required = question.required_grade.value if question.required_grade else ""
    return tpl.QUESTION_STRONGER.format(id=rule_id, fact=fact, required=required)


def _exemption_lines(rule_id: str, ex: ExemptionResult, printer: _Printer) -> list[str]:
    """One exemption's line, followed by its open points (questions, then facts to confirm)."""
    if ex.applied:
        return [tpl.EXEMPTION_APPLIED.format(id=rule_id, ex_id=ex.rule_id)]
    if not ex.unresolved:
        return [tpl.EXEMPTION_NOT_APPLYING.format(id=rule_id, ex_id=ex.rule_id)]
    label = _UNRESOLVED_LABEL.get(ex.outcome)
    if label is None:
        raise RenderError(f"{rule_id}: no label for unresolved exemption outcome {ex.outcome}")
    lines = [tpl.EXEMPTION_UNRESOLVED.format(id=rule_id, ex_id=ex.rule_id, ex_label=label)]
    if ex.relevance_capped and (ex.questions or ex.facts_to_confirm):
        lines.append(tpl.EXEMPTION_RELEVANCE_CAPPED.format(id=rule_id, ex_id=ex.rule_id))
    for question in ex.questions:
        fact = printer.fact(question.fact)
        if question.kind == QuestionKind.MISSING:
            lines.append(tpl.EXEMPTION_OPEN_MISSING.format(id=rule_id, ex_id=ex.rule_id, fact=fact))
        else:
            required = question.required_grade.value if question.required_grade else ""
            lines.append(
                tpl.EXEMPTION_OPEN_STRONGER.format(
                    id=rule_id, ex_id=ex.rule_id, fact=fact, required=required
                )
            )
    for name in ex.facts_to_confirm:
        lines.append(
            tpl.EXEMPTION_OPEN_CONFIRM.format(id=rule_id, ex_id=ex.rule_id, fact=printer.fact(name))
        )
    return lines


def _clock_line(rule: Rule, clock: ClockNote) -> str:
    """The clock line, with the reason it is shown for IF_CONFIRMED and UNDER_READINGS; the
    interpretations are named in rule-file order (W7)."""
    line = tpl.CLOCK.format(
        id=rule.id, amount=clock.amount, unit=clock.unit, trigger=clock.trigger, note=clock.note
    )
    if clock.status == ClockStatus.IF_CONFIRMED:
        line += tpl.CLOCK_IF_CONFIRMED
    elif clock.status == ClockStatus.UNDER_READINGS:
        names = [_name(i.id) for i in rule.interpretations or () if i.id in clock.readings]
        line += tpl.CLOCK_UNDER_INTERPRETATIONS.format(
            interpretations=tpl.LIST_SEPARATOR.join(names)
        )
    return line


def _effective_line(rule: Rule) -> str:
    """The effective-dates line; a rule with a to date but no from date raises ((d)8)."""
    eff = rule.effective
    if eff.from_ is None:
        if eff.to is not None:
            raise RenderError(f"{rule.id}: effective.to is set without effective.from")
        return tpl.EFFECTIVE_NONE.format(id=rule.id)
    values: dict[str, Any] = {"id": rule.id, "from": eff.from_.isoformat(), "basis": eff.basis}
    if eff.to is None:
        return _with_full_stop(tpl.EFFECTIVE.format(**values))
    return _with_full_stop(tpl.EFFECTIVE_UNTIL.format(**values, to=eff.to.isoformat()))


# ---- Notes, routes and fact-level flags (DS6c1; with a presentation only) -----------------

# The printed note kinds, in the order the notes block prints them for one fact.
_PRINTED_NOTE_KINDS: Final[tuple[str, ...]] = (
    "rests_on",
    "path",
    "match_basis",
    "legal_gap",
    "fact_gap",
)


def _formula_facts(evaluation: RuleEvaluation) -> list[str]:
    """The facts an evaluation's leaves read, in formula order: the trigger's leaves
    (depth-first, left to right), then the binding chain's, level by level."""
    names = [leaf.fact for leaf in evaluation.trigger.leaves] if evaluation.trigger else []
    if evaluation.binding is not None:
        names += _formula_facts(evaluation.binding)
    return names


def _is_flagged(name: str, presentation: Presentation) -> bool:
    """Whether the fact's presentation carries a counsel-flag note."""
    found = presentation.fact_presentations.get(name)
    return found is not None and any(isinstance(note, CounselFlagNote) for note in found.notes)


def _covered(
    item: RuleResult, rule: Rule, printer: _Printer, presentation: Presentation
) -> list[str]:
    """The facts a notes block covers, each once, in order of first appearance: the facts
    the section printed, then the supplied facts its evaluation reads (every
    interpretation's, in rule-file order) that are TRUE or FALSE or that carry a counsel
    flag, whatever their value (DS6c3)."""
    if item.base.interpretations:
        evaluations = [outcome.evaluation for _, outcome in _paired(item, rule)]
    else:
        evaluations = [item.base.evaluation] if item.base.evaluation is not None else []
    read = [name for evaluation in evaluations for name in _formula_facts(evaluation)]
    known = [
        name
        for name in read
        if (fact := printer.facts.get(name)) is not None
        and (fact.value is not TriValue.UNKNOWN or _is_flagged(name, presentation))
    ]
    return list(dict.fromkeys([*printer.printed, *known]))


def _route_text(links: tuple[PathLink, ...]) -> str:
    """Node ids joined by links, each in its recorded direction or against it; a supports
    or controls link with its recorded means, a funds or supports link with its through ids."""
    text = links[0].start
    for link in links:
        label = link.kind
        if link.means is not None:
            label = tpl.LINK_MEANS.format(kind=link.kind, means=link.means)
        if link.through:
            label = tpl.LINK_THROUGH.format(label=label, ids=tpl.LIST_SEPARATOR.join(link.through))
        template = tpl.LINK_RECORDED if link.direction == "recorded" else tpl.LINK_AGAINST
        text = template.format(a=text, label=label, b=link.end)
    return text


def _note_line(rule_id: str, number: str, note: Note) -> str:
    """One printed note of the fact with this number."""
    if isinstance(note, RestsOnNote):
        return tpl.NOTE_RESTS_ON.format(
            id=rule_id, role_label=note.role_label, record_id=note.record_id
        )
    if isinstance(note, PathNote):
        route = _route_text(note.links)
        if len(note.links) == 1:
            return tpl.NOTE_PATH_ONE.format(id=rule_id, route=route)
        return tpl.NOTE_PATH_MANY.format(id=rule_id, n=len(note.links), route=route)
    if isinstance(note, MatchBasisNote):
        return tpl.NOTE_MATCH_BASIS.format(id=rule_id, fact=number, basis=note.label)
    if isinstance(note, LegalGapNote):
        return tpl.NOTE_LEGAL_GAP.format(id=rule_id, label=note.label)
    if isinstance(note, FactGapNote):
        return tpl.NOTE_FACT_GAP.format(id=rule_id, label=note.label)
    raise RenderError(f"note kind {note.kind} is not printed")


def _notes_lines(
    rule_id: str, covered: list[str], printed: list[str], numbers: _FactNumbers
) -> tuple[list[str], list[str]]:
    """(notes, counsel flags). The notes: for each covered fact with a printed note, its notes
    in kind order, under its number alone if the section printed it earlier; then a line for
    each fact a flag names that no other line of the section presents, in covered order. The
    flags, which print after the route report (DS6c3): each fact-level counsel flag once,
    naming every covered fact that carries it by number, in ascending order."""
    lines: list[str] = []
    flags: dict[tuple[str, str], list[str]] = {}
    presented_names = set(printed)
    flag_only: list[str] = []
    for name in covered:
        presented = _presented(name, numbers.presentation)
        notes = [
            note for kind in _PRINTED_NOTE_KINDS for note in presented.notes if note.kind == kind
        ]
        if notes:
            fact = numbers.short(name) if name in printed else numbers.full(name)
            lines.append(tpl.NOTES_FOR.format(id=rule_id, fact=fact))
            lines += [_note_line(rule_id, numbers.short(name), note) for note in notes]
            presented_names.add(name)
        for note in presented.notes:
            if isinstance(note, CounselFlagNote):
                carriers = flags.setdefault((note.flag_id, note.text), [])
                if name not in carriers:
                    carriers.append(name)
                if name not in presented_names and name not in flag_only:
                    flag_only.append(name)
    for name in flag_only:
        lines.append(tpl.NOTE_FLAG_FACT.format(id=rule_id, fact=numbers.full(name)))
    flag_lines: list[str] = []
    for (flag_id, text), names in flags.items():
        ascending = sorted(names, key=lambda name: numbers.numbers[name])
        named = tpl.LIST_SEPARATOR.join(numbers.short(name) for name in ascending)
        flag_lines.append(
            tpl.NOTE_COUNSEL_FLAG.format(id=rule_id, flag_id=flag_id, facts=named, text=text)
        )
    return lines, flag_lines


def _target(report: RouteReport) -> str:
    """A route report's target: its role label and record."""
    return tpl.ROUTE_TARGET.format(role_label=report.role_label, record_id=report.record_id)


def _route_lines(
    rule: Rule, covered: list[str], presentation: Presentation
) -> tuple[list[str], list[str]]:
    """(lines, listed groups). One line for each group of the covered facts, in group order:
    no routes, or how many the regime's route list gives, or that it was cut off at the
    maximum. The listed groups are those with routes (DS6c3)."""
    groups = {_presented(name, presentation).group for name in covered} - {None}
    missing = sorted(g for g in groups if g not in presentation.route_reports)
    if missing:
        raise RenderError(f"{rule.id}: no route report for group(s) {', '.join(missing)}")
    lines: list[str] = []
    listed: list[str] = []
    for group in presentation.group_order:
        if group not in groups:
            continue
        report = presentation.route_reports[group]
        target = _target(report)
        if not report.routes:
            lines.append(tpl.ROUTES_NONE.format(id=rule.id, target=target))
            continue
        listed.append(group)
        if report.truncated:
            lines.append(
                tpl.ROUTES_LISTED_TRUNCATED.format(
                    id=rule.id, target=target, max=report.max_routes, regime=rule.regime
                )
            )
        else:
            lines.append(
                tpl.ROUTES_LISTED.format(
                    id=rule.id, target=target, n=len(report.routes), regime=rule.regime
                )
            )
    return lines, listed


def _regime_route_blocks(
    regime: str, listed: set[str], presentation: Presentation
) -> list[list[str]]:
    """A regime's route list (DS6c3): its heading, then for each group a rule section of the
    regime listed, in group order, its routes and, if it was cut off, the line that says so;
    nothing if no section listed a group."""
    lines: list[str] = []
    for group in presentation.group_order:
        if group not in listed:
            continue
        report = presentation.route_reports[group]
        target = _target(report)
        lines += [
            tpl.REGIME_ROUTE.format(target=target, route=_route_text(route))
            for route in report.routes
        ]
        if report.truncated:
            lines.append(tpl.REGIME_ROUTES_TRUNCATED.format(target=target, max=report.max_routes))
    return [[tpl.REGIME_ROUTES_HEADING.format(regime=regime)], lines] if lines else []


def _result_lines(item: RuleResult, rule: Rule, as_of: str) -> list[str]:
    """The Result group: the result; the one status line that applies, if any; the base under
    an exemption; an unresolved binding; the interpretations; the clock last (DS6c3)."""
    rid = item.rule_id
    base = item.base
    label, sentence = _result_text(item.outcome, item.reason, item.direction, base)
    lines = [
        tpl.RESULT.format(id=rid, label=label, sentence=_sentence(sentence, rule, item.exempted_by))
    ]
    if item.in_force_unpublished and rule.effective.published is not None:
        lines.append(
            tpl.IN_FORCE_UNPUBLISHED.format(
                id=rid, as_of=as_of, published=rule.effective.published.isoformat()
            )
        )
    if item.law_status == "proposed":
        lines.append(tpl.PROPOSED_ASSESSED.format(id=rid))
    elif item.law_status == "guidance":
        lines.append(tpl.GUIDANCE_NOT_BINDING.format(id=rid))
    if item.reason == Reason.EXEMPT:
        base_label, base_sentence = _result_text(base.outcome, base.reason, base.direction, base)
        lines.append(
            tpl.BASE_UNDER_EXEMPTION.format(
                id=rid, base_label=base_label, base_sentence=_sentence(base_sentence, rule, ())
            )
        )
    if base.binding_unresolved:
        lines.append(tpl.BINDING_UNRESOLVED.format(id=rid, binding_id=rule.binding))
    lines += _interpretation_result_lines(item, rule)
    if item.clock is not None:
        lines.append(_clock_line(rule, item.clock))
    return lines


def _open_lines(item: RuleResult, rule: Rule, printer: _Printer) -> list[str]:
    """The Open points group: the rule's own capped line, facts to confirm and questions, or
    each disagreeing interpretation's."""
    rid = item.rule_id
    base = item.base
    lines = _interpretation_open_lines(item, rule, printer)
    if base.relevance_capped and (base.facts_to_confirm or base.questions):
        lines.append(tpl.RELEVANCE_CAPPED.format(id=rid))
    if base.facts_to_confirm:
        lines += _list_lines(
            base.facts_to_confirm,
            printer,
            tpl.FACTS_TO_CONFIRM,
            tpl.FACT_TO_CONFIRM_ITEM,
            id=rid,
        )
    return lines + [_question_line(rid, q, printer) for q in base.questions]


def _source_lines(rule: Rule) -> list[str]:
    """The Source and dates group."""
    return [
        tpl.SOURCE.format(
            id=rule.id,
            primary=rule.citation.primary,
            source_url=rule.citation.source_url,
            source_id=rule.citation.source_id,
            status=rule.verification.status,
            last_verified=rule.verification.last_verified.isoformat(),
        ),
        _effective_line(rule),
    ]


# A shared counsel flag: (flag id, text, the ids of the printed rules that carry it, in
# section order).
SharedFlag = tuple[str, str, list[str]]


def _shared_flags(rules: list[Rule], route_flags: tuple[str, ...]) -> list[SharedFlag]:
    """The rule-level counsel flags that two or more of a regime's printed rules carry with the
    same id and text (DS6d1), in order of first appearance (rule order, then rule-file order),
    except that those whose id is in route_flags come last, in route_flags order."""
    carriers: dict[tuple[str, str], list[str]] = {}
    for rule in rules:
        for flag in rule.counsel_flags:
            carriers.setdefault((flag.id, flag.text), []).append(rule.id)
    shared = [(fid, text, ids) for (fid, text), ids in carriers.items() if len(ids) > 1]
    rank = {fid: i for i, fid in enumerate(route_flags)}
    return [s for s in shared if s[0] not in rank] + sorted(
        (s for s in shared if s[0] in rank), key=lambda s: rank[s[0]]
    )


def _regime_flag_blocks(regime: str, shared: list[SharedFlag]) -> list[list[str]]:
    """A regime's block of shared counsel flags: its heading, then one line per flag naming the
    rules that carry it; nothing if no flag is shared."""
    if not shared:
        return []
    lines = [
        tpl.REGIME_COUNSEL_FLAG.format(
            flag_id=fid, rules=_and_list([tpl.ID_REF.format(id=i) for i in ids]), text=text
        )
        for fid, text, ids in shared
    ]
    return [[tpl.REGIME_FLAGS_HEADING.format(regime=regime)], lines]


def _rule_flag_lines(rule: Rule, shared: list[SharedFlag]) -> list[str]:
    """The rule's own counsel flags not in its regime's block, in rule-file order; then, if it
    carries a flag of the block, the pointer naming those flags in block order (DS6d1)."""
    in_block = {(fid, text) for fid, text, _ in shared}
    lines = [
        tpl.COUNSEL_FLAG.format(id=rule.id, flag_id=flag.id, text=flag.text)
        for flag in rule.counsel_flags
        if (flag.id, flag.text) not in in_block
    ]
    mine = [fid for fid, _, ids in shared if rule.id in ids]
    if mine:
        lines.append(
            tpl.FLAGS_LISTED.format(
                id=rule.id, regime=rule.regime, flags=tpl.LIST_SEPARATOR.join(mine)
            )
        )
    return lines


def _rule_blocks(
    item: RuleResult,
    rule: Rule,
    pack: RulePack,
    facts: Mapping[str, Fact],
    as_of: str,
    numbers: _FactNumbers | None,
    shared: list[SharedFlag],
) -> tuple[list[list[str]], list[str]]:
    """(blocks, groups whose routes the section says are listed at the end of the regime).
    One rule section: its nine groups in order (DS6c3, amending D242 and D260), each as a
    heading block and a block of lines; a group with no lines is left out. The groups are
    built in printing order, so facts are numbered in that order. The notes, the route
    report and the fact-level counsel flags need a presentation (DS6c1), whose fact numbers
    are numbers. shared is the regime's block of shared counsel flags (DS6d1)."""
    rid = item.rule_id
    printer = _Printer(facts, numbers)
    groups = [
        (tpl.HEADING_WARNINGS, _warning_lines(rule, pack)),
        (tpl.HEADING_RESULT, _result_lines(item, rule, as_of)),
        (
            tpl.HEADING_DECISIVE,
            _interpretation_decisive_lines(item, rule, printer) + _decisive_lines(item, printer),
        ),
        (tpl.HEADING_OPEN_POINTS, _open_lines(item, rule, printer)),
        (
            tpl.HEADING_EXEMPTIONS,
            [line for ex in item.exemptions for line in _exemption_lines(rid, ex, printer)],
        ),
    ]
    flags: list[str] = []
    listed: list[str] = []
    if numbers is not None:
        covered = _covered(item, rule, printer, numbers.presentation)
        notes, flags = _notes_lines(rid, covered, printer.printed, numbers)
        groups.append((tpl.HEADING_NOTES, notes))
        routes, listed = _route_lines(rule, covered, numbers.presentation)
        groups.append((tpl.HEADING_ROUTES, routes))
    flags += _rule_flag_lines(rule, shared)
    groups.append((tpl.HEADING_COUNSEL_FLAGS, flags))
    groups.append((tpl.HEADING_SOURCE, _source_lines(rule)))
    blocks = [block for heading, lines in groups if lines for block in ([heading], lines)]
    return blocks, listed


def _finish(blocks: list[list[str]]) -> str:
    """Join blocks with one blank line between them and exactly one trailing newline."""
    text = "\n\n".join("\n".join(block) for block in blocks) + "\n"
    if "\r" in text:
        raise RenderError("output would contain a carriage return")
    return text


# ---- Public entry points ------------------------------------------------------------------


def _check_presentation(presentation: Presentation | None, facts: Mapping[str, Fact]) -> None:
    """C4: a presentation must have been built from exactly the facts given."""
    if presentation is not None and dict(presentation.facts) != dict(facts):
        raise RenderError(
            "the presentation was built from other facts than those given; nothing was rendered"
        )


def render_memo(
    result: SubjectResult,
    pack: RulePack,
    facts: Mapping[str, Fact],
    presentation: Presentation | None = None,
) -> str:
    """The counsel memo in Markdown for one SubjectResult (D19-D24).

    With a presentation (DS6c1), facts print with their labels and memo-wide numbers (DS6c3),
    lists print one fact per line, each rule section gains its notes and one route
    line per role, each regime ends with its route list, and the memo ends with the facts
    list, which gives each number its fact id. Every fact printed
    or covered by a notes block must have a fact presentation.

    In every memo, the counsel flags that two or more printed rules of a regime carry print
    once, after the regime's last rule section and before its route list, and each section
    that carries one names them (DS6d1); presentation.route_flags print last.
    """
    _check_inputs(result, pack, facts)
    _check_presentation(presentation, facts)
    by_id = {rule.id: rule for rule in pack.rules}
    as_of = result.as_of.isoformat()
    numbers = None if presentation is None else _FactNumbers(facts, presentation)
    blocks: list[list[str]] = [
        [
            tpl.TITLE.format(
                subject_id=result.subject_id, subject_kind=result.subject_kind, as_of=as_of
            )
        ],
        [tpl.DISCLAIMER],
        [tpl.NO_AGGREGATION],
    ]
    route_flags = () if presentation is None else presentation.route_flags
    for regime in result.regimes:
        blocks.append([tpl.REGIME_HEADING.format(regime=regime.regime)])
        listed: set[str] = set()
        shared = _shared_flags([by_id[item.rule_id] for item in regime.rules], route_flags)
        for item in regime.rules:
            rule = by_id[item.rule_id]
            blocks.append([tpl.RULE_HEADING.format(id=rule.id, title=rule.title)])
            section, groups = _rule_blocks(item, rule, pack, facts, as_of, numbers, shared)
            blocks += section
            listed.update(groups)
        blocks += _regime_flag_blocks(regime.regime, shared)
        if presentation is not None:
            blocks += _regime_route_blocks(regime.regime, listed, presentation)
    if result.not_in_effect:
        blocks.append([tpl.NOT_IN_EFFECT_HEADING.format(as_of=as_of)])
        blocks.append([tpl.NOT_IN_EFFECT.format(id=i, as_of=as_of) for i in result.not_in_effect])
    if result.excluded_proposed:
        blocks.append([tpl.PROPOSED_HEADING])
        blocks.append([tpl.EXCLUDED_PROPOSED.format(id=i) for i in result.excluded_proposed])
    if numbers is not None:
        blocks += numbers.list_blocks()
    return _finish(blocks)


def _dump(envelope: dict[str, Any]) -> str:
    """JSON text: indent 2, UTF-8 characters kept, one trailing newline."""
    return json.dumps(envelope, indent=2, ensure_ascii=False) + "\n"


def _presentation_json(presentation: Presentation | None) -> dict[str, Any] | None:
    """The presentation for JSON: fingerprint, group order, fact presentations sorted by
    fact, route reports in group order. The facts mapping is the envelope's "facts"."""
    if presentation is None:
        return None
    return {
        "fingerprint": dict(sorted(presentation.fingerprint.items())),
        "group_order": list(presentation.group_order),
        "facts": [
            {"fact": name, **found.model_dump(mode="json", by_alias=True)}
            for name, found in sorted(presentation.fact_presentations.items())
        ],
        "route_reports": [
            {
                "group": group,
                **presentation.route_reports[group].model_dump(mode="json", by_alias=True),
            }
            for group in presentation.group_order
        ],
    }


def render_result_json(
    result: SubjectResult,
    pack: RulePack,
    facts: Mapping[str, Fact],
    presentation: Presentation | None = None,
) -> str:
    """The SubjectResult with its facts, the pack's rules and the presentation (null when
    none is given), as JSON (D25, DS6c1)."""
    _check_inputs(result, pack, facts)
    _check_presentation(presentation, facts)
    return _dump(
        {
            "format_version": FORMAT_VERSION,
            "kind": "subject_result",
            "disclaimer": tpl.DISCLAIMER,
            "facts": [
                {"fact": name, **facts[name].model_dump(mode="json")} for name in sorted(facts)
            ],
            "rules_in_pack": [
                {
                    "id": rule.id,
                    "version": rule.version,
                    "regime": rule.regime,
                    "law_status": rule.law_status,
                    "verification_status": rule.verification.status,
                    "last_verified": rule.verification.last_verified.isoformat(),
                    "source_id": rule.citation.source_id,
                    "counsel_flags": [
                        {"id": flag.id, "text": flag.text} for flag in rule.counsel_flags
                    ],
                }
                for rule in sorted(pack.rules, key=lambda r: r.id)
            ],
            "presentation": _presentation_json(presentation),
            "result": result.model_dump(mode="json"),
        }
    )


def render_json(model: SubjectDiff | DivergenceTable) -> str:
    """A SubjectDiff or DivergenceTable as JSON (D25); any other type raises RenderError."""
    if isinstance(model, SubjectDiff):
        kind = "subject_diff"
    elif isinstance(model, DivergenceTable):
        kind = "divergence_table"
    else:
        raise RenderError(f"cannot render {type(model).__name__} as JSON")
    return _dump(
        {
            "format_version": FORMAT_VERSION,
            "kind": kind,
            "disclaimer": tpl.DISCLAIMER,
            "data": model.model_dump(mode="json"),
        }
    )

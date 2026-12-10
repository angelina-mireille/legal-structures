"""Renderers: the counsel memo in Markdown and JSON envelopes (C6, D19-D25).

- render_memo: the memo for one SubjectResult, built only from core.templates plus rule
  and fact data (D21, D22). Every statement line starts with "- [<rule id>] ".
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


def _presented(name: str, presentation: Presentation) -> FactPresentation:
    """The fact's presentation; a fact without one is refused (no fallback to the id)."""
    found = presentation.fact_presentations.get(name)
    if found is None:
        raise RenderError(f"the presentation has no entry for fact {name}; nothing was rendered")
    return found


def _fact_text(
    name: str, facts: Mapping[str, Fact], presentation: Presentation | None = None
) -> str:
    """One fact as "<name> (<VALUE>, <grade>)", "(UNKNOWN)" or "(not supplied)" (D21); with
    a presentation, its label and the id in backticks before the same value (DS6c1)."""
    item = facts.get(name)
    if presentation is None:
        if item is None:
            return tpl.FACT_NOT_SUPPLIED.format(name=name)
        if item.value is TriValue.UNKNOWN or item.grade is None:
            return tpl.FACT_UNKNOWN.format(name=name)
        return tpl.FACT_STATED.format(name=name, value=item.value.name, grade=item.grade.value)
    label = _presented(name, presentation).label
    if item is None:
        return tpl.PRESENTED_FACT_NOT_SUPPLIED.format(label=label, fact=name)
    if item.value is TriValue.UNKNOWN or item.grade is None:
        return tpl.PRESENTED_FACT_UNKNOWN.format(label=label, fact=name)
    return tpl.PRESENTED_FACT_STATED.format(
        label=label, fact=name, value=item.value.name, grade=item.grade.value
    )


@dataclass
class _Printer:
    """How one rule section prints facts, and the facts it has printed, in order."""

    facts: Mapping[str, Fact]
    presentation: Presentation | None
    printed: list[str] = field(default_factory=list)

    def fact(self, name: str) -> str:
        """The fact as printed; it is recorded as printed by this section."""
        self.printed.append(name)
        return _fact_text(name, self.facts, self.presentation)


def _facts_text(names: Iterable[str], printer: _Printer) -> str:
    """Several facts, sorted by name, comma-separated."""
    return tpl.LIST_SEPARATOR.join(printer.fact(n) for n in sorted(names))


def _list_lines(
    names: Iterable[str], printer: _Printer, joined: str, item: str, **values: str
) -> list[str]:
    """A fact list: one comma-joined line, or with a presentation one line per fact, in
    the same order (DS6c1)."""
    if printer.presentation is None:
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


def _one_interpretation_lines(
    rule_id: str,
    interp: Interpretation,
    outcome: InterpretationOutcome,
    printer: _Printer,
    exempt: bool,
) -> list[str]:
    """One interpretation of an UNSETTLED rule: result, summary, decisive facts (not for
    INSUFFICIENT_FACTS, and not under EXEMPT, as (d)2), then its own open lists (W12-W19)."""
    name = _name(interp.id)
    label, _ = outcome_text(outcome.outcome, outcome.reason, outcome.direction)
    lines = [
        tpl.INTERPRETATION.format(id=rule_id, Name=_capitalised(name), label=label),
        tpl.INTERPRETATION_SUMMARY.format(id=rule_id, name=name, summary=interp.summary),
    ]
    if outcome.outcome in _DEFINITE and not exempt:
        if outcome.decisive_facts:
            lines += _list_lines(
                outcome.decisive_facts,
                printer,
                tpl.INTERPRETATION_DECISIVE,
                tpl.INTERPRETATION_DECISIVE_ITEM,
                id=rule_id,
                name=name,
            )
        else:
            lines.append(tpl.INTERPRETATION_NO_DECISIVE.format(id=rule_id, name=name))
    if outcome.relevance_capped and (outcome.facts_to_confirm or outcome.questions):
        lines.append(tpl.INTERPRETATION_RELEVANCE_CAPPED.format(id=rule_id, name=name))
    if outcome.facts_to_confirm:
        lines += _list_lines(
            outcome.facts_to_confirm,
            printer,
            tpl.INTERPRETATION_FACTS_TO_CONFIRM,
            tpl.INTERPRETATION_FACT_TO_CONFIRM_ITEM,
            id=rule_id,
            name=name,
        )
    for question in outcome.questions:
        fact = printer.fact(question.fact)
        if question.kind == QuestionKind.MISSING:
            lines.append(
                tpl.INTERPRETATION_QUESTION_MISSING.format(id=rule_id, name=name, fact=fact)
            )
        else:
            required = question.required_grade.value if question.required_grade else ""
            lines.append(
                tpl.INTERPRETATION_QUESTION_STRONGER.format(
                    id=rule_id, name=name, fact=fact, required=required
                )
            )
    return lines


def _interpretation_lines(item: RuleResult, rule: Rule, printer: _Printer) -> list[str]:
    """In rule-file order: each interpretation in full when they disagree (UNSETTLED); the
    agree line and each summary when they agree."""
    rid = item.rule_id
    pairs = _paired(item, rule)
    if item.base.readings_agree is True:
        lines = [tpl.INTERPRETATIONS_AGREE.format(id=rid)]
        lines += [
            tpl.INTERPRETATION_SUMMARY.format(id=rid, name=_name(i.id), summary=i.summary)
            for i, _ in pairs
        ]
        return lines
    lines = []
    for interp, outcome in pairs:
        lines += _one_interpretation_lines(
            rid, interp, outcome, printer, exempt=item.reason == Reason.EXEMPT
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


# ---- Notes block and route report (DS6c1; with a presentation only) ----------------------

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


def _covered(item: RuleResult, rule: Rule, printer: _Printer) -> list[str]:
    """The facts a notes block covers, each once, in order of first appearance: the facts
    the section printed, then the facts its evaluation reads (every interpretation's, in
    rule-file order) whose supplied value is TRUE or FALSE."""
    if item.base.interpretations:
        evaluations = [outcome.evaluation for _, outcome in _paired(item, rule)]
    else:
        evaluations = [item.base.evaluation] if item.base.evaluation is not None else []
    read = [name for evaluation in evaluations for name in _formula_facts(evaluation)]
    known = [
        name
        for name in read
        if (fact := printer.facts.get(name)) is not None and fact.value is not TriValue.UNKNOWN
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


def _note_line(rule_id: str, name: str, note: Note) -> str:
    """One printed note of a fact."""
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
        return tpl.NOTE_MATCH_BASIS.format(
            id=rule_id, fact=tpl.FACT_ID.format(fact=name), basis=note.label
        )
    if isinstance(note, LegalGapNote):
        return tpl.NOTE_LEGAL_GAP.format(id=rule_id, label=note.label)
    if isinstance(note, FactGapNote):
        return tpl.NOTE_FACT_GAP.format(id=rule_id, label=note.label)
    raise RenderError(f"note kind {note.kind} is not printed")


def _notes_lines(rule_id: str, covered: list[str], printer: _Printer) -> list[str]:
    """The notes block: for each covered fact with a printed note, its notes in kind order;
    then a line for each fact a flag names that no other line of the section presents, in
    covered order; then each fact-level counsel flag once, naming every covered fact that
    carries it."""
    assert printer.presentation is not None
    lines: list[str] = []
    flags: dict[tuple[str, str], list[str]] = {}
    presented_names = set(printer.printed)
    flag_only: list[str] = []
    for name in covered:
        presented = _presented(name, printer.presentation)
        body = [
            _note_line(rule_id, name, note)
            for kind in _PRINTED_NOTE_KINDS
            for note in presented.notes
            if note.kind == kind
        ]
        if body:
            fact = _fact_text(name, printer.facts, printer.presentation)
            lines += [tpl.NOTES_FOR.format(id=rule_id, fact=fact), *body]
            presented_names.add(name)
        for note in presented.notes:
            if isinstance(note, CounselFlagNote):
                carriers = flags.setdefault((note.flag_id, note.text), [])
                if name not in carriers:
                    carriers.append(name)
                if name not in presented_names and name not in flag_only:
                    flag_only.append(name)
    for name in flag_only:
        fact = _fact_text(name, printer.facts, printer.presentation)
        lines.append(tpl.NOTE_FLAG_FACT.format(id=rule_id, fact=fact))
    for (flag_id, text), names in flags.items():
        ids = tpl.LIST_SEPARATOR.join(tpl.FACT_ID.format(fact=n) for n in names)
        lines.append(
            tpl.NOTE_COUNSEL_FLAG.format(id=rule_id, flag_id=flag_id, facts=ids, text=text)
        )
    return lines


def _route_lines(rule_id: str, covered: list[str], presentation: Presentation) -> list[str]:
    """The route report for each group of the covered facts, in group order."""
    groups = {_presented(name, presentation).group for name in covered} - {None}
    missing = sorted(g for g in groups if g not in presentation.route_reports)
    if missing:
        raise RenderError(f"{rule_id}: no route report for group(s) {', '.join(missing)}")
    lines: list[str] = []
    for group in presentation.group_order:
        if group not in groups:
            continue
        report = presentation.route_reports[group]
        target = tpl.ROUTE_TARGET.format(role_label=report.role_label, record_id=report.record_id)
        if not report.routes:
            lines.append(tpl.ROUTES_NONE.format(id=rule_id, target=target))
            continue
        lines += [
            tpl.ROUTE.format(id=rule_id, target=target, route=_route_text(route))
            for route in report.routes
        ]
        if report.truncated:
            lines.append(
                tpl.ROUTES_TRUNCATED.format(id=rule_id, target=target, max=report.max_routes)
            )
    return lines


def _rule_lines(
    item: RuleResult,
    rule: Rule,
    pack: RulePack,
    facts: Mapping[str, Fact],
    as_of: str,
    presentation: Presentation | None = None,
) -> list[str]:
    """Every statement line of one rule section, in the D21 order as revised in DS6b:
    interpretations in rule-file order, and counsel flags after in-force-but-unpublished.
    With a presentation (DS6c1), the notes block and the route report come before the
    rule's counsel flags."""
    rid = item.rule_id
    base = item.base
    printer = _Printer(facts, presentation)
    lines = _warning_lines(rule, pack)
    label, sentence = _result_text(item.outcome, item.reason, item.direction, base)
    lines.append(
        tpl.RESULT.format(id=rid, label=label, sentence=_sentence(sentence, rule, item.exempted_by))
    )
    if item.reason == Reason.EXEMPT:
        base_label, base_sentence = _result_text(base.outcome, base.reason, base.direction, base)
        lines.append(
            tpl.BASE_UNDER_EXEMPTION.format(
                id=rid, base_label=base_label, base_sentence=_sentence(base_sentence, rule, ())
            )
        )
    if base.binding_unresolved:
        lines.append(tpl.BINDING_UNRESOLVED.format(id=rid, binding_id=rule.binding))
    if base.interpretations:
        lines += _interpretation_lines(item, rule, printer)
    lines += _decisive_lines(item, printer)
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
    lines += [_question_line(rid, q, printer) for q in base.questions]
    for ex in item.exemptions:
        lines += _exemption_lines(rid, ex, printer)
    if item.clock is not None:
        lines.append(_clock_line(rule, item.clock))
    if item.in_force_unpublished and rule.effective.published is not None:
        lines.append(
            tpl.IN_FORCE_UNPUBLISHED.format(
                id=rid, as_of=as_of, published=rule.effective.published.isoformat()
            )
        )
    if presentation is not None:
        covered = _covered(item, rule, printer)
        lines += _notes_lines(rid, covered, printer)
        lines += _route_lines(rid, covered, presentation)
    lines += [
        tpl.COUNSEL_FLAG.format(id=rid, flag_id=flag.id, text=flag.text)
        for flag in rule.counsel_flags
    ]
    if item.law_status == "proposed":
        lines.append(tpl.PROPOSED_ASSESSED.format(id=rid))
    elif item.law_status == "guidance":
        lines.append(tpl.GUIDANCE_NOT_BINDING.format(id=rid))
    lines.append(
        tpl.SOURCE.format(
            id=rid,
            primary=rule.citation.primary,
            source_url=rule.citation.source_url,
            source_id=rule.citation.source_id,
            status=rule.verification.status,
            last_verified=rule.verification.last_verified.isoformat(),
        )
    )
    lines.append(_effective_line(rule))
    return lines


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

    With a presentation (DS6c1), facts print with their labels, lists print one fact per
    line, and each rule section gains its notes block and route report. Every fact printed
    or covered by a notes block must have a fact presentation.
    """
    _check_inputs(result, pack, facts)
    _check_presentation(presentation, facts)
    by_id = {rule.id: rule for rule in pack.rules}
    as_of = result.as_of.isoformat()
    blocks: list[list[str]] = [
        [
            tpl.TITLE.format(
                subject_id=result.subject_id, subject_kind=result.subject_kind, as_of=as_of
            )
        ],
        [tpl.DISCLAIMER],
        [tpl.NO_AGGREGATION],
    ]
    for regime in result.regimes:
        blocks.append([tpl.REGIME_HEADING.format(regime=regime.regime)])
        for item in regime.rules:
            rule = by_id[item.rule_id]
            blocks.append([tpl.RULE_HEADING.format(id=rule.id, title=rule.title)])
            blocks.append(_rule_lines(item, rule, pack, facts, as_of, presentation))
    if result.not_in_effect:
        blocks.append([tpl.NOT_IN_EFFECT_HEADING.format(as_of=as_of)])
        blocks.append([tpl.NOT_IN_EFFECT.format(id=i, as_of=as_of) for i in result.not_in_effect])
    if result.excluded_proposed:
        blocks.append([tpl.PROPOSED_HEADING])
        blocks.append([tpl.EXCLUDED_PROPOSED.format(id=i) for i in result.excluded_proposed])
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

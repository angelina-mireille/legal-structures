"""Tests for rules/EU-AIA-GPAI-PARA60.yaml (DS5b-rule step 2).

The rule file is pinned field by field against copies of the approved texts (AM,
7 December 2026), held here: title (A1), citation.primary (A2), effective.basis (A3) and
the counsel flags F1-F10, byte for byte. They contain double quotes and the guidelines'
typographic quotation marks, so test_rule_pack.py's straight-quote test does not cover them.
The rule reads six facts, some in two leaves, so it leaves the relevance shortcut (D204,
D205): its relevance is checked here against a truth table written in this test. The
register's model. table is pinned to EU_FACT_SPECS.
"""

from __future__ import annotations

import itertools
import re
from datetime import date
from pathlib import Path

import pytest
from fixed_dates import EU_RULES_VERIFIED, RULES_TODAY
from quote_hash import quote_hash

from core.evaluator import Fact, TriValue
from core.graph import EvidenceGrade
from core.outcomes import Outcome, assess_rule, relevant_facts
from core.rules import Rule, RulePack, load_rule_pack
from downstream.facts import EU_FACT_SPECS

REPO = Path(__file__).resolve().parent.parent
REGISTER = REPO / "docs" / "facts-register.md"
RULE_ID = "EU-AIA-GPAI-PARA60"

K1 = "model.original_compute_communicated_or_published"
K2 = "model.original_compute_estimated_by_modifier"
P = "model.original_has_systemic_risk"
O = "model.modification_compute_over_one_third_original"  # noqa: E741
H = "model.modification_compute_over_one_third_high_impact_threshold"
G = "model.modification_compute_over_one_third_general_purpose_threshold"
SIX = (K1, K2, P, O, H, G)

T, F, U = TriValue.TRUE, TriValue.FALSE, TriValue.UNKNOWN

# ---- Approved texts (exact) ------------------------------------------------------------

A1 = (
    "Commission GPAI guidelines, indicative criterion for a downstream modifier becoming"
    " provider (para 60, with para 61)"
)
A2 = "Commission GPAI guidelines, C(2025) 7719 final, paras 60 and 61 (p. 17)"
A3 = (
    "The text applied is the Commission's guidelines dated 19 November 2025, C(2025) 7719"
    " final. A communication dated 18 July 2025, C(2025) 5045 final, approved the content of"
    " the draft guidelines. Under Article 113, third paragraph, point (b), of Regulation (EU)"
    " 2024/1689 (the AI Act), Chapter V, on general-purpose AI models, applies from 2 August"
    " 2025. A search of EUR-Lex on 6 December 2026 found no publication of the guidelines in"
    " the Official Journal. v0 applies the rule from 19 November 2025, the date of the"
    " guidelines, records no publication date, and sets no end date. This is a modelling"
    " convention, not a conclusion. v0 expresses no view on whether the content approved on"
    " 18 July 2025 applied before 19 November 2025."
)

FLAGS: tuple[tuple[str, str], ...] = (
    (
        "guidance_not_binding",
        'Paragraph 9 of the guidelines (C(2025) 7719 final) states that the guidelines "are'
        ' not binding for providers of general-purpose AI models" and that "an authoritative'
        " interpretation of the AI Act may only be given by the Court of Justice of the"
        ' European Union". Paragraph 7 states that, under Article 96(1) of the AI Act, the'
        " Commission must develop guidelines on the practical implementation of the AI Act."
        " v0 reports whether the indicative criterion in paragraphs 60 and 61 is met, and"
        " expresses no view on the legal effect of the guidelines.",
    ),
    (
        "criterion_not_test",
        "Paragraph 59 of the guidelines states that the Commission considers a downstream"
        ' modifier to become the provider of the modified general-purpose AI model "only if'
        " the modification leads to a significant change in the model’s generality,"
        ' capabilities, or systemic risk". Paragraph 60 sets out "an indicative criterion" for'
        " when a downstream modifier is considered to be the provider. v0 reports only whether"
        " that criterion is met, and does not assess whether a modification leads to a"
        " significant change. v0 expresses no view on whether a modifier that meets the"
        " criterion becomes the provider of the modified model, or on which obligations then"
        " apply.",
    ),
    (
        "fallback_comparison",
        "Under paragraph 60 of the guidelines, the criterion is that the training compute used"
        ' for the modification is "greater than a third of the training compute of the'
        ' original model". Paragraph 61 states that, in the cases it describes, "the threshold'
        ' should be replaced" with a third of 10^25 FLOP or a third of 10^23 FLOP (the'
        " replacement threshold), and does not restate the comparison. v0 treats the"
        " modification as meeting the criterion under paragraph 61 only if the training"
        " compute used for the modification is greater than the replacement threshold. This"
        " is an interpretation, not a conclusion.",
    ),
    (
        "knowability_proxies",
        "Paragraph 61 of the guidelines provides that the threshold should be replaced if the"
        ' downstream modifier "cannot be expected to know this value (for example because it'
        " has not been communicated by the provider of the original model) and cannot estimate"
        ' it", and refers to Sections A.1 and A.2 of the Annex to the guidelines for how to'
        " estimate training compute. v0 applies the paragraph 60 threshold if it is recorded"
        " that the training compute of the original model has been communicated to the"
        " modifier by the provider of the original model, or has been published, or that the"
        " modifier holds an estimate of the original model's training compute made as"
        " Sections A.1 and A.2 of the Annex to the guidelines describe. v0 applies the"
        " replacement threshold only if it is recorded that none of these is the case. This is"
        " a modelling convention, not a conclusion. If the modifier holds an estimate, v0"
        " compares the training compute recorded for the original model, which may differ"
        " from the modifier's own estimate. v0 expresses no view on what either limb of the"
        " paragraph 61 condition requires.",
    ),
    (
        "systemic_risk_proxy",
        "Paragraph 61 of the guidelines selects the replacement threshold by whether the"
        ' original model "is a general-purpose AI model with systemic risk". Article 51(1) of'
        " the AI Act classifies a general-purpose AI model as a general-purpose AI model with"
        " systemic risk if it meets either of two conditions. Point (a) concerns a model that"
        ' has "high impact capabilities". Point (b) concerns a model that, "based on a decision'
        ' of the Commission", has "capabilities or an impact equivalent to those set out in'
        ' point (a)". v0 does not assess classification under Article 51, and uses a proxy'
        " based on Article 52 instead. Under Article 52(1), third sentence, and Article 52(4),"
        " the Commission may designate a general-purpose AI model. Under Article 52(3), a"
        ' model "shall be considered to be a general-purpose AI model with systemic risk" if'
        " the Commission rejects its provider's arguments under Article 52(2). v0 treats the"
        " original model as a general-purpose AI model with systemic risk if it is recorded"
        " that the Commission designated it or rejected its provider's arguments. Under"
        " Article 52(5), on a reasoned request of the provider, the Commission may decide to"
        ' reassess whether a model designated under Article 52(4) "can still be considered to'
        ' present systemic risks". v0 disregards the designation if it is recorded that the'
        " Commission, on reassessment, decided that the model can no longer be considered to"
        " present systemic risks. v0 treats the original model as a general-purpose AI model"
        " without systemic risk only if it is recorded, with evidence, that neither decision"
        " was made. For this purpose, v0 leaves out a disregarded designation. This is a"
        " modelling convention, not a conclusion. The proxy may not capture every"
        " general-purpose AI model with systemic risk. For a model that the proxy does not"
        " capture, v0 may apply the lower replacement threshold (a third of 10^23 FLOP), which"
        " makes v0 more likely to report the criterion as met.",
    ),
    (
        "compute_measure",
        "Paragraph 60 of the guidelines refers to paragraph 115 for how training compute should"
        ' be understood. Paragraph 115 gives two meanings: "the total amount of compute'
        " directly contributing to parameter updates in the model if the model is not a"
        ' general-purpose AI model with systemic risk" and "the cumulative amount of compute'
        " used to train the model if, and for the purpose of assessing whether, the model is a"
        ' general-purpose AI model with systemic risk". Paragraph 115 does not refer to'
        " compute used for a modification. v0 compares the two figures in paragraph 60 only if"
        " both are recorded with the same meaning. For paragraph 61, v0 uses the"
        " modification's figure with the meaning recorded. v0 expresses no view on which"
        " meaning applies to either figure. Paragraph 120 permits providers to estimate"
        " training compute by any method if the estimate is, in their best judgement,"
        ' "accurate within an overall error margin of 30% of the reported estimate". v0'
        " compares each recorded figure as given and does not report how close a figure is to"
        " a threshold.",
    ),
    (
        "modification_convention",
        "Footnote 12 of the guidelines states that the Commission considers fine-tuning to be"
        ' "one way of ‘modifying’ a general-purpose AI model", and names no other'
        " way. v0 treats a model as a modification of another model if it is recorded as"
        " derived from that model by fine-tuning, continued pretraining, quantisation, pruning"
        " or merging. v0 treats the model from which it was directly derived as the original"
        " model. If a model is recorded as derived from more than one model, v0 treats each"
        " compute comparison as unknown. v0 does not treat distillation or training on a"
        " model's outputs as a modification of that model. This is a modelling convention,"
        " not a conclusion.",
    ),
    (
        "gpai_model_convention",
        "Paragraph 60 of the guidelines concerns a downstream modifier of a general-purpose AI"
        ' model. Article 3(63) of the AI Act defines a "general-purpose AI model", and'
        ' paragraph 17 of the guidelines sets out "an indicative criterion for a model to be'
        ' considered a general-purpose AI model". v0 treats the original model, and a model'
        " derived from it, as general-purpose AI models, and does not assess whether either"
        " meets that definition or that criterion. This is a modelling convention, not a"
        " conclusion.",
    ),
    (
        "downstream_modifier",
        'Paragraph 57 of the guidelines refers to downstream actors "distinct from the'
        ' original provider and not acting on its behalf" that may modify a general-purpose AI'
        " model. v0 treats the developer of the modified model as a downstream modifier. v0"
        " does not assess whether that developer is distinct from the provider of the"
        " original model or acts on that provider's behalf. This is a modelling convention,"
        " not a conclusion.",
    ),
    (
        "timing_111_3",
        "Article 111(3) of the AI Act requires providers of general-purpose AI models"
        ' "placed on the market before 2 August 2025" to take the necessary steps to comply'
        ' with the obligations laid down in the AI Act "by 2 August 2027". v0 does not assess'
        " whether or when the original model or the modified model was placed on the market,"
        " and expresses no view on whether Article 111(3) applies.",
    ),
)

TRIGGER = {
    "any": (
        {"all": ({"any": ({"fact": K1}, {"fact": K2})}, {"fact": O})},
        {
            "all": (
                {"not": {"fact": K1}},
                {"not": {"fact": K2}},
                {
                    "any": (
                        {"all": ({"fact": P}, {"fact": H})},
                        {"all": ({"not": {"fact": P}}, {"fact": G})},
                    )
                },
            )
        },
    )
}


# ---- Helpers ------------------------------------------------------------------------------


def load_pack() -> RulePack:
    """The real rule pack, as of RULES_TODAY."""
    return load_rule_pack(REPO / "rules", REPO / "sources", RULES_TODAY)


def eu_rule() -> Rule:
    """The EU rule."""
    return next(rule for rule in load_pack().rules if rule.id == RULE_ID)


def strip_grades(expr: object) -> object:
    """A dumped expression without min_grade keys (none is set; checked separately)."""
    if isinstance(expr, dict):
        return {k: strip_grades(v) for k, v in expr.items() if k != "min_grade"}
    if isinstance(expr, list | tuple):
        return tuple(strip_grades(item) for item in expr)
    return expr


def trigger(k1: bool, k2: bool, p: bool, o: bool, h: bool, g: bool) -> bool:
    """The trigger in two-valued logic, written here independently of the rule file."""
    return ((k1 or k2) and o) or (not k1 and not k2 and ((p and h) or (not p and g)))


def completions(values: dict[str, TriValue]) -> list[dict[str, bool]]:
    """Every TRUE/FALSE assignment of the unknown facts, the known ones kept."""
    unknown = [f for f in SIX if values[f] is U]
    found = []
    for bits in itertools.product((True, False), repeat=len(unknown)):
        assignment = {f: values[f] is T for f in SIX}
        assignment.update(zip(unknown, bits, strict=True))
        found.append(assignment)
    return found


def truth_value(values: dict[str, TriValue]) -> TriValue:
    """TRUE or FALSE if every completion agrees, else UNKNOWN (D205)."""
    results = {trigger(*(c[f] for f in SIX)) for c in completions(values)}
    if results == {True}:
        return T
    return F if results == {False} else U


def truth_relevant(values: dict[str, TriValue]) -> tuple[str, ...]:
    """D1: an unknown fact is relevant if, for some completion of the others, its two values
    give different results."""
    relevant = []
    for fact in (f for f in SIX if values[f] is U):
        for c in completions(values):
            on, off = dict(c, **{fact: True}), dict(c, **{fact: False})
            if trigger(*(on[f] for f in SIX)) != trigger(*(off[f] for f in SIX)):
                relevant.append(fact)
                break
    return tuple(sorted(relevant))


def facts_of(values: dict[str, TriValue]) -> dict[str, Fact]:
    """Known facts at documented; unknown facts supplied as UNKNOWN."""
    return {
        f: Fact(value=v, grade=None if v is U else EvidenceGrade.DOCUMENTED)
        for f, v in values.items()
    }


# ---- The rule file -------------------------------------------------------------------------


def test_fields() -> None:
    """id, version, regime, applies_to, law_status, effect; no binding, unless, clock,
    interpretations; no min_grade on any leaf."""
    rule = eu_rule()
    assert (rule.id, rule.version, rule.regime, rule.applies_to, rule.law_status) == (
        RULE_ID,
        "1.0.0",
        "EU-AIA",
        "model",
        "guidance",
    )
    assert rule.effect == "INDICATIVE_CRITERION_MET_PARA_60"
    assert (rule.binding, rule.unless, rule.clock, rule.interpretations) == (None, (), None, None)
    assert "min_grade" not in str(rule.trigger.model_dump(exclude_none=True))  # type: ignore[union-attr]


def test_title() -> None:
    """The title is A1, exact."""
    assert eu_rule().title == A1


def test_citation() -> None:
    """citation.primary is A2; source, heading, URL from the source record; the hash
    recomputes from the extract (D87)."""
    citation = eu_rule().citation
    assert citation.primary == A2
    assert citation.source_id == "ec-gpai-guidelines-en"
    assert citation.extract_heading == "Guidelines para 60"
    assert citation.source_url == "https://ec.europa.eu/newsroom/dae/redirection/document/118340"
    assert citation.pinpoint_quote_hash == quote_hash("Guidelines para 60")


def test_effective() -> None:
    """From 19 November 2025, no end, no publication date; the basis is A3, exact."""
    effective = eu_rule().effective
    assert (effective.from_, effective.to, effective.published) == (date(2025, 11, 19), None, None)
    assert effective.basis == A3


def test_counsel_flags() -> None:
    """F1-F10, in that order, each text byte for byte."""
    flags = tuple((flag.id, flag.text) for flag in eu_rule().counsel_flags)
    assert tuple(flag_id for flag_id, _ in flags) == tuple(flag_id for flag_id, _ in FLAGS)
    for (flag_id, text), (_, expected) in zip(flags, FLAGS, strict=True):
        assert text.encode("utf-8") == expected.encode("utf-8"), flag_id


def test_verification() -> None:
    """Verified by AM on EU_RULES_VERIFIED (2026-12-07)."""
    verification = eu_rule().verification
    assert (verification.status, verification.last_verified, verification.verified_by) == (
        "verified",
        EU_RULES_VERIFIED,
        "AM",
    )
    assert EU_RULES_VERIFIED == date(2026, 12, 7)


def test_trigger_shape() -> None:
    """The trigger is exactly the approved shape."""
    dumped = eu_rule().trigger.model_dump(by_alias=True, exclude_none=True)  # type: ignore[union-attr]
    assert strip_grades(dumped) == strip_grades(TRIGGER)


def test_reads_six_distinct_facts_below_the_cap() -> None:
    """The rule reads exactly the six EU facts: 6 distinct, below the cap of 12 (D205)."""
    found = re.findall(r"'fact': '([a-z0-9_.]+)'", str(eu_rule().trigger.model_dump()))  # type: ignore[union-attr]
    assert sorted(set(found)) == sorted(SIX)
    assert len(set(found)) == 6 < 12
    assert {spec.fact for spec in EU_FACT_SPECS} == set(found)


# ---- Relevance against the truth table -------------------------------------------------------

# (K1, K2, P, original, high-impact, general-purpose) -> expected value and relevant facts.
COMBINATIONS: dict[str, tuple[tuple[TriValue, ...], TriValue, tuple[str, ...]]] = {
    "1 all unknown": ((U, U, U, U, U, U), U, tuple(sorted(SIX))),
    "2 K1 true, original unknown (EU7)": ((T, U, U, U, F, F), U, (O,)),
    "3 branch 1 via K2": ((F, T, U, T, U, U), T, ()),
    "4 branch 2 via P": ((F, F, T, U, T, U), T, ()),
    "5 branch 2 via not P": ((F, F, F, U, U, T), T, ()),
    "6 proxy only (EU5)": ((F, F, U, U, F, T), U, (P,)),
    "7 both thresholds over, proxy unknown": ((F, F, U, U, T, T), T, ()),
    "8 K1 and K2 asked": ((U, U, F, F, F, T), U, (K1, K2)),
    # 9 and 10: P is UNKNOWN, as in the "K1 and K2 not recorded" fixture cases.
    "9 K1, K2, P unknown, every comparison over": ((U, U, U, T, T, T), T, ()),
    "10 K1, K2, P unknown, no comparison over": ((U, U, U, F, F, F), F, ()),
    "11 no modification figure, proxy false": ((F, F, F, U, U, U), U, (G,)),
    "12 no modification figure, proxy true": ((F, F, T, U, U, U), U, (H,)),
    "13 Product X base": ((T, U, U, F, F, F), F, ()),
    "14 branch 1 via K1 (EU1)": ((T, U, U, T, F, T), T, ()),
    "15 K1 true, no modification figure": ((T, U, U, U, U, U), U, (O,)),
    "16 EU5 at 2.0e22": ((F, F, U, U, F, F), F, ()),
}
OUTCOME_OF = {T: Outcome.APPLIES, F: Outcome.DOES_NOT_APPLY, U: Outcome.INSUFFICIENT_FACTS}


@pytest.mark.parametrize("name", list(COMBINATIONS))
def test_relevance_equals_truth_table(name: str) -> None:
    """The rule's value and relevant facts equal the truth table written here, and both equal
    the pinned expectation; assess_rule's outcome and questions follow them."""
    row, expected_value, expected_relevant = COMBINATIONS[name]
    values = dict(zip(SIX, row, strict=True))
    assert (truth_value(values), truth_relevant(values)) == (expected_value, expected_relevant)
    pack, facts = load_pack(), facts_of(values)
    assert relevant_facts(RULE_ID, pack, facts) == expected_relevant
    outcome = assess_rule(RULE_ID, pack, facts)
    assert outcome.outcome == OUTCOME_OF[expected_value]
    assert tuple(sorted(q.fact for q in outcome.questions)) == expected_relevant


# ---- The register's model. table -------------------------------------------------------------


def register_model_rows() -> dict[str, str]:
    """Fact string -> Memo label cell, for each row of the register's '## model.' table."""
    text = REGISTER.read_text(encoding="utf-8")
    match = re.search(r"^## model\.\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert match, "section model. not found in the register"
    labels: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if line.startswith("| `"):
            cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
            labels[cells[0].strip("`")] = cells[6]
    return labels


def test_register_model_rows_equal_eu_specs() -> None:
    """The register's model. rows are exactly the EU_FACT_SPECS facts, and each Memo label
    cell equals its spec's memo_label."""
    rows = register_model_rows()
    assert sorted(rows) == sorted(spec.fact for spec in EU_FACT_SPECS)
    for spec in EU_FACT_SPECS:
        assert rows[spec.fact] == spec.memo_label, spec.fact

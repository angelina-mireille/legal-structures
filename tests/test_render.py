"""Tests for src/core/render.py and src/core/templates.py: renderers (C6, D19-D25).

Every rule and fact here is synthetic (regimes TEST and TEST-B, example.org URLs,
"test." fact names). Expected values are written out literally, never computed by the
code under test. Snapshots in tests/snapshots/ are compared byte for byte; a missing or
different snapshot fails. They are created once by a one-off command that calls
write_snapshots (not a test option), then reviewed by hand.
"""

import json
import re
import shutil
import tempfile
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_no_source_names import search_terms
from test_present import build_memo_presented, build_result_presented
from test_product_x_eu import build_product_x_eu_memo, build_product_x_eu_result
from test_product_x_regimes import (
    build_product_x_three_regime_memo,
    build_product_x_three_regime_result,
)
from test_product_x_report import build_product_x_report
from test_product_x_rules import TODAY as PRODUCT_X_TODAY
from test_product_x_rules import build_product_x_dhs_memo, build_product_x_dhs_result
from test_report import build_report_small

from core import templates
from core.diff import SubjectDiff, diff_subjects
from core.divergence import DivergenceTable, divergence_table
from core.evaluator import Fact, TriValue
from core.outcomes import Direction, Outcome, Reason, UnsettledBasis, unsettled_basis
from core.presentation import Presentation
from core.render import RenderError, outcome_text, render_json, render_memo, render_result_json
from core.results import SubjectResult, assess_subject
from core.rules import RulePack, load_rule_pack

TODAY = date(2026, 11, 24)
LAST_VERIFIED = date(2026, 11, 1)
STALE_VERIFIED = date(2026, 7, 1)
AS_OF = date(2026, 6, 1)
EFFECTIVE_FROM = date(2026, 1, 1)
FIXTURE_SOURCES = Path(__file__).resolve().parent / "fixtures" / "rules" / "sources"
SNAPSHOTS = Path(__file__).resolve().parent / "snapshots"
SOURCE_URL = "https://example.org/test-source-1"
ZERO_HASH = "sha256:" + "0" * 64
SUBJECT = "TEST-SUBJ-001"
KIND = "model"
BASIS = "synthetic test fixture"

T = TriValue.TRUE
F = TriValue.FALSE
U = TriValue.UNKNOWN

CLOCK_30 = {"amount": 30, "unit": "calendar_days", "trigger": "the test event occurs"}
CLOCK_72 = {"amount": 72, "unit": "hours", "trigger": "the test notice is received"}

DISCLAIMER = (
    "Prototype analysis, not legal advice. Each line follows from the rules and facts"
    " supplied. Where the interpretations of a rule differ, v0 prefers none of them."
)
NO_AGGREGATION = "Regimes are shown side by side. This memo draws no conclusion across regimes."
NO_DECISIVE_TEXT = (
    "No single fact is decisive: removing any one fact alone would not change the result."
)


# ---- Helpers (local copies of tests/test_diff.py helpers, extended) ------------------


def fact_of(value: TriValue, grade: str = "verified") -> Fact:
    """A Fact: TRUE/FALSE get the grade; UNKNOWN gets no grade."""
    if value is U:
        return Fact(value=U, grade=None)
    return Fact(value=value, grade=grade)


def f_(name: str, min_grade: str | None = None) -> dict[str, Any]:
    """A fact leaf as a rule-file dict."""
    return {"fact": name} if min_grade is None else {"fact": name, "min_grade": min_grade}


def all_(*children: dict[str, Any]) -> dict[str, Any]:
    """An all-expression as a rule-file dict."""
    return {"all": list(children)}


def any_(*children: dict[str, Any]) -> dict[str, Any]:
    """An any-expression as a rule-file dict."""
    return {"any": list(children)}


def readings(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, Any]]:
    """Two interpretations, narrow and broad (in that file order), with the given triggers."""
    return [
        {"id": "narrow", "summary": "Synthetic narrow summary for tests.", "trigger": a},
        {"id": "broad", "summary": "Synthetic broad summary for tests.", "trigger": b},
    ]


def rule_dict(
    rule_id: str,
    trigger: dict[str, Any] | None = None,
    *,
    title: str = "Synthetic render test rule",
    binding: str | None = None,
    interpretations: list[dict[str, Any]] | None = None,
    unless: list[str] | None = None,
    clock: dict[str, Any] | None = None,
    applies_to: str = "model",
    law_status: str = "in_force",
    regime: str = "TEST",
    effective: dict[str, Any] | None = None,
    verification_status: str = "verified",
    last_verified: date = LAST_VERIFIED,
) -> dict[str, Any]:
    """A minimal synthetic TEST- rule as a dict, with title, verification and effective."""
    rule: dict[str, Any] = {
        "id": rule_id,
        "version": "1.0.0",
        "regime": regime,
        "title": title,
        "law_status": law_status,
        "applies_to": applies_to,
        "binding": binding,
        "effect": "TEST_EFFECT",
        "unless": unless or [],
        "citation": {
            "primary": "Test Source s. 1",
            "source_id": "test-source-1",
            "source_url": SOURCE_URL,
            "pinpoint_quote_hash": ZERO_HASH,
        },
        "verification": {
            "status": verification_status,
            "last_verified": last_verified,
            "verified_by": "user",
        },
        "clock": clock,
        "effective": (
            effective if effective is not None else {"from": EFFECTIVE_FROM, "basis": BASIS}
        ),
    }
    if interpretations is not None:
        rule["interpretations"] = interpretations
    else:
        rule["trigger"] = trigger
    return rule


def write_pack(tmp_path: Path, rules: list[dict[str, Any]]) -> RulePack:
    """Write rules into a fresh folder under tmp_path, copy the source record, load the pack."""
    base = Path(tempfile.mkdtemp(dir=tmp_path))
    rules_dir = base / "rules"
    rules_dir.mkdir()
    sources_dir = base / "sources"
    shutil.copytree(FIXTURE_SOURCES, sources_dir)
    for rule in rules:
        text = yaml.safe_dump(rule, sort_keys=False)
        (rules_dir / f"{rule['id']}.yaml").write_text(text, encoding="utf-8")
    return load_rule_pack(rules_dir, sources_dir, TODAY)


def sections(memo: str) -> dict[str, list[str]]:
    """The statement lines of each rule section, without its sub-headings and blank lines,
    keyed by the id in its "### [id]" heading."""
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in memo.split("\n"):
        heading = re.match(r"^### \[([A-Z][A-Z0-9-]+)\] ", line)
        if heading:
            current = found.setdefault(heading.group(1), [])
        elif line.startswith("#### "):
            continue
        elif line.startswith("#"):
            current = None
        elif line and current is not None:
            current.append(line)
    return found


# ---- memo_full: two regimes, every outcome template ------------------------------------

FULL_RULES: list[dict[str, Any]] = [
    # Top level, regime TEST.
    rule_dict(
        "TEST-APPLY-001",
        all_(f_("test.a1"), f_("test.a2")),
        title="Synthetic rule that applies",
        clock=CLOCK_30,
        unless=["TEST-EXA-001"],
    ),
    rule_dict(
        "TEST-ANY-001",
        any_(f_("test.o1"), f_("test.o2")),
        title="Synthetic rule met in two ways",
    ),
    rule_dict(
        "TEST-COND-001",
        f_("test.c1"),
        title="Synthetic conditional rule (applies if confirmed)",
        clock=CLOCK_72,
        unless=["TEST-EXE-001"],
    ),
    rule_dict(
        "TEST-COND-002",
        f_("test.c2"),
        title="Synthetic conditional rule (does not apply if confirmed)",
    ),
    rule_dict(
        "TEST-EXEMPT-001",
        f_("test.x1"),
        title="Synthetic rule under an applying exemption",
        unless=["TEST-EXB-001", "TEST-EXN-001"],
    ),
    rule_dict(
        "TEST-INSUF-001",
        all_(f_("test.i1"), f_("test.i2", "documented")),
        title="Synthetic rule with open questions",
        unless=["TEST-EXD-001"],
        verification_status="secondary",
    ),
    rule_dict(
        "TEST-NOTBOUND-001",
        f_("test.nb1"),
        title="Synthetic rule whose binding condition fails",
        binding="TEST-BIND-001",
    ),
    rule_dict(
        "TEST-UNRES-001",
        f_("test.u1"),
        title="Synthetic rule with an unsettled binding condition",
        binding="TEST-BIND-002",
        last_verified=STALE_VERIFIED,
    ),
    # Top level, regime TEST-B.
    rule_dict(
        "TEST-B-AGREE-001",
        title="Synthetic rule whose interpretations agree",
        interpretations=readings(f_("test.ra1"), f_("test.ra2")),
        regime="TEST-B",
        effective={"from": EFFECTIVE_FROM, "to": date(2027, 1, 1), "basis": BASIS},
    ),
    rule_dict(
        "TEST-B-SPLIT-001",
        title="Synthetic rule whose interpretations differ",
        interpretations=readings(f_("test.rs1"), f_("test.rs2")),
        clock=CLOCK_30,
        regime="TEST-B",
        effective={"from": EFFECTIVE_FROM, "published": date(2026, 7, 1), "basis": BASIS},
    ),
    rule_dict(
        "TEST-B-LATER-001",
        f_("test.l1"),
        title="Synthetic rule not yet in effect",
        regime="TEST-B",
        effective={"from": date(2026, 9, 1), "basis": BASIS},
    ),
    rule_dict(
        "TEST-B-PROP-001",
        f_("test.p1"),
        title="Synthetic proposed rule",
        regime="TEST-B",
        law_status="proposed",
        effective={},
    ),
    # Helpers (binding and unless targets), regime TEST.
    rule_dict("TEST-EXA-001", f_("test.ea1"), unless=["TEST-CB-001"]),
    rule_dict("TEST-CB-001", f_("test.cb1")),
    rule_dict("TEST-EXB-001", f_("test.eb1"), verification_status="secondary"),
    rule_dict("TEST-EXE-001", f_("test.ee1")),
    rule_dict("TEST-EXN-001", f_("test.en1")),
    rule_dict("TEST-EXD-001", all_(f_("test.ed1"), f_("test.ed2", "verified"))),
    rule_dict("TEST-BIND-001", f_("test.b1")),
    rule_dict("TEST-BIND-002", f_("test.b2")),
]

# Not supplied: test.x1, test.ed1, test.nb1, test.b2, test.l1, test.p1.
FULL_FACTS: dict[str, Fact] = {
    "test.a1": fact_of(T),
    "test.a2": fact_of(T, "documented"),
    "test.b1": fact_of(F),
    "test.c1": fact_of(T, "suspected"),
    "test.c2": fact_of(F, "suspected"),
    "test.cb1": fact_of(T, "suspected"),
    "test.ea1": fact_of(T),
    "test.eb1": fact_of(T),
    "test.ed2": fact_of(T, "documented"),
    "test.ee1": fact_of(T, "suspected"),
    "test.en1": fact_of(F),
    "test.i1": fact_of(U),
    "test.i2": fact_of(T, "declared"),
    "test.o1": fact_of(T),
    "test.o2": fact_of(T),
    "test.ra1": fact_of(T),
    "test.ra2": fact_of(T),
    "test.rs1": fact_of(T),
    "test.rs2": fact_of(F),
    "test.u1": fact_of(F),
}


def full_case(tmp_path: Path) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The memo_full result, pack and facts (include_proposed False)."""
    pack = write_pack(tmp_path, FULL_RULES)
    result = assess_subject(SUBJECT, KIND, pack, FULL_FACTS, as_of=AS_OF)
    return result, pack, FULL_FACTS


# ---- Small cases --------------------------------------------------------------------------

SMALL_RULES: list[dict[str, Any]] = [
    rule_dict("TEST-SMALL-001", f_("test.s1"), title="Synthetic small rule"),
    rule_dict(
        "TEST-PROP-002",
        f_("test.p2"),
        title="Synthetic small proposed rule",
        law_status="proposed",
        effective={},
    ),
]
SMALL_FACTS: dict[str, Fact] = {"test.s1": fact_of(T)}
SMALL_FACTS_WITH_PROPOSED: dict[str, Fact] = {"test.p2": fact_of(T), "test.s1": fact_of(T)}


def small_proposed_case(tmp_path: Path) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The memo_small result (include_proposed True), pack and facts."""
    pack = write_pack(tmp_path, SMALL_RULES)
    result = assess_subject(
        SUBJECT, KIND, pack, SMALL_FACTS_WITH_PROPOSED, as_of=AS_OF, include_proposed=True
    )
    return result, pack, SMALL_FACTS_WITH_PROPOSED


def small_case(tmp_path: Path) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The result_small result (include_proposed False), pack and facts."""
    pack = write_pack(tmp_path, SMALL_RULES)
    result = assess_subject(SUBJECT, KIND, pack, SMALL_FACTS, as_of=AS_OF)
    return result, pack, SMALL_FACTS


def small_diff(tmp_path: Path) -> SubjectDiff:
    """test.s1 TRUE before and FALSE after, same date: TEST-SMALL-001 flips."""
    pack = write_pack(tmp_path, SMALL_RULES)
    return diff_subjects(
        SUBJECT,
        KIND,
        pack,
        {"test.s1": fact_of(T)},
        {"test.s1": fact_of(F)},
        as_of_before=AS_OF,
        as_of_after=AS_OF,
    )


def small_divergence(tmp_path: Path) -> DivergenceTable:
    """The divergence table of the result_small result."""
    result, pack, _ = small_case(tmp_path)
    return divergence_table(result, pack)


# ---- Snapshot outputs -------------------------------------------------------------------


def build_memo_full(tmp_path: Path) -> str:
    """memo_full.md."""
    return render_memo(*full_case(tmp_path))


def build_memo_small(tmp_path: Path) -> str:
    """memo_small.md."""
    return render_memo(*small_proposed_case(tmp_path))


def build_result_small(tmp_path: Path) -> str:
    """result_small.json."""
    return render_result_json(*small_case(tmp_path))


def build_diff_small(tmp_path: Path) -> str:
    """diff_small.json."""
    return render_json(small_diff(tmp_path))


def build_divergence_small(tmp_path: Path) -> str:
    """divergence_small.json."""
    return render_json(small_divergence(tmp_path))


# ---- memo_capped: a capped rule and a capped exemption (DS4c-0) -------------------------

CAPPED_K = tuple(f"test.k{i:02d}" for i in range(1, 14))
CAPPED_X = tuple(f"test.x{i:02d}" for i in range(1, 14))


def repeat13(names: tuple[str, ...]) -> dict[str, Any]:
    """all(n01..n12, n13, n13): 13 distinct facts, the 13th in two leaves."""
    return all_(*(f_(n) for n in names), f_(names[12]))


CAPPED_RULES: list[dict[str, Any]] = [
    rule_dict("TEST-CAP-001", repeat13(CAPPED_K), title="Synthetic rule past the relevance cap"),
    rule_dict(
        "TEST-CAP-002",
        f_("test.alpha"),
        title="Synthetic rule with an exemption past the relevance cap",
        unless=["TEST-CAP-X"],
    ),
    rule_dict("TEST-CAP-X", repeat13(CAPPED_X)),
]
CAPPED_FACTS: dict[str, Fact] = {"test.alpha": fact_of(T)}


def capped_case(tmp_path: Path) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The memo_capped result, pack and facts."""
    pack = write_pack(tmp_path, CAPPED_RULES)
    result = assess_subject(SUBJECT, KIND, pack, CAPPED_FACTS, as_of=AS_OF)
    return result, pack, CAPPED_FACTS


def build_memo_capped(tmp_path: Path) -> str:
    """memo_capped.md."""
    return render_memo(*capped_case(tmp_path))


# ---- memo_guidance: law_status "guidance" (DS5b-base) -----------------------------------
# Built from tests/fixtures/rules/guidance/pack/, not from tests/fixtures/rules/pack/, so
# the other snapshots stay byte-identical. Kept out of OUTPUTS so write_snapshots does not
# rewrite them; written once by a one-off call to build_memo_guidance.

GUIDANCE_PACK = Path(__file__).resolve().parent / "fixtures" / "rules" / "guidance" / "pack"
GUIDANCE_FACTS: dict[str, Fact] = {
    "test.guide_a": fact_of(T),
    "test.guide_b": fact_of(T),
    "test.guide_bind": fact_of(T),
}


def build_memo_guidance(tmp_path: Path) -> str:
    """memo_guidance.md: the guidance fixture pack, assessed as of AS_OF."""
    pack = load_rule_pack(GUIDANCE_PACK, FIXTURE_SOURCES, TODAY)
    result = assess_subject(SUBJECT, KIND, pack, GUIDANCE_FACTS, as_of=AS_OF)
    return render_memo(result, pack, GUIDANCE_FACTS)


# ---- memo_interpretations: interpretations, counsel flags and dates (DS6b) --------------
# Built from tests/fixtures/rules/interpretations/pack/ (synthetic, regime TEST).

INTERPRETATIONS_PACK = (
    Path(__file__).resolve().parent / "fixtures" / "rules" / "interpretations" / "pack"
)
# Not supplied: test.k01-test.k13, test.t3.
INTERPRETATIONS_FACTS: dict[str, Fact] = {
    "test.a1": fact_of(T, "declared"),
    "test.a2": fact_of(F, "suspected"),
    "test.c1": fact_of(T),
    "test.c2": fact_of(T, "suspected"),
    "test.d1": fact_of(F),
    "test.d2": fact_of(T),
    "test.d3": fact_of(T),
    "test.g1": fact_of(T),
    "test.g2": fact_of(T),
    "test.p1": fact_of(T),
    "test.t1": fact_of(T),
    "test.t2": fact_of(F),
}


def interpretations_case(
    tmp_path: Path,
) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The memo_interpretations result, pack and facts (tmp_path unused)."""
    pack = load_rule_pack(INTERPRETATIONS_PACK, FIXTURE_SOURCES, TODAY)
    result = assess_subject(SUBJECT, KIND, pack, INTERPRETATIONS_FACTS, as_of=AS_OF)
    return result, pack, INTERPRETATIONS_FACTS


def build_memo_interpretations(tmp_path: Path) -> str:
    """memo_interpretations.md."""
    return render_memo(*interpretations_case(tmp_path))


OUTPUTS: dict[str, Callable[[Path], str]] = {
    "memo_full.md": build_memo_full,
    "memo_small.md": build_memo_small,
    "result_small.json": build_result_small,
    "diff_small.json": build_diff_small,
    "divergence_small.json": build_divergence_small,
    "memo_capped.md": build_memo_capped,
    "product_x_dhs_memo.md": build_product_x_dhs_memo,
    "product_x_dhs_result.json": build_product_x_dhs_result,
    "product_x_eu_memo.md": build_product_x_eu_memo,
    "product_x_eu_result.json": build_product_x_eu_result,
    "memo_interpretations.md": build_memo_interpretations,
    "memo_presented.md": build_memo_presented,
    "result_presented.json": build_result_presented,
    "product_x_three_regime_memo.md": build_product_x_three_regime_memo,
    "product_x_three_regime_result.json": build_product_x_three_regime_result,
    "report_small.md": build_report_small,
    "product_x_report.md": build_product_x_report,
}


def write_snapshots(tmp_dir: str) -> None:
    """One-off: write every snapshot from the renderer (D24). Not called by any test."""
    SNAPSHOTS.mkdir(exist_ok=True)
    for name, build in OUTPUTS.items():
        (SNAPSHOTS / name).write_bytes(build(Path(tmp_dir)).encode("utf-8"))


# ---- 1. Snapshots ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(OUTPUTS))
def test_snapshot(name: str, tmp_path: Path) -> None:
    """Each output equals its snapshot byte for byte; a missing snapshot fails."""
    path = SNAPSHOTS / name
    assert path.is_file(), f"missing snapshot {path}"
    assert OUTPUTS[name](tmp_path).encode("utf-8") == path.read_bytes()


def test_memo_guidance_snapshot(tmp_path: Path) -> None:
    """memo_guidance.md equals the rendered guidance memo byte for byte; missing fails."""
    path = SNAPSHOTS / "memo_guidance.md"
    assert path.is_file(), f"missing snapshot {path}"
    assert build_memo_guidance(tmp_path).encode("utf-8") == path.read_bytes()


# ---- 2. Templates: exact wording and coverage -----------------------------------------------

EXPECTED_TEMPLATES: dict[str, str] = {
    "TITLE": "# Assessment of {subject_id} ({subject_kind}) as of {as_of}",
    "DISCLAIMER": DISCLAIMER,
    "NO_AGGREGATION": NO_AGGREGATION,
    "REGIME_HEADING": "## Regime {regime}",
    "RULE_HEADING": "### [{id}] {title}",
    "NOT_IN_EFFECT_HEADING": "## Not in effect on {as_of}",
    "PROPOSED_HEADING": "## Proposed law not assessed",
    # DS6c3: the headings of a rule section's groups.
    "HEADING_WARNINGS": "#### Warnings",
    "HEADING_RESULT": "#### Result",
    "HEADING_DECISIVE": "#### Decisive facts",
    "HEADING_OPEN_POINTS": "#### Open points",
    "HEADING_EXEMPTIONS": "#### Exemptions",
    "HEADING_NOTES": "#### Notes on the facts",
    "HEADING_ROUTES": "#### Routes that no fact found true explains",
    "HEADING_COUNSEL_FLAGS": "#### Counsel flags",
    "HEADING_SOURCE": "#### Source and dates",
    "RESULT": "- [{id}] Result: {label}. {sentence}",
    "LABEL_APPLIES": "APPLIES",
    "SENTENCE_APPLIES": "On the facts supplied, the conditions of this rule are met.",
    "LABEL_TEST_NOT_MET": "DOES_NOT_APPLY (TEST_NOT_MET)",
    "SENTENCE_TEST_NOT_MET": "On the facts supplied, the conditions of this rule are not met.",
    "LABEL_NOT_BOUND": "DOES_NOT_APPLY (NOT_BOUND)",
    "SENTENCE_NOT_BOUND": (
        "On the facts supplied, the binding condition in [{binding_id}] is not met, so v0"
        " does not assess the other conditions of this rule."
    ),
    "LABEL_EXEMPT": "DOES_NOT_APPLY (EXEMPT)",
    "SENTENCE_EXEMPT": (
        "On the facts supplied, an exemption applies ({exempted_by}), so this rule does not apply."
    ),
    "LABEL_APPLIES_IF_CONFIRMED": "CONDITIONAL (APPLIES_IF_CONFIRMED)",
    "SENTENCE_APPLIES_IF_CONFIRMED": (
        "The result rests on facts graded only as suspected. If they are confirmed,"
        " the conditions of this rule are met."
    ),
    "LABEL_DOES_NOT_APPLY_IF_CONFIRMED": "CONDITIONAL (DOES_NOT_APPLY_IF_CONFIRMED)",
    "SENTENCE_DOES_NOT_APPLY_IF_CONFIRMED": (
        "The result rests on facts graded only as suspected. If they are confirmed,"
        " the conditions of this rule are not met."
    ),
    "LABEL_INSUFFICIENT_FACTS": "INSUFFICIENT_FACTS",
    "SENTENCE_INSUFFICIENT_FACTS": (
        "The facts supplied are insufficient to assess this rule. The open points are listed below."
    ),
    "LABEL_UNSETTLED": "UNSETTLED",
    "SENTENCE_UNSETTLED_DECIDED_DIFFER": (
        "On the facts supplied, the interpretations of this rule do not all give the same result."
        " The result and summary of each interpretation are listed below, followed by any decisive"
        " facts and open points for each. v0 expresses no view on the questions of interpretation"
        " on which the summaries differ."
    ),
    "SENTENCE_UNSETTLED_PARTLY_OPEN": (
        "The facts supplied show, under at least one interpretation of this rule, whether its"
        " conditions are met. Under at least one other, they are insufficient to assess the rule,"
        " or the result under that interpretation rests on facts graded only as suspected. The"
        " result and summary of each interpretation are listed below, followed by any decisive"
        " facts and open points for each. If the open points are resolved, the interpretations"
        " could give the same result or different results. If they give different results, v0"
        " expresses no view on the questions of interpretation on which the summaries differ."
    ),
    "SENTENCE_UNSETTLED_ALL_OPEN": (
        "The facts supplied do not show, under any interpretation of this rule, whether its"
        " conditions are met: under each, they are insufficient to assess the rule, or the result"
        " rests on facts graded only as suspected. The interpretations' results are not all the"
        " same. The result and summary of each interpretation are listed below, followed by any"
        " decisive facts and open points for each. If the open points are resolved, the"
        " interpretations could give the same result or different results. If they give different"
        " results, v0 expresses no view on the questions of interpretation on which the summaries"
        " differ."
    ),
    "BASE_UNDER_EXEMPTION": (
        "- [{id}] Without the exemption, the result would be {base_label}: {base_sentence}"
    ),
    "BINDING_UNRESOLVED": (
        "- [{id}] The facts supplied do not show whether [{binding_id}] binds the subject."
        " Either way, the conditions of this rule are not met."
    ),
    "INTERPRETATION": "- [{id}] {Name} interpretation: {label}.",
    "INTERPRETATION_SUMMARY": "- [{id}] Summary of the {name} interpretation: {summary}",
    "INTERPRETATION_DECISIVE": (
        "- [{id}] Decisive facts under the {name} interpretation (removing any one would"
        " change its result): {facts}."
    ),
    "INTERPRETATION_NO_DECISIVE": (
        "- [{id}] No single fact is decisive under the {name} interpretation: removing any"
        " one fact alone would not change its result."
    ),
    "INTERPRETATION_RELEVANCE_CAPPED": (
        "- [{id}] Under the {name} interpretation, v0 did not narrow this list: it shows"
        " every unknown fact the interpretation reads, not only those that could change its"
        " result."
    ),
    "INTERPRETATION_FACTS_TO_CONFIRM": (
        "- [{id}] Facts to confirm under the {name} interpretation: {facts}."
    ),
    "INTERPRETATION_QUESTION_MISSING": (
        "- [{id}] Missing fact under the {name} interpretation: {fact}."
    ),
    "INTERPRETATION_QUESTION_STRONGER": (
        "- [{id}] Stronger evidence needed under the {name} interpretation for {fact}: the"
        " interpretation requires at least {required}."
    ),
    "INTERPRETATIONS_AGREE": "- [{id}] Every interpretation of this rule gives this result.",
    "DECISIVE": "- [{id}] Decisive facts (removing any one would change the result): {facts}.",
    "NO_DECISIVE": "- [{id}] " + NO_DECISIVE_TEXT,
    "DECISIVE_NONE_ALL_INTERPRETATIONS": (
        "- [{id}] No single fact is decisive under every interpretation."
    ),
    "RELEVANCE_CAPPED": (
        "- [{id}] v0 did not narrow this list: it shows every unknown fact the rule reads,"
        " not only those that could change the result."
    ),
    "FACTS_TO_CONFIRM": "- [{id}] Facts to confirm: {facts}.",
    "QUESTION_MISSING": "- [{id}] Missing fact: {fact}.",
    "QUESTION_STRONGER": (
        "- [{id}] Stronger evidence needed for {fact}: this rule requires at least {required}."
    ),
    "EXEMPTION_APPLIED": "- [{id}] Exemption [{ex_id}] applies on the facts supplied.",
    "EXEMPTION_NOT_APPLYING": "- [{id}] Exemption [{ex_id}] does not apply on the facts supplied.",
    "EXEMPTION_UNRESOLVED": (
        "- [{id}] Exemption [{ex_id}] is not resolved on the facts supplied ({ex_label}),"
        " so it is not treated as applying."
    ),
    "EXEMPTION_D6A_LABEL": "APPLIES, but an exemption to it is open",
    "EXEMPTION_LABEL_CONDITIONAL": "CONDITIONAL",
    "EXEMPTION_RELEVANCE_CAPPED": (
        "- [{id}] For exemption [{ex_id}], v0 did not narrow this list: it shows every unknown"
        " fact the exemption reads, not only those that could change its result."
    ),
    "EXEMPTION_OPEN_MISSING": "- [{id}] Open point for exemption [{ex_id}]: missing fact {fact}.",
    "EXEMPTION_OPEN_STRONGER": (
        "- [{id}] Open point for exemption [{ex_id}]: stronger evidence needed for {fact};"
        " at least {required} is required."
    ),
    "EXEMPTION_OPEN_CONFIRM": "- [{id}] Open point for exemption [{ex_id}]: confirm {fact}.",
    "CLOCK": "- [{id}] Clock: {amount} {unit} after {trigger}. {note}",
    "CLOCK_IF_CONFIRMED": (
        " Shown because the conditions of this rule are met if the facts to confirm are confirmed."
    ),
    "CLOCK_UNDER_INTERPRETATIONS": (
        " Shown because this rule's conditions are met, or would be met if confirmed, under"
        " these interpretations: {interpretations}."
    ),
    "IN_FORCE_UNPUBLISHED": "- [{id}] In force on {as_of} but not published until {published}.",
    "COUNSEL_FLAG": "- [{id}] Counsel flag {flag_id}: {text}",
    "PROPOSED_ASSESSED": (
        "- [{id}] Proposed law, not in force; assessed because proposed rules were included."
    ),
    "GUIDANCE_NOT_BINDING": (
        "- [{id}] This rule is based on guidance that describes itself as not binding."
        " v0 expresses no view on the legal effect of that guidance."
    ),
    "SOURCE": (
        "- [{id}] Source: {primary}, {source_url} (source record `{source_id}`). Verification:"
        " {status}, last checked {last_verified}."
    ),
    "EFFECTIVE": "- [{id}] In effect from {from}. Basis for the dates: {basis}",
    "EFFECTIVE_UNTIL": (
        "- [{id}] In effect from {from} until, but not including, {to}."
        " Basis for the dates: {basis}"
    ),
    "EFFECTIVE_NONE": "- [{id}] No effective date recorded (proposed law).",
    "WARNING": "- [{id}] Warning {code}: {message}",
    "HELPER_WARNING": (
        "- [{id}] Warning {code} on [{helper_id}], which this rule relies on: {message}"
    ),
    "NOT_IN_EFFECT": "- [{id}] Not in effect on {as_of}; not assessed.",
    "EXCLUDED_PROPOSED": "- [{id}] Proposed law; not assessed (proposed rules were not included).",
    "FACT_STATED": "{name} ({value}, {grade})",
    "FACT_UNKNOWN": "{name} (UNKNOWN)",
    "FACT_NOT_SUPPLIED": "{name} (not supplied)",
    "ID_REF": "[{id}]",
    "LIST_SEPARATOR": ", ",
    # DS6c1: used only with a presentation.
    "PRESENTED_FACT_STATED": "F{n} {label} ({value}, {grade})",
    "PRESENTED_FACT_UNKNOWN": "F{n} {label} (UNKNOWN)",
    "PRESENTED_FACT_NOT_SUPPLIED": "F{n} {label} (not supplied)",
    "DECISIVE_ITEM": "- [{id}] Decisive fact (removing it would change the result): {fact}.",
    "INTERPRETATION_DECISIVE_ITEM": (
        "- [{id}] Decisive fact under the {name} interpretation (removing it would change its"
        " result): {fact}."
    ),
    "FACT_TO_CONFIRM_ITEM": "- [{id}] Fact to confirm: {fact}.",
    "INTERPRETATION_FACT_TO_CONFIRM_ITEM": (
        "- [{id}] Fact to confirm under the {name} interpretation: {fact}."
    ),
    "NOTES_FOR": "- [{id}] Notes for {fact}:",
    "NOTE_RESTS_ON": "- [{id}] Rests on: {role_label} (excluded-source record `{record_id}`).",
    "NOTE_PATH_ONE": "- [{id}] Path (1 link): {route}.",
    "NOTE_PATH_MANY": "- [{id}] Path ({n} links): {route}.",
    "NOTE_MATCH_BASIS": "- [{id}] Match basis for {fact}: {basis}.",
    "NOTE_LEGAL_GAP": "- [{id}] Open question of law (not a gap in the facts). {label}",
    "NOTE_FACT_GAP": "- [{id}] Gap in the facts (not an open question of law). {label}",
    "NOTE_FLAG_FACT": "- [{id}] Fact named in a counsel flag below: {fact}.",
    "NOTE_COUNSEL_FLAG": "- [{id}] Counsel flag {flag_id}, for {facts}: {text}",
    "ROUTES_NONE": "- [{id}] Routes to {target} that no fact found true explains: none.",
    "ROUTES_LISTED": (
        "- [{id}] Routes to {target} that no fact found true explains: {n}, listed at the end of"
        " regime {regime}."
    ),
    "ROUTES_LISTED_TRUNCATED": (
        "- [{id}] Routes to {target} that no fact found true explains: v0 stopped after {max}"
        " routes, which are listed at the end of regime {regime}; others may exist."
    ),
    "REGIME_ROUTES_HEADING": "### Regime {regime}: routes that no fact found true explains",
    "REGIME_ROUTE": "- Route to {target} that no fact found true explains: {route}.",
    "REGIME_ROUTES_TRUNCATED": (
        "- Routes to {target} that no fact found true explains: v0 stopped after {max} routes;"
        " others may exist."
    ),
    "ROUTE_TARGET": "{role_label} (excluded-source record `{record_id}`)",
    "LINK_RECORDED": "{a} -[{label}]-> {b}",
    "LINK_AGAINST": "{a} <-[{label}]- {b}",
    "LINK_MEANS": '{kind}: "{means}"',
    "LINK_THROUGH": "{label}; through {ids}",
    # DS6c3: fact numbers and the facts list.
    "FACT_NUMBER": "F{n}",
    "FACTS_LIST_HEADING": "## Facts referred to in this memo",
    "FACTS_LIST_INTRO": (
        "Fact numbers are used only in this memo. The JSON output identifies each fact by the"
        " identifier shown in backticks."
    ),
    "FACTS_LIST_STATED": "- F{n} {label} ({value}, {grade}): `{fact}`.",
    "FACTS_LIST_UNKNOWN": "- F{n} {label} (UNKNOWN): `{fact}`.",
    "FACTS_LIST_NOT_SUPPLIED": "- F{n} {label} (not supplied): `{fact}`.",
    # DS6d1: counsel flags shared within a regime.
    "REGIME_FLAGS_HEADING": "### Regime {regime}: counsel flags on more than one rule",
    "REGIME_COUNSEL_FLAG": "- Counsel flag {flag_id}, on {rules}: {text}",
    "FLAGS_LISTED": "- [{id}] Counsel flags listed at the end of regime {regime}: {flags}.",
    "AND_SEPARATOR": " and ",
    # DS6d3: the Product X report (copied by script from the approved texts).
    "REPORT_TITLE": "# Assessments of Product X (synthetic example) as of {as_of}",
    "REPORT_NO_AGGREGATION": (
        "Regimes are shown side by side. This report draws no conclusion across regimes."
    ),
    "REPORT_SCOPE": (
        "Product X, its graph and its matches to the excluded-source records are synthetic; the"
        " rules and records come from the public sources each memo cites. The software product-x"
        " is assessed under three US regimes, and the model component-m under one EU rule; they"
        " are different subjects. Each result is what v0's interpretations of the rules produce"
        " on the facts supplied, not a conclusion on how the rules apply."
    ),
    "REPORT_HEADLINE_HEADING": "## Three lineages under two settings",
    "REPORT_SETTINGS_HEADING": "## The base case under each setting",
    "REPORT_DISAGREEMENTS_HEADING": "## Rules on which the interpretations give different results",
    "REPORT_VARIANTS_HEADING": "## Changes from the base case",
    "REPORT_MODEL_HEADING": "## The model subject: component-m under the EU rule",
    "REPORT_KNOWN_REGIMES_HEADING": "## Known regimes not built in v0",
    "REPORT_FACTS_LIST_HEADING": "## Facts referred to in this report",
    "REPORT_HEADLINE_FIRST_COLUMN": "Lineage",
    "REPORT_HEADLINE_COLUMN": "[{rule_id}] ({setting})",
    "REPORT_SETTINGS_FIRST_COLUMN": "Rule",
    "REPORT_CELL_UNSETTLED": "UNSETTLED (U{n})",
    "REPORT_LEGEND_AGENCY_IT_NOTE": (
        "`agency-it` is the setting of the DHS-only runs; for the DHS rules, its results on the"
        " base case are the same as under `civilian` (checked by a test in v0)."
    ),
    "REPORT_BOUNDARY_NOTE": (
        "civilian-nss and defense-sci are boundary settings: each is recorded to show which rules"
        ' bind there. For defense-sci, see also the DNI row under "Known regimes not built in'
        ' v0".'
    ),
    "REPORT_RUN": "{scenario}, {records}, {setting}",
    "REPORT_RUN_EU": "{scenario}, EU rule",
    "REPORT_DISAGREEMENTS_INTRO": (
        "Each table shows, for one rule in one run, which facts are decisive under each"
        " interpretation (removing one would change that interpretation's result). The tables"
        " make no claim about which fact makes the interpretations differ."
    ),
    "REPORT_ENTRY_HEADING": "### U{n}: [{rule_id}] in {run}",
    "REPORT_ENTRY_RESULT": "- {Name} interpretation: {label}.",
    "REPORT_ENTRY_TABLE_HEADER": (
        "| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad"
        " interpretation |"
    ),
    "REPORT_ENTRY_DECISIVE_MARK": "yes",
    "REPORT_ENTRY_MISSING": "- Missing fact under the {name} interpretation: F{n} {label}.",
    "REPORT_VARIANTS_INTRO": (
        "Each variant changes its base as described. For each rule whose result changed, or whose"
        " result under an interpretation changed, the facts it refers to that changed are listed;"
        " the list makes no claim about which of them made the difference."
    ),
    "REPORT_VARIANT_HEADING": "### {variant_id}: {description}",
    "REPORT_VARIANT_BASE": "- Base: {run}.",
    "REPORT_VARIANT_CHANGED_RULE": "- [{rule_id}]: {base_label} in the base; {variant_label} here.",
    "REPORT_VARIANT_CHANGED_FACT": (
        "- Changed fact for [{rule_id}]: F{n} {label}: {base_state} in the base; {variant_state}"
        " here."
    ),
    "REPORT_VARIANT_NO_CHANGE": "- No rule's result changed.",
    "REPORT_VARIANT_HEADLINE_ROW": '- Results: the headline row "{row_label}".',
    "REPORT_MODEL_RUN": "- Run: base, EU rule.",
    "REPORT_MODEL_EU1_RUN": "- Run: eu1, EU rule (the base of eu8 and eu10).",
    "REPORT_MODEL_UNCHANGED": (
        "- component-m's EU result is the same in the direct, derived, listed-teacher and"
        " clause-b-chain scenarios (checked by a test in v0)."
    ),
    "REPORT_FACTS_LIST_INTRO": (
        "Fact numbers are used only in this report. A fact's value can differ between runs, so"
        " this list gives each fact's label and identifier only."
    ),
    "REPORT_FACTS_LIST_LINE": "- F{n} {label}: `{fact}`.",
    "REPORT_VARIANT_CHANGED_INTERPRETATION": (
        "- [{rule_id}], {name} interpretation: {base_label} in the base; {variant_label} here."
    ),
    "REPORT_FACT_STATE_KNOWN": "({value}, {grade})",
    "REPORT_FACT_STATE_UNKNOWN": "(UNKNOWN)",
    "REPORT_FACT_STATE_NOT_SUPPLIED": "(not supplied)",
}


def template_constants() -> dict[str, str]:
    """Every upper-case str constant defined in templates.py."""
    return {
        name: value
        for name, value in vars(templates).items()
        if name.isupper() and isinstance(value, str)
    }


def test_templates_worded_exactly() -> None:
    """templates.py holds exactly the approved constants, worded exactly (D22, T1-T6)."""
    assert template_constants() == EXPECTED_TEMPLATES


def test_every_template_appears_in_a_snapshot() -> None:
    """Each template, with its placeholders filled, appears in at least one memo snapshot."""
    text = "".join(
        (SNAPSHOTS / name).read_text(encoding="utf-8")
        for name in (
            "memo_full.md",
            "memo_small.md",
            "memo_capped.md",
            "memo_guidance.md",
            "memo_interpretations.md",
            "memo_presented.md",
            "report_small.md",
            "product_x_report.md",
        )
    )
    missing = []
    for name, template in template_constants().items():
        parts = re.split(r"\{[A-Za-z_]+\}", template)
        pattern = ".+?".join(re.escape(part) for part in parts)
        if not re.search(pattern, text):
            missing.append(name)
    assert missing == []


def test_no_memo_snapshot_contains_reading() -> None:
    """No memo snapshot contains "reading", case-insensitively (DS6b)."""
    found = [
        path.name
        for path in sorted(SNAPSHOTS.glob("*.md"))
        if "reading" in path.read_text(encoding="utf-8").lower()
    ]
    assert found == []


# ---- 3. Every statement carries its rule ID (the done-when) ----------------------------------

BOILERPLATE = (
    re.compile(r"^# Assessment of TEST-SUBJ-001 \(model\) as of 2026-06-01$"),
    re.compile("^" + re.escape(DISCLAIMER) + "$"),
    re.compile("^" + re.escape(NO_AGGREGATION) + "$"),
    re.compile(r"^## Regime [A-Z][A-Z0-9-]+$"),
)
NOT_IN_EFFECT_HEADING = "## Not in effect on 2026-06-01"
PROPOSED_HEADING = "## Proposed law not assessed"
# The headings of a rule section's groups, in order (DS6c3).
SUB_HEADINGS = (
    "#### Warnings",
    "#### Result",
    "#### Decisive facts",
    "#### Open points",
    "#### Exemptions",
    "#### Notes on the facts",
    "#### Routes that no fact found true explains",
    "#### Counsel flags",
    "#### Source and dates",
)

# The regime route list: its heading, one line per route, and the line of a cut-off role.
REGIME_ROUTES_HEADING = re.compile(
    r"^### Regime ([A-Z][A-Z0-9-]+): routes that no fact found true explains$"
)
REGIME_ROUTES_LINE = re.compile(
    r"^- (?:Route to \S.* \(excluded-source record `[^`]+`\) that no fact found true explains: \S.*"
    r"|Routes to \S.* \(excluded-source record `[^`]+`\) that no fact found true explains:"
    r" v0 stopped after [0-9]+ routes; others may exist)\.$"
)
# The regime block of shared counsel flags (DS6d1): its heading and one line per flag.
REGIME_FLAGS_HEADING = re.compile(
    r"^### Regime ([A-Z][A-Z0-9-]+): counsel flags on more than one rule$"
)
REGIME_FLAGS_LINE = re.compile(
    r"^- Counsel flag [a-z][a-z0-9_]*, on \[[A-Z][A-Z0-9-]+\](?:(?:, | and )\[[A-Z][A-Z0-9-]+\])*:"
    r" \S.*$"
)
FACTS_LIST_HEADING = "## Facts referred to in this memo"
FACTS_LIST_INTRO = (
    "Fact numbers are used only in this memo. The JSON output identifies each fact by the"
    " identifier shown in backticks."
)
# One facts-list line: number, label, value and grade, "(UNKNOWN)" or "(not supplied)", id.
FACTS_LIST_LINE = re.compile(
    r"^- F[1-9][0-9]* \S.* \((?:(?:TRUE|FALSE), [a-z]+|UNKNOWN|not supplied)\): `[a-z0-9_.]+`\.$"
)


def check_rule_ids(memo: str, not_in_effect: list[str], excluded: list[str]) -> None:
    """Every non-blank line is boilerplate, a rule heading, a sub-heading inside a rule
    section, a line of a regime block of shared counsel flags, of a regime route list or of
    the facts list, or starts with its rule's id (D21, amended in DS6c3 and DS6d1)."""
    regime: str | None = None
    in_routes = False  # inside a regime route list
    in_flags = False  # inside a regime block of shared counsel flags
    current: str | None = None
    listed: list[str] | None = None
    facts_line = 0  # the line of the facts list expected next; 0 outside it
    for line in memo.split("\n"):
        if not line or any(p.match(line) for p in BOILERPLATE):
            if line.startswith("## Regime "):
                current, listed, in_routes, in_flags = None, None, False, False
                regime = line.removeprefix("## Regime ")
            continue
        if line.startswith("#"):
            in_flags = False
        heading = re.match(r"^### \[([A-Z][A-Z0-9-]+)\] \S", line)
        if heading:
            current, listed, in_routes = heading.group(1), None, False
        elif flags := REGIME_FLAGS_HEADING.match(line):
            assert flags.group(1) == regime, line
            current, listed, in_routes, in_flags = None, None, False, True
        elif routes := REGIME_ROUTES_HEADING.match(line):
            assert routes.group(1) == regime, line
            current, listed, in_routes = None, None, True
        elif line.startswith("#### "):
            assert current is not None and line in SUB_HEADINGS, line
        elif line == NOT_IN_EFFECT_HEADING:
            current, listed, in_routes = None, not_in_effect, False
        elif line == PROPOSED_HEADING:
            current, listed, in_routes = None, excluded, False
        elif line == FACTS_LIST_HEADING:
            current, listed, in_routes, facts_line = None, None, False, 1
        elif in_flags:
            assert REGIME_FLAGS_LINE.match(line), line
        elif in_routes:
            assert REGIME_ROUTES_LINE.match(line), line
        elif facts_line == 1:
            assert line == FACTS_LIST_INTRO, line
            facts_line = 2
        elif facts_line == 2:
            assert FACTS_LIST_LINE.match(line), line
        elif listed is not None:
            match = re.match(r"^- \[([A-Z][A-Z0-9-]+)\] ", line)
            assert match and match.group(1) in listed, line
        else:
            assert current is not None, line
            assert line.startswith(f"- [{current}] "), line


def test_every_statement_carries_rule_id_memo_full() -> None:
    """memo_full: every statement line starts with the id of its rule."""
    memo = (SNAPSHOTS / "memo_full.md").read_text(encoding="utf-8")
    check_rule_ids(memo, ["TEST-B-LATER-001"], ["TEST-B-PROP-001"])
    assert "## Not in effect on 2026-06-01" in memo
    assert "## Proposed law not assessed" in memo


def test_every_statement_carries_rule_id_memo_small() -> None:
    """memo_small: every statement line starts with the id of its rule."""
    memo = (SNAPSHOTS / "memo_small.md").read_text(encoding="utf-8")
    check_rule_ids(memo, [], [])


def test_every_statement_carries_rule_id_memo_capped() -> None:
    """memo_capped: every statement line starts with the id of its rule."""
    memo = (SNAPSHOTS / "memo_capped.md").read_text(encoding="utf-8")
    check_rule_ids(memo, [], [])


def test_every_statement_carries_rule_id_memo_interpretations() -> None:
    """memo_interpretations: every statement line starts with the id of its rule."""
    memo = (SNAPSHOTS / "memo_interpretations.md").read_text(encoding="utf-8")
    check_rule_ids(memo, [], [])


# ---- 4. Outcome templates -------------------------------------------------------------------

VALID_COMBINATIONS = [
    (
        (Outcome.APPLIES, None, None),
        "APPLIES",
        "On the facts supplied, the conditions of this rule are met.",
    ),
    (
        (Outcome.DOES_NOT_APPLY, Reason.TEST_NOT_MET, None),
        "DOES_NOT_APPLY (TEST_NOT_MET)",
        "On the facts supplied, the conditions of this rule are not met.",
    ),
    (
        (Outcome.DOES_NOT_APPLY, Reason.NOT_BOUND, None),
        "DOES_NOT_APPLY (NOT_BOUND)",
        "On the facts supplied, the binding condition in [{binding_id}] is not met, so v0"
        " does not assess the other conditions of this rule.",
    ),
    (
        (Outcome.DOES_NOT_APPLY, Reason.EXEMPT, None),
        "DOES_NOT_APPLY (EXEMPT)",
        "On the facts supplied, an exemption applies ({exempted_by}), so this rule does not apply.",
    ),
    (
        (Outcome.CONDITIONAL, None, Direction.APPLIES_IF_CONFIRMED),
        "CONDITIONAL (APPLIES_IF_CONFIRMED)",
        "The result rests on facts graded only as suspected. If they are confirmed,"
        " the conditions of this rule are met.",
    ),
    (
        (Outcome.CONDITIONAL, None, Direction.DOES_NOT_APPLY_IF_CONFIRMED),
        "CONDITIONAL (DOES_NOT_APPLY_IF_CONFIRMED)",
        "The result rests on facts graded only as suspected. If they are confirmed,"
        " the conditions of this rule are not met.",
    ),
    (
        (Outcome.INSUFFICIENT_FACTS, None, None),
        "INSUFFICIENT_FACTS",
        "The facts supplied are insufficient to assess this rule. The open points are listed"
        " below.",
    ),
    (
        (Outcome.UNSETTLED, None, None, UnsettledBasis.DECIDED_DIFFER),
        "UNSETTLED",
        "On the facts supplied, the interpretations of this rule do not all give the same"
        " result. The result and summary of each interpretation are listed below, followed by"
        " any decisive facts and open points for each. v0 expresses no view on the questions of"
        " interpretation on which the summaries differ.",
    ),
    (
        (Outcome.UNSETTLED, None, None, UnsettledBasis.PARTLY_OPEN),
        "UNSETTLED",
        "The facts supplied show, under at least one interpretation of this rule, whether its"
        " conditions are met. Under at least one other, they are insufficient to assess the"
        " rule, or the result under that interpretation rests on facts graded only as suspected."
        " The result and summary of each interpretation are listed below, followed by any"
        " decisive facts and open points for each. If the open points are resolved, the"
        " interpretations could give the same result or different results. If they give"
        " different results, v0 expresses no view on the questions of interpretation on which"
        " the summaries differ.",
    ),
    (
        (Outcome.UNSETTLED, None, None, UnsettledBasis.ALL_OPEN),
        "UNSETTLED",
        "The facts supplied do not show, under any interpretation of this rule, whether its"
        " conditions are met: under each, they are insufficient to assess the rule, or the"
        " result rests on facts graded only as suspected. The interpretations' results are not"
        " all the same. The result and summary of each interpretation are listed below, followed"
        " by any decisive facts and open points for each. If the open points are resolved, the"
        " interpretations could give the same result or different results. If they give"
        " different results, v0 expresses no view on the questions of interpretation on which"
        " the summaries differ.",
    ),
]


@pytest.mark.parametrize(("key", "label", "sentence"), VALID_COMBINATIONS)
def test_outcome_template_for_each_valid_combination(
    key: tuple[Any, ...], label: str, sentence: str
) -> None:
    """Each of the seven other valid final combinations, and UNSETTLED with each
    unsettled_basis class, has its label and sentence."""
    assert outcome_text(*key) == (label, sentence)


@pytest.mark.parametrize(
    "key",
    [
        (Outcome.APPLIES, Reason.TEST_NOT_MET, None),
        (Outcome.APPLIES, None, Direction.APPLIES_IF_CONFIRMED),
        (Outcome.DOES_NOT_APPLY, None, None),
        (Outcome.CONDITIONAL, None, None),
        (Outcome.CONDITIONAL, Reason.EXEMPT, Direction.APPLIES_IF_CONFIRMED),
        (Outcome.INSUFFICIENT_FACTS, Reason.NOT_BOUND, None),
        (Outcome.UNSETTLED, None, Direction.APPLIES_IF_CONFIRMED),
    ],
)
def test_outcome_template_invalid_combination_raises(
    key: tuple[Outcome, Reason | None, Direction | None],
) -> None:
    """Any other combination raises RenderError."""
    with pytest.raises(RenderError):
        outcome_text(*key)


def test_unsettled_sentence_needs_a_basis() -> None:
    """No UNSETTLED sentence without an unsettled_basis class, and no class for any other
    outcome (DS6b)."""
    with pytest.raises(RenderError):
        outcome_text(Outcome.UNSETTLED, None, None)
    with pytest.raises(RenderError):
        outcome_text(Outcome.APPLIES, None, None, UnsettledBasis.DECIDED_DIFFER)


def test_interpretations_print_in_rule_file_order(tmp_path: Path) -> None:
    """A rule listing narrow before broad prints narrow first, although the result stores
    the interpretations in id order (broad first) (D237)."""
    rule = rule_dict(
        "TEST-ORDER-001",
        title="Synthetic rule whose interpretations are listed out of id order",
        interpretations=[
            {
                "id": "narrow",
                "summary": "Synthetic narrow summary for tests.",
                "trigger": f_("test.n"),
            },
            {
                "id": "broad",
                "summary": "Synthetic broad summary for tests.",
                "trigger": f_("test.b"),
            },
        ],
    )
    facts = {"test.n": fact_of(T), "test.b": fact_of(F)}
    pack = write_pack(tmp_path, [rule])
    result = assess_subject(SUBJECT, KIND, pack, facts, as_of=AS_OF)
    (item,) = result.regimes[0].rules
    assert [i.interpretation_id for i in item.base.interpretations] == ["broad", "narrow"]
    lines = sections(render_memo(result, pack, facts))["TEST-ORDER-001"]
    narrow = lines.index("- [TEST-ORDER-001] Narrow interpretation: APPLIES.")
    broad = lines.index("- [TEST-ORDER-001] Broad interpretation: DOES_NOT_APPLY (TEST_NOT_MET).")
    assert narrow < broad


def test_exempt_unsettled_rule_has_no_interpretation_decisive_line(tmp_path: Path) -> None:
    """Under EXEMPT, no interpretation gets a decisive line (W14 or W15), as (d)2 holds for
    the rule-level lines; each interpretation's result and summary still print (DS6b)."""
    rules = [
        rule_dict(
            "TEST-EXU-001",
            title="Synthetic rule whose interpretations differ, under an applying exemption",
            interpretations=readings(f_("test.xn"), f_("test.xb")),
            unless=["TEST-EXU-X"],
        ),
        rule_dict("TEST-EXU-X", f_("test.xe")),
    ]
    facts = {"test.xn": fact_of(T), "test.xb": fact_of(F), "test.xe": fact_of(T)}
    pack = write_pack(tmp_path, rules)
    result = assess_subject(SUBJECT, KIND, pack, facts, as_of=AS_OF)
    (item,) = result.regimes[0].rules
    assert (item.reason, item.base.outcome) == (Reason.EXEMPT, Outcome.UNSETTLED)
    lines = sections(render_memo(result, pack, facts))["TEST-EXU-001"]
    assert not any("Decisive facts under" in line for line in lines)
    assert not any("No single fact is decisive under" in line for line in lines)
    assert "- [TEST-EXU-001] Narrow interpretation: APPLIES." in lines
    assert "- [TEST-EXU-001] Broad interpretation: DOES_NOT_APPLY (TEST_NOT_MET)." in lines
    assert (
        "- [TEST-EXU-001] Summary of the narrow interpretation: Synthetic narrow summary for tests."
        in lines
    )
    assert (
        "- [TEST-EXU-001] Summary of the broad interpretation: Synthetic broad summary for tests."
        in lines
    )


def test_interpretations_pack(tmp_path: Path) -> None:
    """The interpretations fixture pack shows each UNSETTLED basis, a three-interpretation
    rule with its third interpretation open, W16 above a capped list, W19 and W20 (DS6b)."""
    result, pack, facts = interpretations_case(tmp_path)
    by_id = {r.rule_id: r for regime in result.regimes for r in regime.rules}
    assert unsettled_basis(by_id["TEST-INT-DIFFER-001"].base) is UnsettledBasis.DECIDED_DIFFER
    assert unsettled_basis(by_id["TEST-INT-OPEN-001"].base) is UnsettledBasis.PARTLY_OPEN
    assert unsettled_basis(by_id["TEST-INT-COND-001"].base) is UnsettledBasis.PARTLY_OPEN
    assert unsettled_basis(by_id["TEST-INT-ALLOPEN-001"].base) is UnsettledBasis.ALL_OPEN
    three = by_id["TEST-INT-THREE-001"].base
    assert unsettled_basis(three) is UnsettledBasis.DECIDED_DIFFER
    assert {i.interpretation_id: i.outcome for i in three.interpretations}["third"] in (
        Outcome.INSUFFICIENT_FACTS,
        Outcome.CONDITIONAL,
    )
    by_rule = sections(render_memo(result, pack, facts))
    lines = by_rule["TEST-INT-OPEN-001"]
    capped = lines.index(
        "- [TEST-INT-OPEN-001] Under the narrow interpretation, v0 did not narrow this list: it"
        " shows every unknown fact the interpretation reads, not only those that could change"
        " its result."
    )
    assert lines[capped + 1] == (
        "- [TEST-INT-OPEN-001] Missing fact under the narrow interpretation:"
        " test.k01 (not supplied)."
    )
    assert (
        "- [TEST-INT-ALLOPEN-001] Stronger evidence needed under the narrow interpretation for"
        " test.a1 (TRUE, declared): the interpretation requires at least documented."
    ) in by_rule["TEST-INT-ALLOPEN-001"]
    flags = [line for line in by_rule["TEST-INT-DIFFER-001"] if "Counsel flag" in line]
    assert flags == [
        "- [TEST-INT-DIFFER-001] Counsel flag zeta_flag: Synthetic counsel flag for tests.",
        "- [TEST-INT-DIFFER-001] Counsel flag alpha_flag: Second synthetic counsel flag for tests.",
    ]


# ---- 5. Banned words --------------------------------------------------------------------------

BANNED = (
    "comply",
    "compliant",
    "compliance",
    "safe",
    "covered",
    "should",
    "recommend",
    "advise",
    "clearly",
    "obviously",
    "certainly",
    "guarantee",
    "violat",
    "illegal",
    "lawful",
)


def test_no_template_contains_reading() -> None:
    """No template constant contains "reading", case-insensitively (DS6b)."""
    assert [n for n, v in template_constants().items() if "reading" in v.lower()] == []


def test_no_banned_words_in_templates() -> None:
    """No template constant contains a banned word, case-insensitively."""
    found = [
        (name, word)
        for name, value in template_constants().items()
        for word in BANNED
        if word in value.lower()
    ]
    assert found == []


# ---- Section-level behaviour (T2, T6, (d)2, (d)4) --------------------------------------------


def test_helper_warning_in_relying_rule_section(tmp_path: Path) -> None:
    """A helper's warning appears in the section of the rule that relies on it, and only there."""
    memo = render_memo(*full_case(tmp_path))
    by_rule = sections(memo)
    line = (
        "- [TEST-EXEMPT-001] Warning NOT_VERIFIED on [TEST-EXB-001], which this rule relies on:"
        " verification status is secondary"
    )
    assert line in by_rule["TEST-EXEMPT-001"]
    others = [r for r, lines in by_rule.items() if r != "TEST-EXEMPT-001"]
    assert all("[TEST-EXB-001], which" not in "\n".join(by_rule[r]) for r in others)


def test_own_warnings_printed(tmp_path: Path) -> None:
    """A rule's own NOT_VERIFIED and STALE warnings head its section (D23)."""
    by_rule = sections(render_memo(*full_case(tmp_path)))
    assert by_rule["TEST-INSUF-001"][0] == (
        "- [TEST-INSUF-001] Warning NOT_VERIFIED: verification status is secondary"
    )
    assert by_rule["TEST-UNRES-001"][0] == (
        "- [TEST-UNRES-001] Warning STALE: last verified 2026-07-01, 146 days before"
        " 2026-11-24 (more than 90)"
    )


def test_helper_warnings_follow_binding_and_unless_chains(tmp_path: Path) -> None:
    """Binding chain at any depth; unless rules at any depth with their bindings; sorted."""
    rules = [
        rule_dict("TEST-TOP-001", f_("test.t1"), binding="TEST-HB-001", unless=["TEST-HU-001"]),
        rule_dict("TEST-HB-001", f_("test.hb1"), binding="TEST-HB-002"),
        rule_dict(
            "TEST-HB-002",
            f_("test.hb2"),
            verification_status="secondary",
            last_verified=STALE_VERIFIED,
        ),
        rule_dict("TEST-HU-001", f_("test.hu1"), unless=["TEST-HU-002"]),
        rule_dict(
            "TEST-HU-002",
            f_("test.hu2"),
            binding="TEST-HB-003",
            verification_status="unverified",
        ),
        rule_dict("TEST-HB-003", f_("test.hb3"), verification_status="secondary"),
        rule_dict("TEST-OTHER-001", f_("test.t2"), unless=["TEST-HO-001"]),
        rule_dict("TEST-HO-001", f_("test.ho1"), verification_status="secondary"),
    ]
    facts = {
        "test.hb1": fact_of(T),
        "test.hb2": fact_of(T),
        "test.hu1": fact_of(F),
        "test.t1": fact_of(T),
        "test.t2": fact_of(T),
        "test.ho1": fact_of(F),
    }
    pack = write_pack(tmp_path, rules)
    result = assess_subject(SUBJECT, KIND, pack, facts, as_of=AS_OF)
    by_rule = sections(render_memo(result, pack, facts))
    helper_lines = [line for line in by_rule["TEST-TOP-001"] if "which this rule relies on" in line]
    assert helper_lines == [
        "- [TEST-TOP-001] Warning NOT_VERIFIED on [TEST-HB-002], which this rule relies on:"
        " verification status is secondary",
        "- [TEST-TOP-001] Warning STALE on [TEST-HB-002], which this rule relies on:"
        " last verified 2026-07-01, 146 days before 2026-11-24 (more than 90)",
        "- [TEST-TOP-001] Warning NOT_VERIFIED on [TEST-HB-003], which this rule relies on:"
        " verification status is secondary",
        "- [TEST-TOP-001] Warning NOT_VERIFIED on [TEST-HU-002], which this rule relies on:"
        " verification status is unverified",
    ]
    other_lines = [
        line for line in by_rule["TEST-OTHER-001"] if "which this rule relies on" in line
    ]
    assert other_lines == [
        "- [TEST-OTHER-001] Warning NOT_VERIFIED on [TEST-HO-001], which this rule relies on:"
        " verification status is secondary",
    ]


def test_no_decisive_never_for_rule_with_readings(tmp_path: Path) -> None:
    """NO_DECISIVE is for single-trigger rules; agreeing readings get the reading line (T2)."""
    by_rule = sections(render_memo(*full_case(tmp_path)))
    for rule_id in ("TEST-B-AGREE-001", "TEST-B-SPLIT-001"):
        assert all(NO_DECISIVE_TEXT not in line for line in by_rule[rule_id])
    assert (
        "- [TEST-B-AGREE-001] No single fact is decisive under every interpretation."
        in (by_rule["TEST-B-AGREE-001"])
    )
    assert "- [TEST-ANY-001] " + NO_DECISIVE_TEXT in by_rule["TEST-ANY-001"]


def test_exempt_result_has_no_decisive_line(tmp_path: Path) -> None:
    """Under EXEMPT neither decisive line is printed ((d)2); base questions are."""
    lines = sections(render_memo(*full_case(tmp_path)))["TEST-EXEMPT-001"]
    assert all("Decisive facts" not in line for line in lines)
    assert all("No single fact is decisive" not in line for line in lines)
    assert "- [TEST-EXEMPT-001] Missing fact: test.x1 (not supplied)." in lines


def test_unresolved_exemption_labels(tmp_path: Path) -> None:
    """D6a label, CONDITIONAL label (T5) and INSUFFICIENT_FACTS label on unresolved lines."""
    by_rule = sections(render_memo(*full_case(tmp_path)))
    assert (
        "- [TEST-APPLY-001] Exemption [TEST-EXA-001] is not resolved on the facts supplied"
        " (APPLIES, but an exemption to it is open), so it is not treated as applying."
    ) in by_rule["TEST-APPLY-001"]
    assert (
        "- [TEST-COND-001] Exemption [TEST-EXE-001] is not resolved on the facts supplied"
        " (CONDITIONAL), so it is not treated as applying."
    ) in by_rule["TEST-COND-001"]
    assert (
        "- [TEST-INSUF-001] Exemption [TEST-EXD-001] is not resolved on the facts supplied"
        " (INSUFFICIENT_FACTS), so it is not treated as applying."
    ) in by_rule["TEST-INSUF-001"]


# ---- 6. Inputs match (D20) ---------------------------------------------------------------------


def test_mismatched_facts_raise(tmp_path: Path) -> None:
    """Facts that differ from those behind the result raise RenderError."""
    result, pack, facts = full_case(tmp_path)
    changed = {**facts, "test.a1": fact_of(F)}
    with pytest.raises(RenderError):
        render_memo(result, pack, changed)
    with pytest.raises(RenderError):
        render_result_json(result, pack, changed)


def test_other_pack_raises(tmp_path: Path) -> None:
    """A result rendered against a different pack raises RenderError."""
    result, _, facts = full_case(tmp_path)
    other = write_pack(tmp_path, SMALL_RULES)
    with pytest.raises(RenderError):
        render_memo(result, other, facts)


def test_include_proposed_result_renders(tmp_path: Path) -> None:
    """A result built with include_proposed=True renders without error."""
    memo = render_memo(*small_proposed_case(tmp_path))
    assert (
        "- [TEST-PROP-002] Proposed law, not in force; assessed because proposed rules"
        " were included."
    ) in memo


def test_proposed_dependency_result_renders(tmp_path: Path) -> None:
    """(d)1: the include_proposed=False re-run raises ResultError; the True re-run matches."""
    rules = [
        rule_dict("TEST-DEP-001", f_("test.d1"), unless=["TEST-DEPP-001"]),
        rule_dict("TEST-DEPP-001", f_("test.dp1"), law_status="proposed", effective={}),
    ]
    facts = {"test.d1": fact_of(T), "test.dp1": fact_of(F)}
    pack = write_pack(tmp_path, rules)
    result = assess_subject(SUBJECT, KIND, pack, facts, as_of=AS_OF, include_proposed=True)
    assert "- [TEST-DEP-001] Result: APPLIES." in render_memo(result, pack, facts)
    json.loads(render_result_json(result, pack, facts))


def test_proposed_rule_with_to_but_no_from_raises(tmp_path: Path) -> None:
    """(d)8: a proposed rule with effective.to and no effective.from raises RenderError."""
    rules = [
        rule_dict(
            "TEST-PROP-003",
            f_("test.p3"),
            law_status="proposed",
            effective={"to": date(2027, 1, 1)},
        ),
    ]
    facts = {"test.p3": fact_of(T)}
    pack = write_pack(tmp_path, rules)
    result = assess_subject(SUBJECT, KIND, pack, facts, as_of=AS_OF, include_proposed=True)
    with pytest.raises(RenderError):
        render_memo(result, pack, facts)


# ---- 7. JSON ------------------------------------------------------------------------------------


def test_result_json_envelope(tmp_path: Path) -> None:
    """Envelope keys and order are fixed; "result" validates back into an equal model."""
    result, _, _ = small_case(tmp_path)
    data = json.loads(build_result_small(tmp_path))
    assert list(data) == [
        "format_version",
        "kind",
        "disclaimer",
        "facts",
        "rules_in_pack",
        "presentation",
        "result",
    ]
    assert data["format_version"] == "0.2"
    assert data["presentation"] is None
    assert data["kind"] == "subject_result"
    assert data["disclaimer"] == DISCLAIMER
    assert data["facts"] == [{"fact": "test.s1", "value": "true", "grade": "verified"}]
    assert data["rules_in_pack"] == [
        {
            "id": "TEST-PROP-002",
            "version": "1.0.0",
            "regime": "TEST",
            "law_status": "proposed",
            "verification_status": "verified",
            "last_verified": "2026-11-01",
            "source_id": "test-source-1",
            "counsel_flags": [],
        },
        {
            "id": "TEST-SMALL-001",
            "version": "1.0.0",
            "regime": "TEST",
            "law_status": "in_force",
            "verification_status": "verified",
            "last_verified": "2026-11-01",
            "source_id": "test-source-1",
            "counsel_flags": [],
        },
    ]
    assert SubjectResult.model_validate_json(json.dumps(data["result"])) == result


def test_result_json_facts_unknown_has_null_grade(tmp_path: Path) -> None:
    """A fact supplied as UNKNOWN is listed with value "unknown" and grade null."""
    result, pack, facts = full_case(tmp_path)
    data = json.loads(render_result_json(result, pack, facts))
    assert {"fact": "test.i1", "value": "unknown", "grade": None} in data["facts"]
    assert [item["fact"] for item in data["facts"]] == sorted(FULL_FACTS)


def test_render_json_diff_envelope(tmp_path: Path) -> None:
    """SubjectDiff envelope: fixed keys; "data" validates back into an equal model."""
    diff = small_diff(tmp_path)
    data = json.loads(render_json(diff))
    assert list(data) == ["format_version", "kind", "disclaimer", "data"]
    assert data["format_version"] == "0.2"
    assert data["kind"] == "subject_diff"
    assert data["disclaimer"] == DISCLAIMER
    assert SubjectDiff.model_validate_json(json.dumps(data["data"])) == diff


def test_render_json_divergence_envelope(tmp_path: Path) -> None:
    """DivergenceTable envelope: fixed keys; "data" validates back into an equal model."""
    table = small_divergence(tmp_path)
    data = json.loads(render_json(table))
    assert list(data) == ["format_version", "kind", "disclaimer", "data"]
    assert data["kind"] == "divergence_table"
    assert DivergenceTable.model_validate_json(json.dumps(data["data"])) == table


def test_render_json_rejects_other_types(tmp_path: Path) -> None:
    """render_json on anything but SubjectDiff or DivergenceTable raises RenderError."""
    result, _, _ = small_case(tmp_path)
    with pytest.raises(RenderError):
        render_json(result)  # type: ignore[arg-type]
    with pytest.raises(RenderError):
        render_json("not a model")  # type: ignore[arg-type]


# ---- 8. Determinism -----------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(OUTPUTS))
def test_determinism(name: str, tmp_path: Path) -> None:
    """Two renders are equal; one trailing newline; no carriage return."""
    first = OUTPUTS[name](tmp_path)
    second = OUTPUTS[name](tmp_path)
    assert first == second
    assert first.endswith("\n") and not first.endswith("\n\n")
    assert "\r" not in first


# ---- 9. Presentations (DS6c1) ------------------------------------------------------------------
# A synthetic pack rendered with a hand-built presentation. Every expected line is written out.

PRES_RULES: list[dict[str, Any]] = [
    {
        **rule_dict(
            "TEST-PRES-001",
            all_(f_("test.pa"), f_("test.pb")),
            title="Synthetic presented rule with notes",
            binding="TEST-PRES-BIND",
        ),
        "counsel_flags": [{"id": "rule_flag", "text": "Synthetic rule-level flag."}],
    },
    rule_dict("TEST-PRES-BIND", f_("test.pbind")),
    rule_dict(
        "TEST-PRES-002",
        any_(f_("test.pc"), f_("test.pd")),
        title="Synthetic presented rule with a read fact",
    ),
    rule_dict("TEST-PRES-003", f_("test.pe"), title="Synthetic presented rule, unknown fact"),
    rule_dict("TEST-PRES-004", f_("test.pf"), title="Synthetic presented rule, absent fact"),
    rule_dict(
        "TEST-PRES-005",
        title="Synthetic presented rule with interpretations",
        interpretations=readings(f_("test.pg"), f_("test.ph")),
    ),
    rule_dict("TEST-PRES-006", f_("test.pi"), title="Synthetic presented conditional rule"),
    rule_dict(
        "TEST-PRES-007",
        any_(f_("test.pj"), f_("test.pl"), f_("test.pk")),
        title="Synthetic presented rule with flag-only facts",
    ),
]

# Not supplied: test.pf.
PRES_FACTS: dict[str, Fact] = {
    "test.pa": fact_of(T),
    "test.pb": fact_of(T),
    "test.pbind": fact_of(T),
    "test.pc": fact_of(T, "documented"),
    "test.pd": fact_of(F),
    "test.pe": fact_of(U),
    "test.pg": fact_of(T),
    "test.ph": fact_of(T, "suspected"),
    "test.pi": fact_of(T, "suspected"),
    "test.pj": fact_of(T),
    "test.pk": fact_of(F),
    "test.pl": fact_of(F),
}

STATIC_FLAG = {
    "kind": "counsel_flag",
    "flag_id": "static_one",
    "text": "Synthetic static flag text.",
}

PRES_FACT_PRESENTATIONS: dict[str, dict[str, Any]] = {
    "test.pa": {
        "label": "Label A",
        "group": "g1",
        "notes": [
            {
                "kind": "path",
                "links": [
                    {
                        "edge_id": "e-sup",
                        "kind": "supports",
                        "from": "syn-app",
                        "to": "syn-dev",
                        "direction": "recorded",
                        "means": "board seat, loan",
                        "through": ["syn-mid"],
                    },
                    {
                        "edge_id": "e-ctl",
                        "kind": "controls",
                        "from": "syn-parent",
                        "to": "syn-dev",
                        "direction": "against",
                        "means": "voting agreement",
                    },
                ],
            },
            {"kind": "match_basis", "code": "printed_name", "label": "printed name"},
            STATIC_FLAG,
        ],
    },
    "test.pb": {
        "label": "Label B",
        "group": "g1",
        "notes": [
            {
                "kind": "legal_gap",
                "code": "syn_gap",
                "label": "Not resolved: a synthetic open question.",
            },
            STATIC_FLAG,
        ],
    },
    "test.pbind": {"label": "Binding label", "group": None},
    "test.pc": {
        "label": "Label C",
        "group": "g2",
        "notes": [
            {
                "kind": "path",
                "links": [
                    {
                        "edge_id": "e-dev",
                        "kind": "developed_by",
                        "from": "syn-app",
                        "to": "syn-dev",
                        "direction": "recorded",
                    }
                ],
            }
        ],
    },
    "test.pd": {
        "label": "Label D",
        "group": "g2",
        "notes": [
            {"kind": "rests_on", "role_label": "Group two", "record_id": "rec-2"},
            {
                "kind": "fact_gap",
                "code": "syn_fact_gap",
                "slots": {"node": "syn-dev"},
                "label": "Synthetic fact gap label.",
            },
            {
                "kind": "counsel_flag",
                "flag_id": "situational_one",
                "text": "Synthetic situational flag text.",
            },
            {"kind": "evidence", "ids": ["att-syn-1"]},
        ],
    },
    "test.pe": {"label": "Label E", "group": "g3"},
    "test.pf": {"label": "Label F", "group": None},
    "test.pg": {"label": "Label G", "group": None},
    "test.ph": {"label": "Label H", "group": None},
    "test.pi": {"label": "Label I", "group": None},
    "test.pj": {"label": "Label J", "group": None, "notes": [STATIC_FLAG]},
    "test.pk": {"label": "Label K", "group": None, "notes": [STATIC_FLAG]},
    "test.pl": {"label": "Label L", "group": None, "notes": [STATIC_FLAG]},
}

PRES_ROUTE_REPORTS: dict[str, dict[str, Any]] = {
    "g1": {
        "role_label": "Group one",
        "record_id": "rec-1",
        "routes": [
            [
                {
                    "edge_id": "e-f1",
                    "kind": "funds",
                    "from": "syn-app",
                    "to": "syn-src",
                    "direction": "recorded",
                    "through": ["syn-x", "syn-y"],
                }
            ],
            [
                {
                    "edge_id": "e-o1",
                    "kind": "owns",
                    "from": "syn-src",
                    "to": "syn-app",
                    "direction": "against",
                }
            ],
        ],
        "truncated": False,
        "max_routes": 20,
    },
    "g2": {
        "role_label": "Group two",
        "record_id": "rec-2",
        "routes": [
            [
                {
                    "edge_id": "e-code",
                    "kind": "uses_code_from",
                    "from": "syn-app",
                    "to": "syn-lib",
                    "direction": "recorded",
                }
            ]
        ],
        "truncated": True,
        "max_routes": 20,
    },
    "g3": {
        "role_label": "Group three",
        "record_id": "rec-3",
        "routes": [],
        "truncated": False,
        "max_routes": 20,
    },
}


def pres_presentation(
    facts: dict[str, Fact] | None = None,
    drop: tuple[str, ...] = (),
    group_of: dict[str, str] | None = None,
) -> Presentation:
    """The hand-built presentation; drop removes fact presentations, group_of regroups."""
    presentations = {
        name: {**data, "group": (group_of or {}).get(name, data["group"])}
        for name, data in PRES_FACT_PRESENTATIONS.items()
        if name not in drop
    }
    return Presentation.model_validate(
        {
            "facts": PRES_FACTS if facts is None else facts,
            "fact_presentations": presentations,
            "route_reports": PRES_ROUTE_REPORTS,
            "group_order": ["g1", "g2", "g3"],
            "fingerprint": {"graph": "a" * 64, "match_file": "b" * 64},
        }
    )


def pres_case(tmp_path: Path) -> tuple[SubjectResult, RulePack, dict[str, Fact]]:
    """The presented result, pack and facts."""
    pack = write_pack(tmp_path, PRES_RULES)
    result = assess_subject(SUBJECT, KIND, pack, PRES_FACTS, as_of=AS_OF)
    return result, pack, PRES_FACTS


def pres_sections(tmp_path: Path) -> dict[str, list[str]]:
    """The presented memo's rule sections."""
    return sections(render_memo(*pres_case(tmp_path), presentation=pres_presentation()))


SOURCE_LINE = (
    "Source: Test Source s. 1, https://example.org/test-source-1 (source record `test-source-1`)."
    " Verification: verified, last checked 2026-11-01."
)
EFFECTIVE_LINE = "In effect from 2026-01-01. Basis for the dates: synthetic test fixture."
G1 = "Group one (excluded-source record `rec-1`)"
G2 = "Group two (excluded-source record `rec-2`)"
G3 = "Group three (excluded-source record `rec-3`)"


def prefixed(rule_id: str, lines: list[str]) -> list[str]:
    """Each line with its "- [rule id] " prefix."""
    return [f"- [{rule_id}] {line}" for line in lines]


def test_presented_section_with_notes_flags_and_routes(tmp_path: Path) -> None:
    """Decisive facts one per line; the notes (path with recorded and against links,
    quoted means with a comma, through ids; match basis; legal gap); a static flag on two
    facts printed once naming both, after the route report; then the rule-level flag. The
    routes themselves print in the regime's list, after its last rule section (DS6c3)."""
    memo = render_memo(*pres_case(tmp_path), presentation=pres_presentation())
    _, found, rest = memo.partition(
        "\n### Regime TEST: routes that no fact found true explains\n\n"
    )
    assert found and "### [" not in rest
    assert rest.split("\n")[:2] == [
        f"- Route to {G1} that no fact found true explains: syn-app -[funds; through syn-x,"
        " syn-y]-> syn-src.",
        f"- Route to {G1} that no fact found true explains: syn-app <-[owns]- syn-src.",
    ]
    assert sections(memo)["TEST-PRES-001"] == prefixed(
        "TEST-PRES-001",
        [
            "Result: APPLIES. On the facts supplied, the conditions of this rule are met.",
            "Decisive fact (removing it would change the result): F1 Label A (TRUE, verified).",
            "Decisive fact (removing it would change the result): F2 Label B (TRUE, verified).",
            "Decisive fact (removing it would change the result): F3 Binding label"
            " (TRUE, verified).",
            "Notes for F1:",
            'Path (2 links): syn-app -[supports: "board seat, loan"; through syn-mid]-> syn-dev'
            ' <-[controls: "voting agreement"]- syn-parent.',
            "Match basis for F1: printed name.",
            "Notes for F2:",
            "Open question of law (not a gap in the facts). Not resolved: a synthetic open"
            " question.",
            f"Routes to {G1} that no fact found true explains: 2, listed at the end of regime"
            " TEST.",
            "Counsel flag static_one, for F1, F2: Synthetic static flag text.",
            "Counsel flag rule_flag: Synthetic rule-level flag.",
            SOURCE_LINE,
            EFFECTIVE_LINE,
        ],
    )


def test_presented_read_fact_gets_notes(tmp_path: Path) -> None:
    """test.pd is read (FALSE) but not printed: it still gets its notes (rests on, fact gap,
    flag; evidence is JSON only); the truncated route report comes before the flag."""
    assert pres_sections(tmp_path)["TEST-PRES-002"] == prefixed(
        "TEST-PRES-002",
        [
            "Result: APPLIES. On the facts supplied, the conditions of this rule are met.",
            "Decisive fact (removing it would change the result): F4 Label C (TRUE, documented).",
            "Notes for F4:",
            "Path (1 link): syn-app -[developed_by]-> syn-dev.",
            "Notes for F5 Label D (FALSE, verified):",
            "Rests on: Group two (excluded-source record `rec-2`).",
            "Gap in the facts (not an open question of law). Synthetic fact gap label.",
            f"Routes to {G2} that no fact found true explains: v0 stopped after 20 routes, which"
            " are listed at the end of regime TEST; others may exist.",
            "Counsel flag situational_one, for F5: Synthetic situational flag text.",
            SOURCE_LINE,
            EFFECTIVE_LINE,
        ],
    )


def test_presented_unknown_fact_no_notes_block_routes_none(tmp_path: Path) -> None:
    """An UNKNOWN fact prints its label; with no note and no flag there is no notes block;
    its group with no routes prints "none"."""
    assert pres_sections(tmp_path)["TEST-PRES-003"] == prefixed(
        "TEST-PRES-003",
        [
            "Result: INSUFFICIENT_FACTS. The facts supplied are insufficient to assess this"
            " rule. The open points are listed below.",
            "Missing fact: F6 Label E (UNKNOWN).",
            f"Routes to {G3} that no fact found true explains: none.",
            SOURCE_LINE,
            EFFECTIVE_LINE,
        ],
    )


def test_presented_not_supplied_fact_has_a_label(tmp_path: Path) -> None:
    """A fact not supplied prints its label; group None: no route report."""
    assert pres_sections(tmp_path)["TEST-PRES-004"] == prefixed(
        "TEST-PRES-004",
        [
            "Result: INSUFFICIENT_FACTS. The facts supplied are insufficient to assess this"
            " rule. The open points are listed below.",
            "Missing fact: F7 Label F (not supplied).",
            SOURCE_LINE,
            EFFECTIVE_LINE,
        ],
    )


def test_presented_interpretation_and_confirm_items(tmp_path: Path) -> None:
    """The interpretation decisive and facts-to-confirm lists, and the rule-level
    facts-to-confirm list, print one fact per line."""
    found = pres_sections(tmp_path)
    assert (
        "- [TEST-PRES-005] Decisive fact under the narrow interpretation (removing it would"
        " change its result): F8 Label G (TRUE, verified)."
    ) in found["TEST-PRES-005"]
    assert (
        "- [TEST-PRES-005] Fact to confirm under the broad interpretation: F9 Label H"
        " (TRUE, suspected)."
    ) in found["TEST-PRES-005"]
    assert ("- [TEST-PRES-006] Fact to confirm: F10 Label I (TRUE, suspected).") in found[
        "TEST-PRES-006"
    ]


def test_presented_flag_only_facts_get_a_line(tmp_path: Path) -> None:
    """test.pl and test.pk are read (FALSE), printed nowhere else and carry only a flag: each
    gets one line before the flag, in covered-fact order (formula order, not sorted).
    test.pj carries the same flag and is already printed as decisive: no line."""
    assert pres_sections(tmp_path)["TEST-PRES-007"] == prefixed(
        "TEST-PRES-007",
        [
            "Result: APPLIES. On the facts supplied, the conditions of this rule are met.",
            "Decisive fact (removing it would change the result): F11 Label J (TRUE, verified).",
            "Fact named in a counsel flag below: F12 Label L (FALSE, verified).",
            "Fact named in a counsel flag below: F13 Label K (FALSE, verified).",
            "Counsel flag static_one, for F11, F12, F13: Synthetic static flag text.",
            SOURCE_LINE,
            EFFECTIVE_LINE,
        ],
    )


def test_presented_evidence_is_never_printed(tmp_path: Path) -> None:
    """Evidence notes are JSON only."""
    memo = render_memo(*pres_case(tmp_path), presentation=pres_presentation())
    assert "att-syn-1" not in memo


def test_presented_memo_has_no_bare_fact_ids_in_lists(tmp_path: Path) -> None:
    """With a presentation, no fact prints in the old "name (VALUE, grade)" form."""
    memo = render_memo(*pres_case(tmp_path), presentation=pres_presentation())
    assert re.search(r"(?<!`)test\.p[a-l]+ \(", memo) is None


def test_presentation_with_different_facts_raises(tmp_path: Path) -> None:
    """One changed value in presentation.facts: RenderError (C4), memo and JSON."""
    changed = {**PRES_FACTS, "test.pd": fact_of(T)}
    with pytest.raises(RenderError, match="facts"):
        render_memo(*pres_case(tmp_path), presentation=pres_presentation(facts=changed))
    with pytest.raises(RenderError, match="facts"):
        render_result_json(*pres_case(tmp_path), presentation=pres_presentation(facts=changed))


@pytest.mark.parametrize(
    "name",
    [
        "test.pe",  # printed (a question)
        "test.pf",  # printed, not supplied
        "test.pa",  # printed (decisive)
        "test.pd",  # covered: read with a known value, not printed
    ],
)
def test_presentation_missing_a_fact_raises(name: str, tmp_path: Path) -> None:
    """A printed or covered fact with no FactPresentation: RenderError naming it."""
    with pytest.raises(RenderError, match=re.escape(name)):
        render_memo(*pres_case(tmp_path), presentation=pres_presentation(drop=(name,)))


def test_presentation_group_without_route_report_raises(tmp_path: Path) -> None:
    """A covered fact whose group has no route report: RenderError."""
    presentation = pres_presentation(group_of={"test.pe": "g9"})
    with pytest.raises(RenderError, match="g9"):
        render_memo(*pres_case(tmp_path), presentation=presentation)


def test_presented_result_json(tmp_path: Path) -> None:
    """The presentation block: fingerprint, group order, fact presentations sorted by fact
    (with evidence and each flag's text), route reports in group order; counsel_flags in
    rules_in_pack."""
    text = render_result_json(*pres_case(tmp_path), presentation=pres_presentation())
    data = json.loads(text)
    block = data["presentation"]
    assert list(block) == ["fingerprint", "group_order", "facts", "route_reports"]
    assert block["fingerprint"] == {"graph": "a" * 64, "match_file": "b" * 64}
    assert block["group_order"] == ["g1", "g2", "g3"]
    assert [item["fact"] for item in block["facts"]] == sorted(PRES_FACT_PRESENTATIONS)
    (pd,) = [item for item in block["facts"] if item["fact"] == "test.pd"]
    assert pd == {
        "fact": "test.pd",
        "label": "Label D",
        "group": "g2",
        "notes": [
            {"kind": "rests_on", "role_label": "Group two", "record_id": "rec-2"},
            {
                "kind": "fact_gap",
                "code": "syn_fact_gap",
                "slots": {"node": "syn-dev"},
                "label": "Synthetic fact gap label.",
            },
            {
                "kind": "counsel_flag",
                "flag_id": "situational_one",
                "text": "Synthetic situational flag text.",
            },
            {"kind": "evidence", "ids": ["att-syn-1"], "evidence": None},
        ],
    }
    (pf,) = [item for item in block["facts"] if item["fact"] == "test.pf"]
    assert pf == {"fact": "test.pf", "label": "Label F", "group": None, "notes": []}
    assert [r["group"] for r in block["route_reports"]] == ["g1", "g2", "g3"]
    assert block["route_reports"][0]["routes"][1] == [
        {
            "edge_id": "e-o1",
            "kind": "owns",
            "from": "syn-src",
            "to": "syn-app",
            "direction": "against",
            "means": None,
            "through": [],
        }
    ]
    flags = {item["id"]: item["counsel_flags"] for item in data["rules_in_pack"]}
    assert flags["TEST-PRES-001"] == [{"id": "rule_flag", "text": "Synthetic rule-level flag."}]
    assert flags["TEST-PRES-002"] == []
    assert list(data) == [
        "format_version",
        "kind",
        "disclaimer",
        "facts",
        "rules_in_pack",
        "presentation",
        "result",
    ]


@pytest.mark.parametrize(
    "name",
    ["memo_full.md", "memo_small.md", "memo_capped.md", "memo_interpretations.md"],
)
def test_memo_without_presentation_unchanged(name: str, tmp_path: Path) -> None:
    """Without a presentation, every memo snapshot listed as unchanged is byte for byte the
    same (DS6c1)."""
    assert OUTPUTS[name](tmp_path).encode("utf-8") == (SNAPSHOTS / name).read_bytes()


def test_memo_guidance_without_presentation_unchanged(tmp_path: Path) -> None:
    """memo_guidance.md, likewise (it is not in OUTPUTS)."""
    expected = (SNAPSHOTS / "memo_guidance.md").read_bytes()
    assert build_memo_guidance(tmp_path).encode("utf-8") == expected


# ---- 10. Presented snapshots (DS6c1) ----------------------------------------------------------

# The templates DS6c1 adds.
PRESENTED_TEMPLATES = (
    "PRESENTED_FACT_STATED",
    "PRESENTED_FACT_UNKNOWN",
    "PRESENTED_FACT_NOT_SUPPLIED",
    "DECISIVE_ITEM",
    "INTERPRETATION_DECISIVE_ITEM",
    "FACT_TO_CONFIRM_ITEM",
    "INTERPRETATION_FACT_TO_CONFIRM_ITEM",
    "NOTES_FOR",
    "NOTE_RESTS_ON",
    "NOTE_PATH_ONE",
    "NOTE_PATH_MANY",
    "NOTE_MATCH_BASIS",
    "NOTE_LEGAL_GAP",
    "NOTE_FACT_GAP",
    "NOTE_FLAG_FACT",
    "NOTE_COUNSEL_FLAG",
    "ROUTES_NONE",
    "ROUTES_LISTED",
    "ROUTES_LISTED_TRUNCATED",
    "REGIME_ROUTES_HEADING",
    "REGIME_ROUTE",
    "REGIME_ROUTES_TRUNCATED",
    "ROUTE_TARGET",
    "LINK_RECORDED",
    "LINK_AGAINST",
    "LINK_MEANS",
    "LINK_THROUGH",
    "FACT_NUMBER",
    "FACTS_LIST_HEADING",
    "FACTS_LIST_INTRO",
    "FACTS_LIST_STATED",
    "FACTS_LIST_UNKNOWN",
    "FACTS_LIST_NOT_SUPPLIED",
)
PRESENTED_MEMOS = (
    "memo_presented.md",
    "product_x_dhs_memo.md",
    "product_x_eu_memo.md",
    "product_x_three_regime_memo.md",
)
PRESENTED_SNAPSHOTS = (
    *PRESENTED_MEMOS,
    "result_presented.json",
    "product_x_dhs_result.json",
    "product_x_eu_result.json",
    "product_x_three_regime_result.json",
)
# (memo, subject id, subject kind, as_of)
PRESENTED_TITLES = (
    ("memo_presented.md", "syn-app", "software", PRODUCT_X_TODAY),
    ("product_x_dhs_memo.md", "product-x", "software", PRODUCT_X_TODAY),
    ("product_x_eu_memo.md", "component-m", "model", PRODUCT_X_TODAY),
    ("product_x_three_regime_memo.md", "product-x", "software", PRODUCT_X_TODAY),
)


def without_title(memo: str, subject_id: str, subject_kind: str, as_of: date) -> str:
    """memo less its first line, only if that line is TITLE formatted for this subject."""
    first, _, rest = memo.partition("\n")
    title = templates.TITLE.format(
        subject_id=subject_id, subject_kind=subject_kind, as_of=as_of.isoformat()
    )
    return rest if first == title else memo


def test_presented_templates_are_templates() -> None:
    """Every name in PRESENTED_TEMPLATES is a template constant."""
    assert set(PRESENTED_TEMPLATES) <= set(template_constants())


def test_every_presented_template_appears_in_a_presented_memo() -> None:
    """Each DS6c1 template, with its placeholders filled, appears in memo_presented.md or a
    Product X memo snapshot."""
    text = "".join((SNAPSHOTS / name).read_text(encoding="utf-8") for name in PRESENTED_MEMOS)
    missing = []
    for name in PRESENTED_TEMPLATES:
        parts = re.split(r"\{[A-Za-z_]+\}", template_constants()[name])
        if not re.search(".+?".join(re.escape(part) for part in parts), text):
            missing.append(name)
    assert missing == []


@pytest.mark.parametrize(("name", "subject_id", "subject_kind", "as_of"), PRESENTED_TITLES)
def test_every_statement_carries_rule_id_presented(
    name: str, subject_id: str, subject_kind: str, as_of: date
) -> None:
    """memo_presented.md and the Product X memos: every statement line starts with the id of
    its rule (check_rule_ids, after the title line is removed)."""
    memo = (SNAPSHOTS / name).read_text(encoding="utf-8")
    check_rule_ids(without_title(memo, subject_id, subject_kind, as_of), [], [])


def test_without_title_keeps_another_first_line() -> None:
    """without_title removes the first line only if it is the formatted TITLE."""
    title = "# Assessment of syn-app (software) as of 2026-11-30"
    assert without_title(f"{title}\nrest", "syn-app", "software", PRODUCT_X_TODAY) == "rest"
    other = f"{title}\nrest"
    assert without_title(other, "syn-other", "software", PRODUCT_X_TODAY) == other


@pytest.mark.parametrize("name", PRESENTED_SNAPSHOTS)
def test_presented_snapshots_name_no_source(name: str) -> None:
    """No presented snapshot contains a search term of a real record, case-insensitively."""
    terms = search_terms()
    assert terms
    text = (SNAPSHOTS / name).read_text(encoding="utf-8").lower()
    assert sorted(term for term in terms if term in text) == []


@pytest.mark.parametrize("name", ("memo_presented.md", "product_x_dhs_memo.md"))
def test_presented_not_supplied_lines_print_labels(name: str) -> None:
    """Every "(not supplied)" line of the snapshot prints the fact's number and label: in a
    rule section with no id, in the facts list with the id in backticks after it (DS6c3)."""
    memo = (SNAPSHOTS / name).read_text(encoding="utf-8")
    lines = [line for line in memo.split("\n") if "(not supplied)" in line]
    assert lines
    for line in lines:
        assert re.fullmatch(
            r"(?:- \[[A-Z0-9-]+\] [^`]+: F\d+ [^`]+ \(not supplied\)"
            r"|- F\d+ [^`]+ \(not supplied\): `[a-z0-9_.]+`)\.",
            line,
        ), line


# (memo, fact numbers named in its fact-level counsel-flag lines); the EU run has no such flag.
FLAG_FACT_MENTIONS = (
    ("memo_presented.md", 40),
    ("product_x_dhs_memo.md", 18),
    ("product_x_eu_memo.md", 0),
    ("product_x_three_regime_memo.md", 20),
)


@pytest.mark.parametrize(("name", "mentions"), FLAG_FACT_MENTIONS)
def test_every_fact_named_in_a_counsel_flag_is_presented(name: str, mentions: int) -> None:
    """Every fact number a counsel-flag line names appears in numbered form, "F<n> <label>
    (<value>", on some line of the same rule section."""
    memo = (SNAPSHOTS / name).read_text(encoding="utf-8")
    named = [
        (rule_id, fact, lines)
        for rule_id, lines in sections(memo).items()
        for line in lines
        if (flag := re.match(r"- \[[A-Z0-9-]+\] Counsel flag \w+, for (F[^:]+): ", line))
        for fact in flag.group(1).split(", ")
    ]
    assert len(named) == mentions
    unlabelled = [
        (rule_id, fact)
        for rule_id, fact, lines in named
        if not any(re.search(rf"\b{fact} [^:]+ \([A-Z]", line) for line in lines)
    ]
    assert unlabelled == []

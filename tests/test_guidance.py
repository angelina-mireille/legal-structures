"""Tests for DS5b-base step 1: law_status "guidance" at every site that compares or types it.

Every rule and fact here is synthetic (regime TEST, example.org URLs, "test." fact names,
invented dates). The fixtures live in tests/fixtures/rules/guidance/, never in
tests/fixtures/rules/pack/, so tests/snapshots/ is untouched. Expected values are written
out literally, never computed by the code under test.
"""

import json
from datetime import date
from pathlib import Path

import pytest
import yaml

from core import templates
from core.divergence import divergence_table
from core.evaluator import Fact, TriValue
from core.outcomes import Outcome
from core.render import render_memo, render_result_json
from core.results import RuleResult, SubjectResult, assess_rule_final, assess_subject
from core.rules import RuleError, RulePack, load_rule_pack
from core.yaml_strict import load_yaml

TODAY = date(2026, 11, 15)
AS_OF = date(2026, 11, 15)  # before TEST-GUIDE-001's published date, 2026-12-01

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "rules"
GUIDANCE_PACK = FIXTURES / "guidance" / "pack"
NO_FROM = FIXTURES / "guidance" / "no-from"
SOURCES = FIXTURES / "sources"

GUIDE = "TEST-GUIDE-001"
HELPER = "TEST-GUIDE-HELP-001"
USES = "TEST-USES-GUIDE-001"

W1 = (
    "- [{id}] This rule is based on guidance that describes itself as not binding."
    " v0 expresses no view on the legal effect of that guidance."
)

FACTS = {
    "test.guide_a": Fact(value=TriValue.TRUE, grade="verified"),
    "test.guide_b": Fact(value=TriValue.TRUE, grade="verified"),
    "test.guide_bind": Fact(value=TriValue.TRUE, grade="verified"),
}


@pytest.fixture(scope="module")
def pack() -> RulePack:
    """The guidance fixture pack."""
    return load_rule_pack(GUIDANCE_PACK, SOURCES, TODAY)


def subject(pack: RulePack, include_proposed: bool = False) -> SubjectResult:
    """Assess the model subject against the guidance pack."""
    return assess_subject(
        "model-1", "model", pack, FACTS, as_of=AS_OF, include_proposed=include_proposed
    )


def rule_result(result: SubjectResult, rule_id: str) -> RuleResult:
    """The RuleResult for rule_id in a SubjectResult."""
    return next(r for regime in result.regimes for r in regime.rules if r.rule_id == rule_id)


def rule_lines(memo: str, rule_id: str) -> list[str]:
    """Every memo line that belongs to rule_id."""
    return [line for line in memo.splitlines() if line.startswith(f"- [{rule_id}] ")]


# ---- rules.py: the Literal and _effective_problems ----------------------------------------


def test_guidance_rules_load(pack: RulePack) -> None:
    """Rule's law_status accepts "guidance"; the pack loads with its from and basis."""
    by_id = {r.id: r for r in pack.rules}
    assert by_id[GUIDE].law_status == "guidance"
    assert by_id[HELPER].law_status == "guidance"
    assert by_id[USES].law_status == "in_force"
    assert by_id[GUIDE].effective.from_ == date(2026, 1, 1)
    assert by_id[GUIDE].effective.basis == "synthetic test fixture"


def test_guidance_without_from_refused() -> None:
    """A guidance rule needs effective.from, as an in-force rule does."""
    with pytest.raises(RuleError) as excinfo:
        load_rule_pack(NO_FROM, SOURCES, TODAY)
    assert "guidance rule needs effective.from" in str(excinfo.value)


def test_guidance_from_without_basis_refused(tmp_path: Path) -> None:
    """A guidance rule's from needs a basis."""
    data = load_yaml((GUIDANCE_PACK / f"{GUIDE}.yaml").read_text(encoding="utf-8"))
    del data["effective"]["basis"]
    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()
    (rules_dir / f"{GUIDE}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(RuleError) as excinfo:
        load_rule_pack(rules_dir, SOURCES, TODAY)
    assert "effective.from needs effective.basis" in str(excinfo.value)


def test_other_law_status_still_refused(tmp_path: Path) -> None:
    """Only in_force, proposed and guidance are law_status values."""
    data = load_yaml((GUIDANCE_PACK / f"{GUIDE}.yaml").read_text(encoding="utf-8"))
    data["law_status"] = "advisory"
    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()
    (rules_dir / f"{GUIDE}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(RuleError) as excinfo:
        load_rule_pack(rules_dir, SOURCES, TODAY)
    assert "law_status" in str(excinfo.value)
    assert "'guidance'" in str(excinfo.value)


# ---- results.py: _unpublished, the RuleResult validator, filtering, _check_no_proposed -----


def test_guidance_published_after_as_of_not_flagged(pack: RulePack) -> None:
    """_unpublished: a guidance rule is never flagged in force but unpublished."""
    result = assess_rule_final(GUIDE, pack, FACTS, as_of=AS_OF)
    assert result.law_status == "guidance"
    assert result.in_force_unpublished is False


def test_rule_result_refuses_guidance_with_unpublished_flag(pack: RulePack) -> None:
    """The RuleResult validator allows the flag only for in_force."""
    result = assess_rule_final(GUIDE, pack, FACTS, as_of=AS_OF)
    with pytest.raises(ValueError, match="in_force_unpublished can be True only"):
        RuleResult(**{**dict(result), "in_force_unpublished": True})


@pytest.mark.parametrize("include_proposed", [False, True])
def test_guidance_included_whatever_include_proposed(
    pack: RulePack, include_proposed: bool
) -> None:
    """Filtering: a guidance rule is a top-level rule assessed by default; never excluded."""
    result = subject(pack, include_proposed)
    ids = [r.rule_id for regime in result.regimes for r in regime.rules]
    assert ids == [GUIDE, USES]
    assert result.excluded_proposed == ()
    assert result.not_in_effect == ()


def test_include_proposed_does_not_change_guidance_result(pack: RulePack) -> None:
    """The two include_proposed settings give the same result."""
    assert subject(pack, False) == subject(pack, True)


def test_in_force_rule_bound_by_guidance_helper_allowed(pack: RulePack) -> None:
    """_check_no_proposed: guidance is not proposed law, so relying on it does not raise."""
    result = rule_result(subject(pack, include_proposed=False), USES)
    assert result.law_status == "in_force"
    assert result.outcome == Outcome.APPLIES


# ---- render.py and templates.py ----------------------------------------------------------


def test_guidance_template_text_exact() -> None:
    """GUIDANCE_NOT_BINDING is the approved W1 text, word for word."""
    assert templates.GUIDANCE_NOT_BINDING == W1


def test_result_json_prints_guidance(pack: RulePack) -> None:
    """render_result_json prints law_status "guidance" for the rule and its result."""
    data = json.loads(render_result_json(subject(pack), pack, FACTS))
    in_pack = {r["id"]: r["law_status"] for r in data["rules_in_pack"]}
    assert in_pack == {GUIDE: "guidance", HELPER: "guidance", USES: "in_force"}
    rules = [r for regime in data["result"]["regimes"] for r in regime["rules"]]
    assert {r["rule_id"]: r["law_status"] for r in rules} == {GUIDE: "guidance", USES: "in_force"}
    assert '"law_status": "guidance"' in render_result_json(subject(pack), pack, FACTS)


def test_memo_prints_guidance_line_not_proposed(pack: RulePack) -> None:
    """The memo prints W1 for the guidance rule, just before its Source line; no
    PROPOSED_ASSESSED, no in-force-unpublished line, and the normal effective line."""
    lines = rule_lines(render_memo(subject(pack), pack, FACTS), GUIDE)
    guidance_line = (
        "- [TEST-GUIDE-001] This rule is based on guidance that describes itself as not"
        " binding. v0 expresses no view on the legal effect of that guidance."
    )
    assert lines.count(guidance_line) == 1
    position = lines.index(guidance_line)
    assert lines[position + 1].startswith("- [TEST-GUIDE-001] Source: ")
    assert not any("Proposed law" in line for line in lines)
    assert not any("but not published until" in line for line in lines)
    assert not any("No effective date recorded" in line for line in lines)
    assert (
        "- [TEST-GUIDE-001] In effect from 2026-01-01. Basis for the dates:"
        " synthetic test fixture." in lines
    )


def test_memo_in_force_rule_has_no_guidance_line(pack: RulePack) -> None:
    """The in-force rule bound by a guidance helper gets no guidance line of its own."""
    lines = rule_lines(render_memo(subject(pack), pack, FACTS), USES)
    assert not any("describes itself as not binding" in line for line in lines)


# ---- divergence.py ------------------------------------------------------------------------


def test_divergence_row_carries_guidance(pack: RulePack) -> None:
    """A divergence row's law_status is "guidance" for the guidance rule."""
    table = divergence_table(subject(pack), pack)
    assert {row.rule_id: row.law_status for row in table.rows} == {
        GUIDE: "guidance",
        USES: "in_force",
    }

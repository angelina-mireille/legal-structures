"""Tests for the DHS rule pack in rules/ (DS3c: D85, D88).

The pack loads cleanly, and every fact a rule reads is in the fact-spec table and the
facts register. No legal result is computed here (see tests/test_product_x_rules.py).
"""

import re
from datetime import date
from pathlib import Path

from core.rules import AllExpr, AnyExpr, FactExpr, NotExpr, RulePack, load_rule_pack
from downstream.facts import FACT_SPECS

TODAY = date(2026, 11, 30)
REPO = Path(__file__).resolve().parent.parent
REGISTER = REPO / "docs" / "facts-register.md"
RULE_IDS = ("US-DHS-2026-01-APPLIES", "US-DHS-2026-01-EXCLUDE", "US-DHS-2026-01-REMOVE")


def load_pack() -> RulePack:
    """The rule pack in rules/, checked against sources/, as of TODAY."""
    return load_rule_pack(REPO / "rules", REPO / "sources", TODAY)


def leaf_facts(expr: AllExpr | AnyExpr | NotExpr | FactExpr) -> set[str]:
    """Every fact named by a leaf of the expression."""
    if isinstance(expr, FactExpr):
        return {expr.fact}
    if isinstance(expr, NotExpr):
        return leaf_facts(expr.not_)
    children = expr.all if isinstance(expr, AllExpr) else expr.any
    return set().union(*(leaf_facts(child) for child in children))


def rule_facts(pack: RulePack) -> set[str]:
    """Every fact read by any trigger or interpretation in the pack."""
    found: set[str] = set()
    for rule in pack.rules:
        if rule.trigger is not None:
            found |= leaf_facts(rule.trigger)
        for reading in rule.interpretations or ():
            found |= leaf_facts(reading.trigger)
    return found


def register_rows() -> set[str]:
    """Every backticked first-column fact string in any table of the register."""
    text = REGISTER.read_text(encoding="utf-8")
    return set(re.findall(r"^\| `([a-z][a-z0-9_.]*)` \|", text, flags=re.MULTILINE))


def test_pack_loads_with_no_warnings() -> None:
    """The three DHS rules load, with no STALE or NOT_VERIFIED warning."""
    pack = load_pack()
    assert tuple(rule.id for rule in pack.rules) == RULE_IDS
    assert pack.warnings == ()


def test_every_rule_fact_is_specified_and_registered() -> None:
    """Each fact a rule reads is a FACT_SPECS fact and a register row (closes D34's item)."""
    facts = rule_facts(load_pack())
    assert facts
    table = {spec.fact for spec in FACT_SPECS}
    assert sorted(facts - table) == []
    assert sorted(facts - register_rows()) == []

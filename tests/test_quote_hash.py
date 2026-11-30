"""Tests for scripts/quote_hash.py: the Text field of an extracts entry and its hash (D87).

The real extracts file is notes/b1-extracts.md. Failure cases use small files in tmp_path.
"""

import hashlib
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from quote_hash import EXTRACTS_PATH, QuoteHashError, extract_text, quote_hash

from core.rules import load_rule_pack

TODAY = date(2026, 11, 30)
REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "quote_hash.py"


def write_extracts(tmp_path: Path, text: str) -> Path:
    """Write a synthetic extracts file and return its path."""
    path = tmp_path / "extracts.md"
    path.write_text(text, encoding="utf-8")
    return path


# ---- The real file ----------------------------------------------------------------------


def test_default_path_is_the_extracts_file() -> None:
    """With no path, the script reads notes/b1-extracts.md."""
    assert EXTRACTS_PATH == REPO / "notes" / "b1-extracts.md"


def test_footnote_8_text_no_continuation_indent() -> None:
    """Footnote 8 ("####" heading, lines stored with no indent): exact Text bytes."""
    text = extract_text("Footnote 8")
    assert len(text) == 679
    assert text[:20] == "The Secretary of Hom"
    assert text[-20:] == "ered by clause (ii)."
    assert "\n(ii)The Secretary" in text


def test_required_actions_text_keeps_two_space_indent() -> None:
    """Required Actions 1-2 ("###" heading, two-space continuation): indent kept."""
    text = extract_text("Order, Required Actions 1-2")
    assert len(text) == 686
    assert text[:20] == "1. Exclude DeepSeek,"
    assert text[-20:] == " as described below."
    assert "\n  2. Remove products" in text


def test_hash_is_sha256_of_utf8_text() -> None:
    """quote_hash is 'sha256:' plus the hex digest of the Text field's UTF-8 bytes."""
    text = extract_text("Order, Applies To")
    expected = "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert quote_hash("Order, Applies To") == expected


def test_cli_prints_the_hash() -> None:
    """Run as a script, it prints the hash and exits 0."""
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "Order, Applies To"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0
    assert done.stdout == quote_hash("Order, Applies To") + "\n"


def test_cli_fails_on_unknown_heading() -> None:
    """Run as a script with an unknown heading, it exits 1."""
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "No such heading anywhere"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 1
    assert "No such heading anywhere" in done.stderr


# ---- Failure cases (synthetic files) ------------------------------------------------------

GOOD = '### Test entry\n- Source: test\n- Text: "line one\n  line two"\n- For: test\n'


def test_synthetic_entry_parsed(tmp_path: Path) -> None:
    """A two-line entry: the text between the quotes, LF, no trailing newline."""
    assert extract_text("Test entry", write_extracts(tmp_path, GOOD)) == "line one\n  line two"


def test_text_ends_at_next_heading_or_end_of_file(tmp_path: Path) -> None:
    """With no field line after it, Text ends before the next heading, or at end of file."""
    at_heading = '### A\n- Text: "one"\n### B\n- Text: "two"'
    path = write_extracts(tmp_path, at_heading)
    assert extract_text("A", path) == "one"
    assert extract_text("B", path) == "two"


def test_heading_with_no_match_fails(tmp_path: Path) -> None:
    """A heading that is not in the file fails."""
    with pytest.raises(QuoteHashError, match="no heading"):
        extract_text("Other entry", write_extracts(tmp_path, GOOD))


def test_heading_with_two_matches_fails(tmp_path: Path) -> None:
    """A heading that appears twice (### and ####) fails."""
    twice = GOOD + GOOD.replace("### Test entry", "#### Test entry")
    with pytest.raises(QuoteHashError, match="2 headings"):
        extract_text("Test entry", write_extracts(tmp_path, twice))


def test_heading_must_match_the_whole_line(tmp_path: Path) -> None:
    """A heading line with more text after it is not a match."""
    with pytest.raises(QuoteHashError, match="no heading"):
        extract_text("Test", write_extracts(tmp_path, GOOD))


def test_last_line_without_closing_quote_fails(tmp_path: Path) -> None:
    """A Text field whose last line does not end in a quote mark fails."""
    broken = '### Test entry\n- Text: "line one\n  line two\n- For: test\n'
    with pytest.raises(QuoteHashError, match="does not end"):
        extract_text("Test entry", write_extracts(tmp_path, broken))


def test_entry_without_text_field_fails(tmp_path: Path) -> None:
    """An entry with no Text field before the next heading fails."""
    no_text = '### Test entry\n- Source: test\n### Next\n- Text: "x"\n'
    with pytest.raises(QuoteHashError, match="no Text field"):
        extract_text("Test entry", write_extracts(tmp_path, no_text))


# ---- Every rule in rules/ ------------------------------------------------------------------


def test_every_rule_hash_recomputes_from_its_extract() -> None:
    """Each rule names its extract, and its pinpoint_quote_hash recomputes from it."""
    pack = load_rule_pack(REPO / "rules", REPO / "sources", TODAY)
    assert pack.rules
    for rule in pack.rules:
        heading = rule.citation.extract_heading
        assert heading is not None, f"{rule.id}: no extract_heading"
        assert quote_hash(heading) == rule.citation.pinpoint_quote_hash, rule.id

"""Print the quote hash of one entry in notes/b1-extracts.md (D87).

Run with: uv run python scripts/quote_hash.py "<extract heading>"

The entry is the one line that is exactly "### <heading>" or "#### <heading>". Its Text
field runs from just after '- Text: "' to the closing '"' on the last line before the
next field line (matching ^- [A-Z][A-Za-z ]*:), the next heading, or the end of the file.
Indentation is kept as stored, lines are joined with LF, nothing is normalised, and there
is no trailing newline. The hash is "sha256:" plus the hex digest of the UTF-8 bytes.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from typing import Final

EXTRACTS_PATH: Final[Path] = Path(__file__).resolve().parent.parent / "notes" / "b1-extracts.md"
TEXT_PREFIX: Final[str] = '- Text: "'
FIELD_LINE: Final[re.Pattern[str]] = re.compile(r"^- [A-Z][A-Za-z ]*:")


class QuoteHashError(Exception):
    """Raised when an entry or its Text field cannot be found exactly."""


def _is_heading(line: str) -> bool:
    """A Markdown heading line."""
    return line.startswith("#")


def _entry_start(lines: list[str], heading: str) -> int:
    """The index of the one heading line for heading; fails on zero or several."""
    wanted = {f"### {heading}", f"#### {heading}"}
    found = [i for i, line in enumerate(lines) if line in wanted]
    if not found:
        raise QuoteHashError(f"no heading line for {heading!r}")
    if len(found) > 1:
        raise QuoteHashError(f"{len(found)} headings match {heading!r}; expected exactly one")
    return found[0]


def _text_start(lines: list[str], start: int, heading: str) -> int:
    """The index of the entry's '- Text: "' line, before the next heading."""
    for i in range(start + 1, len(lines)):
        if _is_heading(lines[i]):
            break
        if lines[i].startswith(TEXT_PREFIX):
            return i
    raise QuoteHashError(f"no Text field in the entry {heading!r}")


def _text_end(lines: list[str], first: int) -> int:
    """The index after the Text field's last line."""
    end = first + 1
    while end < len(lines) and not FIELD_LINE.match(lines[end]) and not _is_heading(lines[end]):
        end += 1
    return end


def extract_text(heading: str, path: Path = EXTRACTS_PATH) -> str:
    """The Text field of the entry headed heading, exactly as stored, without the quotes."""
    lines = path.read_text(encoding="utf-8").split("\n")
    first = _text_start(lines, _entry_start(lines, heading), heading)
    body = lines[first : _text_end(lines, first)]
    body[0] = body[0][len(TEXT_PREFIX) :]
    if not body[-1].endswith('"'):
        raise QuoteHashError(f"the Text field of {heading!r} does not end in a quote mark")
    body[-1] = body[-1][:-1]
    return "\n".join(body)


def quote_hash(heading: str, path: Path = EXTRACTS_PATH) -> str:
    """'sha256:' plus the hex digest of the entry's Text field in UTF-8."""
    return "sha256:" + hashlib.sha256(extract_text(heading, path).encode("utf-8")).hexdigest()


def main(argv: list[str]) -> int:
    """Print the hash for the one heading given; exit 1 with a message on failure."""
    if len(argv) != 1:
        print('usage: quote_hash.py "<extract heading>"', file=sys.stderr)
        return 1
    try:
        print(quote_hash(argv[0]))
    except QuoteHashError as err:
        print(f"quote_hash: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Stored sources: every record with stored: true matches the file it names (D99).

The sha256 in each record covers the raw bytes as retrieved or saved (A2), so the stored
file under sources/text/ must hash to exactly that value.
"""

import hashlib
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
SOURCES = REPO / "sources"


def stored_records() -> list[tuple[str, dict]]:
    """(filename, data) for every source record with stored: true."""
    found: list[tuple[str, dict]] = []
    for path in sorted(SOURCES.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if data.get("stored") is True:
            found.append((path.name, data))
    return found


def test_every_stored_source_matches_its_sha256() -> None:
    """Each stored record's text_file exists and its SHA-256 equals the record's sha256."""
    records = stored_records()
    assert records, "no stored source records found"
    problems: list[str] = []
    for name, data in records:
        path = REPO / data["text_file"]
        if not path.is_file():
            problems.append(f"{name}: text_file {data['text_file']} does not exist")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != data["sha256"]:
            problems.append(
                f"{name}: {data['text_file']} hashes to {digest}, record says {data['sha256']}"
            )
    assert not problems, "\n".join(problems)

"""No source names in code: rule code and scripts never name an excluded source.

The terms come from the search_terms of every record in data/excluded-sources/. Every
text file under src/, scripts/ and rules/ (once it exists) is scanned, case-insensitive.
docs/, notes/, tests/ and data/ are not scanned.
"""

from datetime import date
from pathlib import Path

from downstream.excluded_sources import load_excluded_sources

TODAY = date(2026, 11, 28)
REPO = Path(__file__).resolve().parent.parent
REAL_RECORDS = REPO / "data" / "excluded-sources"
REAL_SOURCES = REPO / "sources"
SCAN_ROOTS = ("src", "scripts", "rules")
REQUIRED_ROOTS = ("src", "scripts")


def search_terms() -> set[str]:
    """Every search term of every real record."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, TODAY).records
    return {term for record in records for term in record.search_terms}


def text_files(root: Path) -> list[tuple[Path, str]]:
    """(path, text) for every UTF-8 text file under root, skipping __pycache__."""
    found: list[tuple[Path, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        data = path.read_bytes()
        if b"\x00" in data:
            continue
        try:
            found.append((path, data.decode("utf-8")))
        except UnicodeDecodeError:
            continue
    return found


def scan_hits(base: Path, roots: tuple[str, ...], terms: set[str]) -> list[str]:
    """'file:line: term' for every term found, case-insensitive, under each existing root."""
    hits: list[str] = []
    for name in roots:
        root = base / name
        if not root.is_dir():
            continue
        for path, text in text_files(root):
            for number, line in enumerate(text.splitlines(), start=1):
                lowered = line.lower()
                hits += [
                    f"{path.relative_to(base).as_posix()}:{number}: {term}"
                    for term in sorted(terms)
                    if term in lowered
                ]
    return hits


def test_code_names_no_excluded_source() -> None:
    """No scanned file contains a search term; any hit is reported as file:line."""
    terms = search_terms()
    assert terms, "no search terms found in data/excluded-sources"
    for name in REQUIRED_ROOTS:
        assert (REPO / name).is_dir(), f"{name}/ is missing"
    scanned = sum(len(text_files(REPO / n)) for n in SCAN_ROOTS if (REPO / n).is_dir())
    assert scanned > 0
    hits = scan_hits(REPO, SCAN_ROOTS, terms)
    assert not hits, "source names found in code:\n" + "\n".join(hits)


def test_scan_reports_planted_file_and_line(tmp_path: Path) -> None:
    """The scan finds a planted synthetic term, case-insensitive, and reports file:line."""
    src = tmp_path / "src"
    src.mkdir()
    (src / "clean.py").write_text("x = 1\n", encoding="utf-8")
    (src / "planted.py").write_text('a = 1\nb = "Example WIDGETCO name"\n', encoding="utf-8")
    assert scan_hits(tmp_path, ("src",), {"widgetco"}) == ["src/planted.py:2: widgetco"]

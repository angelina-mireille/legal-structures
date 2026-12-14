"""No source names in code or data: no scanned file names an excluded source.

The terms come from the search_terms of every record in data/excluded-sources/. Every
text file under src/, scripts/, rules/ (once it exists) and data/ is scanned,
case-insensitive, except data/excluded-sources/, which holds the terms on purpose.
README.md and docs/plan.md are scanned as files; the rest of docs/, and notes/, tests/ and
sources/, are not scanned.
"""

from pathlib import Path

import pytest
from fixed_dates import RECORDS_TODAY

from downstream.excluded_sources import load_excluded_sources

REPO = Path(__file__).resolve().parent.parent
REAL_RECORDS = REPO / "data" / "excluded-sources"
REAL_SOURCES = REPO / "sources"
SCAN_ROOTS = ("src", "scripts", "rules", "data", "README.md", "docs/plan.md")
SKIP = ("data/excluded-sources",)
REQUIRED_ROOTS = ("src", "scripts")


def search_terms() -> set[str]:
    """Every search term of every real record."""
    records = load_excluded_sources(REAL_RECORDS, REAL_SOURCES, RECORDS_TODAY).records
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


def scanned_files(
    base: Path, roots: tuple[str, ...], skip: tuple[str, ...] = ()
) -> list[tuple[Path, str]]:
    """(path, text) for every text file under each existing root, except under skip.

    A root may also be a single file, such as "README.md"; it is read as UTF-8.
    skip holds folders as paths relative to base, such as "data/excluded-sources".
    """
    found: list[tuple[Path, str]] = []
    for name in roots:
        root = base / name
        if root.is_file():
            found.append((root, root.read_text(encoding="utf-8")))
            continue
        if not root.is_dir():
            continue
        for path, text in text_files(root):
            relative = path.relative_to(base).as_posix()
            if not any(relative.startswith(folder + "/") for folder in skip):
                found.append((path, text))
    return found


def scan_hits(
    base: Path, roots: tuple[str, ...], terms: set[str], skip: tuple[str, ...] = ()
) -> list[str]:
    """'file:line: term' for every term found, case-insensitive, in the scanned files."""
    hits: list[str] = []
    for path, text in scanned_files(base, roots, skip):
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
    assert scanned_files(REPO, SCAN_ROOTS, SKIP)
    hits = scan_hits(REPO, SCAN_ROOTS, terms, SKIP)
    assert not hits, "source names found in code:\n" + "\n".join(hits)


def test_scan_reports_planted_file_and_line(tmp_path: Path) -> None:
    """The scan finds a planted synthetic term, case-insensitive, and reports file:line."""
    src = tmp_path / "src"
    src.mkdir()
    (src / "clean.py").write_text("x = 1\n", encoding="utf-8")
    (src / "planted.py").write_text('a = 1\nb = "Example WIDGETCO name"\n', encoding="utf-8")
    assert scan_hits(tmp_path, ("src",), {"widgetco"}) == ["src/planted.py:2: widgetco"]


def test_scan_covers_data_except_excluded_sources() -> None:
    """data/ is scanned, the known-regimes file included; data/excluded-sources/ is not."""
    scanned = [p.relative_to(REPO).as_posix() for p, _ in scanned_files(REPO, SCAN_ROOTS, SKIP)]
    assert "data/known-regimes.yaml" in scanned
    assert not [p for p in scanned if p.startswith("data/excluded-sources/")]
    assert (REPO / "data" / "excluded-sources").is_dir()


def test_scan_skips_listed_folder(tmp_path: Path) -> None:
    """A planted term under a skipped folder is not reported; elsewhere in data/ it is."""
    skipped = tmp_path / "data" / "excluded-sources"
    skipped.mkdir(parents=True)
    (skipped / "record.yaml").write_text("term: widgetco\n", encoding="utf-8")
    (tmp_path / "data" / "other.yaml").write_text("x: 1\nnote: WidgetCo\n", encoding="utf-8")
    hits = scan_hits(tmp_path, ("data",), {"widgetco"}, ("data/excluded-sources",))
    assert hits == ["data/other.yaml:2: widgetco"]


def test_scan_covers_readme_and_plan() -> None:
    """README.md and docs/plan.md are among the scanned files (DS10a)."""
    scanned = [p.relative_to(REPO).as_posix() for p, _ in scanned_files(REPO, SCAN_ROOTS, SKIP)]
    assert "README.md" in scanned
    assert "docs/plan.md" in scanned


@pytest.mark.parametrize("name", ["README.md", "docs/plan.md"])
def test_scan_finds_term_planted_in_scanned_file(name: str, tmp_path: Path) -> None:
    """A planted synthetic term in a copy of a scanned file is found and reported as
    file:line."""
    copy = tmp_path / name
    copy.parent.mkdir(parents=True, exist_ok=True)
    text = (REPO / name).read_text(encoding="utf-8") + "Planted WidgetCo line\n"
    copy.write_text(text, encoding="utf-8")
    line = len(text.splitlines())
    assert scan_hits(tmp_path, (name,), {"widgetco"}) == [f"{name}:{line}: widgetco"]

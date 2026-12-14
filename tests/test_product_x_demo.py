"""DS10a: product_x_outputs, the one-command demo (scripts/product_x_demo.py) and the README.

The demo's standard output is the report, byte for byte; every other message goes to standard
error. --out writes the seven pinned outputs to a folder outside the repository.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from datetime import date
from pathlib import Path

import product_x_demo as demo
import pytest
from test_product_x_rules import PX, REPO

from core.graph import GraphError
from downstream import product_x as px

SNAPSHOTS = REPO / "tests" / "snapshots"
REPORT = "product_x_report.md"
NAMES = (
    "product_x_report.md",
    "product_x_dhs_memo.md",
    "product_x_dhs_result.json",
    "product_x_three_regime_memo.md",
    "product_x_three_regime_result.json",
    "product_x_eu_memo.md",
    "product_x_eu_result.json",
)
OUTSIDE_NAME = "ds10a-demo-out"
# The script's six message texts: T2 to T7 as approved by AM (12 December 2026), copied by
# script from the approved section; never retyped.
APPROVED_MESSAGES: dict[str, str] = {
    "DEMO_DESCRIPTION": (
        "Print the Product X report (synthetic example). With --out, also write the "
        "report, the three memos and their JSON results to a folder outside the "
        "repository."
    ),
    "DEMO_OUT_HELP": (
        "folder outside the repository to write the seven files to; created if missing"
    ),
    "DEMO_WROTE": "Wrote {n} files to {folder}.",
    "DEMO_OUT_INSIDE_REPO": "--out must name a folder outside the repository: {folder}",
    "DEMO_FILE_EXISTS": "{path} already exists; nothing was written.",
    "DEMO_BUILD_FAILED": "Product X could not be built: {error}",
}


def snapshot(name: str) -> bytes:
    """A pinned snapshot's bytes."""
    return (SNAPSHOTS / name).read_bytes()


def test_outputs_are_the_seven_snapshots() -> None:
    """product_x_outputs(PX), built here without the test cache, has exactly the seven keys
    in order, and each value equals its snapshot byte for byte."""
    outputs = px.product_x_outputs(PX)
    assert tuple(outputs) == px.OUTPUT_NAMES
    for name, text in outputs.items():
        assert text.encode("utf-8") == snapshot(name), name


def test_demo_setup_equals_px() -> None:
    """The script's own setup equals the tests' PX: the same folders and the same four dates."""
    assert demo.demo_setup() == PX


def test_main_prints_the_report(capsysbinary: pytest.CaptureFixture[bytes]) -> None:
    """With no arguments: exit 0, standard output is the report snapshot, standard error is
    empty."""
    assert demo.main([]) == 0
    out, err = capsysbinary.readouterr()
    assert out == snapshot(REPORT)
    assert err == b""


def test_help_leaves_standard_output_empty(capsysbinary: pytest.CaptureFixture[bytes]) -> None:
    """--help exits 0 and prints nothing to standard output."""
    with pytest.raises(SystemExit) as exited:
        demo.main(["--help"])
    assert exited.value.code == 0
    out, _ = capsysbinary.readouterr()
    assert out == b""


def test_out_writes_the_seven_files(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """--out creates the folder and writes the seven snapshots; the report still goes to
    standard output and standard error is exactly the filled DEMO_WROTE line."""
    folder = tmp_path / "new" / "demo"
    assert demo.main(["--out", str(folder)]) == 0
    out, err = capsysbinary.readouterr()
    assert sorted(p.name for p in folder.iterdir()) == sorted(NAMES)
    for name in NAMES:
        assert (folder / name).read_bytes() == snapshot(name), name
    assert out == snapshot(REPORT)
    assert err.decode("utf-8") == demo.DEMO_WROTE.format(n=7, folder=folder.resolve()) + "\n"


def _root(tmp_path: Path) -> Path:
    return REPO


def _tests_folder(tmp_path: Path) -> Path:
    return REPO / "tests"


def _dot_dot(tmp_path: Path) -> Path:
    return REPO / "scripts" / ".." / OUTSIDE_NAME


def _symlink(tmp_path: Path) -> Path:
    link = tmp_path / "link-to-repo"
    link.symlink_to(REPO, target_is_directory=True)
    return link / OUTSIDE_NAME


@pytest.mark.parametrize(
    "make", [_root, _tests_folder, _dot_dot, _symlink], ids=["root", "tests", "dotdot", "symlink"]
)
def test_out_inside_repo_is_refused(
    make: Callable[[Path], Path], tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """A folder inside the repository, judged after resolving the path, gives exit 2 and
    DEMO_OUT_INSIDE_REPO, and creates nothing."""
    folder = make(tmp_path)
    resolved = folder.resolve()
    existed = resolved.exists()
    assert demo.main(["--out", str(folder)]) == 2
    out, err = capsysbinary.readouterr()
    assert out == b""
    assert err.decode("utf-8") == demo.DEMO_OUT_INSIDE_REPO.format(folder=resolved) + "\n"
    assert resolved.exists() == existed
    assert not [name for name in NAMES if (resolved / name).exists()]


def test_out_naming_a_file_is_refused(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """--out naming an existing file, not a folder, gives exit 2 and DEMO_FILE_EXISTS with
    that path, before anything is built; the file is unchanged."""
    target = tmp_path / "not-a-folder"
    target.write_bytes(b"x")
    assert demo.main(["--out", str(target)]) == 2
    out, err = capsysbinary.readouterr()
    assert out == b""
    assert err.decode("utf-8") == demo.DEMO_FILE_EXISTS.format(path=target.resolve()) + "\n"
    assert target.read_bytes() == b"x"


def test_out_under_a_file_is_refused(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """--out <file>/sub, whose nearest existing parent is a file, gives exit 2 and
    DEMO_FILE_EXISTS with the file's path, before anything is built; the file is unchanged and
    no folder is created."""
    target = tmp_path / "not-a-folder"
    target.write_bytes(b"x")
    assert demo.main(["--out", str(target / "sub")]) == 2
    out, err = capsysbinary.readouterr()
    assert out == b""
    assert err.decode("utf-8") == demo.DEMO_FILE_EXISTS.format(path=target.resolve()) + "\n"
    assert target.read_bytes() == b"x"
    assert [p.name for p in tmp_path.iterdir()] == [target.name]


def test_out_with_an_existing_file_is_refused(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """A folder where one of the seven files exists gives exit 2 and DEMO_FILE_EXISTS; no other
    file is created and the existing one is unchanged."""
    folder = tmp_path / "demo"
    folder.mkdir()
    existing = folder / "product_x_eu_memo.md"
    existing.write_bytes(b"x")
    assert demo.main(["--out", str(folder)]) == 2
    out, err = capsysbinary.readouterr()
    assert out == b""
    assert err.decode("utf-8") == demo.DEMO_FILE_EXISTS.format(path=existing.resolve()) + "\n"
    assert [p.name for p in folder.iterdir()] == [existing.name]
    assert existing.read_bytes() == b"x"


def test_loader_error_gives_exit_1_and_no_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """A broken input (a tmp copy of the example with an unreadable graph.yaml) gives exit 1,
    DEMO_BUILD_FAILED with the loader's message on standard error, and no traceback."""
    example = tmp_path / "product-x"
    shutil.copytree(PX.example, example)
    (example / "graph.yaml").write_text("nodes: [\n", encoding="utf-8")
    broken = PX.model_copy(update={"example": example})
    with pytest.raises(GraphError) as raised:
        px.product_x_outputs(broken)
    monkeypatch.setattr(demo, "demo_setup", lambda: broken)
    assert demo.main([]) == 1
    out, err = capsysbinary.readouterr()
    assert out == b""
    assert err.decode("utf-8") == demo.DEMO_BUILD_FAILED.format(error=str(raised.value)) + "\n"
    assert b"Traceback" not in err


def test_readme_states_the_report_as_of_date() -> None:
    """The README's prose as-of date is the report snapshot's as-of date (ISO in its title)."""
    title = snapshot(REPORT).decode("utf-8").split("\n")[0]
    found = re.fullmatch(r"# .* as of (\d{4}-\d{2}-\d{2})", title)
    assert found, title
    as_of = date.fromisoformat(found.group(1))
    prose = f"{as_of.day} {as_of:%B} {as_of.year}"
    assert f"as of {prose}" in (REPO / "README.md").read_text(encoding="utf-8")


def test_message_constants_are_the_approved_texts() -> None:
    """The script's six message constants equal the approved texts T2 to T7 exactly."""
    for name, text in APPROVED_MESSAGES.items():
        assert getattr(demo, name) == text, name

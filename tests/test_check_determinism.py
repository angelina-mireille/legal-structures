"""C8: the determinism check (scripts/check_determinism.py).

One test starts real processes: main(["--runs", "3"]), one run of each kind plus the preflight
for kinds 1 and 2. Every other test calls the script's pure functions with made-up outputs,
paths and probe results, and starts no process.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import check_determinism as cd
import pytest
from test_product_x_rules import REPO

SNAPSHOTS = REPO / "tests" / "snapshots"
NAMES = (
    "product_x_report.md",
    "product_x_dhs_memo.md",
    "product_x_dhs_result.json",
    "product_x_three_regime_memo.md",
    "product_x_three_regime_result.json",
    "product_x_eu_memo.md",
    "product_x_eu_result.json",
)
# The script's sixteen texts: W1 to W16 as approved by AM (14 December 2026), copied by
# script from the approved section; never retyped.
APPROVED_TEXTS: dict[str, str] = {
    "DETERMINISM_DESCRIPTION": (
        "Check that the Product X demo gives the same output in every run. Each run "
        "is a separate process with its own hash seed (PYTHONHASHSEED); some runs "
        "also change the time zone, the locale or the working directory. Every output "
        "of every run must equal its snapshot byte for byte, and no output may "
        "contain the path of the repository, of the home directory or of the output "
        "folder of its run."
    ),
    "DETERMINISM_RUNS_HELP": (
        "number of runs, each a separate process with its own hash seed; default 100"
    ),
    "DETERMINISM_RUNS_REFUSED": "--runs must be at least 1: {runs}",
    "DETERMINISM_RUN_LABEL": "Run {n} of {runs} ({settings})",
    "DETERMINISM_SETTING_CWD": "started in its output folder",
    "DETERMINISM_SUMMARY": "{name}: {agree} of {runs} runs equal the snapshot (sha256 {hash}).",
    "DETERMINISM_STDOUT_NAME": "standard output",
    "DETERMINISM_PASSED": (
        "{runs} of {runs} runs equal the snapshots. No output contains the path of "
        "the repository, of the home directory or of the output folder of its run."
    ),
    "DETERMINISM_DIFFERS": "{run}: {name} differs from the snapshot, first at line {line}.",
    "DETERMINISM_NOT_WRITTEN": "{run}: {name} was not written.",
    "DETERMINISM_DEMO_FAILED": (
        "{run}: the demo exited with code {code}; its standard error follows."
    ),
    "DETERMINISM_REPO_PATH": "{run}: {name} contains the path of the repository.",
    "DETERMINISM_HOME_PATH": "{run}: {name} contains the path of the home directory.",
    "DETERMINISM_OUT_PATH": "{run}: {name} contains the path of its output folder.",
    "DETERMINISM_FAILED": "{failed} of {runs} runs failed; the first failure follows.",
    "DETERMINISM_SETTING_NOT_APPLIED": (
        "{setting} did not take effect in a test process (found {found}); no run was started."
    ),
}

KIRITIMATI = "TZ=Pacific/Kiritimati"
PAGO_PAGO = "TZ=Pacific/Pago_Pago"


def prefix(name: str) -> str:
    """The first 16 hexadecimal characters of a snapshot's sha256."""
    return hashlib.sha256((SNAPSHOTS / name).read_bytes()).hexdigest()[:16]


# ---- The three-run check (starts processes) ------------------------------------------------


def test_three_runs_pass(capsys: pytest.CaptureFixture[str]) -> None:
    """Seeds 0, 1 and 2 (one run of each kind, with the preflight for kinds 1 and 2) exit 0;
    standard error is exactly the eight summary lines and the verdict."""
    assert cd.main(["--runs", "3"]) == 0
    captured = capsys.readouterr()
    named = [(name, name) for name in NAMES] + [(cd.DETERMINISM_STDOUT_NAME, NAMES[0])]
    expected = [
        cd.DETERMINISM_SUMMARY.format(name=name, agree=3, runs=3, hash=prefix(snapshot))
        for name, snapshot in named
    ]
    expected.append(cd.DETERMINISM_PASSED.format(runs=3))
    assert captured.err == "\n".join(expected) + "\n"
    assert captured.out == ""


def test_runs_below_one_refused(capsys: pytest.CaptureFixture[str]) -> None:
    """--runs 0 prints W3 and exits 2, before any process."""
    assert cd.main(["--runs", "0"]) == 2
    captured = capsys.readouterr()
    assert captured.err == cd.DETERMINISM_RUNS_REFUSED.format(runs=0) + "\n"
    assert captured.out == ""


def test_help_goes_to_standard_error(capsys: pytest.CaptureFixture[str]) -> None:
    """--help exits 0 with standard output empty."""
    with pytest.raises(SystemExit) as raised:
        cd.main(["--help"])
    assert raised.value.code == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--runs" in captured.err


# ---- Kinds, settings and labels --------------------------------------------------------------


@pytest.mark.parametrize(
    ("seed", "kind", "settings"),
    [
        (0, 0, (("PYTHONHASHSEED", "0"),)),
        (
            1,
            1,
            (
                ("PYTHONHASHSEED", "1"),
                ("TZ", "Pacific/Kiritimati"),
                ("LC_ALL", "C"),
                ("PYTHONUTF8", "0"),
            ),
        ),
        (2, 2, (("PYTHONHASHSEED", "2"), ("TZ", "Pacific/Pago_Pago"), ("LC_ALL", "C.UTF-8"))),
        (3, 0, (("PYTHONHASHSEED", "3"),)),
        (
            4,
            1,
            (
                ("PYTHONHASHSEED", "4"),
                ("TZ", "Pacific/Kiritimati"),
                ("LC_ALL", "C"),
                ("PYTHONUTF8", "0"),
            ),
        ),
        (5, 2, (("PYTHONHASHSEED", "5"), ("TZ", "Pacific/Pago_Pago"), ("LC_ALL", "C.UTF-8"))),
    ],
)
def test_kind_and_settings(seed: int, kind: int, settings: tuple[tuple[str, str], ...]) -> None:
    """Seed n has kind n mod 3 and that kind's settings, in the order of the table."""
    assert cd.run_kind(seed) == kind
    assert cd.run_settings(seed) == settings


def test_run_env_adds_the_settings() -> None:
    """A run's environment is the base with the run's settings added or replaced."""
    base = {"PATH": "/bin", "TZ": "UTC", "PYTHONHASHSEED": "random"}
    env = cd.run_env(1, base)
    assert env == {
        "PATH": "/bin",
        "TZ": "Pacific/Kiritimati",
        "PYTHONHASHSEED": "1",
        "LC_ALL": "C",
        "PYTHONUTF8": "0",
    }
    assert base == {"PATH": "/bin", "TZ": "UTC", "PYTHONHASHSEED": "random"}


@pytest.mark.parametrize(
    ("n", "runs", "label"),
    [
        (1, 100, "Run 1 of 100 (PYTHONHASHSEED=0)"),
        (
            2,
            100,
            "Run 2 of 100 (PYTHONHASHSEED=1, TZ=Pacific/Kiritimati, LC_ALL=C, PYTHONUTF8=0)",
        ),
        (
            3,
            100,
            "Run 3 of 100 (PYTHONHASHSEED=2, TZ=Pacific/Pago_Pago, LC_ALL=C.UTF-8,"
            " started in its output folder)",
        ),
    ],
)
def test_run_label(n: int, runs: int, label: str) -> None:
    """W4 for one run of each kind; run n has seed n - 1."""
    assert cd.run_label(n, runs) == label


# ---- Problems with one output ----------------------------------------------------------------

SNAPSHOT = b"a\nb\nc\n"
LABEL = "Run 1 of 1 (PYTHONHASHSEED=0)"


@pytest.fixture
def paths(tmp_path: Path) -> cd.SearchPaths:
    """Made-up paths: the repository inside the home directory, the output folder outside."""
    home = tmp_path / "home"
    repo = home / "repo"
    out = tmp_path / "out"
    for folder in (repo, out):
        folder.mkdir(parents=True)
    return cd.search_paths(repo, out, home)


@pytest.mark.parametrize(
    ("data", "line"),
    [(b"a\nX\nc\n", 2), (b"a\nb\nc\nd\n", 4), (b"a\nb\n", 3)],
    ids=["changed", "added-last", "removed-last"],
)
def test_differs(paths: cd.SearchPaths, data: bytes, line: int) -> None:
    """W9 with the first line that differs or exists in only one of the two."""
    assert cd.first_differing_line(data, SNAPSHOT) == line
    assert cd.output_problem(LABEL, "x.md", data, SNAPSHOT, paths) == (
        cd.DETERMINISM_DIFFERS.format(run=LABEL, name="x.md", line=line)
    )


def test_equal_output_has_no_problem(paths: cd.SearchPaths) -> None:
    """An output equal to its snapshot, with no path in it, has no problem."""
    assert cd.output_problem(LABEL, "x.md", SNAPSHOT, SNAPSHOT, paths) is None


def test_not_written(paths: cd.SearchPaths) -> None:
    """W10 for a file that was not written."""
    assert cd.output_problem(LABEL, "x.md", None, SNAPSHOT, paths) == (
        cd.DETERMINISM_NOT_WRITTEN.format(run=LABEL, name="x.md")
    )


def test_repo_path(paths: cd.SearchPaths, tmp_path: Path) -> None:
    """W12; the repository's path also contains the home directory's, and W12 wins."""
    data = SNAPSHOT + str(tmp_path / "home" / "repo").encode()
    assert cd.output_problem(LABEL, "x.md", data, SNAPSHOT, paths) == (
        cd.DETERMINISM_REPO_PATH.format(run=LABEL, name="x.md")
    )


def test_out_path(paths: cd.SearchPaths, tmp_path: Path) -> None:
    """W14 for the run's output folder."""
    data = SNAPSHOT + str(tmp_path / "out").encode()
    assert cd.output_problem(LABEL, "x.md", data, SNAPSHOT, paths) == (
        cd.DETERMINISM_OUT_PATH.format(run=LABEL, name="x.md")
    )


def test_home_path(paths: cd.SearchPaths, tmp_path: Path) -> None:
    """W13 for the home directory."""
    data = SNAPSHOT + str(tmp_path / "home").encode()
    assert cd.output_problem(LABEL, "x.md", data, SNAPSHOT, paths) == (
        cd.DETERMINISM_HOME_PATH.format(run=LABEL, name="x.md")
    )


def test_resolved_path_is_searched(tmp_path: Path) -> None:
    """A path is searched as given and as resolved: an output folder given through a link is
    found by its resolved path too."""
    real = tmp_path / "real-out"
    real.mkdir()
    link = tmp_path / "link-out"
    link.symlink_to(real)
    found = cd.search_paths(tmp_path / "repo", link, tmp_path / "home")
    data = SNAPSHOT + str(real.resolve()).encode()
    assert cd.output_problem(LABEL, "x.md", data, SNAPSHOT, found) == (
        cd.DETERMINISM_OUT_PATH.format(run=LABEL, name="x.md")
    )


def test_root_home_is_not_searched(tmp_path: Path) -> None:
    """A home directory equal to the file system root is not searched."""
    found = cd.search_paths(tmp_path / "repo", tmp_path / "out", Path("/"))
    assert found.home == ()
    assert cd.output_problem(LABEL, "x.md", SNAPSHOT + b"/", SNAPSHOT + b"/", found) is None


# ---- Problems with one run, and the verdict --------------------------------------------------


def snapshots() -> dict[str, bytes]:
    """Made-up snapshots for the seven names."""
    return {name: f"{name}\n".encode() for name in NAMES}


def good_run(seed: int) -> cd.RunResult:
    """A made-up run whose outputs equal the made-up snapshots."""
    snaps = snapshots()
    return cd.RunResult(
        seed=seed, code=0, stdout=snaps[NAMES[0]], stderr=b"Wrote 7 files.\n", files=snaps
    )


def test_demo_failed(paths: cd.SearchPaths) -> None:
    """W11 with the demo's standard error, before any output is looked at."""
    run = cd.RunResult(seed=0, code=1, stdout=b"", stderr=b"boom\n", files={})
    problem = cd.check_run(1, 1, run, snapshots(), paths)
    assert problem == cd.Problem(
        text=cd.DETERMINISM_DEMO_FAILED.format(run=LABEL, code=1),
        stderr=b"boom\n",
    )


def test_first_problem_in_output_order(paths: cd.SearchPaths) -> None:
    """The seven files in order, then standard output: the first problem found is the run's."""
    run = good_run(0)
    files = dict(run.files)
    files[NAMES[5]] = None
    files[NAMES[2]] = b"changed\n"
    changed = cd.RunResult(seed=0, code=0, stdout=b"x\n", stderr=b"", files=files)
    problem = cd.check_run(1, 1, changed, snapshots(), paths)
    assert problem == cd.Problem(
        text=cd.DETERMINISM_DIFFERS.format(run=LABEL, name=NAMES[2], line=1), stderr=None
    )


def test_standard_output_checked_last(paths: cd.SearchPaths) -> None:
    """Standard output is named W7 and compared with the report's snapshot."""
    run = good_run(0)
    changed = cd.RunResult(seed=0, code=0, stdout=b"x\n", stderr=b"", files=run.files)
    problem = cd.check_run(1, 1, changed, snapshots(), paths)
    assert problem == cd.Problem(
        text=cd.DETERMINISM_DIFFERS.format(run=LABEL, name=cd.DETERMINISM_STDOUT_NAME, line=1),
        stderr=None,
    )
    assert cd.check_run(1, 1, good_run(0), snapshots(), paths) is None


def test_agree_counts() -> None:
    """Per output, the runs whose bytes equal the snapshot; a failed demo counts as not equal."""
    files = dict(snapshots())
    files[NAMES[1]] = b"changed\n"
    runs = [
        good_run(0),
        cd.RunResult(seed=1, code=0, stdout=b"x\n", stderr=b"", files=files),
        cd.RunResult(seed=2, code=1, stdout=snapshots()[NAMES[0]], stderr=b"", files=snapshots()),
    ]
    assert cd.agree_counts(runs, snapshots()) == [2, 1, 2, 2, 2, 2, 2, 1]


def test_verdict_passed() -> None:
    """No problem: W8 and exit 0."""
    assert cd.verdict(3, [None, None, None]) == ([cd.DETERMINISM_PASSED.format(runs=3)], None, 0)


def test_verdict_failed_gives_first_problem_in_run_order() -> None:
    """W15, then the first problem in run order (and its standard error), exit 1."""
    first = cd.Problem(text="Run 2 of 3 (...): first.", stderr=b"err\n")
    second = cd.Problem(text="Run 3 of 3 (...): second.", stderr=None)
    assert cd.verdict(3, [None, first, second]) == (
        [cd.DETERMINISM_FAILED.format(failed=2, runs=3), "Run 2 of 3 (...): first."],
        b"err\n",
        1,
    )


# ---- Preflight -------------------------------------------------------------------------------

KIND_1_OK = {"z": "+1400", "ctype": "C", "utf8_mode": 0, "encoding": "US-ASCII"}
KIND_2_OK = {"z": "-1100", "ctype": "C.UTF-8", "utf8_mode": 0, "encoding": "UTF-8"}


def w16(setting: str, found: str) -> str:
    """W16 filled."""
    return cd.DETERMINISM_SETTING_NOT_APPLIED.format(setting=setting, found=found)


@pytest.mark.parametrize(
    ("kind", "probe"),
    [
        (1, KIND_1_OK),
        (1, KIND_1_OK | {"encoding": "ANSI_X3.4-1968"}),
        (1, KIND_1_OK | {"encoding": "ascii"}),
        (2, KIND_2_OK),
        (2, KIND_2_OK | {"encoding": "utf-8"}),
    ],
)
def test_preflight_passes(kind: int, probe: dict) -> None:
    """Settings that took effect give no problem; encodings compare by their codecs name."""
    assert cd.preflight_problem(kind, probe) is None


@pytest.mark.parametrize(
    ("kind", "probe", "message"),
    [
        (1, KIND_1_OK | {"z": "+0000"}, w16(KIRITIMATI, "UTC offset +0000")),
        (1, KIND_1_OK | {"ctype": "C.UTF-8"}, w16("LC_ALL=C", "LC_CTYPE C.UTF-8")),
        (1, KIND_1_OK | {"utf8_mode": 1}, w16("PYTHONUTF8=0", "sys.flags.utf8_mode=1")),
        (1, KIND_1_OK | {"encoding": "UTF-8"}, w16("PYTHONUTF8=0", "preferred encoding UTF-8")),
        (2, KIND_2_OK | {"z": "-0800"}, w16(PAGO_PAGO, "UTC offset -0800")),
        (2, KIND_2_OK | {"ctype": "C"}, w16("LC_ALL=C.UTF-8", "LC_CTYPE C")),
        (
            2,
            KIND_2_OK | {"encoding": "US-ASCII"},
            w16("LC_ALL=C.UTF-8", "preferred encoding US-ASCII"),
        ),
        (
            1,
            {"z": "+0000", "ctype": "C.UTF-8", "utf8_mode": 1, "encoding": "UTF-8"},
            w16(KIRITIMATI, "UTC offset +0000"),
        ),
    ],
    ids=[
        "k1-tz",
        "k1-locale",
        "k1-utf8-mode",
        "k1-encoding",
        "k2-tz",
        "k2-locale",
        "k2-encoding",
        "k1-first-of-several",
    ],
)
def test_preflight_problem(kind: int, probe: dict, message: str) -> None:
    """W16 for the first setting, in the order of the run label, that did not take effect."""
    assert cd.preflight_problem(kind, probe) == message


# ---- Approved texts ----------------------------------------------------------------------


def test_text_constants_are_the_approved_texts() -> None:
    """The script's sixteen text constants equal the approved texts W1 to W16 exactly."""
    assert len(APPROVED_TEXTS) == 16
    for name, text in APPROVED_TEXTS.items():
        assert getattr(cd, name) == text, name

"""Check that the Product X demo gives the same output in every run (C8).

Usage: uv run python scripts/check_determinism.py [--runs N]

Run n (1 to N) starts the demo (scripts/product_x_demo.py) in a separate process with hash seed
n - 1. Its kind is the seed modulo 3: kind 0 changes only the hash seed; kind 1 also the time
zone, the locale (C) and Python's UTF-8 mode (off); kind 2 also the time zone and the locale
(C.UTF-8), and starts in its output folder. Each run writes the seven outputs to its own
subfolder of one temporary folder outside the repository, removed at the end. Every output, and
the demo's standard output, must equal its snapshot byte for byte, and none may contain the
path of the repository, of the run's output folder or of the home directory.

Every message goes to standard error. Exit codes: 0 every run passed; 1 a run failed; 2 a
setting did not take effect in the preflight, or --runs is below 1 (as for argparse's own
usage errors).
"""

import codecs
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from product_x_demo import _StderrHelpParser

from downstream.product_x import OUTPUT_NAMES

REPO = Path(__file__).resolve().parent.parent
DEMO = REPO / "scripts" / "product_x_demo.py"
SNAPSHOTS = REPO / "tests" / "snapshots"
REPORT = "product_x_report.md"

# The sixteen message texts: W1 to W16 as approved by AM (14 December 2026), copied by script
# from the approved section; never retyped. tests/test_check_determinism.py pins them.
DETERMINISM_DESCRIPTION = (
    "Check that the Product X demo gives the same output in every run. Each run is a "
    "separate process with its own hash seed (PYTHONHASHSEED); some runs also change "
    "the time zone, the locale or the working directory. Every output of every run "
    "must equal its snapshot byte for byte, and no output may contain the path of the "
    "repository, of the home directory or of the output folder of its run."
)
DETERMINISM_RUNS_HELP = (
    "number of runs, each a separate process with its own hash seed; default 100"
)
DETERMINISM_RUNS_REFUSED = "--runs must be at least 1: {runs}"
DETERMINISM_RUN_LABEL = "Run {n} of {runs} ({settings})"
DETERMINISM_SETTING_CWD = "started in its output folder"
DETERMINISM_SUMMARY = "{name}: {agree} of {runs} runs equal the snapshot (sha256 {hash})."
DETERMINISM_STDOUT_NAME = "standard output"
DETERMINISM_PASSED = (
    "{runs} of {runs} runs equal the snapshots. No output contains the path of the "
    "repository, of the home directory or of the output folder of its run."
)
DETERMINISM_DIFFERS = "{run}: {name} differs from the snapshot, first at line {line}."
DETERMINISM_NOT_WRITTEN = "{run}: {name} was not written."
DETERMINISM_DEMO_FAILED = "{run}: the demo exited with code {code}; its standard error follows."
DETERMINISM_REPO_PATH = "{run}: {name} contains the path of the repository."
DETERMINISM_HOME_PATH = "{run}: {name} contains the path of the home directory."
DETERMINISM_OUT_PATH = "{run}: {name} contains the path of its output folder."
DETERMINISM_FAILED = "{failed} of {runs} runs failed; the first failure follows."
DETERMINISM_SETTING_NOT_APPLIED = (
    "{setting} did not take effect in a test process (found {found}); no run was started."
)

# The settings each kind changes besides the hash seed, in the order of the run label.
KIND_SETTINGS: dict[int, tuple[tuple[str, str], ...]] = {
    0: (),
    1: (("TZ", "Pacific/Kiritimati"), ("LC_ALL", "C"), ("PYTHONUTF8", "0")),
    2: (("TZ", "Pacific/Pago_Pago"), ("LC_ALL", "C.UTF-8")),
}
STARTS_IN_OUTPUT_FOLDER = 2

# The probe a preflight process runs: the UTC offset, the LC_CTYPE locale, UTF-8 mode and the
# preferred encoding, as JSON on standard output.
PROBE = (
    "import json, locale, sys, time; "
    "print(json.dumps({'z': time.strftime('%z'), "
    "'ctype': locale.setlocale(locale.LC_CTYPE), "
    "'utf8_mode': sys.flags.utf8_mode, "
    "'encoding': locale.getpreferredencoding(False)}))"
)


# ---- Runs, settings and labels ---------------------------------------------------------------


def run_kind(seed: int) -> int:
    """A run's kind: its hash seed modulo 3."""
    return seed % 3


def run_settings(seed: int) -> tuple[tuple[str, str], ...]:
    """The settings a run changes, as (variable, value) pairs in the order of its label."""
    return (("PYTHONHASHSEED", str(seed)), *KIND_SETTINGS[run_kind(seed)])


def run_env(seed: int, base: Mapping[str, str]) -> dict[str, str]:
    """A run's environment: a copy of base with the run's settings added or replaced."""
    return {**base, **dict(run_settings(seed))}


def run_label(n: int, runs: int) -> str:
    """W4 for run n of runs (hash seed n - 1), with W5 for a run started in its output folder."""
    seed = n - 1
    items = [f"{name}={value}" for name, value in run_settings(seed)]
    if run_kind(seed) == STARTS_IN_OUTPUT_FOLDER:
        items.append(DETERMINISM_SETTING_CWD)
    return DETERMINISM_RUN_LABEL.format(n=n, runs=runs, settings=", ".join(items))


# ---- Problems with one output ----------------------------------------------------------------


def first_differing_line(got: bytes, want: bytes) -> int:
    """The 1-based number of the first line (split on newline) that differs or that exists in
    only one of the two. The two must differ."""
    got_lines, want_lines = got.split(b"\n"), want.split(b"\n")
    for index, (a, b) in enumerate(zip(got_lines, want_lines, strict=False)):
        if a != b:
            return index + 1
    return min(len(got_lines), len(want_lines)) + 1


@dataclass(frozen=True)
class SearchPaths:
    """The paths no output may contain, each as UTF-8 bytes, as given and as resolved."""

    repo: tuple[bytes, ...]
    out: tuple[bytes, ...]
    home: tuple[bytes, ...]


def _forms(path: Path) -> tuple[bytes, ...]:
    """A path as given and as resolved, as UTF-8 bytes, without repeats."""
    return tuple(dict.fromkeys([str(path).encode("utf-8"), str(path.resolve()).encode("utf-8")]))


def search_paths(repo: Path, out: Path, home: Path) -> SearchPaths:
    """The search paths for one run. A home directory that is the file system root is not
    searched."""
    is_root = home.resolve() == home.resolve().parent
    return SearchPaths(repo=_forms(repo), out=_forms(out), home=() if is_root else _forms(home))


def output_problem(
    label: str, name: str, data: bytes | None, snapshot: bytes, paths: SearchPaths
) -> str | None:
    """The first problem with one output: not written (W10); the repository's path (W12), the
    output folder's (W14) or the home directory's (W13), the more specific first; then a
    difference from the snapshot (W9). None if there is none."""
    if data is None:
        return DETERMINISM_NOT_WRITTEN.format(run=label, name=name)
    for forms, text in (
        (paths.repo, DETERMINISM_REPO_PATH),
        (paths.out, DETERMINISM_OUT_PATH),
        (paths.home, DETERMINISM_HOME_PATH),
    ):
        if any(form in data for form in forms):
            return text.format(run=label, name=name)
    if data != snapshot:
        line = first_differing_line(data, snapshot)
        return DETERMINISM_DIFFERS.format(run=label, name=name, line=line)
    return None


# ---- Problems with one run, the summary and the verdict ------------------------------------


@dataclass(frozen=True)
class RunResult:
    """One run as captured: its seed, exit code, standard output and standard error, and the
    bytes of each output file (None if not written)."""

    seed: int
    code: int
    stdout: bytes
    stderr: bytes
    files: Mapping[str, bytes | None]


@dataclass(frozen=True)
class Problem:
    """A run's first problem, with the demo's standard error for W11."""

    text: str
    stderr: bytes | None


def check_run(
    n: int, runs: int, result: RunResult, snapshots: Mapping[str, bytes], paths: SearchPaths
) -> Problem | None:
    """The first problem of run n: the demo's exit code (W11), then the seven files in
    OUTPUT_NAMES order, then standard output (W7, compared with the report's snapshot)."""
    label = run_label(n, runs)
    if result.code != 0:
        text = DETERMINISM_DEMO_FAILED.format(run=label, code=result.code)
        return Problem(text=text, stderr=result.stderr)
    checks = [(name, result.files.get(name), snapshots[name]) for name in OUTPUT_NAMES]
    checks.append((DETERMINISM_STDOUT_NAME, result.stdout, snapshots[REPORT]))
    for name, data, snapshot in checks:
        text = output_problem(label, name, data, snapshot, paths)
        if text is not None:
            return Problem(text=text, stderr=None)
    return None


def agree_counts(results: Sequence[RunResult], snapshots: Mapping[str, bytes]) -> list[int]:
    """For each output (the seven files, then standard output), the number of runs whose bytes
    equal the snapshot. A run whose demo failed counts as not equal for every output."""
    passed = [r for r in results if r.code == 0]
    counts = [sum(r.files.get(name) == snapshots[name] for r in passed) for name in OUTPUT_NAMES]
    counts.append(sum(r.stdout == snapshots[REPORT] for r in passed))
    return counts


def summary_lines(runs: int, counts: Sequence[int], snapshots: Mapping[str, bytes]) -> list[str]:
    """One W6 line per output, with the first 16 hexadecimal characters of its snapshot's
    sha256."""
    names = [*((name, name) for name in OUTPUT_NAMES), (DETERMINISM_STDOUT_NAME, REPORT)]
    return [
        DETERMINISM_SUMMARY.format(
            name=name,
            agree=count,
            runs=runs,
            hash=hashlib.sha256(snapshots[snapshot]).hexdigest()[:16],
        )
        for (name, snapshot), count in zip(names, counts, strict=True)
    ]


def verdict(runs: int, problems: Sequence[Problem | None]) -> tuple[list[str], bytes | None, int]:
    """The verdict lines, the demo's standard error to print after them, and the exit code:
    W8 and 0, or W15, the first problem in run order (and its standard error) and 1."""
    found = [p for p in problems if p is not None]
    if not found:
        return [DETERMINISM_PASSED.format(runs=runs)], None, 0
    first = found[0]
    lines = [DETERMINISM_FAILED.format(failed=len(found), runs=runs), first.text]
    return lines, first.stderr, 1


# ---- Preflight -------------------------------------------------------------------------------


def _setting(kind: int, name: str) -> str:
    """One of a kind's settings as NAME=value."""
    return f"{name}={dict(KIND_SETTINGS[kind])[name]}"


def _codec(name: str) -> str:
    """An encoding's canonical codecs name."""
    return codecs.lookup(name).name


def preflight_problem(kind: int, probe: Mapping[str, object]) -> str | None:
    """W16 for the first of a kind's settings, in the order of its run label, that did not
    take effect in a probe process; None if all did. Encodings compare by codecs name."""
    z, ctype = str(probe["z"]), str(probe["ctype"])
    utf8_mode, encoding = probe["utf8_mode"], str(probe["encoding"])
    checks: list[tuple[str, str | None]]
    if kind == 1:
        utf8_found = None
        if utf8_mode != 0:
            utf8_found = f"sys.flags.utf8_mode={utf8_mode}"
        elif _codec(encoding) != "ascii":
            utf8_found = f"preferred encoding {encoding}"
        checks = [
            (_setting(1, "TZ"), None if z == "+1400" else f"UTC offset {z}"),
            (_setting(1, "LC_ALL"), None if ctype == "C" else f"LC_CTYPE {ctype}"),
            (_setting(1, "PYTHONUTF8"), utf8_found),
        ]
    elif kind == 2:
        locale_found = None
        if ctype != "C.UTF-8":
            locale_found = f"LC_CTYPE {ctype}"
        elif _codec(encoding) != "utf-8":
            locale_found = f"preferred encoding {encoding}"
        checks = [
            (_setting(2, "TZ"), None if z == "-1100" else f"UTC offset {z}"),
            (_setting(2, "LC_ALL"), locale_found),
        ]
    else:
        checks = []
    for setting, found in checks:
        if found is not None:
            return DETERMINISM_SETTING_NOT_APPLIED.format(setting=setting, found=found)
    return None


# ---- Processes -------------------------------------------------------------------------------


def probe(env: Mapping[str, str], cwd: Path | None) -> dict[str, object]:
    """Run the probe in a process with env and cwd. A probe that fails raises: a bug here."""
    done = subprocess.run(
        [sys.executable, "-c", PROBE], env=env, cwd=cwd, capture_output=True, check=True
    )
    return json.loads(done.stdout)


def run_demo(seed: int, out: Path, cwd: Path | None, env: Mapping[str, str]) -> RunResult:
    """Run the demo with --out out and capture its exit code, output and files."""
    done = subprocess.run(
        [sys.executable, str(DEMO), "--out", str(out)], env=env, cwd=cwd, capture_output=True
    )
    files = {
        name: (out / name).read_bytes() if (out / name).is_file() else None for name in OUTPUT_NAMES
    }
    return RunResult(
        seed=seed, code=done.returncode, stdout=done.stdout, stderr=done.stderr, files=files
    )


def _print(lines: Sequence[str]) -> None:
    """Print lines to standard error."""
    for line in lines:
        print(line, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    """Run the check and return the exit code."""
    parser = _StderrHelpParser(description=DETERMINISM_DESCRIPTION)
    parser.add_argument("--runs", type=int, default=100, help=DETERMINISM_RUNS_HELP)
    args = parser.parse_args(argv)
    runs: int = args.runs
    if runs < 1:
        _print([DETERMINISM_RUNS_REFUSED.format(runs=runs)])
        return 2

    snapshots = {name: (SNAPSHOTS / name).read_bytes() for name in OUTPUT_NAMES}
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        for kind in sorted({run_kind(seed) for seed in range(runs)} - {0}):
            cwd = None
            if kind == STARTS_IN_OUTPUT_FOLDER:
                cwd = root / f"probe-{kind}"
                cwd.mkdir()
            problem = preflight_problem(kind, probe(run_env(kind, os.environ), cwd))
            if problem is not None:
                _print([problem])
                return 2

        results: list[RunResult] = []
        problems: list[Problem | None] = []
        for n in range(1, runs + 1):
            seed = n - 1
            out = root / f"run-{n}"
            cwd = None
            if run_kind(seed) == STARTS_IN_OUTPUT_FOLDER:
                out.mkdir()
                cwd = out
            result = run_demo(seed, out, cwd, run_env(seed, os.environ))
            results.append(result)
            paths = search_paths(REPO, out, Path.home())
            problems.append(check_run(n, runs, result, snapshots, paths))

    lines, stderr, code = verdict(runs, problems)
    _print(summary_lines(runs, agree_counts(results, snapshots), snapshots) + lines)
    if stderr is not None:
        sys.stderr.flush()
        sys.stderr.buffer.write(stderr)
        sys.stderr.buffer.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())

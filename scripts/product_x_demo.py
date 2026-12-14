"""Print the Product X report (synthetic example); with --out, also write the seven outputs.

Usage: uv run python scripts/product_x_demo.py [--out DIR]

Standard output carries only the report, byte for byte as tests/snapshots/product_x_report.md.
Every other message goes to standard error. Exit codes: 0 done; 1 an input could not be
loaded; 2 --out refused (as for argparse's own usage errors).
"""

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import IO

from core.graph import GraphError
from core.rules import RuleError
from downstream.excluded_sources import ExcludedSourceError
from downstream.known_regimes import KnownRegimesError
from downstream.model_facts import ModelFactsError
from downstream.product_x import OUTPUT_NAMES, ProductXSetup, product_x_outputs
from downstream.settings import SettingsError

REPO = Path(__file__).resolve().parent.parent
REPORT = "product_x_report.md"

# The four dates equal the test setup PX (tests/fixed_dates.py and
# tests/test_product_x_rules.py); tests/test_product_x_demo.py checks this.
RULES_TODAY = date(2026, 12, 7)
RECORDS_TODAY = date(2026, 12, 1)
SETTINGS_TODAY = date(2026, 12, 5)
AS_OF = date(2026, 11, 30)

# The loaders' own error classes: reported in one line, with no traceback.
LOADER_ERRORS = (
    GraphError,
    RuleError,
    SettingsError,
    ModelFactsError,
    ExcludedSourceError,
    KnownRegimesError,
)

# The six message texts: T2 to T7 as approved by AM (12 December 2026), copied by script
# from the approved section; never retyped. tests/test_product_x_demo.py pins them.
DEMO_DESCRIPTION = (
    "Print the Product X report (synthetic example). With --out, also write the "
    "report, the three memos and their JSON results to a folder outside the "
    "repository."
)
DEMO_OUT_HELP = "folder outside the repository to write the seven files to; created if missing"
DEMO_WROTE = "Wrote {n} files to {folder}."
DEMO_OUT_INSIDE_REPO = "--out must name a folder outside the repository: {folder}"
DEMO_FILE_EXISTS = "{path} already exists; nothing was written."
DEMO_BUILD_FAILED = "Product X could not be built: {error}"


class _StderrHelpParser(argparse.ArgumentParser):
    """An argument parser whose help goes to standard error, so that standard output only
    ever carries the report. Usage errors already go to standard error (exit 2)."""

    def print_help(self, file: IO[str] | None = None) -> None:
        """Print the help to file, or to standard error by default."""
        super().print_help(sys.stderr if file is None else file)


def demo_setup() -> ProductXSetup:
    """Product X's inputs in this repository and the four fixed dates."""
    return ProductXSetup(
        example=REPO / "examples" / "product-x",
        excluded_sources=REPO / "data" / "excluded-sources",
        sources=REPO / "sources",
        rules=REPO / "rules",
        known_regimes=REPO / "data" / "known-regimes.yaml",
        rules_today=RULES_TODAY,
        records_today=RECORDS_TODAY,
        settings_today=SETTINGS_TODAY,
        as_of=AS_OF,
    )


def inside_repo(resolved: Path) -> bool:
    """True if the resolved folder is the repository or inside it. samefile also catches a
    spelling that differs only in case, on a case-insensitive file system."""
    if resolved == REPO or REPO in resolved.parents:
        return True
    return any(p.exists() and p.samefile(REPO) for p in (resolved, *resolved.parents))


def out_refusal(folder: Path) -> str | None:
    """The refusal message for --out folder, or None. Every check runs before any write.

    The nearest existing path (the folder itself, else its nearest existing parent; the root
    always exists) must be a folder, or the folder could not be created."""
    resolved = folder.resolve()
    if inside_repo(resolved):
        return DEMO_OUT_INSIDE_REPO.format(folder=resolved)
    nearest = next(p for p in (resolved, *resolved.parents) if p.exists())
    if not nearest.is_dir():
        return DEMO_FILE_EXISTS.format(path=nearest)
    for name in OUTPUT_NAMES:
        if (resolved / name).exists():
            return DEMO_FILE_EXISTS.format(path=resolved / name)
    return None


def write_outputs(folder: Path, outputs: dict[str, str]) -> None:
    """Create folder (and missing parents) and write each output as UTF-8 bytes."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in outputs.items():
        (folder / name).write_bytes(text.encode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    """Run the demo and return the exit code."""
    parser = _StderrHelpParser(description=DEMO_DESCRIPTION)
    parser.add_argument("--out", type=Path, help=DEMO_OUT_HELP)
    args = parser.parse_args(argv)

    if args.out is not None:
        problem = out_refusal(args.out)
        if problem is not None:
            print(problem, file=sys.stderr)
            return 2
    try:
        outputs = product_x_outputs(demo_setup())
    except LOADER_ERRORS as err:
        print(DEMO_BUILD_FAILED.format(error=err), file=sys.stderr)
        return 1

    sys.stdout.flush()
    sys.stdout.buffer.write(outputs[REPORT].encode("utf-8"))
    sys.stdout.buffer.flush()
    if args.out is not None:
        folder = args.out.resolve()
        write_outputs(folder, outputs)
        print(DEMO_WROTE.format(n=len(outputs), folder=folder), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

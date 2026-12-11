"""Tests for yaml_strict: which unquoted numbers the strict YAML loader accepts.

YAML 1.1 reads some unquoted numbers as values the writer may not have meant (010 is 8).
The loader refuses them and names the line and the value as written. Every graph here is
synthetic, built by the helpers of test_compute.py.
"""

from decimal import Decimal
from pathlib import Path

import pytest
from test_compute import edge_block, load_error, node_block, write

from core.yaml_strict import StrictYAMLError, load_yaml

INTEGER_REFUSED = "must be written in plain decimal digits"
FLOAT_REFUSED = "must be written in plain decimal form"


def refusal(text: str) -> str:
    """Load text, expect StrictYAMLError, return its message."""
    with pytest.raises(StrictYAMLError) as excinfo:
        load_yaml(text)
    return str(excinfo.value)


def line_of_flop(path: Path) -> int:
    """The 1-based number of the only line in the file that holds a flop figure."""
    lines = path.read_text(encoding="utf-8").splitlines()
    (number,) = [i for i, line in enumerate(lines, start=1) if line.strip().startswith("flop:")]
    return number


def assert_refused_in_graph(tmp_path: Path, text: str, where: str, reason: str) -> None:
    """The graph loader's error names the file, the line and the value as written."""
    blocks = {"node": node_block(text)} if where == "node" else {"edge": edge_block(text)}
    path = write(tmp_path, **blocks)
    message = load_error(path)
    assert message.startswith(f"{path}: ")
    assert f"{text!r} {reason}" in message
    assert f"line {line_of_flop(path)}, column " in message


# ---- Integers ----------------------------------------------------------------------------------

REFUSED_INTEGERS = [
    "010",  # octal in YAML 1.1
    "012",
    "-012",
    "00",
    "1_000",  # underscores
    "0x10",  # hexadecimal
    "0b101",  # binary
    "1:30",  # base 60
    "+5",  # a leading plus sign
    "+0",
    "-0",  # YAML loses the sign
]


@pytest.mark.parametrize("text", REFUSED_INTEGERS)
def test_integer_form_refused_in_a_mapping(text: str) -> None:
    """Each form is refused, with its line and the value as written."""
    message = refusal(f"first: a\nsecond: {text}\n")
    assert f"integer {text!r} {INTEGER_REFUSED}" in message
    assert "line 2, column 9" in message


@pytest.mark.parametrize("text", REFUSED_INTEGERS)
@pytest.mark.parametrize("where", ["node", "edge"])
def test_integer_form_refused_in_a_graph(tmp_path: Path, text: str, where: str) -> None:
    """Each form is refused in training_compute and in an edge's compute."""
    assert_refused_in_graph(tmp_path, text, where, INTEGER_REFUSED)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("010: a", "010"),  # a mapping key
        ("[7, 010]", "010"),  # a list item
        ('k: !!int "010"', "010"),  # quoted, but the tag asks for an integer
    ],
)
def test_integer_form_refused_wherever_it_is(text: str, value: str) -> None:
    """Keys, list items and explicitly tagged values follow the same rule."""
    message = refusal(text)
    assert f"integer {value!r} {INTEGER_REFUSED}" in message
    assert "line 1, column " in message


@pytest.mark.parametrize(
    ("text", "expected"),
    [("0", 0), ("7", 7), ("-7", -7), ("1000000000000000000000000", 10**24)],
)
def test_plain_integer_loads(text: str, expected: int) -> None:
    """Plain decimal digits load as that integer, with an optional leading minus."""
    value = load_yaml(f"k: {text}")["k"]
    assert type(value) is int
    assert value == expected


@pytest.mark.parametrize("text", ["010", "1_000", "0x10", "1:30", "+5", "-0"])
def test_quoted_integer_form_stays_a_string(text: str) -> None:
    """The loader does not touch quoted values."""
    assert load_yaml(f'k: "{text}"') == {"k": text}


@pytest.mark.parametrize("text", ["0o10", "08", "089"])
def test_integer_lookalike_stays_a_string(text: str) -> None:
    """YAML 1.1 reads these unquoted forms as strings, so the loader does not refuse them."""
    assert load_yaml(f"k: {text}") == {"k": text}


# ---- Floats ------------------------------------------------------------------------------------

REFUSED_FLOATS = [
    ".5",  # no digit before the point
    "5.",  # no digit after the point
    "-5.",
    ".5e+3",
    "5.e+3",
    "060.5",  # leading zeros
    "00.5",
    "1_000.5",  # underscores
    "0.5_0",
    "1:30.5",  # base 60
    "+5.5",  # a leading plus sign
    ".inf",
    ".Inf",
    ".INF",
    "+.inf",
    "-.inf",
    "-.INF",
    ".nan",
    ".NaN",
    ".NAN",
]


@pytest.mark.parametrize("text", REFUSED_FLOATS)
def test_float_form_refused_in_a_mapping(text: str) -> None:
    """Each form is refused, with its line and the value as written."""
    message = refusal(f"first: a\nsecond: {text}\n")
    assert f"number {text!r} {FLOAT_REFUSED}" in message
    assert "line 2, column 9" in message


@pytest.mark.parametrize("text", REFUSED_FLOATS)
@pytest.mark.parametrize("where", ["node", "edge"])
def test_float_form_refused_in_a_graph(tmp_path: Path, text: str, where: str) -> None:
    """Each form is refused in training_compute and in an edge's compute."""
    assert_refused_in_graph(tmp_path, text, where, FLOAT_REFUSED)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        (".5: a", ".5"),  # a mapping key
        ("[0.5, .5]", ".5"),  # a list item
        ('k: !!float "inf"', "inf"),  # quoted, but the tag asks for a float
    ],
)
def test_float_form_refused_wherever_it_is(text: str, value: str) -> None:
    """Keys, list items and explicitly tagged values follow the same rule."""
    message = refusal(text)
    assert f"number {value!r} {FLOAT_REFUSED}" in message
    assert "line 1, column " in message


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0.5", Decimal("0.5")),
        ("-0.5", Decimal("-0.5")),
        ("0.0", Decimal("0.0")),
        ("33.3", Decimal("33.3")),
        ("50.0000000000000001", Decimal("50.0000000000000001")),
        ("1.0e+24", Decimal("1.0e+24")),
        ("1.0E+24", Decimal("1.0e+24")),
        ("-1.0e-3", Decimal("-1.0e-3")),
    ],
)
def test_plain_float_is_an_exact_decimal(text: str, expected: Decimal) -> None:
    """An allowed float is the exact Decimal of its text, digits and exponent included."""
    value = load_yaml(f"k: {text}")["k"]
    assert isinstance(value, Decimal)
    assert value.as_tuple() == expected.as_tuple()


@pytest.mark.parametrize("text", [".5", "060.5", "1_000.5", ".inf", ".nan", "inf", "NaN"])
def test_quoted_float_form_stays_a_string(text: str) -> None:
    """The loader does not touch quoted values."""
    assert load_yaml(f'k: "{text}"') == {"k": text}


@pytest.mark.parametrize("text", ["1e24", "3.0e24", "+.5"])
def test_float_lookalike_stays_a_string(text: str) -> None:
    """YAML 1.1 reads these unquoted forms as strings, so the loader does not refuse them."""
    assert load_yaml(f"k: {text}") == {"k": text}


def test_exponent_too_large_for_decimal_is_refused() -> None:
    """An allowed shape that Decimal cannot hold is still a StrictYAMLError."""
    message = refusal("k: 1.0e+99999999999999999999")
    assert "cannot read '1.0e+99999999999999999999' as a number" in message


# ---- Unchanged guards --------------------------------------------------------------------------


def test_duplicate_key_still_refused() -> None:
    """A repeated key is an error, named with its line."""
    message = refusal("k: 1\nk: 2\n")
    assert "duplicate key 'k'" in message
    assert "line 2, column 1" in message

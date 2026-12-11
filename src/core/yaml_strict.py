"""Strict YAML loading shared by the graph and rule loaders.

Safe loading only, plus three guards: a key that appears twice in a mapping is an error
(instead of the last value silently winning); YAML floats are read as exact Decimals from
their written text; and a number is refused unless it is written in plain decimal form,
because YAML 1.1 reads other forms as values the writer may not have meant (010 is 8).
NaN and infinity are refused with the other forms. Quoted values are strings and pass
through, unless an explicit tag (!!int or !!float) asks for a number.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Final

import yaml
from yaml.constructor import ConstructorError

# The integer text the loader accepts; -0 is left out because YAML would lose its sign.
_PLAIN_INTEGER: Final[re.Pattern[str]] = re.compile(r"0|-?[1-9][0-9]*")
# The float text the loader accepts: a digit on both sides of the point and no leading zero.
_PLAIN_FLOAT: Final[re.Pattern[str]] = re.compile(r"-?(0|[1-9][0-9]*)\.[0-9]+([eE][-+][0-9]+)?")


class StrictYAMLError(Exception):
    """Raised when text is not valid YAML or breaks a strict-loading guard."""


class StrictLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate keys and reads floats as Decimal."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        """Build a mapping, failing on any key that appears twice."""
        self.flatten_mapping(node)
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                duplicate = key in seen
            except TypeError:
                continue  # unhashable key: the base constructor reports it
            if duplicate:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"duplicate key {key!r}",
                    key_node.start_mark,
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def _construct_plain_integer(loader: StrictLoader, node: yaml.ScalarNode) -> int:
    """Read a YAML integer, refusing any form but plain decimal digits."""
    text = str(loader.construct_scalar(node))
    if not _PLAIN_INTEGER.fullmatch(text):
        raise ConstructorError(
            None,
            None,
            f"integer {text!r} must be written in plain decimal digits: no leading zero,"
            " plus sign, underscore, 0x, 0b or base-60 form, and no -0",
            node.start_mark,
        )
    return loader.construct_yaml_int(node)


def _construct_decimal(loader: StrictLoader, node: yaml.ScalarNode) -> Decimal:
    """Read a YAML float from its written text, so 33.3 is exactly Decimal("33.3").

    Any form but plain decimal (with an optional signed exponent) is refused.
    """
    text = str(loader.construct_scalar(node))
    if not _PLAIN_FLOAT.fullmatch(text):
        raise ConstructorError(
            None,
            None,
            f"number {text!r} must be written in plain decimal form: digits on both sides of"
            " the point, and no leading zero, plus sign, underscore, base-60, infinity or NaN"
            " form",
            node.start_mark,
        )
    try:
        return Decimal(text)
    except InvalidOperation as err:
        raise ConstructorError(
            None, None, f"cannot read {text!r} as a number", node.start_mark
        ) from err


StrictLoader.add_constructor("tag:yaml.org,2002:int", _construct_plain_integer)
StrictLoader.add_constructor("tag:yaml.org,2002:float", _construct_decimal)


def load_yaml(text: str) -> Any:
    """Parse text with StrictLoader; any YAML problem raises StrictYAMLError."""
    try:
        return yaml.load(text, Loader=StrictLoader)  # safe: a SafeLoader subclass
    except yaml.YAMLError as err:
        raise StrictYAMLError(str(err)) from err

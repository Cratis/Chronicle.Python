# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""JSON serialization of events and read models.

Events and read models are plain dataclasses (or classes with type-annotated attributes). On the wire Chronicle uses
camelCase property names, like the .NET client, so ``first_name`` travels as ``firstName``. UUIDs are canonical
strings, datetimes ISO 8601, dates and times ISO 8601, timedeltas the .NET ``[-][d.]hh:mm:ss[.fffffff]`` form,
enums their value and :class:`decimal.Decimal` a number. :func:`to_json` writes a ``Decimal`` with its exact digits, and
:func:`from_json` reads a ``Decimal`` property from the exact digits on the wire.
"""

from __future__ import annotations

import dataclasses
import enum
import json
import re
import sys
import types
import typing
import uuid
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, TypeVar, Union, cast, get_args, get_origin, get_type_hints

from ._wire import parse_datetime

__all__ = [
    "camel_case",
    "deserialize",
    "format_timedelta",
    "from_json",
    "parse_timedelta",
    "property_names",
    "serialize",
    "to_json",
]

T = TypeVar("T")

_TIMESPAN = re.compile(r"^(-)?(?:(\d+)\.)?(\d+):(\d+):(\d+)(?:\.(\d+))?$")


def camel_case(name: str) -> str:
    """Convert a Python attribute name to the camelCase name it has on the wire: ``first_name`` -> ``firstName``."""
    head, *rest = name.split("_")
    if not rest:
        return head[:1].lower() + head[1:]
    return head[:1].lower() + head[1:] + "".join(part[:1].upper() + part[1:] for part in rest if part)


def format_timedelta(value: timedelta) -> str:
    """Format a timedelta in the .NET ``TimeSpan`` form, for example ``1.02:03:04.5000000``."""
    negative = value < timedelta(0)
    value = abs(value)
    hours, remainder = divmod(value.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    text = f"{hours:02}:{minutes:02}:{seconds:02}"
    if value.days:
        text = f"{value.days}.{text}"
    if value.microseconds:
        text = f"{text}.{value.microseconds:06}0"
    return f"-{text}" if negative else text


def parse_timedelta(value: str) -> timedelta:
    """Parse the .NET ``TimeSpan`` form written by :func:`format_timedelta`."""
    match = _TIMESPAN.match(value.strip())
    if match is None:
        raise ValueError(f"'{value}' is not a duration in the [-][d.]hh:mm:ss[.fffffff] form")
    sign, days, hours, minutes, seconds, fraction = match.groups()
    result = timedelta(
        days=int(days or 0),
        hours=int(hours),
        minutes=int(minutes),
        seconds=int(seconds),
        microseconds=int((fraction or "0")[:6].ljust(6, "0")),
    )
    return -result if sign else result


def _fields(cls: type) -> dict[str, Any]:
    """The serialized attributes of ``cls`` and their types, in declaration order."""
    hints = get_type_hints(cls)
    if dataclasses.is_dataclass(cls):
        return {field.name: hints.get(field.name, Any) for field in dataclasses.fields(cls) if field.init}
    return {
        name: hint
        for name, hint in hints.items()
        if not name.startswith("_") and get_origin(hint) is not typing.ClassVar
    }


def property_names(cls: type) -> dict[str, str]:
    """Map the attribute names of ``cls`` to their wire names."""
    return {name: camel_case(name) for name in _fields(cls)}


# Decimals whose exponent lies beyond this many places travel in exponent notation instead of fixed point.
_FIXED_POINT_LIMIT = 30
# Whole decimals up to this many digits travel as exact integers; Python refuses to print far longer ints.
_INTEGER_DIGITS_LIMIT = 4000


def serialize(value: Any) -> Any:
    """Convert a value into JSON-compatible Python values, applying the wire conventions.

    A fractional :class:`decimal.Decimal` becomes the nearest ``float``; :func:`to_json` keeps its exact digits.
    """
    return _serialize(value, exact_decimals=False)


def _serialize(value: Any, *, exact_decimals: bool, sort_sets: bool = False) -> Any:
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, enum.Enum):
        return _serialize(value.value, exact_decimals=exact_decimals, sort_sets=sort_sets)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            if exact_decimals:
                raise ValueError(f"The decimal '{value}' has no JSON number form")
            return float(value)
        if exact_decimals and value.adjusted() > _INTEGER_DIGITS_LIMIT:
            return value
        if value == value.to_integral_value():
            return int(value)
        return value if exact_decimals else float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, timedelta):
        return format_timedelta(value)
    if isinstance(value, dict):
        return {
            str(_serialize(key, exact_decimals=False, sort_sets=sort_sets)): _serialize(
                item, exact_decimals=exact_decimals, sort_sets=sort_sets
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return _serialize_collection(value, exact_decimals=exact_decimals, sort_sets=sort_sets)
    if dataclasses.is_dataclass(value) or hasattr(type(value), "__annotations__"):
        cls = type(value)
        if hasattr(cls, "__concept__"):
            return _serialize(value.value, exact_decimals=exact_decimals, sort_sets=sort_sets)
        return {
            camel_case(name): _serialize(getattr(value, name, None), exact_decimals=exact_decimals, sort_sets=sort_sets)
            for name in _fields(cls)
        }
    raise TypeError(f"Values of type '{type(value).__qualname__}' cannot be serialized")


def _serialize_collection(value: Iterable[Any], *, exact_decimals: bool, sort_sets: bool) -> list[Any]:
    items = [_serialize(item, exact_decimals=exact_decimals, sort_sets=sort_sets) for item in value]
    if sort_sets and isinstance(value, (set, frozenset)):
        items.sort(key=lambda item: _dumps(item, allow_nan=False))
    return items


def to_json(value: Any) -> str:
    """Serialize a value to a JSON string. See :func:`serialize`; a ``Decimal`` keeps its exact digits."""
    return _dumps(_serialize(value, exact_decimals=True), allow_nan=True)


def _default_to_json(value: Any) -> str:
    """Encode a default proposal consistently across process restarts."""
    return _dumps(_serialize(value, exact_decimals=True, sort_sets=True), allow_nan=False)


def _dumps(value: Any, *, allow_nan: bool) -> str:
    """Compact JSON, like ``json.dumps``, writing a fractional ``Decimal`` as a number with its exact digits."""
    if isinstance(value, Decimal):
        # Fixed point while it stays short; exponent notation otherwise, so the text cannot outgrow the digits.
        return format(value, "f") if -_FIXED_POINT_LIMIT <= value.adjusted() <= _FIXED_POINT_LIMIT else str(value)
    if isinstance(value, dict):
        entries = (f"{json.dumps(key)}:{_dumps(item, allow_nan=allow_nan)}" for key, item in value.items())
        return "{" + ",".join(entries) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_dumps(item, allow_nan=allow_nan) for item in value) + "]"
    return json.dumps(value, allow_nan=allow_nan)


def load_json(text: str) -> Any:
    """Parse JSON from the wire, keeping fractional numbers' exact digits as ``Decimal`` for :func:`deserialize`."""
    return json.loads(text, parse_float=Decimal)


def _untyped(data: Any) -> Any:
    """Plain JSON values, with the fractional numbers :func:`load_json` kept exact as ordinary floats."""
    if isinstance(data, Decimal):
        return float(data)
    if isinstance(data, dict):
        return {key: _untyped(item) for key, item in data.items()}
    if isinstance(data, list):
        return [_untyped(item) for item in data]
    return data


def _is_union(origin: Any) -> bool:
    return origin is Union or (sys.version_info >= (3, 10) and origin is types.UnionType)


def deserialize(target: Any, data: Any) -> Any:
    """Convert JSON-compatible data into an instance of ``target``, the reverse of :func:`serialize`."""
    return _deserialize(target, data, wire=False)


def from_wire(target: Any, data: Any) -> Any:
    """Like :func:`deserialize`, for data parsed by :func:`load_json`: fractional numbers kept exact as ``Decimal``
    become ``float`` again wherever the target does not ask for a ``Decimal``."""
    return _deserialize(target, data, wire=True)


def _same(data: Any) -> Any:
    return data


def _deserialize(target: Any, data: Any, *, wire: bool) -> Any:
    plain = _untyped if wire else _same
    if target is Any or target is object:
        return plain(data)
    origin = get_origin(target)
    if _is_union(origin):
        arguments = [argument for argument in get_args(target) if argument is not type(None)]
        if data is None:
            return None
        return _deserialize(arguments[0], data, wire=wire) if len(arguments) == 1 else plain(data)
    if data is None:
        return None
    if origin in (list, set, frozenset, tuple) or target in (list, set, frozenset, tuple):
        item_arguments = get_args(target)
        item_type = item_arguments[0] if item_arguments else Any
        items = [_deserialize(item_type, item, wire=wire) for item in data]
        container = origin or target
        return items if container is list else container(items)
    if origin is dict or target is dict:
        dict_arguments = get_args(target)
        value_type = dict_arguments[1] if len(dict_arguments) == 2 else Any
        return {key: _deserialize(value_type, item, wire=wire) for key, item in data.items()}
    if origin is not None or not isinstance(target, type):
        return plain(data)
    if issubclass(target, enum.Enum):
        return target(plain(data))
    if target is bool or target is str:
        return target(plain(data))
    if target is int:
        # A fractional wire number converts to int through float, as before exact decimals were kept.
        return int(float(data) if wire and isinstance(data, Decimal) else data)
    if target is float:
        return float(data)
    if target is Decimal:
        return Decimal(str(data))
    if target is uuid.UUID:
        return uuid.UUID(str(data))
    if target is datetime:
        return parse_datetime(str(data))
    if target is date:
        return date.fromisoformat(str(data)[:10])
    if target is time:
        return time.fromisoformat(str(data))
    if target is timedelta:
        return parse_timedelta(str(data))
    concept_type = getattr(target, "__concept__", None)
    if concept_type is not None:
        return cast(Any, target)(_deserialize(concept_type, data, wire=wire))
    if isinstance(data, dict):
        values = {
            name: _deserialize(hint, data[camel_case(name)], wire=wire)
            for name, hint in _fields(target).items()
            if camel_case(name) in data
        }
        if dataclasses.is_dataclass(target):
            return target(**values)
        instance = target.__new__(target)
        for name, item in values.items():
            setattr(instance, name, item)
        return instance
    return plain(data)


def from_json(target: type[T], text: str) -> T:
    """Deserialize a JSON string into an instance of ``target``. See :func:`deserialize`."""
    return cast(T, from_wire(target, load_json(text)))

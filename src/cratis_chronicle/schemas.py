# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""JSON schema generation for events and read models.

The kernel stores a JSON schema for every event type and read model. Schemas use the camelCase property names that
:mod:`cratis_chronicle.serialization` writes, and the ``format`` values the other Chronicle clients use, so a schema
registered from Python matches one registered from .NET for the same shape.
"""

from __future__ import annotations

import dataclasses
import enum
import json
import types
import typing
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Union, get_args, get_origin

from .serialization import _fields, _to_json, camel_case

__all__ = ["json_schema", "json_schema_text"]

_SCALARS: dict[type, dict[str, Any]] = {
    bool: {"type": "boolean"},
    int: {"type": "integer", "format": "int64"},
    float: {"type": "number", "format": "double"},
    Decimal: {"type": "number", "format": "decimal"},
    str: {"type": "string"},
    uuid.UUID: {"type": "string", "format": "guid"},
    datetime: {"type": "string", "format": "date-time-offset"},
    date: {"type": "string", "format": "date"},
    time: {"type": "string", "format": "time"},
    timedelta: {"type": "string", "format": "duration"},
    bytes: {"type": "string", "format": "byte-array"},
}


def _schema_for(
    hint: Any, visiting: set[type], defaults: dict[str, str] | None = None, path: str = ""
) -> dict[str, Any]:
    origin = get_origin(hint)
    if origin is Union or origin is types.UnionType:
        arguments = [argument for argument in get_args(hint) if argument is not type(None)]
        schema = _schema_for(arguments[0], visiting, defaults, path) if len(arguments) == 1 else {}
        if type(None) in get_args(hint) and "type" in schema:
            schema = {**schema, "type": [schema["type"], "null"]}
        return schema
    if origin is typing.Literal:
        return {"enum": list(get_args(hint))}
    if origin in (list, set, frozenset, tuple) or hint in (list, set, frozenset, tuple):
        items = get_args(hint)
        return {"type": "array", "items": _schema_for(items[0], visiting, defaults, f"{path}/items") if items else {}}
    if origin is dict or hint is dict:
        entries = get_args(hint)
        return {
            "type": "object",
            # Dictionary values do not have addressable defaults.
            "additionalProperties": _schema_for(entries[1], visiting) if len(entries) == 2 else {},
        }
    if hint is Any or not isinstance(hint, type):
        return {}
    if hint in _SCALARS:
        return dict(_SCALARS[hint])
    concept_type = getattr(hint, "__concept__", None)
    if concept_type is not None:
        return _schema_for(concept_type, visiting, defaults, path)
    if issubclass(hint, enum.Enum):
        values = [member.value for member in hint]
        kind = "integer" if all(isinstance(value, int) for value in values) else "string"
        return {"type": kind, "enum": values}
    return _object_schema(hint, visiting, defaults, path)


def _object_schema(
    cls: type, visiting: set[type], defaults: dict[str, str] | None = None, path: str = ""
) -> dict[str, Any]:
    if cls in visiting:
        return {"type": "object"}
    visiting.add(cls)
    try:
        properties = {}
        for name, hint in _fields(cls).items():
            wire_name = camel_case(name)
            properties[wire_name] = _schema_for(hint, visiting, defaults, _property_pointer(path, wire_name))
        fields = [field for field in dataclasses.fields(cls) if field.init] if dataclasses.is_dataclass(cls) else []
        required = [
            camel_case(field.name)
            for field in fields
            if field.default is dataclasses.MISSING and field.default_factory is dataclasses.MISSING
        ]
        if defaults is not None:
            _collect_defaults(fields, path, defaults)
        schema: dict[str, Any] = {"type": "object", "title": cls.__name__, "properties": properties}
        if required:
            schema["required"] = required
        return schema
    finally:
        visiting.discard(cls)


def _property_pointer(path: str, wire_name: str) -> str:
    return path + "/properties/" + wire_name.replace("~", "~0").replace("/", "~1")


def _declared_default(field: dataclasses.Field[Any]) -> Any:
    if field.default is not dataclasses.MISSING:
        return field.default
    for factory in (list, dict, set, frozenset, tuple):
        if field.default_factory is factory:
            return factory()
    return None


def _collect_defaults(fields: list[dataclasses.Field[Any]], path: str, defaults: dict[str, str]) -> None:
    for field in fields:
        value = _declared_default(field)
        if value is None:
            continue
        try:
            encoded = _to_json(value, allow_nan=False)
        except (TypeError, ValueError, OverflowError, RecursionError):
            # A Python-only default must not block registration of an existing schema.
            continue
        if encoded != "null":
            defaults[_property_pointer(path, camel_case(field.name))] = encoded


def _event_schema(cls: type) -> tuple[str, dict[str, str]]:
    """Collect default proposals along the schema's paths without adding them to the schema itself."""
    defaults: dict[str, str] = {}
    schema = _object_schema(cls, set(), defaults)
    return json.dumps(schema, separators=(",", ":")), defaults


def json_schema(cls: type) -> dict[str, Any]:
    """Generate the JSON schema describing instances of ``cls``."""
    return _object_schema(cls, set())


def json_schema_text(cls: type) -> str:
    """Generate the JSON schema describing instances of ``cls``, as a JSON string."""
    return json.dumps(json_schema(cls), separators=(",", ":"))

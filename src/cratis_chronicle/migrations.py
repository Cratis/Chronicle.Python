# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Declarative upcasts and downcasts between consecutive generations of an event type."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar, cast

from .errors import InvalidArtifactError
from .events import EventType, event_type_of, is_event_type
from .serialization import camel_case, serialize

__all__ = ["MigrationBuilder", "ValueMapBuilder", "event_type_migration", "registered_migrations"]

C = TypeVar("C", bound=type)
_ValueMappings = Mapping[Any, Any] | Iterable[tuple[Any, Any]]


def _property_path(path: str) -> str:
    return ".".join(camel_case(segment) for segment in path.split("."))


def _pairs(mappings: _ValueMappings) -> Iterable[tuple[Any, Any]]:
    return mappings.items() if isinstance(mappings, Mapping) else mappings


class MigrationBuilder:
    """Build one direction of a migration using Python attribute names, including dotted paths and ``[]``."""

    def __init__(self) -> None:
        self._properties: dict[str, dict[str, Any]] = {}

    def split(self, target: str, source: str, separator: str, part: int) -> MigrationBuilder:
        """Take the zero-based ``part`` of ``source`` split on ``separator``."""
        if isinstance(part, bool) or not isinstance(part, int) or part < 0:
            raise InvalidArtifactError(f"The split part for '{target}' must be a non-negative int, not {part!r}")
        self._properties[_property_path(target)] = {
            "$split": {"source": _property_path(source), "separator": separator, "part": part}
        }
        return self

    def combine(self, target: str, separator: str, *sources: str) -> MigrationBuilder:
        """Join the source properties with ``separator`` in the listed order."""
        self._properties[_property_path(target)] = {
            "$combine": {"sources": [_property_path(source) for source in sources], "separator": separator}
        }
        return self

    def renamed_from(self, target: str, old_name: str) -> MigrationBuilder:
        """Take the target property's value from ``old_name``."""
        self._properties[_property_path(target)] = {"$rename": _property_path(old_name)}
        return self

    def default_value(self, target: str, value: Any) -> MigrationBuilder:
        """Assign a literal value using the client's event serialization conventions."""
        self._properties[_property_path(target)] = {"$defaultValue": serialize(value)}
        return self

    def map_values(self, target: str, source: str, mappings: _ValueMappings) -> MigrationBuilder:
        """Map values from ``source``, preserving the order (and duplicate keys) of input pairs."""
        self._properties[_property_path(target)] = {
            "$mapValues": {
                "source": _property_path(source),
                "mappings": [{"from": serialize(before), "to": serialize(after)} for before, after in _pairs(mappings)],
            }
        }
        return self

    def to_json(self) -> str:
        """Render compact JSON in insertion order; replacing an operation leaves its target in place."""
        return json.dumps(self._properties, separators=(",", ":"), allow_nan=False)


class ValueMapBuilder:
    """Declare a value map once for both the upcast and its inverse downcast."""

    def __init__(self) -> None:
        self._maps: list[tuple[str, str, tuple[tuple[Any, Any], ...]]] = []

    def for_property(self, current_target: str, previous_source: str, mappings: _ValueMappings) -> ValueMapBuilder:
        """Map previous values to current values; reverse the pairs, not a dictionary, for downcasting."""
        self._maps.append((current_target, previous_source, tuple(_pairs(mappings))))
        return self

    def _apply(self, upcast: MigrationBuilder, downcast: MigrationBuilder) -> None:
        for current, previous, mappings in self._maps:
            upcast.map_values(current, previous, mappings)
            downcast.map_values(previous, current, ((after, before) for before, after in mappings))


class _Migrator(Protocol):
    def upcast(self, builder: MigrationBuilder) -> None: ...

    def downcast(self, builder: MigrationBuilder) -> None: ...


@dataclass(frozen=True)
class _Migration:
    previous: EventType
    current: EventType


_REGISTERED: dict[type, _Migration] = {}


def _migration_between(current_class: type, previous_class: type) -> _Migration:
    if not is_event_type(current_class) or not is_event_type(previous_class):
        raise InvalidArtifactError("Both migration generations must be decorated event types")
    current, previous = event_type_of(current_class), event_type_of(previous_class)
    if current.id != previous.id:
        raise InvalidArtifactError(f"Migration generations must share an event type id: {previous} and {current}")
    if current.generation != previous.generation + 1:
        raise InvalidArtifactError(f"Migration from {previous} to {current} must advance exactly one generation")
    return _Migration(previous, current)


def event_type_migration(current_class: type, previous_class: type) -> Callable[[C], C]:
    """Declare a migrator with ``upcast``, ``downcast`` and an optional ``map_values`` method."""
    migration = _migration_between(current_class, previous_class)

    def decorate(cls: C) -> C:
        if not all(callable(getattr(cls, direction, None)) for direction in ("upcast", "downcast")):
            raise InvalidArtifactError(f"Migration {cls.__qualname__} must define upcast and downcast methods")
        _REGISTERED[cls] = migration
        return cls

    return decorate


def registered_migrations() -> list[type]:
    """The decorated migration classes imported so far, in registration order."""
    return list(_REGISTERED)


def _migration_of(instance: object) -> _Migration:
    migration = next((_REGISTERED[cls] for cls in type(instance).__mro__ if cls in _REGISTERED), None)
    if migration is None:
        raise InvalidArtifactError(f"{type(instance).__qualname__} is not a decorated event type migration")
    return migration


def _migration_json(instance: object) -> tuple[str, str]:
    upcast, downcast = MigrationBuilder(), MigrationBuilder()
    if (map_values := getattr(instance, "map_values", None)) is not None:
        maps = ValueMapBuilder()
        map_values(maps)
        maps._apply(upcast, downcast)
    migrator = cast(_Migrator, instance)
    migrator.upcast(upcast)
    migrator.downcast(downcast)
    return upcast.to_json(), downcast.to_json()

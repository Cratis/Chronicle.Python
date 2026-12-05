# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Registered event source and event stream definitions.

Definitions describe routing and default concurrency for appends. They are deliberately independent of event types.
The values of :class:`ConcurrencyDimensions` mirror the wire enum of the Chronicle `EventSources` service.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import IntFlag
from typing import TypeVar, overload

C = TypeVar("C", bound=type)

_EVENT_SOURCE_ATTRIBUTE = "__chronicle_event_source__"
_REGISTERED: dict[type, EventSourceDefinition] = {}


class ConcurrencyDimensions(IntFlag):
    """Dimensions of an append that a concurrency check covers. Matches the wire flags."""

    NONE = 0
    EVENT_SOURCE_ID = 1
    EVENT_SOURCE_TYPE = 2
    EVENT_STREAM_TYPE = 4
    EVENT_STREAM_ID = 8


class InvalidEventSourceDefinitionError(ValueError):
    """Raised when event source or stream definitions are invalid."""


@dataclass(frozen=True)
class EventStreamDefinition:
    """A stable, named stream of an event source."""

    name: str
    description: str = ""
    concurrency: ConcurrencyDimensions = ConcurrencyDimensions.NONE


@dataclass(frozen=True)
class EventSourceDefinition:
    """A stable, named event source with optional default concurrency and streams."""

    name: str
    description: str = ""
    concurrency: ConcurrencyDimensions = ConcurrencyDimensions.NONE
    streams: tuple[EventStreamDefinition, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(self, "streams", tuple(self.streams))
        if not self.name or not self.name.strip():
            raise InvalidEventSourceDefinitionError("An event source must have a non-empty name")
        seen: set[str] = set()
        for stream in self.streams:
            if not stream.name or not stream.name.strip():
                raise InvalidEventSourceDefinitionError(f"Event source '{self.name}' has a stream without a name")
            if stream.name in seen:
                raise InvalidEventSourceDefinitionError(
                    f"Event source '{self.name}' defines stream '{stream.name}' more than once"
                )
            seen.add(stream.name)

    def stream(self, name: str) -> EventStreamDefinition | None:
        """Find a stream by name, or `None` when the source does not define it."""
        return next((stream for stream in self.streams if stream.name == name), None)


@overload
def event_source(cls: C, /) -> C: ...


@overload
def event_source(
    *,
    name: str | None = None,
    description: str = "",
    concurrency: ConcurrencyDimensions = ConcurrencyDimensions.NONE,
    streams: Iterable[EventStreamDefinition] = (),
) -> Callable[[C], C]: ...


def event_source(
    cls: C | None = None,
    /,
    *,
    name: str | None = None,
    description: str = "",
    concurrency: ConcurrencyDimensions = ConcurrencyDimensions.NONE,
    streams: Iterable[EventStreamDefinition] = (),
) -> C | Callable[[C], C]:
    """Declare an event source. Its default name is the class name without a trailing ``EventSource``."""
    stream_definitions = tuple(streams)

    def decorate(target: C) -> C:
        default_name = target.__name__.removesuffix("EventSource") or target.__name__
        definition = EventSourceDefinition(
            default_name if name is None else name, description, concurrency, stream_definitions
        )
        setattr(target, _EVENT_SOURCE_ATTRIBUTE, definition)
        _REGISTERED[target] = definition
        return target

    return decorate(cls) if cls is not None else decorate


def event_source_definition_of(source: type | EventSourceDefinition) -> EventSourceDefinition:
    """Get the definition of a decorated class or return a definition as given."""
    if isinstance(source, EventSourceDefinition):
        return source
    definition = source.__dict__.get(_EVENT_SOURCE_ATTRIBUTE)
    if not isinstance(definition, EventSourceDefinition):
        raise InvalidEventSourceDefinitionError(f"'{source.__name__}' is not an event source definition")
    return definition


def registered_event_sources() -> dict[type, EventSourceDefinition]:
    """Every class decorated with :func:`event_source` that has been imported so far."""
    return dict(_REGISTERED)


def validate_definitions(definitions: Iterable[EventSourceDefinition]) -> tuple[EventSourceDefinition, ...]:
    """Reject duplicate source names. Registering the result is an upsert on the Kernel."""
    result = tuple(definitions)
    seen: set[str] = set()
    for definition in result:
        if definition.name in seen:
            raise InvalidEventSourceDefinitionError(f"Event source '{definition.name}' is defined more than once")
        seen.add(definition.name)
    return result

# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Resolution of append routing and concurrency against registered definitions."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeAlias

from .definitions import ConcurrencyDimensions, EventSourceDefinition, EventStreamDefinition, event_source_definition_of

if TYPE_CHECKING:
    from .registry import EventSources

EventSourceReference: TypeAlias = type | EventSourceDefinition | str


class UnknownEventSourceError(LookupError):
    """Raised when an append names an event source that is not registered."""


class UnknownEventStreamError(LookupError):
    """Raised when an append names a stream the event source does not define."""


class ConflictingEventSourceRoutingError(ValueError):
    """Raised when an explicit stream or source contradicts the definition used for the append."""


@dataclass(frozen=True)
class ResolvedRouting:
    """Routing for one event. `event_source` is `None` for legacy appends (unset, never fabricated)."""

    event_source: str | None
    event_stream: str | None
    concurrency: ConcurrencyDimensions | None


@dataclass(frozen=True, slots=True)
class Routed:
    """One event in a batch with routing that overrides the append defaults."""

    event: object
    event_source: EventSourceReference | None = None
    event_stream: str | None = None
    event_stream_id: str | None = None


@dataclass(frozen=True, slots=True)
class Route:
    """A registered definition and optional stream for an append."""

    definition: EventSourceDefinition
    stream: EventStreamDefinition | None

    @property
    def source_type(self) -> str:
        return self.definition.name

    @property
    def stream_type(self) -> str | None:
        return self.stream.name if self.stream else None

    @property
    def dimensions(self) -> ConcurrencyDimensions:
        return (self.stream.concurrency if self.stream else ConcurrencyDimensions.NONE) or self.definition.concurrency


def _source_name(source: EventSourceReference | None) -> str | None:
    if source is None or isinstance(source, str):
        return source
    return event_source_definition_of(source).name


def resolve_routed_event(
    registry: EventSources,
    event: object,
    source: EventSourceReference | None,
    stream: str | None,
    stream_id: str | None,
    explicit_source_type: str | None = None,
    explicit_stream_type: str | None = None,
) -> tuple[object, Route | None, str | None]:
    """Apply per-event overrides before resolving against the registered definitions."""
    if isinstance(event, Routed):
        if event.event_stream is not None:
            stream = event.event_stream
        elif event.event_source is not None and _source_name(event.event_source) != _source_name(source):
            stream = None
        if event.event_source is not None:
            source = event.event_source
        if event.event_stream_id is not None:
            stream_id = event.event_stream_id
        event = event.event
    return event, resolve_append_route(registry, source, stream, explicit_source_type, explicit_stream_type), stream_id


def resolve_append_route(
    registry: EventSources,
    source: EventSourceReference | None,
    stream: str | None,
    explicit_source_type: str | None,
    explicit_stream_type: str | None,
) -> Route | None:
    """Resolve a source and stream for an append, without overriding contradictory caller metadata."""
    name = _source_name(source)
    if name is None:
        if stream is not None:
            raise ConflictingEventSourceRoutingError(f"Stream '{stream}' was given without an event source")
        return None
    definition = registry.get(name)
    if explicit_source_type not in (None, "", "Default", name):
        raise ConflictingEventSourceRoutingError(
            f"Source type '{explicit_source_type}' contradicts event source '{name}'"
        )
    if explicit_stream_type not in (None, "", "All"):
        if stream is not None and explicit_stream_type != stream:
            raise ConflictingEventSourceRoutingError(
                f"Stream type '{explicit_stream_type}' contradicts stream '{stream}' for event source '{name}'"
            )
        stream = explicit_stream_type
    stream_definition = definition.stream(stream) if stream is not None else None
    if stream is not None and stream_definition is None:
        raise UnknownEventStreamError(f"Event source '{name}' does not define stream '{stream}'")
    return Route(definition, stream_definition)


def resolve_routing(
    definitions: Mapping[str, EventSourceDefinition],
    source: str | None,
    stream: str | None = None,
    explicit_concurrency: ConcurrencyDimensions | None = None,
    default_source: str | None = None,
    default_stream: str | None = None,
) -> ResolvedRouting:
    """Resolve routing for a single event.

    A per-event `source`/`stream` wins over the call-level `default_*`. Names must be registered and a stream must
    belong to its source. An `explicit_concurrency` always wins over definition defaults; the stream default wins over
    the source default. Without a source nothing is resolved and a stream is rejected.
    """
    source_name = source if source is not None else default_source
    stream_name = stream if stream is not None else default_stream
    if source_name is None:
        if stream is not None:
            raise ConflictingEventSourceRoutingError(f"Stream '{stream}' was given without an event source")
        return ResolvedRouting(None, None, explicit_concurrency)
    definition = definitions.get(source_name)
    if definition is None:
        raise UnknownEventSourceError(f"Event source '{source_name}' is not registered")
    if source is not None and stream is None and default_stream is not None and source != default_source:
        # A per-event source override must not inherit a stream that belongs to the call-level source.
        stream_name = None
    concurrency = explicit_concurrency
    if stream_name is not None:
        stream_definition = definition.stream(stream_name)
        if stream_definition is None:
            raise UnknownEventStreamError(f"Event source '{source_name}' does not define stream '{stream_name}'")
        if concurrency is None and stream_definition.concurrency != ConcurrencyDimensions.NONE:
            concurrency = stream_definition.concurrency
    if concurrency is None and definition.concurrency != ConcurrencyDimensions.NONE:
        concurrency = definition.concurrency
    return ResolvedRouting(source_name, stream_name, concurrency)

# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Registration of event source definitions with the kernel."""

from __future__ import annotations

from typing import cast

from cratis_chronicle_contracts import eventsources_pb2, eventsources_pb2_grpc

from .._wire import ensure_command_succeeded
from ..connection import ChronicleConnection
from .definitions import EventSourceDefinition, event_source_definition_of, validate_definitions
from .routing import UnknownEventSourceError


class EventSources:
    """The registered event source definitions of an event store."""

    def __init__(self, connection: ChronicleConnection, event_store: str) -> None:
        self._connection = connection
        self._event_store = event_store
        self._by_name: dict[str, EventSourceDefinition] = {}

    @property
    def all(self) -> tuple[EventSourceDefinition, ...]:
        """The definitions registered by this client for the event store."""
        return tuple(self._by_name.values())

    def get(self, name: str) -> EventSourceDefinition:
        """Get a registered definition by name or raise :class:`UnknownEventSourceError`."""
        definition = self._by_name.get(name)
        if definition is None:
            raise UnknownEventSourceError(f"Event source '{name}' is not registered")
        return definition

    async def register(self, *sources: type | EventSourceDefinition) -> None:
        """Register definitions with the kernel, replacing any previously registered under the same names."""
        definitions = validate_definitions(event_source_definition_of(source) for source in sources)
        if not definitions:
            return
        stub = self._connection.stub(eventsources_pb2_grpc.EventSourcesStub)
        result = await stub.RegisterEventSources(
            eventsources_pb2.RegisterEventSourcesRequest(
                EventStore=self._event_store, Sources=[_definition_contract(definition) for definition in definitions]
            )
        )
        ensure_command_succeeded(result, "register event sources")
        self._by_name.update((definition.name, definition) for definition in definitions)


def _definition_contract(definition: EventSourceDefinition) -> eventsources_pb2.EventSourceDefinition:
    # Combined flag values are valid even though the protobuf enum only names the individual flags.
    return eventsources_pb2.EventSourceDefinition(
        Name=definition.name,
        Description=definition.description,
        Owner=eventsources_pb2.Client,
        Concurrency=cast(eventsources_pb2.ConcurrencyDimensions, int(definition.concurrency)),
        Streams=[
            eventsources_pb2.EventStreamDefinition(
                Name=stream.name,
                Description=stream.description,
                Concurrency=cast(eventsources_pb2.ConcurrencyDimensions, int(stream.concurrency)),
            )
            for stream in definition.streams
        ],
    )

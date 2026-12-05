# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Event source and stream definitions and routing resolution."""

from .definitions import (
    ConcurrencyDimensions,
    EventSourceDefinition,
    EventStreamDefinition,
    InvalidEventSourceDefinitionError,
    event_source,
    event_source_definition_of,
    registered_event_sources,
    validate_definitions,
)
from .registry import EventSources
from .routing import (
    ConflictingEventSourceRoutingError,
    ResolvedRouting,
    Routed,
    UnknownEventSourceError,
    UnknownEventStreamError,
    resolve_routing,
)

__all__ = [
    "ConcurrencyDimensions",
    "ConflictingEventSourceRoutingError",
    "EventSourceDefinition",
    "EventSources",
    "EventStreamDefinition",
    "InvalidEventSourceDefinitionError",
    "ResolvedRouting",
    "Routed",
    "UnknownEventSourceError",
    "UnknownEventStreamError",
    "event_source",
    "event_source_definition_of",
    "registered_event_sources",
    "resolve_routing",
    "validate_definitions",
]

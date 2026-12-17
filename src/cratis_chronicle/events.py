# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Event types and the context an appended event carries."""

from __future__ import annotations

import enum
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, TypeVar, overload

from .branches import BranchReference
from .errors import UnknownEventTypeError
from .tags import NamedTag

__all__ = [
    "AppendedEvent",
    "Causation",
    "EventContext",
    "EventGenerationDelivery",
    "EventObservationState",
    "EventType",
    "Identity",
    "event_type",
    "event_type_of",
    "is_event_type",
    "registered_event_types",
]

C = TypeVar("C", bound=type)

_EVENT_TYPE_ATTRIBUTE = "__chronicle_event_type__"
_REGISTERED: dict[type, EventType] = {}


@dataclass(frozen=True, slots=True)
class EventType:
    """The identity of an event type: its id and generation."""

    id: str
    generation: int = 1
    tombstone: bool = False

    def __str__(self) -> str:
        return f"{self.id}+{self.generation}"


@overload
def event_type(cls: C, /) -> C: ...


@overload
def event_type(*, id: str | None = None, generation: int = 1, tombstone: bool = False) -> Callable[[C], C]: ...


def event_type(
    cls: C | None = None, /, *, id: str | None = None, generation: int = 1, tombstone: bool = False
) -> C | Callable[[C], C]:
    """Declare a class as a Chronicle event type.

    The id defaults to the class name, like ``[EventType]`` in the .NET client::

        @event_type
        @dataclass
        class BookAdded:
            title: str

        @event_type(id="book-removed", generation=2)
        @dataclass
        class BookRemoved:
            reason: str
    """
    if generation < 1:
        raise ValueError("An event type generation starts at 1")

    def decorate(target: C) -> C:
        descriptor = EventType(id or target.__name__, generation, tombstone)
        setattr(target, _EVENT_TYPE_ATTRIBUTE, descriptor)
        _REGISTERED[target] = descriptor
        return target

    return decorate(cls) if cls is not None else decorate


def is_event_type(cls: object) -> bool:
    """Whether ``cls`` was decorated with :func:`event_type`."""
    return isinstance(cls, type) and _EVENT_TYPE_ATTRIBUTE in cls.__dict__


def event_type_of(event_or_class: object) -> EventType:
    """The :class:`EventType` of an event class or instance.

    Raises:
        UnknownEventTypeError: The class is not decorated with :func:`event_type`.
    """
    cls = event_or_class if isinstance(event_or_class, type) else type(event_or_class)
    descriptor = cls.__dict__.get(_EVENT_TYPE_ATTRIBUTE)
    if descriptor is None:
        raise UnknownEventTypeError(cls)
    return descriptor  # type: ignore[no-any-return]


def registered_event_types() -> dict[type, EventType]:
    """Every class decorated with :func:`event_type` that has been imported so far."""
    return dict(_REGISTERED)


class EventGenerationDelivery(enum.IntEnum):
    """How the kernel chooses the event generation delivered to an observer. Values match the wire contract."""

    COMPATIBILITY = 0
    PINNED = 1


class EventObservationState(enum.IntEnum):
    """How an observer receives an event."""

    NONE = 0
    INITIAL = 1
    REPLAY = 2


@dataclass(frozen=True, slots=True)
class Identity:
    """Who caused an event."""

    subject: str = ""
    name: str = ""
    user_name: str = ""
    on_behalf_of: Identity | None = None


SYSTEM_IDENTITY = Identity(subject="[system]", name="[system]", user_name="[system]")


@dataclass(frozen=True, slots=True)
class Causation:
    """One link in the chain of what caused an event."""

    type: str
    occurred: datetime
    properties: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EventContext:
    """The metadata of an appended event.

    ``appended_generation`` is the generation originally appended, or ``None`` if the kernel did not record it
    or the service does not report it. It can differ from the delivered ``event_type.generation``.
    ``event_source`` is the registered definition name, or ``None`` for an append without definition routing.
    ``rehearsal`` is the rehearsal the event was appended in, and ``branch`` the branch; ``None`` means production
    and main.
    """

    event_type: EventType
    event_source_id: str
    sequence_number: int
    occurred: datetime | None = None
    event_store: str = ""
    namespace: str = ""
    event_source_type: str = ""
    event_stream_type: str = ""
    event_stream_id: str = ""
    correlation_id: uuid.UUID | None = None
    causation: tuple[Causation, ...] = ()
    caused_by: Identity | None = None
    tags: tuple[str, ...] = ()
    subject: str = ""
    observation_state: EventObservationState = EventObservationState.NONE
    # Fields added after v1.0.0 go after appended_generation, which v1.0.0 callers pass as the 16th positional argument.
    appended_generation: int | None = None
    named_tags: tuple[NamedTag, ...] = ()
    event_source: str | None = None
    rehearsal: str | None = None
    branch: BranchReference | None = None


@dataclass(frozen=True, slots=True)
class AppendedEvent:
    """An event read back from an event sequence: its context and its deserialized content.

    ``content`` is an instance of the event class when the event type is known to this process, and the raw
    JSON-compatible value otherwise.
    """

    context: EventContext
    content: Any

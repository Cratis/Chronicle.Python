# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Captures: sources outside Chronicle, pulled in and appended as events.

A capture is defined by a Capture Declaration Language (CDL) document. The kernel parses it, holds it and runs it, so
the client's job is to get declarations to the kernel and to report back what it made of them.

Declare a capture in code and the client saves it with the kernel on connect and starts it, so the source is live as
soon as the application is::

    @capture(
        "5d9c3a54-3e1e-4b8f-a0c8-1f6c2b9d7e10",
        '''
        capture InvoiceCapture
          source api
            api InvoicingApi
            route /invoices
            poll 10m
          key id
          append InvoiceStatusChanged
            when status
            status = $.status
        ''',
    )
    class InvoiceCapture: ...

Reach for :class:`Captures` directly when the declaration is not known at build time (one being written in an editor,
or read from configuration), or to inspect and control what is running::

    problems = await event_store.captures.validate(declaration)
    result = await event_store.captures.register(capture_id, declaration)
    events = await event_store.captures.captured_events("InvoiceCapture", 20)
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator, Callable, Iterable
from dataclasses import dataclass
from enum import Enum
from typing import TypeVar

from cratis_chronicle_contracts import captures_pb2 as contracts
from cratis_chronicle_contracts import captures_pb2_grpc

from ._wire import ensure_command_succeeded, ensure_query_succeeded, to_bcl_guid
from .connection import ChronicleConnection

__all__ = [
    "Capture",
    "CaptureDeclarationResult",
    "CaptureStatus",
    "CaptureValidationMessage",
    "CapturedEvent",
    "Captures",
    "capture",
    "capture_of",
    "registered_captures",
]

C = TypeVar("C", bound=type)
_ATTRIBUTE = "__chronicle_capture__"
_REGISTERED: dict[type, CaptureDeclaration] = {}
_LOGGER = logging.getLogger(__name__)


class CaptureStatus(Enum):
    """Whether a capture is currently pulling anything in."""

    STOPPED = "stopped"
    STARTED = "started"


@dataclass(frozen=True)
class Capture:
    """A capture the kernel is holding."""

    id: str
    """The identifier the capture is held under."""

    name: str
    """Its display name, as the declaration named it."""

    declaration: str
    """The Capture Declaration Language text that defines it."""

    status: CaptureStatus
    """Whether it is currently running."""

    @property
    def is_started(self) -> bool:
        """Whether the capture is currently pulling anything in."""
        return self.status is CaptureStatus.STARTED


@dataclass(frozen=True)
class CaptureValidationMessage:
    """Something the kernel had to say about a capture declaration, with the position it refers to."""

    message: str
    line: int
    column: int

    def __str__(self) -> str:
        return f"{self.line}:{self.column}: {self.message}"


@dataclass(frozen=True)
class CaptureDeclarationResult:
    """What the kernel made of a capture declaration.

    A declaration is a piece of text, so the first thing that can go wrong is that the kernel cannot make sense of it.
    That is an ordinary outcome of writing in a language rather than an exception, and the messages are what you show
    whoever wrote it, so this is a result rather than a raise.
    """

    capture: Capture | None
    """The capture as the kernel now holds it; ``None`` when the declaration was rejected."""

    messages: tuple[CaptureValidationMessage, ...] = ()
    """What the kernel had to say. Messages alone do not mean rejection: a declaration can carry a warning."""

    @property
    def is_success(self) -> bool:
        """Whether the declaration was accepted."""
        return self.capture is not None


@dataclass(frozen=True)
class CapturedEvent:
    """An event a capture appended, as read back from the event log."""

    id: str
    """The identity of the event within its capture, which is its sequence number."""

    content: str
    """The JSON representation of the event."""

    event_type_id: str
    """The identifier of the event's type."""

    event_source_id: str
    """The event source the event was appended for."""

    sequence_number: int
    """The position of the event in the event log."""

    occurred: str
    """When the event was appended, as the ISO 8601 text the kernel returned."""


@dataclass(frozen=True)
class CaptureDeclaration:
    """A capture an application owns, as the :func:`capture` decorator recorded it."""

    id: str
    declaration: str
    start: bool


def capture(capture_id: str, declaration: str, *, start: bool = True) -> Callable[[C], C]:
    """Mark a class as a capture the application owns, so it is discovered and registered like every other artifact.

    ``capture_id`` is the GUID the capture is held under. It is stable: changing it creates a second capture.
    The capture is saved with the kernel on connect and started; pass ``start=False`` to have it saved but held.
    """
    uuid.UUID(capture_id)  # A capture is addressed by a GUID on the wire; fail at declaration rather than at connect.
    if not declaration.strip():
        raise ValueError("A capture declaration must not be empty.")

    def decorate(cls: C) -> C:
        recorded = CaptureDeclaration(capture_id, declaration, start)
        setattr(cls, _ATTRIBUTE, recorded)
        _REGISTERED[cls] = recorded
        return cls

    return decorate


def capture_of(cls: type) -> CaptureDeclaration | None:
    """The declaration the :func:`capture` decorator recorded on ``cls``, if any."""
    return cls.__dict__.get(_ATTRIBUTE)


def registered_captures() -> tuple[type, ...]:
    """Every class decorated with :func:`capture` so far."""
    return tuple(_REGISTERED)


def _to_capture(details: contracts.CaptureDetailsResponse) -> Capture:
    status = CaptureStatus.STARTED if details.Status == contracts.Started else CaptureStatus.STOPPED
    return Capture(details.Id, details.Name, details.Declaration, status)


def _to_messages(messages: Iterable[contracts.CaptureValidationMessage]) -> tuple[CaptureValidationMessage, ...]:
    return tuple(CaptureValidationMessage(item.Message, item.Line, item.Column) for item in messages)


class Captures:
    """The captures an event store holds."""

    def __init__(self, connection: ChronicleConnection, event_store: str, namespace: str) -> None:
        self._connection = connection
        self._event_store = event_store
        self._namespace = namespace

    def _stub(self) -> captures_pb2_grpc.CapturesStub:
        return self._connection.stub(captures_pb2_grpc.CapturesStub)

    async def get_all(self) -> list[Capture]:
        """Every capture the event store holds, running or not."""
        result = await self._stub().GetCaptures(contracts.GetCapturesRequest(EventStore=self._event_store))
        ensure_query_succeeded(result, "get captures")
        return [_to_capture(item) for item in result.Data]

    async def observe_all(self) -> AsyncIterator[list[Capture]]:
        """Every capture, re-emitted whenever any of them changes.

        Use this rather than polling :meth:`get_all` to keep a view of what is running up to date.
        """
        stream = self._stub().ObserveCaptures(contracts.ObserveCapturesRequest(EventStore=self._event_store))
        async for result in stream:
            ensure_query_succeeded(result, "observe captures")
            yield [_to_capture(item) for item in result.Data]

    async def save(self, capture_id: str, declaration: str) -> CaptureDeclarationResult:
        """Save ``declaration`` under ``capture_id``, replacing whatever was held there.

        Saving does not start the capture, and the kernel refuses to change one that is started: stop it first. A
        rejected declaration changes nothing and comes back as messages rather than an exception.
        """
        result = await self._stub().SaveCapture(
            contracts.SaveCaptureRequest(
                EventStore=self._event_store, Id=to_bcl_guid(uuid.UUID(capture_id)), Declaration=declaration
            )
        )
        ensure_command_succeeded(result, "save capture")
        response = result.Response
        messages = _to_messages(response.Messages)
        # The kernel answers a rejected declaration with messages and no capture, so an absent capture is what says it
        # did not take, not the presence of messages, which a declaration can carry while still being accepted.
        return CaptureDeclarationResult(
            _to_capture(response.Capture) if response.HasField("Capture") else None, messages
        )

    async def validate(self, declaration: str) -> list[CaptureValidationMessage]:
        """Check ``declaration`` without saving anything. Empty when the kernel is happy with it."""
        result = await self._stub().ValidateCaptureDeclaration(
            contracts.ValidateCaptureDeclarationRequest(EventStore=self._event_store, Declaration=declaration)
        )
        ensure_command_succeeded(result, "validate capture declaration")
        return list(_to_messages(result.Response.Messages))

    async def start(self, capture_id: str) -> list[CaptureValidationMessage]:
        """Start the capture held under ``capture_id``. Empty when it started; otherwise why it could not."""
        result = await self._stub().StartCapture(
            contracts.StartCaptureRequest(EventStore=self._event_store, CaptureId=to_bcl_guid(uuid.UUID(capture_id)))
        )
        ensure_command_succeeded(result, "start capture")
        return list(_to_messages(result.Response.Messages))

    async def stop(self, capture_id: str) -> None:
        """Stop the capture held under ``capture_id``. It stays saved, and can be started again."""
        result = await self._stub().StopCapture(
            contracts.StopCaptureRequest(EventStore=self._event_store, CaptureId=to_bcl_guid(uuid.UUID(capture_id)))
        )
        ensure_command_succeeded(result, "stop capture")

    async def delete(self, capture_id: str) -> None:
        """Remove the capture held under ``capture_id`` entirely. Events it already appended stay where they are."""
        result = await self._stub().DeleteCapture(
            contracts.DeleteCaptureRequest(EventStore=self._event_store, CaptureId=to_bcl_guid(uuid.UUID(capture_id)))
        )
        ensure_command_succeeded(result, "delete capture")

    async def captured_events(self, capture_name: str, max_events: int = 0) -> list[CapturedEvent]:
        """The events the capture named ``capture_name`` has appended, most recent first.

        ``max_events`` of zero leaves it to the kernel, which returns 200.
        """
        result = await self._stub().CapturedEvents(
            contracts.CapturedEventsRequest(
                EventStore=self._event_store,
                CaptureName=capture_name,
                Namespace=self._namespace,
                MaxEvents=max_events,
            )
        )
        ensure_query_succeeded(result, "read captured events")
        return [
            CapturedEvent(
                id=item.Id,
                content=item.Content,
                event_type_id=item.Context.EventType.Id,
                event_source_id=item.Context.EventSourceId,
                sequence_number=item.Context.SequenceNumber,
                occurred=item.Context.Occurred.Value,
            )
            for item in result.Data
        ]

    async def register(self, capture_id: str, declaration: str, *, start: bool = True) -> CaptureDeclarationResult:
        """Make the kernel hold ``declaration`` under ``capture_id`` and, by default, run it.

        This is what the client does for a :func:`capture` class on every connect, and it is safe to repeat: a capture
        the kernel already holds with the same declaration is left alone (and started if it should be running and is
        not). One whose declaration changed is stopped first, because the kernel refuses to change a started capture,
        then saved and, when ``start`` is set, started again.
        """
        wanted = uuid.UUID(capture_id)
        held = next((item for item in await self.get_all() if _same_id(item.id, wanted)), None)

        if held is not None and held.declaration == declaration:
            if start and not held.is_started:
                problems = await self.start(capture_id)
                if problems:
                    return CaptureDeclarationResult(None, tuple(problems))
            return CaptureDeclarationResult(held)

        if held is not None and held.is_started:
            _LOGGER.warning("Capture %s changed while started; stopping it to save the new declaration.", capture_id)
            await self.stop(capture_id)

        saved = await self.save(capture_id, declaration)
        if saved.is_success and start:
            problems = await self.start(capture_id)
            if problems:
                return CaptureDeclarationResult(None, tuple(problems))
        return saved

    async def register_discovered(self, classes: Iterable[type]) -> None:
        """Register every class decorated with :func:`capture`.

        A rejected declaration is reported rather than raised: one capture the kernel cannot parse must not take
        the rest of the application's registration down with it, and the messages name the line and column.
        """
        for cls in classes:
            declared = capture_of(cls)
            if declared is None:
                continue
            result = await self.register(declared.id, declared.declaration, start=declared.start)
            if not result.is_success:
                _LOGGER.warning(
                    "Capture %s was rejected: %s", declared.id, "; ".join(str(message) for message in result.messages)
                )


def _same_id(held: str, wanted: uuid.UUID) -> bool:
    try:
        return uuid.UUID(held) == wanted
    except ValueError:
        return False

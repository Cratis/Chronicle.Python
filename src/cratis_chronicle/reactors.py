# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Reactors: code that reacts to events as they are appended, for side effects.

A reactor is a class whose methods take an event, and optionally its :class:`~cratis_chronicle.EventContext`::

    @reactor
    class Notifications:
        async def book_added(self, event: BookAdded, context: EventContext) -> None:
            await send_mail(f"{event.title} was added")

Methods may be ``async`` or plain functions. A method that raises fails the event source's partition; the kernel
retries it later while other event sources keep flowing.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar, cast, overload

from cratis_chronicle_contracts import observation_reactors_pb2 as contracts
from cratis_chronicle_contracts import observation_reactors_pb2_grpc

from ._telemetry import observer_handling
from .connection import ChronicleConnection
from .event_sequences import EVENT_LOG, deserialize_event, event_context_from_contract
from .event_types import EventTypes
from .events import EventGenerationDelivery, event_type_of
from .observation import (
    EVENT_SOURCE_ID_KEY,
    NONE_OBSERVED,
    HandlerMethod,
    PartitionOutcome,
    discover_handlers,
    invoke_handler,
    keep_observing,
)
from .tags import _tags_of

__all__ = ["ReactorDescriptor", "Reactors", "reactor", "reactor_descriptor_of", "registered_reactors"]

C = TypeVar("C", bound=type)
_ATTRIBUTE = "__chronicle_reactor__"
_REGISTERED: dict[type, ReactorDescriptor] = {}


@dataclass(frozen=True, slots=True)
class ReactorDescriptor:
    """How a reactor class is registered with the kernel."""

    id: str
    event_sequence_id: str = EVENT_LOG
    replayable: bool = True
    start_at_tail: bool = False
    generation_delivery: EventGenerationDelivery = EventGenerationDelivery.COMPATIBILITY


@overload
def reactor(cls: C, /) -> C: ...


@overload
def reactor(
    *,
    id: str | None = None,
    event_sequence: str = EVENT_LOG,
    replayable: bool = True,
    start_at_tail: bool = False,
    generation_delivery: EventGenerationDelivery = EventGenerationDelivery.COMPATIBILITY,
) -> Callable[[C], C]: ...


def reactor(
    cls: C | None = None,
    /,
    *,
    id: str | None = None,
    event_sequence: str = EVENT_LOG,
    replayable: bool = True,
    start_at_tail: bool = False,
    generation_delivery: EventGenerationDelivery = EventGenerationDelivery.COMPATIBILITY,
) -> C | Callable[[C], C]:
    """Declare a class as a reactor. The id defaults to the class name."""

    def decorate(target: C) -> C:
        descriptor = ReactorDescriptor(
            id or target.__name__, event_sequence, replayable, start_at_tail, generation_delivery
        )
        discover_handlers(target)
        setattr(target, _ATTRIBUTE, descriptor)
        _REGISTERED[target] = descriptor
        return target

    return decorate(cls) if cls is not None else decorate


def reactor_descriptor_of(cls: type) -> ReactorDescriptor | None:
    """The :class:`ReactorDescriptor` of a class decorated with :func:`reactor`."""
    return cls.__dict__.get(_ATTRIBUTE)


def registered_reactors() -> dict[type, ReactorDescriptor]:
    """Every class decorated with :func:`reactor` that has been imported so far."""
    return dict(_REGISTERED)


class Reactors:
    """Runs the reactors of an event store and namespace."""

    def __init__(
        self, connection: ChronicleConnection, event_types: EventTypes, event_store: str, namespace: str
    ) -> None:
        self._connection = connection
        self._event_types = event_types
        self._event_store = event_store
        self._namespace = namespace
        self._tasks: dict[str, asyncio.Task[None]] = {}

    async def register(self, instance: object) -> None:
        """Start observing for a reactor instance. Its class must be decorated with :func:`reactor`."""
        cls = type(instance)
        descriptor = reactor_descriptor_of(cls) or ReactorDescriptor(cls.__name__)
        handlers = discover_handlers(cls)
        pinned = descriptor.generation_delivery == EventGenerationDelivery.PINNED
        event_classes = (handler.event_class for handler in handlers.values())
        if pinned:
            # A pinned observer decodes with its own handler classes. They only fill in for event types nothing else
            # knows, so they never replace what compatibility observers and event sequence reads decode with.
            self._event_types.remember_as_fallback(event_classes)
        else:
            self._event_types.remember(event_classes)
        if descriptor.id in self._tasks:
            return

        definition = contracts.ReactorDefinition(
            ReactorId=descriptor.id,
            EventSequenceId=descriptor.event_sequence_id,
            EventTypes=[
                contracts.EventTypeWithKeyExpression(
                    EventType=contracts.EventType(
                        Id=event_type_of(handler.event_class).id,
                        Generation=event_type_of(handler.event_class).generation,
                    ),
                    Key=EVENT_SOURCE_ID_KEY,
                )
                for handler in handlers.values()
            ],
            IsReplayable=descriptor.replayable,
            # Proto3 omits false and the kernel defaults to replayable, so the companion field says it explicitly.
            IsNotReplayable=not descriptor.replayable,
            StartAtTail=descriptor.start_at_tail,
            Tags=_tags_of(cls),
            GenerationDelivery=cast(contracts.EventGenerationDelivery, descriptor.generation_delivery),
        )

        def registration_for(connection_id: str) -> contracts.ReactorMessage:
            return contracts.ReactorMessage(
                Content=contracts.OneOf_RegisterReactor_ReactorResult(
                    Value0=contracts.RegisterReactor(
                        ConnectionId=connection_id,
                        EventStore=self._event_store,
                        Namespace=self._namespace,
                        Reactor=definition,
                        PageDelivery=contracts.PageDelivery(Enabled=True),
                    )
                )
            )

        async def handle(message: contracts.EventsToObserve) -> contracts.ReactorMessage | None:
            if message.ReplayState != contracts.REPLAY_STATE_None and not message.Events and not message.Partitions:
                return None
            if message.Partitions:
                outcomes = [
                    await self._observe(instance, handlers, p.Partition, p.Events, descriptor)
                    for p in message.Partitions
                ]
                result = contracts.ReactorResult(
                    DeliveryId=message.DeliveryId, Partitions=[_partition_result(outcome) for outcome in outcomes]
                )
            else:
                outcome = await self._observe(instance, handlers, message.Partition, message.Events, descriptor)
                result = contracts.ReactorResult(
                    DeliveryId=message.DeliveryId,
                    Partition=outcome.partition,
                    State=contracts.Success if outcome.succeeded else contracts.Failed,
                    LastSuccessfulObservation=outcome.last_successful_observation,
                    ExceptionMessages=outcome.messages,
                    ExceptionStackTrace=outcome.stack_trace,
                )
            return contracts.ReactorMessage(Content=contracts.OneOf_RegisterReactor_ReactorResult(Value1=result))

        stub = self._connection.stub(observation_reactors_pb2_grpc.ReactorsStub)
        self._tasks[descriptor.id] = asyncio.create_task(
            keep_observing(descriptor.id, self._connection.lifecycle, stub.Observe, registration_for, handle),
            name=f"chronicle-reactor-{descriptor.id}",
        )

    async def _observe(
        self,
        instance: object,
        handlers: dict[str, HandlerMethod],
        partition: str,
        events: Any,
        descriptor: ReactorDescriptor,
    ) -> PartitionOutcome:
        pinned = descriptor.generation_delivery == EventGenerationDelivery.PINNED
        last = NONE_OBSERVED
        for appended in events:
            context = event_context_from_contract(appended.Context, self._event_store, self._namespace)
            handler = handlers.get(context.event_type.id)
            if handler is not None:
                try:
                    with observer_handling("reactor", descriptor.id, descriptor.event_sequence_id, context):
                        event = deserialize_event(
                            self._event_types,
                            context.event_type.id,
                            appended.Content,
                            event_class=handler.event_class if pinned else None,
                        )
                        await invoke_handler(instance, handler, event, context)
                except Exception as error:  # noqa: BLE001 - a failing handler fails its partition
                    return PartitionOutcome.failure(partition, last, error)
            last = context.sequence_number
        return PartitionOutcome(partition, True, last)

    async def stop(self) -> None:
        """Stop every reactor."""
        for task in self._tasks.values():
            task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        self._tasks.clear()


def _partition_result(outcome: PartitionOutcome) -> contracts.PartitionResult:
    return contracts.PartitionResult(
        Partition=outcome.partition,
        State=contracts.Success if outcome.succeeded else contracts.Failed,
        LastSuccessfulObservation=outcome.last_successful_observation,
        ExceptionMessages=outcome.messages,
        ExceptionStackTrace=outcome.stack_trace,
    )

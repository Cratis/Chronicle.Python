# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Reducers: fold events into a read model, one event source at a time.

A reducer method takes an event, the read model so far (``None`` for the first event) and optionally the
:class:`~cratis_chronicle.EventContext`, and returns the new read model, or ``None`` to remove it::

    @reducer(Book)
    class BookReducer:
        def added(self, event: BookAdded, current: Book | None) -> Book:
            return Book(title=event.title, borrowed=False)

        def borrowed(self, event: BookBorrowed, current: Book | None, context: EventContext) -> Book | None:
            return dataclasses.replace(current, borrowed=True) if current else None

The kernel stores what active reducers return in the read model's sink, keyed by event source id.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any, TypeVar, cast

from cratis_chronicle_contracts import observation_reducers_pb2 as contracts
from cratis_chronicle_contracts import observation_reducers_pb2_grpc

from ._telemetry import observer_handling
from .connection import ChronicleConnection
from .errors import InvalidArtifactError
from .event_sequences import EVENT_LOG, EventSequence, deserialize_event, event_context_from_contract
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
from .read_models import ReadModelDescriptor, ReadModelObserverType, ReadModels, read_model_descriptor_of
from .serialization import from_wire, load_json, to_json
from .tags import _tags_of

__all__ = ["ReducerDescriptor", "Reducers", "reducer", "reducer_descriptor_of", "registered_reducers"]

C = TypeVar("C", bound=type)
_ATTRIBUTE = "__chronicle_reducer__"
_REGISTERED: dict[type, ReducerDescriptor] = {}


@dataclass(frozen=True, slots=True)
class ReducerDescriptor:
    """How a reducer class is registered with the kernel."""

    id: str
    read_model: type
    event_sequence_id: str = EVENT_LOG
    active: bool = True
    generation_delivery: EventGenerationDelivery = EventGenerationDelivery.COMPATIBILITY


def reducer(
    read_model: type,
    *,
    id: str | None = None,
    event_sequence: str = EVENT_LOG,
    active: bool = True,
    generation_delivery: EventGenerationDelivery = EventGenerationDelivery.COMPATIBILITY,
) -> Callable[[C], C]:
    """Declare a class as the reducer of ``read_model``. Use ``active=False`` to disable background delivery."""
    if not isinstance(read_model, type):
        raise InvalidArtifactError("@reducer takes the read model class: @reducer(MyReadModel)")

    def decorate(target: C) -> C:
        descriptor = ReducerDescriptor(id or target.__name__, read_model, event_sequence, active, generation_delivery)
        discover_handlers(target, read_model=read_model)
        setattr(target, _ATTRIBUTE, descriptor)
        _REGISTERED[target] = descriptor
        return target

    return decorate


def reducer_descriptor_of(cls: type) -> ReducerDescriptor | None:
    """The :class:`ReducerDescriptor` of a class decorated with :func:`reducer`."""
    return cls.__dict__.get(_ATTRIBUTE)


def registered_reducers() -> dict[type, ReducerDescriptor]:
    """Every class decorated with :func:`reducer` that has been imported so far."""
    return dict(_REGISTERED)


class Reducers:
    """Runs the reducers of an event store and namespace."""

    def __init__(
        self,
        connection: ChronicleConnection,
        event_types: EventTypes,
        read_models: ReadModels,
        event_store: str,
        namespace: str,
    ) -> None:
        self._connection = connection
        self._event_types = event_types
        self._read_models = read_models
        self._event_store = event_store
        self._namespace = namespace
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._passive_reducers: dict[str, type] = {}
        self._passive_registration = asyncio.Lock()

    async def register(self, instance: object) -> None:
        """Register the reducer and its read model. Only active reducers receive background deliveries."""
        cls = type(instance)
        descriptor = reducer_descriptor_of(cls)
        if descriptor is None:
            raise InvalidArtifactError(f"'{cls.__qualname__}' is not a reducer. Decorate it with @reducer(ReadModel)")
        read_model = read_model_descriptor_of(descriptor.read_model)
        if not read_model.passive:
            await self._register(instance, descriptor, read_model)
            return

        async with self._passive_registration:
            registered = self._passive_reducers.get(read_model.id)
            if registered is cls:
                return
            if registered is not None:
                raise InvalidArtifactError(f"Passive read model '{read_model.id}' already has a registered reducer")
            if descriptor.id in self._tasks:
                return
            await self._register(instance, descriptor, read_model)
            self._passive_reducers[read_model.id] = cls

    async def _register(self, instance: object, descriptor: ReducerDescriptor, read_model: ReadModelDescriptor) -> None:
        cls = type(instance)
        model = descriptor.read_model
        handlers = discover_handlers(cls, read_model=model)
        pinned = descriptor.generation_delivery == EventGenerationDelivery.PINNED
        if read_model.passive and pinned:
            raise InvalidArtifactError("Passive reducers cannot pin event generations when replaying events by key")
        event_classes = (handler.event_class for handler in handlers.values())
        if pinned:
            # A pinned observer decodes with its own handler classes. They only fill in for event types nothing else
            # knows, so they never replace what compatibility observers and event sequence reads decode with.
            self._event_types.remember_as_fallback(event_classes)
        else:
            self._event_types.remember(event_classes)
        if descriptor.id in self._tasks:
            return

        await self._read_models.register(model, observer_type=ReadModelObserverType.REDUCER, observer_id=descriptor.id)
        if not read_model.passive:
            self._read_models._remember_reducer(model, descriptor.event_sequence_id)
        definition = contracts.ReducerDefinition(
            ReducerId=descriptor.id,
            EventSequenceId=descriptor.event_sequence_id,
            ReadModel=read_model.id,
            IsActive=descriptor.active and not read_model.passive,
            Tags=_tags_of(cls),
            GenerationDelivery=cast(contracts.EventGenerationDelivery, descriptor.generation_delivery),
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
        )

        def registration_for(connection_id: str) -> contracts.ReducerMessage:
            return contracts.ReducerMessage(
                Content=contracts.OneOf_RegisterReducer_ReducerResult(
                    Value0=contracts.RegisterReducer(
                        ConnectionId=connection_id,
                        EventStore=self._event_store,
                        Namespace=self._namespace,
                        Reducer=definition,
                        PageDelivery=contracts.PageDelivery(Enabled=True),
                    )
                )
            )

        async def handle(message: contracts.ReduceOperationMessage) -> contracts.ReducerMessage | None:
            if message.ReplayState != contracts.REPLAY_STATE_None and not message.Events and not message.Partitions:
                return None
            if message.Partitions:
                outcomes = [
                    await self._reduce(instance, handlers, model, p.Partition, p.InitialState, p.Events, descriptor)
                    for p in message.Partitions
                ]
                result = contracts.ReducerResult(
                    DeliveryId=message.DeliveryId, Partitions=[_partition_result(outcome) for outcome in outcomes]
                )
            else:
                outcome = await self._reduce(
                    instance, handlers, model, message.Partition, message.InitialState, message.Events, descriptor
                )
                result = contracts.ReducerResult(
                    DeliveryId=message.DeliveryId,
                    Partition=outcome.partition,
                    State=contracts.Success if outcome.succeeded else contracts.Failed,
                    LastSuccessfulObservation=outcome.last_successful_observation,
                    ExceptionMessages=outcome.messages,
                    ExceptionStackTrace=outcome.stack_trace,
                    ReadModelState=outcome.read_model_state or "",
                )
            return contracts.ReducerMessage(Content=contracts.OneOf_RegisterReducer_ReducerResult(Value1=result))

        stub = self._connection.stub(observation_reducers_pb2_grpc.ReducersStub)
        self._tasks[descriptor.id] = asyncio.create_task(
            keep_observing(descriptor.id, self._connection.lifecycle, stub.Observe, registration_for, handle),
            name=f"chronicle-reducer-{descriptor.id}",
        )
        if read_model.passive:
            sequence = EventSequence(
                self._connection, self._event_types, self._event_store, self._namespace, descriptor.event_sequence_id
            )
            self._read_models._set_passive_reader(model, partial(_reduce_by_key, instance, handlers, sequence))

    async def _reduce(
        self,
        instance: object,
        handlers: dict[str, HandlerMethod],
        model: type,
        partition: str,
        initial_state: str,
        events: Any,
        descriptor: ReducerDescriptor,
    ) -> PartitionOutcome:
        pinned = descriptor.generation_delivery == EventGenerationDelivery.PINNED
        last = NONE_OBSERVED
        try:
            data = load_json(initial_state) if initial_state else None
            state = from_wire(model, data) if data else None
        except Exception as error:  # noqa: BLE001 - an unreadable state fails the partition
            return PartitionOutcome.failure(partition, last, error)
        for appended in events:
            context = event_context_from_contract(appended.Context, self._event_store, self._namespace)
            handler = handlers.get(context.event_type.id)
            if handler is not None:
                try:
                    with observer_handling("reducer", descriptor.id, descriptor.event_sequence_id, context):
                        event = deserialize_event(
                            self._event_types,
                            context.event_type.id,
                            appended.Content,
                            event_class=handler.event_class if pinned else None,
                        )
                        state = await invoke_handler(instance, handler, event, context, state)
                except Exception as error:  # noqa: BLE001 - a failing handler fails its partition
                    return PartitionOutcome.failure(partition, last, error)
            last = context.sequence_number
        return PartitionOutcome(partition, True, last, read_model_state=to_json(state) if state is not None else None)

    async def stop(self) -> None:
        """Stop every reducer."""
        for task in self._tasks.values():
            task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        self._tasks.clear()
        self._passive_reducers.clear()
        self._read_models._clear_passive_readers()


async def _reduce_by_key(
    instance: object, handlers: dict[str, HandlerMethod], sequence: EventSequence, key: str
) -> object | None:
    events = await sequence.get_for_event_source_id(
        key, event_types=(handler.event_class for handler in handlers.values())
    )
    state: object | None = None
    for event in sorted(events, key=lambda event: event.context.sequence_number):
        handler = handlers.get(event.context.event_type.id)
        if handler is not None:
            state = await invoke_handler(instance, handler, event.content, event.context, state)
    return state


def _partition_result(outcome: PartitionOutcome) -> contracts.PartitionResult:
    result = contracts.PartitionResult(
        Partition=outcome.partition,
        State=contracts.Success if outcome.succeeded else contracts.Failed,
        LastSuccessfulObservation=outcome.last_successful_observation,
        ExceptionMessages=outcome.messages,
        ExceptionStackTrace=outcome.stack_trace,
    )
    if outcome.read_model_state is not None:
        result.ReadModelState = outcome.read_model_state
    return result

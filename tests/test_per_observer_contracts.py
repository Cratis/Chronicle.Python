# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""Pins the per-observer observation and projection registration contracts the client falls back to."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from cratis_chronicle_contracts import (
    captures_pb2,
    observation_multiplexed_pb2,
    observation_reactors_pb2,
    observation_reactors_pb2_grpc,
    observation_reducers_pb2,
    observation_reducers_pb2_grpc,
    projections_pb2,
    projections_pb2_grpc,
    sequences_pb2,
)

from cratis_chronicle import EventGenerationDelivery, event_type, parse_connection_string, reactor, reducer, tag
from cratis_chronicle.connection import ChronicleConnection, ConnectionLifecycle
from cratis_chronicle.event_sequences import EventSequence, event_context_from_contract
from cratis_chronicle.event_types import EventTypes
from cratis_chronicle.events import EventContext, EventObservationState, EventType
from cratis_chronicle.reactors import Reactors
from cratis_chronicle.read_models import ReadModels
from cratis_chronicle.reducers import Reducers


class _RecordingChannel:
    def __init__(self) -> None:
        self.streams: list[str] = []
        self.unary: list[str] = []

    def stream_stream(self, method: str, **_: object) -> object:
        self.streams.append(method)
        return object()

    def unary_unary(self, method: str, **_: object) -> object:
        self.unary.append(method)
        return object()


def test_reactors_are_observed_with_one_stream_per_observer() -> None:
    channel = _RecordingChannel()
    observation_reactors_pb2_grpc.ReactorsStub(channel)  # type: ignore[no-untyped-call]
    assert channel.streams == ["/Cratis.Chronicle.Contracts.Observation.Reactors.Reactors/Observe"]


def test_reducers_are_observed_with_one_stream_per_observer() -> None:
    channel = _RecordingChannel()
    observation_reducers_pb2_grpc.ReducersStub(channel)  # type: ignore[no-untyped-call]
    assert channel.streams == ["/Cratis.Chronicle.Contracts.Observation.Reducers.Reducers/Observe"]


class _RecordingObserveCall:
    def __init__(self) -> None:
        self.registration = asyncio.get_running_loop().create_future()

    def __call__(self, requests: AsyncIterator[Any]) -> "_RecordingObserveCall":
        self._requests = requests
        return self

    async def __anext__(self) -> Any:
        if not self.registration.done():
            request = await anext(self._requests)
            self.registration.set_result(request)
        return await asyncio.Future()

    def __aiter__(self) -> "_RecordingObserveCall":
        return self

    def cancel(self) -> None:
        pass


@pytest.mark.parametrize("is_reducer", [False, True], ids=["reactor", "reducer"])
@pytest.mark.parametrize("pinned", [False, True], ids=["default", "pinned"])
async def test_observer_registration_sends_the_requested_generation_delivery(is_reducer: bool, pinned: bool) -> None:
    @event_type
    class Recorded:
        pass

    class Observer:
        def recorded(self, event: Recorded) -> None:
            pass

    class Model:
        pass

    call = _RecordingObserveCall()
    connection = Mock(spec=ChronicleConnection, lifecycle=ConnectionLifecycle())
    connection.lifecycle.mark_connected("connection")
    connection.stub.return_value = Mock(Observe=call)
    event_types = EventTypes(connection, "store")
    pinned_delivery = EventGenerationDelivery.PINNED

    observers: Reactors | Reducers
    if is_reducer:
        decorate = reducer(Model, generation_delivery=pinned_delivery) if pinned else reducer(Model)
        instance = decorate(Observer)()
        read_models = Mock(spec=ReadModels, register=AsyncMock())
        observers = Reducers(connection, event_types, read_models, "store", "namespace")
    else:
        instance = (reactor(generation_delivery=pinned_delivery)(Observer) if pinned else reactor(Observer))()
        observers = Reactors(connection, event_types, "store", "namespace")

    await observers.register(instance)
    try:
        request = await asyncio.wait_for(call.registration, 2)
        if is_reducer:
            assert request.Content.Value0.Reducer.GenerationDelivery == (
                observation_reducers_pb2.Pinned if pinned else observation_reducers_pb2.Compatibility
            )
        else:
            assert request.Content.Value0.Reactor.GenerationDelivery == (
                observation_reactors_pb2.Pinned if pinned else observation_reactors_pb2.Compatibility
            )
    finally:
        await observers.stop()


@event_type(id="book-loaned", generation=1)
@dataclass
class _BookLoanedV1:
    title: str


@event_type(id="book-loaned", generation=2)
@dataclass
class _BookLoanedV2:
    title: str
    borrower: str


@dataclass
class _Loans:
    titles: list[str]


@pytest.mark.parametrize("pinned_first", [True, False], ids=["pinned-first", "compatibility-first"])
async def test_pinned_and_compatibility_observers_each_decode_with_their_own_generation(
    pinned_first: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    handles: dict[str, Any] = {}

    async def capture(name: str, _lifecycle: Any, _open: Any, _registration: Any, handle: Any) -> None:
        handles[name] = handle
        await asyncio.Future()

    monkeypatch.setattr("cratis_chronicle.reactors.keep_observing", capture)
    monkeypatch.setattr("cratis_chronicle.reducers.keep_observing", capture)
    received: list[object] = []

    @reducer(_Loans, id="pinned-loans", generation_delivery=EventGenerationDelivery.PINNED)
    class PinnedLoans:
        def loaned(self, event: _BookLoanedV1, loans: _Loans | None) -> _Loans:
            received.append(event)
            return _Loans([*(loans.titles if loans else []), event.title])

    @reactor(id="current-loans")
    class CurrentLoans:
        def loaned(self, event: _BookLoanedV2) -> None:
            received.append(event)

    connection = Mock(spec=ChronicleConnection, lifecycle=ConnectionLifecycle())
    event_types = EventTypes(connection, "store")
    reducers = Reducers(connection, event_types, Mock(spec=ReadModels, register=AsyncMock()), "store", "ns")
    reactors = Reactors(connection, event_types, "store", "ns")
    registrations = [reducers.register(PinnedLoans()), reactors.register(CurrentLoans())]
    for registration in registrations if pinned_first else reversed(registrations):
        await registration
    await asyncio.sleep(0)

    try:
        assert event_types.type_for("book-loaned") is _BookLoanedV2

        def appended(contract: Any, generation: int, content: str) -> Any:
            return contract.AppendedEvent(
                Context=contract.EventContext(
                    EventType=contract.EventType(Id="book-loaned", Generation=generation), SequenceNumber=1
                ),
                Content=content,
            )

        reduced = await handles["pinned-loans"](
            observation_reducers_pb2.ReduceOperationMessage(
                Partition="book", Events=[appended(observation_reducers_pb2, 1, '{"title": "Dune"}')]
            )
        )
        reacted = await handles["current-loans"](
            observation_reactors_pb2.EventsToObserve(
                Partition="book",
                Events=[appended(observation_reactors_pb2, 2, '{"title": "Dune", "borrower": "Ann"}')],
            )
        )

        assert reduced.Content.Value1.State == observation_reducers_pb2.Success
        assert reacted.Content.Value1.State == observation_reactors_pb2.Success
        assert received == [_BookLoanedV1("Dune"), _BookLoanedV2("Dune", "Ann")]
    finally:
        await reducers.stop()
        await reactors.stop()


async def test_event_log_reads_decode_an_event_type_known_only_through_a_pinned_observer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def idle(*_: Any) -> None:
        await asyncio.Future()

    monkeypatch.setattr("cratis_chronicle.reactors.keep_observing", idle)

    @reactor(id="pinned-loans-only", generation_delivery=EventGenerationDelivery.PINNED)
    class PinnedLoans:
        def loaned(self, event: _BookLoanedV1) -> None:
            pass

    connection = Mock(spec=ChronicleConnection, lifecycle=ConnectionLifecycle())
    connection.stub.return_value = Mock(
        FromSequenceNumber=AsyncMock(
            return_value=sequences_pb2.QueryResult_IEnumerable_AppendedEventResponse(
                IsAuthorized=True,
                Data=[
                    sequences_pb2.AppendedEventResponse(
                        Context=sequences_pb2.EventContext(
                            EventType=sequences_pb2.EventType(Id="book-loaned", Generation=1)
                        ),
                        Content='{"title": "Dune"}',
                    )
                ],
            )
        )
    )
    event_types = EventTypes(connection, "store")
    reactors = Reactors(connection, event_types, "store", "ns")
    await reactors.register(PinnedLoans())

    try:
        events = await EventSequence(connection, event_types, "store", "ns").get_from()
        assert [event.content for event in events] == [_BookLoanedV1("Dune")]
    finally:
        await reactors.stop()


@pytest.mark.parametrize(
    "contract", [observation_reactors_pb2, observation_reducers_pb2, observation_multiplexed_pb2, captures_pb2]
)
@pytest.mark.parametrize(("appended", "expected"), [(4, 4), (0, None)])
def test_event_context_preserves_the_original_generation(contract: Any, appended: int, expected: int | None) -> None:
    context = event_context_from_contract(
        contract.EventContext(EventType=contract.EventType(Generation=2), AppendedGeneration=appended)
    )

    assert context.appended_generation == expected
    assert context.event_type.generation == 2


@pytest.mark.parametrize(
    "contract",
    [sequences_pb2, observation_reactors_pb2, observation_reducers_pb2, observation_multiplexed_pb2, captures_pb2],
)
@pytest.mark.parametrize(("event_source", "expected"), [("Account", "Account"), ("", None)])
def test_event_context_preserves_the_registered_source(contract: Any, event_source: str, expected: str | None) -> None:
    context = event_context_from_contract(contract.EventContext(EventSource=event_source))

    assert context.event_source == expected


def test_event_context_without_an_appended_generation_reports_it_as_unknown() -> None:
    assert event_context_from_contract(sequences_pb2.EventContext()).appended_generation is None


def test_projection_registration_is_a_single_unary_call_without_a_registrant() -> None:
    channel = _RecordingChannel()
    projections_pb2_grpc.ProjectionsStub(channel)  # type: ignore[no-untyped-call]
    request = projections_pb2.RegisterRequest(EventStore="store")
    assert "/Cratis.Chronicle.Contracts.Projections.Projections/Register" in channel.unary
    assert request.Registrant == ""


@event_type
@dataclass
class ItemShipped:
    count: int


@dataclass
class Shipment:
    count: int


@tag("shipping", "notifications")
@reactor
class ShipmentNotifications:
    def shipped(self, event: ItemShipped) -> None:
        pass


@reducer(Shipment)
@tag("shipping", "read-side")
class ShipmentSummary:
    def shipped(self, event: ItemShipped, current: Shipment | None) -> Shipment:
        return Shipment(event.count)


@pytest.mark.parametrize(
    ("observer", "expected_tags"),
    [(ShipmentNotifications(), ["shipping", "notifications"]), (ShipmentSummary(), ["shipping", "read-side"])],
)
async def test_observer_registration_sends_class_tags(
    monkeypatch: pytest.MonkeyPatch, observer: object, expected_tags: list[str]
) -> None:
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    connection.lifecycle.mark_connected("connection")
    recorded: asyncio.Queue[observation_reactors_pb2.ReactorMessage | observation_reducers_pb2.ReducerMessage] = (
        asyncio.Queue()
    )

    class ObservationCall:
        def __init__(self, requests: AsyncIterator[Any]) -> None:
            self._requests = requests

        async def __aiter__(self) -> AsyncIterator[Any]:
            recorded.put_nowait(await anext(self._requests))
            await asyncio.Event().wait()
            yield  # pragma: no cover - observing stops once the registration has been recorded

        def cancel(self) -> None:
            pass

    monkeypatch.setattr(
        connection, "stub", lambda _: SimpleNamespace(Observe=ObservationCall, RegisterMany=AsyncMock())
    )
    event_types = EventTypes(connection, "store")
    observers: Reactors | Reducers
    if isinstance(observer, ShipmentNotifications):
        observers = Reactors(connection, event_types, "store", "testing")
    else:
        observers = Reducers(connection, event_types, ReadModels(connection, "store", "testing"), "store", "testing")

    try:
        await observers.register(observer)
        registration = await asyncio.wait_for(recorded.get(), 5)
        if isinstance(registration, observation_reactors_pb2.ReactorMessage):
            definition = registration.Content.Value0.Reactor
        else:
            definition = registration.Content.Value0.Reducer
        assert list(definition.Tags) == expected_tags
    finally:
        await observers.stop()


def test_event_context_keeps_the_released_positional_order() -> None:
    context = EventContext(
        EventType("id", 1), "source", 1, None, "", "", "", "", "", None, (), None, (), "", EventObservationState.NONE, 2
    )

    assert context.appended_generation == 2
    assert context.named_tags == ()

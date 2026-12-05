# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""Pins the per-observer observation and projection registration contracts the client falls back to."""

import asyncio
from collections.abc import AsyncIterator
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

from cratis_chronicle import EventGenerationDelivery, event_type, reactor, reducer
from cratis_chronicle.connection import ChronicleConnection, ConnectionLifecycle
from cratis_chronicle.event_sequences import event_context_from_contract
from cratis_chronicle.event_types import EventTypes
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


def test_event_context_without_an_appended_generation_reports_it_as_unknown() -> None:
    assert event_context_from_contract(sequences_pb2.EventContext()).appended_generation is None


def test_projection_registration_is_a_single_unary_call_without_a_registrant() -> None:
    channel = _RecordingChannel()
    projections_pb2_grpc.ProjectionsStub(channel)  # type: ignore[no-untyped-call]
    request = projections_pb2.RegisterRequest(EventStore="store")
    assert "/Cratis.Chronicle.Contracts.Projections.Projections/Register" in channel.unary
    assert request.Registrant == ""

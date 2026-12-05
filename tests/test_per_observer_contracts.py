# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.
"""Pins the per-observer observation and projection registration contracts the client falls back to."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from cratis_chronicle_contracts import (
    observation_reactors_pb2,
    observation_reactors_pb2_grpc,
    observation_reducers_pb2,
    observation_reducers_pb2_grpc,
    projections_pb2,
    projections_pb2_grpc,
)

from cratis_chronicle import event_type, parse_connection_string, reactor, reducer, tag
from cratis_chronicle.connection import ChronicleConnection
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

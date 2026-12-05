# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from cratis_chronicle_contracts import observation_reducers_pb2, readmodels_pb2, sequences_pb2

from cratis_chronicle import (
    ChronicleCommandError,
    EventContext,
    EventGenerationDelivery,
    EventStore,
    event_type,
    parse_connection_string,
    read_model,
    reducer,
)
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.errors import InvalidArtifactError


@event_type(id="stock-counted")
@dataclass
class StockCounted:
    count: int


@event_type(id="stock-cleared")
@dataclass
class StockCleared:
    pass


@read_model(id="stock", passive=True)
@dataclass
class Stock:
    unit_count: int = 0


@reducer(Stock, event_sequence="incoming")
class StockReducer:
    async def counted(self, event: StockCounted, current: Stock | None, context: EventContext) -> Stock:
        return Stock((current.unit_count if current else 0) + event.count * context.sequence_number)

    def cleared(self, event: StockCleared) -> None:
        return None


@pytest.fixture
async def session(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[tuple[EventStore, SimpleNamespace]]:
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    connection.lifecycle.mark_connected("connection")
    registration: asyncio.Future[observation_reducers_pb2.ReducerMessage] = asyncio.Future()

    class Observe:
        def __init__(self, requests: AsyncIterator[observation_reducers_pb2.ReducerMessage]) -> None:
            self._requests = requests

        async def __aiter__(self) -> AsyncIterator[observation_reducers_pb2.ReduceOperationMessage]:
            registration.set_result(await anext(self._requests))
            await asyncio.Event().wait()
            yield  # pragma: no cover - released only when the test stops observation

        def cancel(self) -> None:
            pass

    stub = SimpleNamespace(
        Observe=Observe,
        registration=registration,
        RegisterMany=AsyncMock(),
        GetInstanceByKey=AsyncMock(),
        ForEventSourceIdAndEventTypes=AsyncMock(),
    )
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    store = EventStore(connection, "warehouse", "testing")
    try:
        yield store, stub
    finally:
        await store.stop()


@pytest.mark.parametrize(
    ("passive", "options", "is_active", "sink_type"),
    [
        (False, {}, True, "MongoDB"),
        (False, {"active": False}, False, "MongoDB"),
        (True, {}, False, "None"),
        (True, {"active": False}, False, "None"),
    ],
    ids=["active-by-default", "inactive-reducer", "passive-model", "passive-model-with-inactive-reducer"],
)
async def test_reducer_and_read_model_registration(
    session: tuple[EventStore, SimpleNamespace],
    passive: bool,
    options: dict[str, bool],
    is_active: bool,
    sink_type: str,
) -> None:
    store, stub = session

    @read_model(passive=passive)
    @dataclass
    class Model:
        count: int = 0

    @reducer(Model, id="stock-reducer", **options)
    class Reducer:
        def counted(self, event: StockCounted) -> Model:
            return Model(event.count)

    await store.reducers.register(Reducer())
    request = await asyncio.wait_for(stub.registration, 2)

    registration = request.Content.Value0
    (registered_model,) = stub.RegisterMany.call_args.args[0].ReadModels
    assert registration.EventStore == "warehouse"
    assert registration.Namespace == "testing"
    assert registration.Reducer.IsActive is is_active
    assert registration.Reducer.ReadModel == registered_model.Type.Identifier
    assert registered_model.Sink.TypeId == sink_type
    assert registered_model.Sink.HasField("ConfigurationId") is not passive
    assert registered_model.ObserverType == readmodels_pb2.Reducer
    assert registered_model.ObserverIdentifier == "stock-reducer"
    if not passive:
        stub.GetInstanceByKey.return_value = SimpleNamespace(ReadModel='{"count":2}')
        assert await store.read_models.get_instance_by_key(Model, "item-1") == Model(2)
        stub.ForEventSourceIdAndEventTypes.assert_not_awaited()


def _events(*events: tuple[str, int, dict[str, int]]) -> sequences_pb2.QueryResult_IEnumerable_AppendedEventResponse:
    result = sequences_pb2.QueryResult_IEnumerable_AppendedEventResponse(IsAuthorized=True)
    for event_type_id, sequence_number, content in events:
        appended = result.Data.add(Content=json.dumps(content))
        appended.Context.EventType.Id = event_type_id
        appended.Context.SequenceNumber = sequence_number
        appended.Context.EventSourceId = "item-1"
    return result


@pytest.mark.parametrize(
    ("events", "expected"),
    [
        (
            [
                ("stock-counted", 4, {"count": 3}),
                ("stock-cleared", 2, {}),
                ("stock-counted", 1, {"count": 8}),
                ("stock-counted", 3, {"count": 2}),
            ],
            Stock(18),
        ),
        ([("stock-cleared", 2, {}), ("stock-counted", 1, {"count": 8})], None),
        ([], None),
    ],
    ids=["replay-in-order", "removed", "absent"],
)
async def test_passive_read_replays_events_for_the_key(
    session: tuple[EventStore, SimpleNamespace], events: list[tuple[str, int, dict[str, int]]], expected: Stock | None
) -> None:
    store, stub = session
    await store.reducers.register(StockReducer())
    stub.ForEventSourceIdAndEventTypes.return_value = _events(*events)

    assert await store.read_models.get_instance_by_key(Stock, "item-1") == expected

    stub.ForEventSourceIdAndEventTypes.assert_awaited_once_with(
        sequences_pb2.ForEventSourceIdAndEventTypesRequest(
            EventStore="warehouse",
            Namespace="testing",
            EventSequenceId="incoming",
            EventSourceId="item-1",
            EventTypeIds="stock-cleared,stock-counted",
        )
    )
    stub.GetInstanceByKey.assert_not_awaited()


async def test_passive_read_does_not_turn_a_denied_event_read_into_missing_state(
    session: tuple[EventStore, SimpleNamespace],
) -> None:
    store, stub = session
    await store.reducers.register(StockReducer())
    stub.ForEventSourceIdAndEventTypes.return_value = sequences_pb2.QueryResult_IEnumerable_AppendedEventResponse()

    with pytest.raises(ChronicleCommandError):
        await store.read_models.get_instance_by_key(Stock, "item-1")
    stub.GetInstanceByKey.assert_not_awaited()


async def test_passive_reducer_rejects_pinned_generation_delivery(session: tuple[EventStore, SimpleNamespace]) -> None:
    store, stub = session

    @reducer(Stock, generation_delivery=EventGenerationDelivery.PINNED)
    class PinnedStockReducer(StockReducer):
        pass

    with pytest.raises(InvalidArtifactError):
        await store.reducers.register(PinnedStockReducer())
    stub.RegisterMany.assert_not_awaited()

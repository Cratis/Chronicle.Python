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
    ProjectionBuilder,
    event_type,
    parse_connection_string,
    projection,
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
        Register=AsyncMock(),
        RegisterMany=AsyncMock(),
        GetInstanceByKey=AsyncMock(),
        GetInstances=AsyncMock(),
        GetAllInstances=AsyncMock(),
        AllSnapshotsForReadModel=AsyncMock(),
        ObserveInstances=AsyncMock(),
        Watch=AsyncMock(),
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


@pytest.mark.parametrize(
    ("operation", "args", "options", "rpc"),
    [
        ("get_instances", (), {}, "GetInstances"),
        ("get_instances", (), {"take": 0}, "GetInstances"),
        ("get_all_instances", (), {}, "GetAllInstances"),
        ("get_snapshots_by_key", ("item-1",), {}, "AllSnapshotsForReadModel"),
    ],
)
async def test_passive_model_rejects_listing_and_snapshots_without_an_rpc(
    session: tuple[EventStore, SimpleNamespace],
    operation: str,
    args: tuple[str, ...],
    options: dict[str, int],
    rpc: str,
) -> None:
    store, stub = session
    await store.reducers.register(StockReducer())

    with pytest.raises(InvalidArtifactError):
        await getattr(store.read_models, operation)(Stock, *args, **options)

    getattr(stub, rpc).assert_not_awaited()


async def test_projection_for_a_passive_model_is_not_registered(session: tuple[EventStore, SimpleNamespace]) -> None:
    store, stub = session

    @projection(Stock)
    class StockProjection:
        def define(self, builder: ProjectionBuilder) -> None:
            builder.from_(StockCounted).set("unit_count", from_="count")

    with pytest.raises(InvalidArtifactError):
        await store.projections.register(StockProjection())

    stub.RegisterMany.assert_not_awaited()
    stub.Register.assert_not_awaited()


@pytest.mark.parametrize(("operation", "rpc"), [("observe", "ObserveInstances"), ("watch", "Watch")])
async def test_passive_model_rejects_live_streams_without_an_rpc(
    session: tuple[EventStore, SimpleNamespace], operation: str, rpc: str
) -> None:
    store, stub = session
    await store.reducers.register(StockReducer())

    with pytest.raises(InvalidArtifactError):
        async with getattr(store.read_models, operation)(Stock):
            pass

    getattr(stub, rpc).assert_not_called()


@pytest.mark.parametrize("after_stop", [False, True], ids=["never-registered", "stopped"])
async def test_passive_model_requires_a_registered_reducer(
    session: tuple[EventStore, SimpleNamespace], after_stop: bool
) -> None:
    store, stub = session
    if after_stop:
        await store.reducers.register(StockReducer())
        await asyncio.wait_for(stub.registration, 2)
        await store.stop()

    with pytest.raises(InvalidArtifactError):
        await store.read_models.get_instance_by_key(Stock, "item-1")

    stub.GetInstanceByKey.assert_not_awaited()
    stub.ForEventSourceIdAndEventTypes.assert_not_awaited()


@pytest.mark.parametrize("parallel", [False, True], ids=["sequential", "concurrent"])
async def test_second_passive_reducer_cannot_replace_the_first(
    session: tuple[EventStore, SimpleNamespace], parallel: bool
) -> None:
    store, stub = session

    @reducer(Stock)
    class AnotherStockReducer(StockReducer):
        async def counted(self, event: StockCounted, current: Stock | None, context: EventContext) -> Stock:
            return Stock(99)

    async def register_first() -> None:
        await store.reducers.register(StockReducer())

    async def register_second() -> None:
        with pytest.raises(InvalidArtifactError):
            await store.reducers.register(AnotherStockReducer())

    if parallel:
        first_on_wire = asyncio.Event()
        release_first = asyncio.Event()

        async def wait_for_second(*_: object, **__: object) -> None:
            first_on_wire.set()
            await release_first.wait()

        stub.RegisterMany.side_effect = wait_for_second

        async def contend() -> None:
            await first_on_wire.wait()
            release_first.set()
            await register_second()

        await asyncio.wait_for(asyncio.gather(register_first(), contend()), 2)
    else:
        await register_first()
        await register_first()
        await register_second()

    stub.RegisterMany.assert_awaited_once()
    stub.ForEventSourceIdAndEventTypes.return_value = _events(("stock-counted", 1, {"count": 3}))
    assert await store.read_models.get_instance_by_key(Stock, "item-1") == Stock(3)

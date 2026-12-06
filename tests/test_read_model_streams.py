# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import grpc
import pytest
from cratis_chronicle_contracts import readmodels_pb2 as contracts

from cratis_chronicle import (
    ChronicleConnectionError,
    EventStore,
    ReadModelChangeset,
    ReadModelChangeType,
    event_type,
    parse_connection_string,
    read_model,
    reducer,
)
from cratis_chronicle._wire import to_bcl_guid
from cratis_chronicle.connection import ChronicleConnection


@read_model(id="inventory-stock")
@dataclass
class Stock:
    unit_count: int


@event_type(id="inventory-counted")
@dataclass
class StockCounted:
    count: int


@reducer(Stock, event_sequence="inventory")
class StockReducer:
    def counted(self, event: StockCounted) -> Stock:
        return Stock(event.count)


class Stream:
    def __init__(self, *frames: object, block: bool = False) -> None:
        self._frames = frames
        self._block = block
        self.waiting = asyncio.Event()
        self._cancelled = asyncio.Event()

    async def __aiter__(self) -> AsyncIterator[object]:
        for frame in self._frames:
            if isinstance(frame, Exception):
                raise frame
            yield frame
        if self._block:
            self.waiting.set()
            await self._cancelled.wait()
            raise asyncio.CancelledError

    def cancel(self) -> None:
        self._cancelled.set()


@pytest.fixture
async def session(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[tuple[EventStore, Mock]]:
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    stub = Mock(RegisterMany=AsyncMock())
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    store = EventStore(connection, "warehouse", "testing")
    try:
        yield store, stub
    finally:
        await store.stop()


@pytest.mark.parametrize(
    ("occurrence", "minimum", "expected"),
    [("", 0, [[Stock(1), Stock(3)], []]), ("inventory-view", 2, [[Stock(3)], []])],
)
async def test_observe_emits_typed_collections(
    session: tuple[EventStore, Mock], occurrence: str, minimum: int, expected: list[list[Stock]]
) -> None:
    store, stub = session
    stub.ObserveInstances.return_value = Stream(
        contracts.ObserveInstancesResponse(Instances=['{"unitCount":1}', '{"unitCount":3}']),
        contracts.ObserveInstancesResponse(),
    )

    async with store.read_models.observe(
        Stock, occurrence=occurrence, filter=(lambda stock: stock.unit_count >= minimum) if minimum else None
    ) as collections:
        assert [collection async for collection in collections] == expected

    request = stub.ObserveInstances.call_args.args[0]
    assert (request.EventStore, request.Namespace, request.ReadModel, request.Occurrence) == (
        "warehouse",
        "testing",
        "inventory-stock",
        occurrence,
    )


@pytest.mark.parametrize(
    ("kernel_type", "change_type", "is_reducer", "sequence_override", "expected_sequence", "instance"),
    [
        (contracts.Added, ReadModelChangeType.ADDED, False, None, "event-log", Stock(4)),
        (contracts.Modified, ReadModelChangeType.MODIFIED, False, "imported", "imported", Stock(4)),
        (contracts.Removed, ReadModelChangeType.REMOVED, False, None, "event-log", Stock(4)),
        (contracts.Removed, ReadModelChangeType.REMOVED, True, None, "inventory", None),
    ],
)
async def test_watch_emits_typed_changes_and_event_metadata(
    session: tuple[EventStore, Mock],
    kernel_type: contracts.ReadModelChangeType,
    change_type: ReadModelChangeType,
    is_reducer: bool,
    sequence_override: str | None,
    expected_sequence: str,
    instance: Stock | None,
) -> None:
    store, stub = session
    if is_reducer:
        await store.reducers.register(StockReducer())
    correlation_id = UUID("00000000-0000-0000-0000-000000000042")
    frame = contracts.ReadModelChangeset(
        Namespace="testing",
        ModelKey="shelf-1",
        ReadModel="{}" if is_reducer else '{"unitCount":4}',
        Removed=change_type == ReadModelChangeType.REMOVED,
        ChangeType=kernel_type,
        EventSequenceNumber=12,
        Occurred=contracts.SerializableDateTimeOffset(Value="2026-01-02T03:04:00Z"),
        CorrelationId=to_bcl_guid(correlation_id),
    )
    ready = contracts.ReadModelChangeset(Subscribed=True)
    stub.Watch.return_value = Stream(frame, ready, ready, frame)

    async with store.read_models.watch(Stock, event_sequence_id=sequence_override) as changes:
        change = ReadModelChangeset(
            "testing",
            "shelf-1",
            instance,
            frame.Removed,
            change_type,
            12,
            datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc),
            correlation_id,
        )
        assert [update async for update in changes] == [change, change]

    stub.Watch.assert_called_once_with(
        contracts.WatchRequest(
            EventStore="warehouse",
            Namespace="testing",
            ReadModelIdentifier="inventory-stock",
            EventSequenceId=expected_sequence,
        )
    )


async def test_watch_fails_if_the_stream_ends_without_confirming_subscription(session: tuple[EventStore, Mock]) -> None:
    store, stub = session
    stub.Watch.return_value = Stream()

    with pytest.raises(ChronicleConnectionError):
        async with store.read_models.watch(Stock):
            pytest.fail("The kernel did not confirm the subscription")


@pytest.mark.parametrize("method", ["observe", "watch"])
async def test_read_model_stream_surfaces_rpc_failure(session: tuple[EventStore, Mock], method: str) -> None:
    store, stub = session
    error = grpc.aio.AioRpcError(grpc.StatusCode.UNAVAILABLE, grpc.aio.Metadata(), grpc.aio.Metadata())
    stub.ObserveInstances.return_value = Stream(error)
    stub.Watch.return_value = Stream(contracts.ReadModelChangeset(Subscribed=True), error)

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        async with getattr(store.read_models, method)(Stock) as updates:
            await anext(updates)

    assert raised.value.code() == grpc.StatusCode.UNAVAILABLE


@pytest.mark.parametrize("method", ["observe", "watch", "watch-before-ready"])
async def test_store_stop_cancels_a_blocked_read_model_stream(session: tuple[EventStore, Mock], method: str) -> None:
    store, stub = session
    frames = [contracts.ReadModelChangeset(Subscribed=True)] if method == "watch" else []
    stream = Stream(*frames, block=True)
    stub.ObserveInstances.return_value = stream
    stub.Watch.return_value = stream
    subscribe = store.read_models.observe if method == "observe" else store.read_models.watch

    async def next_update() -> object:
        async with subscribe(Stock) as updates:
            return await anext(updates)

    task = asyncio.create_task(next_update())
    await asyncio.wait_for(stream.waiting.wait(), timeout=2)
    await store.stop()

    done, _ = await asyncio.wait({task}, timeout=2)
    if not done:
        task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task in done


@pytest.mark.parametrize("method", ["observe", "watch"])
async def test_stream_stops_on_context_exit(session: tuple[EventStore, Mock], method: str) -> None:
    store, stub = session
    subscribe = getattr(store.read_models, method)
    stub.ObserveInstances.return_value = Stream(contracts.ObserveInstancesResponse(), block=True)
    stub.Watch.return_value = Stream(
        contracts.ReadModelChangeset(Subscribed=True),
        contracts.ReadModelChangeset(ReadModel='{"unitCount":4}'),
        block=True,
    )

    async with subscribe(Stock) as updates:
        await anext(updates)

    with pytest.raises(StopAsyncIteration):
        await anext(updates)

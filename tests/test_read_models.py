# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import asyncio
import json
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import grpc
import pytest
from cratis_chronicle_contracts import (
    readmodelexplorer_pb2,
    readmodelexplorer_pb2_grpc,
    readmodels_pb2,
    readmodels_pb2_grpc,
)

from cratis_chronicle import ChronicleCommandError, EventStore, ReadModelSnapshot, event_type, parse_connection_string
from cratis_chronicle._wire import to_bcl_guid
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.read_models import read_model


@read_model(id="inventory-stock")
@dataclass
class Stock:
    unit_count: int


@event_type(id="stock-adjusted")
@dataclass
class StockAdjusted:
    unit_count: int


@pytest.fixture
def reads() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def materialized() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def explorer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def connection() -> ChronicleConnection:
    return ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))


@pytest.fixture
def store(
    monkeypatch: pytest.MonkeyPatch,
    connection: ChronicleConnection,
    reads: AsyncMock,
    materialized: AsyncMock,
    explorer: AsyncMock,
) -> EventStore:
    stubs = {
        readmodels_pb2_grpc.ReadModelsStub: SimpleNamespace(GetAllInstances=reads),
        readmodels_pb2_grpc.MaterializedReadModelsStub: SimpleNamespace(GetInstances=materialized),
        readmodelexplorer_pb2_grpc.ReadModelExplorerStub: SimpleNamespace(AllSnapshotsForReadModel=explorer),
    }
    monkeypatch.setattr(connection, "stub", stubs.__getitem__)
    store = EventStore(connection, "warehouse", "testing")
    store.event_types.remember([StockAdjusted])
    return store


@pytest.fixture
def retry_sleep(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    sleep = AsyncMock()
    monkeypatch.setattr("cratis_chronicle._read_retry.sleep", sleep)
    monkeypatch.setattr("cratis_chronicle._read_retry.uniform", lambda _lower, upper: upper)
    return sleep


def _rpc_error(code: grpc.StatusCode, retry_after: str | None = None) -> grpc.aio.AioRpcError:
    metadata = grpc.aio.Metadata() if retry_after is None else grpc.aio.Metadata(("retry-after", retry_after))
    return grpc.aio.AioRpcError(code, grpc.aio.Metadata(), metadata)


@pytest.mark.parametrize("paged", [False, True], ids=["all-instances", "materialized-page"])
async def test_list_read_retries_after_the_server_delay(
    store: EventStore, reads: AsyncMock, materialized: AsyncMock, retry_sleep: AsyncMock, paged: bool
) -> None:
    rpc = materialized if paged else reads
    read = store.read_models.get_instances if paged else store.read_models.get_all_instances
    response = readmodels_pb2.GetInstancesResponse if paged else readmodels_pb2.GetAllInstancesResponse
    rpc.side_effect = [_rpc_error(grpc.StatusCode.UNAVAILABLE, "2"), response(Instances=['{"unitCount":4}'])]

    assert await read(Stock) == [Stock(4)]
    assert rpc.await_count == 2
    retry_sleep.assert_awaited_once_with(2.4)


async def test_read_returns_the_last_unavailable_after_five_attempts(
    store: EventStore, reads: AsyncMock, retry_sleep: AsyncMock
) -> None:
    errors = [_rpc_error(grpc.StatusCode.UNAVAILABLE) for _ in range(5)]
    reads.side_effect = errors

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        await store.read_models.get_all_instances(Stock)

    assert raised.value is errors[-1]
    assert reads.await_count == 5
    assert [call.args[0] for call in retry_sleep.await_args_list] == pytest.approx([1.2, 1.8, 2.7, 4.05])


async def test_read_does_not_shorten_a_delay_that_exceeds_the_remaining_wait_budget(
    store: EventStore, reads: AsyncMock, retry_sleep: AsyncMock
) -> None:
    last_error = _rpc_error(grpc.StatusCode.UNAVAILABLE, "6")
    reads.side_effect = [_rpc_error(grpc.StatusCode.UNAVAILABLE, "4"), last_error]

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        await store.read_models.get_all_instances(Stock)

    assert raised.value is last_error
    assert reads.await_count == 2
    retry_sleep.assert_awaited_once_with(4.8)


async def test_read_caps_the_jitter_when_the_server_delay_nearly_fills_the_wait_budget(
    store: EventStore, reads: AsyncMock, retry_sleep: AsyncMock
) -> None:
    reads.side_effect = [
        _rpc_error(grpc.StatusCode.UNAVAILABLE, "9"),
        readmodels_pb2.GetAllInstancesResponse(Instances=['{"unitCount":4}']),
    ]

    assert await store.read_models.get_all_instances(Stock) == [Stock(4)]
    retry_sleep.assert_awaited_once_with(10.0)


async def test_read_does_not_retry_after_the_connection_closes_during_the_wait(
    store: EventStore, connection: ChronicleConnection, reads: AsyncMock, retry_sleep: AsyncMock
) -> None:
    connection._channel = AsyncMock()
    error = _rpc_error(grpc.StatusCode.UNAVAILABLE)
    reads.side_effect = error

    async def close(_delay: float) -> None:
        await connection.close()

    retry_sleep.side_effect = close

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        await store.read_models.get_all_instances(Stock)

    assert raised.value is error
    reads.assert_awaited_once()


async def test_read_cancellation_ends_the_wait_without_retrying(
    store: EventStore, reads: AsyncMock, retry_sleep: AsyncMock
) -> None:
    waiting = asyncio.Event()
    pause: asyncio.Future[None] = asyncio.get_running_loop().create_future()

    async def block_wait(_delay: float) -> None:
        waiting.set()
        await pause

    retry_sleep.side_effect = block_wait
    reads.side_effect = _rpc_error(grpc.StatusCode.UNAVAILABLE)
    read = asyncio.create_task(store.read_models.get_all_instances(Stock))
    try:
        await asyncio.wait_for(waiting.wait(), timeout=5)
        read.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(read, timeout=5)
    finally:
        if not read.done():
            read.cancel()
            with suppress(asyncio.CancelledError):
                await read

    assert pause.cancelled()
    reads.assert_awaited_once()


async def test_read_does_not_retry_a_different_grpc_status(
    store: EventStore, reads: AsyncMock, retry_sleep: AsyncMock
) -> None:
    error = _rpc_error(grpc.StatusCode.PERMISSION_DENIED, "1")
    reads.side_effect = error

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        await store.read_models.get_all_instances(Stock)

    assert raised.value is error
    reads.assert_awaited_once()
    retry_sleep.assert_not_awaited()


@pytest.mark.parametrize("trailer", ["invalid", "-1", "1.5", "nan", "inf"])
async def test_read_uses_backoff_for_an_invalid_retry_after(
    store: EventStore, reads: AsyncMock, retry_sleep: AsyncMock, trailer: str
) -> None:
    reads.side_effect = [
        _rpc_error(grpc.StatusCode.UNAVAILABLE, trailer),
        readmodels_pb2.GetAllInstancesResponse(Instances=['{"unitCount":4}']),
    ]

    assert await store.read_models.get_all_instances(Stock) == [Stock(4)]
    retry_sleep.assert_awaited_once_with(1.2)


@pytest.mark.parametrize(
    ("options", "sequence", "event_count", "counts"),
    [({}, "event-log", 2**64 - 1, [4, 2]), ({"event_sequence_id": "incoming", "event_count": 0}, "incoming", 0, [])],
)
async def test_get_all_instances_maps_state_and_selects_replay_bounds(
    store: EventStore, reads: AsyncMock, options: dict, sequence: str, event_count: int, counts: list[int]
) -> None:
    reads.return_value = readmodels_pb2.GetAllInstancesResponse(
        Instances=[json.dumps({"unitCount": count}) for count in counts],
    )

    assert await store.read_models.get_all_instances(Stock, **options) == [Stock(count) for count in counts]
    reads.assert_awaited_once_with(
        readmodels_pb2.GetAllInstancesRequest(
            EventStore="warehouse",
            Namespace="testing",
            ReadModelIdentifier="inventory-stock",
            EventSequenceId=sequence,
            EventCount=event_count,
        )
    )


@pytest.mark.parametrize(
    ("options", "page", "page_size", "counts"),
    [({}, 0, 50, list(range(8))), ({"skip": 4, "take": 2}, 2, 2, [4, 5]), ({"skip": 3, "take": 2}, 0, 5, [3, 4])],
)
async def test_get_instances_returns_the_requested_materialized_window(
    store: EventStore, materialized: AsyncMock, options: dict[str, int], page: int, page_size: int, counts: list[int]
) -> None:
    def read_page(request: readmodels_pb2.GetInstancesRequest) -> readmodels_pb2.GetInstancesResponse:
        offset = request.Page * request.PageSize
        return readmodels_pb2.GetInstancesResponse(
            Instances=[json.dumps({"unitCount": count}) for count in range(8)[offset : offset + request.PageSize]],
            TotalCount=8,
            Page=request.Page,
            PageSize=request.PageSize,
        )

    materialized.side_effect = read_page

    assert await store.read_models.get_instances(Stock, **options) == [Stock(count) for count in counts]
    materialized.assert_awaited_once_with(
        readmodels_pb2.GetInstancesRequest(
            EventStore="warehouse", Namespace="testing", ReadModel="inventory-stock", Page=page, PageSize=page_size
        )
    )


@pytest.mark.parametrize("take", [0, -1])
async def test_get_instances_does_not_fetch_an_empty_window(
    store: EventStore, materialized: AsyncMock, take: int
) -> None:
    assert await store.read_models.get_instances(Stock, take=take) == []
    materialized.assert_not_awaited()


async def test_get_snapshots_keeps_correlation_groups_and_decodes_their_events(
    store: EventStore, explorer: AsyncMock
) -> None:
    timestamps = ["2025-01-02T03:04:05.1234567+02:00", "2025-01-02T03:04:06Z"]
    occurred = [
        datetime(2025, 1, 2, 3, 4, 5, 123456, timezone(timedelta(hours=2))),
        datetime(2025, 1, 2, 3, 4, 6, tzinfo=timezone.utc),
    ]
    correlations = [UUID(int=1), UUID(int=2)]
    responses = []
    for i, (timestamp, correlation) in enumerate(zip(timestamps, correlations, strict=True)):
        event_type_id = "stock-adjusted" if i == 0 else "unknown-adjustment"
        responses.append(
            readmodelexplorer_pb2.ReadModelSnapshotResponse(
                Occurred=readmodelexplorer_pb2.SerializableDateTimeOffset(Value=timestamp),
                CorrelationId=to_bcl_guid(correlation),
                Instance=json.dumps({"unitCount": i + 1}),
                Events=[
                    readmodelexplorer_pb2.Event(
                        Content=json.dumps({"unitCount": i + 1}),
                        Context=readmodelexplorer_pb2.EventContext(
                            EventType=readmodelexplorer_pb2.EventType(Id=event_type_id, Generation=1),
                            SequenceNumber=i + 10,
                            EventSourceId="widget",
                            Occurred=readmodelexplorer_pb2.SerializableDateTimeOffset(Value=timestamp),
                            CorrelationId=to_bcl_guid(correlation),
                        ),
                    )
                ],
            )
        )
    explorer.return_value = readmodelexplorer_pb2.QueryResult_IEnumerable_ReadModelSnapshotResponse(
        IsAuthorized=True, Data=responses
    )

    snapshots = await store.read_models.get_snapshots_by_key(Stock, "widget")

    explorer.assert_awaited_once_with(
        readmodelexplorer_pb2.AllSnapshotsForReadModelRequest(
            EventStore="warehouse",
            Namespace="testing",
            ReadModel="inventory-stock",
            ReadModelKey="widget",
            EventSequenceId="event-log",
        )
    )
    assert all(isinstance(snapshot, ReadModelSnapshot) for snapshot in snapshots)
    assert [snapshot.instance for snapshot in snapshots] == [Stock(1), Stock(2)]
    assert [snapshot.correlation_id for snapshot in snapshots] == correlations
    assert [snapshot.occurred for snapshot in snapshots] == occurred
    (first,), (second,) = [snapshot.events for snapshot in snapshots]
    assert [first.content, second.content] == [StockAdjusted(1), {"unitCount": 2}]
    assert [first.context.sequence_number, second.context.sequence_number] == [10, 11]
    assert first.context.correlation_id == correlations[0]
    assert (first.context.event_store, first.context.namespace, first.context.event_source_id) == (
        "warehouse",
        "testing",
        "widget",
    )


async def test_get_snapshots_returns_no_history_for_an_absent_key(store: EventStore, explorer: AsyncMock) -> None:
    explorer.return_value = readmodelexplorer_pb2.QueryResult_IEnumerable_ReadModelSnapshotResponse(IsAuthorized=True)

    assert await store.read_models.get_snapshots_by_key(Stock, "missing", event_sequence_id="imports") == []
    assert explorer.await_args.args[0].EventSequenceId == "imports"


@pytest.mark.parametrize("authorized,messages", [(False, []), (True, ["Snapshot replay failed"])])
async def test_get_snapshots_does_not_hide_query_failures_as_empty_history(
    store: EventStore, explorer: AsyncMock, authorized: bool, messages: list[str]
) -> None:
    explorer.return_value = readmodelexplorer_pb2.QueryResult_IEnumerable_ReadModelSnapshotResponse(
        IsAuthorized=authorized, ExceptionMessages=messages
    )

    with pytest.raises(ChronicleCommandError):
        await store.read_models.get_snapshots_by_key(Stock, "widget")

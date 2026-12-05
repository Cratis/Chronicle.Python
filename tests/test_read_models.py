# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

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
def store(
    monkeypatch: pytest.MonkeyPatch, reads: AsyncMock, materialized: AsyncMock, explorer: AsyncMock
) -> EventStore:
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    stubs = {
        readmodels_pb2_grpc.ReadModelsStub: SimpleNamespace(GetAllInstances=reads),
        readmodels_pb2_grpc.MaterializedReadModelsStub: SimpleNamespace(GetInstances=materialized),
        readmodelexplorer_pb2_grpc.ReadModelExplorerStub: SimpleNamespace(AllSnapshotsForReadModel=explorer),
    }
    monkeypatch.setattr(connection, "stub", stubs.__getitem__)
    store = EventStore(connection, "warehouse", "testing")
    store.event_types.remember([StockAdjusted])
    return store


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

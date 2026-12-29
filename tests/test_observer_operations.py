# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import UUID

import grpc
import pytest
from cratis_chronicle_contracts import observation_pb2 as contracts
from cratis_chronicle_contracts import observation_pb2_grpc
from cratis_chronicle_contracts.protobuf_net import bcl_pb2
from google.protobuf.empty_pb2 import Empty

from cratis_chronicle import (
    EventSequenceNumber,
    EventStore,
    FailedPartition,
    FailedPartitionAttempt,
    FailureKind,
    FastForwardOutcome,
    FastForwardResult,
    ObserverRunningState,
    ObserverState,
    PartitionRetryOutcome,
    parse_connection_string,
)
from cratis_chronicle.connection import ChronicleConnection

_OBSERVER_ID = "stock-observer"
_SEQUENCE_ID = "reservations"
_PARTITION = "bin-42"
_JOB_ID = UUID("be2d6c53-2b2f-49eb-9c52-3cefef693474")
_SCOPE = {"EventStore": "warehouse", "Namespace": "testing", "ObserverId": _OBSERVER_ID}


@pytest.fixture
def store_with_rpc(monkeypatch):
    def make_store(rpc, response, stub_class=observation_pb2_grpc.ObserversStub):
        requests = []

        async def call(request):
            requests.append(request.SerializeToString())
            if isinstance(response, Exception):
                raise response
            return type(response).FromString(response.SerializeToString())

        stub = SimpleNamespace(**{rpc: call})
        connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
        monkeypatch.setattr(connection, "stub", {stub_class: stub}.__getitem__)
        return EventStore(connection, "warehouse", "testing"), requests

    return make_store


@pytest.mark.parametrize(
    ("wire_state", "running_state"),
    [(contracts.Active, ObserverRunningState.ACTIVE), (99, ObserverRunningState.UNKNOWN)],
)
@pytest.mark.parametrize("is_replayable", [True, False])
async def test_get_state_describes_observer_progress(store_with_rpc, wire_state, running_state, is_replayable) -> None:
    store, requests = store_with_rpc(
        "GetObserverInformation",
        contracts.ObserverInformation(
            Id=_OBSERVER_ID,
            RunningState=wire_state,
            IsSubscribed=True,
            NextEventSequenceNumber=42,
            LastHandledEventSequenceNumber=40,
            TailEventSequenceNumber=55,
            IsReplayable=is_replayable,
        ),
    )

    result = await store.observers.get_state(_OBSERVER_ID, event_sequence_id=_SEQUENCE_ID)

    assert result == ObserverState(_OBSERVER_ID, running_state, True, 42, 40, 55, is_replayable)
    (request,) = requests
    assert contracts.GetObserverInformationRequest.FromString(request) == contracts.GetObserverInformationRequest(
        **_SCOPE, EventSequenceId=_SEQUENCE_ID
    )


@pytest.mark.parametrize(
    ("wire_job_id", "job_id"),
    [(str(_JOB_ID), _JOB_ID), ("", None), (str(UUID(int=0)), None), ("not-a-uuid", None)],
)
async def test_replay_returns_the_job_id_if_set(store_with_rpc, wire_job_id, job_id) -> None:
    store, requests = store_with_rpc("Replay", contracts.ReplayResponse(JobId=wire_job_id))

    assert await store.observers.replay(_OBSERVER_ID) == job_id

    (request,) = requests
    assert contracts.Replay.FromString(request) == contracts.Replay(**_SCOPE)


async def test_replay_partition_targets_one_partition(store_with_rpc) -> None:
    store, requests = store_with_rpc("ReplayPartition", Empty())

    assert await store.observers.replay_partition(_OBSERVER_ID, _PARTITION, event_sequence_id=_SEQUENCE_ID) is None

    (request,) = requests
    assert contracts.ReplayPartition.FromString(request) == contracts.ReplayPartition(
        **_SCOPE, EventSequenceId=_SEQUENCE_ID, Partition=_PARTITION
    )


@pytest.mark.parametrize(
    ("wire_outcome", "outcome"),
    [
        (contracts.PARTITION_RECOVERY_OUTCOME_Accepted, PartitionRetryOutcome.ACCEPTED),
        (contracts.PartitionQuarantined, PartitionRetryOutcome.PARTITION_QUARANTINED),
        (contracts.PartitionNotFound, PartitionRetryOutcome.PARTITION_NOT_FOUND),
        (99, PartitionRetryOutcome.UNKNOWN),
    ],
)
async def test_retry_partition_returns_the_kernel_outcome(store_with_rpc, wire_outcome, outcome) -> None:
    store, requests = store_with_rpc("RetryPartition", contracts.RetryPartitionResponse(Outcome=wire_outcome))

    assert await store.observers.retry_partition(_OBSERVER_ID, _PARTITION, event_sequence_id=_SEQUENCE_ID) is outcome

    (request,) = requests
    assert contracts.RetryPartition.FromString(request) == contracts.RetryPartition(
        **_SCOPE, EventSequenceId=_SEQUENCE_ID, Partition=_PARTITION
    )


@pytest.mark.parametrize(
    ("wire_outcome", "outcome", "before", "after"),
    [
        (contracts.FastForwarded, FastForwardOutcome.FAST_FORWARDED, 41, 56),
        (contracts.ObserverReplaying, FastForwardOutcome.OBSERVER_REPLAYING, 41, 41),
        (
            contracts.FAST_FORWARD_OUTCOME_Accepted,
            FastForwardOutcome.ACCEPTED,
            EventSequenceNumber.UNAVAILABLE,
            EventSequenceNumber.UNAVAILABLE,
        ),
        (99, FastForwardOutcome.UNKNOWN, 41, 56),
    ],
)
async def test_fast_forward_returns_the_outcome_and_positions(store_with_rpc, wire_outcome, outcome, before, after):
    store, requests = store_with_rpc(
        "FastForward",
        contracts.FastForwardResponse(
            Outcome=wire_outcome, PreviousNextEventSequenceNumber=before, NextEventSequenceNumber=after
        ),
    )

    assert await store.observers.fast_forward(_OBSERVER_ID) == FastForwardResult(outcome, before, after)

    (request,) = requests
    assert contracts.FastForward.FromString(request) == contracts.FastForward(**_SCOPE)


async def test_get_failed_partitions_returns_attempt_history(store_with_rpc) -> None:
    response = contracts.IEnumerable_FailedPartition(
        items=[
            contracts.FailedPartition(
                Id=bcl_pb2.Guid(lo=0x49EB2B2FBE2D6C53, hi=0x743469EFEF3C529C),
                ObserverId=_OBSERVER_ID,
                Partition=_PARTITION,
                IsResolved=True,
                IsQuarantined=True,
                Attempts=[
                    contracts.FailedPartitionAttempt(
                        Occurred=contracts.SerializableDateTimeOffset(Value="2026-02-03T09:15:00.1234567+02:00"),
                        SequenceNumber=42,
                        Messages=["outer error", "inner error"],
                        StackTrace="trace",
                        Kind=contracts.Handling,
                    ),
                    contracts.FailedPartitionAttempt(SequenceNumber=42, Kind=99),
                ],
            )
        ]
    )
    store, requests = store_with_rpc("GetFailedPartitions", response, observation_pb2_grpc.FailedPartitionsStub)

    assert await store.observers.get_failed_partitions(_OBSERVER_ID) == [
        FailedPartition(
            _JOB_ID,
            _OBSERVER_ID,
            _PARTITION,
            (
                FailedPartitionAttempt(
                    datetime(2026, 2, 3, 9, 15, 0, 123456, timezone(timedelta(hours=2))),
                    42,
                    ("outer error", "inner error"),
                    "trace",
                    FailureKind.HANDLING,
                ),
                FailedPartitionAttempt(None, 42, (), "", FailureKind.UNKNOWN),
            ),
            is_resolved=True,
            is_quarantined=True,
        )
    ]
    (request,) = requests
    assert contracts.GetFailedPartitionsRequest.FromString(request) == contracts.GetFailedPartitionsRequest(**_SCOPE)


async def test_an_rpc_rejection_is_not_returned_as_an_accepted_replay(store_with_rpc) -> None:
    error = grpc.aio.AioRpcError(grpc.StatusCode.PERMISSION_DENIED, grpc.aio.Metadata(), grpc.aio.Metadata())
    store, _ = store_with_rpc("Replay", error)

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        await store.observers.replay(_OBSERVER_ID)

    assert raised.value.code() == grpc.StatusCode.PERMISSION_DENIED

# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Inspect and operate on reactors, reducers and projections by observer id."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum
from typing import TypeVar
from uuid import UUID

from cratis_chronicle_contracts import observation_pb2, observation_pb2_grpc

from ._wire import from_bcl_guid, parse_datetime
from .connection import ChronicleConnection

__all__ = [
    "FailedPartition",
    "FailedPartitionAttempt",
    "FailureKind",
    "FastForwardOutcome",
    "FastForwardResult",
    "ObserverRunningState",
    "ObserverState",
    "Observers",
    "PartitionRetryOutcome",
]


class ObserverRunningState(IntEnum):
    """Whether an observer is processing events, replaying, or inactive."""

    UNKNOWN = 0
    ACTIVE = 1
    SUSPENDED = 2
    REPLAYING = 3
    DISCONNECTED = 4
    QUARANTINED = 5


class FailureKind(IntEnum):
    """The reason a partition attempt failed."""

    UNKNOWN = 0
    HANDLING = 1
    TIMEOUT = 2
    DISCONNECTED = 3
    WAITING_FOR_HANDLER = 4


class PartitionRetryOutcome(IntEnum):
    """What the kernel reported after a partition retry request."""

    UNKNOWN = -1
    STARTED = 0
    PARTITION_NOT_FOUND = 1
    OBSERVER_QUARANTINED = 2
    PARTITION_QUARANTINED = 3
    ACCEPTED = 4


class FastForwardOutcome(IntEnum):
    """What the kernel reported after a fast-forward request."""

    UNKNOWN = -1
    FAST_FORWARDED = 0
    ALREADY_AT_TAIL = 1
    OBSERVER_REPLAYING = 2
    NOT_AVAILABLE = 3
    ACCEPTED = 4


@dataclass(frozen=True, slots=True)
class ObserverState:
    """An observer's subscription, running state and event sequence positions."""

    id: str
    running_state: ObserverRunningState
    is_subscribed: bool
    next_event_sequence_number: int
    last_handled_event_sequence_number: int
    tail_event_sequence_number: int
    is_replayable: bool = True


@dataclass(frozen=True, slots=True)
class FailedPartitionAttempt:
    """The event and failure details of a single processing attempt."""

    occurred: datetime | None
    sequence_number: int
    messages: tuple[str, ...]
    stack_trace: str
    kind: FailureKind


@dataclass(frozen=True, slots=True)
class FailedPartition:
    """A failed partition and its attempt history.

    The wire contract cannot distinguish an omitted quarantine flag from ``False``.
    """

    id: UUID
    observer_id: str
    partition: str
    attempts: tuple[FailedPartitionAttempt, ...]
    is_resolved: bool
    is_quarantined: bool


@dataclass(frozen=True, slots=True)
class FastForwardResult:
    """A fast-forward outcome and the positions reported by the kernel.

    On acceptance for background execution, the positions are ``EventSequenceNumber.UNAVAILABLE``.
    """

    outcome: FastForwardOutcome
    previous_next_event_sequence_number: int
    next_event_sequence_number: int


_Outcome = TypeVar("_Outcome", bound=IntEnum)


def _enum_or_unknown(value: int, unknown: _Outcome) -> _Outcome:
    try:
        return type(unknown)(value)
    except ValueError:
        return unknown


def _failed_partition(item: observation_pb2.FailedPartition) -> FailedPartition:
    return FailedPartition(
        id=from_bcl_guid(item.Id),
        observer_id=item.ObserverId,
        partition=item.Partition,
        attempts=tuple(
            FailedPartitionAttempt(
                occurred=parse_datetime(attempt.Occurred.Value),
                sequence_number=attempt.SequenceNumber,
                messages=tuple(attempt.Messages),
                stack_trace=attempt.StackTrace,
                kind=_enum_or_unknown(attempt.Kind, FailureKind.UNKNOWN),
            )
            for attempt in item.Attempts
        ),
        is_resolved=item.IsResolved,
        is_quarantined=item.IsQuarantined,
    )


class Observers:
    """Operate on registered observers in one event store and namespace.

    Get this from ``store.observers``. Use the registered id, not a local artifact instance.
    An empty ``event_sequence_id`` lets the kernel resolve the observer's sequence.
    """

    def __init__(self, connection: ChronicleConnection, event_store: str, namespace: str) -> None:
        self._connection = connection
        self._event_store = event_store
        self._namespace = namespace

    def _target(self, observer_id: str, event_sequence_id: str) -> dict[str, str]:
        return dict(
            EventStore=self._event_store,
            Namespace=self._namespace,
            ObserverId=observer_id,
            EventSequenceId=event_sequence_id,
        )

    async def get_state(self, observer_id: str, *, event_sequence_id: str = "") -> ObserverState:
        """Read the current state of an observer."""
        stub = self._connection.stub(observation_pb2_grpc.ObserversStub)
        response = await stub.GetObserverInformation(
            observation_pb2.GetObserverInformationRequest(**self._target(observer_id, event_sequence_id))
        )
        return ObserverState(
            id=response.Id,
            running_state=_enum_or_unknown(response.RunningState, ObserverRunningState.UNKNOWN),
            is_subscribed=response.IsSubscribed,
            next_event_sequence_number=response.NextEventSequenceNumber,
            last_handled_event_sequence_number=response.LastHandledEventSequenceNumber,
            tail_event_sequence_number=response.TailEventSequenceNumber,
            is_replayable=response.IsReplayable,
        )

    async def replay(self, observer_id: str, *, event_sequence_id: str = "") -> UUID | None:
        """Request replay and return its job id, or ``None`` if the kernel supplied no usable id."""
        stub = self._connection.stub(observation_pb2_grpc.ObserversStub)
        response = await stub.Replay(observation_pb2.Replay(**self._target(observer_id, event_sequence_id)))
        try:
            job_id = UUID(response.JobId)
        except ValueError:
            return None
        return job_id if job_id.int else None

    async def replay_partition(self, observer_id: str, partition: str, *, event_sequence_id: str = "") -> None:
        """Request replay of one partition without waiting for it to finish."""
        stub = self._connection.stub(observation_pb2_grpc.ObserversStub)
        await stub.ReplayPartition(
            observation_pb2.ReplayPartition(**self._target(observer_id, event_sequence_id), Partition=partition)
        )

    async def get_failed_partitions(self, observer_id: str) -> list[FailedPartition]:
        """List recorded partition failures for an observer, including their attempt history."""
        stub = self._connection.stub(observation_pb2_grpc.FailedPartitionsStub)
        response = await stub.GetFailedPartitions(
            observation_pb2.GetFailedPartitionsRequest(
                EventStore=self._event_store, Namespace=self._namespace, ObserverId=observer_id
            )
        )
        return [_failed_partition(item) for item in response.items]

    async def retry_partition(
        self, observer_id: str, partition: str, *, event_sequence_id: str = ""
    ) -> PartitionRetryOutcome:
        """Request a retry of a failed partition, without clearing quarantine."""
        stub = self._connection.stub(observation_pb2_grpc.ObserversStub)
        response = await stub.RetryPartition(
            observation_pb2.RetryPartition(**self._target(observer_id, event_sequence_id), Partition=partition)
        )
        return _enum_or_unknown(response.Outcome, PartitionRetryOutcome.UNKNOWN)

    async def fast_forward(self, observer_id: str, *, event_sequence_id: str = "") -> FastForwardResult:
        """Request moving the observer to the sequence tail without processing the skipped events."""
        stub = self._connection.stub(observation_pb2_grpc.ObserversStub)
        response = await stub.FastForward(observation_pb2.FastForward(**self._target(observer_id, event_sequence_id)))
        return FastForwardResult(
            outcome=_enum_or_unknown(response.Outcome, FastForwardOutcome.UNKNOWN),
            previous_next_event_sequence_number=response.PreviousNextEventSequenceNumber,
            next_event_sequence_number=response.NextEventSequenceNumber,
        )

# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from dataclasses import dataclass
from datetime import datetime, timezone

import pytest
from cratis_chronicle_contracts import sequences_pb2

from cratis_chronicle import (
    CancelStatus,
    EventSequence,
    ScheduledAppendsNotSupportedError,
    ScheduledAppendState,
    ScheduleStatus,
    event_type,
    parse_connection_string,
)
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.event_types import EventTypes

_DUE = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)


@event_type(id="trial-ended")
@dataclass
class TrialEnded:
    ends_at: str


class _RecordingSequences:
    def __init__(self) -> None:
        self.schedule_response = sequences_pb2.ScheduleAppendResponse(
            Status=sequences_pb2.ScheduleAppendStatus.Scheduled, Revision=1
        )
        self.cancel_response = sequences_pb2.CancelScheduledAppendResponse(
            Status=sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Cancelled
        )
        self.snapshot: sequences_pb2.ScheduledAppendSnapshotResponse | None = None
        self.snapshots: list[sequences_pb2.ScheduledAppendSnapshotResponse] = []
        self.requests: list[object] = []

    async def ScheduleAppend(  # noqa: N802 - generated contract naming
        self, request: sequences_pb2.ScheduleAppendRequest
    ) -> sequences_pb2.CommandResult_ScheduleAppendResponse:
        self.requests.append(request)
        return sequences_pb2.CommandResult_ScheduleAppendResponse(IsAuthorized=True, Response=self.schedule_response)

    async def CancelScheduledAppend(  # noqa: N802
        self, request: sequences_pb2.CancelScheduledAppendRequest
    ) -> sequences_pb2.CommandResult_CancelScheduledAppendResponse:
        self.requests.append(request)
        return sequences_pb2.CommandResult_CancelScheduledAppendResponse(
            IsAuthorized=True, Response=self.cancel_response
        )

    async def GetScheduledAppend(  # noqa: N802
        self, request: sequences_pb2.GetScheduledAppendRequest
    ) -> sequences_pb2.QueryResult_ScheduledAppendSnapshotResponse:
        self.requests.append(request)
        result = sequences_pb2.QueryResult_ScheduledAppendSnapshotResponse(IsAuthorized=True)
        if self.snapshot is not None:
            result.Data.CopyFrom(self.snapshot)
        return result

    async def GetScheduledAppends(  # noqa: N802
        self, request: sequences_pb2.GetScheduledAppendsRequest
    ) -> sequences_pb2.QueryResult_IEnumerable_ScheduledAppendSnapshotResponse:
        self.requests.append(request)
        return sequences_pb2.QueryResult_IEnumerable_ScheduledAppendSnapshotResponse(
            IsAuthorized=True, Data=self.snapshots
        )


def _sequence(
    monkeypatch: pytest.MonkeyPatch, capabilities: frozenset[str] | None
) -> tuple[EventSequence, _RecordingSequences]:
    stub = _RecordingSequences()
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    connection.capabilities = capabilities
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    sequence = EventSequence(connection, EventTypes(connection, "vessels"), "vessels", "testing", "event-log")
    return sequence, stub


@pytest.fixture
def sequences(monkeypatch: pytest.MonkeyPatch) -> tuple[EventSequence, _RecordingSequences]:
    return _sequence(monkeypatch, frozenset({"scheduled-appends"}))


async def test_schedule_sends_the_key_the_due_time_and_the_event(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    sequence, stub = sequences

    result = await sequence.schedule_append("trial:vessel-1", _DUE, "vessel-1", TrialEnded("later"), tags=["a"])

    request = stub.requests[0]
    assert isinstance(request, sequences_pb2.ScheduleAppendRequest)
    assert (request.EventStore, request.Namespace, request.EventSequenceId) == ("vessels", "testing", "event-log")
    assert request.Key == "trial:vessel-1"
    assert request.Due.Value == "2026-12-15T10:00:00+00:00"
    assert request.EventSourceId == "vessel-1"
    assert request.EventType.Id == "trial-ended"
    assert "later" in request.Content
    assert "a" in list(request.Tags)
    assert result.status is ScheduleStatus.SCHEDULED
    assert result.revision == 1
    assert result.is_scheduled


async def test_schedule_carries_occurred_only_when_given(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, stub = sequences

    await sequence.schedule_append("k", _DUE, "s", TrialEnded("x"))
    await sequence.schedule_append("k", _DUE, "s", TrialEnded("x"), occurred=datetime(2026, 12, 1, tzinfo=timezone.utc))

    without, with_occurred = stub.requests
    assert not without.HasField("Occurred") or without.Occurred.Value == ""
    assert with_occurred.Occurred.Value.startswith("2026-12-01")


@pytest.mark.parametrize(
    ("wire", "status", "scheduled"),
    [
        (sequences_pb2.ScheduleAppendStatus.AlreadyScheduled, ScheduleStatus.ALREADY_SCHEDULED, True),
        (sequences_pb2.ScheduleAppendStatus.SCHEDULE_APPEND_STATUS_Delivering, ScheduleStatus.DELIVERING, False),
        (sequences_pb2.ScheduleAppendStatus.Rejected, ScheduleStatus.REJECTED, False),
    ],
)
async def test_schedule_reports_every_outcome(
    sequences: tuple[EventSequence, _RecordingSequences], wire: int, status: ScheduleStatus, scheduled: bool
) -> None:
    sequence, stub = sequences
    stub.schedule_response = sequences_pb2.ScheduleAppendResponse(Status=wire, Revision=0, Errors=["not registered"])

    result = await sequence.schedule_append("k", _DUE, "s", TrialEnded("x"))

    assert result.status is status
    assert result.errors == ("not registered",)
    assert result.is_scheduled is scheduled


@pytest.mark.parametrize("capabilities", [frozenset(), None])
async def test_every_call_refuses_a_kernel_without_the_capability_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, capabilities: frozenset[str] | None
) -> None:
    sequence, stub = _sequence(monkeypatch, capabilities)

    with pytest.raises(ScheduledAppendsNotSupportedError):
        await sequence.schedule_append("k", _DUE, "s", TrialEnded("x"))
    with pytest.raises(ScheduledAppendsNotSupportedError):
        await sequence.cancel_scheduled_append("k")
    with pytest.raises(ScheduledAppendsNotSupportedError):
        await sequence.get_scheduled_append("k")
    with pytest.raises(ScheduledAppendsNotSupportedError):
        await sequence.get_scheduled_appends()

    assert stub.requests == []


async def test_schedule_refuses_a_blank_key(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, stub = sequences

    with pytest.raises(ValueError, match="key"):
        await sequence.schedule_append("  ", _DUE, "s", TrialEnded("x"))

    assert stub.requests == []


@pytest.mark.parametrize(
    ("wire", "status", "cancelled"),
    [
        (
            sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Cancelled,
            CancelStatus.CANCELLED,
            True,
        ),
        (sequences_pb2.CancelScheduledAppendStatus.NotFound, CancelStatus.NOT_FOUND, False),
        (
            sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Delivered,
            CancelStatus.DELIVERED,
            False,
        ),
        (
            sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Delivering,
            CancelStatus.DELIVERING,
            False,
        ),
        (sequences_pb2.CancelScheduledAppendStatus.CANCEL_SCHEDULED_APPEND_STATUS_Failed, CancelStatus.FAILED, False),
        (sequences_pb2.CancelScheduledAppendStatus.AlreadyCancelled, CancelStatus.ALREADY_CANCELLED, True),
    ],
)
async def test_cancel_reports_every_outcome(
    sequences: tuple[EventSequence, _RecordingSequences], wire: int, status: CancelStatus, cancelled: bool
) -> None:
    sequence, stub = sequences
    stub.cancel_response = sequences_pb2.CancelScheduledAppendResponse(Status=wire)

    result = await sequence.cancel_scheduled_append("trial:vessel-1")

    request = stub.requests[0]
    assert isinstance(request, sequences_pb2.CancelScheduledAppendRequest)
    assert request.Key == "trial:vessel-1"
    assert result.status is status
    assert result.is_cancelled is cancelled


async def test_get_converts_a_delivered_schedule(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, stub = sequences
    stub.snapshot = sequences_pb2.ScheduledAppendSnapshotResponse(
        Key="trial:vessel-1",
        Revision=2,
        EventSourceId="vessel-1",
        EventType="trial-ended+1",
        State=sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Delivered,
        Attempts=1,
        SequenceNumber=42,
    )
    stub.snapshot.Due.Value = "2026-12-15T10:00:00Z"
    stub.snapshot.EndedAt.Value = "2026-12-15T10:00:01Z"

    schedule = await sequence.get_scheduled_append("trial:vessel-1")

    assert schedule is not None
    assert (schedule.key, schedule.revision, schedule.state) == ("trial:vessel-1", 2, ScheduledAppendState.DELIVERED)
    assert schedule.due == _DUE
    assert schedule.ended_at == datetime(2026, 12, 15, 10, 0, 1, tzinfo=timezone.utc)
    assert schedule.sequence_number == 42
    assert schedule.next_attempt is None
    assert schedule.last_error is None


async def test_get_returns_none_for_an_unknown_key(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, _ = sequences

    assert await sequence.get_scheduled_append("unknown") is None


async def test_a_schedule_that_was_not_delivered_has_no_sequence_number(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    sequence, stub = sequences
    stub.snapshot = sequences_pb2.ScheduledAppendSnapshotResponse(
        Key="k",
        Revision=1,
        EventSourceId="s",
        EventType="t",
        State=sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Pending,
        SequenceNumber=0,
    )

    schedule = await sequence.get_scheduled_append("k")

    assert schedule is not None
    assert schedule.state is ScheduledAppendState.PENDING
    assert schedule.sequence_number is None


async def test_list_narrows_by_event_source_state_and_limit(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    sequence, stub = sequences
    stub.snapshots = [
        sequences_pb2.ScheduledAppendSnapshotResponse(
            Key="a",
            Revision=1,
            EventSourceId="vessel-1",
            EventType="t",
            State=sequences_pb2.ScheduledAppendState.SCHEDULED_APPEND_STATE_Pending,
        )
    ]

    schedules = await sequence.get_scheduled_appends(
        event_source_id="vessel-1", state=ScheduledAppendState.FAILED, limit=5
    )
    await sequence.get_scheduled_appends()

    narrowed, everything = stub.requests
    assert [schedule.key for schedule in schedules] == ["a"]
    assert narrowed.EventSourceId == "vessel-1"
    assert narrowed.State == sequences_pb2.ScheduledAppendStateFilter.SCHEDULED_APPEND_STATE_FILTER_Failed
    assert narrowed.Limit == 5
    assert everything.EventSourceId == ""
    assert everything.State == sequences_pb2.ScheduledAppendStateFilter.Any
    assert everything.Limit == 0

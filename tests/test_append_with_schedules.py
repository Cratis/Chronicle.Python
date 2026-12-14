# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from dataclasses import dataclass
from datetime import datetime, timezone

import pytest
from cratis_chronicle_contracts import sequences_pb2

from cratis_chronicle import (
    EventSequence,
    ScheduledAppendsNotSupportedError,
    ScheduledEvent,
    ScheduleStatus,
    event_type,
    parse_connection_string,
)
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.event_types import EventTypes

_DUE = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)


@event_type(id="trial-granted")
@dataclass
class TrialGranted:
    days: int


@event_type(id="trial-expired")
@dataclass
class TrialExpired:
    ends_at: str


class _RecordingSequences:
    def __init__(self) -> None:
        self.response = sequences_pb2.AppendManyResponse(
            SequenceNumbers=[7],
            Schedules=[
                sequences_pb2.ScheduleAppendResult(Status=sequences_pb2.ScheduleAppendStatus.Scheduled, Revision=1)
            ],
        )
        self.requests: list[sequences_pb2.AppendManyForEventSourcesRequest] = []

    async def AppendManyForEventSources(  # noqa: N802 - generated contract naming
        self, request: sequences_pb2.AppendManyForEventSourcesRequest
    ) -> sequences_pb2.CommandResult_AppendManyResponse:
        self.requests.append(request)
        return sequences_pb2.CommandResult_AppendManyResponse(IsAuthorized=True, Response=self.response)

    async def TailSequenceNumber(  # noqa: N802
        self, request: sequences_pb2.TailSequenceNumberRequest
    ) -> sequences_pb2.QueryResult_EventSequenceTailResponse:
        return sequences_pb2.QueryResult_EventSequenceTailResponse(
            IsAuthorized=True, Data=sequences_pb2.EventSequenceTailResponse(SequenceNumber=6)
        )


def _sequence(
    monkeypatch: pytest.MonkeyPatch, capabilities: frozenset[str] | None
) -> tuple[EventSequence, _RecordingSequences]:
    stub = _RecordingSequences()
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    connection.capabilities = capabilities
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    return EventSequence(connection, EventTypes(connection, "vessels"), "vessels", "testing", "event-log"), stub


@pytest.fixture
def sequences(monkeypatch: pytest.MonkeyPatch) -> tuple[EventSequence, _RecordingSequences]:
    return _sequence(monkeypatch, frozenset({"scheduled-appends", "append-with-schedules"}))


def _expiry(key: str = "trial:vessel-1") -> ScheduledEvent:
    return ScheduledEvent(key, _DUE, "vessel-1", TrialExpired("2026-12-15T10:00:00Z"))


async def test_sends_the_events_and_the_schedules_in_one_request(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    sequence, stub = sequences

    result = await sequence.append_many_with_schedules("vessel-1", [TrialGranted(14)], [_expiry()])

    assert len(stub.requests) == 1
    request = stub.requests[0]
    assert [entry.EventType.Id for entry in request.Events] == ["trial-granted"]
    assert len(request.Schedules) == 1
    scheduled = request.Schedules[0]
    assert scheduled.Key == "trial:vessel-1"
    assert scheduled.Due.Value.startswith("2026-12-15T10:00:00")
    assert scheduled.Event.EventSourceId == "vessel-1"
    assert scheduled.Event.EventType.Id == "trial-expired"
    assert "2026-12-15T10:00:00Z" in scheduled.Event.Content
    assert result.is_success


async def test_reports_what_happened_to_each_schedule(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, _ = sequences

    result = await sequence.append_many_with_schedules("vessel-1", [TrialGranted(14)], [_expiry()])

    assert [schedule.status for schedule in result.schedules] == [ScheduleStatus.SCHEDULED]
    assert [schedule.revision for schedule in result.schedules] == [1]


async def test_a_refused_schedule_is_a_failed_append(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, stub = sequences
    stub.response = sequences_pb2.AppendManyResponse(Errors=["SchedulesRefused", "Scheduled append 'k': invalid"])

    result = await sequence.append_many_with_schedules("vessel-1", [TrialGranted(14)], [_expiry()])

    assert not result.is_success
    assert result.errors[0] == "SchedulesRefused"


@pytest.mark.parametrize("capabilities", [frozenset({"scheduled-appends"}), frozenset(), None])
async def test_refuses_a_kernel_that_cannot_commit_them_together_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, capabilities: frozenset[str] | None
) -> None:
    sequence, stub = _sequence(monkeypatch, capabilities)

    with pytest.raises(ScheduledAppendsNotSupportedError):
        await sequence.append_many_with_schedules("vessel-1", [TrialGranted(14)], [_expiry()])

    assert stub.requests == []


async def test_needs_an_event(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, stub = sequences

    with pytest.raises(ValueError, match="at least one event"):
        await sequence.append_many_with_schedules("vessel-1", [], [_expiry()])

    assert stub.requests == []


async def test_refuses_a_key_twice_before_sending(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, stub = sequences

    with pytest.raises(ValueError, match="only once"):
        await sequence.append_many_with_schedules("vessel-1", [TrialGranted(14)], [_expiry(), _expiry()])

    assert stub.requests == []


async def test_refuses_a_blank_key(sequences: tuple[EventSequence, _RecordingSequences]) -> None:
    sequence, stub = sequences

    with pytest.raises(ValueError, match="blank"):
        await sequence.append_many_with_schedules("vessel-1", [TrialGranted(14)], [_expiry("  ")])

    assert stub.requests == []

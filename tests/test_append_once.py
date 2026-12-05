# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pytest
from cratis_chronicle_contracts import sequences_pb2

from cratis_chronicle import (
    AppendFailedError,
    AppendManyResult,
    AppendOutcome,
    AppendResult,
    ConcurrencyScope,
    EventSequence,
    IdempotencyConflictReason,
    IdempotencyKeyConflict,
    Identity,
    causation,
    correlation,
    event_type,
    identity,
    parse_connection_string,
)
from cratis_chronicle._wire import from_bcl_guid, to_bcl_guid
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.event_types import EventTypes


@event_type(id="units-reserved", generation=2)
@dataclass
class UnitsReserved:
    unit_count: int


class _RecordingSequences:
    def __init__(self) -> None:
        self.single_response = sequences_pb2.AppendOnceResponse()
        self.batch_response = sequences_pb2.AppendManyOnceResponse()
        self.single_requests: list[sequences_pb2.AppendOnceRequest] = []
        self.batch_requests: list[sequences_pb2.AppendManyOnceRequest] = []

    async def AppendOnce(
        self, request: sequences_pb2.AppendOnceRequest
    ) -> sequences_pb2.CommandResult_AppendOnceResponse:
        self.single_requests.append(request)
        return sequences_pb2.CommandResult_AppendOnceResponse(IsAuthorized=True, Response=self.single_response)

    async def AppendManyOnce(
        self, request: sequences_pb2.AppendManyOnceRequest
    ) -> sequences_pb2.CommandResult_AppendManyOnceResponse:
        self.batch_requests.append(request)
        return sequences_pb2.CommandResult_AppendManyOnceResponse(IsAuthorized=True, Response=self.batch_response)


@pytest.fixture
def sequences(monkeypatch: pytest.MonkeyPatch) -> tuple[EventSequence, _RecordingSequences]:
    stub = _RecordingSequences()
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    return EventSequence(connection, EventTypes(connection, "warehouse"), "warehouse", "testing", "reservations"), stub


@pytest.mark.parametrize("batch", [False, True])
async def test_keyed_appends_keep_append_metadata(
    sequences: tuple[EventSequence, _RecordingSequences], batch: bool
) -> None:
    log, stub = sequences
    source_id = uuid.uuid4()
    occurred = datetime(2025, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    options: dict[str, Any] = dict(
        event_source_type="inventory",
        event_stream_type="stock",
        event_stream_id="main",
        tags=("imported",),
        concurrency_scope=ConcurrencyScope(12),
        occurred=occurred,
        subject="inventory-item",
    )
    with correlation() as correlation_id, causation("import", {"format": "csv"}), identity(Identity(subject="worker")):
        if batch:
            events_and_keys = [(UnitsReserved(2), " first "), (UnitsReserved(5), "second")]
            await log.append_many_once(source_id, events_and_keys, **options)
        else:
            await log.append_once(source_id, UnitsReserved(2), " first ", **options)

    if batch:
        (request,) = stub.batch_requests
        assert [entry.IdempotencyKey for entry in request.Events] == [" first ", "second"]
        assert [json.loads(entry.Event.Content) for entry in request.Events] == [{"unitCount": 2}, {"unitCount": 5}]
        events = [entry.Event for entry in request.Events]
        (scope,) = request.ConcurrencyScopes
        assert scope.EventSourceId == str(source_id)
        assert scope.Scope.SequenceNumber == 12
    else:
        (request,) = stub.single_requests
        assert request.IdempotencyKey == " first "
        assert json.loads(request.Content) == {"unitCount": 2}
        events = [request]
        assert request.ConcurrencyScope.SequenceNumber == 12

    assert (request.EventStore, request.Namespace, request.EventSequenceId) == ("warehouse", "testing", "reservations")
    assert from_bcl_guid(request.CorrelationId) == correlation_id
    assert list(request.Tags) == ["imported"]
    assert request.CausedBy.Subject == "worker"
    (cause,) = request.Causation
    assert cause.Type == "import" and dict(cause.Properties) == {"format": "csv"}
    for event in events:
        assert event.EventSourceId == str(source_id)
        assert (event.EventSourceType, event.EventStreamType, event.EventStreamId) == ("inventory", "stock", "main")
        assert event.EventType.Id == "units-reserved" and event.EventType.Generation == 2
        assert event.Occurred.Value == occurred.isoformat()
        assert event.Subject == "inventory-item"


@pytest.mark.parametrize(
    ("wire_outcome", "outcome"),
    [
        (sequences_pb2.Committed, AppendOutcome.COMMITTED),
        (sequences_pb2.AlreadyAppended, AppendOutcome.ALREADY_APPENDED),
        (sequences_pb2.AlreadyAppendedAfterErasure, AppendOutcome.ALREADY_APPENDED_AFTER_ERASURE),
    ],
)
async def test_single_keyed_append_returns_the_outcome_and_sequence_number(
    sequences: tuple[EventSequence, _RecordingSequences], wire_outcome: int, outcome: AppendOutcome
) -> None:
    log, stub = sequences
    request_id = uuid.uuid4()
    stub.single_response = sequences_pb2.AppendOnceResponse(
        CorrelationId=to_bcl_guid(request_id), SequenceNumber=7, Outcome=wire_outcome, IsSuccess=True
    )

    result = await log.append_once("item", UnitsReserved(2), "first")

    assert result.correlation_id == request_id
    assert result.sequence_number == 7
    assert result.outcome is outcome
    assert result.is_success
    assert result.raise_if_failed() is result


async def test_batch_keyed_append_returns_outcomes_and_sequence_numbers_in_request_order(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    log, stub = sequences
    stub.batch_response = sequences_pb2.AppendManyOnceResponse(
        SequenceNumbers=[7, 3, 5],
        Outcomes=[sequences_pb2.Committed, sequences_pb2.AlreadyAppended, sequences_pb2.AlreadyAppendedAfterErasure],
        IsSuccess=True,
    )

    events = [(UnitsReserved(2), "a"), (UnitsReserved(5), "b"), (UnitsReserved(7), "c")]
    result = await log.append_many_once("item", events)

    assert result.sequence_numbers == (7, 3, 5)
    assert result.outcomes == (
        AppendOutcome.COMMITTED,
        AppendOutcome.ALREADY_APPENDED,
        AppendOutcome.ALREADY_APPENDED_AFTER_ERASURE,
    )
    assert result.is_success


@pytest.mark.parametrize("batch", [False, True])
async def test_key_conflicts_surface_the_stored_event_and_refuse_the_append(
    sequences: tuple[EventSequence, _RecordingSequences], batch: bool
) -> None:
    log, stub = sequences
    reasons = (
        IdempotencyConflictReason.CONTENT,
        IdempotencyConflictReason.GENERATION,
        IdempotencyConflictReason.UNVERIFIABLE,
    )
    wire_reasons = (sequences_pb2.Content, sequences_pb2.Generation, sequences_pb2.Unverifiable)
    conflicts = [
        sequences_pb2.IdempotencyKeyConflict(
            Key=f"operation-{index}",
            ExistingSequenceNumber=5 + index,
            StoredEventTypeId="units-reserved",
            StoredEventTypeGeneration=1,
            RequestedGeneration=2,
            Reason=reason,
        )
        for index, reason in enumerate(wire_reasons)
    ]
    result: AppendResult | AppendManyResult
    if batch:
        stub.batch_response.IdempotencyConflicts.extend(conflicts)
        result = await log.append_many_once("item", [(UnitsReserved(2), conflict.Key) for conflict in conflicts])
    else:
        stub.single_response.IdempotencyConflicts.extend(conflicts[:1])
        result = await log.append_once("item", UnitsReserved(2), conflicts[0].Key)

    expected = tuple(
        IdempotencyKeyConflict(conflict.Key, 5 + index, "units-reserved", 1, 2, reasons[index])
        for index, conflict in enumerate(conflicts if batch else conflicts[:1])
    )
    assert result.idempotency_conflicts == expected
    assert not result.is_success
    with pytest.raises(AppendFailedError) as raised:
        result.raise_if_failed()
    assert raised.value.result is result


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("key", ["", " \t\n"])
async def test_an_empty_or_blank_key_is_rejected_before_the_rpc(
    sequences: tuple[EventSequence, _RecordingSequences], batch: bool, key: str
) -> None:
    log, stub = sequences
    with pytest.raises(ValueError):
        if batch:
            await log.append_many_once("item", [(UnitsReserved(2), "first"), (UnitsReserved(5), key)])
        else:
            await log.append_once("item", UnitsReserved(2), key)
    assert not stub.single_requests and not stub.batch_requests


async def test_an_unrecognized_outcome_keeps_the_sequence_number_of_a_single_keyed_append(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    log, stub = sequences
    stub.single_response = sequences_pb2.AppendOnceResponse(SequenceNumber=7, Outcome=99, IsSuccess=True)  # type: ignore[arg-type]

    result = await log.append_once("item", UnitsReserved(2), "first")

    assert result.outcome is AppendOutcome.UNKNOWN
    assert result.sequence_number == 7
    assert result.is_success


async def test_an_unrecognized_outcome_in_a_batch_keeps_every_outcome_and_sequence_number(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    log, stub = sequences
    stub.batch_response = sequences_pb2.AppendManyOnceResponse(
        SequenceNumbers=[7, 8, 3],
        Outcomes=[sequences_pb2.Committed, 99, sequences_pb2.AlreadyAppended],  # type: ignore[list-item]
        IsSuccess=True,
    )

    result = await log.append_many_once(
        "item", [(UnitsReserved(2), "a"), (UnitsReserved(5), "b"), (UnitsReserved(7), "c")]
    )

    assert result.sequence_numbers == (7, 8, 3)
    assert result.outcomes == (AppendOutcome.COMMITTED, AppendOutcome.UNKNOWN, AppendOutcome.ALREADY_APPENDED)


async def test_a_batch_sends_the_keys_it_validated_even_when_serializing_an_event_changes_the_list(
    sequences: tuple[EventSequence, _RecordingSequences],
) -> None:
    log, stub = sequences
    events: list[tuple[object, str]] = []

    @event_type(id="units-counted")
    class UnitsCounted:
        unit_count: int

        def __getattribute__(self, name: str) -> Any:
            if name == "unit_count":
                events[1] = (events[1][0], "")
                return 2
            return object.__getattribute__(self, name)

    events.extend([(UnitsCounted(), "first"), (UnitsReserved(5), "second")])

    await log.append_many_once("item", events)

    assert [keyed.IdempotencyKey for keyed in stub.batch_requests[0].Events] == ["first", "second"]

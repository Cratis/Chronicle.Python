# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from cratis_chronicle_contracts import sequences_pb2

from cratis_chronicle import (
    AppendManyResult,
    AppendOutcome,
    AppendResult,
    ConcurrencyScope,
    EventSequence,
    EventSequenceNumber,
    Identity,
    NamedTag,
    correlation,
    event_type,
    identity,
    parse_connection_string,
    tag,
)
from cratis_chronicle._wire import to_bcl_guid
from cratis_chronicle.connection import ChronicleConnection
from cratis_chronicle.event_types import EventTypes


@event_type
@dataclass
class UnitsCounted:
    count: int


@tag("reserved", "", "stock", "reserved")
@event_type
@tag("stock", "\t ", "inventory")
@dataclass
class UnitsReserved:
    count: int


@event_type
@tag("released", "stock")
class UnitsReleased(UnitsReserved):
    pass


@pytest.fixture
def event_log(monkeypatch: pytest.MonkeyPatch) -> tuple[EventSequence, SimpleNamespace]:
    stub = SimpleNamespace()
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    return EventSequence(connection, EventTypes(connection, "store"), "store", "testing"), stub


AppendRequest = Callable[
    [str, list[object], dict[str, Any]], Awaitable[tuple[Any, uuid.UUID, AppendResult | AppendManyResult]]
]


@pytest.fixture
def append_request(event_log: tuple[EventSequence, SimpleNamespace]) -> AppendRequest:
    log, stub = event_log

    async def send(
        method: str, events: list[object], options: dict[str, Any]
    ) -> tuple[Any, uuid.UUID, AppendResult | AppendManyResult]:
        rpc_name = "".join(part.capitalize() for part in method.split("_"))
        response_type = getattr(sequences_pb2, f"CommandResult_{rpc_name}Response")
        if options.get("named_tags"):
            rpc_name += "WithNamedTags"
        response = response_type(IsAuthorized=True)
        if method.startswith("append_many"):
            response.Response.SequenceNumbers.extend([7, 8][: len(events)])
            if method.endswith("once"):
                response.Response.Outcomes.extend(
                    [sequences_pb2.AlreadyAppended, sequences_pb2.Committed][: len(events)]
                )
        else:
            response.Response.SequenceNumber = 7
            if method.endswith("once"):
                response.Response.Outcome = sequences_pb2.AlreadyAppended
        rpc = AsyncMock(return_value=response)
        setattr(stub, rpc_name, rpc)
        with correlation() as request_id, identity(Identity(subject="worker")):
            result = await _append(log, method, events, options)
        rpc.assert_awaited_once()
        return rpc.await_args.args[0], request_id, result

    return send


async def _append(
    log: EventSequence, method: str, events: list[object], options: dict[str, Any]
) -> AppendResult | AppendManyResult:
    if method == "append":
        return await log.append("item", events[0], **options)
    if method == "append_once":
        return await log.append_once("item", events[0], "key", **options)
    if method == "append_many":
        return await log.append_many("item", events, **options)
    return await log.append_many_once("item", [(event, str(index)) for index, event in enumerate(events)], **options)


@pytest.mark.parametrize("method", ["append", "append_once"])
async def test_single_appends_merge_stacked_static_tags_before_dynamic_tags(
    append_request: AppendRequest, method: str
) -> None:
    request, _, _ = await append_request(method, [UnitsReserved(2)], {"tags": ("imported", "stock", "imported")})

    assert list(request.Tags) == ["reserved", "stock", "inventory", "imported"]


@pytest.mark.parametrize("method", ["append_many", "append_many_once"])
async def test_batch_appends_include_static_tags_from_every_event_type(
    append_request: AppendRequest, method: str
) -> None:
    events = [UnitsReserved(2), UnitsReleased(3), UnitsCounted(5)]
    request, _, _ = await append_request(method, events, {"tags": ("imported", "stock", "imported")})

    batch_tags = ["reserved", "stock", "inventory", "released", "imported"]
    if method == "append_many":
        assert list(request.Tags) == batch_tags
    else:
        assert list(request.Tags) == []
        assert [list(entry.Event.Tags) for entry in request.Events] == [
            batch_tags,
            ["released", "stock", "reserved", "inventory", "imported"],
            batch_tags,
        ]


@pytest.mark.parametrize("method", ["append", "append_once", "append_many", "append_many_once"])
@pytest.mark.parametrize("named_tag_options", [{}, {"named_tags": None}, {"named_tags": ()}])
async def test_untagged_appends_keep_the_original_wire_request(
    append_request: AppendRequest, method: str, named_tag_options: dict[str, Any]
) -> None:
    tags = ("imported", "  ", "imported")
    request, request_id, _ = await append_request(method, [UnitsCounted(2)], {"tags": tags, **named_tag_options})
    expected = dict(
        EventStore="store",
        Namespace="testing",
        EventSequenceId="event-log",
        Tags=tags,
        CorrelationId=to_bcl_guid(request_id),
        CausedBy=sequences_pb2.Identity(Subject="worker"),
    )
    event = dict(
        EventType=sequences_pb2.EventType(Id="UnitsCounted", Generation=1), Content='{"count":2}', Subject="item"
    )
    if method == "append_many_once":
        expected["Events"] = [
            sequences_pb2.KeyedEventForEventSourceId(
                Event=sequences_pb2.EventForEventSourceId(EventSourceId="item", **event), IdempotencyKey="0"
            )
        ]
    else:
        expected["EventSourceId"] = "item"
        expected["ConcurrencyScope"] = sequences_pb2.ConcurrencyScope(SequenceNumber=EventSequenceNumber.UNAVAILABLE)
        if method == "append_many":
            expected["Events"] = [sequences_pb2.EventToAppend(**event)]
        else:
            expected.update(event)
            if method == "append_once":
                expected["IdempotencyKey"] = "key"

    request_type = {
        "append": sequences_pb2.AppendRequest,
        "append_once": sequences_pb2.AppendOnceRequest,
        "append_many": sequences_pb2.AppendManyRequest,
        "append_many_once": sequences_pb2.AppendManyOnceRequest,
    }[method]
    assert isinstance(request, request_type)
    assert request.SerializeToString() == request_type(**expected).SerializeToString()


@pytest.mark.parametrize("method", ["append", "append_once", "append_many", "append_many_once"])
async def test_named_tags_are_sent_on_each_event(append_request: AppendRequest, method: str) -> None:
    first = NamedTag("Shelf", "")
    second = NamedTag("shelf", " A ")
    third = NamedTag("Shelf", "returns")
    occurred = datetime(2025, 1, 2, tzinfo=timezone.utc)
    options: dict[str, Any] = {
        "tags": ("stock", "imported"),
        "named_tags": (first, second, first, third),
        "occurred": occurred,
        "concurrency_scope": ConcurrencyScope(6),
    }
    route = dict(EventSourceType="inventory", EventStreamType="stock", EventStreamId="main")
    if method != "append_many":
        options.update(event_source_type="inventory", event_stream_type="stock", event_stream_id="main", subject="bin")
    request, request_id, result = await append_request(method, [UnitsReserved(2), UnitsReleased(3)], options)

    scope = sequences_pb2.ConcurrencyScope(SequenceNumber=6, EventSourceId=True)
    date = sequences_pb2.SerializableDateTimeOffset(Value=occurred.isoformat())
    expected = dict(
        EventStore="store",
        Namespace="testing",
        EventSequenceId="event-log",
        Tags=["reserved", "stock", "inventory", "imported"],
        CorrelationId=to_bcl_guid(request_id),
        CausedBy=sequences_pb2.Identity(Subject="worker"),
    )
    named = [sequences_pb2.NamedTag(Name=tag.name, Value=tag.value) for tag in (first, second, third)]
    reserved = dict(EventType=sequences_pb2.EventType(Id="UnitsReserved", Generation=1), Content='{"count":2}')
    released = dict(EventType=sequences_pb2.EventType(Id="UnitsReleased", Generation=1), Content='{"count":3}')
    if method == "append_many":
        expected_cls = sequences_pb2.AppendManyWithNamedTagsRequest
        expected.update(
            EventSourceId="item",
            Tags=["reserved", "stock", "inventory", "released", "imported"],
            Occurred=date,
            ConcurrencyScope=scope,
            Events=[
                sequences_pb2.EventToAppendWithNamedTags(Subject="item", NamedTags=named, **event)
                for event in (reserved, released)
            ],
        )
    elif method == "append_many_once":
        expected_cls = sequences_pb2.AppendManyOnceWithNamedTagsRequest
        expected.update(
            Tags=[],
            ConcurrencyScopes=[sequences_pb2.EventSourceConcurrencyScope(EventSourceId="item", Scope=scope)],
            Events=[
                sequences_pb2.KeyedEventForEventSourceIdWithNamedTags(
                    IdempotencyKey=str(index),
                    Event=sequences_pb2.EventForEventSourceIdWithNamedTags(
                        EventSourceId="item", Subject="bin", Occurred=date, Tags=tags, NamedTags=named, **route, **event
                    ),
                )
                for index, (event, tags) in enumerate(
                    [
                        (reserved, ["reserved", "stock", "inventory", "released", "imported"]),
                        (released, ["released", "stock", "reserved", "inventory", "imported"]),
                    ]
                )
            ],
        )
    else:
        expected_cls = sequences_pb2.AppendWithNamedTagsRequest
        expected.update(EventSourceId="item", Subject="bin", Occurred=date, ConcurrencyScope=scope, NamedTags=named)
        expected.update(route, **reserved)
        if method == "append_once":
            expected_cls = sequences_pb2.AppendOnceWithNamedTagsRequest
            expected["IdempotencyKey"] = "key"

    assert isinstance(request, expected_cls)
    assert request.SerializeToString() == expected_cls(**expected).SerializeToString()
    if isinstance(result, AppendResult):
        assert result.sequence_number == 7
        assert result.outcome is (
            AppendOutcome.ALREADY_APPENDED if method == "append_once" else AppendOutcome.COMMITTED
        )
    else:
        assert result.sequence_numbers == (7, 8)
        if method == "append_many_once":
            assert result.outcomes == (AppendOutcome.ALREADY_APPENDED, AppendOutcome.COMMITTED)


async def test_keyed_named_tag_batch_keeps_call_tags_on_each_event_without_static_tags(
    append_request: AppendRequest,
) -> None:
    request, _, _ = await append_request(
        "append_many_once",
        [UnitsCounted(2), UnitsCounted(3)],
        {"tags": ("imported", "imported"), "named_tags": (NamedTag("shelf", "A"),)},
    )

    assert list(request.Tags) == []
    assert [list(entry.Event.Tags) for entry in request.Events] == [["imported", "imported"], ["imported", "imported"]]


@pytest.mark.parametrize(("name", "value"), [(None, "a"), ("", "a"), (" \t\n", "a"), ("name", None)])
def test_invalid_named_tags_are_rejected(name: Any, value: Any) -> None:
    with pytest.raises(ValueError):
        NamedTag(name, value)


@pytest.mark.parametrize("method", ["append", "append_once", "append_many", "append_many_once"])
async def test_null_named_tag_entries_are_rejected_before_sending(
    event_log: tuple[EventSequence, SimpleNamespace], method: str
) -> None:
    log, _ = event_log
    with pytest.raises(ValueError):
        await _append(log, method, [UnitsCounted(2)], {"named_tags": (NamedTag("shelf", "A"), None)})


async def test_read_events_expose_named_and_plain_tags(event_log: tuple[EventSequence, SimpleNamespace]) -> None:
    log, stub = event_log
    result = sequences_pb2.QueryResult_IEnumerable_AppendedEventResponse(IsAuthorized=True)
    event = result.Data.add(Content='{"count":2}')
    event.Context.EventType.Id = "UnitsCounted"
    event.Context.EventSourceId = "item"
    event.Context.Tags.append("imported")
    event.Context.NamedTags.add(Name="Shelf", Value="")
    event.Context.NamedTags.add(Name="shelf", Value=" A ")
    stub.ForEventSourceIdAndEventTypes = AsyncMock(return_value=result)

    (appended,) = await log.get_for_event_source_id("item")

    assert appended.context.tags == ("imported",)
    assert appended.context.named_tags == (NamedTag("Shelf", ""), NamedTag("shelf", " A "))

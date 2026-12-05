# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from cratis_chronicle_contracts import sequences_pb2

from cratis_chronicle import (
    EventSequence,
    EventSequenceNumber,
    Identity,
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


AppendRequest = Callable[[str, list[object], tuple[str, ...]], Awaitable[tuple[Any, uuid.UUID]]]


@pytest.fixture
def append_request(monkeypatch: pytest.MonkeyPatch) -> AppendRequest:
    async def send(method: str, events: list[object], tags: tuple[str, ...]) -> tuple[Any, uuid.UUID]:
        rpc_name = "".join(part.capitalize() for part in method.split("_"))
        response_type = getattr(sequences_pb2, f"CommandResult_{rpc_name}Response")
        rpc = AsyncMock(return_value=response_type(IsAuthorized=True))
        stub = SimpleNamespace(**{rpc_name: rpc})
        connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
        monkeypatch.setattr(connection, "stub", lambda _: stub)
        log = EventSequence(connection, EventTypes(connection, "store"), "store", "testing")
        with correlation() as request_id, identity(Identity(subject="worker")):
            if method == "append":
                await log.append("item", events[0], tags=tags)
            elif method == "append_once":
                await log.append_once("item", events[0], "key", tags=tags)
            elif method == "append_many":
                await log.append_many("item", events, tags=tags)
            else:
                await log.append_many_once(
                    "item", [(event, str(index)) for index, event in enumerate(events)], tags=tags
                )
        rpc.assert_awaited_once()
        return rpc.await_args.args[0], request_id

    return send


@pytest.mark.parametrize("method", ["append", "append_once"])
async def test_single_appends_merge_stacked_static_tags_before_dynamic_tags(
    append_request: AppendRequest, method: str
) -> None:
    request, _ = await append_request(method, [UnitsReserved(2)], ("imported", "stock", "imported"))

    assert list(request.Tags) == ["reserved", "stock", "inventory", "imported"]


@pytest.mark.parametrize("method", ["append_many", "append_many_once"])
async def test_batch_appends_include_static_tags_from_every_event_type(
    append_request: AppendRequest, method: str
) -> None:
    events = [UnitsReserved(2), UnitsReleased(3), UnitsCounted(5)]
    request, _ = await append_request(method, events, ("imported", "stock", "imported"))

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
async def test_untagged_appends_keep_the_original_wire_request(append_request: AppendRequest, method: str) -> None:
    tags = ("imported", "  ", "imported")
    request, request_id = await append_request(method, [UnitsCounted(2)], tags)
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

    assert request.SerializeToString() == type(request)(**expected).SerializeToString()

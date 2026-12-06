# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from dataclasses import dataclass
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from cratis_chronicle_contracts import eventsources_pb2, sequences_pb2

from cratis_chronicle import (
    Artifacts,
    ChronicleCommandError,
    ConcurrencyScope,
    ConflictingEventSourceRoutingError,
    EventSequence,
    EventSequenceNumber,
    EventSourceDefinition,
    EventStore,
    EventStreamDefinition,
    Identity,
    InvalidEventSourceDefinitionError,
    NamedTag,
    Routed,
    UnknownEventSourceError,
    UnknownEventStreamError,
    correlation,
    event_source,
    event_type,
    identity,
    parse_connection_string,
)
from cratis_chronicle import ConcurrencyDimensions as Dimensions
from cratis_chronicle._wire import to_bcl_guid
from cratis_chronicle.connection import ChronicleConnection


@event_type
@dataclass
class MoneyDeposited:
    amount: int


@event_source(
    description="Bank account",
    concurrency=Dimensions.EVENT_SOURCE_ID,
    streams=[
        EventStreamDefinition(
            "Transactions",
            "Money movements",
            Dimensions.EVENT_SOURCE_TYPE | Dimensions.EVENT_STREAM_TYPE | Dimensions.EVENT_STREAM_ID,
        )
    ],
)
class AccountEventSource:
    pass


ORDER = EventSourceDefinition("Order", streams=(EventStreamDefinition("Lines"),))
RPCS = {
    "append": "Append",
    "append_once": "AppendOnce",
    "append_many": "AppendMany",
    "append_many_once": "AppendManyOnce",
}
BATCH_METHODS = ("append_many", "append_many_once")


def tail_response(sequence_number: int) -> Any:
    return sequences_pb2.QueryResult_EventSequenceTailResponse(
        IsAuthorized=True, Data=sequences_pb2.EventSequenceTailResponse(SequenceNumber=sequence_number)
    )


@pytest.fixture
def kernel(monkeypatch: pytest.MonkeyPatch) -> tuple[EventStore, Mock]:
    stub = Mock(
        RegisterEventSources=AsyncMock(return_value=eventsources_pb2.CommandResult(IsAuthorized=True)),
        Append=AsyncMock(return_value=sequences_pb2.CommandResult_AppendResponse(IsAuthorized=True)),
        AppendOnce=AsyncMock(return_value=sequences_pb2.CommandResult_AppendOnceResponse(IsAuthorized=True)),
        AppendMany=AsyncMock(return_value=sequences_pb2.CommandResult_AppendManyResponse(IsAuthorized=True)),
        AppendManyForEventSources=AsyncMock(
            return_value=sequences_pb2.CommandResult_AppendManyResponse(IsAuthorized=True)
        ),
        AppendManyOnce=AsyncMock(return_value=sequences_pb2.CommandResult_AppendManyOnceResponse(IsAuthorized=True)),
        AppendWithNamedTags=AsyncMock(return_value=sequences_pb2.CommandResult_AppendResponse(IsAuthorized=True)),
        AppendOnceWithNamedTags=AsyncMock(
            return_value=sequences_pb2.CommandResult_AppendOnceResponse(IsAuthorized=True)
        ),
        AppendManyForEventSourcesWithNamedTags=AsyncMock(
            return_value=sequences_pb2.CommandResult_AppendManyResponse(IsAuthorized=True)
        ),
        AppendManyOnceWithNamedTags=AsyncMock(
            return_value=sequences_pb2.CommandResult_AppendManyOnceResponse(IsAuthorized=True)
        ),
        TailSequenceNumber=AsyncMock(return_value=tail_response(12)),
    )
    connection = ChronicleConnection(parse_connection_string("chronicle://localhost:35000"))
    monkeypatch.setattr(connection, "stub", lambda _: stub)
    return EventStore(connection, "bank", "testing"), stub


@pytest.fixture
async def registered(kernel: tuple[EventStore, Mock]) -> tuple[EventStore, Mock]:
    store, stub = kernel
    await store.register(Artifacts.of([AccountEventSource, ORDER]))
    stub.reset_mock()
    return store, stub


async def test_startup_registers_sources_with_their_streams_and_dimensions(kernel: tuple[EventStore, Mock]) -> None:
    store, stub = kernel
    await store.register(Artifacts.of([AccountEventSource, ORDER]))

    stub.RegisterEventSources.assert_awaited_once_with(
        eventsources_pb2.RegisterEventSourcesRequest(
            EventStore="bank",
            Sources=[
                eventsources_pb2.EventSourceDefinition(
                    Name="Account",
                    Description="Bank account",
                    Owner=eventsources_pb2.Client,
                    Concurrency=1,
                    Streams=[
                        eventsources_pb2.EventStreamDefinition(
                            Name="Transactions", Description="Money movements", Concurrency=14
                        )
                    ],
                ),
                eventsources_pb2.EventSourceDefinition(
                    Name="Order",
                    Owner=eventsources_pb2.Client,
                    Streams=[eventsources_pb2.EventStreamDefinition(Name="Lines")],
                ),
            ],
        )
    )
    assert [definition.name for definition in store.event_sources.all] == ["Account", "Order"]


@pytest.mark.parametrize("startup", [False, True])
async def test_duplicate_sources_fail_before_registration(kernel: tuple[EventStore, Mock], startup: bool) -> None:
    store, stub = kernel
    duplicate = EventSourceDefinition("Account")
    with pytest.raises(InvalidEventSourceDefinitionError):
        if startup:
            await store.register(Artifacts.of([MoneyDeposited, AccountEventSource, duplicate]))
        else:
            await store.event_sources.register(AccountEventSource, duplicate)

    assert stub.mock_calls == []
    assert store.event_sources.all == ()


async def test_registration_replaces_definitions_only_after_success(registered: tuple[EventStore, Mock]) -> None:
    store, stub = registered
    replacement = EventSourceDefinition("Account", "Updated")
    rejected = EventSourceDefinition("Account", "Rejected")
    await store.event_sources.register(replacement)
    stub.RegisterEventSources.return_value = eventsources_pb2.CommandResult(IsAuthorized=False)

    with pytest.raises(ChronicleCommandError):
        await store.event_sources.register(rejected)

    assert store.event_sources.get("Account") == replacement
    assert store.event_sources.get("Order") == ORDER


async def test_empty_registration_does_not_call_the_kernel(kernel: tuple[EventStore, Mock]) -> None:
    store, stub = kernel
    await store.register(Artifacts())
    stub.RegisterEventSources.assert_not_awaited()


async def append(log: EventSequence, method: str, events: list[object], **options: Any) -> None:
    if method == "append":
        await log.append("account-1", events[0], **options)
    elif method == "append_once":
        await log.append_once("account-1", events[0], "0", **options)
    elif method == "append_many":
        await log.append_many("account-1", events, **options)
    else:
        await log.append_many_once("account-1", [(event, str(index)) for index, event in enumerate(events)], **options)


def request_for(stub: Mock, method: str, *, routed: bool = True, named: bool = False) -> Any:
    rpc_name = "AppendManyForEventSources" if routed and method == "append_many" else RPCS[method]
    if named:
        rpc_name += "WithNamedTags"
    rpc = getattr(stub, rpc_name)
    rpc.assert_awaited_once()
    return rpc.await_args.args[0]


def entries_for(request: Any, method: str) -> list[Any]:
    if method == "append_many":
        return list(request.Events)
    if method == "append_many_once":
        return [entry.Event for entry in request.Events]
    return [request]


def scopes_for(request: Any, method: str) -> list[Any]:
    if method in BATCH_METHODS:
        assert all(entry.EventSourceId == "account-1" for entry in request.ConcurrencyScopes)
        return [entry.Scope for entry in request.ConcurrencyScopes]
    return [request.ConcurrencyScope]


@pytest.mark.parametrize("method", RPCS)
@pytest.mark.parametrize("tail", [12, EventSequenceNumber.UNAVAILABLE])
async def test_routed_append_uses_stream_dimensions(
    registered: tuple[EventStore, Mock], method: str, tail: int
) -> None:
    store, stub = registered
    stub.TailSequenceNumber.return_value = tail_response(tail)
    log = store.get_event_sequence("ledger")
    await append(
        log,
        method,
        [MoneyDeposited(10)],
        event_source=AccountEventSource,
        event_stream="Transactions",
        event_stream_id="2025",
    )

    request = request_for(stub, method)
    (entry,) = entries_for(request, method)
    assert (entry.EventSource, entry.EventSourceType, entry.EventStreamType, entry.EventStreamId) == (
        "Account",
        "Account",
        "Transactions",
        "2025",
    )
    stub.TailSequenceNumber.assert_awaited_once_with(
        sequences_pb2.TailSequenceNumberRequest(
            EventStore="bank",
            Namespace="testing",
            EventSequenceId="ledger",
            EventSourceType="Account",
            EventStreamType="Transactions",
            EventStreamId="2025",
        )
    )
    assert scopes_for(request, method) == [
        sequences_pb2.ConcurrencyScope(
            SequenceNumber=tail, EventSourceType="Account", EventStreamType="Transactions", EventStreamId="2025"
        )
    ]


@pytest.mark.parametrize("method", RPCS)
async def test_routed_append_carries_the_event_source_and_named_tags(
    registered: tuple[EventStore, Mock], method: str
) -> None:
    store, stub = registered
    named_tag = NamedTag("channel", "branch")
    events: list[object] = [MoneyDeposited(10)]
    expected_routes = [("Account", "Transactions", "2025")]
    if method in BATCH_METHODS:
        events.append(Routed(MoneyDeposited(5), event_source=ORDER, event_stream="Lines", event_stream_id="2026"))
        expected_routes.append(("Order", "Lines", "2026"))

    await append(
        store.event_log,
        method,
        events,
        event_source=AccountEventSource,
        event_stream="Transactions",
        event_stream_id="2025",
        named_tags=[named_tag, named_tag],
    )

    request = request_for(stub, method, named=True)
    entries = entries_for(request, method)
    assert [(entry.EventSource, entry.EventStreamType, entry.EventStreamId) for entry in entries] == expected_routes
    assert all(entry.NamedTags == [sequences_pb2.NamedTag(Name="channel", Value="branch")] for entry in entries)
    assert scopes_for(request, method) == [
        sequences_pb2.ConcurrencyScope(
            SequenceNumber=12, EventSourceType="Account", EventStreamType="Transactions", EventStreamId="2025"
        )
    ]
    stub.TailSequenceNumber.assert_awaited_once()
    assert len(stub.mock_calls) == 2


@pytest.mark.parametrize("method", RPCS)
@pytest.mark.parametrize("stream_id", [None, ""])
async def test_definition_scope_filters_by_stream_defaults(
    kernel: tuple[EventStore, Mock], method: str, stream_id: str | None
) -> None:
    store, stub = kernel
    source = EventSourceDefinition("Account", concurrency=Dimensions.EVENT_STREAM_TYPE | Dimensions.EVENT_STREAM_ID)
    await store.event_sources.register(source)
    await append(store.event_log, method, [MoneyDeposited(10)], event_source=source, event_stream_id=stream_id)

    stub.TailSequenceNumber.assert_awaited_once_with(
        sequences_pb2.TailSequenceNumberRequest(
            EventStore="bank",
            Namespace="testing",
            EventSequenceId="event-log",
            EventStreamType="All",
            EventStreamId="Default",
        )
    )
    assert scopes_for(request_for(stub, method), method) == [
        sequences_pb2.ConcurrencyScope(SequenceNumber=12, EventStreamType="All", EventStreamId="Default")
    ]


@pytest.mark.parametrize("method", RPCS)
async def test_explicit_scope_overrides_definition_dimensions(registered: tuple[EventStore, Mock], method: str) -> None:
    store, stub = registered
    await append(
        store.event_log, method, [MoneyDeposited(10)], event_source="Account", concurrency_scope=ConcurrencyScope(8)
    )

    assert scopes_for(request_for(stub, method), method) == [
        sequences_pb2.ConcurrencyScope(SequenceNumber=8, EventSourceId=True)
    ]
    stub.TailSequenceNumber.assert_not_awaited()


@pytest.mark.parametrize("method", RPCS)
async def test_none_dimensions_do_not_add_a_concurrency_check(registered: tuple[EventStore, Mock], method: str) -> None:
    store, stub = registered
    await append(store.event_log, method, [MoneyDeposited(10)], event_source=ORDER)

    scopes = scopes_for(request_for(stub, method), method)
    assert scopes == (
        []
        if method in BATCH_METHODS
        else [sequences_pb2.ConcurrencyScope(SequenceNumber=EventSequenceNumber.UNAVAILABLE)]
    )
    stub.TailSequenceNumber.assert_not_awaited()


@pytest.mark.parametrize("method", RPCS)
@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({"event_source": "missing"}, UnknownEventSourceError),
        ({"event_source": "Account", "event_stream": "Lines"}, UnknownEventStreamError),
        ({"event_stream": "Transactions"}, ConflictingEventSourceRoutingError),
    ],
)
async def test_invalid_routing_fails_before_the_first_call(
    registered: tuple[EventStore, Mock], method: str, options: dict[str, str], error: type[Exception]
) -> None:
    store, stub = registered
    with pytest.raises(error):
        await append(store.event_log, method, [MoneyDeposited(10)], **options)
    assert stub.mock_calls == []


@pytest.mark.parametrize("method", ["append", "append_once", "append_many_once"])
@pytest.mark.parametrize("explicit_type", [{"event_source_type": "Order"}, {"event_stream_type": "Lines"}])
async def test_explicit_routing_types_cannot_contradict_the_definition(
    registered: tuple[EventStore, Mock], method: str, explicit_type: dict[str, str]
) -> None:
    store, stub = registered
    with pytest.raises(ConflictingEventSourceRoutingError):
        await append(
            store.event_log,
            method,
            [MoneyDeposited(10)],
            event_source="Account",
            event_stream="Transactions",
            **explicit_type,
        )
    assert stub.mock_calls == []


@pytest.mark.parametrize("method", ["append", "append_once", "append_many_once"])
@pytest.mark.parametrize(("stream", "explicit_type"), [("Transactions", "All"), (None, "Transactions")])
async def test_default_types_are_accepted_and_explicit_stream_type_can_choose_a_stream(
    registered: tuple[EventStore, Mock], method: str, stream: str | None, explicit_type: str
) -> None:
    store, stub = registered
    await append(
        store.event_log,
        method,
        [MoneyDeposited(10)],
        event_source="Account",
        event_stream=stream,
        event_source_type="Default",
        event_stream_type=explicit_type,
    )
    (entry,) = entries_for(request_for(stub, method), method)
    assert (entry.EventSourceType, entry.EventStreamType) == ("Account", "Transactions")


@pytest.mark.parametrize("method", BATCH_METHODS)
@pytest.mark.parametrize("defaults", [False, True])
async def test_batch_routing_overrides_are_atomic(
    registered: tuple[EventStore, Mock], method: str, defaults: bool
) -> None:
    store, stub = registered
    options = (
        dict(event_source=AccountEventSource, event_stream="Transactions", event_stream_id="2025") if defaults else {}
    )
    events = [MoneyDeposited(10), Routed(MoneyDeposited(5), event_source=ORDER, event_stream_id="order-2")]
    await append(store.event_log, method, events, concurrency_scope=ConcurrencyScope(8), **options)

    request = request_for(stub, method)
    assert len(stub.mock_calls) == 1
    assert [
        (entry.EventSource, entry.EventSourceType, entry.EventStreamType, entry.EventStreamId)
        for entry in entries_for(request, method)
    ] == [
        ("Account", "Account", "Transactions", "2025") if defaults else ("", "", "", ""),
        ("Order", "Order", "", "order-2"),
    ]


@pytest.mark.parametrize("method", BATCH_METHODS)
async def test_batch_rejects_unknown_override_without_sending_any_request(
    registered: tuple[EventStore, Mock], method: str
) -> None:
    store, stub = registered
    events = [MoneyDeposited(10), Routed(MoneyDeposited(5), event_source="missing")]
    with pytest.raises(UnknownEventSourceError):
        await append(store.event_log, method, events, event_source="Account")
    assert stub.mock_calls == []


async def test_append_many_keeps_earliest_tail_per_scope(registered: tuple[EventStore, Mock]) -> None:
    method = "append_many"
    store, stub = registered
    stub.TailSequenceNumber.side_effect = [tail_response(number) for number in (15, 12, 20)]
    events = [
        MoneyDeposited(10),
        MoneyDeposited(5),
        Routed(MoneyDeposited(2), event_stream="Transactions", event_stream_id="2025"),
    ]
    await append(store.event_log, method, events, event_source="Account")

    request = request_for(stub, method)
    assert scopes_for(request, method) == [
        sequences_pb2.ConcurrencyScope(SequenceNumber=12, EventSourceId=True),
        sequences_pb2.ConcurrencyScope(
            SequenceNumber=20, EventSourceType="Account", EventStreamType="Transactions", EventStreamId="2025"
        ),
    ]
    assert [call.args[0].EventSourceId for call in stub.TailSequenceNumber.await_args_list] == [
        "account-1",
        "account-1",
        "",
    ]


@pytest.mark.parametrize(
    "other_event", [Routed(MoneyDeposited(5), event_stream="Transactions", event_stream_id="2025"), MoneyDeposited(5)]
)
async def test_append_many_once_rejects_distinct_scopes_before_reading_the_tail(
    registered: tuple[EventStore, Mock], other_event: object
) -> None:
    store, stub = registered
    with pytest.raises(ValueError):
        await append(
            store.event_log,
            "append_many_once",
            [Routed(MoneyDeposited(10), event_stream="Transactions", event_stream_id="2024"), other_event],
            event_source="Account",
        )

    assert stub.mock_calls == []


async def test_append_many_once_combines_equal_scopes(registered: tuple[EventStore, Mock]) -> None:
    store, stub = registered
    stub.TailSequenceNumber.side_effect = [tail_response(15), tail_response(12)]
    method = "append_many_once"
    await append(
        store.event_log,
        method,
        [MoneyDeposited(10), Routed(MoneyDeposited(5), event_stream_id="Default")],
        event_source="Account",
        event_stream="Transactions",
    )

    assert scopes_for(request_for(stub, method), method) == [
        sequences_pb2.ConcurrencyScope(
            SequenceNumber=12, EventSourceType="Account", EventStreamType="Transactions", EventStreamId="Default"
        )
    ]


async def test_append_many_once_allows_distinct_routes_with_one_explicit_scope(
    registered: tuple[EventStore, Mock],
) -> None:
    store, stub = registered
    method = "append_many_once"
    await append(
        store.event_log,
        method,
        [MoneyDeposited(10), Routed(MoneyDeposited(5), event_stream="Transactions", event_stream_id="2025")],
        event_source="Account",
        concurrency_scope=ConcurrencyScope(8),
    )

    assert scopes_for(request_for(stub, method), method) == [
        sequences_pb2.ConcurrencyScope(SequenceNumber=8, EventSourceId=True)
    ]
    stub.TailSequenceNumber.assert_not_awaited()


async def test_append_many_preserves_an_explicit_stream_id_without_a_definition(
    registered: tuple[EventStore, Mock],
) -> None:
    store, stub = registered
    method = "append_many"
    await append(store.event_log, method, [MoneyDeposited(10), MoneyDeposited(5)], event_stream_id="2025")

    request = request_for(stub, method)
    assert [(entry.EventSource, entry.EventStreamId) for entry in request.Events] == [("", "2025"), ("", "2025")]
    assert len(stub.mock_calls) == 1


@pytest.mark.parametrize(
    ("method", "options"),
    [(method, {}) for method in RPCS] + [("append_many", {"event_stream_id": "Default"})],
)
async def test_legacy_appends_send_the_original_request(
    registered: tuple[EventStore, Mock], method: str, options: dict[str, str]
) -> None:
    store, stub = registered
    with correlation() as correlation_id, identity(Identity(subject="worker")):
        await append(store.event_log, method, [MoneyDeposited(10)], **options)
    request = request_for(stub, method, routed=False)
    expected: dict[str, Any] = dict(
        EventStore="bank",
        Namespace="testing",
        EventSequenceId="event-log",
        CorrelationId=to_bcl_guid(correlation_id),
        CausedBy=sequences_pb2.Identity(Subject="worker"),
    )
    entry = dict(
        EventType=sequences_pb2.EventType(Id="MoneyDeposited", Generation=1),
        Content='{"amount":10}',
        Subject="account-1",
    )
    if method == "append_many_once":
        expected["Events"] = [
            sequences_pb2.KeyedEventForEventSourceId(
                Event=sequences_pb2.EventForEventSourceId(EventSourceId="account-1", **entry), IdempotencyKey="0"
            )
        ]
    else:
        expected["EventSourceId"] = "account-1"
        expected["ConcurrencyScope"] = sequences_pb2.ConcurrencyScope(SequenceNumber=EventSequenceNumber.UNAVAILABLE)
        if method == "append_many":
            expected["Events"] = [sequences_pb2.EventToAppend(**entry)]
        else:
            expected.update(entry)
            if method == "append_once":
                expected["IdempotencyKey"] = "0"
    assert request.SerializeToString() == type(request)(**expected).SerializeToString()
    assert len(stub.mock_calls) == 1

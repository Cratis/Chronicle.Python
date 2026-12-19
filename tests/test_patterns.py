# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

from calendar import day_name
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from cratis_chronicle_contracts import patterns_pb2, patterns_pb2_grpc

import cratis_chronicle as chronicle
from cratis_chronicle.connection import ChronicleConnection


@pytest.fixture
def queries() -> SimpleNamespace:
    return SimpleNamespace(MatchingPatterns=AsyncMock(), UsualActions=AsyncMock())


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch, queries: SimpleNamespace) -> chronicle.EventStore:
    connection = ChronicleConnection(chronicle.parse_connection_string("chronicle://localhost:35000"))
    monkeypatch.setattr(connection, "stub", {patterns_pb2_grpc.PatternsStub: queries}.__getitem__)
    return chronicle.EventStore(connection, "billing", "testing")


@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (4, 59, "Night"),
        (5, 0, "EarlyMorning"),
        (7, 59, "EarlyMorning"),
        (8, 0, "Morning"),
        (10, 59, "Morning"),
        (11, 0, "Midday"),
        (13, 59, "Midday"),
        (14, 0, "Afternoon"),
        (16, 59, "Afternoon"),
        (17, 0, "Evening"),
        (21, 59, "Evening"),
        (22, 0, "Night"),
    ],
)
def test_time_bucket_changes_at_the_kernel_boundaries(hour: int, minute: int, expected: str) -> None:
    moment = datetime(2026, 1, 5, hour, minute, tzinfo=timezone.utc)
    assert chronicle.to_time_bucket(moment) is chronicle.TimeBucket(expected)


async def test_patterns_at_uses_the_moments_offset_and_keeps_extra_facets(
    store: chronicle.EventStore, queries: SimpleNamespace
) -> None:
    # Monday morning at +14:00 is Sunday afternoon in UTC.
    moment = datetime(2026, 1, 5, 8, tzinfo=timezone(timedelta(hours=14)))
    supplied = {"Day": "Tuesday", "TimeBucket": "Night"}
    extra = chronicle.FacetSet(supplied).with_(chronicle.FacetName.AGGREGATE_TYPE, "Invoice")
    supplied["Day"] = "Wednesday"
    queries.UsualActions.return_value = patterns_pb2.QueryResult_IEnumerable_BehaviorPatternDetailsResponse(
        IsAuthorized=True
    )

    assert await store.patterns.patterns_at("clerk-42", moment, also_constraining=extra) == []

    queries.UsualActions.assert_awaited_once_with(
        patterns_pb2.UsualActionsRequest(
            EventStore="billing",
            Namespace="testing",
            GroupingKey="clerk-42",
            Context={"Day": "Monday", "TimeBucket": "Morning", "AggregateType": "Invoice"},
        )
    )
    assert dict(extra) == {"Day": "Tuesday", "TimeBucket": "Night", "AggregateType": "Invoice"}


async def test_patterns_at_defaults_to_now_in_the_application_offset(
    store: chronicle.EventStore, queries: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    instant = datetime(2026, 1, 5, 9, tzinfo=timezone.utc)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    monkeypatch.setattr(chronicle.patterns, "datetime", FixedDatetime)
    queries.UsualActions.return_value = patterns_pb2.QueryResult_IEnumerable_BehaviorPatternDetailsResponse(
        IsAuthorized=True
    )

    await store.patterns.patterns_at("clerk-42")

    local = instant.astimezone()
    assert queries.UsualActions.await_args.args[0].Context == {
        "Day": day_name[local.weekday()],
        "TimeBucket": chronicle.to_time_bucket(local).value,
    }


async def test_get_patterns_matches_explicit_facets_and_returns_typed_results(
    store: chronicle.EventStore, queries: SimpleNamespace
) -> None:
    offset = timezone(timedelta(hours=2))
    facets = chronicle.FacetSet().with_(chronicle.FacetName.COMMAND_TYPE, "RegisterInvoice")
    queries.MatchingPatterns.return_value = patterns_pb2.QueryResult_IEnumerable_BehaviorPatternDetailsResponse(
        IsAuthorized=True,
        Data=[
            patterns_pb2.BehaviorPatternDetailsResponse(
                GroupingKey="clerk-42",
                Facets={"CommandType": "RegisterInvoice"},
                Occurrences=12,
                Confidence=0.8,
                Support=0.3,
                Weight=9.4,
                FirstSeen=patterns_pb2.SerializableDateTimeOffset(Value="2026-01-05T08:00:00+02:00"),
                LastSeen=patterns_pb2.SerializableDateTimeOffset(Value="2026-01-12T08:00:00+02:00"),
            )
        ],
    )

    assert await store.patterns.get_patterns("clerk-42", facets) == [
        chronicle.BehaviorPattern(
            grouping_key="clerk-42",
            facets=facets,
            occurrences=12,
            confidence=0.8,
            support=0.3,
            weight=9.4,
            first_seen=datetime(2026, 1, 5, 8, tzinfo=offset),
            last_seen=datetime(2026, 1, 12, 8, tzinfo=offset),
        )
    ]
    queries.MatchingPatterns.assert_awaited_once_with(
        patterns_pb2.MatchingPatternsRequest(
            EventStore="billing",
            Namespace="testing",
            GroupingKey="clerk-42",
            Context={"CommandType": "RegisterInvoice"},
        )
    )


async def test_an_unauthorized_moment_query_is_not_an_empty_answer(
    store: chronicle.EventStore, queries: SimpleNamespace
) -> None:
    queries.UsualActions.return_value = patterns_pb2.QueryResult_IEnumerable_BehaviorPatternDetailsResponse(
        IsAuthorized=False
    )

    with pytest.raises(chronicle.ChronicleCommandError):
        await store.patterns.patterns_at("clerk-42")
